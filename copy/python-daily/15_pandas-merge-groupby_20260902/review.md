# No.15 리뷰 (3차·최종) — 클릭 로그 × 상품 마스터 집계

**결과**: 정답 ✅ — 값·컬럼·정렬·인덱스 전부 통과. 추가 엣지 케이스 4종도 통과.
**핵심 배울 점**: 체인 중간에서 메서드가 안 먹히면 **Series로 떨어진 것**이다. `as_index=False` 또는 대괄호 2개로 DataFrame을 유지한다.
**성장 포인트**: `as_index=False`를 받아들여 **`reset_index()` 왕복 자체를 없앴습니다.** 단순히 한 줄 추가하는 대신 구조를 정리한 선택이에요. 남은 `reset_index(drop=True)`는 이제 "정렬 뒤 순번 정리" 하나의 역할만 합니다.

## 최종 풀이

```python
items_unique = items_df.drop_duplicates(subset=["content_no"])
displayed = items_unique[items_unique.is_display == 1]

clicks_by_item = logs_df.groupby("content_no").size().reset_index(name="n_clicks")
return (
    displayed.merge(clicks_by_item, on="content_no", how="inner")
    .groupby("category", as_index=False)["n_clicks"]
    .sum()
    .sort_values(["n_clicks", "category"], ascending=[False, True])
    .reset_index(drop=True)
)
```

```
  category  n_clicks
0       채소         3
1       과일         2
2      유제품         2
```

## 검증

| 확인 | 결과 |
|---|---|
| 컬럼 `['category','n_clicks']` · 인덱스 `[0,1,2]` · DataFrame | ✅ |
| 동점 순서 (과일 < 유제품) | ✅ 2키 정렬로 결정적 |
| 마스터에 `deal_price` 컬럼 추가 (dedupe 견고성) | ✅ 과일 2 유지 |
| 클릭 로그가 빈 경우 | ✅ 빈 DataFrame (컬럼 유지) |
| 마스터에 매칭이 하나도 없는 경우 | ✅ 빈 DataFrame |
| 원본 `logs_df`·`items_df` 보존 | ✅ |

빈 입력에서도 **컬럼 구조를 유지한 빈 DataFrame**이 나오는 게 좋습니다 — 호출한 쪽이 `result["category"]`를 해도 안 터지거든요. `merge`·`groupby`가 알아서 해준 것이지만, 알고 있으면 나중에 직접 만들어야 할 때(예: 가드 절로 조기 반환) 무엇을 돌려줘야 할지 판단할 수 있습니다.

## 이번 라운드에서 배운 것 — Series vs DataFrame

`reset_index()`를 뺐을 때 난 `TypeError`가 이 문제의 마지막 교훈이었습니다.

```python
merged.groupby("category")["n_clicks"].sum()
# Series | index=category | name=n_clicks

g.sort_values(["n_clicks", "category"], ascending=[False, True])
# TypeError: Series.sort_values() takes 1 positional argument but 2 were given
```

`Series.sort_values()`는 **정렬할 컬럼을 받지 않습니다** — 컬럼이 하나뿐이니까요. 즉 `.reset_index()`가 두 가지 일을 겸하고 있었습니다: ① `category`를 컬럼으로 꺼내기 ② **Series → DataFrame 변환**.

그리고 `reset_index(drop=True)`를 먼저 하면 **에러 이전에 `category`를 통째로 버립니다.** 여기선 에러가 난 게 다행이에요 — 조용히 통과했으면 카테고리 없는 숫자만 남았을 테니까요.

### 대괄호 개수가 타입을 정한다

```python
df["n_clicks"]                              # Series
df[["n_clicks"]]                            # DataFrame
df.groupby("c")["n_clicks"].sum()           # Series
df.groupby("c")[["n_clicks"]].sum()         # DataFrame (단, c는 인덱스)
df.groupby("c", as_index=False)["n"].sum()  # DataFrame (c가 컬럼)   ← 최종 선택
```

> **체인 중간에서 메서드가 안 먹히면 `type()`이나 `.shape`을 찍는다.** numpy에서 `.shape`을 찍던 습관의 pandas 버전입니다.

참고로 `sort_values`는 **인덱스 레벨 이름도 정렬 키로 받습니다** — `[["n_clicks"]]` 버전에서 `sort_values(["n_clicks","category"])`가 에러 없이 동작해요(`category`가 인덱스인데도). 편리하지만 결과의 `category`는 여전히 인덱스라 스펙은 만족하지 않습니다.

## 남은 다듬기 (동작은 정답)

### `items_unique.is_display` — 속성 접근

세 라운드에 걸쳐 남아 있는 유일한 항목입니다. 동작엔 문제없지만:

```python
pd.DataFrame({"size": [1, 2]}).size    # 6   ← 컬럼이 아니라 '원소 개수'. 에러도 안 난다
```

`size`·`count`·`min`·`max`·`mean`·`shape`은 실제 컬럼명으로 흔합니다. **대괄호를 기본으로.**

### dedupe ↔ filter 순서 (2차 ③)

지금 구조는 `drop_duplicates(subset=)` → filter라, 딜마다 `is_display`가 다르면 **"어쩌다 먼저 온 딜" 기준**이 됩니다. 의도를 코드가 말하게 하려면 집계로:

```python
items = items_df.groupby("content_no", as_index=False).agg(
    category=("category", "first"),
    is_display=("is_display", "max"),     # 하나라도 진열이면 진열
)
```

`max`냐 `min`이냐는 **비즈니스 정의**라 문서·주석에 남길 종류입니다. 이번 데이터에선 드러나지 않지만 실제 `core_prd_info_1d`에서는 갈립니다.

## 추천 시스템 연결점

이번 함수는 **추천 성과 집계**의 최소 형태입니다.

| 이번 코드 | 실무 |
|---|---|
| `logs_df` | `kalog` 클릭 로그 (하루 수천만 행) |
| `items_df` | `core_prd_info_1d` — **딜·옵션 단위라 dedupe 필수** |
| `is_display == 1` | 진열 상품만 — 커버리지 계산의 분모 |
| `groupby("category").size()` | 카테고리별 클릭 분포 → 추천 다양성 지표 |

그리고 이번 문제에서 만난 함정이 전부 **실제 규칙으로 존재**합니다 — 행 부풀림(`bq-safety` §7-1, 7,009→42,712 사례), dtype(§7-5), 정렬 안정성(No.12·14). pandas로 데이터를 다루면 반드시 밟는 자리라는 뜻이에요.

## 복습 체크리스트

- [ ] `groupby(...)["col"].sum()`이 돌려주는 것은 Series인가 DataFrame인가
- [ ] `Series.sort_values()`에 컬럼 리스트를 못 넘기는 이유
- [ ] `as_index=False` / 대괄호 2개 / `reset_index()` — 셋이 각각 무엇을 바꾸는가
- [ ] `reset_index()`와 `reset_index(drop=True)`의 차이
- [ ] `sort_values`는 인덱스를 다시 매기는가
- [ ] `drop_duplicates(subset=)`가 남기는 행은 무엇인가 — 그게 우리가 정한 것인가
- [ ] dedupe와 filter의 순서가 결과를 바꾸는 조건
- [ ] `df.컬럼명` 대신 `df["컬럼명"]`을 쓰는 이유

---

<br>

# (아카이브) 2차 리뷰

# No.15 리뷰 (2차) — 클릭 로그 × 상품 마스터 집계

**결과**: 부분정답 △ — **3건 중 3건 수정 완료.** 남은 건 마지막 줄 `.reset_index(drop=True)` **하나**.
**핵심 배울 점**: `reset_index()`와 `reset_index(drop=True)`는 **역할이 다르고 둘 다** 필요하다. 앞은 인덱스를 **컬럼으로 꺼내고**, 뒤는 인덱스를 **버린다**.
**성장 포인트**: `drop_duplicates(subset=["content_no"])`, 2키 정렬, `reset_index()`, 메서드 체인 스타일까지 전부 반영하셨습니다. 특히 **`.groupby(...)["n_clicks"].sum()`으로 바꾼 것** — `agg(n_clicks=("n_clicks", sum))`보다 짧고 의도가 직접 읽힙니다. 제가 제시한 코드와 다른 선택인데 이쪽이 낫습니다.

## 제출 풀이

```python
items_unique = items_df.drop_duplicates(subset=["content_no"])
displayed = items_unique[items_unique.is_display == 1]

clicks_by_item = logs_df.groupby("content_no").size().reset_index(name="n_clicks")
return (
    displayed.merge(clicks_by_item, on="content_no", how="inner")
    .groupby("category")["n_clicks"]
    .sum()
    .reset_index()
    .sort_values(["n_clicks", "category"], ascending=[False, True])
)
```

```
  category  n_clicks
2       채소         3
0       과일         2
1      유제품         2
```

컬럼 `['category', 'n_clicks']` ✅ / 값 ✅ / 정렬 ✅ — **인덱스만 `[2, 0, 1]`**입니다.

## 검증 — 1차 지적 3건 전부 해결

| 1차 지적 | 상태 |
|---|---|
| ③ `drop_duplicates(subset=)` | ✅ 마스터에 `deal_price` 컬럼을 추가해도 **과일 2** 유지 (1차 코드는 4로 부풀었음) |
| ② 2키 정렬 | ✅ `["n_clicks","category"], [False,True]` — 동점 순서가 결정적 |
| ① `category`를 컬럼으로 | ✅ `.reset_index()` |
| ① 인덱스 0부터 | ❌ **남음** |
| ④ 속성 접근 `.is_display` | ❌ 남음 (동작엔 문제없음) |

## 짚은 점

### ① `.reset_index(drop=True)` — 마지막 한 줄

`sort_values`는 **행을 재배열할 뿐 인덱스는 따라다닙니다.** 그래서 정렬 후 `[2, 0, 1]`이 남았어요.

```python
.sort_values([...], ascending=[...])
.reset_index(drop=True)              # ← 여기
```

두 `reset_index`가 이 코드에 **둘 다** 등장하는데, 하는 일이 다릅니다:

| | 하는 일 | 이 코드에서 |
|---|---|---|
| `.reset_index()` | 인덱스를 **컬럼으로 꺼낸다** | `groupby` 뒤 — `category`를 컬럼으로 |
| `.reset_index(drop=True)` | 인덱스를 **버리고 0부터** | `sort_values` 뒤 — 순번 정리 |

`drop=True`를 빼면 옛 인덱스가 `index`라는 **컬럼으로 튀어나옵니다.** 이름은 같은데 정반대 결과라, 이 둘은 세트로 외워두는 게 좋습니다.

> 지름길 하나: `groupby("category", as_index=False)["n_clicks"].sum()`을 쓰면 **첫 번째 `reset_index()`가 필요 없습니다.** groupby에게 애초에 "키를 인덱스로 만들지 말라"고 말하는 것이라, 꺼냈다가 되돌리는 왕복이 없어져요. 마지막 `reset_index(drop=True)`는 여전히 필요합니다(정렬 때문에).

### ② `items_unique.is_display` — 속성 접근 (1차 ④ 미반영)

동작은 합니다. 다만 컬럼명이 DataFrame의 기존 속성과 겹치면 **조용히 다른 걸 가리킵니다**:

```python
d = pd.DataFrame({"size":[1,2]})
d.size       # 6        ← 컬럼이 아니라 '전체 원소 개수'. 에러도 안 난다
d["size"]    # [1, 2]
```

`size`·`count`·`min`·`max`·`mean`·`shape`은 실제 컬럼명으로 흔합니다. **대괄호를 기본으로.**

### ③ dedupe와 filter의 **순서**가 정의를 바꿉니다 (새로 생긴 지점)

1차는 `filter → dedupe`, 2차는 `dedupe → filter`입니다. 지금 데이터에선 결과가 같지만, **한 상품의 딜마다 `is_display`가 다르면 갈립니다.**

P3의 두 행이 `[0, 1]`(딜 하나는 미진열, 하나는 진열)일 때:

```
dedupe → filter (현재):   과일 2      ← 첫 행(0)이 남아 P3 탈락
filter → dedupe:          과일 3      ← 진열된 행이 남아 P3 포함
```

**어느 쪽도 틀리지 않습니다. 정의가 다른 겁니다:**

- `dedupe → filter` = "대표 딜 하나를 정하고, 그게 진열 중이면 노출"
- `filter → dedupe` = "딜 중 **하나라도** 진열 중이면 노출" (= `is_display`에 `max`)

그런데 `drop_duplicates(subset=)`는 **첫 행을 남깁니다** — 그 "첫 행"이 무엇인지는 마스터의 행 순서에 달렸고, 우리가 정한 게 아닙니다. 즉 현재 코드의 정의는 **"어쩌다 먼저 온 딜 기준"**이에요.

의도를 코드가 말하게 하려면 집계로 씁니다:

```python
items = items_df.groupby("content_no", as_index=False).agg(
    category=("category", "first"),
    is_display=("is_display", "max"),     # 하나라도 진열이면 진열
)
```

`max`냐 `min`이냐는 **비즈니스 정의**라 코드가 아니라 문서·주석에 남겨야 하는 종류입니다. 이번 문제 데이터는 상품별 `is_display`가 균일해서 드러나지 않았지만, 실제 `core_prd_info_1d`에서는 갈립니다.

> 1차 리뷰에서 "`drop_duplicates`를 merge **전에**"라고만 했지 **filter와의 순서**는 말하지 않았습니다. 그 부분이 빠진 조언이었어요.

## 남은 수정

```python
    .sort_values(["n_clicks", "category"], ascending=[False, True])
    .reset_index(drop=True)      # ← 이 줄만 추가하면 완료
)
```

## 복습 체크리스트

- [ ] `reset_index()`와 `reset_index(drop=True)`의 차이 — `drop=True`를 빼면 무엇이 생기는가
- [ ] `sort_values`는 인덱스를 다시 매기는가
- [ ] `groupby(..., as_index=False)`가 무엇을 줄여주는가
- [ ] `df.컬럼명` 대신 `df["컬럼명"]`을 쓰는 이유 (`d.size` 사례)
- [ ] dedupe와 filter의 **순서**가 결과를 바꾸는 조건은
- [ ] `drop_duplicates(subset=)`가 남기는 행은 무엇인가 — 그게 우리가 정한 것인가

---

<br>

# (아카이브) 1차 리뷰

# No.15 리뷰 — 클릭 로그 × 상품 마스터 집계 (pandas 입문)

**결과**: 부분정답 △ — **집계 값 3/3 정확.** 출력 형식 2건(`category`가 인덱스) + 정렬 기준 1건 + **`drop_duplicates` 취약성** 1건.
**핵심 배울 점**: `drop_duplicates()`는 **모든 컬럼이 같은 행**만 지운다. 컬럼이 하나만 늘어도 안 지워진다.
**성장 포인트**: **조인 전에 행을 줄이는 순서로 짜셨습니다.** 로그를 먼저 `groupby`로 집계하고, `is_display` 필터를 merge **앞에** 걸었어요. 이건 제가 힌트로 준 순서가 아니라 **더 나은 순서**입니다 (아래에서 설명). pandas 첫 문제에서 이 감각이 나온 건 예상 밖이었습니다.

## 제출 풀이

```python
clicks_by_item = logs_df.groupby("content_no").size().reset_index(name="n_clicks")

merge_category = items_df[items_df.is_display == 1].merge(clicks_by_item, on="content_no").drop_duplicates()
return merge_category.groupby("category").agg(n_clicks=("n_clicks", sum)).sort_values("n_clicks", ascending=False)
```

```
          n_clicks
category
채소               3
과일               2
유제품              2
```

**숫자는 전부 맞습니다** (채소 3 / 과일 2 / 유제품 2). P4 제외·P3 제외·중복 처리가 다 됐어요.

## 잘한 부분 — 순서

제가 힌트에 적은 순서는 `merge → 마스크 → groupby`였습니다. 제출본은 **거꾸로**입니다:

```
힌트:   merge(전체 로그 × 전체 마스터) → 필터 → 집계
제출:   집계(로그) + 필터(마스터) → merge
```

**제출본 쪽이 낫습니다.** 이유는 조인에 들어가는 행 수예요.

| | 조인 왼쪽 | 조인 오른쪽 |
|---|---|---|
| 힌트 순서 | 로그 **전체**(클릭 수만큼) | 마스터 전체 |
| 제출본 순서 | 마스터 중 **진열 상품만** | 로그를 **상품 단위로 집계**한 것 |

로그가 하루 수천만 행이면 차이가 큽니다. **조인 전에 줄일 수 있는 건 줄인다** — SQL 옵티마이저가 하는 predicate pushdown과 같은 발상이고, BQ 쿼리에서 서브쿼리로 먼저 집계하는 이유이기도 합니다.

(다만 이 순서에는 대가가 하나 있습니다 — `drop_duplicates`가 아래 ③처럼 취약해집니다. 트레이드오프를 알고 고르면 됩니다.)

## 짚은 점

### ① 출력 형식 — `category`가 컬럼이 아니라 **인덱스**입니다

```python
r.columns      # ['n_clicks']        ← category가 없다
r.index        # ['채소','과일','유제품']
r.index.name   # 'category'          ← 인덱스로 들어가 있다
```

스펙은 **컬럼 `category`, `n_clicks` + 인덱스 0부터**였습니다.

`groupby(...).agg(...)`는 그룹 키를 **인덱스로** 만듭니다. `size().reset_index(name=...)`를 쓸 때는 자연히 컬럼이 됐는데(위 첫 줄에서 그렇게 하셨죠), `agg` 경로에서는 직접 되돌려야 해요.

```python
.reset_index()                  # category를 컬럼으로
.reset_index(drop=True)         # 정렬 후 0,1,2 인덱스로
```

두 개는 **역할이 다릅니다** — 전자는 인덱스를 **컬럼으로 꺼내고**, 후자는 인덱스를 **버립니다**. 순서대로 둘 다 필요합니다.

> 규칙 하나: **`groupby().agg()` 뒤에는 거의 항상 `.reset_index()`가 붙는다.** 결과를 계속 DataFrame으로 다룰 거라면요.

### ② 동점 정렬 기준이 없습니다 — 지금은 **우연히** 맞았습니다

규칙은 "동점이면 `category` 오름차순"인데 코드는 `sort_values("n_clicks", ascending=False)` 한 키뿐입니다. 과일·유제품이 동점인데 우연히 과일이 먼저 나왔어요.

그리고 **pandas `sort_values`의 기본 정렬은 불안정(quicksort)**입니다. 데이터가 커지면 실제로 순서가 달라집니다 — 2,000행으로 실측:

```
quicksort == stable ?  False
첫 불일치 idx=1: quicksort=c1473  stable=c0009
```

작은 예시에서는 안 드러나고 실제 데이터에서 드러나는, **이제 익숙한 종류의 버그**입니다.

두 가지 해법 중 **2키 정렬 쪽을 권합니다** — 의도를 코드가 직접 말하니까요.

```python
.sort_values(["n_clicks", "category"], ascending=[False, True])   # ✅ 규칙 그대로
.sort_values("n_clicks", ascending=False, kind="stable")          # 입력 순서에 의존 — 약함
```

컬럼 리스트로 정렬하면 pandas가 내부적으로 `lexsort`(안정)를 쓰므로 결과도 결정적입니다.

> No.11의 "안정 정렬", No.12의 `np.argsort`, No.14의 `argsort(-x)` vs `[::-1]` — **네 번째로 같은 주제**입니다. 파이썬 `sorted`만 기본이 안정이고, **numpy·pandas는 명시하거나 키를 더 줘야 한다**는 게 요지예요.

### ③ `drop_duplicates()` — 이번 데이터에서만 동작합니다 (가장 중요)

`drop_duplicates()`는 인자 없이 쓰면 **모든 컬럼이 동일한 행**만 지웁니다. 지금 `items_df`가 3컬럼뿐이고 P1의 두 행이 **완전히 같아서** 우연히 통했어요.

컬럼이 **하나만** 늘어도 무너집니다. 실제 `core_prd_info_1d`는 딜·옵션 단위라 가격·옵션명이 행마다 다릅니다:

```python
items2["deal_price"] = [1000, 1200, 3000, 500, 500, 2000]   # P1의 두 행이 다른 값
category_click_counts(logs_df, items2)
#   과일   4      ← 정답은 2. 2배로 부풀었다
#   채소   3
#   유제품  2
```

**에러 없이 값만 틀립니다.**

고치는 법은 **키를 지정**하는 것입니다. 그리고 위치도 중요해요 — **merge 전에**, 조인 키 기준으로:

```python
items = items_df.drop_duplicates(subset=["content_no"])     # 상품 단위 1행 보장
```

> **조인 전에 "이 키가 유일한가"를 확인한다.** 유일하지 않으면 먼저 1행으로 만든 뒤 조인한다.
> 이건 pandas만의 규칙이 아닙니다 — `bq-safety` §7-1이 같은 내용이고, 거기 사례는 `core_prd_info_1d`를 dedupe 없이 조인해 **상품 수가 7,009 → 42,712로 6배 부풀려진** 건이었습니다.

실무에서는 컬럼별로 어떻게 합칠지도 정해야 합니다 (SQL의 `GROUP BY` + 집계와 같은 일):

```python
items = items_df.groupby("content_no", as_index=False).agg(
    category=("category", "first"),     # 상품당 하나
    is_display=("is_display", "max"),   # 딜 중 하나라도 진열이면 진열
)
```

`is_display`에 `max`를 쓰는 건 **판단**입니다 — "옵션 하나라도 살아 있으면 노출 중으로 본다". `min`이면 정반대 정의가 되고요. 이런 선택은 코드가 아니라 **정의**라서, 문서나 주석에 남겨야 하는 종류입니다.

### ④ `items_df.is_display` — 속성 접근은 언젠가 깨집니다

`df.컬럼명`은 편하지만, **컬럼명이 DataFrame의 기존 속성과 겹치면 조용히 다른 걸 가리킵니다.**

```python
d = pd.DataFrame({"size": [1, 2], "count": [5, 6], "my col": [3, 4]})
d.size        # 6        ← 컬럼이 아니라 '전체 원소 개수'! 에러도 안 난다
d["size"]     # [1, 2]   ← 의도한 것
d.my_col      # AttributeError (공백·점이 있는 이름은 아예 불가)
```

`size`·`count`·`min`·`max`·`mean`·`index`·`shape` 같은 이름은 실제 데이터 컬럼으로 흔합니다. **대괄호 표기를 기본으로** 쓰세요.

### ⑤ `agg(n_clicks=("n_clicks", sum))` — 파이썬 내장 `sum`

결과도 경고도 문자열 `"sum"`과 동일합니다(pandas 3.0.5 확인). 다만 관례는 문자열이에요 — pandas가 최적화된 내부 경로로 보내고, `"mean"`·`"nunique"`처럼 **내장 함수가 없는 집계와 표기가 통일**됩니다.

### ⑥ `merge_category` — 동사로 시작하는 이름

담긴 건 "카테고리를 merge하는 동작"이 아니라 **"진열 상품에 클릭 수를 붙인 표"**입니다. `displayed_with_clicks` 정도. No.11부터 이어온 지점이지만, 이번엔 **DataFrame 변수라 더 중요**합니다 — pandas 코드는 중간 표가 여러 개 생기고, 이름이 각 단계에서 표가 무엇인지를 말해주는 유일한 단서거든요.

## 더 나은 방법

```python
def category_click_counts(logs_df, items_df):
    items = items_df.drop_duplicates(subset=["content_no"])          # ③ 키 기준 dedupe
    displayed = items[items["is_display"] == 1]                      # ④ 대괄호
    clicks_by_item = logs_df.groupby("content_no").size().reset_index(name="n_clicks")

    return (
        displayed.merge(clicks_by_item, on="content_no", how="inner")
        .groupby("category", as_index=False)["n_clicks"].sum()       # ① as_index=False
        .sort_values(["n_clicks", "category"], ascending=[False, True])   # ② 2키
        .reset_index(drop=True)                                      # ① 인덱스 0부터
    )
```

**제출본의 순서를 그대로 두고** 4군데만 고쳤습니다. `as_index=False`는 `reset_index()`를 대신하는 지름길이에요 — `groupby`에게 "키를 인덱스로 만들지 말라"고 미리 말하는 것.

> 괄호로 감싸고 줄바꿈해 `.메서드`를 세로로 늘어놓는 걸 **메서드 체인**이라고 합니다. 각 줄이 표 하나의 변환 단계라 위에서 아래로 읽히고, 중간 변수 이름을 짓지 않아도 됩니다. pandas 코드의 표준 스타일이에요. (다만 디버깅할 땐 중간을 못 찍으니, 막히면 다시 쪼개세요)

## 약속했던 공개 ①~④

### ① 행 부풀림이 왜 조용한가

조인으로 행이 늘어도 **결과가 여전히 "그럴듯한 표"**입니다. 카테고리 이름도 맞고, 순위도 대체로 맞고, 숫자만 큽니다. 그래서 **집계값을 검증하지 않으면 통과합니다.**

```
COUNT(*) 가 세는 것 = 조인 결과의 행 수     ← 원본 행 수가 아니다
```

가장 값싼 방어는 **조인 전후 행 수를 찍어보는 것**입니다. 조인으로 행이 늘었다면 키가 유일하지 않다는 뜻이에요.

```python
print(len(left), "→", len(left.merge(right, on=key)))   # 늘었으면 dedupe 필요
```

`bq-safety` §7-1의 실제 사례(7,009 → 42,712, 6배)가 이겁니다. 에러가 없어서 **커버리지 리포트가 통째로 틀린 채** 공유될 뻔했던 건이고요.

### ② `size()` vs `count()` vs `nunique()` — 셋이 다른 값을 줍니다

```
category  user_id  content_no
과일        u1       P1
과일        u1       P1
과일        u2       P2
유제품       u3       P3
유제품      None      P4      ← NaN
```

| | 과일 | 유제품 | 세는 것 |
|---|---|---|---|
| `size()` | 3 | 2 | **행 수.** NaN 포함 |
| `count()` | 3 / 3 | **1** / 2 | **컬럼별** non-NaN 개수 |
| `["user_id"].nunique()` | **2** | 1 | **고유 값** 개수 |

- `size()` → "클릭 수" (이번 문제)
- `nunique()` → "클릭한 **유저 수**" (규칙 3이 굳이 "유저 수가 아니다"라고 못 박은 이유)
- `count()` → NaN이 있는 컬럼에서 값이 달라지므로, **결측이 있는 데이터에서 `size()` 대신 쓰면 조용히 틀립니다**

추천 지표에서 "클릭 수"와 "클릭 유저 수"는 다른 지표입니다. 한 유저가 같은 상품을 10번 누르면 전자는 10, 후자는 1이에요. 어느 쪽인지 **지표 정의에서 먼저 확인**해야 합니다.

### ③ `merge`의 `how` 4종 + `indicator=True`

```
L = a,b,c   R = b,c,d
inner : 2행   양쪽에 다 있는 것만       ← 규칙 1("마스터에 없으면 제외")
left  : 3행   왼쪽 전부 + 오른쪽은 있으면
right : 3행   오른쪽 전부
outer : 4행   합집합
```

**`indicator=True`**를 붙이면 각 행이 어디서 왔는지 `_merge` 컬럼으로 알려줍니다:

```
   k   lv    rv      _merge
0  a  1.0   NaN   left_only     ← 마스터에 없는 상품
1  b  2.0  20.0        both
3  d  NaN  40.0  right_only     ← 클릭이 한 번도 없는 상품
```

**조인 결과를 진단할 때 이만한 도구가 없습니다.** `inner`로 쓰기 전에 `outer + indicator`로 한 번 돌려보면 "몇 개가 매칭 안 됐는지"가 바로 보여요. 커버리지 문제(신상품이 마스터에 없어 추천에서 빠지는 것 같은)를 여기서 잡습니다.

### ④ BQ `to_dataframe()`의 dtype 함정 — 차트가 터지는 그 원인

BQ 결과를 DataFrame으로 받으면 **파이썬 기본 타입이 아닌 것**이 섞여 옵니다.

| BQ 타입 | pandas dtype | 정체 |
|---|---|---|
| `INT64` | **`Int64`** (대문자 I) | nullable 정수. `int64`와 **다른 타입** |
| `NUMERIC` | **`object`** | 각 원소가 `Decimal` |
| `FLOAT64` | `float64` | 정상 |

둘 다 **산술은 되는데 matplotlib에서 터집니다**:

```
TypeError: Image data of dtype object cannot be converted to float
```

`object`(Decimal)만 처리하고 `Int64`를 놓치는 게 흔한 실수라, **둘 다** 거쳐야 합니다:

```python
pv = df.pivot(...).apply(pd.to_numeric, errors="coerce").astype("float64")
```

`bq-safety` §7-5에 있는 내용이고, 노트북에서 heatmap이 안 그려질 때 1순위로 의심할 지점입니다. **BQ 쿼리 헬퍼가 결과를 돌려주는 자리에서 한 번 정규화**해두면 이후 전부 해결됩니다 — No.10·No.14에서 이어온 **"경계에서 기본 타입으로 되돌린다"**가 여기서도 답이에요.

## 추천 시스템 연결점

이번 함수는 **추천 성과 집계**의 최소 형태입니다. 실제로는 이렇게 확장돼요:

| 이번 코드 | 실무 |
|---|---|
| `logs_df` | `kalog` 클릭 로그 (하루 수천만 행) |
| `items_df` | `core_prd_info_1d` — **딜·옵션 단위라 dedupe 필수** |
| `is_display == 1` 필터 | 진열 상품만 — 커버리지 계산의 분모 |
| `groupby("category").size()` | 카테고리별 노출·클릭 분포 → 추천 다양성 지표 |

그리고 이번에 나온 세 함정이 전부 **실제 규칙으로 존재**합니다: 행 부풀림(§7-1), dtype(§7-5), 정렬 안정성(No.12·14). 문제를 풀면서 만난 것들이 우연이 아니라, **pandas로 데이터를 다루면 반드시 밟는 자리**라는 뜻이에요.

## 복습 체크리스트

- [ ] `groupby().agg()` 결과의 그룹 키는 어디에 있는가 — `reset_index()` / `as_index=False`
- [ ] `reset_index()`와 `reset_index(drop=True)`의 차이
- [ ] `drop_duplicates()`가 지우는 것은 무엇인가 — `subset=`을 언제 쓰는가
- [ ] 조인 전에 "이 키가 유일한가"를 확인했는가 / 조인 전후 행 수를 찍었는가
- [ ] pandas `sort_values` 기본 정렬은 안정인가 — 동점 순서를 보장하려면
- [ ] `df.컬럼명` 대신 `df["컬럼명"]`을 쓰는 이유 (`d.size` 사례)
- [ ] `size()` / `count()` / `nunique()`가 각각 세는 것
- [ ] `merge(how=..., indicator=True)`로 무엇을 진단할 수 있는가
- [ ] BQ `to_dataframe()`의 `Int64`·`Decimal`을 차트 전에 어떻게 처리하는가
