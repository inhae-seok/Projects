"""No.07 — 카테고리별 매출 합산 (복습: 누적 패턴 A)

먼저 concepts/dict-accumulation.md 변형 B를 읽고,
누적 패턴 4단계 뼈대를 떠올리며 채워보세요.
다 풀면 "코멘트해줘" 라고 말씀해 주시면 리뷰해 드립니다.
"""


def sum_by_category(records: list[tuple[str, int]]) -> dict[str, int]:
    # result = {}
    # for product, price in records:
    #     result[product] = result.get(product, 0) + price

    # return result

    from collections import defaultdict

    result = defaultdict(int)
    for category, price in records:
        result[category] += price
    return dict(result)


# --- 직접 확인해볼 수 있는 테스트 (실행: uv run python solution.py) ---
if __name__ == "__main__":
    print(sum_by_category([("과일", 1000), ("정육", 3000), ("과일", 500)]))
    # {"과일": 1500, "정육": 3000}
    print(sum_by_category([]))  # {}
    print(sum_by_category([("유제품", 2000)]))  # {"유제품": 2000}
