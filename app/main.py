"""FastAPI entry point for AI 손님 메뉴판 빌더.

Run locally:
    uvicorn app.main:app --reload --port 8000
"""
from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import config, service, trendmap
from .genrank import GenRankError, client

app = FastAPI(
    title=config.APP_NAME,
    version=config.APP_VERSION,
    docs_url="/api/docs",
    redoc_url=None,
)


@app.middleware("http")
async def security_headers(request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    if request.url.path.startswith("/api/"):
        response.headers.setdefault("Cache-Control", "no-store")
    return response


# --------------------------------------------------------------- models
class StoreIn(BaseModel):
    name: str = ""
    tagline: str = ""
    type_label: str = ""
    region: str = ""
    preset_id: str | None = None
    target_margin_rate: float | None = None


class ItemIn(BaseModel):
    id: str | None = None
    name: str = ""
    category: str = "dining"
    price: float = 0
    cost: float | None = None
    cost_rate: float | None = None
    signature: bool = False


class AnalyzeIn(BaseModel):
    store: StoreIn = Field(default_factory=StoreIn)
    items: list[ItemIn] = Field(default_factory=list)


# -------------------------------------------------------------- routes
@app.get("/", include_in_schema=False)
async def index():
    return FileResponse(config.STATIC_DIR / "index.html")


@app.get("/api/meta")
async def api_meta() -> JSONResponse:
    try:
        payload = await service.meta_payload()
    except GenRankError as exc:
        raise HTTPException(status_code=503, detail={"message": exc.message, "code": exc.code}) from None
    return JSONResponse(payload)


@app.get("/api/genrank/status")
async def api_status(refresh: int = Query(0, ge=0, le=1)) -> JSONResponse:
    if refresh == 1:
        payload = await service.verify_live()
        return JSONResponse(payload)
    return JSONResponse(client.status())


@app.get("/api/trends")
async def api_trends() -> JSONResponse:
    payload = await service.trends_overview()
    return JSONResponse(payload)


@app.get("/api/trends/{category_key}")
async def api_trend(category_key: str) -> JSONResponse:
    if category_key not in trendmap.TREND_CATEGORIES:
        raise HTTPException(status_code=404, detail="지원하지 않는 GenRank 카테고리입니다.")
    trend, info, warnings = await service.load_trend(category_key)
    if trend is None:
        raise HTTPException(status_code=503, detail={"message": "GenRank 데이터를 불러오지 못했습니다.", "warnings": warnings})
    return JSONResponse({"trend": service.public_trend(trend), "trend_meta": info, "warnings": warnings})


@app.post("/api/analyze")
async def api_analyze(payload: AnalyzeIn) -> JSONResponse:
    result = await service.analyze_payload(payload.store.model_dump(), [i.model_dump() for i in payload.items])
    return JSONResponse(result)


@app.get("/api/healthz")
async def api_healthz() -> JSONResponse:
    return JSONResponse({"ok": True, "app": config.APP_NAME, "version": config.APP_VERSION})


app.mount("/static", StaticFiles(directory=config.STATIC_DIR), name="static")
