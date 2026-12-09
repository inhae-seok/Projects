"""No.02 — 인기 상품 Top-N

problem.md 를 읽고 아래 함수 본문을 직접 채워보세요.
다 풀면 "코멘트해줘" 라고 말씀해 주시면 리뷰해 드립니다.
"""


def top_n_items(clicks: list[str], n: int) -> list[tuple[str, int]]:
    from collections import Counter

    res = dict(Counter(clicks))
    res = sorted(res.items(), key=lambda kv: (-kv[1], kv[0]))
    return res[:n]


# --- 직접 확인해볼 수 있는 테스트 (실행: uv run python solution.py) ---
if __name__ == "__main__":
    print(top_n_items(["A", "B", "A", "C", "B", "A"], 2))  # [("A", 3), ("B", 2)]
    print(top_n_items(["A", "B", "A", "C", "B", "A"], 5))  # [("A", 3), ("B", 2), ("C", 1)]
    print(top_n_items([], 3))  # []
    print(top_n_items(["B", "A", "C"], 3))  # [("A", 1), ("B", 1), ("C", 1)]
