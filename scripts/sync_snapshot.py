#!/usr/bin/env python3
"""Fetch a week's GenRank.com v2 responses into data/snapshot/.

The snapshot is a small, curated slice (13 F&B categories + one
representative question each + models/runs/methodology). It lets the app
run without a key — or keep working when a quota is spent — and shows
exactly which numbers the UI displays.

Usage:
    python scripts/sync_snapshot.py            # refresh everything live
    python scripts/sync_snapshot.py --no-results
    python scripts/sync_snapshot.py --only products-food-wine
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import config, trendmap  # noqa: E402
from app.genrank import GenRankClient, cache_key, utc_now_iso  # noqa: E402

RANKINGS_LIMIT = 20
MATRIX_LIMIT = 10
RUNS_WEEKS = 2


def _pick_question(category_key: str, questions: list[dict[str, Any]]) -> dict[str, Any] | None:
    active = [q for q in questions if q.get("status", "active") == "active"]
    if not active:
        return None
    preferred = trendmap.REPRESENTATIVE_QUESTION.get(category_key)
    if preferred:
        for q in active:
            if q.get("slug") == preferred:
                return q
    return active[0]


async def sync(force: bool, include_results: bool, only: list[str] | None) -> int:
    client = GenRankClient()
    snapshot_dir = config.SNAPSHOT_DIR
    snapshot_dir.mkdir(parents=True, exist_ok=True)

    entries: dict[str, str] = {}
    manifest_extra: dict[str, Any] = {}
    failures: list[str] = []

    async def grab(path: str, params: dict[str, Any], ttl: float | None = None):
        try:
            res = await client.get(path, params, ttl=ttl, force_live=force)
        except Exception as exc:  # noqa: BLE001
            failures.append(f"{path} {params}: {getattr(exc, 'message', exc)}")
            print(f"  ! 실패 {path} {params}: {getattr(exc, 'message', exc)}")
            return None
        key = cache_key(path, {**params, "language": config.GENRANK_LANGUAGE})
        record = {
            "cache_key": key,
            "endpoint": path,
            "params": {**params, "language": config.GENRANK_LANGUAGE},
            "week_start": res.week_start,
            "fetched_at": utc_now_iso(),
            "fetched_at_epoch": res.fetched_at,
            "source": res.source,
            "data": res.data,
        }
        filename = f"{key}.json"
        (snapshot_dir / filename).write_text(json.dumps(record, ensure_ascii=False), encoding="utf-8")
        entries[key] = filename
        print(f"  · {path} [{res.source}] week={res.week_start}")
        return res.data

    print(f"GenRank 스냅샷 동기화 시작 (force_live={force}, key_present={client.key_present()})")
    t0 = time.time()

    runs = await grab("/runs", {"language": "ko", "weeks": RUNS_WEEKS}, ttl=config.SHORT_TTL_SECONDS)
    models = await grab("/models", {"language": "ko"}, ttl=24 * 3600)
    methodology = await grab("/methodology", {}, ttl=24 * 3600)

    week_start = None
    if isinstance(runs, dict):
        completed = [r for r in runs.get("runs", []) if r.get("status") == "completed" and r.get("scope") == "national"]
        if completed:
            week_start = completed[0].get("week_start")
    manifest_extra["runs_week_start"] = week_start
    if isinstance(models, dict):
        manifest_extra["models"] = [
            {"model_id": m.get("model_id"), "name": m.get("name"), "weight": m.get("weight")}
            for m in models.get("models", [])
        ]

    keys = list(trendmap.TREND_CATEGORIES)
    if only:
        keys = [k for k in keys if k in only]

    for cat_key in keys:
        print(f"[{cat_key}]")
        rankings = await grab(f"/categories/{cat_key}/rankings", {"language": "ko", "limit": RANKINGS_LIMIT})
        await grab(f"/categories/{cat_key}/matrix", {"language": "ko", "limit": MATRIX_LIMIT})
        questions = await grab(f"/categories/{cat_key}/questions", {"language": "ko"})
        if not include_results or not isinstance(questions, dict):
            continue
        question = _pick_question(cat_key, questions.get("questions", []))
        if question and question.get("slug"):
            await grab(f"/questions/{question['slug']}/results", {"language": "ko"})
            manifest_extra.setdefault("questions", {})[cat_key] = question["slug"]
        _ = rankings

    if week_start:
        manifest_extra["week_start"] = week_start
    elif manifest_extra.get("runs_week_start"):
        manifest_extra["week_start"] = manifest_extra["runs_week_start"]

    # merge with existing manifest entries for categories not re-synced
    manifest_path = snapshot_dir / "manifest.json"
    old_entries: dict[str, str] = {}
    if manifest_path.exists():
        try:
            old = json.loads(manifest_path.read_text(encoding="utf-8"))
            old_entries = old.get("entries", {})
        except ValueError:
            old_entries = {}
    merged_entries = {**old_entries, **entries}
    manifest = {
        "source": "GenRank.com API v2",
        "week_start": manifest_extra.get("week_start"),
        "generated_at": utc_now_iso(),
        "methodology_version": (methodology or {}).get("current", {}).get("version") if isinstance(methodology, dict) else None,
        "categories": keys,
        "questions": manifest_extra.get("questions", {}),
        "models": manifest_extra.get("models", []),
        "entries": dict(sorted(merged_entries.items())),
        "stats": {
            "live_ok": client.stats["live_ok"],
            "live_calls": client.stats["live_calls"],
            "errors": client.stats["errors"],
            "last_status_code": client.stats["last_status_code"],
            "last_error": client.stats["last_error"],
        },
        "quota": client.quota,
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"완료: {len(entries)}개 파일, {time.time() - t0:.1f}s, "
        f"live_ok={client.stats['live_ok']}, errors={client.stats['errors']}, week={manifest['week_start']}, "
        f"methodology={manifest['methodology_version']}"
    )
    if failures:
        print("실패 목록:")
        for f in failures:
            print("  -", f)
        return 1
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-force", action="store_true", help="캐시가 신선하면 캐시를 그대로 씁니다.")
    parser.add_argument("--no-results", action="store_true", help="질문별 6 AI 답변(results)은 건너뜁니다.")
    parser.add_argument("--only", default="", help="쉼표로 구분한 카테고리 key만 동기화합니다.")
    args = parser.parse_args()
    only = [s.strip() for s in args.only.split(",") if s.strip()] or None
    return asyncio.run(sync(force=not args.no_force, include_results=not args.no_results, only=only))


if __name__ == "__main__":
    raise SystemExit(main())
