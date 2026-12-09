# No.15 — 클릭 로그 × 상품 마스터 집계 (pandas 입문)

**난이도**: ⭐⭐⭐
**주제**: `merge` · `groupby` · 불리언 마스크 · `drop_duplicates`
**소요 예상**: 30~40분
**앞 문제 연결**: No.07·08에서 dict로 하던 집계를 **DataFrame으로**. No.12의 불리언 마스크가 그대로 쓰입니다.

> **Phase 3 후반 — pandas 시작.** numpy는 "숫자 행렬", pandas는 "이름 붙은 표"입니다.
> BQ 조회 결과(`to_dataframe()`)가 정확히 이 모양으로 들어옵니다.

---

## 문제

클릭 로그와 상품 마스터를 받아, **카테고리별 클릭 수**를 집계하는 `category_click_counts`를 완성하세요.

## 입력

**`logs_df`** — 클릭 로그 (한 행 = 클릭 1회)

| user_id | content_no |
|---|---|
| u1 | P1 |
| u1 | P2 |
| … | … |

**`items_df`** — 상품 마스터

| content_no | category | is_display |
|---|---|---|
| P1 | 과일 | 1 |
| P1 | 과일 | 1 |
| … | … | … |

⚠️ **`items_df`의 `content_no`는 유일하지 않습니다.** 실제 상품 마스터(`core_prd_info_1d`)가 **딜·옵션 단위**라 같은 상품이 여러 행으로 들어오거든요.

## 출력

**DataFrame** — 컬럼 `category`, `n_clicks`

- `n_clicks` **내림차순**, 동점이면 `category` **오름차순**
- 인덱스는 0부터 다시 매긴다

## 규칙

1. `items_df`에 없는 상품의 클릭은 **제외**한다
2. `is_display == 1`인 상품의 클릭만 센다
3. `n_clicks`는 **클릭 횟수**(로그 행 수)다 — 유저 수가 아니다
4. 입력 DataFrame을 **바꾸지 않는다**

## 예시

```python
logs_df = pd.DataFrame({
    "user_id":    ["u1", "u1", "u2", "u2", "u3", "u3", "u4", "u4", "u5"],
    "content_no": ["P1", "P2", "P1", "P3", "P4", "P2", "P5", "P5", "P5"],
})

items_df = pd.DataFrame({
    "content_no": ["P1", "P1", "P2", "P3", "P3", "P5"],   # ← P1, P3 중복
    "category":   ["과일", "과일", "유제품", "과일", "과일", "채소"],
    "is_display": [1,     1,      1,        0,      0,      1],
})

category_click_counts(logs_df, items_df)
```

```
  category  n_clicks
0       채소         3
1       과일         2
2      유제품         2
```

**따라가 보기**:
```
P4 → items_df에 없음            → 규칙 1로 제외 (u3의 클릭 1건)
P3 → is_display = 0             → 규칙 2로 제외 (u2의 클릭 1건)
남은 클릭:  P1×2(과일) · P2×2(유제품) · P5×3(채소)
정렬:      채소(3) > 과일(2) = 유제품(2) → 동점은 category 오름차순 → 과일 먼저
```

---

## 힌트

### 새 도구

**① `merge` — 두 표를 키로 붙이기 (SQL의 JOIN)**

```python
logs_df.merge(items_df, on="content_no", how="inner")
```

- `on` — 어떤 컬럼으로 맞출지
- `how` — `"inner"`(양쪽에 다 있는 것만) / `"left"`(왼쪽은 다 남김) / `"outer"` / `"right"`
- 규칙 1이 `how`를 정합니다

**② 불리언 마스크 — No.12에서 numpy로 했던 그것**

```python
df[df["is_display"] == 1]        # 조건이 True인 행만
```

numpy의 `arr[mask]`와 **똑같은 문법**입니다. 대상이 배열에서 표로 바뀐 것뿐이에요.

**③ `groupby` + `size` — No.07·08의 dict 집계를 한 줄로**

```python
df.groupby("category").size()
# category
# 과일     2
# 유제품    2
# dtype: int64      ← Series (인덱스가 category)
```

결과가 **Series**라 컬럼이 하나뿐입니다. `category`를 **컬럼으로 되돌리려면**:

```python
df.groupby("category").size().reset_index(name="n_clicks")
#   category  n_clicks
# 0       과일         2
```

**④ 여러 기준 정렬 — No.02의 다중 기준 정렬**

```python
df.sort_values(["a", "b"], ascending=[False, True])
```

정렬하면 인덱스가 뒤죽박죽 남습니다. 0부터 다시 매기려면 `.reset_index(drop=True)`.
(`drop=True`가 없으면 옛 인덱스가 **컬럼으로 튀어나옵니다** — 직접 해보세요)

### 진행 순서

```
1) items_df 정리   ← 여기가 이번 문제의 진짜 함정입니다
2) merge           규칙 1
3) 마스크           규칙 2
4) groupby+size    규칙 3
5) 정렬+인덱스      출력 형식
```

### 막히면

- **한 단계마다 결과를 `print`하고 `len(df)`(행 수)를 찍으세요.** shape을 찍던 습관의 pandas 버전입니다
- 1단계를 건너뛰고 2단계로 가면 **에러 없이 답이 틀립니다.** 그 상태의 행 수와 정답의 행 수를 비교해보면 무슨 일이 일어났는지 보입니다
- 규칙 4(원본 보존)는 pandas에서 대체로 저절로 됩니다. `merge`·`drop_duplicates`·마스크 전부 **새 DataFrame을 만들거든요**

### 실행

```bash
cd /Users/inhye.seok/projects/personal-dev/python-daily/15_pandas-merge-groupby_20260902
uv run python solution.py
```

> 코멘트에서 공개할 것: ① 행 부풀림이 왜 **조용히** 틀리는지, 실무에서 어떻게 드러나는지 ② `size()` vs `count()` vs `nunique()` — 세 개가 다른 값을 준다 ③ `merge`의 `how` 4종을 언제 쓰나 + `indicator=True` ④ BQ `to_dataframe()`이 주는 **`Int64`·`Decimal` dtype 함정** (실무에서 차트가 터지는 원인).
