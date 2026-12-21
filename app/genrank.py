"""Server-side client for the GenRank.com API v2.

Why this module exists
----------------------
GenRank.com's API sends no CORS headers and the key must never reach a
browser, so the API is only ever called from here (the server).

Safety rules kept in this file
------------------------------
* The key is read from ``os.environ["GENRANK_API_KEY"]`` inside ``_api_key``
  and is only ever placed in the outgoing Authorization header. It is never
  logged, cached, serialised, or returned in an error message.
* Requests are spaced to stay under the key's per-minute limit, and
  ``Retry-After`` is respected.
* Responses are cached in memory and on disk (with ETag revalidation), and
  the weekly snapshot bundled in ``data/snapshot`` is the last-resort
  fallback when the key is missing, a quota is spent, or the API is down.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import os
import re
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

from . import config

USER_AGENT = f"ai-menu-builder/{config.APP_VERSION} (GenRank.com API v2 client)"


class GenRankError(Exception):
    """Base error for upstream problems, with a user-safe message."""

    def __init__(self, message: str, code: str = "UNAVAILABLE", status: int | None = None):
        super().__init__(message)
        self.message = message
        self.code = code
        self.status = status


@dataclass
class GenRankResult:
    data: Any
    source: str  # "live" | "cache" | "snapshot" | "stale"
    fetched_at: float
    week_start: str | None = None
    refreshing: bool = False
    degraded: str | None = None


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def cache_key(path: str, params: dict[str, Any] | None = None) -> str:
    """Stable, file-name-safe key for one endpoint + query combination."""
    raw = path.strip("/").replace("/", "__")
    if params:
        query = "&".join(f"{k}={params[k]}" for k in sorted(params))
        raw = f"{raw}__{query}"
    safe = re.sub(r"[^0-9A-Za-z가-힣._=&-]+", "_", raw).strip("_")
    if len(safe) > 140:
        digest = hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12]
        safe = f"{safe[:120]}__{digest}"
    return safe


def _week_of(data: Any) -> str | None:
    if isinstance(data, dict):
        meta = data.get("meta")
        if isinstance(meta, dict) and meta.get("week_start"):
            return meta["week_start"]
        if data.get("week_start"):
            return data["week_start"]
    return None


class GenRankClient:
    def __init__(
        self,
        base_url: str | None = None,
        snapshot_dir: Path | None = None,
        cache_dir: Path | None = None,
    ) -> None:
        self.base_url = (base_url or config.GENRANK_BASE_URL).rstrip("/")
        self.snapshot_dir = Path(snapshot_dir or config.SNAPSHOT_DIR)
        self.cache_dir = Path(cache_dir or config.CACHE_DIR)
        self.cache_dir.mkdir(parents=True, exist_ok=True)

        self._mem: dict[str, dict[str, Any]] = {}
        self._snapshot_manifest: dict[str, Any] | None = None
        self._snapshot_loaded = False
        self._live_lock = asyncio.Lock()
        self._lock_loop: asyncio.AbstractEventLoop | None = None
        self._last_live_at = 0.0
        self._refreshing: set[str] = set()
        self._bg_tasks: set[asyncio.Task[Any]] = set()

        self.quota: dict[str, Any] = self._read_json(self.cache_dir / "quota.json") or {}
        self.stats: dict[str, Any] = {
            "live_calls": 0,
            "live_ok": 0,
            "cache_hits": 0,
            "snapshot_fallbacks": 0,
            "errors": 0,
            "last_live_success_at": None,
            "last_status_code": None,
            "last_error": None,
        }

    # ------------------------------------------------------------------ key
    @staticmethod
    def _api_key() -> str:
        return os.environ.get("GENRANK_API_KEY", "").strip()

    def key_present(self) -> bool:
        return bool(self._api_key())

    # ---------------------------------------------------------------- files
    @staticmethod
    def _read_json(path: Path) -> Any:
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None

    def _disk_path(self, key: str) -> Path:
        return self.cache_dir / f"{key}.json"

    def _load_disk(self, key: str) -> dict[str, Any] | None:
        record = self._read_json(self._disk_path(key))
        if isinstance(record, dict) and "data" in record:
            record["source"] = "cache"
            return record
        return None

    def _save_disk(self, key: str, record: dict[str, Any]) -> None:
        try:
            tmp = self._disk_path(key).with_suffix(".tmp")
            tmp.write_text(json.dumps(record, ensure_ascii=False), encoding="utf-8")
            tmp.replace(self._disk_path(key))
        except OSError:
            pass

    def _snapshot_entry(self, key: str) -> dict[str, Any] | None:
        if not self._snapshot_loaded:
            self._snapshot_loaded = True
            manifest = self._read_json(self.snapshot_dir / "manifest.json")
            if isinstance(manifest, dict):
                self._snapshot_manifest = manifest
        manifest = self._snapshot_manifest
        rel = None
        if manifest and isinstance(manifest.get("entries"), dict):
            rel = manifest["entries"].get(key)
        path = self.snapshot_dir / (rel or f"{key}.json")
        record = self._read_json(path)
        if isinstance(record, dict) and "data" in record:
            return {**record, "source": "snapshot"}
        return None

    def snapshot_info(self) -> dict[str, Any]:
        if not self._snapshot_loaded:
            self._snapshot_entry("__probe__")
        manifest = self._snapshot_manifest or {}
        return {
            "week_start": manifest.get("week_start"),
            "generated_at": manifest.get("generated_at"),
            "methodology_version": manifest.get("methodology_version"),
            "entries": len(manifest.get("entries") or {}),
        }

    # --------------------------------------------------------------- quota
    def _record_quota(self, headers: httpx.Headers) -> None:
        def _int(name: str) -> int | None:
            value = headers.get(name)
            try:
                return int(value) if value is not None else None
            except ValueError:
                return None

        updated = {
            "minute_limit": _int("x-ratelimit-limit"),
            "minute_remaining": _int("x-ratelimit-remaining"),
            "day_limit": _int("x-quota-limit"),
            "day_remaining": _int("x-quota-remaining"),
            "month_limit": _int("x-quota-month-limit"),
            "month_remaining": _int("x-quota-month-remaining"),
            "updated_at": utc_now_iso(),
        }
        if any(v is not None for k, v in updated.items() if k != "updated_at"):
            self.quota.update({k: v for k, v in updated.items() if v is not None})
            try:
                (self.cache_dir / "quota.json").write_text(
                    json.dumps(self.quota, ensure_ascii=False), encoding="utf-8"
                )
            except OSError:
                pass

    def quota_blocked(self) -> bool:
        day = self.quota.get("day_remaining")
        month = self.quota.get("month_remaining")
        if day is not None and day <= config.DAILY_RESERVE:
            return True
        if month is not None and month <= config.MONTHLY_RESERVE:
            return True
        return False

    # -------------------------------------------------------------- public
    async def get(
        self,
        path: str,
        params: dict[str, Any] | None = None,
        *,
        ttl: float | None = None,
        force_live: bool = False,
        send_etag: bool = True,
    ) -> GenRankResult:
        """Return endpoint data from cache, live API, or bundled snapshot.

        Normal calls never block on a slow upstream when stale data exists:
        stale data is returned immediately and a background refresh starts
        (stale-while-revalidate). ``force_live=True`` waits for a live call.
        """
        query = {k: v for k, v in (params or {}).items() if v is not None}
        query.setdefault("language", config.GENRANK_LANGUAGE)
        key = cache_key(path, query)
        ttl = config.CACHE_TTL_SECONDS if ttl is None else ttl
        now = time.time()

        entry = self._mem.get(key)
        if entry is None:
            entry = self._load_disk(key)
            if entry is not None:
                self._mem[key] = entry

        if not force_live and entry is not None and now - entry["fetched_at"] < ttl:
            self.stats["cache_hits"] += 1
            return GenRankResult(
                data=entry["data"],
                source="cache",
                fetched_at=entry["fetched_at"],
                week_start=_week_of(entry["data"]),
            )

        snapshot = entry or self._snapshot_entry(key)
        if snapshot is not None:
            snapshot = {**snapshot, "source": snapshot.get("source") or "snapshot"}
        can_live = self.key_present() and not self.quota_blocked()

        if not force_live and snapshot is not None:
            if can_live:
                self._spawn_refresh(key, path, query, etag=(entry or {}).get("etag"))
            return GenRankResult(
                data=snapshot["data"],
                source=snapshot["source"],
                fetched_at=snapshot.get("fetched_at", 0),
                week_start=_week_of(snapshot["data"]),
                refreshing=can_live,
            )

        # Nothing stale to show: we need a live answer now.
        if not can_live:
            if snapshot is not None:  # force_live with quota spent
                return GenRankResult(snapshot["data"], snapshot["source"], snapshot.get("fetched_at", 0), _week_of(snapshot["data"]))
            if not self.key_present():
                raise GenRankError(
                    "GENRANK_API_KEY가 설정되지 않아 실시간 데이터를 불러올 수 없고, 저장된 스냅샷도 없습니다.",
                    code="NO_KEY",
                )
            raise GenRankError(
                "GenRank 호출 한도(일/월)가 얼마 남지 않아 실시간 호출을 멈췄습니다.",
                code="QUOTA_GUARD",
            )

        try:
            etag = (entry or {}).get("etag") if send_etag else None
            return await self._fetch_live(key, path, query, etag=etag)
        except GenRankError as exc:
            if snapshot is not None:
                self.stats["snapshot_fallbacks"] += 1
                return GenRankResult(
                    data=snapshot["data"],
                    source=snapshot["source"],
                    fetched_at=snapshot.get("fetched_at", 0),
                    week_start=_week_of(snapshot["data"]),
                    degraded=exc.message,
                )
            raise

    def _spawn_refresh(self, key: str, path: str, query: dict[str, Any], etag: str | None) -> None:
        if key in self._refreshing:
            return
        self._refreshing.add(key)

        async def _run() -> None:
            try:
                await self._fetch_live(key, path, query, etag=etag)
            except Exception as exc:  # noqa: BLE001 - background refresh must never crash the loop
                self.stats["errors"] += 1
                self.stats["last_error"] = getattr(exc, "message", str(exc))[:200]
            finally:
                self._refreshing.discard(key)

        task = asyncio.get_running_loop().create_task(_run())
        self._bg_tasks.add(task)
        task.add_done_callback(self._bg_tasks.discard)

    async def wait_for_refresh(self, timeout: float = 30.0) -> None:
        """Testing helper: wait for outstanding background refreshes."""
        if not self._bg_tasks:
            return
        await asyncio.wait(list(self._bg_tasks), timeout=timeout)

    # ---------------------------------------------------------------- live
    @asynccontextmanager
    async def _rate_gate(self):
        loop = asyncio.get_running_loop()
        if self._lock_loop is not loop:
            # Re-create the lock if a new event loop drives this client
            # (e.g. between tests); a Lock must not span event loops.
            self._live_lock = asyncio.Lock()
            self._lock_loop = loop
        async with self._live_lock:
            wait = config.RATE_INTERVAL_SECONDS - (time.monotonic() - self._last_live_at)
            if wait > 0:
                await asyncio.sleep(wait)
            self._last_live_at = time.monotonic()
            yield

    async def _fetch_live(
        self, key: str, path: str, query: dict[str, Any], etag: str | None = None
    ) -> GenRankResult:
        api_key = self._api_key()
        if not api_key:
            raise GenRankError("GENRANK_API_KEY가 설정되지 않았습니다.", code="NO_KEY")

        url = f"{self.base_url}/{path.lstrip('/')}"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Accept": "application/json",
            "User-Agent": USER_AGENT,
        }
        if etag:
            headers["If-None-Match"] = etag

        async with self._rate_gate():
            attempt = 0
            while True:
                attempt += 1
                self.stats["live_calls"] += 1
                try:
                    async with httpx.AsyncClient(timeout=config.REQUEST_TIMEOUT_SECONDS) as http:
                        response = await http.get(url, params=query, headers=headers)
                except httpx.HTTPError:
                    self._note_failure("네트워크 오류로 GenRank.com에 닿지 못했습니다.")
                    if attempt == 1:
                        await asyncio.sleep(1.2)
                        continue
                    raise GenRankError(
                        "네트워크 오류로 GenRank.com에 닿지 못했습니다. 잠시 뒤 다시 시도해 주세요.",
                        code="NETWORK",
                    ) from None

                self.stats["last_status_code"] = response.status_code
                self._record_quota(response.headers)

                if response.status_code == 304 and etag:
                    entry = self._mem.get(key) or self._load_disk(key)
                    if entry is not None:
                        entry["fetched_at"] = time.time()
                        self._mem[key] = entry
                        self._save_disk(key, entry)
                        self.stats["live_ok"] += 1
                        return GenRankResult(entry["data"], "live", entry["fetched_at"], _week_of(entry["data"]))

                if response.status_code == 200:
                    try:
                        data = response.json()
                    except ValueError:
                        self._note_failure("GenRank.com 응답을 해석하지 못했습니다.")
                        if attempt == 1:
                            await asyncio.sleep(0.8)
                            continue
                        raise GenRankError("GenRank.com 응답을 해석하지 못했습니다.", code="BAD_JSON") from None
                    record = {
                        "path": path,
                        "params": query,
                        "etag": response.headers.get("etag"),
                        "fetched_at": time.time(),
                        "data": data,
                    }
                    self._mem[key] = record
                    self._save_disk(key, record)
                    self.stats["live_ok"] += 1
                    self.stats["last_live_success_at"] = utc_now_iso()
                    self.stats["last_error"] = None
                    return GenRankResult(data, "live", record["fetched_at"], _week_of(data))

                if response.status_code == 429:
                    body = self._safe_json(response)
                    code = str(body.get("code") or "RATE_LIMITED")
                    retry_after = self._retry_after(response, body)
                    if code == "RATE_LIMITED" and attempt == 1 and retry_after <= 12:
                        await asyncio.sleep(retry_after + 0.15)
                        continue
                    self._note_failure("GenRank 호출 한도에 걸렸습니다.")
                    raise GenRankError(
                        "GenRank 호출 한도에 걸렸습니다. 저장된 스냅샷으로 계속 진행합니다.",
                        code=code,
                        status=429,
                    )

                if response.status_code >= 500:
                    self._note_failure(f"GenRank.com 서버 오류({response.status_code})")
                    if attempt == 1:
                        await asyncio.sleep(1.0)
                        continue
                    raise GenRankError(
                        f"GenRank.com 서버가 잠시 불안정합니다({response.status_code}).",
                        code="UPSTREAM_5XX",
                        status=response.status_code,
                    )

                if response.status_code == 401:
                    self._note_failure("GenRank API 키가 거부되었습니다.")
                    raise GenRankError("GenRank API 키가 유효하지 않습니다. 키 설정을 확인해 주세요.", code="UNAUTHORIZED", status=401)

                self._note_failure(f"GenRank.com 응답 {response.status_code}")
                raise GenRankError(
                    f"GenRank.com 요청이 실패했습니다({response.status_code}).",
                    code="UPSTREAM",
                    status=response.status_code,
                )

    def _note_failure(self, message: str) -> None:
        self.stats["errors"] += 1
        self.stats["last_error"] = message

    @staticmethod
    def _safe_json(response: httpx.Response) -> dict[str, Any]:
        try:
            body = response.json()
            return body if isinstance(body, dict) else {}
        except ValueError:
            return {}

    @staticmethod
    def _retry_after(response: httpx.Response, body: dict[str, Any]) -> float:
        candidates: list[Any] = [response.headers.get("retry-after"), body.get("retry_after_seconds")]
        for value in candidates:
            try:
                return max(0.0, float(value))
            except (TypeError, ValueError):
                continue
        return 2.0

    # ------------------------------------------------------------- status
    def status(self) -> dict[str, Any]:
        snapshot = self.snapshot_info()
        live_ok = bool(self.stats.get("last_live_success_at"))
        return {
            "base_url": self.base_url,
            "api_version": "v2",
            "language": config.GENRANK_LANGUAGE,
            "key_present": self.key_present(),
            "mode": "live" if self.key_present() else "snapshot",
            "live_ok": live_ok,
            "last_live_success_at": self.stats.get("last_live_success_at"),
            "last_status_code": self.stats.get("last_status_code"),
            "last_error": self.stats.get("last_error"),
            "quota": {
                "day_limit": self.quota.get("day_limit"),
                "day_remaining": self.quota.get("day_remaining"),
                "month_limit": self.quota.get("month_limit"),
                "month_remaining": self.quota.get("month_remaining"),
                "minute_limit": self.quota.get("minute_limit"),
                "minute_remaining": self.quota.get("minute_remaining"),
                "updated_at": self.quota.get("updated_at"),
            },
            "cache": {
                "entries_in_memory": len(self._mem),
                "ttl_seconds": config.CACHE_TTL_SECONDS,
                "rate_interval_seconds": config.RATE_INTERVAL_SECONDS,
            },
            "stats": {
                "live_calls": self.stats["live_calls"],
                "live_ok": self.stats["live_ok"],
                "cache_hits": self.stats["cache_hits"],
                "snapshot_fallbacks": self.stats["snapshot_fallbacks"],
                "errors": self.stats["errors"],
            },
            "snapshot": snapshot,
        }


# One shared client per server process.
client = GenRankClient()
