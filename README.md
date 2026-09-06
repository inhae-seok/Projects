# 📈 주식 대시보드 (Quant + All Weather)

[Streamlit](https://streamlit.io) 기반 멀티페이지 주식 분석 대시보드입니다.
시장 지수 모니터링부터 **퀀트 팩터 분석·종목 추천**, **연금계좌용 All Weather 포트폴리오 리밸런싱**까지 한 곳에서 다룹니다.

데이터는 [FinanceDataReader](https://github.com/FinanceData/FinanceDataReader)(네이버·야후 파이낸스)와 [yfinance](https://github.com/ranaroussi/yfinance)로 수집합니다.

---

## ✨ 주요 기능

| 페이지 | 설명 |
|---|---|
| 🏠 **홈** (`main.py`) | 대시보드 소개 및 페이지 안내 |
| 📈 **종합 지수** | 코스피·코스닥·나스닥·S&P500, 환율, 금·은, 비트코인 등 주요 지수 현재가·차트 |
| 🏢 **종목 분석** | 개별 종목(국내·미국) 기간별 주가 흐름 조회 |
| 📊 **팩터 분석** | 모멘텀·가치·퀄리티 3팩터 기반 종목 평가 및 백분위 순위 |
| 🎯 **종목 추천** | 팩터 필터링 → 종합 순위 상위 종목 선정 → 동일 가중 포트폴리오·매수 배분 산출 |
| ⚖️ **올웨더 포트폴리오** | 연금계좌 All Weather 자산배분·리밸런싱·성과/리스크 모니터링 |

### ⚖️ All Weather 포트폴리오 (연금계좌)
Ray Dalio 올웨더를 국내 연금계좌 매수 가능 ETF로 구성(원자재 제외, 금에 흡수):

| 자산군 | 목표 비중 | 대표 ETF |
|---|---|---|
| 미국주식 | 30% | TIGER 미국S&P500 / 나스닥100 / 다우존스30 중 선택 |
| 미국 장기채 | 40% | ACE 미국30년국채액티브(H) |
| 미국 중기채 | 15% | KODEX 미국채10년선물 |
| 금 | 15% | ACE KRX금현물 |

- **리밸런싱:** 보유 수량·추가 납입금 입력 → 목표 비중 대비 괴리·매수/매도 금액·수량 산출 (밴드 초과 시 플래그)
- **성과/리스크:** 누적수익·연환산 변동성·MDD, 미국주식 ETF 3종 비교, 자산군 상관관계 히트맵

> ⚠️ 종목코드·연금 매수가능 여부는 증권사/시점에 따라 다를 수 있습니다. 실제 계좌의 연금 매수가능 목록과 대조 후 `stocks/dashboard/allweather.py`의 `ASSET_CLASSES`를 수정하세요.

---

## 🚀 실행 방법

의존성과 가상환경은 [uv](https://docs.astral.sh/uv/)가 관리합니다. 가상환경을 직접 활성화할 필요가 없습니다.

```bash
uv run streamlit run stocks/dashboard/main.py
```

브라우저에서 http://localhost:8501 로 접속하면 왼쪽 사이드바에서 페이지를 선택할 수 있습니다.
`uv run`이 실행 직전에 `uv.lock` 기준으로 `.venv`를 자동 동기화하므로 별도 설치 단계가 없습니다.

미리 설치해두거나 도구를 쓰려면:

```bash
uv sync                    # 개발 도구(black/ruff/ipykernel) 포함 동기화
uv run black stocks/       # 포매팅
uv run ruff check stocks/  # 린트
uv add <패키지>            # 의존성 추가 (pyproject.toml + uv.lock 갱신)
```

> uv가 없다면: `curl -LsSf https://astral.sh/uv/install.sh | sh`
> `uv.lock`은 버전 재현을 위해 **커밋 대상**입니다.

---

## 🗂️ 프로젝트 구조

```
Projects/
├── stocks/                     # 주식 대시보드 (Streamlit)
│   ├── README.md               # 구성 방식 · 실행 방법
│   ├── dashboard/              # 애플리케이션 코드
│   │   ├── main.py             # 홈 / 진입점
│   │   ├── config.py           # 지수·종목 정의
│   │   ├── utils.py            # 가격 데이터 조회 (캐싱)
│   │   ├── factors.py          # 모멘텀·가치·퀄리티 팩터 계산
│   │   ├── allweather.py       # All Weather 자산배분·리밸런싱·리스크 계산
│   │   ├── currency.py         # 전체 자산 환노출 집계·조정액 계산
│   │   ├── allocation.py       # 분포상 위치·환헤지 손익분기·지수 상관
│   │   └── pages/              # 멀티페이지 (1_종합_지수 ~ 6_환노출_관리)
│   └── docs/                   # 문서
│       ├── allweather_guide.md # 올웨더 가이드 (설계·지표해석·환율·리밸런싱)
│       └── quant_guide.md      # 퀀트투자 가이드
├── study/                      # 학습 노트 (딥러닝 등)
├── career/                     # 이력 문서
├── pyproject.toml              # 프로젝트 정의 · 의존성 · black / ruff 설정
└── uv.lock                     # 잠금 파일 (커밋 대상)
```

대시보드 상세는 [stocks/README.md](stocks/README.md) 참고.

---

## 🛠️ 기술 스택

- **Python** 3.10+ (개발: 3.13)
- **uv** — 의존성·가상환경 관리
- **Streamlit** — 대시보드 UI
- **FinanceDataReader / yfinance** — 가격·펀더멘탈 데이터
- **pandas / numpy** — 데이터 처리·팩터 계산
- **Altair / Plotly** — 시각화

코드 스타일: `black` (line-length 88), `ruff`

---

## 📌 참고

- 데이터·지표는 정보 제공 목적이며 **투자 권유가 아닙니다.** 투자 판단과 책임은 본인에게 있습니다.
- 무료 데이터 소스 특성상 일부 종목·지표는 지연되거나 결측될 수 있습니다.
