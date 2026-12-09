"""No.05 — 상품·점수 짝짓기

problem.md 를 읽고 아래 함수 본문을 직접 채워보세요.
가능하면 zip + 딕셔너리 컴프리헨션 한 줄로 도전해보세요.
다 풀면 "코멘트해줘" 라고 말씀해 주시면 리뷰해 드립니다.
"""


def build_score_map(item_ids: list[str], scores: list[float]) -> dict[str, float]:
    # result = {}
    # for item_id, score in zip(item_ids, scores):
    #     result[item_id] = score

    # return result

    # {item_id: score for item_id, score in zip(item_ids, scores)}

    return dict(zip(item_ids, scores))


# --- 직접 확인해볼 수 있는 테스트 (실행: uv run python solution.py) ---
if __name__ == "__main__":
    print(build_score_map(["A", "B", "C"], [0.9, 0.3, 0.75]))
    # {"A": 0.9, "B": 0.3, "C": 0.75}
    print(build_score_map([], []))  # {}
    print(build_score_map(["X"], [0.5]))  # {"X": 0.5}
