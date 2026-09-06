# pages/1_📈_종합_지수.py
import datetime

import altair as alt
import pandas as pd
import streamlit as st
from allocation import (
    DEFAULT_HEDGE_COST,
    FX_GUIDE,
    LOOKBACK_OPTIONS,
    RETURN_PERIODS,
    classify_fx,
    fx_context,
    hedge_breakeven,
    index_correlation,
    momentum_table,
    scan_assets,
)
from config import STOCK_INDEX, STOCK_INDEX_GROUP_LABELS, STOCK_INDEX_GROUPS
from utils import fetch_stock_data

st.set_page_config(page_title="종합 지수", page_icon="📈", layout="wide")

st.title("시장 종합 지수")
st.caption("주식·채권·환율·귀금속·가상자산을 한 화면에서 비교합니다.")

# 그룹 내 여러 계열을 겹쳐 그릴 때 쓰는 고정 색 순서 (순환시키지 않는다)
SERIES_COLORS = ["#4A90D9", "#F6903D", "#5AD8A6"]

horizon_map = {
    "7일": 7,
    "1개월": 30,
    "3개월": 90,
    "6개월": 180,
    "1년": 365,
    "3년": 1095,
    "5년": 1825,
}

horizon = st.radio("기간 선택", list(horizon_map.keys()), index=2, horizontal=True)

end = datetime.date.today()
start = end - datetime.timedelta(days=horizon_map[horizon])

dfs = {name: fetch_stock_data(code, start, end) for name, code in STOCK_INDEX.items()}

# ---------------------------------------------------------------------------
# 현재가 카드 — 선택한 기간의 수익률을 함께 보여준다
# ---------------------------------------------------------------------------
st.subheader("현재가 및 변동률")

PER_ROW = 5
names = list(STOCK_INDEX)
for row_start in range(0, len(names), PER_ROW):
    row = names[row_start : row_start + PER_ROW]
    cols = st.columns(PER_ROW)
    for col, name in zip(cols, row):
        df = dfs[name]
        with col.container(border=True):
            st.markdown(f"**{name}**")
            if df.empty or len(df) < 2:
                st.write("데이터가 없습니다.")
                continue
            close = df["Close"].dropna()
            latest = float(close.iloc[-1])
            period_ret = (latest / float(close.iloc[0]) - 1) * 100
            day_ret = (latest / float(close.iloc[-2]) - 1) * 100
            st.metric(
                label=f"현재가 · {horizon} 수익률",
                value=f"{latest:,.2f}",
                delta=f"{period_ret:+.2f}%",
                help=f"{horizon} 전 {close.iloc[0]:,.2f} → 현재 {latest:,.2f}",
            )
            st.caption(f"전일 대비 {day_ret:+.2f}%")

# ---------------------------------------------------------------------------
# 그룹별 추이 — 기본은 정규화 비교(같은 축에서 상대 강도가 보인다)
# ---------------------------------------------------------------------------
st.subheader("그룹별 추이")

mode = st.radio(
    "표시 방식",
    ["정규화 비교 (%)", "절대 가격"],
    horizontal=True,
    help="정규화는 기간 시작을 0%로 맞춰 겹쳐 그립니다. 단위가 다른 자산도 상대 강도를 비교할 수 있습니다.",
)
normalized = mode.startswith("정규화")

for key, members in STOCK_INDEX_GROUPS.items():
    label = STOCK_INDEX_GROUP_LABELS.get(key, key)
    st.markdown(f"##### {label}")

    valid = [n for n in members if not dfs[n].empty]
    if not valid:
        st.write("데이터가 없습니다.")
        continue

    if normalized:
        # 시작=0% 기준 누적수익으로 한 축에 겹쳐 그린다.
        # 단위가 다른 계열을 이중축으로 겹치는 것은 피한다.
        frames = []
        for name in valid:
            close = dfs[name]["Close"].dropna()
            if close.empty:
                continue
            frames.append(pd.DataFrame({
                "날짜": close.index,
                "수익률": (close / float(close.iloc[0]) - 1) * 100,
                "지수": name,
            }))
        if not frames:
            st.write("데이터가 없습니다.")
            continue
        long = pd.concat(frames, ignore_index=True)
        chart = (
            alt.Chart(long)
            .mark_line(strokeWidth=2)
            .encode(
                x=alt.X("날짜:T", title=""),
                y=alt.Y("수익률:Q", title="누적수익(%)"),
                color=alt.Color(
                    "지수:N",
                    sort=valid,
                    scale=alt.Scale(domain=valid, range=SERIES_COLORS[: len(valid)]),
                    legend=alt.Legend(orient="top", title=None),
                ),
                tooltip=["날짜:T", "지수", alt.Tooltip("수익률:Q", format="+.2f")],
            )
            .properties(height=300)
        )
        zero = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(
            color="#8C8C8C", strokeDash=[4, 4]
        ).encode(y="y:Q")
        st.altair_chart(chart + zero, use_container_width=True)

        finals = {n: float(long[long["지수"] == n]["수익률"].iloc[-1]) for n in valid}
        st.caption(
            f"{horizon} 누적 — "
            + " · ".join(f"{n} {v:+.2f}%" for n, v in sorted(finals.items(), key=lambda x: -x[1]))
        )
    else:
        cols = st.columns(len(valid))
        for col, name in zip(cols, valid):
            with col:
                st.markdown(f"**{name}**")
                close = dfs[name]["Close"].dropna()
                price_df = pd.DataFrame({"날짜": close.index, "종가": close.values})
                chart = (
                    alt.Chart(price_df)
                    .mark_line(strokeWidth=2, color=SERIES_COLORS[0])
                    .encode(
                        x=alt.X("날짜:T", title=""),
                        y=alt.Y("종가:Q", title="종가", scale=alt.Scale(zero=False)),
                        tooltip=["날짜:T", alt.Tooltip("종가:Q", format=",.2f")],
                    )
                    .properties(height=300)
                )
                st.altair_chart(chart, use_container_width=True)

# ---------------------------------------------------------------------------
# 자산배분 검토
#
# 두 종류의 질문을 구분해서 답한다.
#   "최근 얼마나 움직였나 / 지금 들어갈 자리인가" → 최근 움직임 탭 (모멘텀·추세·과열)
#   "역사적으로 비싼가 싼가"                     → 장기 위치 탭 (백분위)
# 환율만은 모멘텀 논리가 통하지 않아 별도 탭에서 평균회귀·비용 관점으로 다룬다.
# ---------------------------------------------------------------------------
st.sidebar.header("자산배분 검토 설정")
lookback_label = st.sidebar.radio(
    "분포 기준 기간", list(LOOKBACK_OPTIONS.keys()), index=2,
    help="백분위·이격도를 어느 기간의 분포에서 계산할지. 짧으면 최근 기억에 휘둘립니다.",
)
lookback = LOOKBACK_OPTIONS[lookback_label]

fx_low, fx_high = st.sidebar.slider(
    "환율 판정 밴드 (백분위 %)", 0, 100, (30, 70), step=5,
    help="이 밖으로 나갈 때만 저평가/고평가로 봅니다. 안쪽은 '판단 근거 없음'.",
)
hedge_cost = st.sidebar.number_input(
    "환헤지 연 비용 (%)", min_value=0.0, max_value=10.0,
    value=DEFAULT_HEDGE_COST, step=0.1,
    help="선물환 롤오버 비용 ≈ 한미 금리차. 실측 기준 약 2.8%.",
)
hold_years = st.sidebar.slider(
    "예상 보유 기간 (년)", 1, 30, 10,
    help="연금이라면 길게 잡으세요. 길수록 환헤지 누적비용이 커집니다.",
)

st.divider()
st.header("자산배분 검토")

tab_recent, tab_position, tab_fx, tab_corr = st.tabs(
    ["📊 최근 움직임", "📍 장기 위치", "💱 환율 판단", "🔗 상관관계"]
)

# ---------------------------------------------------------------------------
# 최근 움직임 — 모멘텀 · 추세 · 과열도
# ---------------------------------------------------------------------------
with tab_recent:
    st.caption(
        "기간별 수익률로 **최근 얼마나 움직였는지**, 추세·과열도로 **지금 어떤 자리인지**를 봅니다. "
        "주식·금·코인은 모멘텀이 관측되는 팩터라 이 해석이 성립하지만, "
        "**통화는 평균회귀 관점으로 따로 읽습니다.**"
    )

    mom = momentum_table(lookback)
    if mom.empty:
        st.warning("데이터를 불러올 수 없습니다.")
    else:
        period_cols = [c for c in RETURN_PERIODS if c in mom.columns]
        sort_by = st.radio(
            "정렬 기준", period_cols, index=min(1, len(period_cols) - 1), horizontal=True
        )
        mom_sorted = mom.sort_values(sort_by, ascending=False, na_position="last")

        st.markdown("**기간별 수익률 (%)**")
        heat_long = mom_sorted.melt(
            id_vars="지수", value_vars=period_cols, var_name="기간", value_name="수익률"
        ).dropna(subset=["수익률"])
        # 색 범위를 최대값에 맞추면 이상치 하나가 나머지 셀을 전부 뭉갠다.
        # 90분위로 잡고 그 밖은 clamp — 실제 숫자는 셀 안에 표시되므로 정보 손실은 없다.
        lim = float(heat_long["수익률"].abs().quantile(0.9)) or 1.0
        ret_heat = (
            alt.Chart(heat_long)
            .mark_rect()
            .encode(
                x=alt.X("기간:N", sort=period_cols, title=""),
                y=alt.Y("지수:N", sort=mom_sorted["지수"].tolist(), title=""),
                color=alt.Color(
                    "수익률:Q",
                    scale=alt.Scale(
                        domain=[-lim, 0, lim],
                        range=["#4A90D9", "#F5F5F5", "#F6903D"],
                        clamp=True,
                    ),
                    legend=alt.Legend(title="수익률(%)"),
                ),
                tooltip=["지수", "기간", alt.Tooltip("수익률:Q", format="+.2f")],
            )
            .properties(height=max(len(mom_sorted) * 34, 260))
        )
        ret_text = (
            alt.Chart(heat_long)
            .mark_text(baseline="middle", fontSize=10)
            .encode(
                x=alt.X("기간:N", sort=period_cols),
                y=alt.Y("지수:N", sort=mom_sorted["지수"].tolist()),
                text=alt.Text("수익률:Q", format="+.1f"),
            )
        )
        st.altair_chart(ret_heat + ret_text, use_container_width=True)
        st.caption(
            f"주황 = 상승, 파랑 = 하락(색 농도는 ±{lim:.0f}%에서 포화). "
            "**가로로 읽으면** 한 자산의 단기→장기 흐름이, "
            "**세로로 읽으면** 같은 기간 자산 간 상대 강도가 보입니다."
        )

        st.markdown("**추세 · 과열도 · 지금 어떤 자리인가**")
        state_cols = ["지수", "추세", "과열도", "RSI(14)", "이격 Z", "상태"]
        avail = [c for c in state_cols if c in mom_sorted.columns]

        def _heat_color(v):
            return {"과열": "color: #F6903D", "침체": "color: #4A90D9"}.get(v, "color: #8C8C8C")

        def _trend_color(v):
            return {"상승추세": "color: #F6903D", "하락추세": "color: #4A90D9"}.get(v, "color: #8C8C8C")

        st.dataframe(
            mom_sorted[avail].style
            .format({"RSI(14)": "{:.1f}", "이격 Z": "{:+.2f}"})
            .map(_heat_color, subset=["과열도"])
            .map(_trend_color, subset=["추세"]),
            hide_index=True, use_container_width=True,
        )
        with st.expander("지표 읽는 법"):
            st.markdown(
                """
- **추세** — 20/60/200일 이동평균 배열. 단기>중기>장기면 `상승추세`, 반대면 `하락추세`, 엇갈리면 `혼조`
- **RSI(14)** — 70 이상 과매수 / 30 이하 과매도 (관례적 기준)
- **이격 Z** — 장기 이동평균과의 괴리를 그 자산의 평소 변동성으로 표준화한 값.
  ±1.5를 넘으면 평소보다 크게 벌어진 상태입니다. 자산마다 변동성이 달라 고정 %보다 공정합니다
- **상태** — 추세와 과열도의 조합을 서술한 것입니다. **매수/매도 신호가 아닙니다.**
  추세는 이어질 수도 꺾일 수도 있고, 과열은 더 과열될 수 있습니다

> 실전에서 가장 쓸모 있는 조합은 **`상승추세` + `침체`**(추세 속 조정)와
> **`하락추세` + `과열`**(하락 중 되돌림)입니다. 둘 다 '반대 방향으로 잠깐 움직인 자리'라
> 분할 진입·이익 실현을 검토할 만합니다.
"""
            )

# ---------------------------------------------------------------------------
# 장기 위치 — 분포상 백분위
# ---------------------------------------------------------------------------
with tab_position:
    st.caption(
        f"각 지수가 최근 {lookback_label} 분포에서 어디에 있는지. "
        "**백분위 90%는 '지난 기간 중 90%의 날보다 비싸다'는 뜻**이지, 더 오른다/내린다는 뜻이 아닙니다."
    )

    scan = scan_assets(lookback)
    if scan.empty:
        st.warning("데이터를 불러올 수 없습니다.")
    else:
        scan_sorted = scan.sort_values("백분위", ascending=False)
        pos_chart = (
            alt.Chart(scan_sorted)
            .mark_bar(cornerRadiusEnd=3)
            .encode(
                x=alt.X("백분위:Q", scale=alt.Scale(domain=[0, 100]), title="분포상 위치 (백분위 %)"),
                y=alt.Y("지수:N", sort=scan_sorted["지수"].tolist(), title=""),
                color=alt.Color(
                    "백분위:Q",
                    scale=alt.Scale(domain=[0, 50, 100], range=["#4A90D9", "#D9D9D9", "#F6903D"]),
                    legend=alt.Legend(title="백분위", orient="right"),
                ),
                tooltip=[
                    "지수",
                    alt.Tooltip("현재값:Q", format=",.2f"),
                    alt.Tooltip("백분위:Q", format=".1f"),
                    alt.Tooltip("평균 대비(%):Q", format="+.2f"),
                    alt.Tooltip("52주 위치(%):Q", format=".1f"),
                ],
            )
            .properties(height=max(len(scan_sorted) * 32, 240))
        )
        mid = alt.Chart(pd.DataFrame({"x": [50]})).mark_rule(
            color="#8C8C8C", strokeDash=[4, 4]
        ).encode(x="x:Q")
        st.altair_chart(pos_chart + mid, use_container_width=True)

        st.dataframe(
            scan_sorted.style.format({
                "현재값": "{:,.2f}", "백분위": "{:.1f}", "평균 대비(%)": "{:+.2f}",
                "Z-score": "{:+.2f}", "52주 위치(%)": "{:.1f}",
                "1M(%)": "{:+.2f}", "3M(%)": "{:+.2f}", "12M(%)": "{:+.2f}",
            }),
            hide_index=True, use_container_width=True,
        )
        st.caption(
            "**백분위와 52주 위치가 엇갈릴 때**가 중요합니다. "
            "10년 백분위는 높은데 52주 위치가 0%면 '최근 급락했지만 역사적으로는 여전히 비싸다'는 뜻입니다."
        )

# ---------------------------------------------------------------------------
# 환율 판단 — 환전 · 환헤지
# ---------------------------------------------------------------------------
with tab_fx:
    fx = fx_context(lookback)
    if not fx:
        st.warning("환율 데이터를 불러올 수 없습니다.")
    else:
        verdict = classify_fx(fx["백분위"], fx_low, fx_high)
        guide = FX_GUIDE[verdict]
        be = hedge_breakeven(fx["현재값"], fx["평균"], hedge_cost, hold_years)

        fm = st.columns(4)
        fm[0].metric("원달러 현재", f"{fx['현재값']:,.2f}")
        fm[1].metric(
            f"{lookback_label} 백분위", f"{fx['백분위']:.1f}%",
            help="100%에 가까울수록 역사적으로 비싼 달러(원화 약세)",
        )
        fm[2].metric(
            "장기 평균 대비", f"{fx['평균 대비(%)']:+.2f}%",
            help=f"{lookback_label} 평균 {fx['평균']:,.2f}원 대비",
        )
        fm[3].metric("52주 위치", f"{fx['52주 위치(%)']:.1f}%")

        box = {"저평가": st.success, "중립": st.info, "고평가": st.warning}[verdict]
        box(f"**{verdict} 구간 — {guide['summary']}**")

        g1, g2 = st.columns(2)
        g1.markdown(f"**💱 환전**\n\n{guide['환전']}")
        g2.markdown(f"**🛒 매수 방식**\n\n{guide['매수']}")
        st.caption(f"근거 — {guide['근거']}")

        st.markdown("**환헤지 손익분기**")
        st.caption(
            f"보유기간 뒤 환율이 장기 평균({fx['평균']:,.2f}원)으로 회귀한다고 **가정**했을 때, "
            f"환헤지형(연 {hedge_cost:.1f}% 비용)이 환노출형보다 유리한지 계산합니다."
        )
        rows = []
        for y in (1, 3, 5, 10, 20, 30):
            b = hedge_breakeven(fx["현재값"], fx["평균"], hedge_cost, y)
            rows.append({
                "보유기간(년)": y,
                "누적 헤지비용(%)": b["누적 헤지비용(%)"],
                "회귀 시 환노출 손익(%)": b["회귀 시 환노출 손익(%)"],
                "유리한 쪽": "환헤지형(H)" if b["헤지 유리"] else "환노출형",
            })
        st.dataframe(
            pd.DataFrame(rows).style.format({
                "누적 헤지비용(%)": "{:.2f}", "회귀 시 환노출 손익(%)": "{:+.2f}",
            }).map(
                lambda v: "color: #F6903D" if v == "환헤지형(H)" else "color: #4A90D9",
                subset=["유리한 쪽"],
            ),
            hide_index=True, use_container_width=True,
        )
        if be["손익분기 기간(년)"] > 0:
            st.info(
                f"**손익분기 {be['손익분기 기간(년)']}년** — 이보다 짧게 보유할 때만 환헤지가 유리합니다. "
                f"현재 설정({hold_years}년) 기준으로는 **{'환헤지형' if be['헤지 유리'] else '환노출형'}**입니다."
            )
        else:
            st.info(
                "현재 환율이 장기 평균 이하라 **어떤 보유기간에도 환헤지는 불리**합니다. "
                "비용만 나가고 얻을 게 없습니다."
            )

        hist = fx["series"]
        fx_df = pd.DataFrame({"날짜": hist.index, "환율": hist.values})
        lo_v, hi_v = float(hist.quantile(fx_low / 100)), float(hist.quantile(fx_high / 100))
        band = alt.Chart(pd.DataFrame({"lo": [lo_v], "hi": [hi_v]})).mark_rect(
            color="#8C8C8C", opacity=0.12
        ).encode(y="lo:Q", y2="hi:Q")
        line = alt.Chart(fx_df).mark_line(color="#4A90D9").encode(
            x=alt.X("날짜:T", title=""),
            y=alt.Y("환율:Q", scale=alt.Scale(zero=False), title="원/달러"),
            tooltip=["날짜:T", alt.Tooltip("환율:Q", format=",.2f")],
        )
        avg = alt.Chart(pd.DataFrame({"y": [fx["평균"]]})).mark_rule(
            color="#8C8C8C", strokeDash=[5, 5]
        ).encode(y="y:Q")
        st.altair_chart((band + line + avg).properties(height=280), use_container_width=True)
        st.caption(
            f"회색 띠 = 백분위 {fx_low}~{fx_high}% 중립 구간({lo_v:,.0f}~{hi_v:,.0f}원) · "
            f"점선 = {lookback_label} 평균"
        )

# ---------------------------------------------------------------------------
# 상관관계
# ---------------------------------------------------------------------------
with tab_corr:
    st.caption(
        f"최근 {lookback_label} 일간수익률 기준. "
        "**0에 가까운 조합끼리 묶어야 분산이 됩니다.** 0.7 이상이면 사실상 같은 자산입니다."
    )
    corr = index_correlation(lookback)
    if corr.empty:
        st.write("데이터 없음")
    else:
        order = list(corr.columns)
        corr_long = (
            corr.reset_index()
            .melt(id_vars="index", var_name="지수2", value_name="상관")
            .rename(columns={"index": "지수1"})
        )
        heat = (
            alt.Chart(corr_long)
            .mark_rect()
            .encode(
                x=alt.X("지수1:N", sort=order, title=""),
                y=alt.Y("지수2:N", sort=order, title=""),
                color=alt.Color(
                    "상관:Q",
                    scale=alt.Scale(domain=[-1, 0, 1], range=["#4A90D9", "#F5F5F5", "#F6903D"]),
                    legend=alt.Legend(title="상관"),
                ),
                tooltip=["지수1", "지수2", alt.Tooltip("상관:Q", format=".2f")],
            )
            .properties(height=420)
        )
        text = (
            alt.Chart(corr_long)
            .mark_text(baseline="middle", fontSize=10)
            .encode(
                x=alt.X("지수1:N", sort=order),
                y=alt.Y("지수2:N", sort=order),
                text=alt.Text("상관:Q", format=".2f"),
            )
        )
        st.altair_chart(heat + text, use_container_width=True)

st.divider()
st.caption(
    "⚠️ 이 페이지는 **매수/매도 신호를 내지 않습니다.** 최근 변화·추세·분포상 위치·비용 손익분기를 "
    "계산해 보여줄 뿐입니다. 추세는 꺾일 수 있고, 과열은 더 과열될 수 있으며, 평균 회귀는 가정입니다. "
    "신호가 아니라 체크리스트로 쓰세요. 투자 판단과 책임은 본인에게 있습니다."
)
