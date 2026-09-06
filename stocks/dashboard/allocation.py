"""종합 지수 기반 자산배분 검토 지표.

방향을 예측하지 않는다. 대신 두 가지만 계산한다.

  ① 분포상 위치 — 지금 값이 지난 N년 분포에서 몇 백분위인가.
     "많이 빠졌다/올랐다"는 최근 기억에 좌우되지만 백분위는 그렇지 않다.
  ② 헤지비용 손익분기 — 환헤지는 연 비용이 드는 상품이다. 지금 환율이
     장기 평균보다 얼마나 높아야 그 비용을 정당화하는지 역산한다.

환율에 이 접근이 상대적으로 덜 위험한 이유: 환율은 주식과 달리 장기
기대수익이 0에 가까워 '평균 근처로 돌아온다'는 가정의 위험이 덜하다.
그래도 가정은 가정이므로, 신호가 아니라 체크리스트로 쓴다.
"""
import datetime

import numpy as np
import pandas as pd
import streamlit as st

from config import STOCK_INDEX, STOCK_INDEX_GROUPS
from utils import fetch_stock_data

LOOKBACK_OPTIONS = {"3년": 1095, "5년": 1825, "10년": 3650}

# 환헤지형 상품의 연 비용(선물환 롤오버 ≈ 한미 금리차). 대시보드에서 조절 가능.
DEFAULT_HEDGE_COST = 2.8

FX_NAME = "달러"  # config.STOCK_INDEX 의 원달러 키


def compute_position(close):
    """가격 시계열 하나의 '현재 위치' 지표"""
    close = close.dropna()
    if len(close) < 30:
        return {}
    cur = float(close.iloc[-1])
    mean = float(close.mean())

    out = {
        "현재값": round(cur, 2),
        "백분위": round(float((close < cur).mean() * 100), 1),
        "평균 대비(%)": round((cur / mean - 1) * 100, 2) if mean else None,
        "Z-score": round(float((cur - mean) / close.std()), 2) if close.std() else None,
    }

    # 52주 밴드 내 위치
    w52 = close.iloc[-252:] if len(close) > 252 else close
    lo, hi = float(w52.min()), float(w52.max())
    out["52주 위치(%)"] = round((cur - lo) / (hi - lo) * 100, 1) if hi > lo else None

    for label, days in (("1M", 21), ("3M", 63), ("12M", 252)):
        if len(close) > days:
            out[f"{label}(%)"] = round((cur / float(close.iloc[-days]) - 1) * 100, 2)
    return out


@st.cache_data(ttl=600, show_spinner=False)
def scan_assets(days):
    """종합 지수 전 종목의 위치 지표 테이블"""
    end = datetime.date.today()
    start = end - datetime.timedelta(days=days)
    rows = []
    for name, code in STOCK_INDEX.items():
        df = fetch_stock_data(code, start, end)
        if df.empty:
            continue
        pos = compute_position(df["Close"])
        if pos:
            rows.append({"지수": name, **pos})
    return pd.DataFrame(rows)


@st.cache_data(ttl=600, show_spinner=False)
def index_correlation(days):
    """지수 간 일간수익률 상관 — 자산배분 시 분산 효과 확인용"""
    end = datetime.date.today()
    start = end - datetime.timedelta(days=days)
    series = {}
    for name, code in STOCK_INDEX.items():
        df = fetch_stock_data(code, start, end)
        if not df.empty:
            series[name] = df["Close"]
    if not series:
        return pd.DataFrame()
    hist = pd.DataFrame(series).dropna()
    if len(hist) < 30:
        return pd.DataFrame()
    return hist.pct_change().dropna().corr().round(2)


@st.cache_data(ttl=600, show_spinner=False)
def fx_context(days):
    """원달러의 분포상 위치"""
    end = datetime.date.today()
    start = end - datetime.timedelta(days=days)
    df = fetch_stock_data(STOCK_INDEX[FX_NAME], start, end)
    if df.empty:
        return {}
    close = df["Close"].dropna()
    pos = compute_position(close)
    if not pos:
        return {}
    return {
        **pos,
        "평균": round(float(close.mean()), 2),
        "최저": round(float(close.min()), 2),
        "최고": round(float(close.max()), 2),
        "series": close,
    }


def classify_fx(percentile, low, high):
    """백분위를 3구간으로 판정. 방향 전망이 아니라 위치 판정이다."""
    if percentile <= low:
        return "저평가"   # 원화 강세 = 달러가 쌈
    if percentile >= high:
        return "고평가"   # 원화 약세 = 달러가 비쌈
    return "중립"


# 판정별 행동 가이드 — (요약, 환전, 매수 방식, 근거)
FX_GUIDE = {
    "저평가": {
        "summary": "달러가 싼 구간 — 환노출 매수·환전에 유리",
        "환전": "유리. 미국주식 매수를 위한 환전을 앞당길 만합니다.",
        "매수": "**환노출형**(일반 해외 ETF). 환헤지형은 비용만 나가고 이점이 없습니다.",
        "근거": "환율이 장기 분포 하단이라, 환헤지 비용을 지불할 이유가 없습니다. 평균으로 돌아가면 환차익이 붙습니다.",
    },
    "중립": {
        "summary": "판단 근거 없음 — 평소 규칙대로",
        "환전": "정액분할. 몰아서 환전하지 말고 납입 주기에 맞춰 나눠서.",
        "매수": "기존 구성 유지. 환노출/환헤지 비율을 건드릴 이유가 없습니다.",
        "근거": "환율이 분포 중앙에 있어 어느 쪽도 유의미한 우위가 없습니다. 이때 움직이면 거래비용만 늘어납니다.",
    },
    "고평가": {
        "summary": "달러가 비싼 구간 — 환전 보류, 환헤지형 검토",
        "환전": "보류하거나 분할. 지금 대량 환전하면 비싼 달러를 사는 것입니다.",
        "매수": "**환헤지형(H)** 검토. 단, 아래 손익분기를 넘길 때만.",
        "근거": "환율이 장기 분포 상단이라 평균 회귀 시 환차손 위험이 있습니다. 다만 환헤지에는 연 비용이 붙으므로 무조건 유리한 건 아닙니다.",
    },
}


def hedge_breakeven(current, mean, annual_cost, years):
    """환헤지가 기대값상 유리해지는 조건 계산.

    보유기간 T년 뒤 환율이 장기 평균 M으로 회귀한다고 가정하면
      환노출 환차손익 = M/S − 1
      환헤지 누적비용 = (1+c)^T − 1
    환헤지가 유리 ⟺ (1+c)^T − 1 < (S−M)/S 에 해당하는 몫

    반환: dict(현재 괴리, 누적 헤지비용, 손익분기 기간, 판정)
    """
    if not current or not mean or mean <= 0:
        return {}
    dev = current / mean - 1                      # 현재 환율이 평균 대비 얼마나 높은가
    gain_if_revert = -(dev / (1 + dev)) * 100     # 평균 회귀 시 환노출의 손익(%) — 음수면 손실
    c = annual_cost / 100
    cost = ((1 + c) ** years - 1) * 100           # 보유기간 누적 헤지비용(%)

    # 헤지가 유리한 최대 보유기간
    edge = dev / (1 + dev)
    if edge > 0 and c > 0:
        breakeven_years = np.log(1 + edge) / np.log(1 + c)
    else:
        breakeven_years = 0.0

    return {
        "괴리(%)": round(dev * 100, 2),
        "회귀 시 환노출 손익(%)": round(gain_if_revert, 2),
        "누적 헤지비용(%)": round(cost, 2),
        "손익분기 기간(년)": round(float(breakeven_years), 1),
        "헤지 유리": bool(-gain_if_revert > cost),
    }


# ---------------------------------------------------------------------------
# 최근 움직임 · 추세 · 과열도
#
# 백분위가 '장기 위치'라면 이쪽은 '최근 변화'다. 둘은 다른 질문에 답한다.
#   백분위  : 역사적으로 비싼가 싼가
#   모멘텀  : 최근 어느 방향으로 얼마나 움직였나
#   추세/과열: 그 움직임이 이어질 자리인가, 되돌릴 자리인가
#
# 주의: 이 지표들은 '자산'(주식·금·코인)에 쓰라고 만든 것이다. 모멘텀이
# 실제로 관측되는 팩터이기 때문이다. 환율은 장기 기대수익이 0에 가까워
# 같은 논리가 성립하지 않으므로 fx_context/hedge_breakeven 쪽을 쓴다.
# ---------------------------------------------------------------------------

RETURN_PERIODS = {"1주": 5, "1개월": 21, "3개월": 63, "6개월": 126, "1년": 252}


def compute_rsi(close, period=14):
    """RSI (Wilder 평활). 70 이상 과매수 / 30 이하 과매도가 관례."""
    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / period, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    return (100 - 100 / (1 + rs)).iloc[-1]


def compute_technicals(close):
    """추세(이동평균 배열)와 과열도(RSI·이격도 z-score) 판정"""
    close = close.dropna()
    if len(close) < 60:
        return {}

    ma = {n: float(close.rolling(n).mean().iloc[-1])
          for n in (20, 60, 200) if len(close) >= n}

    # 추세 — 단기>중기>장기면 상승 정배열
    if {20, 60, 200} <= ma.keys():
        if ma[20] > ma[60] > ma[200]:
            trend = "상승추세"
        elif ma[20] < ma[60] < ma[200]:
            trend = "하락추세"
        else:
            trend = "혼조"
    else:
        trend = "혼조" if 20 not in ma or 60 not in ma else (
            "상승추세" if ma[20] > ma[60] else "하락추세"
        )

    # 이격도 — 장기 이동평균 대비 괴리를 자기 변동성으로 표준화
    base = 200 if 200 in ma else 60
    ma_series = close.rolling(base).mean()
    disparity = (close / ma_series - 1).dropna()
    disp_now = float(disparity.iloc[-1]) * 100
    disp_z = (
        float((disparity.iloc[-1] - disparity.mean()) / disparity.std())
        if disparity.std() else 0.0
    )

    rsi = compute_rsi(close)
    rsi = float(rsi) if pd.notna(rsi) else None

    # 과열도 — RSI와 이격도 중 하나라도 극단이면 극단으로 본다
    if (rsi is not None and rsi >= 70) or disp_z >= 1.5:
        heat = "과열"
    elif (rsi is not None and rsi <= 30) or disp_z <= -1.5:
        heat = "침체"
    else:
        heat = "중립"

    return {
        "추세": trend,
        "과열도": heat,
        "RSI(14)": round(rsi, 1) if rsi is not None else None,
        f"{base}일선 이격도(%)": round(disp_now, 2),
        "이격 Z": round(disp_z, 2),
    }


# (추세, 과열도) → 상태 해석. '신호'가 아니라 '지금 어떤 자리인가'의 서술이다.
STATE_READING = {
    ("상승추세", "과열"): "추세는 살아 있으나 단기 과열 — 추격매수 부담, 눌림 대기 구간",
    ("상승추세", "중립"): "추세 지속 구간 — 분할매수·보유에 무난",
    ("상승추세", "침체"): "상승추세 중 조정 — 추세가 유지되면 매수 기회일 수 있는 자리",
    ("혼조", "과열"): "방향 불명확 + 단기 과열 — 신규 진입 부담",
    ("혼조", "중립"): "방향 없음 — 판단 근거 없음, 정액분할이 무난",
    ("혼조", "침체"): "방향 불명확 + 단기 침체 — 반등 시도 가능하나 근거 약함",
    ("하락추세", "과열"): "하락추세 중 단기 반등 — 되돌림일 가능성, 추격 주의",
    ("하락추세", "중립"): "하락추세 진행 — 신규 진입 불리",
    ("하락추세", "침체"): "하락추세 + 과매도 — 반등 가능하나 추세 전환은 미확인",
}


# 통화는 모멘텀 해석이 아니라 평균회귀 해석을 쓴다 (장기 기대수익 ≈ 0)
CURRENCY_NAMES = set(STOCK_INDEX_GROUPS.get("CURRENCY", []))

CURRENCY_READING = {
    "과열": "통화가 비싼 구간 — 환전 보류·분할, 환헤지형 매수 검토",
    "중립": "판단 근거 없음 — 정액분할 환전",
    "침체": "통화가 싼 구간 — 환전·환노출 매수에 유리",
}


@st.cache_data(ttl=600, show_spinner=False)
def momentum_table(days):
    """지수 × 기간 수익률 + 추세·과열 상태"""
    end = datetime.date.today()
    start = end - datetime.timedelta(days=days)
    rows = []
    for name, code in STOCK_INDEX.items():
        df = fetch_stock_data(code, start, end)
        if df.empty:
            continue
        close = df["Close"].dropna()
        if len(close) < 30:
            continue
        cur = float(close.iloc[-1])

        row = {"지수": name, "현재값": round(cur, 2)}
        for label, n in RETURN_PERIODS.items():
            row[label] = (
                round((cur / float(close.iloc[-n]) - 1) * 100, 2) if len(close) > n else None
            )
        tech = compute_technicals(close)
        row.update({k: v for k, v in tech.items() if k in ("추세", "과열도", "RSI(14)", "이격 Z")})
        if name in CURRENCY_NAMES:
            row["상태"] = CURRENCY_READING.get(tech.get("과열도"), "-")
        else:
            row["상태"] = STATE_READING.get((tech.get("추세"), tech.get("과열도")), "-")
        rows.append(row)
    return pd.DataFrame(rows)
