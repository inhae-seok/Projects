# No.12 리뷰 — 후보 필터링 + Top-K (numpy 인덱싱)

**결과**: 정답 ✅ (3/3 케이스 통과)
**핵심 배울 점**: `argsort`는 값이 아니라 **순서(인덱스)** 를 준다 → 그 순서를 다른 배열에 그대로 적용할 수 있다. 그리고 **numpy 정렬은 파이썬 `sorted`와 달리 동점 순서를 보장하지 않는다.**
**성장 포인트**: 가드 절을 **넣지 않기로 판단**한 것. No.09에서 세운 기준("그냥 뒀을 때 원하는 답이 나오는가")을 상황이 바뀌었을 때 반대로 적용했습니다 — 규칙을 외운 게 아니라 기준을 쓴 겁니다. 내림차순 `-scores` 트릭도 No.02에서 그대로 옮겨왔네요.

## 제출 풀이

```python
def top_k_items(item_ids, scores, k, min_score) -> np.ndarray:
    mask = scores >= min_score
    sorted_items = item_ids[mask][np.argsort(-scores[mask])]
    return sorted_items[:k]
```

실행 결과:
```
['D' 'A']
['D' 'A' 'C' 'E']      ← k보다 적으면 있는 만큼 (가드 없이)
[]                      ← 후보가 없어도 에러 없이 빈 배열
```

3줄. 제약(루프·컴프리헨션·`sorted` 금지)도 전부 지켰습니다.

## 짚은 점

### 1. 한 줄에 3단계가 겹쳐 있다

```python
sorted_items = item_ids[mask][np.argsort(-scores[mask])]
#              └─ ① 필터 ─┘ └──── ② 순서 계산 ────┘
#              └────────── ③ 그 순서로 재배열 ──────────┘
```

동작은 정확하지만, 나중에 결과가 이상할 때 **어디가 잘못됐는지 찍어볼 지점이 없습니다.** 대괄호가 연달아 나오면 읽는 눈도 한 번 멈추고요.

```python
mask = scores >= min_score
cand_ids = item_ids[mask]              # 후보 ID
cand_scores = scores[mask]             # 후보 점수 (짝이 유지됨)

order = np.argsort(-cand_scores)       # 내림차순 순서
return cand_ids[order][:k]
```

**WHY**: 중간 이름이 곧 설명입니다. `cand_scores`라는 이름이 붙는 순간 "마스크를 두 배열에 똑같이 적용했다"는 의도가 드러나요. 지금 코드는 그게 대괄호 안에 숨어 있습니다.

덤으로 `scores[mask]`가 한 번만 계산됩니다(지금은 어차피 한 번이지만, 조건을 추가하다 보면 같은 필터를 두세 번 쓰게 되는 게 흔한 흐름이에요).

**줄 수가 는다고 나빠지는 게 아닙니다.** 지금까지 계속 얘기한 기준 — 짧은 코드보다 **읽어서 오해가 없는 코드**.

### 2. `[:k]`를 마지막에 두 것은 정확한 선택

`cand_ids[order][:k]`처럼 **정렬한 뒤 자르는** 게 맞습니다. 만약 `[:k]`를 order에 먼저 적용했다면(`order[:k]`) 같은 결과가 나오는데, 이건 우연이 아니라 order가 이미 정렬된 순서라 그렇습니다. 다만 아래 ③에서 볼 `argpartition`을 쓸 때는 이 순서가 결정적으로 중요해져요.

## 약속했던 4가지 공개

### ① `argsort`가 인덱스를 주는 게 왜 강력한가

값을 정렬해버리면 **"원래 몇 번째였는지"를 잃습니다.** 인덱스를 받으면 그 순서를 **몇 개의 배열에든 똑같이 적용**할 수 있어요.

```python
order = np.argsort(-scores)

ids[order]          # 상품 ID를 점수순으로
scores[order]       # 점수도 같은 순서로
categories[order]   # 카테고리도 같은 순서로
prices[order]       # 가격도
```

배열이 몇 개든 **짝이 절대 어긋나지 않습니다.** No.05에서 `zip`으로 손수 맞추던 짝을, numpy는 "같은 위치 = 같은 상품"이라는 약속으로 관리합니다. 마스크(`[mask]`)도 정확히 같은 원리고요.

추천 코드에서 `np.argsort`가 압도적으로 자주 보이는 이유가 이겁니다. 정렬하고 싶은 건 점수지만, 정작 **필요한 건 그 점수를 가진 상품이 누구냐**니까요.

### ② 제약 4번(동점 순서)을 뺄 수밖에 없었던 이유 ⭐

지금까지 세 번 다뤘습니다 — No.08 "dict는 삽입 순서를 지킨다", No.09 "max는 먼저 만난 걸 남긴다", No.11 "파이썬 `sorted`는 안정 정렬이다". 전부 **"동점이면 먼저 온 게 이긴다"** 였죠.

**numpy는 이 가족이 아닙니다.**

`np.argsort`의 기본 정렬은 quicksort 계열이라 **불안정(unstable)** 합니다. 동점끼리 원래 순서를 지킨다는 보장이 없어요. 동점 30개를 넣고 실제로 돌려본 결과:

```
기본 (quicksort) : [ 0 28 27 26 25 24 23 22 21 20 ... ]   ← 순서가 뒤섞임
kind='stable'    : [ 0  1  2  3  4  5  6  7  8  9 ... ]   ← 원래 순서 유지
```

작은 배열에서는 우연히 순서가 맞아 보이기도 해서 **더 위험합니다.** 테스트는 통과하는데 데이터가 커지면 결과가 달라지는, 잡기 힘든 종류예요.

그래서 동점 순서가 요구사항이라면 **명시적으로 지정**해야 합니다:

```python
order = np.argsort(-cand_scores, kind='stable')
```

**그리고 하나 더 — 내림차순을 만드는 두 방법은 같지 않습니다.**

```python
np.argsort(-scores)              # 값을 뒤집어서 오름차순 정렬
np.argsort(scores)[::-1]         # 오름차순 결과를 통째로 뒤집기
```

`[::-1]`은 전체를 뒤집으므로 **동점 그룹의 순서까지 반대로 만듭니다.** 실측:

```python
ids   = ['A', 'B', 'C']
score = [0.5, 0.5, 0.1]          # A, B 동점

argsort(-score)      → ['A', 'B', 'C']
argsort(score)[::-1] → ['B', 'A', 'C']    ← A와 B가 뒤바뀜
```

**결론**: 지금 쓴 `argsort(-scores)`가 `[::-1]`보다 낫습니다(정답 선택). 다만 동점 순서를 **보장받아야 한다면** `kind='stable'`을 추가해야 합니다. 이번 문제에서 제약 4번을 뺀 건, 기본 설정으로는 그 요구를 걸 수 없기 때문이에요.

> 정리: **파이썬 `sorted` = 안정 보장 / `np.argsort` 기본 = 보장 없음.** 파이썬 습관을 numpy에 그대로 가져오면 안 되는 대표적 지점.

### ③ 수백만 후보에서 top-k — `argpartition`

지금 코드는 **전체를 정렬한 뒤 앞의 k개**를 씁니다. 200만 개 중 10개가 필요한데 200만 개 전부의 순위를 매기는 셈이죠.

`np.argpartition`은 "**k번째 경계만 맞춰놓고 나머지는 정렬하지 않는**" 도구입니다.

```python
idx = np.argpartition(-scores, k)[:k]   # 상위 k개를 앞으로 몰기 (그들 사이 순서는 엉망)
top = idx[np.argsort(-scores[idx])]     # 그 k개만 정렬 → 여기서 순서 확정
```

200만 개에서 top-10 실측:

```
argsort      : 0.159 s
argpartition : 0.0099 s      → 약 16배
```

O(n log n)과 O(n)의 차이입니다. 두 방식의 결과가 같은지도 확인했고, 동일했습니다.

- **주의**: `argpartition`만 쓰면 **상위 k개 안의 순서는 보장되지 않습니다.** 반드시 두 번째 줄처럼 그 k개를 다시 정렬해야 해요. ②에서 "`[:k]`를 마지막에 두는 게 왜 중요한가"가 여기서 드러납니다.
- 후보가 수천 개 수준이면 차이가 미미하니 지금 코드가 낫습니다. **수십만 개를 넘어가면** 바꿀 값어치가 있어요. (No.09의 "1등이면 max, top-k면 sorted"에 이어지는 세 번째 선택지)

### ④ 조건 여러 개 조합하기

실제 필터는 조건이 하나가 아닙니다 — "점수 0.5 이상 **그리고** 재고 있음 **그리고** 성인용품 아님".

```python
mask = (scores >= 0.5) & in_stock & ~is_adult
```

| 파이썬 | numpy 배열 |
|--------|-----------|
| `and` | `&` |
| `or` | `\|` |
| `not` | `~` |

**함정 두 개**, 둘 다 실제로 확인했습니다.

```python
(scores >= 0.5) and in_stock
# ValueError: The truth value of an array with more than one element is ambiguous.
```
`and`는 "참이냐 거짓이냐"를 물어보는데 배열은 원소가 여러 개라 답할 수 없습니다. (No.10의 `if not arr`와 **완전히 같은 원인** — 이제 세 번째 만남이네요)

```python
scores >= 0.5 & in_stock       # TypeError
```
**괄호를 반드시** 씌워야 합니다. `&`가 `>=`보다 우선순위가 높아서 `0.5 & in_stock`이 먼저 계산되거든요. numpy 마스크를 조합할 땐 **각 조건을 괄호로 감싸는 걸 습관으로**.

## 추천 시스템 연결점

이 함수가 곧 **retrieval → ranking**의 축소판입니다. 실제 파이프라인:

```python
scores = user_emb @ item_embs.T          # 유사도 (다음에 배울 것)
mask = (scores >= floor) & in_stock & ~already_bought
cand_ids, cand_scores = item_ids[mask], scores[mask]
top = cand_ids[np.argpartition(-cand_scores, k)[:k]]
```

`score_floor`(최소 점수 기준)는 지금 진행 중인 candidate_retrieval 작업에 실제로 있는 개념이고, `in_stock`·`already_bought` 같은 마스크 조합이 rule-based 필터에 해당합니다. 오늘 짠 3줄이 그 구조 그대로예요.

## 복습 체크리스트

- [ ] `argsort`가 값이 아니라 인덱스를 준다는 것과, 그게 왜 강력한지 설명할 수 있다
- [ ] 같은 마스크/순서를 여러 배열에 적용하면 짝이 유지된다는 걸 안다
- [ ] **`np.argsort` 기본 정렬은 불안정** — 동점 순서가 필요하면 `kind='stable'`
- [ ] `argsort(-x)`와 `argsort(x)[::-1]`의 동점 처리 차이를 안다
- [ ] 대용량 top-k는 `argpartition` → 뽑은 k개만 재정렬
- [ ] 마스크 조합은 `& | ~`, 각 조건에 **괄호 필수**, `and`는 ValueError
- [ ] 한 줄에 여러 단계가 겹치면 중간 이름을 붙여 쪼갠다
