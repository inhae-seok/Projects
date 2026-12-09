# numpy 정렬 — sort · argsort · argpartition

**핵심 한 줄**: `sort`는 **값**을, `argsort`는 **인덱스**를 준다. 추천에서는 "몇 점인지"가 아니라 **"어느 상품인지"**가 필요하므로 거의 항상 `argsort`다.

> 나온 곳: No.12(argsort 입문) · No.14(2차원 argsort, top-k)
> 함께 볼 노트: [[numpy-indexing]] · [[axis-and-keepdims]] · [[numpy-array-basics]]

---

## 1. `argsort`가 주는 것은 인덱스다

```python
a   = np.array([30, 10, 50, 20])
ids = np.array(["A", "B", "C", "D"])

np.sort(a)      # [10 20 30 50]     ← 값. 어느 상품인지 잃어버린다
np.argsort(a)   # [1 3 0 2]         ← 인덱스. "1번이 가장 작다"
```

읽는 법: **"정렬했을 때 그 자리에 올 원래 위치"**입니다. `[1 3 0 2]` = 1번 → 3번 → 0번 → 2번 순.

그래서 **fancy indexing과 짝**으로 씁니다 (→ [[numpy-indexing]] ③):

```python
ids[np.argsort(a)]     # ['B' 'D' 'A' 'C']     ← 이름을 점수 순으로
```

이 두 줄이 추천의 뼈대입니다 — 점수로 정렬해서 **상품 id를 뽑는 것**.

## 2. 내림차순 — 두 가지, 그리고 동점에서 갈린다

`argsort`는 **오름차순만** 있습니다. 추천은 높은 점수가 먼저니 뒤집어야 해요.

```python
np.argsort(-a)          # [2 0 3 1]     부호를 뒤집는다
np.argsort(a)[::-1]     # [2 0 3 1]     정렬하고 뒤집는다
```

값이 전부 다르면 **같습니다.** 동점이 있으면 **다릅니다**:

```python
t = np.array([5, 9, 5, 9])                # 0·2 동점, 1·3 동점

np.argsort(-t, kind="stable")             # [1 3 0 2]   ← 동점이 인덱스 오름차순
np.argsort(t, kind="stable")[::-1]        # [3 1 2 0]   ← 동점이 뒤집힘
```

**`argsort(-x)` 쪽을 기본으로 쓰세요.** 부호를 뒤집는 게 "큰 것부터"라는 의도를 직접 말하고, 동점 순서도 자연스러운 방향(먼저 등록된 것이 앞)으로 남습니다.

## 3. numpy의 기본 정렬은 **불안정**하다

**안정 정렬(stable)** = 값이 같은 원소들의 원래 순서를 유지하는 정렬.

| | 기본 | 안정인가 |
|---|---|---|
| 파이썬 `sorted` / `list.sort` | Timsort | **안정** ✅ |
| `np.sort` / `np.argsort` | quicksort | **불안정** ❌ |
| `pandas.sort_values` | quicksort | **불안정** ❌ |

작은 데이터에서는 우연히 맞습니다. 2,000개로 실측하면 갈립니다:

```python
np.array_equal(np.argsort(big), np.argsort(big, kind="stable"))   # False
```

**작은 예시로는 안 드러나고 실제 데이터에서 드러나는** 종류의 버그입니다.

동점 순서를 지켜야 하면 명시하세요:
```python
np.argsort(-x, kind="stable")
```

> 파이썬 `sorted`에서 공짜로 얻던 성질이 numpy·pandas에서는 **명시해야 하는 옵션**입니다.
> No.11(파이썬) → No.12·14(numpy) → No.15(pandas)로 네 번 반복해 나온 주제예요.

## 4. 2차원 — 행마다 따로 정렬

```python
M = np.array([[3., 1., 2.],
              [1., 5., 4.]])

np.argsort(-M, axis=1)
# [[0 2 1]        ← 0행 안에서: 3(0번) > 2(2번) > 1(1번)
#  [1 2 0]]       ← 1행 안에서
```

`axis=1` = 1번 축(열 방향)을 따라 정렬 = **행 안에서** 정렬. (→ [[axis-and-keepdims]])

**top-k는 열 방향으로 자릅니다**:
```python
np.argsort(-M, axis=1)[:, :k]     # (m, k)
```

`[:k]`가 아니라 `[:, :k]`인 것에 주의 — 콤마가 없으면 **행을 자릅니다**.

## 5. `argpartition` — k개만 필요할 때

`argsort`는 **n개를 전부 정렬**합니다. 우리는 상위 k개만 필요한데 말이죠. `argpartition`은 "k번째 경계만 맞추고 나머지는 대충" 두는 연산(quickselect)이라 훨씬 쌉니다.

```python
part = np.argpartition(-s, k, axis=1)[:, :k]           # 상위 k개 — 순서는 보장 안 됨
rows = np.arange(s.shape[0])[:, None]
top  = part[rows, np.argsort(-s[rows, part], axis=1)]  # k개만 정렬
```

실측 (200 × 100,000, k=10, 결과 완전히 동일):

```
argsort     : 1048.3 ms
argpartition:  121.7 ms      ← 8.6배
```

| | 쓴다 | 안 쓴다 |
|---|---|---|
| 조건 | `k << n` (후보 수십만 중 10~50개) | 전체 순위가 필요 / `n`이 작다 |
| 대가 | 코드 3줄 + 2차원 인덱싱이 까다로움 | — |

**추천이 정확히 `k << n`의 모양**이라 실무에서 자주 만납니다. 다만 `n`이 작으면 복잡도만 늘어나니 `argsort`가 낫습니다.

## 6. 다중 키 정렬 — `np.lexsort`

"점수 내림차순, 동점이면 이름 오름차순" 같은 2차 기준은 `lexsort`로 합니다.

```python
order = np.lexsort((name, -score))     # ⚠️ 마지막 키가 1순위
list(zip(score[order], name[order]))
# [(9,'a'), (9,'b'), (5,'a'), (5,'b')]
```

**키 순서가 거꾸로**입니다 — 튜플의 **마지막이 1순위**. 헷갈리기 쉬우니, 데이터가 표 모양이면 pandas `sort_values(["a","b"], ascending=[False,True])` 쪽이 읽기 좋습니다.

## 요약 — 무엇을 쓸까

```
값만 필요        → np.sort
어느 것인지 필요  → np.argsort        ← 추천은 대부분 이것
상위 k개만, n이 큼 → np.argpartition
동점 순서 중요    → kind="stable" 명시
2차 기준 있음     → np.lexsort (또는 pandas)
```

## 복습 체크리스트

- [ ] `sort`와 `argsort`의 차이 / 추천에서 왜 `argsort`인가
- [ ] `argsort` 결과를 어떻게 읽는가 (`[1 3 0 2]`의 뜻)
- [ ] 내림차순 2가지 방법 / **동점에서 왜 결과가 다른가**
- [ ] numpy·pandas 기본 정렬은 안정인가? 파이썬 `sorted`는?
- [ ] 2차원에서 행마다 정렬하려면 / top-k를 자를 때 콤마가 필요한 이유
- [ ] `argpartition`을 쓰는 조건과 안 쓰는 조건
- [ ] `np.lexsort`의 키 순서가 왜 헷갈리는가
