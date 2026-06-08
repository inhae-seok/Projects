import FinanceDataReader as fdr
import pandas as pd
import streamlit as st


@st.cache_data(ttl=300)
def fetch_stock_data(code, start_date, end_date):
    try:
        df = fdr.DataReader(code, start_date, end_date)
        return df
    except Exception as e:
        st.error(f"데이터 로드 오류: {e}")
        return pd.DataFrame()
