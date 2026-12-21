"""Ready-to-try store presets (three realistic F&B venues)."""
from __future__ import annotations

from copy import deepcopy
from typing import Any

PRESETS: list[dict[str, Any]] = [
    {
        "id": "wine_bar",
        "title": "와인·칵테일 바",
        "subtitle": "인천 서해구 · 노을 보며 한 잔",
        "emoji": "🍷",
        "store": {
            "name": "서해 노을 바",
            "tagline": "인천 서해구, 바다 노을 보며 한 잔 — 와인과 칵테일을 곁들인 작은 바",
            "type_label": "와인·칵테일 바",
            "region": "인천 서해구",
            "preset_id": "wine_bar",
            "target_margin_rate": 65,
        },
        "items": [
            {"id": "w1", "name": "하우스 레드 와인 (글라스)", "category": "wine", "price": 9500, "cost": 3200, "signature": False},
            {"id": "w2", "name": "몬테스 알파 카베르네 소비뇽 (글라스)", "category": "wine", "price": 16000, "cost": 6200, "signature": True},
            {"id": "w3", "name": "내추럴 오렌지 와인 (글라스)", "category": "wine", "price": 16000, "cost": 6900, "signature": False},
            {"id": "w4", "name": "프로세코 스푸만테 (글라스)", "category": "wine", "price": 13000, "cost": 4900, "signature": False},
            {"id": "w5", "name": "시그니처 네그로니", "category": "cocktail", "price": 16000, "cost": 4300, "signature": True},
            {"id": "w6", "name": "위스키 하이볼", "category": "cocktail", "price": 12000, "cost": 3200, "signature": False},
            {"id": "w7", "name": "제임슨 위스키 (니트)", "category": "spirits", "price": 14000, "cost": 4800, "signature": False},
            {"id": "w8", "name": "수제 생맥주 (잔)", "category": "beer", "price": 7000, "cost": 2000, "signature": False},
            {"id": "w9", "name": "트러플 감자튀김", "category": "dining", "price": 13000, "cost": 4400, "signature": False},
            {"id": "w10", "name": "샤퀴테리 플레이트", "category": "dining", "price": 24000, "cost": 9900, "signature": False},
            {"id": "w11", "name": "트러플 크림 리조또", "category": "western", "price": 20000, "cost": 6800, "signature": False},
            {"id": "w12", "name": "바질 토마토 파스타", "category": "western", "price": 17000, "cost": 4900, "signature": True},
        ],
    },
    {
        "id": "brunch_cafe",
        "title": "브런치 카페",
        "subtitle": "오전 11시, 느긋한 주말 브런치",
        "emoji": "🥐",
        "store": {
            "name": "오전 열한시 브런치",
            "tagline": "인천 서해구, 늦잠 자고 일어난 주말에 딱 맞는 브런치와 커피",
            "type_label": "브런치 카페",
            "region": "인천 서해구",
            "preset_id": "brunch_cafe",
            "target_margin_rate": 62,
        },
        "items": [
            {"id": "b1", "name": "아보카도 토스트", "category": "western", "price": 13500, "cost": 4600, "signature": True},
            {"id": "b2", "name": "에그 베네딕트", "category": "western", "price": 15500, "cost": 5900, "signature": False},
            {"id": "b3", "name": "클럽 샌드위치", "category": "western", "price": 14500, "cost": 5600, "signature": False},
            {"id": "b4", "name": "리코타 팬케이크", "category": "western", "price": 14000, "cost": 4400, "signature": True},
            {"id": "b5", "name": "그릭 요거트 볼", "category": "dessert", "price": 9500, "cost": 3100, "signature": False},
            {"id": "b6", "name": "크루아상", "category": "dessert", "price": 4500, "cost": 1300, "signature": False},
            {"id": "b7", "name": "티라미수", "category": "dessert", "price": 7500, "cost": 3000, "signature": True},
            {"id": "b8", "name": "카페 라떼", "category": "coffee", "price": 5500, "cost": 1500, "signature": False},
            {"id": "b9", "name": "콜드브루", "category": "coffee", "price": 5000, "cost": 1200, "signature": False},
            {"id": "b10", "name": "말차 라떼", "category": "tea", "price": 6500, "cost": 1900, "signature": False},
            {"id": "b11", "name": "유자차", "category": "tea", "price": 6000, "cost": 1500, "signature": False},
            {"id": "b12", "name": "딸기 생크림 케이크", "category": "dessert", "price": 8000, "cost": 2900, "signature": False},
        ],
    },
    {
        "id": "izakaya",
        "title": "다이닝·이자카야",
        "subtitle": "인천 서해구 · 퇴근 후 한 잔과 안주",
        "emoji": "🏮",
        "store": {
            "name": "이자카야 등불",
            "tagline": "인천 서해구, 퇴근길 불 켜진 골목 이자카야 — 사시미와 꼬치, 사케와 하이볼",
            "type_label": "다이닝·이자카야",
            "region": "인천 서해구",
            "preset_id": "izakaya",
            "target_margin_rate": 65,
        },
        "items": [
            {"id": "i1", "name": "모둠 사시미", "category": "japanese", "price": 32000, "cost": 14500, "signature": True},
            {"id": "i2", "name": "모둠 초밥 (10pcs)", "category": "japanese", "price": 26000, "cost": 9500, "signature": False},
            {"id": "i3", "name": "돈카츠", "category": "japanese", "price": 18000, "cost": 6200, "signature": False},
            {"id": "i4", "name": "닭꼬치 모둠 (5종)", "category": "japanese", "price": 16000, "cost": 5200, "signature": True},
            {"id": "i5", "name": "명란 크림 우동", "category": "japanese", "price": 14000, "cost": 3900, "signature": False},
            {"id": "i6", "name": "가라아게", "category": "japanese", "price": 15000, "cost": 4600, "signature": False},
            {"id": "i7", "name": "하이볼", "category": "cocktail", "price": 8000, "cost": 1900, "signature": False},
            {"id": "i8", "name": "생맥주", "category": "beer", "price": 7000, "cost": 2100, "signature": False},
            {"id": "i9", "name": "사케 (1홉)", "category": "traditional", "price": 9000, "cost": 3600, "signature": False},
            {"id": "i10", "name": "매실주 하이볼", "category": "cocktail", "price": 9000, "cost": 2300, "signature": False},
            {"id": "i11", "name": "아게다시도후", "category": "japanese", "price": 9000, "cost": 2200, "signature": False},
            {"id": "i12", "name": "마약 계란", "category": "japanese", "price": 5000, "cost": 1100, "signature": False},
        ],
    },
]


def list_presets() -> list[dict[str, Any]]:
    """Presets without internal fields the client does not need."""
    return deepcopy(PRESETS)


def get_preset(preset_id: str) -> dict[str, Any] | None:
    for preset in PRESETS:
        if preset["id"] == preset_id:
            return deepcopy(preset)
    return None
