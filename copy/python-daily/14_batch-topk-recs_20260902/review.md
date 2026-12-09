# No.14 리뷰 (2차) — 유저 m명 × 상품 n개, 한 번에 Top-K

**결과**: 부분정답 △ — **값·순서·k 자르기·원본 보존 전부 통과.** 어긋난 건 **반환 타입 1건**(`.tolist()`).
**핵심 배울 점**: `argsort(x)[::-1]`과 `argsort(-x)`는 **동점일 때 순서가 반대**다. 값이 같아 보여도 같은 연산이 아니다.
**성장 포인트**: 1차에서 지적한 **4건을 전부 정확히** 고쳤습니다 — `item_orders[i]`로 행 꺼내기, `[::-1]` 축 문제, `[:k]` 추가, `np.array(item_ids)`를 **루프 밖에서** 생성. 특히 마지막은 따로 말하지 않아도 위치까지 맞추셨습니다.

## 제출 풀이

```python
user_norms = np.linalg.norm(user_embs, axis=1, keepdims=True)
item_norms = np.linalg.norm(item_embs, axis=1, keepdims=True)

cosine_sim = user_embs @ item_embs.T / user_norms / item_norms.T

item_orders = cosine_sim.argsort(axis=1)

item_arrays = np.array(item_ids)
result = defaultdict(list)
for i, user in enumerate(user_ids):
    top_k_index = item_orders[i][::-1][:k]
    result[user] = item_arrays[top_k_index]

return dict(result)
```

```
{'u1': array(['A', 'C'], dtype='<U1'), 'u2': array(['B', 'C'], dtype='<U1')}
{'u1': array(['A', 'C', 'B', 'D'], dtype='<U1'), 'u2': array(['B', 'C', 'D', 'A'], dtype='<U1')}
[[2.0, 0.0], [0.0, 1.0], [1.0, 1.0], [-1.0, 0.5]]
```

**상품 순서가 두 케이스 다 정확합니다.** 1차의 `[::-1]` 축 문제를 `item_orders[i]`로 **행을 먼저 꺼내서** 해결한 게 좋은 판단이에요 — 1차원이 되고 나면 `[::-1]`에 축을 붙일 필요가 없어지니까요.

## 검증

| 확인 | 결과 |
|---|---|
| 값·순서 (k=2, k=10) | ✅ |
| `k`가 상품 수보다 클 때 | ✅ 있는 만큼만 |
| `k=0` | ✅ 빈 배열 |
| 유저 1명 (1차 버그 재현 조건) | ✅ |
| 원본 배열 보존 (제약 2) | ✅ |
| 유사도 계산에 `for` 없음 (제약 1) | ✅ |
| **반환 타입** | ❌ `np.ndarray` — 스펙은 `list[str]` |

## 짚은 점

### ① `.tolist()` — 반환 타입 (유일한 스펙 위반)

```python
result["u1"]          # array(['A', 'C'], dtype='<U1')     ← ndarray
type(result["u1"])    # numpy.ndarray
```

타입 힌트가 `dict[str, list[str]]`인데 값은 `np.ndarray`입니다. **No.10에서 지적한 그 지점**이에요 (부분정답 △의 사유가 "dtype·반환타입 2건"이었습니다).

`.tolist()` 하나면 끝납니다. 문제는 "왜 이게 중요한가"인데, `dtype='<U1'`을 보세요 — **numpy 문자열 배열은 고정 폭**입니다. `<U1`은 "유니코드 1글자". 지금은 상품 id가 `"A"` 한 글자라 1이지만, 이 배열에 더 긴 문자열을 넣으면 **조용히 잘립니다**:

```python
arr = np.array(["A", "B"])        # dtype='<U1'
arr[0] = "APPLE"
arr[0]                             # 'A'      ← 잘렸다. 에러 없음
```

JSON 직렬화도 막힙니다 — `json.dumps`가 `np.ndarray`를 모릅니다. 추천 결과를 API 응답이나 파일로 내보내는 순간 `TypeError: Object of type ndarray is not JSON serializable`을 만나요.

> **경계에서는 파이썬 기본 타입으로 되돌린다.** numpy는 계산 안에서 쓰고, 함수 밖으로 나갈 때는 `.tolist()` / `int()` / `float()`. 이게 No.10부터 이어지는 규칙입니다.

### ② `argsort(x)[::-1]` vs `argsort(-x)` — 동점일 때 순서가 반대다

값이 전부 다르면 두 방식이 같습니다. **동점이 있으면 다릅니다.**

```python
sim = [[0.5, 0.9, 0.5, 0.9]]      # 0·2 동점, 1·3 동점

argsort(sim, kind="stable")            # [[0 2 1 3]]
  → [:, ::-1]                          # [[3 1 2 0]]   ← 동점 순서가 뒤집힘
argsort(-sim, kind="stable")           # [[1 3 0 2]]   ← 동점이 인덱스 오름차순 유지
```

제출본으로 실제 동점 데이터를 넣어보면:

```python
# A와 C가 완전히 같은 임베딩 (유사도 동점)
recommend_topk(["u1"], [[1.,0.]], ["A","B","C","D"], [[1,0],[0,1],[1,0],[0,1]], 2)
# → {'u1': ['C', 'A']}      ← A가 아니라 C가 1위
```

이번 문제 스펙에 동점 규칙이 없어서 **감점 사항은 아닙니다.** 하지만 실무에서는 이게 결정됩니다 — 보통 "동점이면 인덱스가 작은 것(먼저 등록된 상품)" 또는 "인기순" 같은 2차 기준을 둡니다. 그때 `[::-1]`은 **의도와 반대로** 동작해요.

그리고 **numpy 기본 정렬은 불안정(quicksort)**이라 동점 순서가 애초에 보장되지 않습니다 — No.12에서 짚은 지점이고, No.11의 파이썬 `sorted`(안정)와 대비되는 곳이죠. 동점 순서를 지켜야 하면 `kind="stable"`을 **명시**해야 합니다.

정리하면 **`argsort(-x, axis=1, kind="stable")` 쪽이 기본값으로 낫습니다** — 부호를 뒤집는 게 "큰 것부터"라는 의도를 직접 말하고, 동점 순서도 자연스러운 방향으로 남습니다.

### ③ `result = defaultdict(list)` — 다섯 번째

`result[user] = ...`, 직접 대입입니다. `dict(result)`로 되돌리는 것까지 포함해 **두 줄이 전부 불필요**합니다. `{}`로 시작하면 `from collections import defaultdict` import까지 사라져요 — 이 문제는 numpy만으로 끝납니다.

다섯 번 반복됐으니, 다음 문제에서는 `defaultdict`를 쓰기 전에 **한 번만 자문**해보세요:

> 이 다음 줄이 `d[k].append(...)` 인가, `d[k] = ...` 인가?

### ④ `item_arrays` — 배열 하나인데 복수형

`np.array(item_ids)`는 배열 **1개**입니다. No.13에서 `item_norms`(값 n개 → 복수)와 `user_norm`(스칼라 → 단수)을 구분한 그 기준으로 보면, 여기는 단수가 맞아요. `item_id_arr` 정도가 내용을 더 말합니다.

### ⑤ `[::-1][:k]` — 전체를 뒤집고 앞 k개

`(n,)` 전체를 뒤집은 뒤 k개만 씁니다. 상품 20만 개면 **20만 개를 뒤집어놓고 10개를 쓰는** 셈이죠. 실제로는 numpy의 `[::-1]`이 view라 복사가 일어나지 않아 비용이 거의 없습니다만, `argsort(-x)`를 쓰면 이 단계 자체가 없어집니다. (진짜 비용은 아래 ②에서 공개하는 `argsort` 그 자체입니다)

## 더 나은 방법

### A안 — 최소 수정 (지금 코드에서 3줄)

```python
item_orders = np.argsort(-cosine_sim, axis=1)[:, :k]     # 내림차순 + top-k 한 번에

result = {}
for user, order in zip(user_ids, item_orders):
    result[user] = item_id_arr[order].tolist()
return result
```

`enumerate`로 인덱스를 꺼내 `item_orders[i]`로 되찾는 대신 **`zip`으로 나란히 순회**하면 `i`가 사라집니다. No.05에서 배운 도구예요.

### B안 — 루프 없이 (1차 리뷰에서 예고한 것)

```python
def recommend_topk(user_ids, user_embs, item_ids, item_embs, k):
    user_normed = user_embs / np.linalg.norm(user_embs, axis=1, keepdims=True)
    item_normed = item_embs / np.linalg.norm(item_embs, axis=1, keepdims=True)

    scores = user_normed @ item_normed.T                      # (m, n)
    order = np.argsort(-scores, axis=1)[:, :k]                # (m, k)
    top_ids = np.array(item_ids)[order]                       # (m, k)  ← 2차원 통째 조회

    return dict(zip(user_ids, top_ids.tolist()))
```

핵심은 `np.array(item_ids)[order]`입니다 — **인덱스가 2차원이면 결과도 2차원**입니다.

```python
arr = np.array(["A","B","C","D"])
arr[np.array([[0,2],[1,2]])]      # [['A','C'], ['B','C']]   shape (2,2)
```

그리고 `.tolist()`는 2차원 배열에 쓰면 **중첩 리스트**를 줍니다 → `zip(user_ids, ...)` → `dict`. 루프가 사라집니다.

> 다만 **B안이 항상 낫진 않습니다.** 유저별로 필터(이미 산 상품 제외 등)를 걸어야 하면 루프가 필요하고, 그때는 A안이 더 자연스럽습니다. "루프를 없애는 것"이 목적이 아니라, **numpy가 대신 해줄 수 있는 일은 넘기는 것**이 목적이에요.

## 약속했던 공개 ②③④

### ② `argsort` vs `argpartition` — 실측 9.4배

**`argsort`는 n개를 전부 정렬합니다.** 우리는 상위 k개만 필요한데 말이죠. `argpartition`은 "k번째 경계만 맞추고 나머지는 대충" 두는 연산(quickselect)이라 훨씬 쌉니다.

```python
part = np.argpartition(-s, k, axis=1)[:, :k]           # 상위 k개 — 순서는 보장 안 됨
rows = np.arange(s.shape[0])[:, None]
top = part[rows, np.argsort(-s[rows, part], axis=1)]   # k개만 정렬
```

실측 (유저 1,000명 × 상품 200,000개, k=10, 결과 완전히 동일):

```
argsort     : 11,217.2 ms
argpartition:  1,187.4 ms      ← 9.4배
```

**언제 쓰나**: `n`이 크고 `k`가 작을 때(`k << n`). 추천이 정확히 그 모양입니다 — 후보 수십만 개 중 10~50개.
**언제 안 쓰나**: 전체 순위가 필요하거나 `n`이 작을 때. 코드가 3줄로 늘고 인덱싱이 까다로워지니, **`k << n`이 아니면 `argsort`가 낫습니다.**

No.12에서 이미 만난 도구인데, 그때는 1차원이었죠. 2차원에서는 위처럼 `rows`를 만들어 **행마다 다른 열을 뽑는** 인덱싱이 필요합니다.

### ③ `(m, n)` 행렬을 실제로는 만들 수 없다

```
(1,000 × 200,000)      float32 = 0.7 GB      ← 이번 벤치마크. 이건 가능
(1,000,000 × 100,000)  float32 = 372.5 GB    ← 실제 규모. 불가능
```

유저 100만 × 상품 10만이면 유사도 행렬만 **372GB**입니다. 그래서 실무에서는 세 갈래로 갑니다:

| 방법 | 하는 일 | 쓰는 곳 |
|---|---|---|
| **유저 배치 분할** | 유저를 1만 명씩 잘라 `(10,000 × n)`씩 처리 | 배치 추천 (매일 밤) |
| **ANN 인덱스** | 전체 계산 없이 근사로 상위 k개만 검색 | pgvector `ivfflat`/`hnsw`, FAISS |
| **후보 축소** | 카테고리·재고·진열 조건으로 n을 먼저 줄임 | Retrieval 앞단 필터 |

Two-Tower 임베딩을 **pgvector에 적재하는 이유**가 정확히 이겁니다. 그리고 `ivfflat` 인덱스 빌드가 메모리를 많이 먹어 `maintenance_work_mem`이 문제가 되는 것도 같은 뿌리예요 — 100만 벡터를 클러스터링해야 하니까요.

**근사(ANN)라는 점도 중요합니다.** 정확한 top-k가 아니라 "거의 맞는" top-k입니다. 정확도를 조금 내주고 속도를 얻는 거래죠. 오프라인 평가에서 Recall이 100%가 안 나오는 이유 중 하나가 이겁니다.

### ④ 배치 추천 DAG와 이 4줄의 대응

```
                                    이번 코드
① 임베딩 로드   BQ/S3에서 (n,d) 읽기      user_embs, item_embs 인자
② 정규화        행 단위 L2                np.linalg.norm(..., keepdims=True)
③ 유사도+top-k  배치별 @ → argpartition   @ .T → argsort → [:, :k]
④ id 매핑       인덱스 → 상품번호          np.array(item_ids)[order]
⑤ 적재          BQ 파티션 / Redis          (이번 문제 범위 밖)
```

실제 DAG에서 ③이 **유저 배치 루프** 안에 들어갑니다(③의 메모리 문제 때문에). ⑤에서는 `bq-safety` Step 4의 **청크 업로드**가 필요하고요 — 300만 행을 한 번에 올리면 OOM이니까요.

즉 이번 문제는 **②③④를 메모리에 다 올라가는 크기로 축소한 버전**입니다. 실제 코드와 다른 건 규모 대응(배치 분할·청크 적재)이지, 계산 자체는 같습니다.

## 추천 시스템 연결점

**No.11 · 12 · 13 · 14를 붙이면 추천 파이프라인 한 벌**입니다.

```
임베딩 ─(13) 코사인─→ 점수 ─(12) 필터+top-k─→ 후보 ─(11) 순위 카드─→ 응답
                        └─(14) 유저 전체를 한 번에 ─────────────────┘
```

Phase 3(pandas·numpy)의 목표 지점에 도달했습니다. 남은 건 규모 대응(배치·ANN)과 PyTorch인데, 그건 Phase 4예요.

## 복습 체크리스트

- [ ] 함수 밖으로 나가는 값을 파이썬 기본 타입으로 되돌렸는가 (`.tolist()` / `int()` / `float()`)
- [ ] numpy 문자열 배열이 **고정 폭**이라 조용히 잘린다는 걸 아는가 (`dtype='<U1'`)
- [ ] `argsort(x)[::-1]`과 `argsort(-x)`가 **동점에서 반대**인 이유
- [ ] numpy 기본 정렬이 불안정하다는 것 / `kind="stable"`을 언제 쓰는가
- [ ] `defaultdict` 앞에서 "다음 줄이 `append`인가 대입인가"를 자문했는가
- [ ] 2차원 인덱스 배열로 조회하면 결과도 2차원이라는 것
- [ ] `argpartition`을 쓰는 조건 (`k << n`) 과 안 쓰는 조건
- [ ] `(m,n)` 유사도 행렬이 왜 실무에서 불가능한가 — 세 가지 대응책

---

<br>

# (아카이브) 1차 리뷰

# No.14 리뷰 — 유저 m명 × 상품 n개, 한 번에 Top-K

**결과**: 재도전 (1~2단계 **완벽** / 3~4단계 미완 — 버그 4건 + `return` 누락)
**핵심 배울 점**: `[::-1]`은 **0번 축(행)**을 뒤집는다. 행 안에서 뒤집으려면 `[:, ::-1]`. 그리고 이건 **에러가 안 난다**.
**성장 포인트**: 이번 문제에서 **가장 어려운 부분인 유사도 행렬을 정확히 만들었습니다.** `keepdims=True` 2개, `.T` 2개(`item_embs.T`와 `item_norms.T`)가 전부 제자리입니다. 특히 `item_norms.T`로 `(n,1)` → `(1,n)`을 만든 건 브로드캐스팅을 **축 단위로 이해했다**는 증거예요. 힌트에서 "가장 많이 막히는 지점"이라고 한 곳을 그냥 통과하셨습니다.

## 제출 풀이

```python
user_norms = np.linalg.norm(user_embs, axis=1, keepdims=True)
item_norms = np.linalg.norm(item_embs, axis=1, keepdims=True)

cosine_sim = user_embs @ item_embs.T / user_norms / item_norms.T      # ✅ 정답

item_orders = cosine_sim.argsort(axis=1)[::-1]                        # ← ①②

result = defaultdict(list)                                            # ← ⑥
for i, user in enumerate(user_ids):
    top_k_index = item_orders                                         # ← ③
    result[user] = item_ids[top_k_index]                              # ← ④
                                                                      # ← ⑤ return 없음
```

```
TypeError: only integer scalar arrays can be converted to a scalar index
```

## 잘한 부분 — 유사도 행렬 (1~2단계)

이 한 줄이 **완전히 맞습니다.** 실측으로 확인했습니다:

```
cosine_sim =
 [[ 1.      0.      0.7071 -0.8944]
  [ 0.      1.      0.7071  0.4472]]
정답과 일치: True
```

왜 맞는지 짚어둘 값어치가 있습니다. 세 가지가 동시에 맞아야 하거든요.

**(a) 연산자 우선순위** — `@`와 `/`는 파이썬에서 **우선순위가 같고 왼쪽부터** 계산됩니다.

```python
user_embs @ item_embs.T / user_norms / item_norms.T
# = ((user_embs @ item_embs.T) / user_norms) / item_norms.T     ← 의도한 대로
```

`@`가 먼저 묶여서 `(m,n)`이 나온 뒤 나눗셈이 붙습니다. 만약 `/`가 먼저 계산됐다면 완전히 다른 값이 나왔을 거예요.

**(b) 브로드캐스팅 축이 둘 다 맞음**

```
(m,n) / (m,1)  → 유저(행)마다 자기 norm으로       ✅
(m,n) / (1,n)  → 상품(열)마다 자기 norm으로       ✅
```

`item_norms`는 `(n,1)`이라 그대로 나누면 안 되고 `.T`로 `(1,n)`을 만들어야 하는데, 정확히 그렇게 하셨습니다.

**(c) 원본 보존** — 새 배열을 만들 뿐 `/=` 같은 제자리 연산을 안 썼습니다 (제약 2 ✅).

> 다만 **다른 순서도 있습니다.** 임베딩을 먼저 정규화해두면 나눗셈이 사라집니다 — `concepts/cosine-vs-dot.md` ⑥의 "오프라인에서 한 번" 이야기가 코드로는 이렇게 생겼어요.
> ```python
> u = user_embs / user_norms          # (m,d)
> i = item_embs / item_norms          # (n,d)
> cosine_sim = u @ i.T                # 나눗셈 없음
> ```
> 둘 다 정답입니다. 후자는 **`u`와 `i`를 저장해두고 재사용**할 수 있다는 게 다릅니다.

## 짚은 점

### ① `[::-1]` — 유저 순서를 뒤집었습니다 (가장 중요)

`[::-1]`은 **0번 축(행)**을 뒤집습니다. 행 **안에서** 뒤집으려면 축을 지정해야 해요.

```
argsort(axis=1)   = [[3 1 2 0]      ← u1의 오름차순 인덱스
                     [0 3 2 1]]     ← u2의 오름차순 인덱스

[::-1]     (제출) = [[0 3 2 1]      ← u2의 것이 u1 자리로 왔다
                     [3 1 2 0]]     ← 값은 그대로, 유저만 뒤바뀜

[:, ::-1]  (의도) = [[0 2 1 3]      ← u1의 내림차순
                     [1 2 3 0]]
```

**왜 에러가 안 나나** — `[::-1]` 결과의 shape이 `(2,4)`로 **원본과 똑같습니다.** 그래서 다음 줄로 그냥 흘러갑니다. No.11의 `for k, v in d:`, `scores` 섀도잉과 **같은 계열**이에요: *문법 통과, 의미 붕괴.*

더 고약한 건 이겁니다:

```python
one_user = np.array([[3, 1, 2, 0]])
one_user[::-1]      # [[3 1 2 0]]     ← 행이 1개면 아무 일도 안 일어난다
```

**유저 1명으로 테스트하면 이 버그는 절대 안 잡힙니다.** 그리고 유저가 많아지면 "왜 u1한테 u2 추천이 가지?"라는 증상으로 며칠 뒤에 나타나죠.

> 습관: **numpy에서 슬라이싱할 때 "몇 번 축?"을 매번 정한다.** 2차원인데 `[...]`에 콤마가 없으면 그건 항상 0번 축입니다.

내림차순은 두 가지 다 됩니다 — 실측으로 결과 동일:
```python
np.argsort(-cosine_sim, axis=1)      # 부호 뒤집기 (No.12에서 쓴 방식)
cosine_sim.argsort(axis=1)[:, ::-1]  # 정렬 후 뒤집기
```

### ② `[:k]`가 없습니다

전체 n개 인덱스가 그대로 있습니다. `(m,n)` → `(m,k)`로 잘라야 해요. **어느 축에 붙일지**가 ①과 같은 질문입니다 — `[:, :k]`.

여기서 No.11 ②가 다시 나옵니다: **자르고 나서 id로 바꾸기.** 100만 상품 중 10개를 뽑는데 100만 개를 전부 문자열로 변환하면 낭비니까요.

### ③ `top_k_index = item_orders` — `i`를 안 썼습니다

`enumerate`로 `i`를 꺼내놓고 쓰지 않아, **행렬 전체**가 들어갔습니다. 유저별 행을 꺼내야 해요.

```python
item_orders[i]      # i번 유저의 인덱스 행 → (k,)
```

그리고 이름이 `top_k_index`(단수)인데 담긴 건 `(m,n)` 행렬입니다. **이름과 실제 shape이 어긋나면 그게 곧 버그 신호**예요 — No.13에서 짚은 `user_norm`/`item_norms` 단복수 이야기와 같습니다.

### ④ `item_ids[top_k_index]` — 파이썬 list는 fancy indexing이 안 됩니다

```python
item_ids = ["A","B","C","D"]
item_ids[np.array([0,2])]        # TypeError ← 지금 이것
np.array(item_ids)[np.array([0,2])]           # array(['A','C'])
np.array(item_ids)[np.array([0,2])].tolist()  # ['A', 'C']   ← 출력 타입까지
```

힌트에 적어둔 "한 단계"가 `np.array(...)`입니다. 그리고 **반환 타입이 `list[str]`**이니 `.tolist()`까지 필요해요 — No.10에서 지적했던 반환 타입 이야기가 여기서 다시 나옵니다.

`np.array(item_ids)`는 **루프 밖에서 한 번만** 만드세요. 안에서 만들면 유저 수만큼 반복됩니다.

### ⑤ `return`이 없습니다

함수가 `None`을 반환합니다. `result[user] = ...`까지 채운 뒤 마지막 줄에 `return result`.

### ⑥ `result = defaultdict(list)` — 네 번째

`result[user] = ...`는 **직접 대입**입니다. No.11에서 세 번 짚었던 그 자리예요.

> `defaultdict`는 `d[k].append(...)` / `d[k] += ...`처럼 **키 유무를 모른 채 값에 접근**할 때만. 대입만 하면 `{}`.

이번엔 `from collections import defaultdict` import까지 딸려 있는데, `{}`로 바꾸면 **그 import도 사라집니다.** 이 문제는 numpy만으로 끝나요.

## 남은 4줄 — 진행 순서 (코드는 직접)

1~2단계가 완성됐으니 **`(m,n)` 유사도 행렬**이라는 좋은 중간 지점에 있습니다. 여기서 네 걸음:

| 단계 | 지금 | 방향 |
|---|---|---|
| 내림차순 | `[::-1]` (행을 뒤집음) | 축을 지정 — `[:, ::-1]` 또는 `argsort(-sim, axis=1)` |
| top-k | 없음 | `[:, :k]` → shape이 `(m,k)`가 되는지 확인 |
| 행 꺼내기 | `item_orders` | `item_orders[i]` |
| id 변환 | `item_ids[...]` | `np.array(item_ids)`를 **루프 밖에서** 만들고 `[...].tolist()` |

중간 점검용으로, 3단계까지 끝나면 이 값이 나와야 합니다:

```python
print(item_orders)      # [[0 2], [1 2]]      ← 예시 기준 (m=2, k=2)
print(item_orders.shape)  # (2, 2)
```

여기까지 맞으면 4단계는 한 줄입니다.

> 그리고 다 되고 나면 한 가지 더 시도해보세요 — **`for` 루프 없이도** 됩니다. numpy 배열은 2차원 인덱스 배열로 한 번에 조회할 수 있어요.
> ```python
> arr = np.array(["A","B","C","D"])
> arr[np.array([[0,2],[1,2]])]     # [['A','C'], ['B','C']]   shape (2,2)
> ```
> 그러면 `zip(user_ids, ...)` 하나로 dict가 만들어집니다.

## 추천 시스템 연결점

이번 버그 ①이 실무에서 **가장 찾기 어려운 종류**입니다. 정리하면:

| 버그 | 어떻게 드러나나 |
|---|---|
| ④ list fancy indexing | **즉시 TypeError** — 좋은 실패. 바로 고칠 수 있다 |
| ⑤ return 없음 | 즉시 `None` — 바로 보인다 |
| ① `[::-1]` | **에러 없음.** 유저 1명 테스트로는 재현조차 안 됨 |

①처럼 **"결과가 나오는데 유저별로 뒤바뀐"** 버그는 배치가 매일 정상 종료되고, 추천도 그럴듯하게 채워지고, 다만 클릭률이 조금씩 낮습니다. 며칠~몇 주 뒤 지표로 발견돼요.

`bq-safety`의 "조용히 틀리는 함정" 절, 발송 퍼널을 단계별 건수로 찍어보는 절차가 전부 이 대응입니다 — **중간 산출물의 shape과 샘플을 눈으로 본다.** 이번 문제에서 `.shape`을 단계마다 찍으라고 한 이유예요.

## 약속했던 공개 — ① `keepdims` 없이 나누면 (미리 공개)

이건 **맞히신 부분**이라 지금 공개합니다. 나머지 ②③④는 통과 후에.

```python
item_embs.shape                                    # (4, 2)
np.linalg.norm(item_embs, axis=1).shape            # (4,)
item_embs / np.linalg.norm(item_embs, axis=1)
# ValueError: operands could not be broadcast together with shapes (4,2) (4,)
```

`(4,)`는 브로드캐스팅에서 **`(1,4)`로 해석**됩니다. `(4,2)`와 맞물리려면 마지막 축이 2여야 하는데 4라서 터지죠.

**그런데 여기가 함정입니다** — `n == d`이면 **에러가 안 납니다.**

```
(3,3) / (3,)  →  (1,3)으로 해석되어 조용히 맞물림 → 열 방향으로 나눠짐 (틀린 축!)
```

임베딩 차원이 3이고 상품이 3개인 테스트 데이터를 쓰면 통과하고, 실제 데이터(상품 100만 × 128차원)에서 터집니다. 아니, 터지기만 하면 다행이고 — **차원과 개수가 우연히 같은 중간 배열**에서는 조용히 틀립니다.

그래서 `keepdims=True`는 "에러를 피하는 요령"이 아니라 **"어느 축으로 나눌지를 명시하는 것"**입니다. 이번에 정확히 그렇게 쓰셨어요.

## 복습 체크리스트

- [ ] 2차원 배열의 `[::-1]`이 무엇을 뒤집는지 — 행 안에서 뒤집으려면?
- [ ] 슬라이싱·`argsort`·`[:k]`에 **축을 지정**했는가 (콤마가 없으면 0번 축)
- [ ] `enumerate`로 꺼낸 `i`를 실제로 썼는가
- [ ] 파이썬 list에 fancy indexing이 안 되는 이유 / `np.array(...)`를 루프 밖에서 만들었는가
- [ ] 반환 타입이 `list[str]`인가 (`.tolist()`)
- [ ] `defaultdict`를 쓴 이유가 `.append`인가 — 대입만 하면 `{}`
- [ ] `keepdims=True`가 "에러 회피"가 아니라 "축 명시"인 이유 / `n == d`일 때 왜 위험한가
- [ ] 유저 1명으로 테스트하면 못 잡는 버그가 있다는 걸 기억하는가
