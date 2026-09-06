# pages/5_⚖️_올웨더_포트폴리오.py
import altair as alt
import pandas as pd
import streamlit as st

from allweather import (
    ASSET_ORDER,
    US_EQUITY_ETFS,
    asset_performance,
    compare_us_equity,
    compute_portfolio_index,
    compute_rebalance,
    compute_risk,
    correlation_matrix,
    describe_period,
    drawdown_attribution,
    get_current_prices,
    get_default_weights,
    get_price_history,
    get_price_history_raw,
    resolve_codes,
)

st.set_page_config(page_title="올웨더 포트폴리오", page_icon="⚖️", layout="wide")

st.title("⚖️ All Weather 연금 포트폴리오")
st.caption("Ray Dalio 올웨더(원자재 제외, 금 흡수) · 연금계좌 매수 가능 ETF 기반 모니터링")

KRW = "원"
PRICE_FMT = ",.0f"

horizon_map = {"3개월": 90, "6개월": 180, "1년": 365, "3년": 1095, "5년": 1825}

# ---------------------------------------------------------------------------
# 사이드바 — 설정
# ---------------------------------------------------------------------------
st.sidebar.header("포트폴리오 설정")

us_equity_name = st.sidebar.selectbox(
    "미국주식 ETF",
    options=list(US_EQUITY_ETFS.keys()),
    index=0,
)

horizon = st.sidebar.radio("모니터링 기간", list(horizon_map.keys()), index=2)
days = horizon_map[horizon]

band = st.sidebar.slider("리밸런싱 밴드 (±%p)", 0.0, 20.0, 5.0, step=1.0)

st.sidebar.subheader("목표 비중 (%)")
defaults = get_default_weights()
weights = {}
for asset in ASSET_ORDER:
    weights[asset] = st.sidebar.number_input(
        asset, min_value=0.0, max_value=100.0, value=float(defaults[asset]), step=2.5
    )
weight_sum = sum(weights.values())
if abs(weight_sum - 100.0) > 0.01:
    st.sidebar.warning(f"목표 비중 합계 {weight_sum:.1f}% (100%로 정규화하여 계산)")

if st.sidebar.button("데이터 새로고침"):
    st.cache_data.clear()
    st.rerun()

# ---------------------------------------------------------------------------
# 데이터 로드
# ---------------------------------------------------------------------------
codes = resolve_codes(us_equity_name)
prices = get_current_prices(us_equity_name)
raw_history = get_price_history_raw(days, us_equity_name)
history = get_price_history(days, us_equity_name)
period = describe_period(raw_history, days)

# 구성 종목 안내
const_caption = " · ".join(
    f"{asset}: {info['name']}({info['code']})" for asset, info in codes.items()
)
st.caption(f"구성 종목 — {const_caption}")

# ---------------------------------------------------------------------------
# ① 자산배분 현황 + ② 리밸런싱 추천
# ---------------------------------------------------------------------------
st.header("① 자산배분 & 리밸런싱")

st.markdown("**보유 수량과 추가 납입금을 입력하면 목표 비중 대비 리밸런싱 매매를 산출합니다.**")

# 보유 수량 입력 (session_state 유지)
if "aw_holdings" not in st.session_state:
    st.session_state.aw_holdings = {asset: 0 for asset in ASSET_ORDER}

holdings_df = pd.DataFrame(
    [
        {
            "자산군": asset,
            "ETF": codes[asset]["name"],
            "현재가": prices.get(asset),
            "보유수량": st.session_state.aw_holdings.get(asset, 0),
        }
        for asset in ASSET_ORDER
    ]
)

col_in, col_cash = st.columns([3, 1])
with col_in:
    edited = st.data_editor(
        holdings_df,
        column_config={
            "자산군": st.column_config.TextColumn(disabled=True),
            "ETF": st.column_config.TextColumn(disabled=True),
            "현재가": st.column_config.NumberColumn(disabled=True, format="%,.0f"),
            "보유수량": st.column_config.NumberColumn(min_value=0, step=1, format="%d"),
        },
        hide_index=True,
        use_container_width=True,
        key="aw_editor",
    )
with col_cash:
    extra_cash = st.number_input(
        "추가 납입금 (원)", min_value=0, value=0, step=100_000
    )

# 입력 반영
holdings = {row["자산군"]: int(row["보유수량"] or 0) for _, row in edited.iterrows()}
st.session_state.aw_holdings = holdings

reb_df, summary = compute_rebalance(holdings, prices, extra_cash, weights, band)

# 요약 metric
m = st.columns(4)
m[0].metric("현재 평가액", f"{summary['current_total']:,.0f}{KRW}")
m[1].metric("리밸런싱 후 목표액", f"{summary['target_total']:,.0f}{KRW}")
m[2].metric("최대 괴리", f"{summary['max_drift']:.1f}%p")
m[3].metric("리밸런싱 여부", "필요" if summary["need_rebalance"] else "유지")

# 목표 vs 현재 비중 도넛 + 괴리 바
chart_cols = st.columns(2)
with chart_cols[0]:
    st.markdown("**목표 비중**")
    tgt_data = reb_df[["자산군", "목표 비중(%)"]].rename(columns={"목표 비중(%)": "비중"})
    donut = (
        alt.Chart(tgt_data)
        .mark_arc(innerRadius=55, cornerRadius=3)
        .encode(
            theta="비중:Q",
            color=alt.Color("자산군:N", sort=ASSET_ORDER, legend=alt.Legend(orient="bottom")),
            tooltip=["자산군", alt.Tooltip("비중:Q", format=".1f")],
        )
        .properties(height=280)
    )
    st.altair_chart(donut, use_container_width=True)

with chart_cols[1]:
    st.markdown("**현재 vs 목표 비중**")
    cmp_data = reb_df[["자산군", "현재 비중(%)", "목표 비중(%)"]].melt(
        "자산군", var_name="구분", value_name="비중"
    )
    bar = (
        alt.Chart(cmp_data)
        .mark_bar(cornerRadiusEnd=3)
        .encode(
            x=alt.X("비중:Q", title="비중(%)"),
            y=alt.Y("자산군:N", sort=ASSET_ORDER, title=""),
            color=alt.Color("구분:N", legend=alt.Legend(orient="top")),
            yOffset="구분:N",
            tooltip=["자산군", "구분", alt.Tooltip("비중:Q", format=".1f")],
        )
        .properties(height=280)
    )
    st.altair_chart(bar, use_container_width=True)

# 리밸런싱 표
st.markdown("**리밸런싱 매매 내역** (조정 금액 +매수 / −매도)")
st.dataframe(
    reb_df.style.format({
        "현재 평가액": "{:,.0f}",
        "현재 비중(%)": "{:.1f}",
        "목표 비중(%)": "{:.1f}",
        "괴리(%p)": "{:+.1f}",
        "목표 평가액": "{:,.0f}",
        "조정 금액": "{:+,.0f}",
        "매매 수량(주)": "{:+,.0f}",
    }).map(
        lambda v: "color: #FF6B6B" if v == "필요" else "color: #5AD8A6",
        subset=["리밸런싱"],
    ),
    hide_index=True,
    use_container_width=True,
)

# ---------------------------------------------------------------------------
# ③ 성과 모니터링
# ---------------------------------------------------------------------------
st.header("② 성과 모니터링")

# 선택한 기간과 실제 반영 기간이 다를 수 있다 (ETF 상장일 차이로 교집합이 잘림)
if period and period["truncated"]:
    st.warning(
        f"**'{horizon}'을 선택했지만 실제 반영 기간은 "
        f"{period['start']} ~ {period['end']} (약 {period['years']}년 · {period['rows']}거래일)입니다.** "
        f"'{period['limiting_asset']}'({codes[period['limiting_asset']]['name']})의 데이터가 "
        f"{period['limiting_start']}부터라, 네 자산군이 모두 존재하는 공통 구간만 사용합니다. "
        f"아래 지표를 '{horizon}치'로 해석하지 마세요."
    )
elif period:
    st.caption(
        f"반영 기간 {period['start']} ~ {period['end']} · "
        f"{period['rows']}거래일(약 {period['years']}년)"
    )
st.caption("포트폴리오 지수는 고정비중 일일 리밸런싱 가정(시작=100)")

if history.empty:
    st.warning("가격 시계열을 불러올 수 없습니다.")
else:
    index_series = compute_portfolio_index(history, weights)
    risk = compute_risk(index_series)

    rm = st.columns(5)
    rm[0].metric("기간 수익률", f"{risk.get('total_return', 0):.2f}%")
    rm[1].metric("연환산 변동성", f"{risk.get('volatility', 0):.2f}%")
    rm[2].metric(
        "최대낙폭(MDD)", f"{risk.get('mdd', 0):.2f}%",
        help="이 구간에서 관측된 최악의 낙폭. 앞으로의 손실 상한이 아니라, 기간을 넓히면 더 깊어질 수 있는 '하한'에 가깝다.",
    )
    rm[3].metric(
        "현재 낙폭", f"{risk.get('current_dd', 0):.2f}%",
        help="전고점 대비 지금 위치. 0%면 오늘이 신고가.",
    )
    rm[4].metric(
        "물속 경과", f"{risk.get('underwater_days', 0)}일",
        help="마지막 신고가 이후 지난 일수. 낙폭의 깊이보다 이 기간이 길수록 버티기 어렵다.",
    )

    perf_cols = st.columns(2)
    with perf_cols[0]:
        st.markdown("**포트폴리오 누적수익**")
        idx_df = pd.DataFrame({"날짜": index_series.index, "지수": index_series.values})
        line = (
            alt.Chart(idx_df)
            .mark_area(line={"color": "#5AD8A6"}, color=alt.Gradient(
                gradient="linear",
                stops=[alt.GradientStop(color="white", offset=0),
                       alt.GradientStop(color="#5AD8A6", offset=1)],
                x1=1, x2=1, y1=1, y2=0,
            ))
            .encode(
                x=alt.X("날짜:T", title=""),
                y=alt.Y("지수:Q", scale=alt.Scale(zero=False), title="지수(시작=100)"),
                tooltip=["날짜:T", alt.Tooltip("지수:Q", format=".1f")],
            )
            .properties(height=300)
        )
        st.altair_chart(line, use_container_width=True)

    with perf_cols[1]:
        st.markdown("**미국주식 ETF 3종 비교** (누적수익 %)")
        us_cmp = compare_us_equity(days)
        if us_cmp.empty:
            st.write("데이터 없음")
        else:
            us_long = us_cmp.reset_index().melt(
                id_vars=us_cmp.index.name or "index", var_name="ETF", value_name="수익률"
            )
            us_long.columns = ["날짜", "ETF", "수익률"]
            us_chart = (
                alt.Chart(us_long)
                .mark_line()
                .encode(
                    x=alt.X("날짜:T", title=""),
                    y=alt.Y("수익률:Q", title="누적수익(%)"),
                    color=alt.Color("ETF:N", legend=alt.Legend(orient="top")),
                    tooltip=["날짜:T", "ETF", alt.Tooltip("수익률:Q", format=".2f")],
                )
                .properties(height=300)
            )
            st.altair_chart(us_chart, use_container_width=True)

    # 자산군별 성과
    st.markdown("**자산군별 기간 수익률**")
    perf = asset_performance(history)
    perf_df = pd.DataFrame({"자산군": perf.index, "수익률(%)": perf.values})
    perf_bar = (
        alt.Chart(perf_df)
        .mark_bar(cornerRadiusEnd=3)
        .encode(
            x=alt.X("수익률(%):Q"),
            y=alt.Y("자산군:N", sort=ASSET_ORDER, title=""),
            color=alt.condition(
                alt.datum["수익률(%)"] >= 0, alt.value("#5AD8A6"), alt.value("#FF6B6B")
            ),
            tooltip=["자산군", alt.Tooltip("수익률(%):Q", format=".2f")],
        )
        .properties(height=200)
    )
    st.altair_chart(perf_bar, use_container_width=True)

    # ---------------------------------------------------------------------
    # ④ 리스크
    # ---------------------------------------------------------------------
    st.header("③ 리스크")
    risk_cols = st.columns(2)

    with risk_cols[0]:
        st.markdown("**Drawdown (낙폭)**")
        if "drawdown" in risk:
            # 최대낙폭 구간을 회복했는지 여부 — 깊이만큼 '기간'이 중요하다
            if risk["recovered"]:
                st.success(
                    f"최대낙폭 구간 **회복 완료** · "
                    f"{risk['mdd_peak'].date()} 고점 → {risk['mdd_trough'].date()} 저점"
                    f"({risk['mdd']:.2f}%, {risk['mdd_days']}일) → "
                    f"{risk['recovery_date'].date()} 회복(저점 후 {risk['recovery_days']}일)"
                )
            else:
                st.warning(
                    f"최대낙폭 구간 **회복 미완료** · "
                    f"{risk['mdd_peak'].date()} 고점 → {risk['mdd_trough'].date()} 저점"
                    f"({risk['mdd']:.2f}%, {risk['mdd_days']}일 하락) · "
                    f"현재 {risk['current_dd']:.2f}%로 {risk['underwater_days']}일째 전고점 아래"
                )
            dd = risk["drawdown"]
            dd_df = pd.DataFrame({"날짜": dd.index, "낙폭": dd.values})
            dd_chart = (
                alt.Chart(dd_df)
                .mark_area(color="#FF6B6B", opacity=0.5)
                .encode(
                    x=alt.X("날짜:T", title=""),
                    y=alt.Y("낙폭:Q", title="낙폭(%)"),
                    tooltip=["날짜:T", alt.Tooltip("낙폭:Q", format=".2f")],
                )
                .properties(height=280)
            )
            st.altair_chart(dd_chart, use_container_width=True)

    with risk_cols[1]:
        st.markdown("**자산군 상관관계**")
        corr = correlation_matrix(history)
        if corr.empty:
            st.write("데이터 없음")
        else:
            corr_long = corr.reset_index().melt(
                id_vars="index", var_name="자산군2", value_name="상관"
            ).rename(columns={"index": "자산군1"})
            heat = (
                alt.Chart(corr_long)
                .mark_rect()
                .encode(
                    x=alt.X("자산군1:N", sort=ASSET_ORDER, title=""),
                    y=alt.Y("자산군2:N", sort=ASSET_ORDER, title=""),
                    color=alt.Color("상관:Q", scale=alt.Scale(scheme="redyellowgreen", domain=[-1, 1])),
                    tooltip=["자산군1", "자산군2", alt.Tooltip("상관:Q", format=".2f")],
                )
                .properties(height=280)
            )
            text = (
                alt.Chart(corr_long)
                .mark_text(baseline="middle")
                .encode(
                    x=alt.X("자산군1:N", sort=ASSET_ORDER),
                    y=alt.Y("자산군2:N", sort=ASSET_ORDER),
                    text=alt.Text("상관:Q", format=".2f"),
                )
            )
            st.altair_chart(heat + text, use_container_width=True)

    # ---------------------------------------------------------------------
    # MDD 구간 낙폭 기여도 — 그 낙폭을 만든 자산군은 어디인가
    # ---------------------------------------------------------------------
    st.markdown("**MDD 구간 낙폭 기여도**")
    attr = drawdown_attribution(
        history, weights, risk.get("mdd_peak"), risk.get("mdd_trough")
    )
    if attr.empty or risk.get("mdd", 0) == 0:
        st.caption("이 구간에는 낙폭이 없습니다.")
    else:
        st.caption(
            f"{risk['mdd_peak'].date()} 고점 → {risk['mdd_trough'].date()} 저점 구간을 자산군별로 분해 "
            f"(기여도 합계 = MDD {risk['mdd']:.2f}%p). "
            "기여도 = 비중 × 그 자산의 구간 하락폭이므로, 비중이 작아도 많이 빠지면 크게 잡힙니다. "
            "양수(초록)는 하락을 완충한 자산입니다."
        )
        attr_cols = st.columns([3, 2])
        with attr_cols[0]:
            attr_chart = (
                alt.Chart(attr)
                .mark_bar(cornerRadiusEnd=3)
                .encode(
                    x=alt.X("낙폭 기여(%p):Q", title="낙폭 기여(%p)"),
                    y=alt.Y("자산군:N", sort=attr["자산군"].tolist(), title=""),
                    color=alt.condition(
                        alt.datum["낙폭 기여(%p)"] >= 0,
                        alt.value("#5AD8A6"),
                        alt.value("#FF6B6B"),
                    ),
                    tooltip=[
                        "자산군",
                        alt.Tooltip("비중(%):Q", format=".1f"),
                        alt.Tooltip("구간 수익률(%):Q", format=".2f"),
                        alt.Tooltip("낙폭 기여(%p):Q", format="+.2f"),
                        alt.Tooltip("기여율(%):Q", format=".1f"),
                    ],
                )
                .properties(height=200)
            )
            st.altair_chart(attr_chart, use_container_width=True)
        with attr_cols[1]:
            st.dataframe(
                attr.style.format({
                    "비중(%)": "{:.1f}",
                    "구간 수익률(%)": "{:+.2f}",
                    "낙폭 기여(%p)": "{:+.2f}",
                    "기여율(%)": "{:.1f}",
                }),
                hide_index=True,
                use_container_width=True,
            )

st.divider()
st.caption(
    "⚠️ 종목코드·연금 매수가능 여부는 증권사/시점에 따라 다를 수 있습니다. "
    "실제 계좌의 연금 매수가능 목록과 대조 후 allweather.py의 ASSET_CLASSES를 조정하세요. "
    "데이터 출처: FinanceDataReader"
)
