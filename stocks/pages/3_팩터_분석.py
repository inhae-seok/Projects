# pages/3_📊_팩터_분석.py
import datetime

import altair as alt
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from factors import (
    QUALITY_COLS,
    VALUE_COLS,
    get_stock_universe,
    get_factor_summary,
)
from utils import fetch_stock_data

st.set_page_config(page_title="팩터 분석", page_icon="📊", layout="wide")

st.title("팩터 분석 대시보드")
st.caption("모멘텀 · 가치 · 퀄리티 팩터를 기반으로 종목을 평가합니다.")

# ---------------------------------------------------------------------------
# 데이터 로드
# ---------------------------------------------------------------------------
with st.spinner("팩터 데이터를 불러오는 중... (최초 로드 시 시간이 걸릴 수 있습니다)"):
    df = get_factor_summary()

if df.empty:
    st.error("팩터 데이터를 불러올 수 없습니다.")
    st.stop()

# ---------------------------------------------------------------------------
# 사이드바
# ---------------------------------------------------------------------------
if st.sidebar.button("데이터 새로고침"):
    st.cache_data.clear()
    st.rerun()

markets = ["전체"] + sorted(df["시장"].unique().tolist())
selected_market = st.sidebar.selectbox("시장 필터", markets)

if selected_market != "전체":
    df = df[df["시장"] == selected_market]

# ---------------------------------------------------------------------------
# 탭 구성
# ---------------------------------------------------------------------------
tab_total, tab_momentum, tab_value, tab_quality = st.tabs(
    ["종합 순위", "모멘텀", "가치", "퀄리티"]
)

MARKET_COLORS = {"KOR": "#5B8FF9", "USA": "#F6903D"}


# ---------------------------------------------------------------------------
# 헬퍼 함수
# ---------------------------------------------------------------------------
def render_score_bar(df_view, score_col, color):
    """수평 막대 차트로 스코어 시각화"""
    chart_data = (
        df_view[[score_col]]
        .dropna()
        .reset_index()
        .rename(columns={"종목": "종목"})
        .sort_values(score_col, ascending=False)
    )
    if chart_data.empty:
        st.info("표시할 데이터가 없습니다.")
        return

    chart = (
        alt.Chart(chart_data)
        .mark_bar(cornerRadiusEnd=4)
        .encode(
            x=alt.X(f"{score_col}:Q", title="점수 (0~100)", scale=alt.Scale(domain=[0, 100])),
            y=alt.Y("종목:N", sort="-x", title=""),
            color=alt.value(color),
            tooltip=["종목", alt.Tooltip(f"{score_col}:Q", format=".1f")],
        )
        .properties(height=max(len(chart_data) * 28, 200))
    )
    st.altair_chart(chart, use_container_width=True)


def render_detail_table(df_view, columns, title):
    """팩터 상세 지표 테이블 표시"""
    available = [c for c in columns if c in df_view.columns]
    if not available:
        st.info("표시할 지표가 없습니다.")
        return
    st.markdown(f"**{title}**")
    display = df_view[available].copy()
    st.dataframe(display, use_container_width=True)


def render_metric_cards(df_view, score_col):
    """상위 3개 종목을 메트릭 카드로 표시"""
    top = df_view[score_col].dropna().sort_values(ascending=False).head(3)
    if top.empty:
        return
    cols = st.columns(len(top))
    medals = ["1st", "2nd", "3rd"]
    for i, (name, score) in enumerate(top.items()):
        with cols[i]:
            st.metric(label=f"{medals[i]} {name}", value=f"{score:.1f}점")


def render_indicator_scatter(df_view, pairs, top_n=10):
    """지표 간 산점도 (상위 N개 종목만 라벨 표시)"""
    top_names = df_view["종합 점수"].sort_values(ascending=False).head(top_n).index.tolist()
    scatter_src = df_view.reset_index()
    label_src = scatter_src[scatter_src["종목"].isin(top_names)]

    cols = st.columns(len(pairs))
    for i, (x_col, y_col) in enumerate(pairs):
        if x_col not in df_view.columns or y_col not in df_view.columns:
            continue
        with cols[i]:
            valid = scatter_src.dropna(subset=[x_col, y_col])
            valid_labels = label_src.dropna(subset=[x_col, y_col])
            if valid.empty:
                st.info("데이터 없음")
                continue

            points = (
                alt.Chart(valid)
                .mark_circle(size=60, opacity=0.8)
                .encode(
                    x=alt.X(f"{x_col}:Q", title=x_col),
                    y=alt.Y(f"{y_col}:Q", title=y_col),
                    color=alt.Color(
                        "시장:N",
                        scale=alt.Scale(
                            domain=list(MARKET_COLORS.keys()),
                            range=list(MARKET_COLORS.values()),
                        ),
                        legend=alt.Legend(orient="bottom"),
                    ),
                    tooltip=["종목", "시장",
                             alt.Tooltip(f"{x_col}:Q", format=".1f"),
                             alt.Tooltip(f"{y_col}:Q", format=".1f")],
                )
            )
            labels = (
                alt.Chart(valid_labels)
                .mark_text(dy=-10, fontSize=10, color="white")
                .encode(
                    x=alt.X(f"{x_col}:Q"),
                    y=alt.Y(f"{y_col}:Q"),
                    text="종목:N",
                )
            )
            st.altair_chart(
                (points + labels).properties(height=300),
                use_container_width=True,
            )


# ---------------------------------------------------------------------------
# 탭 1: 종합 순위
# ---------------------------------------------------------------------------
with tab_total:
    st.subheader("종합 팩터 순위")
    st.markdown("모멘텀·가치·퀄리티 점수를 동일 가중 평균한 종합 점수 기준입니다.")

    render_metric_cards(df, "종합 점수")

    col_chart, col_table = st.columns([1, 1])

    with col_chart:
        render_score_bar(df, "종합 점수", "#5B8FF9")

    with col_table:
        score_overview = df[["시장", "모멘텀 점수", "가치 점수", "퀄리티 점수", "종합 점수"]].copy()
        score_overview = score_overview.sort_values("종합 점수", ascending=False)
        st.dataframe(
            score_overview.style.format(
                {c: "{:.1f}" for c in score_overview.columns if "점수" in c}
            ),
            use_container_width=True,
        )

    # -- 팩터 간 산점도 --
    st.markdown("#### 팩터 간 상관 분석")

    top_10 = df["종합 점수"].sort_values(ascending=False).head(10).index.tolist()
    scatter_data = df[["시장", "모멘텀 점수", "가치 점수", "퀄리티 점수"]].reset_index()
    label_data = scatter_data[scatter_data["종목"].isin(top_10)]

    scatter_pairs = [
        ("모멘텀 점수", "가치 점수"),
        ("가치 점수", "퀄리티 점수"),
        ("퀄리티 점수", "모멘텀 점수"),
    ]
    scatter_cols = st.columns(3)

    for i, (x_col, y_col) in enumerate(scatter_pairs):
        with scatter_cols[i]:
            points = (
                alt.Chart(scatter_data)
                .mark_circle(size=60, opacity=0.8)
                .encode(
                    x=alt.X(f"{x_col}:Q", scale=alt.Scale(domain=[0, 100]), title=x_col.replace(" 점수", "")),
                    y=alt.Y(f"{y_col}:Q", scale=alt.Scale(domain=[0, 100]), title=y_col.replace(" 점수", "")),
                    color=alt.Color(
                        "시장:N",
                        scale=alt.Scale(
                            domain=list(MARKET_COLORS.keys()),
                            range=list(MARKET_COLORS.values()),
                        ),
                        legend=alt.Legend(orient="bottom"),
                    ),
                    tooltip=["종목", "시장",
                             alt.Tooltip(f"{x_col}:Q", format=".1f"),
                             alt.Tooltip(f"{y_col}:Q", format=".1f")],
                )
            )
            labels = (
                alt.Chart(label_data)
                .mark_text(dy=-10, fontSize=10, color="white")
                .encode(
                    x=alt.X(f"{x_col}:Q"),
                    y=alt.Y(f"{y_col}:Q"),
                    text="종목:N",
                )
            )
            diag = pd.DataFrame({"v": [0, 100]})
            line = (
                alt.Chart(diag)
                .mark_line(strokeDash=[4, 4], color="#CCCCCC")
                .encode(x="v:Q", y="v:Q")
            )
            st.altair_chart(
                (line + points + labels).properties(height=300),
                use_container_width=True,
            )


# ---------------------------------------------------------------------------
# 탭 2: 모멘텀
# ---------------------------------------------------------------------------
with tab_momentum:
    st.subheader("모멘텀 팩터")
    st.markdown(
        "최근 수익률 추세를 기반으로 평가합니다. "
        "`모멘텀 스코어 = 12M 수익률 - 1M 수익률` (단기 노이즈 제거)"
    )

    render_metric_cards(df, "모멘텀 점수")
    render_score_bar(df, "모멘텀 점수", "#F6903D")

    momentum_detail_cols = [
        "1M 수익률(%)", "3M 수익률(%)", "6M 수익률(%)", "12M 수익률(%)",
        "모멘텀 스코어", "12M 변동성(%)", "위험조정 모멘텀",
    ]
    render_detail_table(df, momentum_detail_cols, "모멘텀 상세 지표")

    st.markdown("#### 주요 지표 분포")
    render_indicator_scatter(df, [
        ("6M 수익률(%)", "12M 수익률(%)"),
        ("12M 수익률(%)", "12M 변동성(%)"),
        ("모멘텀 스코어", "위험조정 모멘텀"),
    ])


# ---------------------------------------------------------------------------
# 탭 3: 가치
# ---------------------------------------------------------------------------
with tab_value:
    st.subheader("가치 팩터")
    st.markdown(
        "PER·PBR·EV/EBITDA가 낮고, FCF Yield가 높을수록 저평가로 판단합니다. "
        "절대값이 아닌 **상대순위** 기반 스코어입니다."
    )

    render_metric_cards(df, "가치 점수")
    render_score_bar(df, "가치 점수", "#5AD8A6")

    value_detail_cols = list(VALUE_COLS.keys())
    render_detail_table(df, value_detail_cols, "가치 상세 지표")

    st.markdown("#### 주요 지표 분포")
    render_indicator_scatter(df, [
        ("PER", "PBR"),
        ("PER", "EV/EBITDA"),
        ("EV/EBITDA", "FCF Yield(%)"),
    ])


# ---------------------------------------------------------------------------
# 탭 4: 퀄리티
# ---------------------------------------------------------------------------
with tab_quality:
    st.subheader("퀄리티 팩터")
    st.markdown(
        "ROE·ROA·Gross Margin이 높고, Debt/Equity가 낮을수록 높은 점수를 받습니다."
    )

    render_metric_cards(df, "퀄리티 점수")
    render_score_bar(df, "퀄리티 점수", "#FF6B6B")

    quality_detail_cols = list(QUALITY_COLS.keys())
    render_detail_table(df, quality_detail_cols, "퀄리티 상세 지표")

    st.markdown("#### 주요 지표 분포")
    render_indicator_scatter(df, [
        ("ROE(%)", "ROA(%)"),
        ("ROE(%)", "Debt/Equity"),
        ("Gross Margin(%)", "ROA(%)"),
    ])


# ---------------------------------------------------------------------------
# 개별 종목 팩터 프로필
# ---------------------------------------------------------------------------
st.divider()
st.subheader("개별 종목 팩터 프로필")

selected = st.selectbox("종목 선택", df.index.tolist())

if selected:
    stock_data = df.loc[selected]

    factor_names = ["모멘텀", "가치", "퀄리티"]
    score_keys = ["모멘텀 점수", "가치 점수", "퀄리티 점수"]
    scores = [stock_data.get(k, 0) or 0 for k in score_keys]

    col_profile, col_detail = st.columns([1, 2])

    with col_profile:
        # 레이더 차트 (Plotly)
        fig = go.Figure()
        fig.add_trace(go.Scatterpolar(
            r=scores + [scores[0]],
            theta=factor_names + [factor_names[0]],
            fill="toself",
            fillcolor="rgba(91, 143, 249, 0.25)",
            line=dict(color="#5B8FF9", width=2),
            marker=dict(size=6),
            name=selected,
        ))
        # 전체 평균 오버레이
        avg_scores = [df[k].mean() for k in score_keys]
        fig.add_trace(go.Scatterpolar(
            r=avg_scores + [avg_scores[0]],
            theta=factor_names + [factor_names[0]],
            fill="toself",
            fillcolor="rgba(200, 200, 200, 0.15)",
            line=dict(color="#AAAAAA", width=1, dash="dot"),
            marker=dict(size=4),
            name="전체 평균",
        ))
        fig.update_layout(
            polar=dict(
                radialaxis=dict(range=[0, 100], showticklabels=True, tickfont=dict(size=10)),
            ),
            showlegend=True,
            legend=dict(orientation="h", yanchor="bottom", y=-0.15, xanchor="center", x=0.5),
            margin=dict(l=40, r=40, t=20, b=40),
            height=300,
        )
        st.plotly_chart(fig, use_container_width=True)
        st.metric("종합 점수", f"{stock_data.get('종합 점수', 0):.1f}")

    with col_detail:
        detail_items = {}
        for col in df.columns:
            if col not in ("시장", "시가총액", "모멘텀 점수", "가치 점수", "퀄리티 점수", "종합 점수"):
                val = stock_data.get(col)
                if val is not None and not (isinstance(val, float) and pd.isna(val)):
                    detail_items[col] = val

        if detail_items:
            detail_df = pd.DataFrame(
                {"지표": detail_items.keys(), "값": detail_items.values()}
            )
            st.dataframe(detail_df, use_container_width=True, hide_index=True)

    # -- 최근 주가 흐름 --
    st.markdown(f"#### {selected} 주가 흐름")

    universe = get_stock_universe()
    stock_code = universe[selected]["code"]

    price_period = st.radio(
        "기간",
        ["1M", "3M", "6M", "1Y"],
        index=2,
        horizontal=True,
        key="price_period",
    )
    period_days = {"1M": 30, "3M": 90, "6M": 180, "1Y": 365}[price_period]
    end_date = datetime.date.today()
    start_date = end_date - datetime.timedelta(days=period_days)

    price_df = fetch_stock_data(stock_code, start_date, end_date)

    if not price_df.empty:
        price_reset = price_df[["Close"]].reset_index()
        price_reset.columns = ["Date", "Close"]

        price_chart = (
            alt.Chart(price_reset)
            .mark_area(
                line={"color": "#5B8FF9", "strokeWidth": 2},
                color=alt.Gradient(
                    gradient="linear",
                    stops=[
                        alt.GradientStop(color="rgba(91,143,249,0.3)", offset=0),
                        alt.GradientStop(color="rgba(91,143,249,0.02)", offset=1),
                    ],
                    x1=1, x2=1, y1=1, y2=0,
                ),
            )
            .encode(
                x=alt.X("Date:T", title=""),
                y=alt.Y("Close:Q", title="종가", scale=alt.Scale(zero=False)),
                tooltip=["Date:T", alt.Tooltip("Close:Q", format=",.0f")],
            )
            .properties(height=250)
        )
        st.altair_chart(price_chart, use_container_width=True)
    else:
        st.info("주가 데이터를 불러올 수 없습니다.")
