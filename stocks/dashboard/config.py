STOCK_INDEX = {
    "KOSPI": "^KS11",
    "KOSDAQ": "^KQ11",
    "NASDAQ": "IXIC",
    "S&P 500": "US500",
    # 채권 — 올웨더 비중의 55%가 채권인데 지수 목록에 없었다.
    # 기존 지수와 상관 0.23 이하로, 다른 어떤 항목도 대신하지 못하는 정보다.
    "미국 장기채": "TLT",
    "미국 중기채": "IEF",
    "달러": "USD/KRW",
    "유로": "EUR/KRW",
    "엔화": "JPY/KRW",
    "금": "GC=F",
    "은": "SI=F",
    # 원자재 — 올웨더 4국면 중 '성장↑+물가↑' 칸을 금으로 흡수하면서 비어 있던 자리.
    # 금은 원자재를 대신하지 못한다(금↔WTI 상관 +0.06). 기존 지수와 최대 상관 0.31.
    "원자재": "DBC",
    "Bitcoin": "BTC/USD",
    "Ethereum": "ETH/USD",
}

STOCK_INDEX_GROUPS = {
    "KOR": ["KOSPI", "KOSDAQ"],
    "USA": ["NASDAQ", "S&P 500"],
    "BOND": ["미국 장기채", "미국 중기채"],
    "CURRENCY": ["달러", "유로", "엔화"],
    "METAL": ["금", "은"],
    "COMMODITY": ["원자재"],
    "CRYPTO": ["Bitcoin", "Ethereum"],
}

# 화면에 노출할 그룹명
STOCK_INDEX_GROUP_LABELS = {
    "KOR": "국내 증시",
    "USA": "미국 증시",
    "BOND": "미국 채권",
    "CURRENCY": "환율",
    "METAL": "귀금속",
    "COMMODITY": "원자재",
    "CRYPTO": "가상자산",
}

STOCKS = {
    "KOR": {
        "삼성전자": "005930",
        "SK하이닉스": "000660",
        "현대차": "005380",
        "NAVER": "035420",
        "카카오": "035720",
    },
    "USA": {
        "Apple (애플)": "AAPL",
        "Tesla (테슬라)": "TSLA",
        "NVIDIA (엔비디아)": "NVDA",
        "Microsoft (마이크로소프트)": "MSFT",
    },
}
