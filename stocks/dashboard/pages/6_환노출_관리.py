# pages/6_💱_환노출_관리.py
import altair as alt
import pandas as pd
import streamlit as st

from allweather import DEFAULT_US_EQUITY, get_current_prices
from currency import (
    ACCOUNT_TYPES,
    CURRENCIES,
    compute_exposure,
    empty_rows,
    rebalance_actions,
    seed_rows,
)

st.set_page_config(page_title="환노출 관리", page_icon="💱", layout="wide")

st.title("💱 전체 자산 환노출 관리")
st.caption(
    "리스크 관리의 단위는 계좌가 아니라 전체 자산입니다. "
    "연금계좌 하나가 해외자산 100%여도, 원화 급여·예금·부동산까지 합치면 실제 환노출 비율은 전혀 다릅니다."
)

GREEN, RED, GRAY = "#5AD8A6", "#FF6B6B", "#8C8C8C"

# ---------------------------------------------------------------------------
# 사이드바 — 목표 범위
# ---------------------------------------------------------------------------
st.sidebar.header("목표 환노출 범위")
low, high = st.sidebar.slider(
    "목표 비율 (%)", 0, 100, (20, 40), step=5,
    help="정답은 없습니다. 원화 지출·부채 비중이 클수록 낮게 잡습니다.",
)
st.sidebar.caption(
    "환율은 기대수익이 0에 가까운 리스크 요인입니다. "
    "'맞히는' 게 아니라 범위를 정해두고 벗어날 때만 조정하는 대상입니다."
)

if st.sidebar.button("올웨더 보유분 다시 불러오기"):
    st.session_state.pop("fx_rows", None)
    st.rerun()

# ---------------------------------------------------------------------------
# 자산 입력 — 올웨더 보유분을 시드로 깔아준다
# ---------------------------------------------------------------------------
if "fx_rows" not in st.session_state:
    try:
        prices = get_current_prices(DEFAULT_US_EQUITY)
    except Exception:
        prices = {}
    st.session_state.fx_rows = seed_rows(
        st.session_state.get("aw_holdings"), prices
    ) + empty_rows(2)

st.subheader("① 보유 자산 입력")
st.markdown(
    "**모든 계좌의 자산을 넣으세요.** 원화 자산(예금·국내주식·전세보증금)을 빼면 환노출 비율이 과대평가됩니다."
)

edited = st.data_editor(
    pd.DataFrame(st.session_state.fx_rows),
    column_config={
        "항목": st.column_config.TextColumn(width="medium"),
        "계좌": st.column_config.SelectboxColumn(options=ACCOUNT_TYPES),
        "평가액(원)": st.column_config.NumberColumn(min_value=0, step=100_000, format="%d"),
        "통화": st.column_config.SelectboxColumn(options=CURRENCIES),
        "환헤지": st.column_config.CheckboxColumn(help="(H) 환헤지형 상품이면 체크 — 환위험이 제거됩니다."),
    },
    num_rows="dynamic",
    hide_index=True,
    use_container_width=True,
    key="fx_editor",
)
st.session_state.fx_rows = edited.to_dict("records")
st.caption(
    "※ KRX 금현물처럼 원화로 거래돼도 국제가격×환율에 연동되는 자산은 `USD`로 두세요 — 실질은 환노출입니다."
)

exp = compute_exposure(edited)
if not exp:
    st.info("평가액을 입력하면 환노출을 집계합니다.")
    st.stop()

# ---------------------------------------------------------------------------
# 집계
# ---------------------------------------------------------------------------
st.subheader("② 환노출 현황")

act = rebalance_actions(exp["total"], exp["exposed"], low, high)
status = act.get("status", "적정")
status_color = GREEN if status == "적정" else RED

m = st.columns(4)
m[0].metric("총자산", f"{exp['total']:,.0f}원")
m[1].metric("환노출 금액", f"{exp['exposed']:,.0f}원")
m[2].metric("환노출 비율", f"{exp['ratio']:.1f}%")
m[3].metric(
    "목표 대비", status,
    delta=None if status == "적정" else f"{act['gap']:+.1f}%p",
    delta_color="inverse",
)

# 목표 범위 대비 미터
band_df = pd.DataFrame({"low": [low], "high": [high]})
cur_df = pd.DataFrame({"구분": ["현재"], "비율": [exp["ratio"]]})
meter = alt.layer(
    alt.Chart(band_df).mark_rect(color=GREEN, opacity=0.18).encode(
        x=alt.X("low:Q", scale=alt.Scale(domain=[0, 100]), title="환노출 비율(%)"),
        x2="high:Q",
    ),
    alt.Chart(cur_df).mark_bar(size=26, cornerRadiusEnd=4, color=status_color).encode(
        x=alt.X("비율:Q", scale=alt.Scale(domain=[0, 100])),
        tooltip=[alt.Tooltip("비율:Q", format=".1f", title="환노출 비율(%)")],
    ),
    alt.Chart(cur_df).mark_text(align="left", dx=8, dy=0, fontSize=13).encode(
        x=alt.X("비율:Q"), text=alt.Text("비율:Q", format=".1f"),
    ),
).properties(height=90)
st.altair_chart(meter, use_container_width=True)
st.caption(f"초록 띠 = 목표 범위 {low}~{high}% · 막대 = 현재 {exp['ratio']:.1f}%")

# 구성 차트
c1, c2 = st.columns(2)
with c1:
    st.markdown("**통화 노출 구분**")
    bucket_colors = {"원화자산": GRAY, "환노출": RED, "환헤지(외화자산)": GREEN}
    donut = (
        alt.Chart(exp["by_bucket"])
        .mark_arc(innerRadius=55, cornerRadius=3)
        .encode(
            theta="평가액(원):Q",
            color=alt.Color(
                "구분:N",
                scale=alt.Scale(domain=list(bucket_colors), range=list(bucket_colors.values())),
                legend=alt.Legend(orient="bottom"),
            ),
            tooltip=["구분", alt.Tooltip("평가액(원):Q", format=",.0f")],
        )
        .properties(height=280)
    )
    st.altair_chart(donut, use_container_width=True)

with c2:
    st.markdown("**계좌별 구성**")
    acc = (
        alt.Chart(exp["by_account"])
        .mark_bar(cornerRadiusEnd=3)
        .encode(
            x=alt.X("평가액(원):Q", title="평가액(원)", stack=True),
            y=alt.Y("계좌:N", sort="-x", title=""),
            color=alt.Color(
                "구분:N",
                scale=alt.Scale(domain=list(bucket_colors), range=list(bucket_colors.values())),
                legend=alt.Legend(orient="bottom"),
            ),
            tooltip=["계좌", "구분", alt.Tooltip("평가액(원):Q", format=",.0f")],
        )
        .properties(height=280)
    )
    st.altair_chart(acc, use_container_width=True)

if not exp["by_currency"].empty:
    st.markdown("**노출 통화별 내역**")
    st.dataframe(
        exp["by_currency"].style.format({"평가액(원)": "{:,.0f}"}),
        hide_index=True, use_container_width=True,
    )

# ---------------------------------------------------------------------------
# 조정 액션
# ---------------------------------------------------------------------------
st.subheader("③ 필요한 조정")

if status == "적정":
    st.success(
        f"환노출 {exp['ratio']:.1f}%로 목표 범위({low}~{high}%) 안에 있습니다. **할 일 없음.** "
        "환율이 움직여도 범위를 벗어나기 전까지는 그대로 두세요."
    )
else:
    verb = "줄이려면" if status == "초과" else "늘리려면"
    st.warning(
        f"환노출 {exp['ratio']:.1f}%로 목표({low}~{high}%)를 **{act['gap']:.1f}%p {status}**했습니다."
    )
    a1, a2 = st.columns(2)
    a1.metric(f"경로 A — {act['switch_label']}", f"{act['switch']:,.0f}원",
              help="총자산은 그대로 두고 통화만 갈아탑니다. 매도가 필요합니다.")
    if act.get("add") is not None:
        a2.metric(f"경로 B — {act['add_label']}", f"{act['add']:,.0f}원",
                  help="매도 없이 신규 자금만 넣어서 비율을 맞춥니다. 연금·적립식이라면 이 쪽이 유리합니다.")
    st.caption(
        f"환노출을 {verb} 위 두 경로 중 하나를 쓰면 됩니다. "
        "**조정은 연금계좌가 아니라 일반계좌·ISA에서 하는 것을 권합니다** — "
        "연금계좌는 매매 자유도가 낮고 장기 복리가 핵심이라 조정 레버로 쓰기에 가장 부적합합니다."
    )

st.divider()
st.caption(
    "⚠️ 환율은 기대수익이 0에 가까운 리스크 요인이라 '전망해서 대응'하는 대상이 아닙니다. "
    "목표 범위를 정해두고 벗어날 때만 조정하세요. 환율이 급변한 직후의 구조 변경(예: 사후 환헤지 전환)은 "
    "가장 비싼 타이밍이 되기 쉽습니다. 투자 판단과 책임은 본인에게 있습니다."
)
