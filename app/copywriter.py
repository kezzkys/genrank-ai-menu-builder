"""One-click copy for Naver Place, delivery apps, and Instagram.

Every text that quotes GenRank.com numbers carries the source line
(`출처: GenRank.com` + week + methodology) as the terms require.
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from .textutil import josa

# Short, hashtag-friendly words for GenRank categories.
CATEGORY_HASHTAGS = {
    "products-food-wine": "와인",
    "products-food-spirits": "위스키",
    "products-food-beer": "맥주",
    "products-food-makgeolli": "막걸리",
    "products-food-coffee": "커피",
    "products-food-tea": "차",
    "places-cafes": "카페",
    "services-restaurant-brands": "외식",
    "places-dining": "맛집",
    "places-dining-korean": "한식",
    "places-dining-western": "양식",
    "places-dining-japanese": "일식",
    "places-dining-chinese": "중식",
}


def week_label(week_start: str | None) -> str:
    if not week_start:
        return ""
    try:
        # GenRank weeks start on Sunday; the ISO week of the following
        # Monday matches GenRank's own week numbering (2026-12-20 -> 2026-52주).
        d = date.fromisoformat(week_start) + timedelta(days=1)
        iso = d.isocalendar()
        return f"{iso.year}-{iso.week:02d}주"
    except ValueError:
        return week_start


def edition_text(week_start: str | None) -> str:
    if not week_start:
        return ""
    return f"{week_label(week_start)} · {week_start} 에디션"


def source_line(week_start: str | None, methodology: str | None) -> str:
    parts = ["출처: GenRank.com"]
    if week_start:
        parts.append(edition_text(week_start))
    if methodology:
        parts.append(f"방법론 v{methodology}")
    return " · ".join(parts)


def _top_picks(analysis: dict[str, Any], limit: int = 3) -> list[dict[str, Any]]:
    rated = [i for i in analysis["items"] if i.get("fit_score") is not None]
    matched = [i for i in rated if i.get("best_evidence")]
    pool = matched or rated
    return sorted(pool, key=lambda i: (-i["fit_score"], -i["margin_krw"]))[:limit]


def _signatures(analysis: dict[str, Any], limit: int = 3) -> list[dict[str, Any]]:
    sigs = [i for i in analysis["items"] if i["signature"]]
    return sorted(sigs, key=lambda i: (-(i.get("fit_score") or 0), -i["margin_krw"]))[:limit]


def _trend_sentence(trends: dict[str, dict[str, Any]], used: list[str], limit: int = 2) -> str:
    clauses = []
    for key in used[:limit]:
        t = trends.get(key)
        if not t or not t.get("rankings"):
            continue
        leader = t["rankings"][0]
        clause = f"'{t['label']}' 카테고리 1위는 '{leader['name']}'({leader['score']}점)"
        if leader.get("delta"):
            sign = "▲" if leader["delta"] > 0 else "▼"
            clause += f", 지난주 대비 {sign}{abs(leader['delta'])}"
        clauses.append(clause)
    if not clauses:
        return ""
    return "GenRank.com 이번 주 AI 추천 순위에서 " + ", ".join(clauses) + "입니다."


def _hashtags(store: dict[str, Any], analysis: dict[str, Any], trends: dict[str, dict[str, Any]]) -> str:
    tags: list[str] = []
    type_label = (store.get("type_label") or "").replace(" ", "").replace("·", "")
    if type_label:
        tags.append(type_label)
    region = (store.get("region") or "").replace(" ", "")
    if region:
        tags.append(region)
        if len(region) >= 3:
            tags.append(region[:2])
    for key in analysis["summary"].get("used_categories", [])[:4]:
        label = CATEGORY_HASHTAGS.get(key)
        if label and label not in tags:
            tags.append(label)
    for extra in ("GenRank", "AI손님메뉴판", "메뉴추천"):
        if extra not in tags:
            tags.append(extra)
    seen: list[str] = []
    for t in tags:
        if t and t not in seen:
            seen.append(t)
    return " ".join(f"#{t}" for t in seen)


def build_copies(
    store: dict[str, Any],
    analysis: dict[str, Any],
    trends: dict[str, dict[str, Any]],
    week_start: str | None,
    methodology: str | None,
) -> dict[str, dict[str, Any]]:
    name = store.get("name") or "우리 매장"
    tagline = store.get("tagline") or ""
    region = store.get("region") or ""
    type_label = store.get("type_label") or ""
    used = analysis["summary"].get("used_categories", [])
    picks = _top_picks(analysis)
    sigs = _signatures(analysis)
    trend_sentence = _trend_sentence(trends, used)
    src = source_line(week_start, methodology)
    wl = week_label(week_start)

    # ------------------------------------------------------ Naver Place
    naver_lines = [f"{name} | {tagline}" if tagline else name]
    if region or type_label:
        naver_lines.append(" · ".join(x for x in [region, type_label] if x))
    naver_lines.append("")
    if trend_sentence:
        naver_lines.append(trend_sentence)
    naver_lines.append(f"{name}에서는 AI 손님이 먼저 찾는 메뉴를 중심으로 한 잔과 한 접시를 준비했습니다.")
    if picks:
        naver_lines.append("")
        naver_lines.append("✦ AI 손님이 먼저 찾는 메뉴")
        for item in picks:
            naver_lines.append(f"· {item['name']} {item['price']:,}원 — {item['pitch_line']}")
    if sigs:
        naver_lines.append("")
        naver_lines.append("✦ 대표 메뉴")
        for item in sigs:
            naver_lines.append(f"· {item['name']} {item['price']:,}원")
    naver_lines.append("")
    visit_place = type_label or "한 잔"
    naver_lines.append(
        f"{region + '에서 ' if region else ''}{visit_place}{josa(visit_place, '을', '를')} 찾는다면, {name}에서 만나요."
    )
    naver_lines.append(src)
    naver_text = "\n".join(line for line in naver_lines if line is not None).strip()

    # ------------------------------------------------------ delivery app
    delivery_lines = [f"[{name}] {tagline}".strip(), ""]
    if trend_sentence:
        delivery_lines.append(trend_sentence)
    if sigs:
        delivery_lines.append("대표 메뉴: " + ", ".join(f"{i['name']} {i['price']:,}원" for i in sigs))
    delivery_lines.append("")
    delivery_lines.append("[메뉴 소개]")
    for item in analysis["items"]:
        pitch = item.get("pitch_line") or item.get("category_label") or ""
        delivery_lines.append(f"· {item['name']} {item['price']:,}원 — {pitch}")
    delivery_lines.append("")
    delivery_lines.append("주문 전 참고: GenRank.com AI 추천 순위는 품질·판매량 순위가 아닙니다.")
    delivery_lines.append(src)
    delivery_text = "\n".join(delivery_lines).strip()

    # ------------------------------------------------------ Instagram
    emoji = "🍽️"
    if "와인" in type_label or "바" in type_label:
        emoji = "🍷"
    elif "카페" in type_label or "브런치" in type_label:
        emoji = "🥐"
    elif "이자카야" in type_label or "다이닝" in type_label:
        emoji = "🏮"
    ig_lines = [f"{emoji} {name}", tagline, ""]
    if trend_sentence:
        ig_lines.append(trend_sentence)
    if picks:
        ig_lines.append("")
        ig_lines.append("🤖 AI 손님이 먼저 찾는 메뉴")
        for item in picks:
            ig_lines.append(f"✦ {item['name']} {item['price']:,}원")
            ig_lines.append(f"  {item['pitch_line']}")
    if sigs:
        ig_lines.append("")
        ig_lines.append("⭐ 대표 메뉴: " + " / ".join(i["name"] for i in sigs))
    if region:
        ig_lines.append("")
        ig_lines.append(f"📍 {region}")
    ig_lines.append("")
    ig_lines.append(_hashtags(store, analysis, trends))
    ig_lines.append(f"{src}" + (f" · {wl}" if wl and wl not in src else ""))
    insta_text = "\n".join(line for line in ig_lines if line is not None).strip()

    return {
        "naver_place": {"label": "네이버 플레이스 소개", "text": naver_text},
        "delivery_app": {"label": "배달앱 가게·메뉴 소개", "text": delivery_text},
        "instagram": {"label": "인스타그램 캡션", "text": insta_text},
    }
