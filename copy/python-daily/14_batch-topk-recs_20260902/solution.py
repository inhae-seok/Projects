"""No.14 — 유저 여러 명 × 상품 전체, 한 번에 Top-K 추천

No.13(코사인) × No.12(top-k) 결합. 배치 추천 파이프라인 한 벌입니다.

  1) 정규화   행 단위로 크기 1로        → np.linalg.norm(..., axis=1, keepdims=True)
  2) 유사도   정규화했으니 내적 = 코사인 → (m,d) @ (d,n) = (m,n)   ← .T 필요
  3) 순서     각 행에서 큰 것부터 k개    → argsort(axis=1)  (오름차순인 것 주의)
  4) 이름     인덱스 → 상품 id          → np.array(item_ids)[인덱스].tolist()

한 단계씩 print(x.shape) 을 찍으며 진행하세요.
기대 shape: (m,d) → (m,n) → (m,k) → dict

다 풀면 "코멘트해줘" 라고 말씀해 주시면 리뷰해 드립니다.
"""

import numpy as np


def recommend_topk(
    user_ids: list[str],
    user_embs: np.ndarray,
    item_ids: list[str],
    item_embs: np.ndarray,
    k: int,
) -> dict[str, list[str]]:

    # user_norms = np.linalg.norm(user_embs, axis=1, keepdims=True)
    # item_norms = np.linalg.norm(item_embs, axis=1, keepdims=True)

    # cosine_sim = user_embs @ item_embs.T / user_norms / item_norms.T

    # item_orders = cosine_sim.argsort(axis=1)

    # item_arrays = np.array(item_ids)
    # result = defaultdict(list)
    # for i, user in enumerate(user_ids):
    #     top_k_index = item_orders[i][::-1][:k]
    #     result[user] = item_arrays[top_k_index]

    # return dict(result)

    user_norm = user_embs / np.linalg.norm(user_embs, axis=1, keepdims=True)
    item_norm = item_embs / np.linalg.norm(item_embs, axis=1, keepdims=True)

    score = user_norm @ item_norm.T

    orders = np.argsort(-score, axis=1)[:, :k]
    top_ids = np.array(item_ids)[orders].tolist()

    return dict(zip(user_ids, top_ids))


# --- 직접 확인해볼 수 있는 테스트 (실행: uv run python solution.py) ---
if __name__ == "__main__":
    user_ids = ["u1", "u2"]
    user_embs = np.array(
        [
            [1.0, 0.0],
            [0.0, 1.0],
        ]
    )

    item_ids = ["A", "B", "C", "D"]
    item_embs = np.array(
        [
            [2.0, 0.0],  # u1과 같은 방향 (크기만 2배)
            [0.0, 1.0],  # u2와 같은 방향
            [1.0, 1.0],  # 둘 다에게 45도
            [-1.0, 0.5],  # u1과 거의 정반대
        ]
    )

    print(recommend_topk(user_ids, user_embs, item_ids, item_embs, 2))
    # {'u1': ['A', 'C'], 'u2': ['B', 'C']}

    print(recommend_topk(user_ids, user_embs, item_ids, item_embs, 10))
    # {'u1': ['A', 'C', 'B', 'D'], 'u2': ['B', 'C', 'D', 'A']}
    #   ← k가 상품 수보다 크면 있는 만큼만

    # 원본이 바뀌지 않았는지 (제약 2)
    print(item_embs.tolist())
    # [[2.0, 0.0], [0.0, 1.0], [1.0, 1.0], [-1.0, 0.5]]
