# No.09 리뷰 — 최다 매출 카테고리 (복습 세트 마지막)

**결과**: 정답 ✅ (4/4 케이스 통과, 동점 케이스 포함)
**핵심 배울 점**: `max(d, key=d.get)` — **함수를 괄호 없이 값처럼 넘긴다**는 첫 경험. `max`는 동점 시 먼저 만난 것을 남기고, dict는 삽입 순서를 지키므로 "동점 → 먼저 등장" 요구가 저절로 충족된다.
**성장 포인트**: No.08 피드백이었던 **import를 파일 상단으로** 이동 적용. `defaultdict(int)` + `+=`로 누적 패턴을 힌트 없이 재현. 빈 입력 가드도 스스로 넣음.

## 제출 풀이

```python
from collections import defaultdict


def top_category(records: list[tuple[str, int]]) -> str | None:
    counts = defaultdict(int)
    for category, price in records:
        counts[category] += price

    if counts:
        result = max(counts, key=counts.get)
    else:
        result = None
    return result
```

실행 결과:
```
정육
과일
None
과일     ← 동점 → 먼저 등장한 과일
```

## 짚은 점

### 1. 변수명 — 두 번째 지적입니다 (No.07과 같은 지점)

```python
counts = defaultdict(int)          # 세는 게 아니라 "합계"를 담는다 → totals
for category, price in records:    # 단가가 아니라 "매출액"       → amount
```

No.07에서도 `price` → `amount`를 짚었는데 같은 이름이 다시 나왔습니다. 반복되는 걸 보니 습관에 가까운 것 같아, **체크리스트 항목으로 굳혀두시길 권합니다**: *"루프 변수를 쓰기 전에, 이 자리에 실제로 들어오는 값이 뭔지 한 번 말로 해보기."*

`counts`는 특히 위험합니다. 개수와 금액은 **단위가 다른데** 이름은 개수를 주장하고 있어서, 나중에 "평균 = counts / len" 같은 잘못된 계산을 유도합니다. 값이 틀리는 게 아니라 **읽는 사람의 판단이 틀립니다.**

```python
totals = defaultdict(int)
for category, amount in records:
    totals[category] += amount
```

### 2. `if / else`보다 **가드 절(early return)**

```python
if counts:
    result = max(counts, key=counts.get)
else:
    result = None
return result
```

동작은 정확합니다. 다만 `result`라는 임시 변수가 "값을 담았다가 그대로 돌려주기"만 하고 사라집니다. 예외 상황을 위에서 먼저 쳐내면 3줄이 사라집니다.

```python
def top_category(records: list[tuple[str, int]]) -> str | None:
    if not records:          # 예외를 먼저 처리하고 나가버린다
        return None

    totals = defaultdict(int)
    for category, amount in records:
        totals[category] += amount

    return max(totals, key=totals.get)
```

**WHY**: 이걸 **가드 절(guard clause)** 이라고 합니다. 함수 본문의 나머지를 "정상 케이스"만 생각하며 읽을 수 있게 되어 중첩이 줄어듭니다. 코딩 스타일 규칙의 "중첩 3단계 이내 — early return 패턴"이 이 이야기예요.

`if not records`(입력 검사)와 `if not totals`(결과 검사) 중 어느 쪽이든 맞습니다. 다만 **비어 있을 때 뒤 작업을 아예 안 하는 게 낫다**는 점에서 입력 검사가 조금 더 직접적입니다.

### 3. 방어 코드가 이번엔 왜 필요했나

No.07·08에서는 "빈 입력 분기를 안 넣은 게 잘했다"고 했는데 이번엔 반대입니다. 기준은 이것:

| | 빈 입력일 때 | 분기 필요? |
|---|---|---|
| No.07·08 | 루프가 0번 돌고 빈 `{}` 반환 → **원하는 답과 같음** | 불필요 (중복) |
| No.09 | `max()`가 빈 것을 받으면 **`ValueError` 발생** | **필요** |

"방어 코드는 항상 넣는다/안 넣는다"가 아니라, **그냥 뒀을 때 원하는 답이 나오는지**로 판단합니다. `max`는 "가장 큰 것"을 물었는데 후보가 없으면 답할 수 없으니 에러를 냅니다 — 합리적인 설계고, 그래서 우리가 `None`이라는 답을 대신 정해주는 겁니다.

## 약속했던 4가지 공개

### ① `d.get` — 괄호가 없는 이유 (이번의 핵심 개념)

```python
max(counts, key=counts.get)      # ✅ 괄호 없음
max(counts, key=counts.get())    # ❌ TypeError
```

`counts.get`은 **함수 그 자체**이고, `counts.get("과일")`은 **함수를 실행한 결과(1500)** 입니다. 괄호가 "실행해라"라는 명령이에요.

`max`에게 필요한 건 결과값이 아니라 **"키를 하나 줄 테니 비교할 숫자로 바꿔주는 도구"** 입니다. 그래서 도구 자체를 넘기고, `max`가 내부에서 키마다 알아서 호출합니다.

```python
max(counts, key=counts.get)
# max가 내부에서 하는 일 (개념적으로):
#   "과일" → counts.get("과일") → 1500
#   "정육" → counts.get("정육") → 3000   ← 제일 큼
#   → "정육" 반환 (값이 아니라 '키'를 돌려준다는 점 주의)
```

`counts.get()`이라고 쓰면 `max`에 넘기기도 전에 그 자리에서 실행되는데, 인자가 없어서 `TypeError`가 납니다.

**함수를 값처럼 넘긴다** — 파이썬에서 아주 자주 쓰이는 개념이고, `sorted(key=...)`, `map`, pandas의 `apply`, `df.groupby().agg()`가 전부 같은 원리입니다. `lambda`도 결국 "그 자리에서 만든 이름 없는 함수를 값으로 넘기는" 문법이에요.

```python
max(counts, key=lambda c: counts[c])   # 위와 완전히 같은 뜻
```

`counts.get`으로 되는 경우엔 굳이 lambda를 쓰지 않는 게 짧고 읽기 쉽습니다.

### ② `max`의 동점 규칙 — 제약 2번이 저절로 충족된 이유

`max`는 앞에서부터 훑으며 **"지금까지 제일 큰 것보다 *더* 커야" 교체**합니다. 같으면 교체하지 않아요. 결과적으로 **동점이면 먼저 만난 쪽이 남습니다.**

여기에 No.08에서 배운 **dict는 키 삽입 순서를 지킨다**가 결합됩니다.

```
입력 순서:  과일 → 정육
totals:    {'과일': 3000, '정육': 3000}    ← 이 순서가 보장됨
max 순회:   과일(3000) 채택 → 정육(3000) 안 더 큼 → 유지
결과:       '과일'                          ← 요구사항 그대로
```

두 성질이 맞물려 **동점 처리 코드를 한 줄도 안 썼는데 만족**된 겁니다. 다만 이건 "우연히 통과"가 아니라 **양쪽 다 보장된 동작**이라 믿고 써도 됩니다. (`set`으로 만들었다면 무너졌을 지점 — 지난 노트와 이어집니다.)

### ③ `Counter.most_common(1)`의 함정

```python
from collections import Counter
Counter(totals).most_common(1)      # [('정육', 3000)]  ← 리스트 안의 튜플
Counter(totals).most_common(1)[0][0]  # '정육'
```

- 반환이 **문자열이 아니라 `[(키, 값)]`** 이라 `[0][0]`을 붙여야 합니다. 이 인덱싱 두 겹이 읽기 나쁩니다.
- **빈 경우 `[]`가 나와서 `[0][0]`이 `IndexError`** — 결국 가드가 또 필요합니다.
- 내부적으로 **전체를 정렬**합니다(O(n log n)). 1등 하나만 필요한데 전체 순위를 매기는 셈이라, 한 번만 훑는 `max`(O(n))가 더 알맞습니다.
- 동점 규칙은 No.02에서 다룬 대로 별도 확인이 필요합니다.

→ **1등 하나면 `max`, 상위 N개면 `sorted`/`most_common`.** 문제 4번 제약이 "정렬 쓰지 말 것"이었던 이유입니다.

### ④ 값 + 이름 두 기준으로 골라야 할 때

"동점이면 **이름 오름차순**"처럼 규칙이 바뀌면 `d.get`으로는 안 되고 `lambda`로 튜플을 만듭니다.

```python
# 매출 내림차순, 동점이면 이름 오름차순 → 첫 번째
sorted(totals.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]
```

- **튜플 비교는 앞에서부터** — 첫 원소가 같을 때만 두 번째를 봅니다. 그래서 `(-매출, 이름)`이 "매출 내림차순, 동점 시 이름 오름차순"이 됩니다.
- 숫자는 `-`로 뒤집을 수 있지만 **문자열은 뒤집을 수 없어서** 두 기준의 방향이 다르면 `reverse=True` 대신 이 `-` 트릭을 씁니다. (No.02에서 다룬 그 패턴)
- 이 경우는 `max`로 표현하기 번거로워지므로 `sorted`가 낫습니다 — **규칙이 복잡해지면 도구를 바꾼다.**

## 추천 시스템 연결점

- **유저 피처**: "이 유저가 가장 많이 산 카테고리"는 개인화 추천의 대표적 유저 프로필 피처입니다. 지금 짠 함수가 그 원형이에요.
- **`key=` 인자**: 앞으로 계속 만납니다. 추천 후보를 스코어로 정렬(`sorted(candidates, key=lambda c: -c.score)`), 다중 기준 랭킹(스코어 → 신선도 → 가격), pandas의 `apply`·`agg`가 전부 "함수를 값으로 넘기는" 같은 문법입니다.
- **`max` vs `sorted`**: 실제 추천은 "1등"이 아니라 "top-k"라 `sorted`(또는 `heapq.nlargest`)를 훨씬 자주 씁니다. 다만 **1등 하나면 정렬하지 않는다**는 감각은 대용량 후보를 다룰 때 실제 비용 차이로 이어집니다.

## 복습 체크리스트

- [ ] `key=d.get`에 괄호를 붙이지 않는 이유를 설명할 수 있다 (함수 자체 vs 실행 결과)
- [ ] `max(d, key=d.get)`이 **값이 아니라 키**를 반환한다는 걸 안다
- [ ] `max`의 동점 규칙 + dict 순서 보장 = "먼저 등장한 것" 임을 설명할 수 있다
- [ ] 방어 코드 판단 기준: "그냥 뒀을 때 원하는 답이 나오는가"
- [ ] 가드 절(early return)로 중첩과 임시 변수를 줄인다
- [ ] 1등 하나면 `max`, 상위 N개면 `sorted` — 도구를 목적에 맞게 고른다
- [ ] 두 기준 정렬은 `key=lambda kv: (-kv[1], kv[0])` 튜플로 표현한다
- [ ] **(반복 지적)** 변수를 쓰기 전에 "이 자리에 실제로 들어오는 값"을 말로 확인한다
