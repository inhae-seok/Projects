import datetime

import numpy as np
import pandas as pd
import streamlit as st
import yfinance as yf

from config import STOCKS
from utils import fetch_stock_data

# 한국 시가총액 상위 대형주 (KOSPI/KOSDAQ)
TOP_KOR_TICKERS = {
    "삼성전자": "005930",
    "SK하이닉스": "000660",
    "현대차": "005380",
    "삼성바이오로직스": "207940",
    "셀트리온": "068270",
    "KB금융": "105560",
    "NAVER": "035420",
    "신한지주": "055550",
    "현대모비스": "012330",
    "POSCO홀딩스": "005490",
    "LG에너지솔루션": "373220",
    "삼성SDI": "006400",
    "카카오": "035720",
    "기아": "000270",
    "LG화학": "051910",
}

# 미국 시가총액 상위 대형주 (S&P500 기준)
TOP_USA_TICKERS = {
    "Apple": "AAPL",
    "Microsoft": "MSFT",
    "NVIDIA": "NVDA",
    "Amazon": "AMZN",
    "Alphabet": "GOOGL",
    "Meta": "META",
    "Berkshire Hathaway": "BRK-B",
    "Tesla": "TSLA",
    "Broadcom": "AVGO",
    "Walmart": "WMT",
    "JPMorgan": "JPM",
    "Eli Lilly": "LLY",
    "Visa": "V",
    "UnitedHealth": "UNH",
    "Mastercard": "MA",
}


def get_all_stocks():
    """config의 모든 종목을 flat dict로 반환"""
    all_stocks = {}
    for market, stocks in STOCKS.items():
        for name, code in stocks.items():
            all_stocks[name] = {"code": code, "market": market}
    return all_stocks


def get_stock_universe(n_kor=15, n_usa=15):
    """시가총액 상위 종목 유니버스 생성 (한국 + 미국 대형주)"""
    stocks = {}

    for name, code in list(TOP_KOR_TICKERS.items())[:n_kor]:
        stocks[name] = {"code": code, "market": "KOR"}

    for name, code in list(TOP_USA_TICKERS.items())[:n_usa]:
        stocks[name] = {"code": code, "market": "USA"}

    return stocks


def get_yahoo_ticker(code):
    """FinanceDataReader 코드를 Yahoo Finance 티커로 변환"""
    if code.isdigit():
        return f"{code}.KS"
    return code


# ---------------------------------------------------------------------------
# 모멘텀 팩터 (가격 데이터 기반)
# ---------------------------------------------------------------------------

@st.cache_data(ttl=600)
def calculate_momentum(code):
    """가격 데이터로 모멘텀 지표 계산"""
    end = datetime.date.today()
    start = end - datetime.timedelta(days=400)
    df = fetch_stock_data(code, start, end)

    if df.empty or len(df) < 22:
        return {}

    close = df["Close"]
    current = close.iloc[-1]

    periods = {"1M": 21, "3M": 63, "6M": 126, "12M": 252}
    results = {}

    for label, days in periods.items():
        if len(close) > days:
            past = close.iloc[-days]
            results[f"{label} 수익률(%)"] = round((current - past) / past * 100, 2)

    # Momentum Score = 12M - 1M (단기 반전 노이즈 제거)
    r12 = results.get("12M 수익률(%)")
    r1 = results.get("1M 수익률(%)")
    if r12 is not None and r1 is not None:
        results["모멘텀 스코어"] = round(r12 - r1, 2)

    # 12M 변동성 및 위험조정 모멘텀
    if len(close) > 252:
        daily_returns = close.pct_change().dropna()
        vol_12m = daily_returns.iloc[-252:].std() * np.sqrt(252) * 100
        results["12M 변동성(%)"] = round(vol_12m, 2)
        if vol_12m > 0 and r12 is not None:
            results["위험조정 모멘텀"] = round(r12 / vol_12m, 2)

    return results


# ---------------------------------------------------------------------------
# 가치 / 퀄리티 팩터 (펀더멘탈 데이터 기반 - yfinance)
# ---------------------------------------------------------------------------

def _to_pct(val):
    if val is not None:
        return round(val * 100, 2)
    return None


@st.cache_data(ttl=3600)
def fetch_fundamentals(yahoo_ticker):
    """yfinance로 펀더멘탈 데이터 가져오기

    한국 주식(.KS)은 trailingPE, priceToBook이 None인 경우가 많아
    forwardPE fallback 및 balance_sheet 기반 PBR 직접 계산을 수행한다.
    """
    try:
        stock = yf.Ticker(yahoo_ticker)
        info = stock.info
        market_cap = info.get("marketCap")
        price = info.get("currentPrice")
        shares = info.get("sharesOutstanding")

        # --- PER: trailingPE → forwardPE → priceEpsCurrentYear ---
        per = info.get("trailingPE")
        if per is None:
            per = info.get("forwardPE")
        if per is None:
            per = info.get("priceEpsCurrentYear")

        # --- PBR: priceToBook → balance_sheet 직접 계산 ---
        pbr = info.get("priceToBook")
        if pbr is None and price and shares and shares > 0:
            equity = _get_equity(stock)
            if equity and equity > 0:
                bps = equity / shares
                pbr = price / bps

        # --- FCF Yield ---
        fcf = info.get("freeCashflow")
        fcf_yield = None
        if market_cap and fcf and market_cap > 0:
            fcf_yield = round(fcf / market_cap * 100, 2)

        return {
            # 가치 팩터
            "PER": _safe_round(per),
            "PBR": _safe_round(pbr),
            "EV/EBITDA": _safe_round(info.get("enterpriseToEbitda")),
            "FCF Yield(%)": fcf_yield,
            # 퀄리티 팩터
            "ROE(%)": _to_pct(info.get("returnOnEquity")),
            "ROA(%)": _to_pct(info.get("returnOnAssets")),
            "Gross Margin(%)": _to_pct(info.get("grossMargins")),
            "Debt/Equity": _safe_round(info.get("debtToEquity")),
            # 기타
            "시가총액": market_cap,
        }
    except Exception:
        return {}


def _get_equity(stock):
    """balance_sheet에서 자기자본(Stockholders Equity) 추출"""
    try:
        bs = stock.balance_sheet
        if bs.empty:
            return None
        for key in ("Stockholders Equity", "Total Stockholders Equity"):
            if key in bs.index:
                val = bs.loc[key].iloc[0]
                if pd.notna(val):
                    return float(val)
    except Exception:
        pass
    return None


def _safe_round(val, n=2):
    if val is not None:
        return round(val, n)
    return None


# ---------------------------------------------------------------------------
# 팩터 순위 산출
# ---------------------------------------------------------------------------

def compute_percentile_rank(series, ascending=True):
    """백분위 순위 계산 (0~100, 100이 가장 좋음)

    ascending=True  → 값이 낮을수록 좋음 (PER 등) → 최저값이 100점
    ascending=False → 값이 높을수록 좋음 (모멘텀 등) → 최고값이 100점
    결측치(NaN)는 최하점(0점)으로 처리한다.
    """
    if series.dropna().empty:
        return series
    # '좋은' 방향의 값이 높은 점수를 받도록 rank 방향을 반전시킨다.
    ranked = series.rank(ascending=not ascending, na_option="keep", pct=True)
    return (ranked * 100).round(1).fillna(0.0)


def score_factor_group(df, columns_config):
    """여러 지표의 백분위 순위를 평균내어 팩터 스코어 산출

    columns_config: dict {컬럼명: ascending}
      ascending=True → 낮을수록 좋음 (PER, Debt/Equity 등)
      ascending=False → 높을수록 좋음 (ROE, 모멘텀 등)
    """
    rank_cols = []
    for col, ascending in columns_config.items():
        if col in df.columns:
            rank = compute_percentile_rank(df[col], ascending=ascending)
            rank_cols.append(rank)
    if not rank_cols:
        return pd.Series(dtype=float)
    return pd.concat(rank_cols, axis=1).mean(axis=1).round(1)


# ---------------------------------------------------------------------------
# 종합 팩터 데이터 생성
# ---------------------------------------------------------------------------

MOMENTUM_COLS = {
    "모멘텀 스코어": False,
    "위험조정 모멘텀": False,
}

VALUE_COLS = {
    "PER": True,         # 낮을수록 좋음
    "PBR": True,
    "EV/EBITDA": True,
    "FCF Yield(%)": False,  # 높을수록 좋음
}

QUALITY_COLS = {
    "ROE(%)": False,        # 높을수록 좋음
    "ROA(%)": False,
    "Gross Margin(%)": False,
    "Debt/Equity": True,    # 낮을수록 좋음
}


@st.cache_data(ttl=600, show_spinner=False)
def get_factor_summary():
    """전 종목 팩터 요약 데이터 생성 (상위 30종목 유니버스)"""
    all_stocks = get_stock_universe()
    rows = []

    for name, info in all_stocks.items():
        code = info["code"]
        yahoo_ticker = get_yahoo_ticker(code)

        momentum = calculate_momentum(code)
        fundamentals = fetch_fundamentals(yahoo_ticker)

        row = {"종목": name, "시장": info["market"]}
        row.update(momentum)
        row.update(fundamentals)
        rows.append(row)

    df = pd.DataFrame(rows).set_index("종목")

    # 팩터별 종합 스코어 (백분위 평균)
    df["모멘텀 점수"] = score_factor_group(df, MOMENTUM_COLS)
    df["가치 점수"] = score_factor_group(df, VALUE_COLS)
    df["퀄리티 점수"] = score_factor_group(df, QUALITY_COLS)

    # 종합 점수 (3 팩터 동일 가중)
    score_cols = ["모멘텀 점수", "가치 점수", "퀄리티 점수"]
    df["종합 점수"] = df[score_cols].mean(axis=1).round(1)

    return df
