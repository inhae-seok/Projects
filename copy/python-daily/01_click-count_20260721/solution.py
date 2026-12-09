"""Day 1 — 사용자 클릭 로그 집계

problem.md 를 읽고 아래 함수 본문을 직접 채워보세요.
다 풀면 "풀었어" 또는 "코멘트해줘" 라고 말씀해 주시면 리뷰해 드립니다.
"""


def count_clicks(clicks: list[str]) -> dict[str, int]:
    res = {}
    for x in sorted(set(clicks)):
        res[x] = clicks.count(x)
    return res


# --- 직접 확인해볼 수 있는 테스트 (실행: uv run python solution.py) ---
if __name__ == "__main__":
    print(count_clicks(["A", "B", "A", "C", "B", "A"]))  # {"A": 3, "B": 2, "C": 1}
    print(count_clicks([]))  # {}
    print(count_clicks(["item10"]))  # {"item10": 1}
