"""Runtime configuration for the AI 손님 메뉴판 빌더 server.

Every setting can be overridden with an environment variable (or a .env
file) so the same code runs on a laptop, in Docker, or on a small PaaS
instance.
"""
from __future__ import annotations

import os
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv() -> None:
    """Load KEY=VALUE pairs from a .env file without overriding real env vars.

    Checks the project root (local development) and /etc/secrets/.env
    (a Render Secret File mounted at deploy time).
    """
    for path in (ROOT_DIR / ".env", Path("/etc/secrets/.env")):
        try:
            if not path.is_file():
                continue
            for raw in path.read_text(encoding="utf-8").splitlines():
                line = raw.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                key = key.strip()
                value = value.strip().strip('"').strip("'")
                if key and key not in os.environ:
                    os.environ[key] = value
        except OSError:
            continue


_load_dotenv()

DATA_DIR = Path(os.environ.get("AM_DATA_DIR", ROOT_DIR / "data"))
SNAPSHOT_DIR = DATA_DIR / "snapshot"
CACHE_DIR = Path(os.environ.get("AM_CACHE_DIR", DATA_DIR / "cache"))
STATIC_DIR = ROOT_DIR / "static"

GENRANK_BASE_URL = os.environ.get("GENRANK_BASE_URL", "https://www.genrank.com/api/v2").rstrip("/")
GENRANK_LANGUAGE = "ko"

# Weekly rankings change on Sunday 00:00 KST, so a 6 hour server cache is
# plenty fresh while saving almost all of the API quota.
CACHE_TTL_SECONDS = float(os.environ.get("GENRANK_CACHE_TTL_SECONDS", 6 * 3600))
SHORT_TTL_SECONDS = float(os.environ.get("GENRANK_SHORT_TTL_SECONDS", 600))

# The contest key allows 30 requests per minute. Keep a safety margin.
RATE_INTERVAL_SECONDS = float(os.environ.get("GENRANK_RATE_INTERVAL_SECONDS", 2.05))
REQUEST_TIMEOUT_SECONDS = float(os.environ.get("GENRANK_TIMEOUT_SECONDS", 20))

# Stop calling the live API when fewer requests than this are left, so a
# demo or a judge's click never runs the key dry.
DAILY_RESERVE = int(os.environ.get("GENRANK_DAILY_RESERVE", 40))
MONTHLY_RESERVE = int(os.environ.get("GENRANK_MONTHLY_RESERVE", 400))

APP_NAME = "AI 손님 메뉴판 빌더"
APP_VERSION = "1.0.0"
