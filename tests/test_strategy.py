from app.strategy import analyze, ceil_to, normalize_item


def make_trend(key: str, label: str, base: float, entity_name: str | None = None) -> dict:
    rankings = []
    if entity_name:
        rankings = [{"rank": 1, "name": entity_name, "score": 90.0, "previous_rank": 1, "delta": 0}]
    return {
        "key": key,
        "label": label,
        "week_start": "2026-12-20",
        "methodology_version": "7.2",
        "rankings": rankings,
        "matrix_rows": [],
        "questions": [],
        "result": None,
        "metrics": {"base_score": base, "mention_rate": 0.1, "mentions": 10, "trials": 100, "ai_span": 1.0, "avg_rank_delta": 0.0, "momentum": 0.5, "question_count": 8, "question_depth": 0.7},
    }


TRENDS = {
    "products-food-wine": make_trend("products-food-wine", "와인", 60.0, "테스트 카베르네"),
    "places-dining-western": make_trend("places-dining-western", "양식당", 60.0),
}


def test_normalize_item_accepts_cost_or_cost_rate():
    a = normalize_item({"name": "A", "category": "wine", "price": 10000, "cost": 3000}, 0)
    assert a["cost"] == 3000 and a["margin_krw"] == 7000 and a["margin_rate"] == 70.0 and a["cost_rate"] == 30.0
    b = normalize_item({"name": "B", "category": "wine", "price": 10000, "cost_rate": 30}, 1)
    assert b["cost"] == 3000 and b["margin_rate"] == 70.0


def test_four_quadrants_with_target_margin_65():
    store = {"name": "테스트", "target_margin_rate": 65}
    items = [
        {"id": "star", "name": "테스트 카베르네", "category": "wine", "price": 10000, "cost": 3000, "signature": True},
        {"id": "hero", "name": "평범한 한 잔", "category": "wine", "price": 10000, "cost": 3000},
        {"id": "driver", "name": "테스트 카베르네", "category": "wine", "price": 10000, "cost": 4000},
        {"id": "fix", "name": "평범한 접시", "category": "western", "price": 10000, "cost": 4000},
    ]
    res = analyze(store, items, TRENDS)
    by_id = {i["id"]: i for i in res["items"]}
    assert by_id["star"]["quadrant"] == "star"
    assert by_id["hero"]["quadrant"] == "margin_hero"
    assert by_id["driver"]["quadrant"] == "ai_driver"
    assert by_id["fix"]["quadrant"] == "fix"
    assert res["summary"]["quadrant_counts"] == {"star": 1, "margin_hero": 1, "ai_driver": 1, "fix": 1, "unknown": 0}

    # star has matching fit (0.5*60 + 50*1.0 = 80) while hero only gets base (30)
    assert by_id["star"]["fit_score"] == 80.0
    assert by_id["hero"]["fit_score"] == 30.0
    assert by_id["hero"]["fit_score"] < res["fit_threshold"]


def test_price_suggestion_reaches_target_within_20_percent():
    res = analyze({"name": "T", "target_margin_rate": 65}, [
        {"id": "d", "name": "테스트 카베르네", "category": "wine", "price": 10000, "cost": 4000},
    ], TRENDS)
    act = next(a for a in res["items"][0]["actions"] if a["type"] in ("price", "cost", "hold"))
    assert act["type"] == "price"
    assert act["to"] == 11500  # ceil500(4000 / 0.35 = 11428.6)
    assert act["increase_pct"] == 15.0
    assert act["new_margin_rate"] == 65.2


def test_price_suggestion_falls_back_to_cost_cut_when_increase_is_large():
    res = analyze({"name": "T", "target_margin_rate": 65}, [
        {"id": "d", "name": "평범한 메뉴", "category": "western", "price": 5000, "cost": 3000},
    ], TRENDS)
    act = res["items"][0]["actions"][0]
    assert act["type"] == "cost"
    assert act["max_cost"] == 1750  # floor(5000 * 0.35)
    assert act["cut_krw"] == 1250


def test_hold_action_when_margin_already_meets_target():
    res = analyze({"name": "T", "target_margin_rate": 65}, [
        {"id": "s", "name": "테스트 카베르네", "category": "wine", "price": 10000, "cost": 2000, "signature": True},
    ], TRENDS)
    types = [a["type"] for a in res["items"][0]["actions"]]
    assert "hold" in types  # 마진 80% >= 65% -> 가격 유지
    assert res["items"][0]["quadrant"] == "star"


def test_mean_margin_is_used_when_store_target_is_missing():
    res = analyze({"name": "T"}, [
        {"id": "a", "name": "A", "category": "wine", "price": 10000, "cost": 5000},
        {"id": "b", "name": "B", "category": "wine", "price": 10000, "cost": 3000},
    ], TRENDS)
    assert res["margin_source"] == "median"
    assert res["target_margin_rate"] == 60.0  # median of 50% and 70%


def test_set_suggestion_pairs_ai_driver_with_high_margin_anchor():
    store = {"name": "T", "target_margin_rate": 65}
    items = [
        {"id": "d", "name": "테스트 카베르네", "category": "wine", "price": 10000, "cost": 4000},  # margin 60%, fit 80 -> driver
        {"id": "h", "name": "평범한 안주", "category": "western", "price": 10000, "cost": 2000},  # margin 80% -> hero
    ]
    res = analyze(store, items, TRENDS)
    assert len(res["set_suggestions"]) == 1
    combo = res["set_suggestions"][0]
    assert combo["driver"]["id"] == "d" and combo["anchor"]["id"] == "h"
    assert combo["bundle_price"] == 20000
    assert combo["set_cost"] == 6000
    assert combo["set_price"] == 18500  # floor500(20000 * 0.93) beats the required 17500
    assert combo["discount_pct"] == 7.5
    assert combo["set_margin_rate"] == 67.6
    assert "세트" in combo["label"]


def test_missing_trend_marks_item_unknown_without_crashing():
    res = analyze({"name": "T", "target_margin_rate": 65}, [
        {"id": "x", "name": "미지원 메뉴", "category": "beer", "price": 7000, "cost": 2000},
    ], TRENDS)  # beer trend not passed
    item = res["items"][0]
    assert item["quadrant"] == "unknown"
    assert item["fit_score"] is None
    assert item["actions"]


def test_ceil_to_helper():
    assert ceil_to(11428.6, 500) == 11500
    assert ceil_to(11000, 500) == 11000
