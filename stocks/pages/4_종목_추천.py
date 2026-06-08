# pages/4_🎯_종목_추천.py
import datetime
import math

import altair as alt
import pandas as pd
import streamlit as st

from factors import get_factor_summary, get_stock_universe
from utils import fetch_stock_data

st.set_page_config(page_title="종목 추천", page_icon="🎯", layout="wide")

st.title("팩터 기반 종목 추천")
st.caption("팩터 점수 필터링 → 종합 순위 상위 종목 선정 → 동일 가중 포트폴리오 산출")

# ---------------------------------------------------------------------------
# 데이터 로드
# ---------------------------------------------------------------------------
with st.spinner("팩터 데이터를 불러오는 중..."):
    df = get_factor_summary()

if df.empty:
    st.error("팩터 데이터를 불러올 수 없습니다.")
    st.stop()

universe = get_stock_universe()

# ---------------------------------------------------------------------------
# 사이드바 — 투자 설정
# ---------------------------------------------------------------------------
st.sidebar.header("투자 설정")

markets = ["KOR", "USA"]
selected_market = st.sidebar.radio("시장 선택", markets, horizontal=True)

if selected_market == "KOR":
    currency_label = "원"
    default_amount = 10_000_000
    price_fmt = ",.0f"
else:
    currency_label = "$"
    default_amount = 10_000
    price_fmt = ",.2f"

total_amount = st.sidebar.number_input(
    f"총 투자금액 ({currency_label})",
    min_value=0,
    value=default_amount,
    step=1_000_000 if selected_market == "KOR" else 1_000,
)

n_stocks = st.sidebar.slider("추천 종목 수", min_value=1, max_value=15, value=5)

st.sidebar.header("팩터 필터")
momentum_range = st.sidebar.slider("모멘텀 점수", 0.0, 100.0, (0.0, 100.0), step=5.0)
value_range = st.sidebar.slider("가치 점수", 0.0, 100.0, (0.0, 100.0), step=5.0)
quality_range = st.sidebar.slider("퀄리티 점수", 0.0, 100.0, (0.0, 100.0), step=5.0)

if st.sidebar.button("데이터 새로고침"):
    st.cache_data.clear()
    st.rerun()

# ---------------------------------------------------------------------------
# 필터링
# ---------------------------------------------------------------------------
filtered = df[df["시장"] == selected_market].copy()

filtered = filtered[
    (filtered["모멘텀 점수"].between(*momentum_range))
    & (filtered["가치 점수"].between(*value_range))
    & (filtered["퀄리티 점수"].between(*quality_range))
]

total_in_market = len(df[df["시장"] == selected_market])
n_passed = len(filtered)
actual_n = min(n_stocks, n_passed)

recommended = filtered.sort_values("종합 점수", ascending=False).head(actual_n)

# ---------------------------------------------------------------------------
# 필터 결과 요약
# ---------------------------------------------------------------------------
col_summary = st.columns(3)
col_summary[0].metric("분석 대상", f"{total_in_market}개")
col_summary[1].metric("필터 통과", f"{n_passed}개")
col_summary[2].metric("최종 추천", f"{actual_n}개")

if recommended.empty:
    st.warning("조건에 맞는 종목이 없습니다. 필터 범위를 넓혀보세요.")
    st.stop()

# ---------------------------------------------------------------------------
# 추천 종목 TOP 3
# ---------------------------------------------------------------------------
st.subheader("추천 종목")

top_cols = st.columns(min(actual_n, 5))
for i, (name, row) in enumerate(recommended.head(5).iterrows()):
    with top_cols[i]:
        st.markdown(f"**#{i + 1} {name}**")
        st.caption(
            f"종합 {row['종합 점수']:.1f} · "
            f"모멘텀 {row['모멘텀 점수']:.1f} · "
            f"가치 {row['가치 점수']:.1f} · "
            f"퀄리티 {row['퀄리티 점수']:.1f}"
        )

# ---------------------------------------------------------------------------
# 팩터 점수 비교 차트
# ---------------------------------------------------------------------------
score_cols_map = {"모멘텀": "모멘텀 점수", "가치": "가치 점수", "퀄리티": "퀄리티 점수"}
melted = (
    recommended[list(score_cols_map.values())]
    .rename(columns={v: k for k, v in score_cols_map.items()})
    .reset_index()
    .melt(id_vars="종목", var_name="팩터", value_name="점수")
)
sort_order = recommended["종합 점수"].sort_values(ascending=False).index.tolist()

factor_colors = {"모멘텀": "#F6903D", "가치": "#5AD8A6", "퀄리티": "#FF6B6B"}
chart = (
    alt.Chart(melted)
    .mark_bar(cornerRadiusEnd=4)
    .encode(
        x=alt.X("점수:Q", scale=alt.Scale(domain=[0, 100]), title="점수"),
        y=alt.Y("종목:N", sort=sort_order, title=""),
        color=alt.Color(
            "팩터:N",
            scale=alt.Scale(
                domain=list(factor_colors.keys()),
                range=list(factor_colors.values()),
            ),
            legend=alt.Legend(orient="top"),
        ),
        yOffset="팩터:N",
        tooltip=["종목", "팩터", alt.Tooltip("점수:Q", format=".1f")],
    )
    .properties(height=max(actual_n * 70, 200))
)
st.altair_chart(chart, use_container_width=True)

# ---------------------------------------------------------------------------
# 현재가 조회 및 투자 배분 산출
# ---------------------------------------------------------------------------
st.subheader("투자 배분표")
st.markdown(f"총 투자금액 **{total_amount:,.0f}{currency_label}** · 동일 가중 배분")


@st.cache_data(ttl=300)
def get_current_price(code):
    """최근 종가 조회"""
    end = datetime.date.today()
    start = end - datetime.timedelta(days=7)
    price_df = fetch_stock_data(code, start, end)
    if not price_df.empty:
        return float(price_df["Close"].iloc[-1])
    return None


per_stock_amount = total_amount / actual_n

allocation_rows = []
for name, row in recommended.iterrows():
    code = universe[name]["code"]
    price = get_current_price(code)

    if price and price > 0:
        shares = math.floor(per_stock_amount / price)
        actual_amount = shares * price
    else:
        shares = None
        actual_amount = None

    allocation_rows.append({
        "종목": name,
        "종합 점수": row["종합 점수"],
        f"현재가({currency_label})": price,
        "매수 수량(주)": shares,
        f"매수 금액({currency_label})": actual_amount,
        "목표 비중(%)": round(100 / actual_n, 1),
    })

alloc_df = pd.DataFrame(allocation_rows)

# 투자 요약
total_actual = alloc_df[f"매수 금액({currency_label})"].sum()
remaining = total_amount - (total_actual if pd.notna(total_actual) else 0)

summary_cols = st.columns(3)
summary_cols[0].metric("목표 투자금액", f"{total_amount:,.0f}{currency_label}")
summary_cols[1].metric(
    "실제 투자금액",
    f"{total_actual:,.0f}{currency_label}" if pd.notna(total_actual) else "-",
)
summary_cols[2].metric("잔여 금액", f"{remaining:,.0f}{currency_label}")

# 배분표
display_df = alloc_df.copy()
st.dataframe(
    display_df.style.format({
        "종합 점수": "{:.1f}",
        f"현재가({currency_label})": f"{{:{price_fmt}}}",
        "매수 수량(주)": "{:.0f}",
        f"매수 금액({currency_label})": f"{{:{price_fmt}}}",
        "목표 비중(%)": "{:.1f}",
    }),
    use_container_width=True,
    hide_index=True,
)

# ---------------------------------------------------------------------------
# 비중 파이 차트
# ---------------------------------------------------------------------------
if total_actual and total_actual > 0:
    pie_data = alloc_df[["종목", f"매수 금액({currency_label})"]].dropna()
    pie_data = pie_data.rename(columns={f"매수 금액({currency_label})": "금액"})
    pie_data["실제 비중(%)"] = (pie_data["금액"] / total_actual * 100).round(1)

    pie_chart = (
        alt.Chart(pie_data)
        .mark_arc(innerRadius=50, cornerRadius=4)
        .encode(
            theta=alt.Theta("금액:Q"),
            color=alt.Color("종목:N", legend=alt.Legend(orient="right")),
            tooltip=["종목", alt.Tooltip("금액:Q", format=",.0f"), "실제 비중(%)"],
        )
        .properties(height=300)
    )
    st.altair_chart(pie_chart, use_container_width=True)

# ---------------------------------------------------------------------------
# 추천 종목 상세 지표
# ---------------------------------------------------------------------------
st.subheader("추천 종목 상세 지표")

detail_cols = [
    "모멘텀 점수", "가치 점수", "퀄리티 점수", "종합 점수",
    "PER", "PBR", "EV/EBITDA", "ROE(%)", "Debt/Equity",
    "12M 수익률(%)", "모멘텀 스코어", "위험조정 모멘텀",
]
available = [c for c in detail_cols if c in recommended.columns]
st.dataframe(
    recommended[available].style.format(
        {c: "{:.1f}" for c in available if recommended[c].dtype == "float64"}
    ),
    use_container_width=True,
)
