import json
import os

import pytest
from fastapi.testclient import TestClient

from app import presets
from app.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_health_and_index(client):
    assert client.get("/api/healthz").json()["ok"] is True
    html = client.get("/")
    assert html.status_code == 200 and "AI 손님 메뉴판 빌더" in html.text


def test_meta_works_from_snapshot_without_key(client, monkeypatch):
    monkeypatch.delenv("GENRANK_API_KEY", raising=False)
    res = client.get("/api/meta")
    assert res.status_code == 200
    body = res.json()
    assert body["app"]["name"] == "AI 손님 메뉴판 빌더"
    assert body["genrank"]["key_present"] is False
    assert body["genrank"]["week_label"] == "2026-52주"
    assert body["genrank"]["methodology_version"] == "7.2"
    assert len(body["presets"]) == 3
    assert {"id": "wine_bar", "title": "와인·칵테일 바"} in [{"id": p["id"], "title": p["title"]} for p in body["presets"]]
    assert len(body["menu_categories"]) == 14
    assert len(body["genrank"]["models"]) == 6
    assert "grk_" not in res.text


def test_analyze_preset_returns_quadrants_copies_and_credits(client, monkeypatch):
    monkeypatch.delenv("GENRANK_API_KEY", raising=False)
    preset = presets.get_preset("wine_bar")
    res = client.post("/api/analyze", json={"store": preset["store"], "items": preset["items"]})
    assert res.status_code == 200
    body = res.json()
    analysis = body["analysis"]
    assert len(analysis["items"]) == 12
    assert analysis["target_margin_rate"] == 65.0
    quads = analysis["summary"]["quadrant_counts"]
    assert quads["star"] > 0 and quads["margin_hero"] > 0 and quads["ai_driver"] > 0 and quads["fix"] > 0
    top = max(analysis["items"], key=lambda i: i["fit_score"])
    assert top["name"] == "제임슨 위스키 (니트)" and top["fit_score"] == 91.0
    montes = next(i for i in analysis["items"] if i["id"] == "w2")
    assert montes["quadrant"] == "ai_driver"  # 61.3% margin (<65) + 80.2 fit
    assert montes["best_evidence"]["type"] == "entity"
    assert analysis["set_suggestions"], "AI driver + high-margin anchor should yield a set"
    assert body["meta"]["week_label"] == "2026-52주"
    assert body["meta"]["source"] in {"snapshot", "cache"}
    assert "products-food-wine" in body["trends"]
    wine = body["trends"]["products-food-wine"]
    assert wine["rankings"][0]["name"] == "몬테스 알파 카베르네 소비뇽"
    assert wine["result"]["responses"][0].get("text") is None  # full answer text stays server-side
    assert "출처: GenRank.com" in body["copies"]["naver_place"]["text"]


def test_analyze_rejects_nothing_and_handles_unknown_category_gracefully(client, monkeypatch):
    monkeypatch.delenv("GENRANK_API_KEY", raising=False)
    res = client.post("/api/analyze", json={
        "store": {"name": "빈 매장", "target_margin_rate": 60},
        "items": [{"name": "이상한 메뉴", "category": "does-not-exist", "price": 1000, "cost": 400}],
    })
    assert res.status_code == 200
    item = res.json()["analysis"]["items"][0]
    assert item["category"] == "dining"
    assert item["quadrant"] in {"star", "margin_hero", "ai_driver", "fix"}


def test_trends_endpoints(client, monkeypatch):
    monkeypatch.delenv("GENRANK_API_KEY", raising=False)
    res = client.get("/api/trends")
    assert res.status_code == 200
    body = res.json()
    assert len(body["trends"]) == 13
    assert body["meta"]["week_label"] == "2026-52주"
    one = client.get("/api/trends/products-food-wine")
    assert one.status_code == 200 and one.json()["trend"]["label"] == "와인"
    assert client.get("/api/trends/not-a-category").status_code == 404


def test_status_endpoint_never_exposes_key(client, monkeypatch):
    monkeypatch.setenv("GENRANK_API_KEY", "test-dummy-value-for-status-check")
    res = client.get("/api/genrank/status")
    assert res.status_code == 200
    body = res.json()
    assert body["key_present"] is True and body["mode"] == "live"
    assert "test-dummy-value" not in res.text
    assert body["quota"]["day_limit"] == 1000
