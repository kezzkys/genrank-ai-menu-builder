from app.trend import (
    FIT_THRESHOLD,
    extract_tokens,
    match_item,
    normalize_trend,
)


def test_snapshot_normalisation_keeps_official_fields(wine_trend):
    assert wine_trend["label"] == "와인"
    assert wine_trend["week_start"] == "2026-12-20"
    assert wine_trend["methodology_version"] == "7.2"
    leader = wine_trend["rankings"][0]
    assert leader["rank"] == 1
    assert leader["name"] == "몬테스 알파 카베르네 소비뇽"
    assert leader["score"] == 71.0
    assert len(wine_trend["surfaces"]) == 6
    assert sum(s["weight"] for s in wine_trend["surfaces"]) == 100

    top_row = wine_trend["matrix_rows"][0]
    assert top_row["name"] == "몬테스 알파 카베르네 소비뇽"
    assert top_row["mentions"] == 23 and top_row["trials"] == 192
    assert top_row["ai_count"] == 6


def test_result_first_picks_are_the_first_entity_of_each_ai(wine_trend):
    result = wine_trend["result"]
    assert result["question"]["text"] == "맛있는 레드 와인 추천해 줘"
    assert len(result["responses"]) == 6
    picks = {r["ko"]: r["first_pick"] for r in result["responses"]}
    assert picks["Gemini"] == "몬테스 알파 카베르네 소비뇽"
    assert picks["Claude"] == "루이 자도 보졸레 빌라쥬"
    assert picks["네이버 AI탭"] == "꼬뜨 드 뵈프 시라 마르슬랑"  # lowest answer rank, not the 2nd one
    tally = {t["name"]: t["votes"] for t in result["first_pick_tally"]}
    assert sum(tally.values()) == 6
    assert tally["몬테스 알파 카베르네 소비뇽"] == 1
    assert result["answered_models"] == 6 and result["total_models"] == 6


def test_category_metrics_are_bounded(wine_trend):
    m = wine_trend["metrics"]
    assert 0 < m["mention_rate"] < 0.2
    assert 0 <= m["base_score"] <= 100
    assert m["question_count"] == 11
    assert abs(m["avg_rank_delta"] - 0.7) < 0.01


def test_extract_tokens_removes_generic_words_and_expands_synonyms():
    tokens = extract_tokens("하우스 레드 와인 (글라스)", "wine")
    assert "하우스" not in tokens and "와인" not in tokens and "글라스" not in tokens
    assert "카베르네" in tokens  # 레드 -> 카베르네 synonym
    assert tokens["카베르네"] < 1.0  # synonym weight is lower than direct words

    tokens2 = extract_tokens("모둠 초밥 (10pcs)", "japanese")
    assert "초밥" in tokens2 and "모둠" not in tokens2 and "10pcs" not in tokens2


def test_entity_match_beats_threshold_for_rank1_wine(wine_trend):
    item = {"name": "몬테스 알파 카베르네 소비뇽 (글라스)", "category": "wine"}
    res = match_item(item, wine_trend)
    assert res["match"] == 1.0
    assert res["best_evidence"]["type"] == "entity"
    assert res["best_evidence"]["name"] == "몬테스 알파 카베르네 소비뇽"
    assert res["best_evidence"]["rank"] == 1
    assert res["fit_score"] > FIT_THRESHOLD
    base = wine_trend["metrics"]["base_score"]
    assert res["fit_score"] == round(0.5 * base + 50 * 1.0, 1)


def test_answer_text_match_for_pasta_keyword(western_trend):
    res = match_item({"name": "바질 토마토 파스타", "category": "western"}, western_trend)
    assert res["best_evidence"]["type"] == "answer"
    assert res["best_evidence"]["ai_mentions"] >= 1
    assert res["match"] > 0.3


def test_generic_category_word_alone_does_not_create_match(spirits_trend):
    # '위스키'·'칵테일' are generic category words; only '네그로니' counts,
    # and GenRank's highball answers do not mention a negroni.
    res = match_item({"name": "시그니처 네그로니", "category": "cocktail"}, spirits_trend)
    assert res["match"] == 0.0
    assert res["best_evidence"] is None
    assert res["fit_score"] == round(0.5 * spirits_trend["metrics"]["base_score"], 1)


def test_highball_keyword_matches_the_spirits_question(spirits_trend):
    res = match_item({"name": "위스키 하이볼", "category": "cocktail"}, spirits_trend)
    assert res["best_evidence"]["type"] == "question"
    assert "하이볼" in res["best_evidence"]["matched_tokens"]
    assert res["match"] >= 0.8


def test_fit_score_is_monotonic_in_base(western_trend):
    a = match_item({"name": "평범한 한 접시", "category": "western"}, western_trend)
    assert a["match"] == 0.0
    assert a["fit_score"] == round(0.5 * western_trend["metrics"]["base_score"], 1)
    assert a["fit_score"] < FIT_THRESHOLD


def test_week_label_and_methodology_survive_normalisation(wine_trend):
    again = normalize_trend("products-food-wine", {
        "rankings": {"rankings": [], "week_start": "2027-01-03", "methodology_version": "7.3", "meta": {"week_start": "2027-01-03"}},
        "matrix": {"surfaces": [], "rows": []},
        "questions": {"questions": [], "total": 0},
    })
    assert again["week_start"] == "2027-01-03"
    assert again["methodology_version"] == "7.3"
    # empty category: only the neutral momentum term (0.5 * 0.20 * 100) remains
    assert again["metrics"]["base_score"] == 10.0
