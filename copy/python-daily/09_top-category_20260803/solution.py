"""No.09 — 최다 매출 카테고리 (복습 세트 마지막)

2단계로 생각하세요.
  (1) 카테고리별 매출 합산  ← No.07 그대로
  (2) 합산 결과에서 값이 가장 큰 '키' 꺼내기  ← 이번의 새 도구 max(d, key=...)

빈 입력이면 None. 정렬(sorted)은 쓰지 않고 풀어보세요.
다 풀면 "코멘트해줘" 라고 말씀해 주시면 리뷰해 드립니다.
"""

from collections import defaultdict


def top_category(records: list[tuple[str, int]]) -> str | None:
    if not records:
        return None

    totals = defaultdict(int)
    for category, amount in records:
        totals[category] += amount

    return max(totals, key=totals.get)
    # return sorted(totals.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]


# --- 직접 확인해볼 수 있는 테스트 (실행: uv run python solution.py) ---
if __name__ == "__main__":
    print(top_category([("과일", 1000), ("정육", 3000), ("과일", 500)]))  # 정육
    print(top_category([("과일", 1000), ("정육", 800), ("과일", 500)]))  # 과일
    print(top_category([]))  # None
    print(top_category([("과일", 3000), ("정육", 3000)]))  # 과일 (동점 → 먼저 등장)
