"""No.13 — 유저·아이템 유사도 계산 (2차원 배열 · 행렬 곱)

코사인 유사도 = (내적) / (각 벡터 크기의 곱)
  → 크기가 아니라 '방향'만 본다. [1,0] 과 [2,0] 은 유사도가 똑같이 1.

순서 제안:
  1) 내적        → item_embs @ user_emb        (n,d) @ (d,) = (n,)
  2) 크기        → np.linalg.norm(..., axis=?)  ← 한 행이 상품 하나
  3) 나누기      → 배열 통째로 (브로드캐스팅)

막히면 print(x.shape) 부터. 이번 문제는 그 습관을 들이는 게 목적입니다.
다 풀면 "코멘트해줘" 라고 말씀해 주시면 리뷰해 드립니다.
"""

import numpy as np


def cosine_scores(user_emb: np.ndarray, item_embs: np.ndarray) -> np.ndarray:
    user_size = np.linalg.norm(user_emb)
    item_size = np.linalg.norm(item_embs, axis=1)
    return (item_embs @ user_emb) / user_size / item_size


# --- 직접 확인해볼 수 있는 테스트 (실행: uv run python solution.py) ---
if __name__ == "__main__":
    user_emb = np.array([1.0, 0.0])
    item_embs = np.array(
        [
            [1.0, 0.0],  # 같은 방향      → 1.0
            [0.0, 1.0],  # 직각          → 0.0
            [1.0, 1.0],  # 45도          → 0.7071...
            [2.0, 0.0],  # 같은 방향 2배  → 1.0 (크기는 무시)
        ]
    )

    result = cosine_scores(user_emb, item_embs)
    print(result)  # [1.  0.  0.70710678  1. ]
    print(result.shape)  # (4,)   ← (4, 1) 이면 제약 3번 위반
