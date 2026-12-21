"""Application service layer: loads GenRank data and assembles responses."""
from __future__ import annotations

import asyncio
from typing import Any

from . import config, presets, trendmap
from .copywriter import build_copies, week_label
from .genrank import GenRankError, GenRankResult, client
from .strategy import analyze
from .trend import normalize_trend

RANKINGS_LIMIT = 20
MATRIX_LIMIT = 10


def pick_question(cat_key: str, questions: list[dict[str, Any]]) -> dict[str, Any] | None:
    active = [q for q in questions if q.get("status", "active") == "active"]
    if not active:
        return None
    preferred = trendmap.REPRESENTATIVE_QUESTION.get(cat_key)
    if preferred:
        for q in active:
            if q.get("slug") == preferred:
                return q
    return active[0]


async def load_trend(
    cat_key: str, *, force_live: bool = False
) -> tuple[dict[str, Any] | None, dict[str, Any], list[str]]:
    """Load one GenRank category (rankings + matrix + questions + results)."""
    warnings: list[str] = []
    meta_info: dict[str, Any] = {"category": cat_key, "source": None, "refreshing": False, "week_start": None}

    async def fetch(path: str, params: dict[str, Any], label: str) -> GenRankResult | None:
        try:
            return await client.get(path, params, force_live=force_live)
        except GenRankError as exc:
            warnings.append(f"{label}: {exc.message}")
            return None

    base_path = f"/categories/{cat_key}"
    rankings_res, matrix_res, questions_res = await asyncio.gather(
        fetch(f"{base_path}/rankings", {"language": "ko", "limit": RANKINGS_LIMIT}, "GenRank 순위"),
        fetch(f"{base_path}/matrix", {"language": "ko", "limit": MATRIX_LIMIT}, "GenRank AI 언급"),
        fetch(f"{base_path}/questions", {"language": "ko"}, "GenRank 질문"),
    )
    raw: dict[str, Any] = {}
    sources: list[str] = []
    refreshing = False
    for key, res in (("rankings", rankings_res), ("matrix", matrix_res), ("questions", questions_res)):
        if res is not None:
            raw[key] = res.data
            sources.append(res.source)
            refreshing = refreshing or res.refreshing
            if key == "rankings":
                meta_info["week_start"] = res.week_start

    if "rankings" not in raw:
        return None, meta_info, warnings

    results_res: GenRankResult | None = None
    if "questions" in raw:
        question = pick_question(cat_key, raw["questions"].get("questions", []))
        if question and question.get("slug"):
            results_res = await fetch(f"/questions/{question['slug']}/results", {"language": "ko"}, "GenRank 질문 답변")
            if results_res is not None:
                raw["results"] = results_res.data
                sources.append(results_res.source)
                refreshing = refreshing or results_res.refreshing

    trend = normalize_trend(cat_key, raw)
    meta_info.update(
        {
            "source": _dominant_source(sources),
            "sources": sources,
            "refreshing": refreshing,
            "week_start": trend.get("week_start") or meta_info.get("week_start"),
            "has_results": results_res is not None,
        }
    )
    return trend, meta_info, warnings


def _dominant_source(sources: list[str]) -> str:
    for candidate in ("live", "cache", "stale", "snapshot"):
        if candidate in sources:
            return candidate
    return sources[0] if sources else "unknown"


def public_trend(trend: dict[str, Any]) -> dict[str, Any]:
    """Trend payload for the browser: answer texts become short snippets."""
    result = trend.get("result")
    if result:
        result = dict(result)
        result["responses"] = [
            {k: v for k, v in resp.items() if k != "text"} for resp in result.get("responses", [])
        ]
    out = {k: v for k, v in trend.items() if k != "result"}
    out["result"] = result
    return out


async def ensure_trends(keys: list[str], *, force_live: bool = False) -> tuple[dict[str, dict[str, Any]], dict[str, Any], list[str]]:
    unique = []
    for k in keys:
        if k in trendmap.TREND_CATEGORIES and k not in unique:
            unique.append(k)
    trends: dict[str, dict[str, Any]] = {}
    meta: dict[str, Any] = {}
    warnings: list[str] = []
    results = await asyncio.gather(*[load_trend(k, force_live=force_live) for k in unique])
    for key, (trend, info, warns) in zip(unique, results):
        meta[key] = info
        warnings.extend(warns)
        if trend is not None:
            trends[key] = trend
    return trends, meta, warnings


def _week_meta(week_start: str | None, methodology: str | None) -> dict[str, Any]:
    return {
        "week_start": week_start,
        "week_label": week_label(week_start),
        "edition": f"{week_start} 에디션" if week_start else None,
        "methodology_version": methodology,
    }


async def meta_payload() -> dict[str, Any]:
    runs_res, models_res, method_res = await asyncio.gather(
        client.get("/runs", {"language": "ko", "weeks": 2}, ttl=config.SHORT_TTL_SECONDS),
        client.get("/models", {"language": "ko"}, ttl=24 * 3600),
        client.get("/methodology", {}, ttl=24 * 3600),
    )
    week_start = None
    runs = (runs_res.data or {}).get("runs", []) if isinstance(runs_res.data, dict) else []
    for run in runs:
        if run.get("status") == "completed" and run.get("scope") == "national":
            week_start = run.get("week_start")
            break
    methodology = None
    if isinstance(method_res.data, dict):
        methodology = (method_res.data.get("current") or {}).get("version")
    if not methodology and isinstance(runs_res.data, dict):
        methodology = (runs_res.data.get("meta") or {}).get("methodology_version")

    models = []
    surfaces = ((models_res.data or {}).get("models") or []) if isinstance(models_res.data, dict) else []
    for m in sorted(surfaces, key=lambda x: -(x.get("weight") or 0)):
        mid = m.get("model_id", "")
        info = trendmap.MODEL_DISPLAY.get(mid, {})
        models.append(
            {
                "model_id": mid,
                "name": m.get("name"),
                "ko": info.get("ko") or m.get("name"),
                "detail": info.get("detail") or m.get("name"),
                "weight": m.get("weight"),
                "color": info.get("color", "#8a8a8a"),
            }
        )

    return {
        "app": {"name": config.APP_NAME, "version": config.APP_VERSION},
        "genrank": {
            **_week_meta(week_start, methodology),
            "key_present": client.key_present(),
            "source": _dominant_source([runs_res.source, models_res.source, method_res.source]),
            "refreshing": bool(runs_res.refreshing or models_res.refreshing or method_res.refreshing),
            "models": models,
            "snapshot": client.snapshot_info(),
        },
        "presets": presets.list_presets(),
        "menu_categories": [
            {
                "id": c["id"],
                "label": c["label"],
                "genrank_category": c["genrank_category"],
                "genrank_label": trendmap.TREND_CATEGORIES.get(c["genrank_category"], {}).get("label", c["genrank_category"]),
                "note": c.get("note", ""),
            }
            for c in trendmap.MENU_CATEGORIES
        ],
        "trend_categories": [
            {"key": k, "label": v["label"], "name_en": v["name_en"], "group": v["group"]}
            for k, v in trendmap.TREND_CATEGORIES.items()
        ],
    }


async def analyze_payload(store: dict[str, Any], items: list[dict[str, Any]]) -> dict[str, Any]:
    items = list(items or [])[:100]
    store = dict(store or {})
    preset = presets.get_preset(store.get("preset_id") or "")
    if preset and not store.get("type_label"):
        store["type_label"] = preset["store"]["type_label"]

    menu_cats = {trendmap.MENU_CATEGORY_BY_ID.get(i.get("category"), trendmap.MENU_CATEGORY_BY_ID["dining"])["genrank_category"] for i in items}
    if not menu_cats:
        menu_cats = {"products-food-wine"}

    trends, trend_meta, warnings = await ensure_trends(sorted(menu_cats))
    analysis = analyze(store, items, trends)

    week_start = None
    methodology = None
    for info in trend_meta.values():
        week_start = week_start or info.get("week_start")
    for t in trends.values():
        methodology = methodology or t.get("methodology_version")

    copies = build_copies(store=analysis["store"], analysis=analysis, trends=trends, week_start=week_start, methodology=methodology)

    sources = [info.get("source") for info in trend_meta.values() if info.get("source")]
    return {
        "analysis": analysis,
        "trends": {k: public_trend(t) for k, t in trends.items()},
        "trend_meta": trend_meta,
        "copies": copies,
        "warnings": warnings,
        "meta": {
            **_week_meta(week_start, methodology),
            "source": _dominant_source(sources) if sources else "unknown",
            "refreshing": any(info.get("refreshing") for info in trend_meta.values()),
            "key_present": client.key_present(),
            "generated_at": time_now_iso(),
            "app_version": config.APP_VERSION,
        },
    }


def time_now_iso() -> str:
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).isoformat(timespec="seconds")


async def trends_overview() -> dict[str, Any]:
    keys = list(trendmap.TREND_CATEGORIES)
    trends, trend_meta, warnings = await ensure_trends(keys)
    week_start = None
    methodology = None
    for t in trends.values():
        week_start = week_start or t.get("week_start")
        methodology = methodology or t.get("methodology_version")
    sources = [info.get("source") for info in trend_meta.values() if info.get("source")]
    return {
        "trends": {k: public_trend(t) for k, t in trends.items()},
        "trend_meta": trend_meta,
        "warnings": warnings,
        "meta": {
            **_week_meta(week_start, methodology),
            "source": _dominant_source(sources) if sources else "unknown",
            "refreshing": any(info.get("refreshing") for info in trend_meta.values()),
        },
    }


async def verify_live() -> dict[str, Any]:
    """Force a few live GenRank calls and report their HTTP status.

    Used by `/api/genrank/status?refresh=1` and scripts/check_genrank.py to
    prove the configured key works end to end — without ever exposing it.
    """
    checks = [
        ("/runs", {"language": "ko", "weeks": 2}, "주별 실행 상태"),
        ("/models", {"language": "ko"}, "AI 6곳 패널"),
        ("/methodology", {"language": "ko"}, "방법론"),
        ("/categories/products-food-wine/rankings", {"language": "ko", "limit": 5}, "와인 순위"),
    ]
    results = []
    for path, params, label in checks:
        before_ok = client.stats["live_ok"]
        entry: dict[str, Any] = {"endpoint": path, "label": label}
        try:
            # send_etag=False asks for a fresh 200 response (not a 304 revalidation)
            res = await client.get(path, params, force_live=True, send_etag=False)
            entry.update(
                {
                    "http_status": client.stats.get("last_status_code"),
                    "source": res.source,
                    "week_start": res.week_start,
                    "ok": client.stats["live_ok"] > before_ok and res.source == "live" and client.stats.get("last_status_code") == 200,
                }
            )
            if res.degraded:
                entry["error"] = res.degraded
        except GenRankError as exc:
            entry.update({"http_status": client.stats.get("last_status_code"), "source": "error", "ok": False, "error": exc.message, "code": exc.code})
        results.append(entry)
    return {"checks": results, "status": client.status()}
