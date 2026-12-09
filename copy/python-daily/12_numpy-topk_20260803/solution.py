"""No.12 — 후보 필터링 + Top-K 추출 (numpy 인덱싱)

추천 retrieval 단계 그 자체:
  수백만 후보 → 조건 미달 제거(필터) → 상위 K개(랭킹)

순서 제안:
  1) mask = scores >= min_score  로 item_ids / scores 둘 다 거르기
  2) 걸러낸 점수로 내림차순 순서(인덱스) 얻기  ← np.argsort
  3) 그 순서를 ID에 적용하고 [:k]

제약: for 루프 · 컴프리헨션 · 파이썬 sorted 금지. numpy 연산만.
다 풀면 "코멘트해줘" 라고 말씀해 주시면 리뷰해 드립니다.
"""

import numpy as np


def top_k_items(
    item_ids: np.ndarray,
    scores: np.ndarray,
    k: int,
    min_score: float,
) -> np.ndarray:

    mask = scores >= min_score
    cand_items = item_ids[mask]
    cand_scores = scores[mask]
    order = np.argsort(-cand_scores)
    return cand_items[order][:k]

    # mask = scores >= min_score
    # sorted_items = item_ids[mask][np.argsort(-scores[mask])]
    # return sorted_items[:k]


# --- 직접 확인해볼 수 있는 테스트 (실행: uv run python solution.py) ---
if __name__ == "__main__":
    item_ids = np.array(["A", "B", "C", "D", "E"])
    scores = np.array([0.9, 0.3, 0.7, 0.95, 0.5])

    print(top_k_items(item_ids, scores, k=2, min_score=0.5))
    # ['D' 'A']

    print(top_k_items(item_ids, scores, k=10, min_score=0.5))
    # ['D' 'A' 'C' 'E']      ← k보다 적으면 있는 만큼

    print(top_k_items(item_ids, scores, k=2, min_score=0.99))
    # []                      ← 조건을 넘는 게 없으면 빈 배열
