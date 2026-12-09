"""No.06 — 추천 리스트에 순위 매기기

problem.md 를 읽고 아래 함수 본문을 직접 채워보세요.
가능하면 enumerate(item_ids, start=1) 을 활용해보세요.
다 풀면 "코멘트해줘" 라고 말씀해 주시면 리뷰해 드립니다.
"""


def add_ranks(item_ids: list[str]) -> list[tuple[int, str]]:
    return [(order + 1, item_id) for order, item_id in enumerate(item_ids)]


# --- 직접 확인해볼 수 있는 테스트 (실행: uv run python solution.py) ---
if __name__ == "__main__":
    print(add_ranks(["A", "C", "B"]))  # [(1, "A"), (2, "C"), (3, "B")]
    print(add_ranks([]))  # []
    print(add_ranks(["item42"]))  # [(1, "item42")]
