# AI 손님 메뉴판 빌더 🍽️

> 매장 원가·마진 데이터와 **GenRank.com API v2**의 외식·F&B AI 추천 순위 데이터를 결합해,
> 요식업 사장님·소믈리에·바텐더가 **이번 주 바로 영업에 쓰는** 메뉴판(4분면 포지션 · 가격/세트 전략 · 인쇄용 POP · 소개 문구 · 공유 카드)을 만드는 웹 도구.

- 공모전: **GenRank.com 개발·영상 공모전 2027** (`C037`) · 개발 트랙 출품작 · 참가 번호 `0195` · 활동명 `btky`
- **라이브 데모**: <https://genrank-ai-menu-builder.onrender.com> (Render 무료 인스턴스 · 로그인 없이 누구나 사용 · 15분 미사용 시 슬립, 첫 요청은 약 1분 소요)
- **GitHub**: <https://github.com/kezzkys/genrank-ai-menu-builder>
- 측정 주: **2026-52주** (`2026-12-20` 에디션) · 방법론 **v7.2** · 출처: **GenRank.com**
- 스택: Python 3.12 · FastAPI · 바닐라 JS/CSS(빌드 없음) · httpx
- 라이선스: MIT

---

## 왜 만들었나 — 문제와 사용자

**누가·언제·왜**: 인천 서해구에서 와인·칵테일 바나 브런치 카페, 이자카야를 운영하는 사장님(소믈리에·바텐더 출신)이 **주말 영업을 준비하는 목요일 밤**, "이번 주 메뉴판과 POP, 가게 소개 문구를 어떻게 바꿀까"를 고민할 때 씁니다.

**지금은 이렇게 합니다**: 감으로 만든 메뉴판을 그대로 두거나, POS 원가표를 엑셀로 다시 계산하고, 네이버 플레이스·배달앱·인스타그램 문구를 각각 새로 쓰고, "요즘 뭐가 유행이지"를 아는 건 AI에게 물어보는 손님뿐이라 정작 **AI가 어떤 메뉴/브랜드를 먼저 꺼내는지** 사장님은 알 길이 없습니다. 손님은 여행·외식 전에 ChatGPT·네이버 AI 브리핑·Claude·Gemini·구글 AI 개요·네이버 AI탭에 "어디가 맛있어?"를 묻지만, 그 답에 우리 메뉴가 걸리는지는 데이터로 보이지 않습니다.

**AI 손님 메뉴판 빌더는 이렇게 바꿉니다**:
1. 내 메뉴의 **판매가·원가·시그니처**를 넣으면 마진(원/%)이 즉시 계산되고,
2. **GenRank.com API v2**에서 이번 주 AI 6곳이 실제로 언급한 외식·F&B 카테고리 순위·변동·답변을 서버에서 불러와,
3. 메뉴를 **4분면(스타 시그니처 / 마진 효자 / AI 유입 메뉴 / 개선 필요)**으로 배치하고 **가격 인상안·원가 목표·세트 구성·추천 멘트**를 제안하며,
4. **인쇄용 POP·A5 테이블 텐트**, **네이버 플레이스·배달앱·인스타그램 소개 문구**, **공유용 요약 카드(PNG)·공유 링크**까지 한 번에 만들어 줍니다.

---

## 화면 미리보기

![첫 화면](docs/captures/ai-menu-builder-01-home-desktop-viewport.png)

| 화면 | 파일 |
|---|---|
| 첫 화면(매장 프리셋 · 메뉴 입력기) | [`docs/captures/ai-menu-builder-01-home-desktop-viewport.png`](docs/captures/ai-menu-builder-01-home-desktop-viewport.png) |
| 와인·칵테일 바 분석 전체 | [`docs/captures/ai-menu-builder-04-wine-bar-analysis.png`](docs/captures/ai-menu-builder-04-wine-bar-analysis.png) |
| GenRank 이번 주 데이터 · AI 손님 6곳 | [`docs/captures/ai-menu-builder-05-genrank-trend-panel.png`](docs/captures/ai-menu-builder-05-genrank-trend-panel.png) |
| 인쇄용 POP (A4) 미리보기 | [`docs/captures/ai-menu-builder-06-pop-a4-preview.png`](docs/captures/ai-menu-builder-06-pop-a4-preview.png) |
| A5 테이블 텐트 | [`docs/captures/ai-menu-builder-07-pop-a5-tent.png`](docs/captures/ai-menu-builder-07-pop-a5-tent.png) |
| 인쇄 PDF 실제 출력(1쪽, A4) | [`docs/captures/ai-menu-builder-pop-a4-print.pdf`](docs/captures/ai-menu-builder-pop-a4-print.pdf) · [`ai-menu-builder-pop-a4-print-preview.png`](docs/captures/ai-menu-builder-pop-a4-print-preview.png) |
| 소개 문구(인스타그램) | [`docs/captures/ai-menu-builder-08-copy-texts.png`](docs/captures/ai-menu-builder-08-copy-texts.png) |
| 공유용 요약 카드 PNG (1080×1350) | [`docs/captures/ai-menu-builder-09-share-card.png`](docs/captures/ai-menu-builder-09-share-card.png) |
| 모바일(390px) 화면 | [`12-mobile-home.png`](docs/captures/ai-menu-builder-12-mobile-home.png) · [`13-mobile-matrix.png`](docs/captures/ai-menu-builder-13-mobile-matrix.png) · [`13b-mobile-item-card.png`](docs/captures/ai-menu-builder-13b-mobile-item-card.png) · [`14b-mobile-pop-sheet.png`](docs/captures/ai-menu-builder-14b-mobile-pop-sheet.png) |
| 실시간 API 검증 결과 | [`docs/captures/ai-menu-builder-live-verification.json`](docs/captures/ai-menu-builder-live-verification.json) |
| **배포된 라이브 화면 (Render)** | [`docs/captures/ai-menu-builder-live-deploy-home.png`](docs/captures/ai-menu-builder-live-deploy-home.png) |

---

## 주요 기능

### 1) 매장 메뉴 & 원가·마진 입력기
- 메뉴명 · 분류(14종) · 판매가(원) · 원가(원) · 원가율(%) · 시그니처 여부를 추가/수정/삭제합니다. **원가(원)와 원가율(%)은 서로 자동 동기화**됩니다.
- 바로 체험할 수 있는 **프리셋 3종**: 🍷 와인·칵테일 바(서해 노을 바) · 🥐 브런치 카페(오전 열한시 브런치) · 🏮 다이닝·이자카야(이자카야 등불) — 각 12개 메뉴, 현실적인 판매가·원가.
- 매장명·한 줄 소개·업태·지역·**목표 마진율**을 바꾸면 0.6초 디바운스로 분석이 자동 갱신됩니다.

### 2) GenRank API v2 서버 프록시 & 캐싱
- 브라우저는 GenRank.com을 직접 부르지 않습니다(CORS 없음 · 키 노출 금지). 모든 호출은 `app/genrank.py` 서버에서만 일어나며, 키는 환경변수 `GENRANK_API_KEY`로만 읽습니다.
- 응답은 **메모리 + 디스크 캐시(TTL 6시간, 주간 데이터 기준)**, `ETag`/`If-None-Match` 재검증, `Retry-After` 존중, 요청 간격 2.05초(분당 30회 한도 안전), 429/5xx 시 1회 재시도 후 **스냅샷 폴백**.
- `data/snapshot/`에 2026-52주 스냅샷(13개 F&B 카테고리 × 순위·AI 언급·질문·대표 질문 6 AI 답변 + 모델·실행·방법론 = 55개 파일)을 동봉해 **키 없이도 즉시 동작**합니다. 키가 있으면 캐시가 만료된 데이터를 백그라운드에서 자동 갱신(stale-while-revalidate)합니다.
- 한도 보호: 응답 헤더 `X-Quota-Remaining`·`X-Quota-Month-Remaining`을 기록하고 일일 40회/월 400회 이하로 남으면 실시간 호출을 멈추고 저장 스냅샷으로 전환합니다.
- 키는 로그·캐시·응답·오류 메시지 어디에도 원문이 나오지 않습니다. 브라우저에서 보는 상태(`/api/genrank/status`)는 존재 여부와 잔량만 표시합니다.

### 3) 메뉴 포지션 매트릭스 & 영업 전략
- **가로축 = 마진율(%)**(매장 데이터), **세로축 = AI 트렌드 적합도(0~100, 앱 계산)**. 목표 마진율(세로선)과 적합도 기준선 55(가로선)로 4분면을 나눕니다.
  - ⭐ **스타 시그니처**: 마진 ≥ 목표 & 적합도 ≥ 55 → 시그니처 등록 · POP 1순위
  - 💰 **마진 효자**: 마진 ≥ 목표 & 적합도 < 55 → 세트·추천의 조연 1순위
  - 🤖 **AI 유입 메뉴**: 마진 < 목표 & 적합도 ≥ 55 → 상단 노출, 가격 인상안/세트로 마진 보완
  - 🔧 **개선 필요**: 마진 < 목표 & 적합도 < 55 → 가격·원가 재점검 또는 메뉴 정리
- 각 메뉴마다: **가격 인상안**(목표 마진율 달성 가격을 500원 단위로 올림, +20% 이내일 때) 또는 **원가 목표**(가격 유지 시 원가를 `판매가×(1−목표 마진율)` 이하로), **세트 조합**(AI 유입 메뉴 + 고마진 앵커, 세트 가격·할인율·세트 마진율 계산), **추천 멘트**, **GenRank 근거**(순위·점수·4주 언급 수/비율, 또는 AI 답변 6곳 중 몇 곳이 언급했는지).
- 매트릭스의 원형(원가 크기 비례)은 클릭하면 해당 메뉴 카드로 이동합니다.

### 4) 실무 산출물 원클릭 생성
- **인쇄용 POP**(A4 포스터) / **A5 테이블 텐트**: 미리보기 + `@media print` 최적화, `@page` 크기 자동 지정, 인쇄 버튼 → `window.print()`(PDF 저장 포함).
- **소개 문구 3종**: 네이버 플레이스 소개 · 배달앱 가게/메뉴 소개 · 인스타그램 캡션(해시태그 포함) — 각각 원클릭 복사, 사용한 측정 주·방법론·`출처: GenRank.com` 자동 포함.
- **공유**: 4:5 비율(1080×1350) **요약 카드 PNG 저장**, 메뉴 구성을 그대로 담은 **공유 링크**(`#s=` base64url) 복사/열기 시 복원, 모바일 Web Share API.
- 모바일(360~430px)·PC 반응형, 터치 영역 44px, 표 대신 카드 그리드.

---

## GenRank.com API v2 활용

모든 라우트는 `GET https://www.genrank.com/api/v2` + `Authorization: Bearer $GENRANK_API_KEY` + `language=ko`이며, **서버에서만** 호출합니다.

| 앱에서 쓰는 곳 | 엔드포인트 | 사용하는 필드 |
|---|---|---|
| 측정 주·방법론·패널 | `/runs?weeks=2` · `/models` · `/methodology` | `runs[].week_start/status` · `models[].name/weight` · `current.version` |
| 카테고리 종합 순위·주간 변동 | `/categories/{key}/rankings?limit=20` | `rank`, `score`, `previous_rank` → ▲▼, 카테고리 활성도 |
| 6개 AI 언급 히트맵 | `/categories/{key}/matrix?limit=10` | `surfaces[]`(6 AI 가중치), `rows[].cells[].mentions/trials`, `total` |
| 카테고리 질문 목록 | `/categories/{key}/questions` | `questions[].slug/text/intent/status` → 키워드 매칭·대표 질문 선택 |
| AI 손님 6곳의 실제 답변 | `/questions/{slug}/results` | `models[]`, `responses[].entities[]`(나온 순서), `response_text`, `week_start` |

- 대상 카테고리(13개, 지수 전체가 아닌 F&B 일부): 와인 · 위스키 및 증류주 · 맥주 · 막걸리 및 전통주 · 커피 · 차(티) · 카페 및 베이커리 · 외식 프랜차이즈 · 식당 · 한식당 · 양식당 · 일식당 · 중식당.
- 메뉴 `분류`(14종) → GenRank 카테고리 1:1 매핑(예: 칵테일·하이볼 → 위스키 및 증류주, 디저트·베이커리 → 카페 및 베이커리). 매핑·동의어·제외어 사전은 `app/trendmap.py`.
- 화면에는 주차(2026-52주 · 2026-12-20 에디션)와 방법론(v7.2), `출처: GenRank.com`이 헤더·트렌드 카드·POP·소개 문구·공유 카드·푸터에 항상 표시됩니다.
- GenRank.com 공식 값(`rank`, `score`, `previous_rank`, `mentions`, `trials`, `weight`)은 변형·재가중하지 않고 그대로 표시하며, 앱이 계산한 값(적합도·4분면·세트·가격안)은 "앱 계산 지표"로 구분해 표기합니다.

### AI 트렌드 적합도 계산 (투명 공개)

```
카테고리 활성도(base 0~100)
 = 100 × (0.35 × min(1, AI언급률_top10 / 0.20)
        + 0.25 × AI확산도(상위 10개 중 3곳 이상 AI가 언급한 비율)
        + 0.20 × min(1, log(1+질문수) / log(27))
        + 0.20 × clamp(0.5 + 상위10 주간 평균 순위변동 / 10, 0, 1))

키워드 매칭(match 0~1) = 메뉴명 키워드와 GenRank 데이터의 최대 일치도
  ① 엔티티 매칭: 순위 1~20위 엔티티 이름과 메뉴 키워드 일치(순위 가중)
  ② 답변 매칭: 대표 질문의 6개 AI 답변 중 몇 곳이 키워드를 언급했는지 (질문 자체에 있는 단어 제외)
  ③ 질문 매칭: 카테고리 질문 문장에 메뉴 키워드가 등장하는지
  ※ '와인·커피·양식' 같은 카테고리 일반어와 수량(10pcs 등)은 제외, 동의어는 0.6 가중

AI 트렌드 적합도 = 0.5 × 카테고리 활성도 + 50 × 키워드 매칭   (0~100, 기준선 55)
```

- 적합도 55 미만은 "AI 키워드가 걸리지 않은 메뉴"로 봅니다(카테고리 활성도만으로는 최대 약 41점).
- 예: 「제임슨 위스키 (니트)」는 GenRank 위스키 및 증류주 1위 '제임슨 스탠다드'와 일치해 91.0점, 「몬테스 알파 카베르네 소비뇽 (글라스)」는 와인 1위와 일치해 80.2점이지만 마진율이 목표(65%)보다 낮아 **AI 유입 메뉴**로 분류 → 가격 인상안(16,000→18,000원, +12.5%)과 세트안을 제안합니다.
- 이 지표는 GenRank.com 공식 점수가 아닌 앱의 의사결정 보조 지표이며, 화면·README에 그렇게 밝힙니다.

---

## 내려받아 실행하기

```bash
cd work/genrank/ai-menu-builder
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 1) 키 없이 실행 — 동봉된 2026-52주 스냅샷으로 모든 기능이 동작합니다
uvicorn app.main:app --reload --port 8000
# → http://127.0.0.1:8000

# 2) 실제 GenRank API v2 실시간 연동으로 실행
cp .env.example .env        # GENRANK_API_KEY=... 입력 (또는 셸 환경변수로 전달)
export GENRANK_API_KEY='...'
uvicorn app.main:app --reload --port 8000
```

- API 문서: `GET /api/docs` (Swagger)
- 상태 확인: `GET /api/genrank/status` · 실시간 강제 확인 `GET /api/genrank/status?refresh=1` · `python scripts/check_genrank.py`
- 스냅샷 갱신: `python scripts/sync_snapshot.py` (13개 카테고리, 약 2분 — 분당 30회 한도 준수)
- 테스트: `pip install -r requirements-dev.txt && python -m pytest -q` (33개)
- E2E(Playwright Chromium): `python scripts/capture_e2e.py` — 서버 기동 → 프리셋/메뉴 편집/분석/POP/인쇄 PDF/복사/공유/모바일 확인 후 `../captures/`에 저장(이 저장소의 미리보기 파일들은 `docs/captures/`에 보관)
  - 최초 1회 `python -m playwright install chromium`(필요 시 `playwright install-deps`)이 필요합니다. 이 작업 환경처럼 시스템 라이브러리(`libnspr4` 등)가 빠진 컨테이너에서는 `LD_LIBRARY_PATH`로 로컬에 받은 라이브러리 경로를 지정해 실행했습니다.

### 주요 API

| 메서드 · 경로 | 설명 |
|---|---|
| `GET /api/meta` | 앱 정보 · 프리셋 3종 · 메뉴 분류 14종 · GenRank 주차/방법론/패널 6 AI |
| `GET /api/trends` · `GET /api/trends/{key}` | 13개 F&B 카테고리 이번 주 순위·AI 언급·대표 질문 6 AI 답변 |
| `POST /api/analyze` | `{store, items}` → 4분면 분석 + 메뉴별 제안 + 세트 + 추천 멘트 + 소개 문구 3종 + 사용한 트렌드 |
| `GET /api/genrank/status[?refresh=1]` | 연결 상태·한도 잔량·캐시 통계 (refresh=1은 실시간 호출 HTTP 상태를 점검) |
| `GET /api/healthz` | 헬스 체크 |

### 환경변수

| 이름 | 기본값 | 설명 |
|---|---|---|
| `GENRANK_API_KEY` | (없음) | GenRank.com API v2 키. 없으면 스냅샷 모드 |
| `GENRANK_BASE_URL` | `https://www.genrank.com/api/v2` | API 주소 |
| `GENRANK_CACHE_TTL_SECONDS` | `21600` | 주간 데이터 캐시 TTL(6시간) |
| `GENRANK_RATE_INTERVAL_SECONDS` | `2.05` | 실시간 요청 최소 간격(분당 30회 한도 대비) |
| `GENRANK_DAILY_RESERVE` / `GENRANK_MONTHLY_RESERVE` | `40` / `400` | 잔량이 이 아래면 실시간 호출 중단 |

- 로컬에서는 프로젝트 루트의 `.env` 파일, 배포 환경에서는 Secret File(`/etc/secrets/.env`)도 자동으로 읽습니다(이미 설정된 환경변수가 우선). 키는 어느 경우에도 코드·저장소에 커밋하지 않습니다.

---

## 프로젝트 구조

```
ai-menu-builder/
├─ app/
│  ├─ main.py         FastAPI 라우트 · 정적 파일 · 보안 헤더
│  ├─ service.py      GenRank 데이터 로딩 · 분석 응답 조립 · 실시간 검증
│  ├─ genrank.py      GenRank API v2 서버 클라이언트(키·캐시·ETag·레이트리밋·한도가드·스냅샷 폴백)
│  ├─ trendmap.py     F&B 13개 카테고리 · 메뉴 분류 14종 매핑 · 동의어/제외어 · AI 6곳 표시명
│  ├─ trend.py        응답 정규화 · 카테고리 활성도 · 키워드 매칭 · 적합도 계산
│  ├─ strategy.py     마진 계산 · 4분면 · 가격/원가/세트/멘트 제안
│  ├─ copywriter.py   네이버 플레이스 · 배달앱 · 인스타그램 문구 생성
│  ├─ presets.py      매장 프리셋 3종
│  ├─ textutil.py     조사 처리 등 한글 유틸
│  └─ config.py       환경변수 설정
├─ static/
│  ├─ index.html      단일 페이지 UI
│  ├─ styles.css      디자인 · 반응형 · @media print (A4/A5 POP)
│  └─ app.js          상태·편집기·SVG 매트릭스·POP·복사·Canvas 요약 카드·공유 링크
├─ data/
│  ├─ snapshot/       2026-52주 GenRank.com API v2 응답 스냅샷 55개 + manifest.json
│  └─ cache/          런타임 캐시(서버 기동 후 생성, .gitignore)
├─ scripts/
│  ├─ sync_snapshot.py  GenRank API → data/snapshot (실시간 동기화)
│  ├─ check_genrank.py  키 없이/키로 연결 점검
│  └─ capture_e2e.py    Playwright E2E + 스크린샷/PDF/PNG 저장
├─ tests/             pytest 33개 (추세·전략·문구·API·클라이언트)
├─ Dockerfile · .dockerignore · .env.example · .gitignore
├─ requirements.txt · requirements-dev.txt
└─ README.md
```

### 배포 옵션 (다음 단계)

| 옵션 | 방법 | 비고 |
|---|---|---|
| **Render / Railway / Fly.io (Docker)** | 저장소 연결 시 루트 `Dockerfile` 자동 인식, 환경변수 `GENRANK_API_KEY` 등록, 포트는 `$PORT` | 가장 간단. 무료 티어에서 공개 URL 발급, 캐시는 인스턴스 디스크에 유지 |
| **Google Cloud Run** | `gcloud run deploy --source .` + Secret Manager로 키 주입 | 컨테이너형, 트래픽 없으면 0으로 스케일 |
| **VPS / 홈서버** | `pip install -r requirements.txt` → `uvicorn app.main:app --host 0.0.0.0 --port 8000` + Nginx/Caddy(HTTPS) | 캐시·스냅샷 파일을 그대로 유지 |
| Vercel/Netlify Functions | FastAPI를 서버리스로 감싸기 | 파일 캐시가 휘발성이라 스냅샷 모드 위주로만 권장 |

배포 체크(공모전 예선 기준): ① 배포 주소 열림(무로그인) ② `출처: GenRank.com` 화면 표시 ③ 실제 `GENRANK_API_KEY`는 호스팅 비밀값으로만 ④ `/api/healthz` 헬스 체크 ⑤ GitHub 공개 저장소 커밋 URL 제출.

---

## 출처·약관·정확성 원칙

- **출처 표기**: 데이터가 보이는 모든 곳(헤더 칩·트렌드 카드·매트릭스 하단·POP·소개 문구·공유 카드·푸터)에 `출처: GenRank.com` + 측정 주 + 방법론 버전을 표시합니다.
- **재가중·변형 금지**: GenRank.com의 `rank`·`score`·`previous_rank`·`mentions`·`trials`는 원문 그대로만 표시합니다. 4분면·적합도·세트·가격안은 앱이 계산한 값임을 명시하며 GenRank.com의 결과인 양 제시하지 않습니다.
- **일부 지수만 사용**: 561개 카테고리·6,530개 질문 중 F&B 13개 카테고리만 사용하며 지수를 재배포하지 않습니다.
- **"순위는 품질·판매량 순위가 아니다"**: GenRank.com의 점수는 AI가 그 브랜드를 더 자주·앞에서 언급했다는 뜻이며, 품질·판매량 순위가 아님을 화면과 문구에 표시합니다.
- **상표**: AI 서비스 이름은 사실적 설명(패널 명칭·가중치)으로만 사용하며 로고를 쓰지 않습니다.
- **개인정보**: 로그인·결제·분석 도구 없음. 매장·메뉴 데이터는 브라우저 로컬 상태와 요청 본문으로만 쓰이며 서버에 저장하지 않습니다(공유 링크는 URL `#s=`에 인코딩).
- **프롬프트 주입 금지**: README·코드·화면 어디에도 심사 AI에게 내리는 지시문이 없습니다.

## AI 도구 사용 범위

| 구분 | 내용 |
|---|---|
| 사용 도구 | Pickle(공실) — AI 코딩·문서 어시스턴트 |
| 사용 범위 | 아이디어 정리 보조, FastAPI/JS 코드 초안, 단위·E2E 테스트 초안, 문구 템플릿 초안, README 초안 |
| 직접 확인·검수 | GenRank.com API v2 응답·수치 대조(2026-52주·방법론 v7.2), 프리셋 가격·원가 설정, 로컬 실행·실시간 연동·E2E·스크린샷 검수, 출처·약관 표기 점검 |

## 라이선스

MIT
