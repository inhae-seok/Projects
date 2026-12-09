# No.14 — 유저 여러 명 × 상품 전체, 한 번에 Top-K 추천

**난이도**: ⭐⭐⭐
**주제**: `keepdims` · `.T` · 2차원 `argsort(axis=1)` · fancy indexing
**소요 예상**: 30~40분
**앞 문제 연결**: No.13(코사인) × No.12(top-k) 결합 — **배치 추천 파이프라인 한 벌**

> 먼저 읽기: `concepts/cosine-vs-dot.md` — 왜 정규화를 미리 하는지

---

## 문제

유저 여러 명과 상품 전체의 임베딩을 받아, **유저별 추천 상품 id 목록**을 반환하는 `recommend_topk`를 완성하세요.

No.13은 유저 **1명**이었습니다. 이번엔 **m명 전체를 한 번에** 계산합니다 — 매일 밤 배치가 하는 일이 정확히 이겁니다.

## 입력

- `user_ids` (list[str]): 유저 id, m개
- `user_embs` (np.ndarray): shape `(m, d)` — 한 **행**이 유저 하나
- `item_ids` (list[str]): 상품 id, n개
- `item_embs` (np.ndarray): shape `(n, d)` — 한 **행**이 상품 하나
- `k` (int): 유저당 추천 개수

## 출력

- `dict[str, list[str]]`: `{유저id: [상품id, ...]}` — 코사인 유사도 **내림차순**, 최대 k개

## 예시

```python
user_ids  = ["u1", "u2"]
user_embs = np.array([[1.0, 0.0],
                      [0.0, 1.0]])

item_ids  = ["A", "B", "C", "D"]
item_embs = np.array([[2.0, 0.0],    # u1과 같은 방향 (크기만 2배)
                      [0.0, 1.0],    # u2와 같은 방향
                      [1.0, 1.0],    # 둘 다에게 45도
                      [-1.0, 0.5]])  # u1과 거의 정반대

recommend_topk(user_ids, user_embs, item_ids, item_embs, 2)
# → {'u1': ['A', 'C'], 'u2': ['B', 'C']}
```

중간에 나오는 **유사도 행렬**은 이렇게 생겼습니다 (shape `(2, 4)` — 유저 2명 × 상품 4개):

```
        A       B       C       D
u1  [ 1.0    0.0    0.707  -0.894 ]
u2  [ 0.0    1.0    0.707   0.447 ]
```

각 **행**에서 큰 것부터 k개를 고르면 답입니다.

```python
recommend_topk(user_ids, user_embs, item_ids, item_embs, 10)
# → {'u1': ['A', 'C', 'B', 'D'], 'u2': ['B', 'C', 'D', 'A']}
#   ← k가 상품 수보다 크면 있는 만큼만
```

## 제약

1. **유사도 계산에 `for` 루프 금지.** 유저 m명 × 상품 n개를 **행렬 연산 한 번**으로. (마지막에 dict를 만드는 루프 1개는 허용)
2. 입력 배열 `user_embs`·`item_embs`를 **바꾸지 않는다** (원본 보존).
3. 유사도는 **코사인** — 크기가 아니라 방향.

---

## 힌트

### 진행 순서 (4단계)

```
1) 정규화   user_embs, item_embs 를 각각 행 단위로 크기 1로   → keepdims 필요
2) 유사도   정규화했으니 내적만 하면 코사인                     → (m,d) @ (d,n) = (m,n)
3) 순서     각 행에서 큰 것부터 k개의 '인덱스'                  → argsort(axis=1)
4) 이름     인덱스 → 상품 id                                   → fancy indexing
```

### 새 도구 3개

**① `keepdims=True` — 축을 없애지 말고 1로 남기기**

```python
np.linalg.norm(item_embs, axis=1).shape                  # (4,)
np.linalg.norm(item_embs, axis=1, keepdims=True).shape   # (4, 1)
```

행렬을 행 단위로 나누려면 `(4,1)`이 필요합니다. `(4,)`로 나누면 어떻게 되는지 **직접 해보세요** — 이번 문제에서 가장 많이 막히는 지점입니다. (`.shape`을 찍어보면 왜 그런지 보입니다)

**② `.T` — 전치. `@`의 안쪽 축을 맞물리게**

```python
item_embs.shape      # (4, 2)
item_embs.T.shape    # (2, 4)

user_embs @ item_embs.T    # (2,2) @ (2,4) → (2,4)
```

**`@`를 쓸 때는 shape을 소리내어 읽으세요**: "(2,**2**) @ (**2**,4) → 안쪽 2가 사라지고 (2,4)".

**③ 2차원 `argsort` + fancy indexing**

```python
scores.shape                      # (2, 4)
np.argsort(scores, axis=1).shape  # (2, 4)   ← 행마다 따로 정렬된 '인덱스'
```

No.12에서 배운 두 가지가 그대로 옵니다 — `argsort`는 **값이 아니라 인덱스**를 주고, **오름차순**입니다. 내림차순으로 만드는 방법도 그때 쓴 그대로예요.

인덱스를 상품 id로 바꾸는 건 **배열로 한 번에** 됩니다. 단, `item_ids`는 파이썬 list라 그대로는 안 되고 한 단계가 필요합니다.

```python
ids = np.array(["A", "B", "C", "D"])
ids[[2, 0]]           # array(['C', 'A'])      ← 인덱스 배열로 통째 조회
ids[[2, 0]].tolist()  # ['C', 'A']             ← 출력은 파이썬 list로
```

### 막히면

- **한 단계씩 `.shape`을 찍으며** 진행하세요. 4단계 각각에서 기대하는 shape: `(m,d)` → `(m,n)` → `(m,k)` → dict
- 정규화 두 줄이 똑같은 모양이라, **한 줄 먼저 완성하고 복사**하는 게 빠릅니다
- 3단계까지 되면 `(m,k)` 인덱스 행렬이 나옵니다. 예시 기준 `[[0, 2], [1, 2]]` 가 맞는지 확인하고 4단계로

> 코멘트에서 공개할 것: ① `keepdims` 없이 나눴을 때 **조용히 틀리는 조건**(에러가 안 나는 경우가 있습니다) ② `argsort` 대신 `argpartition`을 쓰는 기준과 실측 속도차 ③ 이 `(m,n)` 행렬을 실제로는 왜 못 만드는지, 그래서 pgvector·FAISS가 뭘 하는지 ④ 배치 추천 DAG의 실제 코드 구조와 이 4줄의 대응.
