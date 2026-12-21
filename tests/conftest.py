"""Shared helpers for the test-suite (no API key needed — uses the bundled snapshot)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import config  # noqa: E402
from app.genrank import cache_key  # noqa: E402
from app.trend import normalize_trend  # noqa: E402


def snapshot_raw(cat_key: str) -> dict:
    """Raw API responses for one category straight from data/snapshot."""
    spec = {
        "rankings": (f"/categories/{cat_key}/rankings", {"language": "ko", "limit": 20}),
        "matrix": (f"/categories/{cat_key}/matrix", {"language": "ko", "limit": 10}),
        "questions": (f"/categories/{cat_key}/questions", {"language": "ko"}),
    }
    raw = {}
    for name, (path, params) in spec.items():
        file = config.SNAPSHOT_DIR / f"{cache_key(path, params)}.json"
        raw[name] = json.loads(file.read_text(encoding="utf-8"))["data"]
    return raw


def snapshot_trend(cat_key: str) -> dict:
    raw = snapshot_raw(cat_key)
    manifest = json.loads((config.SNAPSHOT_DIR / "manifest.json").read_text(encoding="utf-8"))
    slug = (manifest.get("questions") or {}).get(cat_key)
    if slug:
        path = f"/questions/{slug}/results"
        params = {"language": "ko"}
        file = config.SNAPSHOT_DIR / f"{cache_key(path, params)}.json"
        raw["results"] = json.loads(file.read_text(encoding="utf-8"))["data"]
    return normalize_trend(cat_key, raw)


@pytest.fixture(scope="session")
def wine_trend() -> dict:
    return snapshot_trend("products-food-wine")


@pytest.fixture(scope="session")
def western_trend() -> dict:
    return snapshot_trend("places-dining-western")


@pytest.fixture(scope="session")
def spirits_trend() -> dict:
    return snapshot_trend("products-food-spirits")
