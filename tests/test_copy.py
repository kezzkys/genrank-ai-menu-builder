from app.copywriter import build_copies, edition_text, week_label
from app.textutil import josa


def test_week_label_matches_genrank_numbering():
    assert week_label("2026-12-13") == "2026-51주"
    assert week_label("2026-12-20") == "2026-52주"
    assert "2026-12-20 에디션" in edition_text("2026-12-20")


def test_josa_picks_the_right_particle():
    assert josa("하이볼", "을", "를") == "을"
    assert josa("제임슨", "을", "를") == "을"
    assert josa("바질 토마토 파스타", "을", "를") == "를"
    assert josa("토마토", "이", "가") == "가"


def _fixture():
    analysis = {
        "store": {"name": "서해 노을 바", "tagline": "바다 노을 보며 한 잔", "region": "인천 서해구", "type_label": "와인·칵테일 바"},
        "target_margin_rate": 65.0,
        "fit_threshold": 55.0,
        "items": [
            {"id": "a", "name": "몬테스 알파 카베르네 소비뇽 (글라스)", "category_label": "와인", "price": 16000, "cost": 6200,
             "margin_krw": 9800, "margin_rate": 61.3, "signature": True, "fit_score": 80.2,
             "best_evidence": {"type": "entity"}, "pitch_line": "GenRank 와인 1위 몬테스", "pop_pitch": "GenRank 와인 1위 '몬테스'"},
            {"id": "b", "name": "위스키 하이볼", "category_label": "칵테일·하이볼", "price": 12000, "cost": 3200,
             "margin_krw": 8800, "margin_rate": 73.3, "signature": False, "fit_score": 81.0,
             "best_evidence": {"type": "question"}, "pitch_line": "AI에게 물으면 하이볼", "pop_pitch": "AI에게 '하이볼'을 물으면 먼저 나오는 메뉴"},
            {"id": "c", "name": "트러플 감자튀김", "category_label": "식사·안주", "price": 13000, "cost": 4400,
             "margin_krw": 8600, "margin_rate": 66.2, "signature": False, "fit_score": 31.0,
             "best_evidence": None, "pitch_line": "식당 메뉴", "pop_pitch": "식당 메뉴"},
        ],
        "summary": {"used_categories": ["products-food-wine", "products-food-spirits"]},
    }
    trends = {
        "products-food-wine": {"label": "와인", "rankings": [{"rank": 1, "name": "몬테스 알파 카베르네 소비뇽", "score": 71.0, "delta": 0}]},
        "products-food-spirits": {"label": "위스키 및 증류주", "rankings": [{"rank": 1, "name": "제임슨 스탠다드", "score": 136.7, "delta": None}]},
    }
    return analysis, trends


def test_copies_credit_genrank_with_week_and_methodology():
    analysis, trends = _fixture()
    copies = build_copies(analysis["store"], analysis, trends, "2026-12-20", "7.2")
    assert set(copies) == {"naver_place", "delivery_app", "instagram"}
    for key, item in copies.items():
        assert "출처: GenRank.com" in item["text"], key
        assert "2026-52주" in item["text"], key
        assert "방법론 v7.2" in item["text"], key
        assert "서해 노을 바" in item["text"], key

    naver = copies["naver_place"]["text"]
    assert "몬테스 알파 카베르네 소비뇽" in naver and "가장 많이 언급한" not in naver  # no invented claim
    assert "AI 추천 순위에서 '와인' 카테고리 1위는 '몬테스 알파 카베르네 소비뇽'(71.0점)" in naver
    assert "대표 메뉴" in naver

    delivery = copies["delivery_app"]["text"]
    assert "[메뉴 소개]" in delivery and "트러플 감자튀김 13,000원" in delivery

    insta = copies["instagram"]["text"]
    assert "#GenRank" in insta and "#AI손님메뉴판" in insta and "#와인" in insta
