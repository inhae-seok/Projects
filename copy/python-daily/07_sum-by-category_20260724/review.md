# No.07 리뷰 — 카테고리별 매출 합산 (복습: 누적 패턴 A/B)

**결과**: 정답 ✅ (3/3 케이스 통과)
**핵심 배울 점**: 누적 패턴 뼈대는 하나 — 바뀌는 건 "채우는 방법"뿐 (`+1` → `+amount`)
**성장 포인트**: No.01의 `get(k, 0)` 패턴을 힌트 없이 그대로 재사용. 빈 리스트 입력도 별도 분기 없이 자연스럽게 `{}`가 나온다는 걸 이해하고 넘어감.

## 제출 풀이

```python
def sum_by_category(records: list[tuple[str, int]]) -> dict[str, int]:
    result = {}
    for product, price in records:
        result[product] = result.get(product, 0) + price

    return result
```

실행 결과:
```
{'과일': 1500, '정육': 3000}
{}
{'유제품': 2000}
```

## 짚은 점

### 1. 변수명이 데이터를 배신하고 있다 (유일한 개선점)

동작은 완벽한데, `product` / `price`가 실제 담기는 값과 다릅니다.

- 이 튜플은 `(카테고리, 매출액)` → `product`가 아니라 **category**, `price`(단가)가 아니라 **amount**(합산 대상 금액)
- 지금은 3줄짜리라 바로 보이지만, 함수가 20줄 넘어가면 `price`를 보고 "단가니까 수량을 곱해야 하나?"로 잘못 읽습니다.

```python
for category, amount in records:
    result[category] = result.get(category, 0) + amount
```

**WHY**: 변수명은 주석보다 강한 문서입니다. 주석은 안 고쳐도 코드가 돌지만, 틀린 변수명은 다음에 읽는 사람(대개 3개월 뒤의 나)의 판단을 직접 바꿔놓습니다. 짧은 코드보다 **읽어서 오해가 없는 코드**가 기준.

### 2. 잘한 점 — 빈 입력에 분기를 넣지 않았다

`if not records: return {}` 같은 방어 코드를 안 쓴 게 맞습니다. 반복문이 0번 도는 게 곧 빈 딕셔너리 반환이라, 분기는 중복입니다. 입문자가 흔히 넣는 군더더기를 피했습니다.

## 더 나은 방법 (예고했던 defaultdict 공개)

### 대안 A — `defaultdict(int)`

```python
from collections import defaultdict

def sum_by_category(records: list[tuple[str, int]]) -> dict[str, int]:
    result = defaultdict(int)
    for category, amount in records:
        result[category] += amount      # get(...) 없이 바로 +=
    return dict(result)                 # 순수 dict로 돌려주고 싶으면 감싼다
```

- `defaultdict(int)` = "없는 키를 읽으면 `int()` 즉 `0`을 자동으로 만들어 둔다" → `get(k, 0)`이 사라짐
- `dict(result)`로 감싸는 이유: defaultdict는 **없는 키를 조회만 해도 그 키가 생겨버립니다**. 반환 후 호출부에서 `result["없는카테고리"]`를 찍으면 조용히 0이 추가됨. 결과를 밖으로 내보낼 땐 dict로 굳히는 습관이 안전합니다.

### 대안 B — `Counter`도 합산에 쓸 수 있다

```python
from collections import Counter

result = Counter()
for category, amount in records:
    result[category] += amount     # {'과일': 1500, '정육': 3000}
```

Counter는 "개수 세기 전용"이 아니라 **값이 숫자인 dict**입니다. 대신 함정 하나:

```python
Counter(dict(records))   # {'정육': 3000, '과일': 500}  ← 누적 안 됨!
```

`dict(records)`가 만들어질 때 같은 키는 **마지막 값으로 덮어써지기** 때문입니다. 튜플 리스트를 한 방에 넘기는 지름길은 없고, 누적은 반드시 루프(또는 아래 대안 C)를 거칩니다.

### 어떤 걸 쓰나

| 상황 | 선택 |
|------|------|
| 짧은 함수, import 늘리기 싫을 때 | `get(k, 0)` ← **지금 풀이. 기본값으로 충분** |
| 누적 로직이 여러 줄/여러 군데 | `defaultdict(int)` |
| 합산 후 `most_common()` 같은 랭킹까지 이어질 때 | `Counter` |

셋 다 정답입니다. `get(k, 0)`을 "덜 좋은 방법"으로 오해하지 마세요 — import 없이 표준 dict만 쓰는 게 오히려 읽기 쉬운 경우가 많습니다.

## 추천 시스템 연결점

이 패턴이 model-hub·마케팅 개인화에서 그대로 나오는 곳:

- **카테고리별 유저 선호도 집계** — `(user, category, click)` 로그를 돌며 `pref[category] += weight`. 유저 프로필 피처의 원형입니다.
- **후보 스코어 합산** — 한 상품이 여러 소스(collab / twotower / rule-based)에서 추천될 때, `score_sum[content_no] += source_score`로 합쳐 최종 랭킹을 냅니다. `+1`이 `+score`로 바뀐 것뿐, 지금 푼 문제와 완전히 같은 뼈대.
- 실제 코드에서는 이 루프가 `df.groupby("category")["amount"].sum()`(pandas)로 한 줄이 되는데, **Phase 3에서 groupby를 배울 때 "아 이 루프를 대신해주는 거구나"로 연결**됩니다. 지금 손으로 짜본 게 그때 이해의 기반이 됩니다.

## 복습 체크리스트

- [ ] 누적 뼈대 4단계(빈 그릇 → 순회 → 채우기 → 반환)를 안 보고 쓸 수 있다
- [ ] `get(k, 0)` / `defaultdict(int)` / `Counter` 세 방법의 차이와 선택 기준을 말할 수 있다
- [ ] `defaultdict`를 반환할 때 `dict()`로 감싸는 이유를 설명할 수 있다
- [ ] `Counter(dict(records))`가 누적되지 않는 이유(키 덮어쓰기)를 설명할 수 있다
- [ ] 변수명을 데이터의 실제 의미에 맞춰 짓는다 (`price` → `amount`)
