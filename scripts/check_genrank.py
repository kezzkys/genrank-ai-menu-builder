#!/usr/bin/env python3
"""Quick GenRank.com API v2 connectivity check (never prints the key).

Usage:
    GENRANK_API_KEY=... python scripts/check_genrank.py

With no key it verifies the bundled snapshot in data/snapshot/ instead.
"""
from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import config  # noqa: E402
from app.genrank import GenRankClient, GenRankError  # noqa: E402


async def main() -> int:
    client = GenRankClient()
    print(f"base_url={config.GENRANK_BASE_URL} key_present={client.key_present()}")
    if not client.key_present():
        snap = client.snapshot_info()
        print("GENRANK_API_KEY가 없어 저장된 스냅샷을 확인합니다:")
        print(json.dumps(snap, ensure_ascii=False))
        res = await client.get("/categories/products-food-wine/rankings", {"language": "ko", "limit": 5})
        print(f"snapshot week={res.week_start} source={res.source} leader={res.data['rankings'][0]['name']}")
        return 0

    checks = [
        ("/runs", {"language": "ko", "weeks": 2}),
        ("/models", {"language": "ko"}),
        ("/methodology", {}),
        ("/categories/products-food-wine/rankings", {"language": "ko", "limit": 5}),
        ("/categories/places-cafes/questions", {"language": "ko"}),
    ]
    ok = True
    for path, params in checks:
        try:
            res = await client.get(path, params, force_live=True, send_etag=False)
            status = client.stats.get("last_status_code")
            print(f"GET {path:48s} → HTTP {status} source={res.source} week={res.week_start}")
            ok = ok and status == 200 and res.source == "live"
        except GenRankError as exc:
            print(f"GET {path:48s} → FAILED code={exc.code} message={exc.message}")
            ok = False
    q = client.quota
    print(
        f"quota: minute {q.get('minute_remaining')}/{q.get('minute_limit')} · "
        f"day {q.get('day_remaining')}/{q.get('day_limit')} · "
        f"month {q.get('month_remaining')}/{q.get('month_limit')}"
    )
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
