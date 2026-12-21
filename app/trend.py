"""Turn GenRank.com v2 responses into menu-level trend signals.

All numbers shown to the user come from GenRank API fields (rank, score,
previous_rank, mentions, trials, weights, response entities). The only
computed number is the app's own ``fit_score`` (0-100) — clearly labelled
as an app-derived index, never as a GenRank.com score.
"""
from __future__ import annotations

import math
import re
from collections import Counter
from typing import Any

from . import trendmap

# Scales used by the app-derived fit score. Documented on the /data page
# and in the README so the calculation is fully transparent.
MENTION_RATE_FULL = 0.20  # top-10 mention rate that counts as 100% attention
MAX_QUESTION_COUNT = 26  # biggest F&B category in the curated set
FIT_BASE_WEIGHT = 0.5
FIT_MATCH_WEIGHT = 50.0
FIT_THRESHOLD = 55.0

# Words that describe a whole category rather than a specific item. They are
# ignored when looking for a keyword match, because an AI answer that talks
# about "cafe" or "whisky" says nothing about a particular menu item.
GENERIC_TOKENS = {
    "카페", "디저트", "베이커리", "빵", "커피", "차", "티", "와인", "위스키",
    "증류주", "칵테일", "맥주", "전통주", "사케", "양식", "일식", "중식", "한식",
    "분식", "패스트푸드", "브런치", "식당", "레스토랑", "음료", "주류", "메뉴", "요리",
}


def clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


def norm_text(text: str | None) -> str:
    return re.sub(r"[^0-9a-z가-힣]+", "", (text or "").lower())


# ------------------------------------------------------------- normalise
def normalize_trend(cat_key: str, raw: dict[str, Any]) -> dict[str, Any]:
    """Build the app's normalised view of one GenRank category."""
    meta = trendmap.TREND_CATEGORIES.get(cat_key, {})
    rank_data = raw.get("rankings") or {}
    matrix_data = raw.get("matrix") or {}
    q_data = raw.get("questions") or {}
    res_data = raw.get("results")

    cat_info = rank_data.get("category") or {}

    rankings: list[dict[str, Any]] = []
    for row in (rank_data.get("rankings") or [])[:20]:
        prev = row.get("previous_rank")
        rank = row.get("rank")
        delta = (prev - rank) if (prev is not None and rank is not None) else None
        rankings.append(
            {
                "rank": rank,
                "name": row.get("name"),
                "slug": row.get("slug"),
                "score": round(float(row.get("score") or 0), 1),
                "previous_rank": prev,
                "delta": delta,
            }
        )

    top10 = [r for r in rankings[:10] if r["delta"] is not None]
    risers = sorted([r for r in top10 if (r["delta"] or 0) > 0], key=lambda r: -r["delta"])[:3]
    fallers = sorted([r for r in top10 if (r["delta"] or 0) < 0], key=lambda r: r["delta"])[:3]

    surfaces = []
    for s in matrix_data.get("surfaces") or []:
        mid = s.get("model_id", "")
        info = trendmap.MODEL_DISPLAY.get(mid, {})
        surfaces.append(
            {
                "model_id": mid,
                "name": s.get("name"),
                "ko": info.get("ko") or s.get("name") or mid,
                "detail": info.get("detail") or s.get("name") or mid,
                "weight": s.get("weight"),
                "color": info.get("color", "#8a8a8a"),
            }
        )

    matrix_rows = []
    for row in (matrix_data.get("rows") or [])[:10]:
        cells = row.get("cells") or []
        total = row.get("total") or {}
        trials = total.get("trials") or sum(c.get("trials") or 0 for c in cells)
        mentions = total.get("mentions") or sum(c.get("mentions") or 0 for c in cells)
        ai_count = sum(1 for c in cells if (c.get("mentions") or 0) > 0)
        matrix_rows.append(
            {
                "rank": row.get("rank"),
                "name": row.get("name"),
                "slug": row.get("slug"),
                "mentions": mentions,
                "trials": trials,
                "mention_rate": round(mentions / trials, 4) if trials else 0.0,
                "ai_count": ai_count,
                "cells": [
                    {
                        "model_id": c.get("model_id"),
                        "ko": trendmap.model_ko(c.get("model_id", "")),
                        "mentions": c.get("mentions") or 0,
                        "trials": c.get("trials") or 0,
                    }
                    for c in cells
                ],
            }
        )

    questions = []
    for q in q_data.get("questions") or []:
        rank_info = q.get("rank") or {}
        questions.append(
            {
                "slug": q.get("slug"),
                "text": q.get("text"),
                "intent": q.get("intent"),
                "topic": q.get("topic"),
                "status": q.get("status"),
                "rank_score": rank_info.get("score"),
            }
        )

    result = None
    if isinstance(res_data, dict) and res_data.get("responses"):
        models = []
        for m in res_data.get("models") or []:
            mid = m.get("model_id", "")
            info = trendmap.MODEL_DISPLAY.get(mid, {})
            models.append(
                {
                    "model_id": mid,
                    "name": m.get("name"),
                    "ko": info.get("ko") or m.get("name") or mid,
                    "detail": info.get("detail") or m.get("name") or mid,
                    "weight": m.get("weight"),
                    "color": info.get("color", "#8a8a8a"),
                }
            )
        model_ko = {m["model_id"]: m["ko"] for m in models}

        responses = []
        for resp in res_data.get("responses") or []:
            mid = resp.get("model_id", "")
            ents = sorted(
                [e for e in (resp.get("entities") or []) if e.get("name")],
                key=lambda e: (e.get("rank") if e.get("rank") is not None else 99),
            )
            first = ents[0] if ents else None
            text = (resp.get("response_text") or "").strip()
            responses.append(
                {
                    "model_id": mid,
                    "ko": model_ko.get(mid) or trendmap.model_ko(mid),
                    "first_pick": first.get("name") if first else None,
                    "first_rank": first.get("rank") if first else None,
                    "entities": [{"name": e["name"], "rank": e.get("rank")} for e in ents[:8]],
                    "snippet": _snippet(text),
                    "text": text,
                }
            )

        tally = Counter(r["first_pick"] for r in responses if r["first_pick"])
        first_pick_tally = []
        for name, votes in tally.most_common():
            first_pick_tally.append(
                {
                    "name": name,
                    "votes": votes,
                    "models": [r["ko"] for r in responses if r["first_pick"] == name],
                }
            )

        answer_counter: Counter[str] = Counter()
        best_rank: dict[str, int] = {}
        models_by_entity: dict[str, list[str]] = {}
        for resp in responses:
            seen: set[str] = set()
            for e in resp["entities"]:
                name = e["name"]
                if name in seen:
                    continue
                seen.add(name)
                answer_counter[name] += 1
                rk = e.get("rank") or 99
                if name not in best_rank or rk < best_rank[name]:
                    best_rank[name] = rk
                models_by_entity.setdefault(name, []).append(resp["ko"])
        answer_entities = [
            {
                "name": name,
                "mentions": count,
                "best_rank": best_rank.get(name),
                "models": models_by_entity.get(name, []),
            }
            for name, count in answer_counter.most_common(12)
        ]

        result = {
            "question": {
                "slug": (res_data.get("question") or {}).get("slug"),
                "text": (res_data.get("question") or {}).get("text"),
            },
            "week_start": res_data.get("week_start"),
            "methodology_version": res_data.get("methodology_version"),
            "models": models,
            "responses": responses,
            "first_pick_tally": first_pick_tally,
            "answer_entities": answer_entities,
            "answered_models": sum(1 for r in responses if r["first_pick"]),
            "total_models": len(responses),
        }

    trend = {
        "key": cat_key,
        "label": meta.get("label") or cat_info.get("name_ko") or cat_key,
        "name_ko": cat_info.get("name_ko") or meta.get("label") or cat_key,
        "name_en": meta.get("name_en") or cat_info.get("name_en"),
        "group": meta.get("group"),
        "week_start": rank_data.get("week_start") or (rank_data.get("meta") or {}).get("week_start"),
        "previous_week": rank_data.get("previous_week"),
        "methodology_version": rank_data.get("methodology_version")
        or (rank_data.get("meta") or {}).get("methodology_version"),
        "total_brands": rank_data.get("total"),
        "rankings": rankings,
        "risers": risers,
        "fallers": fallers,
        "surfaces": surfaces,
        "matrix_window": matrix_data.get("window"),
        "matrix_rows": matrix_rows,
        "questions": questions,
        "question_count": q_data.get("total") or len(questions),
        "result": result,
    }
    trend["metrics"] = compute_metrics(trend)
    return trend


def _snippet(text: str, limit: int = 150) -> str:
    clean = re.sub(r"[#*`>_]+", "", text or "")
    clean = re.sub(r"\s+", " ", clean).strip()
    return clean[:limit] + ("…" if len(clean) > limit else "")


# ---------------------------------------------------------------- metrics
def compute_metrics(trend: dict[str, Any]) -> dict[str, Any]:
    rows = trend.get("matrix_rows") or []
    trials = sum(r["trials"] for r in rows)
    mentions = sum(r["mentions"] for r in rows)
    mention_rate = (mentions / trials) if trials else 0.0
    mention_norm = clamp(mention_rate / MENTION_RATE_FULL)
    ai_span = (sum(1 for r in rows if r["ai_count"] >= 3) / len(rows)) if rows else 0.0

    deltas = [r["delta"] for r in (trend.get("rankings") or [])[:10] if r.get("delta") is not None]
    avg_delta = (sum(deltas) / len(deltas)) if deltas else 0.0
    momentum = clamp(0.5 + avg_delta / 10.0)

    q_count = int(trend.get("question_count") or 0)
    question_depth = clamp(math.log(1 + q_count) / math.log(1 + MAX_QUESTION_COUNT))

    base = 100.0 * (
        0.35 * mention_norm
        + 0.25 * ai_span
        + 0.20 * question_depth
        + 0.20 * momentum
    )
    return {
        "mention_rate": round(mention_rate, 4),
        "mention_norm": round(mention_norm, 3),
        "mentions": int(mentions),
        "trials": int(trials),
        "ai_span": round(ai_span, 3),
        "avg_rank_delta": round(avg_delta, 2),
        "momentum": round(momentum, 3),
        "question_count": q_count,
        "question_depth": round(question_depth, 3),
        "base_score": round(base, 1),
    }


# ---------------------------------------------------------------- matching
def extract_tokens(name: str, menu_category_id: str) -> dict[str, float]:
    """Menu-name keywords (token -> weight). Generic words are removed and
    dish/drink synonyms are expanded with a slightly lower weight."""
    stop = {s.lower() for s in trendmap.stopwords_for(menu_category_id)}
    synonyms = trendmap.synonyms_for(menu_category_id)
    tokens: dict[str, float] = {}

    def add(token: str, weight: float) -> None:
        token = token.lower().strip()
        if len(token) < 2 or token in stop:
            return
        tokens[token] = max(tokens.get(token, 0.0), weight)

    for raw in re.split(r"[^0-9a-zA-Z가-힣]+", (name or "").lower()):
        if not raw or raw in stop or len(raw) < 2:
            continue
        if any(ch.isdigit() for ch in raw):
            # Quantity / size tokens like 10pcs or 5종 say nothing about trend.
            continue
        add(raw, 1.0)

    norm_name = norm_text(name)
    for key, targets in synonyms.items():
        nk = norm_text(key)
        if nk and nk in norm_name:
            for target in targets:
                add(target, 0.6)
    return tokens


def _candidate_entities(trend: dict[str, Any]) -> list[dict[str, Any]]:
    entities: dict[str, dict[str, Any]] = {}

    def put(name: str, rank: int | None, source: str) -> None:
        if not name:
            return
        rank = rank if rank is not None else 99
        if source == "answer":
            # An entity that only appears inside one representative answer
            # gets a dampened weight: it is evidence, not a ranked leader.
            factor = 0.7
        else:
            factor = 1.0 if rank <= 3 else 0.92 if rank <= 7 else 0.85 if rank <= 15 else 0.78 if rank <= 20 else 0.8
        current = entities.get(name)
        if current is None:
            entities[name] = {"name": name, "rank": rank, "rank_factor": factor, "source": source}
        elif source == "ranking" and current["source"] != "ranking":
            current.update({"source": "ranking", "rank": rank, "rank_factor": factor})
        elif source == current["source"] and rank < current["rank"]:
            current["rank"] = rank

    for row in trend.get("rankings") or []:
        put(row.get("name"), row.get("rank"), "ranking")
    for row in trend.get("matrix_rows") or []:
        put(row.get("name"), row.get("rank"), "ranking")
    result = trend.get("result") or {}
    for item in result.get("answer_entities") or []:
        put(item.get("name"), item.get("best_rank"), "answer")

    # attach matrix mention data
    mx = {r["name"]: r for r in trend.get("matrix_rows") or []}
    for name, ent in entities.items():
        row = mx.get(name)
        if row:
            ent.update(
                {
                    "mentions": row["mentions"],
                    "trials": row["trials"],
                    "mention_rate": row["mention_rate"],
                    "ai_count": row["ai_count"],
                }
            )
    return list(entities.values())


def match_item(item: dict[str, Any], trend: dict[str, Any]) -> dict[str, Any]:
    """Compare a menu item name with one GenRank category's data.

    Returns ``match`` in [0, 1] plus the concrete evidence. Three sources are
    tried and the strongest wins:
      1. entity  — a GenRank-ranked entity's name shares the menu keyword(s)
      2. answer  — the keyword appears in N of the 6 AI answers
      3. question— the keyword appears in a GenRank question text
    """
    tokens = extract_tokens(item.get("name", ""), item.get("category", ""))
    specific = {t: w for t, w in tokens.items() if t not in GENERIC_TOKENS}
    total_weight = sum(specific.values())
    denom = max(1.0, min(total_weight, 2.0))
    norm_item = norm_text(item.get("name", ""))

    evidence: list[dict[str, Any]] = []

    # 1) entity match
    if specific:
        best_entity = None
        for ent in _candidate_entities(trend):
            en = norm_text(ent["name"])
            if len(en) < 2:
                continue
            matched = [(t, w) for t, w in specific.items() if t in en]
            if not matched:
                continue
            if len(en) >= 4 and en in norm_item:
                fraction = 1.0
            else:
                fraction = min(1.0, sum(w for _, w in matched) / denom)
            score = round(fraction * ent["rank_factor"], 3)
            if best_entity is None or score > best_entity["score"]:
                best_entity = {
                    "type": "entity",
                    "score": score,
                    "name": ent["name"],
                    "rank": ent["rank"] if ent["rank"] < 99 else None,
                    "in_ranking": ent["source"] == "ranking",
                    "entity_score": None,
                    "mentions": ent.get("mentions"),
                    "trials": ent.get("trials"),
                    "mention_rate": ent.get("mention_rate"),
                    "ai_count": ent.get("ai_count"),
                    "matched_tokens": [t for t, _ in matched],
                }
        if best_entity:
            # official GenRank score for the same entity, if ranked
            for row in trend.get("rankings") or []:
                if row["name"] == best_entity["name"]:
                    best_entity["entity_score"] = row["score"]
                    break
            evidence.append(best_entity)

    # 2) answer-text match (6 AI answers of the representative question).
    # Tokens that already appear in the question text are skipped: every
    # answer repeats the question's own words, so they prove nothing.
    result = trend.get("result")
    if specific and result:
        responses = result.get("responses") or []
        if responses:
            question_norm = norm_text((result.get("question") or {}).get("text"))
            norm_responses = [(r["ko"], norm_text(r.get("text"))) for r in responses]
            best_answer = None
            for token, weight in specific.items():
                if token in question_norm:
                    continue
                hits = [ko for ko, text in norm_responses if token in text]
                if not hits:
                    continue
                coverage = len(hits) / len(responses)
                score = round((0.35 + 0.55 * coverage) * (0.9 if weight < 1.0 else 1.0), 3)
                if best_answer is None or score > best_answer["score"]:
                    best_answer = {
                        "type": "answer",
                        "score": score,
                        "token": token,
                        "ai_mentions": len(hits),
                        "of": len(responses),
                        "models": hits,
                        "question": (result.get("question") or {}).get("text"),
                    }
            if best_answer:
                evidence.append(best_answer)

    # 3) question-text match
    if specific:
        best_q = None
        for q in trend.get("questions") or []:
            qn = norm_text(q.get("text"))
            matched = [(t, w) for t, w in specific.items() if t in qn]
            if not matched:
                continue
            fraction = min(1.0, sum(w for _, w in matched) / denom)
            score = round(fraction * 0.8, 3)
            if best_q is None or score > best_q["score"]:
                best_q = {
                    "type": "question",
                    "score": score,
                    "slug": q.get("slug"),
                    "text": q.get("text"),
                    "matched_tokens": [t for t, _ in matched],
                }
        if best_q:
            evidence.append(best_q)

    evidence.sort(key=lambda e: (-e["score"], {"entity": 0, "answer": 1, "question": 2}.get(e["type"], 9)))
    best = evidence[0] if evidence and evidence[0]["score"] > 0 else None
    match = best["score"] if best else 0.0

    base = float((trend.get("metrics") or {}).get("base_score") or 0.0)
    fit = round(clamp(FIT_BASE_WEIGHT * base + FIT_MATCH_WEIGHT * match, 0.0, 100.0), 1)
    return {
        "tokens": sorted(tokens, key=lambda t: -tokens[t]),
        "match": round(match, 3),
        "fit_score": fit,
        "fit_breakdown": {
            "base_score": base,
            "base_component": round(FIT_BASE_WEIGHT * base, 1),
            "match": round(match, 3),
            "match_component": round(FIT_MATCH_WEIGHT * match, 1),
        },
        "evidence": evidence[:3],
        "best_evidence": best,
    }
