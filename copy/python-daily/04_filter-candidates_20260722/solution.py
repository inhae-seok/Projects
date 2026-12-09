"""No.04 — 추천 후보 필터링

같은 문제를 두 방법으로 풀어보세요 (이게 오늘의 핵심 학습).
다 풀면 "코멘트해줘" 라고 말씀해 주시면 리뷰해 드립니다.
"""


def filter_candidates_loop(items: list[tuple[str, float]], min_score: float) -> list[str]:
    """방법 1 — for문으로 (지금까지 하던 방식)"""
    result = []
    for item_id, score in items:
        if score >= min_score:
            result.append(item_id)
    return result


def filter_candidates(items: list[tuple[str, float]], min_score: float) -> list[str]:
    """방법 2 — 리스트 컴프리헨션으로 (한 줄)

    힌트: return [ ______ for item_id, score in items if ______ ]
    """
    return [item_id for item_id, score in items if score >= min_score]


# --- 직접 확인해볼 수 있는 테스트 (실행: uv run python solution.py) ---
if __name__ == "__main__":
    tests = [
        ([("A", 0.9), ("B", 0.3), ("C", 0.75)], 0.7),  # ["A", "C"]
        ([("A", 0.5), ("B", 0.5)], 0.5),  # ["A", "B"]
        ([], 0.7),  # []
        ([("A", 0.1)], 0.9),  # []
    ]
    for items, min_score in tests:
        print("loop:", filter_candidates_loop(items, min_score), "| comp:", filter_candidates(items, min_score))
