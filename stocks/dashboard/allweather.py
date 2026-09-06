"""All Weather 연금 포트폴리오 — 자산군 정의 및 계산 함수.

원자재를 제외한 4자산군(미국주식/미국 장기채/미국 중기채/금) 구성.
모두 원화 상장 ETF라 환산이 필요 없으며, utils.fetch_stock_data로 조회한다.
종목코드/연금 매수가능 여부는 증권사·시점에 따라 다를 수 있으니
실제 계좌의 '연금 매수가능 목록'과 대조 후 ASSET_CLASSES를 수정하면 된다.
"""
import datetime

import numpy as np
import pandas as pd
import streamlit as st

from utils import fetch_stock_data

# ---------------------------------------------------------------------------
# 자산군 정의 (Ray Dalio 클래식 기반, 원자재 제거 → 금에 흡수)
# ---------------------------------------------------------------------------

# 미국주식 자산군 후보 ETF (default를 포트폴리오 기본 종목으로 사용)
US_EQUITY_ETFS = {
    "TIGER 미국S&P500": "360750",
    "TIGER 미국나스닥100": "133690",
    "TIGER 미국다우존스30": "245340",
}
DEFAULT_US_EQUITY = "TIGER 미국S&P500"

# 자산군: 목표비중(%) + 대표 ETF
ASSET_CLASSES = {
    "미국주식": {"weight": 30.0, "name": DEFAULT_US_EQUITY, "code": US_EQUITY_ETFS[DEFAULT_US_EQUITY]},
    "미국 장기채": {"weight": 40.0, "name": "ACE 미국30년국채액티브(H)", "code": "453850"},
    "미국 중기채": {"weight": 15.0, "name": "KODEX 미국채10년선물", "code": "308620"},
    "금": {"weight": 15.0, "name": "ACE KRX금현물", "code": "411060"},
}

ASSET_ORDER = list(ASSET_CLASSES.keys())


def get_default_weights():
    """자산군 → 목표비중(%) dict"""
    return {asset: cfg["weight"] for asset, cfg in ASSET_CLASSES.items()}


def resolve_codes(us_equity_name):
    """선택된 미국주식 ETF를 반영한 자산군 → {name, code} dict"""
    codes = {}
    for asset, cfg in ASSET_CLASSES.items():
        if asset == "미국주식":
            codes[asset] = {"name": us_equity_name, "code": US_EQUITY_ETFS[us_equity_name]}
        else:
            codes[asset] = {"name": cfg["name"], "code": cfg["code"]}
    return codes


# ---------------------------------------------------------------------------
# 가격 조회
# ---------------------------------------------------------------------------

@st.cache_data(ttl=300, show_spinner=False)
def get_current_prices(us_equity_name):
    """자산군별 최신 종가 dict"""
    codes = resolve_codes(us_equity_name)
    end = datetime.date.today()
    start = end - datetime.timedelta(days=10)
    prices = {}
    for asset, info in codes.items():
        df = fetch_stock_data(info["code"], start, end)
        prices[asset] = float(df["Close"].iloc[-1]) if not df.empty else None
    return prices


@st.cache_data(ttl=300, show_spinner=False)
def get_price_history_raw(days, us_equity_name):
    """자산군별 종가 시계열 (교집합 정렬 전 원본)

    ETF마다 상장일이 달라 시작일이 제각각이다. 어떤 자산군이 공통 구간을
    좁히는지 확인하려면 dropna 이전 원본이 필요하다.
    """
    codes = resolve_codes(us_equity_name)
    end = datetime.date.today()
    start = end - datetime.timedelta(days=days)
    series = {}
    for asset, info in codes.items():
        df = fetch_stock_data(info["code"], start, end)
        if not df.empty:
            series[asset] = df["Close"]
    if not series:
        return pd.DataFrame()
    return pd.DataFrame(series)


@st.cache_data(ttl=300, show_spinner=False)
def get_price_history(days, us_equity_name):
    """자산군별 종가 시계열 (날짜 교집합 기준 정렬된 DataFrame)"""
    return get_price_history_raw(days, us_equity_name).dropna()


def describe_period(raw_history, requested_days):
    """실제로 반영된 기간 정보.

    자산군 중 하나라도 상장일이 늦으면 교집합(dropna)이 그 시점에서 잘린다.
    사용자가 고른 기간(requested_days)과 실제 반영 기간이 다를 수 있으므로
    잘림 여부와 그 원인이 된 자산군을 함께 돌려준다.
    """
    if raw_history.empty:
        return {}
    history = raw_history.dropna()
    if history.empty:
        return {}

    start, end = history.index[0].date(), history.index[-1].date()
    requested_start = datetime.date.today() - datetime.timedelta(days=requested_days)
    starts = {a: raw_history[a].first_valid_index() for a in raw_history.columns}
    limiting = max(starts, key=lambda a: starts[a])

    return {
        "start": start,
        "end": end,
        "rows": len(history),
        "years": round(len(history) / 252, 1),
        "requested_start": requested_start,
        # 주말·공휴일 경계 오차를 감안해 7일 여유를 둔다
        "truncated": start > requested_start + datetime.timedelta(days=7),
        "limiting_asset": limiting,
        "limiting_start": starts[limiting].date(),
    }


@st.cache_data(ttl=300, show_spinner=False)
def compare_us_equity(days):
    """S&P500/나스닥/다우 3종 누적수익(%) 비교용 시계열"""
    end = datetime.date.today()
    start = end - datetime.timedelta(days=days)
    series = {}
    for name, code in US_EQUITY_ETFS.items():
        df = fetch_stock_data(code, start, end)
        if not df.empty:
            series[name] = df["Close"]
    if not series:
        return pd.DataFrame()
    hist = pd.DataFrame(series).dropna()
    if hist.empty:
        return hist
    return (hist / hist.iloc[0] - 1.0) * 100


# ---------------------------------------------------------------------------
# 리밸런싱
# ---------------------------------------------------------------------------

def compute_rebalance(holdings, prices, extra_cash, weights, band):
    """리밸런싱 계산.

    holdings: {자산군: 보유수량}
    prices:   {자산군: 현재가}
    extra_cash: 추가 납입금 (목표 평가액에 합산)
    weights:  {자산군: 목표비중(%)}
    band:     리밸런싱 밴드(±%p). 현재비중-목표비중 괴리가 이를 넘으면 플래그.

    반환: (DataFrame, 요약 dict)
    """
    # 현재 평가액
    current_value = {}
    for asset in ASSET_ORDER:
        price = prices.get(asset)
        qty = holdings.get(asset, 0) or 0
        current_value[asset] = (price * qty) if price else 0.0

    current_total = sum(current_value.values())
    target_total = current_total + (extra_cash or 0)
    weight_sum = sum(weights.values()) or 1.0

    rows = []
    for asset in ASSET_ORDER:
        price = prices.get(asset)
        cur_val = current_value[asset]
        cur_w = (cur_val / current_total * 100) if current_total > 0 else 0.0
        tgt_w = weights[asset] / weight_sum * 100
        tgt_val = target_total * tgt_w / 100
        diff_val = tgt_val - cur_val  # +면 매수, -면 매도
        drift = cur_w - tgt_w

        if price and price > 0:
            trade_qty = int(round(diff_val / price))
        else:
            trade_qty = None

        flagged = abs(drift) > band

        rows.append({
            "자산군": asset,
            "현재 평가액": cur_val,
            "현재 비중(%)": round(cur_w, 1),
            "목표 비중(%)": round(tgt_w, 1),
            "괴리(%p)": round(drift, 1),
            "목표 평가액": tgt_val,
            "조정 금액": diff_val,
            "매매 수량(주)": trade_qty,
            "리밸런싱": "필요" if flagged else "유지",
        })

    df = pd.DataFrame(rows)
    buy_total = df[df["조정 금액"] > 0]["조정 금액"].sum()
    sell_total = -df[df["조정 금액"] < 0]["조정 금액"].sum()
    max_drift = df["괴리(%p)"].abs().max() if not df.empty else 0.0

    summary = {
        "current_total": current_total,
        "target_total": target_total,
        "buy_total": buy_total,
        "sell_total": sell_total,
        "max_drift": max_drift,
        "need_rebalance": bool((df["리밸런싱"] == "필요").any()),
    }
    return df, summary


# ---------------------------------------------------------------------------
# 성과 / 리스크
# ---------------------------------------------------------------------------

def compute_portfolio_index(history, weights):
    """고정비중 일일 리밸런싱 가정 포트폴리오 지수 (시작=100).

    각 자산을 시작일 100 기준 정규화 후 목표비중으로 가중합한다.
    (매일 목표비중으로 재조정된다는 단순 가정)
    """
    if history.empty:
        return pd.Series(dtype=float)
    weight_sum = sum(weights[a] for a in history.columns) or 1.0
    norm = history / history.iloc[0]
    weighted = sum(norm[a] * (weights[a] / weight_sum) for a in history.columns)
    return weighted * 100


def compute_risk(index_series):
    """포트폴리오 지수 시계열로 기간수익률·연환산변동성·MDD와 낙폭 회복 상태 계산

    MDD는 '관측된 최악'일 뿐이므로, 지금 전고점 대비 어디에 있는지(current_dd)와
    얼마나 오래 회복하지 못하고 있는지(underwater_days)를 함께 본다.
    """
    if index_series.empty or len(index_series) < 2:
        return {}
    total_return = (index_series.iloc[-1] / index_series.iloc[0] - 1) * 100
    daily = index_series.pct_change().dropna()
    vol = daily.std() * np.sqrt(252) * 100 if not daily.empty else 0.0

    # 최대낙폭(MDD)
    running_max = index_series.cummax()
    drawdown = (index_series / running_max - 1) * 100
    mdd = drawdown.min()

    # MDD 구간 해부: 직전 고점 → 저점 → 회복 시점
    trough = drawdown.idxmin()
    peak = index_series.loc[:trough].idxmax()
    after_trough = index_series.loc[trough:]
    recovered = after_trough[after_trough >= index_series[peak]]
    recovery_date = recovered.index[0] if len(recovered) else None

    # 현재 낙폭과 '물속' 경과일 (마지막 신고가 이후 며칠 지났는가)
    last_date = index_series.index[-1]
    peak_dates = index_series.index[index_series >= running_max]
    underwater_since = peak_dates[-1]

    return {
        "total_return": round(total_return, 2),
        "volatility": round(vol, 2),
        "mdd": round(mdd, 2),
        "drawdown": drawdown,
        # 현재 상태
        "current_dd": round(float(drawdown.iloc[-1]), 2),
        "underwater_since": underwater_since,
        "underwater_days": (last_date - underwater_since).days,
        # MDD 구간
        "mdd_peak": peak,
        "mdd_trough": trough,
        "mdd_days": (trough - peak).days,
        "recovered": recovery_date is not None,
        "recovery_date": recovery_date,
        "recovery_days": (recovery_date - trough).days if recovery_date is not None else None,
    }


def drawdown_attribution(history, weights, peak, trough):
    """MDD 구간의 낙폭을 자산군별 기여도로 분해.

    포트폴리오 지수가 고정비중 가중합(Σ wₐ·정규화가격ₐ)이라 선형이므로,
    낙폭도 자산군별로 정확히 쪼개진다.

        기여도ₐ = 100 × wₐ × (정규화가격ₐ[저점] − 정규화가격ₐ[고점]) / 지수[고점] × 100

    따라서 기여도의 합은 MDD와 일치한다. 기여도는 '비중 × 그 자산의 하락폭'이라
    비중이 작아도 많이 빠지면 크게 잡히고, 반대로 구간 중 오른 자산은 양수로
    나와 낙폭을 얼마나 완충했는지 보여준다.

    반환: DataFrame(자산군, 비중(%), 구간 수익률(%), 낙폭 기여(%p), 기여율(%))
    """
    if history.empty or peak is None or trough is None:
        return pd.DataFrame()
    if peak not in history.index or trough not in history.index:
        return pd.DataFrame()

    index_peak = compute_portfolio_index(history, weights).get(peak)
    if not index_peak:
        return pd.DataFrame()

    weight_sum = sum(weights[a] for a in history.columns) or 1.0
    norm = history / history.iloc[0]

    rows = []
    for asset in history.columns:
        w = weights[asset] / weight_sum
        n_peak, n_trough = norm[asset].loc[peak], norm[asset].loc[trough]
        rows.append({
            "자산군": asset,
            "비중(%)": round(w * 100, 1),
            "구간 수익률(%)": round((n_trough / n_peak - 1) * 100, 2),
            "낙폭 기여(%p)": round(100 * w * (n_trough - n_peak) / index_peak * 100, 2),
        })

    df = pd.DataFrame(rows)
    total = df["낙폭 기여(%p)"].sum()
    df["기여율(%)"] = (df["낙폭 기여(%p)"] / total * 100).round(1) if total else 0.0
    # 가장 많이 깎아먹은 자산군이 위로 오도록
    return df.sort_values("낙폭 기여(%p)").reset_index(drop=True)


def asset_performance(history):
    """자산군별 기간수익률(%) 시리즈"""
    if history.empty:
        return pd.Series(dtype=float)
    return ((history.iloc[-1] / history.iloc[0] - 1) * 100).round(2)


def correlation_matrix(history):
    """자산군 일간수익률 상관관계 행렬"""
    if history.empty or len(history) < 2:
        return pd.DataFrame()
    return history.pct_change().dropna().corr().round(2)
