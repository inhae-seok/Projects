# 📈 주식 대시보드 (Quant + All Weather)

Streamlit 기반 멀티페이지 주식 분석 대시보드입니다.
시장 지수 모니터링부터 **퀀트 팩터 분석·종목 추천**, **연금계좌용 All Weather 포트폴리오 리밸런싱**까지 한 곳에서 다룹니다.

데이터는 [FinanceDataReader](https://github.com/FinanceData/FinanceDataReader)(네이버·야후 파이낸스)로 가격을,
[yfinance](https://github.com/ranaroussi/yfinance)로 펀더멘탈을 수집합니다.

---

## 🗂️ 폴더 구성

```
stocks/
├── README.md                    # 이 문서
├── dashboard/                   # 대시보드 애플리케이션
│   ├── main.py                  # 홈 / 진입점
│   ├── config.py                # 지수·종목 정의 (상수)
│   ├── utils.py                 # 가격 데이터 조회 (FDR + 캐싱)
│   ├── factors.py               # 모멘텀·가치·퀄리티 팩터 계산
│   ├── allweather.py            # All Weather 자산배분·리밸런싱·리스크 계산
│   ├── currency.py              # 전체 자산 환노출 집계·조정액 계산
│   ├── allocation.py            # 모멘텀·추세·과열도·분포상 위치·환헤지 손익분기
│   └── pages/                   # Streamlit 멀티페이지 (파일명 숫자 = 사이드바 순서)
│       ├── 1_종합_지수.py
│       ├── 2_종목_분석.py
│       ├── 3_팩터_분석.py
│       ├── 4_종목_추천.py
│       ├── 5_올웨더_포트폴리오.py
│       └── 6_환노출_관리.py
└── docs/                        # 문서
    ├── quant_guide.md           # 퀀트투자 가이드 (팩터 이론·전략·백테스트 지표)
    └── image.png                # 가이드 삽입 이미지
```

`dashboard/`는 **실행되는 코드**, `docs/`는 **읽는 문서**로 분리했습니다.
`docs/`는 앱에서 참조하지 않으므로 문서를 수정해도 대시보드 동작에는 영향이 없습니다.

---

## 🏗️ 구성 방식

계산 로직과 화면(UI)을 분리한 3계층 구조입니다. `pages/`의 각 페이지는 화면 구성만 담당하고,
데이터 수집과 지표 계산은 모두 상위 모듈에 있습니다.

```
pages/*.py          ← 뷰:    Streamlit 위젯 + Altair 차트
   ↓
factors.py / allweather.py   ← 로직:  팩터 스코어링, 리밸런싱, 리스크 지표
   ↓
utils.py (+ config.py)       ← 데이터: FinanceDataReader 조회 · 캐싱 · 상수
```

### 데이터 계층

| 파일 | 역할 |
|---|---|
| `utils.py` | `fetch_stock_data(code, start, end)` — **모든 가격 조회의 단일 창구**. `@st.cache_data(ttl=300)`으로 5분 캐싱하고, 실패 시 빈 DataFrame을 반환해 페이지가 죽지 않게 합니다. |
| `config.py` | 시장 지수 11종(`STOCK_INDEX`), 지수 그룹(`STOCK_INDEX_GROUPS`), 국내·미국 종목(`STOCKS`) 정의 |

펀더멘탈만 예외적으로 `factors.fetch_fundamentals()`가 yfinance를 직접 호출합니다(ttl=3600).

### 로직 계층

**`factors.py`** — 퀀트 3팩터 스코어링

- 유니버스: 국내 15 + 미국 15 대형주 (`TOP_KOR_TICKERS` / `TOP_USA_TICKERS`)
- 모멘텀: 가격 기반. `모멘텀 스코어 = 12M 수익률 − 1M 수익률`, `위험조정 모멘텀 = 12M 수익률 / 12M 변동성`
- 가치: PER · PBR · EV/EBITDA · FCF Yield
- 퀄리티: ROE · ROA · Gross Margin · Debt/Equity
- 스코어링: 지표별 **백분위 순위**(`compute_percentile_rank`, 0~100 · 결측은 0점) → 팩터별 평균(`score_factor_group`) → 3팩터 동일가중 종합 점수

> 한국 주식(`.KS`)은 yfinance에서 `trailingPE`·`priceToBook`이 비어 있는 경우가 많아
> `forwardPE` fallback과 balance_sheet 기반 PBR 직접 계산 보정이 들어가 있습니다.

**`allweather.py`** — 연금계좌 All Weather

- 자산군 4종(`ASSET_CLASSES`): 미국주식 30% / 미국 장기채 40% / 미국 중기채 15% / 금 15%
  (원자재 제외, 금에 흡수 · 전부 국내 상장 ETF라 환율 환산 불필요)
- `compute_rebalance()` — 보유수량·추가납입금·리밸런싱 밴드 입력 → 목표비중 대비 괴리·매매금액·매매수량 산출
- `compute_portfolio_index()` / `compute_risk()` — 고정비중 일일 리밸런싱 가정 지수(시작=100) → 기간수익률·연환산 변동성·MDD
- `correlation_matrix()` — 자산군 간 일간수익률 상관관계

### 뷰 계층 (`pages/`)

| 페이지 | 내용 |
|---|---|
| 📈 **1. 종합 지수** | 지수 14종(주식·**채권**·환율·귀금속·**원자재**·가상자산) 현재가 카드 + 그룹별 정규화 비교 차트. 이어서 자산배분 검토 4개 탭 — **최근 움직임**(기간별 수익률 히트맵 · 추세 · RSI · 이격 Z · 상태 판정) / **장기 위치**(분포상 백분위) / **환율 판단**(환전·환헤지 + 손익분기) / **상관관계** |
| 🏢 **2. 종목 분석** | 개별 종목 선택 → 기간별 주가 흐름 |
| 📊 **3. 팩터 분석** | 종합/모멘텀/가치/퀄리티 4개 탭 · 순위 바차트, 지표 산점도, 개별 종목 팩터 프로필 |
| 🎯 **4. 종목 추천** | 팩터 점수 필터 → 종합 순위 상위 N개 선정 → 동일가중 매수 배분표·비중 파이차트 |
| ⚖️ **5. 올웨더 포트폴리오** | ① 자산배분·리밸런싱 → ② 성과 모니터링 → ③ 리스크 3단 구성 (MDD 구간 낙폭 기여도 포함) |
| 💱 **6. 환노출 관리** | 계좌를 가로질러 통화 노출을 집계하고, 목표 범위 대비 필요한 조정액을 두 경로(전환/추가납입)로 산출 |

파일명 앞의 숫자가 사이드바 노출 순서입니다. 페이지를 추가하려면 `dashboard/pages/`에 `6_이름.py` 형태로 만들면 됩니다.

---

## ⚖️ 나의 올웨더 구성

Ray Dalio의 All Seasons(올웨더 개인용 단순화 버전)를 **국내 연금계좌에서 매수 가능한 ETF**로 구현한 것입니다.
원자재는 제외하고 금에 흡수했습니다 — 연금계좌 원자재 ETF 선택지가 제한적이고, 원자재와 금이 인플레이션 방어라는 역할을 공유하기 때문입니다.

| 자산군 | 목표 비중 | ETF | 강한 국면 | 환헤지 |
|---|---|---|---|---|
| 미국주식 | 30% | TIGER 미국S&P500 (360750) | 성장 | ✗ 환노출 |
| 미국 장기채 | 40% | ACE 미국30년국채액티브(H) (453850) | 침체·디플레이션 | ✓ **헤지** |
| 미국 중기채 | 15% | KODEX 미국채10년선물 (308620) | 완충 | ✗ 환노출 |
| 금 | 15% | ACE KRX금현물 (411060) | 인플레이션·통화가치 하락 | ✗ 환노출 |

미국주식은 사이드바에서 S&P500 / 나스닥100 / 다우존스30 중 선택할 수 있습니다(기본 S&P500).

### 이 구성의 두 가지 성격

**① 채권에 55%가 실려 있습니다.**
상승장에서는 반드시 주식 단독보다 못합니다. 그게 정상 동작입니다.
목표는 수익 극대화가 아니라 **어떤 국면에서도 크게 깨지지 않는 것**입니다.

**② 환노출이 60%입니다.**
주식30 + 중기채15 + 금15가 모두 환노출이고, 장기채 40%만 (H) 헤지형입니다.
이 40%는 **의도한 정책이 아니라 상품 선택의 결과**라는 점을 알고 계셔야 합니다.
ACE KRX금현물은 원화로 거래되지만 국제 금가격 × 환율에 연동되므로 실질은 환노출입니다.

> 원화 ETF 가격 ≈ 달러 지수 × 원달러 환율
>
> 달러 기준으로 올라도 원화 강세면 평가액은 내려갑니다. **"종합 지수" 페이지의 달러 표시 지수와 이 포트폴리오의 원화 표시 ETF는 다른 물건입니다.**

### 운용 규칙

| 항목 | 설정 | 비고 |
|---|---|---|
| 리밸런싱 밴드 | ±5%p | 연금계좌는 매매세가 없어 무난한 기본값 |
| 리밸런싱 방식 | 추가 납입금 우선 배분 | 팔지 않고 부족한 자산군을 채우는 쪽이 유리 |
| 점검 주기 | 분기 1회 | 매일 보면 밴드 안 등락에 손대게 됨 |
| 트리거 | **비중 괴리만** | 환율·뉴스·전망은 트리거가 아님 |

리밸런싱은 자동으로 **"많이 오른 걸 팔아 많이 빠진 걸 사는"** 역발상 매매를 지시합니다.
심리적으로 가장 하기 싫은 매매지만, 그걸 판단이 아니라 규칙으로 강제하는 것이 이 전략의 핵심입니다.

### 해석할 때 주의할 것

- **MDD는 손실의 상한이 아니라 하한입니다.** 관측 창을 넓히면 계속 깊어집니다. 2022년 기준으로는 −20% 안팎까지 갑니다
- **"5년"을 골라도 5년치가 아닐 수 있습니다.** ETF 상장일이 달라 공통 구간만 쓰며, 잘리면 화면에 경고가 뜹니다
- **분배금이 반영되지 않습니다.** 분배금이 큰 채권 ETF가 실제보다 나빠 보입니다
- **환노출 비율은 이 계좌가 아니라 전체 자산 기준으로 관리하세요.** → 💱 환노출 관리 페이지

> 📖 설계 사상, 지표 해석법, 환율 문제, 리밸런싱 규율은 **[docs/allweather_guide.md](docs/allweather_guide.md)** 에 정리해두었습니다.

---

## 🚀 실행 방법

의존성은 상위 폴더(`Projects/`)의 `pyproject.toml` + `uv.lock`으로 [uv](https://docs.astral.sh/uv/)가 관리합니다.
**가상환경을 직접 만들거나 활성화(`source .venv/bin/activate`)할 필요가 없습니다.**

### 1. 대시보드 실행

```bash
cd ~/Desktop/Projects
uv run streamlit run stocks/dashboard/main.py
```

브라우저에서 **http://localhost:8501** 로 접속하면 왼쪽 사이드바에서 페이지를 선택할 수 있습니다.

`uv run`이 실행 직전에 `uv.lock` 기준으로 `.venv`를 자동 동기화하므로, 별도의 설치 단계 없이 위 한 줄이면 됩니다.

```bash
# 포트를 바꾸려면
uv run streamlit run stocks/dashboard/main.py --server.port 8502

# stocks/ 안에서 실행하려면 (상위 프로젝트 지정 필요)
cd ~/Desktop/Projects/stocks
uv run --project .. streamlit run dashboard/main.py
```

### 2. 종료

터미널에서 `Ctrl + C`.

### 의존성을 미리 설치해두려면

```bash
cd ~/Desktop/Projects
uv sync          # 실행 도구(black/ruff/ipykernel)까지 포함
uv sync --no-dev # 대시보드 구동에 필요한 것만
```

> uv가 없다면: `curl -LsSf https://astral.sh/uv/install.sh | sh`

### 의존성 추가·변경

```bash
cd ~/Desktop/Projects
uv add <패키지>              # 런타임 의존성
uv add --dev <패키지>        # 개발 도구
uv lock --upgrade-package <패키지>   # 특정 패키지만 최신화
```

`pyproject.toml`과 `uv.lock`이 함께 갱신됩니다. **`uv.lock`은 반드시 커밋**해야 다른 환경에서 동일한 버전이 재현됩니다.

---

## ⚙️ 설정 변경

| 하고 싶은 것 | 수정할 위치 |
|---|---|
| 지수·환율·채권 종목 추가 | `dashboard/config.py` → `STOCK_INDEX`, `STOCK_INDEX_GROUPS`, `STOCK_INDEX_GROUP_LABELS` |
| 2번 페이지 종목 추가 | `dashboard/config.py` → `STOCKS` |
| 팩터 분석 유니버스 변경 | `dashboard/factors.py` → `TOP_KOR_TICKERS`, `TOP_USA_TICKERS` |
| 팩터 구성 지표 변경 | `dashboard/factors.py` → `MOMENTUM_COLS`, `VALUE_COLS`, `QUALITY_COLS` (`True`=낮을수록 좋음) |
| 올웨더 자산군·ETF·목표비중 | `dashboard/allweather.py` → `ASSET_CLASSES`, `US_EQUITY_ETFS` |
| 환노출 판정 기준·계좌 구분 | `dashboard/currency.py` → `AW_CURRENCY`, `ACCOUNT_TYPES`, `CURRENCIES` |
| 환헤지 연 비용 기본값·판정 문구 | `dashboard/allocation.py` → `DEFAULT_HEDGE_COST`, `FX_GUIDE` |
| 캐시 유효시간 | 각 함수의 `@st.cache_data(ttl=...)` (초 단위) |

데이터가 오래됐다고 느껴지면 **종목 추천** 페이지 사이드바의 `데이터 새로고침` 버튼으로 전체 캐시를 비울 수 있습니다.

---

## 🛠️ 기술 스택

- **Python** 3.10+ (개발: 3.13)
- **uv** — 의존성·가상환경 관리 (`Projects/pyproject.toml` + `uv.lock`)
- **Streamlit** 1.30 — 대시보드 UI
- **FinanceDataReader / yfinance** — 가격·펀더멘탈 데이터
- **pandas / numpy** — 데이터 처리·팩터 계산
- **Altair / Plotly** — 시각화 (Plotly는 팩터 프로필 레이더 차트에 사용)

코드 스타일: `black` / `ruff` (line-length 88, 설정은 `Projects/pyproject.toml`)

```bash
uv run black stocks/
uv run ruff check stocks/
```

---

## 📌 참고

- 올웨더 전략의 설계 사상·지표 해석·환율 문제: **[docs/allweather_guide.md](docs/allweather_guide.md)**
- 퀀트 투자 일반론(팩터·백테스트·전략): **[docs/quant_guide.md](docs/quant_guide.md)**
- ⚠️ 올웨더 ETF의 종목코드·연금 매수가능 여부는 증권사/시점에 따라 다를 수 있습니다.
  실제 계좌의 연금 매수가능 목록과 대조 후 `dashboard/allweather.py`의 `ASSET_CLASSES`를 수정하세요.
- 데이터·지표는 정보 제공 목적이며 **투자 권유가 아닙니다.** 투자 판단과 책임은 본인에게 있습니다.
- 무료 데이터 소스 특성상 일부 종목·지표는 지연되거나 결측될 수 있습니다.
