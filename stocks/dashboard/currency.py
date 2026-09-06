"""전체 자산 기준 환노출(통화 노출) 집계 및 목표 대비 조정액 계산.

연금계좌 하나만 보면 해외자산 100%라도, 원화 급여·예금·부동산까지 합친
전체 자산에서의 환노출 비율은 전혀 다르다. 리스크 관리의 단위는 계좌가
아니라 전체 자산이므로 여기서는 계좌를 가로질러 통화 노출만 집계한다.

환노출로 보는 기준:
  - 원화 자산            → 노출 없음
  - 외화 자산 + 환헤지    → 노출 없음 (가격은 해외자산, 환위험은 제거)
  - 외화 자산 + 환노출    → 전액 노출
KRX 금현물처럼 원화로 거래되더라도 국제가격×환율에 연동되면 외화 자산으로 본다.
"""
import pandas as pd

CURRENCIES = ["원화", "USD", "JPY", "EUR", "기타외화"]
ACCOUNT_TYPES = ["연금", "퇴직연금", "ISA", "일반계좌", "예적금", "부동산·기타"]

# 올웨더 자산군 → (통화, 환헤지 여부). 대시보드 ⑤페이지 구성과 대응한다.
AW_CURRENCY = {
    "미국주식": ("USD", False),
    "미국 장기채": ("USD", True),   # (H) 환헤지형
    "미국 중기채": ("USD", False),
    "금": ("USD", False),           # KRX 금현물도 국제가격×환율 연동 → 환노출
}

COLUMNS = ["항목", "계좌", "평가액(원)", "통화", "환헤지"]


def empty_rows(n=3):
    """빈 입력 행"""
    return [
        {"항목": "", "계좌": "예적금", "평가액(원)": 0, "통화": "원화", "환헤지": False}
        for _ in range(n)
    ]


def seed_rows(aw_holdings=None, aw_prices=None):
    """올웨더 보유분을 시드로 깔고 원화 자산 입력칸을 덧붙인다."""
    rows = []
    for asset, (ccy, hedged) in AW_CURRENCY.items():
        qty = (aw_holdings or {}).get(asset, 0) or 0
        price = (aw_prices or {}).get(asset) or 0
        rows.append({
            "항목": f"올웨더 · {asset}",
            "계좌": "연금",
            "평가액(원)": int(qty * price),
            "통화": ccy,
            "환헤지": hedged,
        })
    rows += [
        {"항목": "예금·현금", "계좌": "예적금", "평가액(원)": 0, "통화": "원화", "환헤지": False},
        {"항목": "국내주식", "계좌": "일반계좌", "평가액(원)": 0, "통화": "원화", "환헤지": False},
        {"항목": "전세보증금·부동산", "계좌": "부동산·기타", "평가액(원)": 0, "통화": "원화", "환헤지": False},
    ]
    return rows


def _exposed(row):
    """이 행이 환노출인가 — 외화 자산이면서 헤지하지 않은 경우"""
    return row["통화"] != "원화" and not row["환헤지"]


def compute_exposure(df):
    """전체 자산의 통화 노출 집계.

    반환 dict: total(총자산), exposed(환노출액), ratio(환노출 비율 %),
               by_bucket(노출 구분별), by_account(계좌×노출구분), by_currency(통화별 노출)
    """
    if df.empty:
        return {}
    d = df.copy()
    d["평가액(원)"] = pd.to_numeric(d["평가액(원)"], errors="coerce").fillna(0)
    d = d[d["평가액(원)"] > 0]
    if d.empty:
        return {}

    d["환노출"] = d.apply(_exposed, axis=1)
    d["구분"] = d.apply(
        lambda r: "환노출" if r["환노출"]
        else ("환헤지(외화자산)" if r["통화"] != "원화" else "원화자산"),
        axis=1,
    )

    total = float(d["평가액(원)"].sum())
    exposed = float(d.loc[d["환노출"], "평가액(원)"].sum())

    return {
        "total": total,
        "exposed": exposed,
        "ratio": exposed / total * 100 if total else 0.0,
        "rows": d,
        "by_bucket": d.groupby("구분", as_index=False)["평가액(원)"].sum(),
        "by_account": d.groupby(["계좌", "구분"], as_index=False)["평가액(원)"].sum(),
        "by_currency": (
            d[d["환노출"]].groupby("통화", as_index=False)["평가액(원)"].sum()
        ),
    }


def rebalance_actions(total, exposed, low, high):
    """목표 환노출 범위(low~high %) 대비 필요한 조정액.

    두 가지 경로를 함께 제시한다.
      switch : 총자산을 유지한 채 통화만 갈아타는 금액
      add    : 매매 없이 신규 자금을 한쪽에 넣어 맞추는 금액
    """
    if not total:
        return {}
    ratio = exposed / total * 100
    if low <= ratio <= high:
        return {"status": "적정", "ratio": ratio}

    if ratio > high:
        target = high / 100
        return {
            "status": "초과",
            "ratio": ratio,
            "gap": ratio - high,
            # 환노출 자산 → 원화 자산으로 전환
            "switch": exposed - target * total,
            # 원화 자산을 신규 납입해서 희석
            "add": (exposed / target - total) if target else None,
            "add_label": "원화 자산 추가 납입",
            "switch_label": "환노출 자산 → 원화 자산 전환",
        }

    target = low / 100
    return {
        "status": "미달",
        "ratio": ratio,
        "gap": low - ratio,
        "switch": target * total - exposed,
        "add": ((target * total - exposed) / (1 - target)) if target < 1 else None,
        "add_label": "환노출 자산 추가 납입",
        "switch_label": "원화 자산 → 환노출 자산 전환",
    }
