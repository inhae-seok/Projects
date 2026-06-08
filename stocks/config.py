STOCK_INDEX = {
    "KOSPI": "^KS11",
    "KOSDAQ": "^KQ11",
    "NASDAQ": "IXIC",
    "S&P 500": "US500",
    "달러": "USD/KRW",
    "유로": "EUR/KRW",
    "엔화": "JPY/KRW",
    "금": "GC=F",
    "은": "SI=F",
    "Bitcoin": "BTC/USD",
    "Ethereum": "ETH/USD",
}

STOCK_INDEX_GROUPS = {
    "KOR": ["KOSPI", "KOSDAQ"],
    "USA": ["NASDAQ", "S&P 500"],
    "CURRENCY": ["달러", "유로", "엔화"],
    "METAL": ["금", "은"],
    "CRYPTO": ["Bitcoin", "Ethereum"],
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
