# main.py
import streamlit as st

st.set_page_config(
    page_title="주식 대시보드 홈",
    page_icon="👋",
)

st.title("👋 주식 대시보드에 오신 것을 환영합니다!")

st.markdown(
    """
### 이 앱은 다음과 같은 기능을 제공합니다:
- **👈 왼쪽 사이드바**에서 페이지를 선택하세요.
- **📈 종합 지수:** 코스피, 나스닥 등 주요 시장 지수 확인
- **🏢 종목 분석:** 삼성전자, 테슬라 등 개별 종목 상세 분석
- **📊 팩터 분석:** 모멘텀·가치·퀄리티 팩터 기반 종목 평가 및 순위
- **🎯 종목 추천:** 팩터 필터링 기반 종목 선정 및 동일 가중 포트폴리오 산출
- **⚖️ 올웨더 포트폴리오:** 연금계좌 All Weather 자산배분·리밸런싱·성과/리스크 모니터링
"""
)

st.info("데이터 출처: FinanceDataReader (Naver Finance, Yahoo Finance)")
