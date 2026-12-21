import asyncio

import pytest

from app import config
from app.genrank import GenRankClient, GenRankError, cache_key


def test_cache_key_is_stable_and_parameter_order_independent():
    a = cache_key("/categories/products-food-wine/rankings", {"language": "ko", "limit": 20})
    b = cache_key("categories/products-food-wine/rankings", {"limit": 20, "language": "ko"})
    assert a == b == "categories__products-food-wine__rankings__language=ko&limit=20"


def test_snapshot_fallback_without_key(tmp_path, monkeypatch):
    monkeypatch.delenv("GENRANK_API_KEY", raising=False)
    client = GenRankClient(cache_dir=tmp_path / "cache", snapshot_dir=config.SNAPSHOT_DIR)
    res = asyncio.run(client.get("/categories/products-food-wine/rankings", {"limit": 20}))
    assert res.source == "snapshot"
    assert res.week_start == "2026-12-20"
    assert res.data["rankings"][0]["name"] == "몬테스 알파 카베르네 소비뇽"
    assert res.refreshing is False


def test_missing_key_and_missing_snapshot_raises_friendly_error(tmp_path, monkeypatch):
    monkeypatch.delenv("GENRANK_API_KEY", raising=False)
    client = GenRankClient(cache_dir=tmp_path / "cache", snapshot_dir=tmp_path / "empty-snapshot")
    with pytest.raises(GenRankError) as exc:
        asyncio.run(client.get("/categories/products-food-wine/rankings", {"limit": 20}))
    assert exc.value.code == "NO_KEY"
    assert "GENRANK_API_KEY" in exc.value.message


def test_quota_guard_blocks_live_calls():
    client = GenRankClient(cache_dir="/tmp/am-test-cache", snapshot_dir="/tmp/am-none")
    assert client.quota_blocked() is False
    client.quota = {"day_remaining": config.DAILY_RESERVE - 1, "day_limit": 1000, "month_remaining": 5000}
    assert client.quota_blocked() is True
    client.quota = {"day_remaining": 500, "month_remaining": config.MONTHLY_RESERVE - 1}
    assert client.quota_blocked() is True
    client.quota = {"day_remaining": 500, "month_remaining": 5000}
    assert client.quota_blocked() is False


def test_status_never_contains_key(monkeypatch, tmp_path):
    monkeypatch.setenv("GENRANK_API_KEY", "super-secret-value-123")
    client = GenRankClient(cache_dir=tmp_path / "c", snapshot_dir=config.SNAPSHOT_DIR)
    status = client.status()
    assert status["key_present"] is True
    assert "super-secret-value-123" not in str(status)
