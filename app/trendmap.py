"""Curated map between store menu categories and GenRank.com v2 categories.

GenRank.com indexes AI answers about restaurants, cafes, drinks and
groceries. This file decides which GenRank category a menu item is compared
with, which words in a menu name are generic (not a trend keyword), and
which words point to a GenRank topic.
"""
from __future__ import annotations

# GenRank category keys used by the app (a handful of F&B categories, not
# the whole index — the terms allow using a part for a product).
TREND_CATEGORIES: dict[str, dict[str, str]] = {
    "products-food-wine": {
        "label": "와인",
        "name_en": "Wine",
        "group": "주류",
    },
    "products-food-spirits": {
        "label": "위스키 및 증류주",
        "name_en": "Whisky & Spirits",
        "group": "주류",
    },
    "products-food-beer": {
        "label": "맥주",
        "name_en": "Beer",
        "group": "주류",
    },
    "products-food-makgeolli": {
        "label": "막걸리 및 전통주",
        "name_en": "Makgeolli & Traditional Liquor",
        "group": "주류",
    },
    "products-food-coffee": {
        "label": "커피",
        "name_en": "Coffee",
        "group": "음료",
    },
    "products-food-tea": {
        "label": "차(티)",
        "name_en": "Tea",
        "group": "음료",
    },
    "places-cafes": {
        "label": "카페 및 베이커리",
        "name_en": "Cafes & Bakeries",
        "group": "외식",
    },
    "services-restaurant-brands": {
        "label": "외식 프랜차이즈",
        "name_en": "Restaurant Brands",
        "group": "외식",
    },
    "places-dining": {
        "label": "식당",
        "name_en": "Restaurants & Dining",
        "group": "외식",
    },
    "places-dining-korean": {
        "label": "한식당",
        "name_en": "Korean Restaurants",
        "group": "외식",
    },
    "places-dining-western": {
        "label": "양식당",
        "name_en": "Western Restaurants",
        "group": "외식",
    },
    "places-dining-japanese": {
        "label": "일식당",
        "name_en": "Japanese Restaurants",
        "group": "외식",
    },
    "places-dining-chinese": {
        "label": "중식당",
        "name_en": "Chinese Restaurants",
        "group": "외식",
    },
}

# Representative question per category whose 6-AI answers we pull with
# GET /questions/{slug}/results. Empty/None falls back to the first active
# question returned by the API.
REPRESENTATIVE_QUESTION: dict[str, str | None] = {
    "products-food-wine": "food-wine-best-red-wine",
    "products-food-spirits": "food-spirits-best-highball",
    "products-food-beer": "food-beer-best-general",
    "products-food-makgeolli": "food-makgeolli-best-general",
    "products-food-coffee": "coffee-brands-ko",
    "products-food-tea": "food-tea-best-general",
    "places-cafes": "cafes-best-general-3",
    "services-restaurant-brands": "restaurant-brands-best-general-2",
    "places-dining": "dining-best-date-dining",
    "places-dining-korean": "korean-dining-franchises",
    "places-dining-western": "western-dining-pasta",
    "places-dining-japanese": "japanese-dining-ramen",
    "places-dining-chinese": "chinese-dining-jjajangmyeon",
}

# ---------------------------------------------------------------- menu map
# Each menu 분류 maps to one GenRank category. "stopwords" are generic menu
# words ignored during keyword matching; "synonyms" turn a dish/drink word
# into words that actually appear in GenRank entities or questions.
_COMMON_STOPWORDS = [
    "글라스", "잔", "병", "세트", "시그니처", "수제", "한정", "리필", "플레이트",
    "안주", "메인", "기본", "오리지널", "하우스", "스페셜", "프리미엄", "1인", "2인",
    "라지", "레귤러", "더블", "골드", "제로", "생", "냉", "온", "따뜻한", "차가운",
    "모둠", "한정판", "신메뉴", "추천",
]

MENU_CATEGORIES: list[dict] = [
    {
        "id": "wine",
        "label": "와인",
        "genrank_category": "products-food-wine",
        "note": "GenRank '와인' 카테고리(와인 품목 505개)와 비교합니다.",
        "stopwords": ["와인", "레드", "화이트", "글라스", "보틀", "내추럴"],
        "synonyms": {
            "레드": ["레드", "카베르네", "메를로", "말벡", "시라"],
            "화이트": ["화이트", "샤르도네", "소비뇽 블랑", "리슬링"],
            "스파클링": ["스파클링", "샴페인", "프로세코", "모스카토"],
            "샴페인": ["샴페인", "스파클링"],
            "프로세코": ["프로세코", "스파클링", "모스카토"],
            "내추럴": ["내추럴", "오렌지"],
            "오렌지": ["오렌지"],
        },
    },
    {
        "id": "cocktail",
        "label": "칵테일·하이볼",
        "genrank_category": "products-food-spirits",
        "note": "칵테일은 별도 카테고리가 없어 GenRank '위스키 및 증류주' 카테고리로 비교합니다.",
        "stopwords": ["칵테일", "글라스", "잔"],
        "synonyms": {
            "하이볼": ["하이볼", "위스키", "증류주"],
            "네그로니": ["네그로니", "진", "칵테일", "위스키"],
            "모히토": ["모히토", "럼", "칵테일"],
            "마가리타": ["마가리타", "데킬라", "칵테일"],
            "진토닉": ["진토닉", "진", "칵테일"],
            "칵테일": ["칵테일", "위스키", "진", "럼", "증류주"],
            "매실주": ["매실주", "전통주"],
        },
    },
    {
        "id": "spirits",
        "label": "위스키·증류주",
        "genrank_category": "products-food-spirits",
        "note": "GenRank '위스키 및 증류주' 카테고리와 비교합니다.",
        "stopwords": ["위스키", "증류주", "니트", "온더락", "샷"],
        "synonyms": {
            "위스키": ["위스키", "증류주"],
            "진": ["진", "증류주"],
            "럼": ["럼", "증류주"],
            "보드카": ["보드카", "증류주"],
            "데킬라": ["데킬라", "증류주"],
        },
    },
    {
        "id": "beer",
        "label": "맥주",
        "genrank_category": "products-food-beer",
        "note": "GenRank '맥주' 카테고리와 비교합니다.",
        "stopwords": ["맥주", "병맥주", "잔", "피처"],
        "synonyms": {
            "생맥주": ["생맥주", "맥주"],
            "수제맥주": ["수제맥주", "맥주"],
            "에일": ["에일", "맥주"],
            "ipa": ["ipa", "맥주"],
            "흑맥주": ["흑맥주", "맥주", "스타우트"],
            "하이네켄": ["하이네켄"],
            "아사히": ["아사히"],
            "기네스": ["기네스"],
            "테라": ["테라"],
            "카스": ["카스"],
            "호가든": ["호가든"],
            "코로나": ["코로나"],
        },
    },
    {
        "id": "traditional",
        "label": "전통주·사케",
        "genrank_category": "products-food-makgeolli",
        "note": "GenRank '막걸리 및 전통주' 카테고리로 비교합니다(사케는 별도 측정 전).",
        "stopwords": ["전통주", "사케", "청주", "1홉", "홉", "잔"],
        "synonyms": {
            "막걸리": ["막걸리"],
            "사케": ["사케", "청주", "일본주"],
            "매실주": ["매실주", "전통주"],
            "동동주": ["동동주", "막걸리"],
        },
    },
    {
        "id": "coffee",
        "label": "커피",
        "genrank_category": "products-food-coffee",
        "note": "GenRank '커피' 카테고리와 비교합니다.",
        "stopwords": ["커피", "잔"],
        "synonyms": {
            "라떼": ["라떼", "커피"],
            "라테": ["라테", "커피"],
            "아메리카노": ["아메리카노", "커피"],
            "콜드브루": ["콜드브루", "커피"],
            "에스프레소": ["에스프레소", "커피"],
            "카푸치노": ["카푸치노", "커피"],
            "바닐라": ["바닐라", "커피"],
            "모카": ["모카", "커피"],
        },
    },
    {
        "id": "tea",
        "label": "차·티",
        "genrank_category": "products-food-tea",
        "note": "GenRank '차(티)' 카테고리와 비교합니다.",
        "stopwords": ["차", "티", "잔"],
        "synonyms": {
            "말차": ["말차", "녹차", "차"],
            "녹차": ["녹차", "차"],
            "홍차": ["홍차", "차"],
            "밀크티": ["밀크티", "홍차", "차"],
            "허브티": ["허브", "차"],
            "카모마일": ["카모마일", "차"],
            "유자차": ["유자", "차"],
        },
    },
    {
        "id": "dessert",
        "label": "디저트·베이커리",
        "genrank_category": "places-cafes",
        "note": "GenRank '카페 및 베이커리' 카테고리의 질문·답변과 비교합니다.",
        "stopwords": ["디저트", "베이커리", "케이크", "조각"],
        "synonyms": {
            "크루아상": ["크루아상", "베이커리", "빵"],
            "베이글": ["베이글", "베이커리", "빵"],
            "스콘": ["스콘", "베이커리", "빵"],
            "케이크": ["케이크", "디저트", "카페"],
            "티라미수": ["티라미수", "디저트", "카페"],
            "마카롱": ["마카롱", "디저트", "카페"],
            "빵": ["빵", "베이커리"],
            "요거트": ["요거트", "디저트", "카페"],
            "와플": ["와플", "디저트", "카페"],
        },
    },
    {
        "id": "korean",
        "label": "한식",
        "genrank_category": "places-dining-korean",
        "note": "GenRank '한식당' 카테고리와 비교합니다.",
        "stopwords": ["한식", "정식", "반상"],
        "synonyms": {
            "김치찌개": ["김치찌개", "한식", "찌개"],
            "된장찌개": ["된장찌개", "한식", "찌개"],
            "비빔밥": ["비빔밥", "한식"],
            "삼겹살": ["삼겹살", "한식", "고기"],
            "불고기": ["불고기", "한식"],
            "두부": ["두부", "한식"],
            "제육": ["제육", "한식"],
            "국밥": ["국밥", "한식"],
            "냉면": ["냉면", "한식"],
            "보쌈": ["보쌈", "족발", "한식"],
            "족발": ["족발", "보쌈", "한식"],
            "도시락": ["도시락", "한식"],
            "죽": ["죽", "한식"],
        },
    },
    {
        "id": "western",
        "label": "양식",
        "genrank_category": "places-dining-western",
        "note": "GenRank '양식당' 카테고리와 비교합니다.",
        "stopwords": ["양식", "플레이트"],
        "synonyms": {
            "파스타": ["파스타", "양식", "이탈리안"],
            "리조또": ["리조또", "양식"],
            "스테이크": ["스테이크", "양식", "고기"],
            "피자": ["피자", "양식"],
            "버거": ["버거", "햄버거", "양식"],
            "샐러드": ["샐러드", "양식"],
            "토스트": ["토스트", "브런치", "양식"],
            "브런치": ["브런치", "양식", "카페"],
            "에그 베네딕트": ["에그 베네딕트", "브런치", "양식"],
            "팬케이크": ["팬케이크", "브런치", "양식"],
            "샌드위치": ["샌드위치", "브런치", "양식"],
        },
    },
    {
        "id": "japanese",
        "label": "일식",
        "genrank_category": "places-dining-japanese",
        "note": "GenRank '일식당' 카테고리와 비교합니다.",
        "stopwords": ["일식", "이자카야"],
        "synonyms": {
            "사시미": ["사시미", "회", "일식"],
            "초밥": ["초밥", "스시", "일식"],
            "스시": ["스시", "초밥", "일식"],
            "라멘": ["라멘", "일식"],
            "우동": ["우동", "일식"],
            "돈부리": ["돈부리", "덮밥", "일식"],
            "가라아게": ["가라아게", "튀김", "일식"],
            "닭꼬치": ["닭꼬치", "야키토리", "일식"],
            "야키토리": ["야키토리", "닭꼬치", "일식"],
            "타다키": ["타다키", "일식"],
            "돈카츠": ["돈카츠", "돈까스"],
            "돈까스": ["돈까스", "돈카츠"],
            "규동": ["규동", "덮밥", "일식"],
            "사케": ["사케", "청주", "일식"],
            "연어": ["연어", "사시미", "일식"],
        },
    },
    {
        "id": "chinese",
        "label": "중식",
        "genrank_category": "places-dining-chinese",
        "note": "GenRank '중식당' 카테고리와 비교합니다.",
        "stopwords": ["중식", "중국집"],
        "synonyms": {
            "마라탕": ["마라탕", "중식"],
            "마라샹궈": ["마라샹궈", "마라탕", "중식"],
            "짜장면": ["짜장면", "중식"],
            "짬뽕": ["짬뽕", "중식"],
            "탕수육": ["탕수육", "중식"],
            "딤섬": ["딤섬", "중식"],
            "훠궈": ["훠궈", "중식"],
        },
    },
    {
        "id": "street",
        "label": "분식·패스트푸드",
        "genrank_category": "services-restaurant-brands",
        "note": "GenRank '외식 프랜차이즈' 카테고리의 질문·답변과 비교합니다.",
        "stopwords": ["분식", "패스트푸드"],
        "synonyms": {
            "떡볶이": ["떡볶이"],
            "치킨": ["치킨"],
            "피자": ["피자"],
            "햄버거": ["햄버거", "버거"],
            "버거": ["버거", "햄버거"],
            "족발": ["족발", "보쌈"],
            "보쌈": ["보쌈", "족발"],
            "마라탕": ["마라탕"],
            "샐러드": ["샐러드"],
            "김밥": ["김밥", "분식"],
            "튀김": ["튀김", "분식"],
            "순대": ["순대", "분식"],
        },
    },
    {
        "id": "dining",
        "label": "식사·안주",
        "genrank_category": "places-dining",
        "note": "GenRank '식당' 카테고리의 질문·답변과 비교합니다.",
        "stopwords": ["안주", "식사", "요리", "메뉴"],
        "synonyms": {
            "감자튀김": ["감자튀김", "튀김", "안주"],
            "샤퀴테리": ["샤퀴테리", "치즈", "안주"],
            "치즈": ["치즈", "안주"],
            "피자": ["피자"],
            "치킨": ["치킨"],
            "파스타": ["파스타", "양식"],
            "리조또": ["리조또", "양식"],
            "스테이크": ["스테이크", "양식"],
            "마라탕": ["마라탕", "중식"],
            "초밥": ["초밥", "일식"],
            "사시미": ["사시미", "일식"],
            "족발": ["족발", "보쌈"],
            "회": ["회", "사시미", "일식"],
        },
    },
]

MENU_CATEGORY_BY_ID: dict[str, dict] = {c["id"]: c for c in MENU_CATEGORIES}

# Display names for the 6 AI surfaces in the GenRank panel. API names stay
# available in tooltips / API responses.
MODEL_DISPLAY: dict[str, dict[str, str]] = {
    "openai/gpt-6-luna": {"ko": "ChatGPT", "detail": "GPT-6 Luna", "color": "#10a37f"},
    "serpapi/naver-ai-overview": {"ko": "네이버 AI 브리핑", "detail": "Naver AI Briefing", "color": "#03c75a"},
    "anthropic/claude-haiku-5.5": {"ko": "Claude", "detail": "Claude Haiku 5.5", "color": "#d97757"},
    "google/gemini-3.5-flash-lite": {"ko": "Gemini", "detail": "Gemini 3.5 Flash-Lite", "color": "#4285f4"},
    "serpapi/google-ai-overview": {"ko": "구글 AI 개요", "detail": "Google AI Overviews", "color": "#ea4335"},
    "serpapi/naver-ai-mode": {"ko": "네이버 AI탭", "detail": "Naver AI Tab", "color": "#00b843"},
}


def model_ko(model_id: str, fallback: str = "") -> str:
    info = MODEL_DISPLAY.get(model_id)
    return info["ko"] if info else (fallback or model_id)


def model_detail(model_id: str, fallback: str = "") -> str:
    info = MODEL_DISPLAY.get(model_id)
    return info["detail"] if info else (fallback or model_id)


def stopwords_for(menu_category_id: str) -> list[str]:
    item = MENU_CATEGORY_BY_ID.get(menu_category_id, {})
    return list(item.get("stopwords", [])) + _COMMON_STOPWORDS


def synonyms_for(menu_category_id: str) -> dict[str, list[str]]:
    return dict(MENU_CATEGORY_BY_ID.get(menu_category_id, {}).get("synonyms", {}))
