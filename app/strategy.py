"""Menu positioning matrix and concrete sales actions.

Combines the store's own cost/price data (owner-provided) with the
GenRank.com-derived AI trend fit to place every menu item in one of four
quadrants and to draft pricing, set and talking-point suggestions.
"""
from __future__ import annotations

import math
from typing import Any

from . import trendmap
from .textutil import josa
from .trend import FIT_THRESHOLD, match_item, norm_text

QUADRANTS: dict[str, dict[str, str]] = {
    "star": {"label": "스타 시그니처", "emoji": "⭐", "color": "#c2410c", "tone": "star"},
    "margin_hero": {"label": "마진 효자", "emoji": "💰", "color": "#15803d", "tone": "hero"},
    "ai_driver": {"label": "AI 유입 메뉴", "emoji": "🤖", "color": "#1d4ed8", "tone": "driver"},
    "fix": {"label": "개선 필요", "emoji": "🔧", "color": "#6b7280", "tone": "fix"},
}


def ceil_to(value: float, step: int = 500) -> int:
    return int(math.ceil(value / step) * step)


def floor_to(value: float, step: int = 500) -> int:
    return int(math.floor(value / step) * step)


def _num(value: Any, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def normalize_item(raw: dict[str, Any], index: int) -> dict[str, Any]:
    price = max(0, int(round(_num(raw.get("price")))))
    cost = raw.get("cost")
    cost_rate = raw.get("cost_rate")
    if (cost is None or cost == "") and cost_rate not in (None, ""):
        cost_val = price * _num(cost_rate) / 100.0
    else:
        cost_val = _num(cost)
    cost_val = max(0.0, cost_val)
    margin = price - cost_val
    margin_rate = (margin / price * 100.0) if price > 0 else 0.0
    cost_rate_val = (cost_val / price * 100.0) if price > 0 else 0.0
    category = raw.get("category") if raw.get("category") in trendmap.MENU_CATEGORY_BY_ID else "dining"
    return {
        "id": str(raw.get("id") or f"m{index + 1}"),
        "name": str(raw.get("name") or "").strip() or f"메뉴 {index + 1}",
        "category": category,
        "category_label": trendmap.MENU_CATEGORY_BY_ID[category]["label"],
        "genrank_category": trendmap.MENU_CATEGORY_BY_ID[category]["genrank_category"],
        "price": price,
        "cost": int(round(cost_val)),
        "cost_rate": round(cost_rate_val, 1),
        "margin_krw": int(round(margin)),
        "margin_rate": round(margin_rate, 1),
        "signature": bool(raw.get("signature")),
    }


def _price_action(item: dict[str, Any], target_rate: float) -> dict[str, Any]:
    price, cost, rate = item["price"], item["cost"], item["margin_rate"]
    if price <= 0:
        return {"type": "warn", "title": "판매가를 입력해 주세요", "detail": "판매가와 원가를 넣어야 마진을 계산할 수 있어요."}
    if rate >= target_rate:
        gap = rate - target_rate
        return {
            "type": "hold",
            "title": f"현재 가격 유지 — 마진율 {rate:.1f}%",
            "detail": f"목표 마진율 {target_rate:.0f}%보다 {gap:.1f}%p 높습니다. 가격을 그대로 두고 노출만 늘리세요.",
        }
    raw_price = cost / (1 - target_rate / 100.0) if target_rate < 100 else price
    suggested = max(price + 500, ceil_to(raw_price, 500))
    increase_pct = (suggested - price) / price * 100.0 if price else 0.0
    max_cost = int(math.floor(price * (1 - target_rate / 100.0)))
    new_margin_rate = (suggested - cost) / suggested * 100.0 if suggested else 0.0
    if increase_pct <= 20:
        return {
            "type": "price",
            "title": f"가격 인상안 {price:,} → {suggested:,}원 (+{increase_pct:.1f}%)",
            "detail": (
                f"원가는 그대로 두고 목표 마진율 {target_rate:.0f}%를 맞추는 가격입니다. "
                f"새 마진율 {new_margin_rate:.1f}%, 마진 {suggested - cost:,}원 "
                f"(+{int(suggested - cost - item['margin_krw']):,}원)."
            ),
            "from": price,
            "to": suggested,
            "increase_pct": round(increase_pct, 1),
            "new_margin_rate": round(new_margin_rate, 1),
        }
    cut = cost - max_cost
    return {
        "type": "cost",
        "title": f"원가 점검 — {max_cost:,}원 이하로",
        "detail": (
            f"가격 {price:,}원을 유지하려면 원가를 {cost:,}원에서 {cut:,}원(-{cut / cost * 100 if cost else 0:.0f}%) 줄여야 "
            f"목표 마진율 {target_rate:.0f}%에 닿습니다. 가격 인상안은 {suggested:,}원(+{increase_pct:.0f}%)이라 부담이 큽니다."
        ),
        "max_cost": max_cost,
        "cut_krw": cut,
    }


def _short_evidence(evidence: dict[str, Any] | None, trend: dict[str, Any]) -> str:
    if not evidence:
        return "GenRank 키워드 매칭 없음 — 카테고리 활성도만 반영"
    if evidence["type"] == "entity":
        rank = evidence.get("rank")
        base = f"GenRank {trend['label']} {rank}위 '{evidence['name']}'"
        if evidence.get("mention_rate") is not None:
            base += f" · 6 AI 언급 {evidence['mentions']}/{evidence['trials']} ({evidence['mention_rate'] * 100:.0f}%)"
        return base
    if evidence["type"] == "answer":
        return (
            f"AI 답변 6곳 중 {evidence['ai_mentions']}곳이 '{evidence['token']}' 언급 "
            f"('{evidence.get('question') or ''}')"
        )
    if evidence["type"] == "question":
        return f"GenRank 질문 '{evidence['text']}'에 '{', '.join(evidence['matched_tokens'])}' 포함"
    return "GenRank 키워드 매칭 없음"


def _pitch_line(item: dict[str, Any], evidence: dict[str, Any] | None, trend: dict[str, Any]) -> str:
    if evidence:
        if evidence["type"] == "entity":
            rank = evidence.get("rank")
            name = evidence["name"]
            tokens = evidence.get("matched_tokens") or []
            rank_txt = f"GenRank {trend['label']} {rank}위" if rank else f"AI 답변 언급 '{name}'"
            contained = len(norm_text(name)) >= 4 and norm_text(name) in norm_text(item["name"])
            if contained:
                if rank and rank <= 3:
                    return f"{rank_txt} '{name}' — AI 손님이 가장 많이 언급한 메뉴"
                return f"{rank_txt} '{name}' — 지금 이 자리에서"
            token = tokens[0] if tokens else ""
            return f"{rank_txt} '{name}'와 같은 '{token}' 계열"
        if evidence["type"] == "answer":
            token = evidence["token"]
            return f"AI 답변 6곳 중 {evidence['ai_mentions']}곳이 '{token}'{josa(token, '을', '를')} 언급"
        if evidence["type"] == "question":
            text = evidence["text"] or ""
            token = (evidence["matched_tokens"] or [""])[0]
            return f"AI에게 '{text}'{josa(text, '을', '를')} 물으면 '{token}' 메뉴가 먼저 나옵니다"
    if item["signature"]:
        return f"{trend['label']} · 사장님 대표 메뉴"
    return f"{trend['label']} 메뉴"


def _pop_pitch(item: dict[str, Any], evidence: dict[str, Any] | None, trend: dict[str, Any]) -> str:
    """Short one-liner for the printed POP / summary card (<= ~40 chars)."""
    if evidence:
        if evidence["type"] == "entity":
            rank = evidence.get("rank")
            name = evidence["name"]
            tokens = evidence.get("matched_tokens") or []
            rank_txt = f"GenRank {trend['label']} {rank}위" if rank else "AI 답변 추천"
            contained = len(norm_text(name)) >= 4 and norm_text(name) in norm_text(item["name"])
            if contained:
                return f"{rank_txt} '{name}'"
            token = tokens[0] if tokens else ""
            return f"{rank_txt} '{name}'와 같은 '{token}' 계열"
        if evidence["type"] == "answer":
            return f"AI 답변 6곳 중 {evidence['ai_mentions']}곳이 '{evidence['token']}' 언급"
        if evidence["type"] == "question":
            token = (evidence["matched_tokens"] or [""])[0]
            return f"AI에게 '{token}'{josa(token, '을', '를')} 물으면 먼저 나오는 메뉴"
    if item["signature"]:
        return f"{trend['label']} · 사장님 대표 메뉴"
    return f"{trend['label']} 메뉴"


def _make_set(driver: dict[str, Any], anchor: dict[str, Any], target_rate: float) -> dict[str, Any]:
    bundle = driver["price"] + anchor["price"]
    cost = driver["cost"] + anchor["cost"]
    if bundle <= 0:
        return {"ok": False}
    required = ceil_to(cost / (1 - target_rate / 100.0), 500) if target_rate < 100 else bundle
    attractive = floor_to(bundle * 0.93, 500)
    set_price = max(required, attractive)
    ok = set_price <= bundle
    margin = set_price - cost
    margin_rate = margin / set_price * 100.0 if set_price else 0.0
    discount = round((1 - set_price / bundle) * 100.0, 1) if bundle else 0.0
    return {
        "ok": ok and set_price > 0,
        "driver": {"id": driver["id"], "name": driver["name"], "price": driver["price"], "fit_score": driver["fit_score"]},
        "anchor": {"id": anchor["id"], "name": anchor["name"], "price": anchor["price"], "margin_rate": anchor["margin_rate"], "quadrant": anchor["quadrant"]},
        "bundle_price": bundle,
        "set_price": set_price,
        "discount_pct": max(0.0, discount),
        "set_cost": cost,
        "set_margin_krw": margin,
        "set_margin_rate": round(margin_rate, 1),
        "label": f"{driver['name']} + {anchor['name']} 세트 {set_price:,}원",
        "detail": (
            f"단품 합계 {bundle:,}원 → 세트 {set_price:,}원"
            + (f" ({discount:.0f}%↓)" if discount > 0 else "")
            + f" · 세트 원가 {cost:,}원, 마진 {margin:,}원({margin_rate:.1f}%)"
        ),
    }


def analyze(store: dict[str, Any], items_in: list[dict[str, Any]], trends: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Place every menu item on the margin × AI-fit matrix."""
    store = dict(store or {})
    store.setdefault("name", "우리 매장")
    store.setdefault("type_label", "음식점")
    store.setdefault("region", "")
    store.setdefault("tagline", "")

    items = [normalize_item(raw, i) for i, raw in enumerate(items_in or [])]

    target = _num(store.get("target_margin_rate"), 0.0)
    if target <= 0 or target >= 100:
        rates = sorted(i["margin_rate"] for i in items) or [65.0]
        mid = len(rates) // 2
        target = round((rates[mid] if len(rates) % 2 else (rates[mid - 1] + rates[mid]) / 2), 1)
        store["target_margin_rate"] = target
        margin_source = "median"
    else:
        margin_source = "store_target"
    target = float(target)

    for item in items:
        cat_key = item["genrank_category"]
        trend = trends.get(cat_key)
        if trend is None:
            item.update(
                {
                    "fit_score": None,
                    "fit_breakdown": None,
                    "match": 0.0,
                    "trend_evidence": None,
                    "best_evidence": None,
                    "quadrant": "unknown",
                    "quadrant_label": "데이터 없음",
                    "quadrant_emoji": "❔",
                    "quadrant_color": "#9ca3af",
                    "pitch_line": "",
                    "evidence_summary": "GenRank 데이터를 불러오지 못했습니다.",
                    "actions": [_price_action(item, target)],
                    "trend": None,
                }
            )
            continue

        matched = match_item(item, trend)
        high_margin = item["margin_rate"] >= target
        high_fit = matched["fit_score"] >= FIT_THRESHOLD
        if high_margin and high_fit:
            quadrant = "star"
        elif high_margin and not high_fit:
            quadrant = "margin_hero"
        elif (not high_margin) and high_fit:
            quadrant = "ai_driver"
        else:
            quadrant = "fix"

        best = matched["best_evidence"]
        pitch_line = _pitch_line(item, best, trend)
        pop_pitch = _pop_pitch(item, best, trend)
        evidence_summary = _short_evidence(best, trend)
        item["pitch_line"] = pitch_line
        item["pop_pitch"] = pop_pitch
        item["evidence_summary"] = evidence_summary
        item.update(
            {
                "fit_score": matched["fit_score"],
                "fit_breakdown": matched["fit_breakdown"],
                "match": matched["match"],
                "tokens": matched["tokens"],
                "trend_evidence": matched["evidence"],
                "best_evidence": best,
                "quadrant": quadrant,
                "quadrant_label": QUADRANTS[quadrant]["label"],
                "quadrant_emoji": QUADRANTS[quadrant]["emoji"],
                "quadrant_color": QUADRANTS[quadrant]["color"],
                "actions": _actions_for(item, quadrant, best, trend, target),
                "trend": {
                    "key": trend["key"],
                    "label": trend["label"],
                    "week_start": trend["week_start"],
                    "leader": (trend.get("rankings") or [{}])[0],
                    "base_score": trend["metrics"]["base_score"],
                },
            }
        )

    # ---------------------------------------------------------- portfolio
    quadrant_counts = {q: 0 for q in QUADRANTS}
    quadrant_counts["unknown"] = 0
    for item in items:
        quadrant_counts[item["quadrant"]] = quadrant_counts.get(item["quadrant"], 0) + 1

    rated = [i for i in items if i["fit_score"] is not None]
    avg_margin = round(sum(i["margin_rate"] for i in items) / len(items), 1) if items else 0.0
    avg_fit = round(sum(i["fit_score"] for i in rated) / len(rated), 1) if rated else 0.0

    # set suggestions: AI 유입 메뉴 (driver) × 고마진 메뉴 (anchor)
    drivers = sorted([i for i in rated if i["quadrant"] == "ai_driver"], key=lambda i: (-i["fit_score"], -i["price"]))
    anchors = sorted(
        [i for i in rated if i["quadrant"] in ("star", "margin_hero")],
        key=lambda i: (-i["margin_krw"], -i["margin_rate"]),
    )
    set_suggestions: list[dict[str, Any]] = []
    used_anchors: set[str] = set()
    for driver in drivers:
        best_combo = None
        for anchor in anchors:
            if anchor["id"] == driver["id"]:
                continue
            combo = _make_set(driver, anchor, target)
            if not combo.get("ok"):
                continue
            cross_bonus = 1 if anchor["category"] != driver["category"] else 0
            reuse_penalty = 1 if anchor["id"] in used_anchors else 0
            key = (cross_bonus - reuse_penalty, combo["set_margin_krw"])
            if best_combo is None or key > best_combo[0]:
                best_combo = (key, combo)
        if best_combo:
            combo = best_combo[1]
            used_anchors.add(combo["anchor"]["id"])
            set_suggestions.append(combo)
        if len(set_suggestions) >= 3:
            break

    priority_actions: list[dict[str, Any]] = []
    for item in sorted(drivers, key=lambda i: -i["fit_score"])[:2]:
        act = item["actions"][0]
        priority_actions.append(
            {
                "kind": "ai_driver",
                "item_id": item["id"],
                "item_name": item["name"],
                "title": f"AI 유입 메뉴 '{item['name']}' — {act['title']}",
                "detail": act["detail"],
                "badge": "🤖 AI 유입",
            }
        )
    if set_suggestions:
        combo = set_suggestions[0]
        priority_actions.append(
            {
                "kind": "set",
                "item_id": combo["driver"]["id"],
                "item_name": combo["driver"]["name"],
                "title": f"세트 제안 — {combo['label']}",
                "detail": combo["detail"],
                "badge": "🍽️ 세트",
            }
        )
    fix_items = sorted([i for i in items if i["quadrant"] == "fix"], key=lambda i: i["margin_rate"])[:1]
    for item in fix_items:
        act = item["actions"][0]
        priority_actions.append(
            {
                "kind": "fix",
                "item_id": item["id"],
                "item_name": item["name"],
                "title": f"개선 필요 '{item['name']}' — {act['title']}",
                "detail": act["detail"],
                "badge": "🔧 개선",
            }
        )
    star_sig = [i for i in items if i["quadrant"] == "star" and i["signature"]]
    if star_sig:
        top = sorted(star_sig, key=lambda i: -i["fit_score"])[0]
        priority_actions.append(
            {
                "kind": "star",
                "item_id": top["id"],
                "item_name": top["name"],
                "title": f"스타 시그니처 '{top['name']}' — POP·소개 문구 1순위",
                "detail": f"마진율 {top['margin_rate']}% + AI 적합도 {top['fit_score']}점. {top['pitch_line']}",
                "badge": "⭐ 스타",
            }
        )

    top_fit = max(rated, key=lambda i: i["fit_score"]) if rated else None
    best_margin = max(items, key=lambda i: i["margin_krw"]) if items else None

    used_categories = []
    for item in items:
        if item["genrank_category"] not in used_categories:
            used_categories.append(item["genrank_category"])

    return {
        "store": store,
        "target_margin_rate": target,
        "margin_source": margin_source,
        "fit_threshold": FIT_THRESHOLD,
        "items": items,
        "set_suggestions": set_suggestions,
        "summary": {
            "item_count": len(items),
            "avg_margin_rate": avg_margin,
            "avg_fit_score": avg_fit,
            "signature_count": sum(1 for i in items if i["signature"]),
            "quadrant_counts": quadrant_counts,
            "top_fit": {"id": top_fit["id"], "name": top_fit["name"], "fit_score": top_fit["fit_score"]} if top_fit else None,
            "best_margin": {"id": best_margin["id"], "name": best_margin["name"], "margin_krw": best_margin["margin_krw"]} if best_margin else None,
            "priority_actions": priority_actions[:5],
            "used_categories": [c for c in used_categories if c in trends],
        },
    }


def _actions_for(
    item: dict[str, Any],
    quadrant: str,
    evidence: dict[str, Any] | None,
    trend: dict[str, Any],
    target_rate: float,
) -> list[dict[str, Any]]:
    price_action = _price_action(item, target_rate)
    actions: list[dict[str, Any]] = []

    if quadrant == "star":
        if not item["signature"]:
            actions.append(
                {
                    "type": "signature",
                    "title": "시그니처로 등록",
                    "detail": "마진과 AI 적합도를 모두 갖췄습니다. 대표 메뉴 배지와 POP·소개 문구 1순위로 올리세요.",
                }
            )
        actions.append(price_action)
        actions.append(
            {
                "type": "pitch",
                "title": "추천 멘트",
                "detail": f"\"{item['pitch_line']}\"",
            }
        )
    elif quadrant == "margin_hero":
        actions.append(
            {
                "type": "set",
                "title": "세트·추천의 조연 1순위",
                "detail": "마진은 좋지만 AI 키워드 노출이 적습니다. AI 유입 메뉴와 묶어 세트 마진을 끌어올리세요.",
            }
        )
        actions.append(price_action)
    elif quadrant == "ai_driver":
        if not item["signature"]:
            actions.append(
                {
                    "type": "visibility",
                    "title": "AI 손님이 먼저 찾는 메뉴 — 상단 노출",
                    "detail": f"{item['evidence_summary']}. POP·소개 문구 최상단과 추천 멘트에 배치하세요.",
                }
            )
        actions.append(price_action)
        actions.append(
            {
                "type": "pitch",
                "title": "추천 멘트",
                "detail": f"\"{item['pitch_line']}\"",
            }
        )
    else:  # fix
        actions.append(price_action)
        actions.append(
            {
                "type": "review",
                "title": "메뉴 정리 검토",
                "detail": "마진과 AI 키워드 근거가 모두 약합니다. 레시피·가격을 고치거나 시즌 메뉴로 교체하는 후보입니다.",
            }
        )
    return actions
