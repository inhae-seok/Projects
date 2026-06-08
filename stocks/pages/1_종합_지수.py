# pages/1_📈_종합_지수.py
import datetime

import altair as alt
import streamlit as st
from config import STOCK_INDEX, STOCK_INDEX_GROUPS
from utils import fetch_stock_data

# 페이지 설정
st.set_page_config(
    page_title="종합 지수",
    page_icon="📈",
    layout="wide",
)

st.title("시장 종합 지수")

# 기간 선택
horizon_map = {
    "7 days": 7,
    "1 month": 30,
    "3 months": 90,
    "6 months": 180,
    "1 year": 365,
    "3 years": 1095,
    "5 years": 1825,
}

horizon = st.radio(
    "기간 선택",
    options=list(horizon_map.keys()),
    index=2,
    horizontal=True,
)

end = datetime.date.today()
start = end - datetime.timedelta(days=horizon_map[horizon])

"""
현재가 및 변동률
"""
index_cnt = len(STOCK_INDEX)
MAX_TOP_CELLS = 7
top_cells = st.columns(MAX_TOP_CELLS)

dfs = {name: fetch_stock_data(code, start, end) for name, code in STOCK_INDEX.items()}

for i, (name, code) in enumerate(STOCK_INDEX.items()):
    df = dfs[name]

    metric_cell = top_cells[i % MAX_TOP_CELLS].container(border=True)
    with metric_cell:
        st.subheader(name)
        if not df.empty:
            latest_close = df["Close"][-1]
            previous_close = df["Close"][-2]
            change = latest_close - previous_close
            change_pct = (change / previous_close) * 100
            st.metric(
                label="현재가",
                value=f"{latest_close:,.2f}",
                delta=f"{change:,.2f} ({change_pct:.2f}%)",
            )
        else:
            st.write("데이터가 없습니다.")

"""
주가 흐름 차트
"""
for key in STOCK_INDEX_GROUPS.keys():
    st.header(key)
    stocks = STOCK_INDEX_GROUPS[key]
    cols = st.columns(len(stocks))
    for i, name in enumerate(stocks):
        code = STOCK_INDEX[name]
        df = dfs[name]
        with cols[i % len(stocks)]:
            st.subheader(name)
            if not df.empty:
                df_reset = df.reset_index()
                df_reset.columns = ["Date"] + df_reset.columns[1:].tolist()
                chart = (
                    alt.Chart(df_reset)
                    .mark_line()
                    .encode(
                        x=alt.X("Date:T", title="날짜"),
                        y=alt.Y("Close:Q", title="종가", scale=alt.Scale(zero=False)),
                    )
                    .properties(height=300)
                )
                st.altair_chart(chart, use_container_width=True)
            else:
                st.write("데이터가 없습니다.")
