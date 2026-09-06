# pages/2_🏢_종목_분석.py
import datetime

import streamlit as st
from config import STOCKS
from utils import fetch_stock_data

st.set_page_config(page_title="종목 분석", page_icon="🏢")

st.title("🏢 개별 종목 상세 분석")

STOCKS = {**STOCKS["KOR"], **STOCKS["USA"]}

selected = st.selectbox("종목 선택", list(STOCKS.keys()))
code = STOCKS[selected]

start = st.date_input("시작일", datetime.date.today() - datetime.timedelta(days=365))
end = st.date_input("종료일", datetime.date.today())

df = fetch_stock_data(code, start, end)

if not df.empty:
    st.write(f"### {selected} 주가 흐름")
    st.line_chart(df["Close"])
