"""No.10 — 추천 점수 정규화 (numpy 입문)

핵심: for 루프 없이 배열 연산만으로 푼다.

  정규화 값 = (원래값 - 최솟값) / (최댓값 - 최솟값)

순서 제안:
  1) np.array 로 변환 (dtype=float)
  2) 빈 배열 / 전부 같은 값 → 가드 절로 먼저 처리 (No.09 패턴)
  3) 공식 한 줄

다 풀면 "코멘트해줘" 라고 말씀해 주시면 리뷰해 드립니다.
"""

import numpy as np


def normalize_scores(scores: list[float]) -> np.ndarray:
    score_arr = np.array(scores, float)
    if score_arr.size == 0:
        return score_arr
    if score_arr.min() == score_arr.max():
        return score_arr - score_arr.min()
    return (score_arr - score_arr.min()) / (score_arr.max() - score_arr.min())


# --- 직접 확인해볼 수 있는 테스트 (실행: uv run python solution.py) ---
if __name__ == "__main__":
    print(normalize_scores([1, 3, 5]))  # [0.  0.5 1. ]
    print(normalize_scores([2.0, 8.0]))  # [0. 1.]
    print(normalize_scores([7, 7, 7]))  # [0. 0. 0.]
    print(normalize_scores([]))  # []
