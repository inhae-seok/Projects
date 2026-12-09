# No.11 리뷰 (3차·최종) — 유저별 추천 카드 만들기 (Phase 1 종합 복습)

**결과**: 정답 ✅ — 규칙 1~7 전부 통과. 추가 엣지 케이스 6종도 전부 통과.
**핵심 배울 점**: `.get(k, 기본값)`은 "없으면 기본값"이지 "없으면 제외"가 아니다. 필터를 붙이면 두 번째 인자가 죽는다.
**성장 포인트**: 2차에서 지적한 3건(파라미터 섀도잉 / `if item in scores` / `item[1]`)을 **한 번에 전부 정확히** 고쳤습니다. 특히 `scores`를 덮어쓰던 자리에 `user_collections_score`라는 **새 이름을 만든 것**이 이번 라운드의 핵심 교정입니다.

## 제출 풀이

```python
user_collections = defaultdict(list)
for user, item in logs:
    user_collections[user].append(item)

user_collections = {k: list(dict.fromkeys(v)) for k, v in user_collections.items()}

result = defaultdict(list)
for user, items in user_collections.items():
    user_collections_score = [(item, scores.get(item, 0)) for item in items]
    user_collections_score = sorted(user_collections_score, key=lambda x: -x[1])

    result[user] = [(order + 1, item[0]) for order, item in enumerate(user_collections_score)][:n]
return dict(result)
```

실행 결과 — 3개 테스트 전부 기대값과 일치:

```
{'u1': [(1, '딸기'), (2, '수박')], 'u2': [(1, '우유')]}
{'u1': [(1, '딸기'), (2, '수박'), (3, '사과')], 'u2': [(1, '우유')]}
{}
```

## 추가 검증 (문제에 없던 엣지 케이스)

문제의 테스트 3개만으로는 못 잡는 것들을 따로 돌려봤습니다. **전부 통과**입니다.

| 케이스 | 왜 확인했나 | 결과 |
|---|---|---|
| 유저 ID `"m_uuid_abc"` (2글자 아님) | 1차 버그가 **키가 우연히 2글자라** 숨었던 조건 | `{'m_uuid_abc': [(1,'딸기'), (2,'사과')]}` ✅ |
| `scores = {}` (전부 0점 동점) | 안정 정렬이 실제로 클릭 순서를 지키는가 | `[(1,'a'), (2,'b'), (3,'c')]` ✅ 클릭 순서 유지 |
| 동점 3개 (`c` → `a` → `b` 클릭) | 사전순이 아니라 **클릭순**인가 | `[(1,'c'), (2,'a'), (3,'b')]` ✅ |
| `n = 0` | 슬라이싱이 터지지 않는가 | `{'u1': []}` ✅ |
| 호출 후 원본 `logs`·`scores` | 파라미터 훼손 여부 (2차 버그의 잔재) | 그대로 유지 ✅ |

> 이렇게 **"이 코드가 틀릴 수 있는 조건"을 스스로 만들어 돌려보는 것**이 테스트를 짜는 감각입니다. 문제에 주어진 예시만 통과시키면, 그 예시가 우연히 가려주던 버그(1차의 2글자 키)를 영영 못 봅니다.

### 하나만 — `n`이 음수면

```python
build_recommendations([("u1","a"),("u1","b")], {"a":1,"b":2}, -1)
# → {'u1': [(1, 'b')]}     '추천 -1개'인데 1개가 나온다
```

`[:n]`은 음수를 "뒤에서 n개 제외"로 해석합니다. 에러가 아니라 **그럴듯한 답**이 나오는 게 위험한 지점입니다. 문제 스펙 밖이라 감점 사항은 아니지만, 실무 함수라면 `if n <= 0: return {}` 같은 가드가 들어갈 자리입니다 — API에서 `top_k`를 파라미터로 받는 순간 실제로 마주칩니다.

## 남은 다듬기 (동작은 정답, 읽기의 문제)

### ① `result = defaultdict(list)` — 세 번째 지적

`result[user] = ...`는 **직접 대입**입니다. defaultdict의 유일한 이점인 "없는 키 자동 생성"을 한 번도 쓰지 않습니다. 마지막의 `dict(result)`는 그걸 되돌리는 작업이고요.

```python
result = {}          # 이렇게 시작하면 dict(result) 변환도 불필요
```

세 번 반복된 지적이라 **판단 기준을 문장으로 못 박아 두시길 권합니다**:

> `defaultdict`는 `d[k].append(...)` / `d[k] += ...`처럼 **키가 있는지 모른 채 값에 접근**할 때만. `d[k] = ...` 대입만 하면 평범한 `{}`.

이 기준으로 보면 이 코드에서 defaultdict가 맞는 자리는 위쪽 `user_collections` **하나뿐**입니다 (거기선 `.append`를 하니까).

### ② `[:n]`이 `enumerate` 뒤에 있다

결과는 같습니다(순위가 1부터 순서대로라 앞 n개가 곧 1~n위). 다만 **1000개 후보 중 3개를 뽑을 때 997개에 헛수고로 번호를 붙입니다.** 규칙 6도 "상위 n개만 남기고 → 순위를 매긴다" 순서고요. **코드가 규칙 문장과 같은 순서로 읽히면** 나중에 규칙이 바뀔 때 어디를 고칠지 바로 보입니다.

### ③ `order + 1` → `enumerate(..., start=1)`

No.06에서 배운 인자입니다. 그리고 이걸 쓰면 한 단계 더 나갑니다 — **`enumerate`가 만드는 것이 이미 `(순번, 원소)` 튜플**이라, 상품명만 있는 리스트를 넘기면 컴프리헨션 자체가 사라집니다.

```python
list(enumerate(["딸기", "수박"], start=1))
# → [(1, '딸기'), (2, '수박')]        ← 최종 출력 형태 그대로
```

### ④ `user_collections`가 두 가지 타입을 오간다

`defaultdict` → (재할당) → 일반 `dict`. 동작하지만 디버깅할 때 "이 시점의 이 변수는 어느 쪽?"을 계속 되짚게 됩니다. 단계마다 이름을 나누세요: `clicks_by_user` → `unique_by_user`.

### ⑤ `{k: ... for k, v in ...}` — `k`, `v`는 이름이 아니다

`user`, `items`처럼 실제 값을 말하는 이름을 쓰세요. 바로 아래 for문에서는 `user, items`로 잘 쓰셨는데 컴프리헨션에서만 `k, v`로 돌아갔습니다. **짧은 줄일수록 이름이 유일한 설명**이라 오히려 더 중요합니다.

### ⑥ `(상품, 점수)` 짝을 만들 필요가 없다

최종 출력에 점수가 남지 않으니, 점수는 **정렬할 때만** 필요합니다. 정렬 key 안에서 꺼내 쓰면 중간 리스트가 통째로 사라집니다.

```python
sorted(unique_items, key=lambda it: -scores.get(it, 0))
```

그리고 이게 단순히 짧아지는 문제가 아닙니다 — **튜플을 안 만들면 `item[0]`/`item[1]`을 틀릴 자리가 없어집니다.** 2차의 버그 ③이 구조적으로 발생 불가능해지는 것이죠.

> 좋은 설계는 실수를 고치는 게 아니라 **실수할 자리를 없앱니다.**

## 더 나은 방법

### A안 — 한 함수, 중간 자료구조 없이

```python
def build_recommendations(logs, scores, n):
    clicks_by_user = defaultdict(list)
    for user, item in logs:
        clicks_by_user[user].append(item)

    result = {}
    for user, items in clicks_by_user.items():
        unique_items = list(dict.fromkeys(items))                              # 규칙 2
        top_items = sorted(unique_items, key=lambda it: -scores.get(it, 0))[:n]  # 규칙 3·4·5·6
        result[user] = list(enumerate(top_items, start=1))                     # 규칙 6
    return result
```

제출본과 **모든 케이스에서 출력이 동일**함을 확인했습니다. 규칙 7(빈 logs)은 가드 절 없이도 만족됩니다 — 루프가 0바퀴 돌면 `result`는 `{}`니까요. (가드 절을 쓰는 것도 틀리지 않습니다. "빈 입력은 빈 출력"을 **의도적으로 보장한다**는 선언이 되니까요.)

### B안 — 함수를 쪼갠 버전 (권장)

```python
def _group_clicks_by_user(logs):
    clicks_by_user = defaultdict(list)
    for user, item in logs:
        clicks_by_user[user].append(item)
    return clicks_by_user


def _rank_items(items, scores, n):
    unique_items = list(dict.fromkeys(items))
    top_items = sorted(unique_items, key=lambda it: -scores.get(it, 0))[:n]
    return list(enumerate(top_items, start=1))


def build_recommendations(logs, scores, n):
    return {user: _rank_items(items, scores, n)
            for user, items in _group_clicks_by_user(logs).items()}
```

**쪼개는 값어치는 테스트에서 나옵니다.** 유저 dict를 만들 필요 없이 한 줄로 확인됩니다:

```python
_rank_items(["사과", "딸기", "사과", "우유"], {"딸기": 30}, 2)
# → [(1, '딸기'), (2, '사과')]     중복제거·0점·정렬·top-k를 한 번에 검증
```

이번에 나왔던 버그 3개가 **전부 `_rank_items` 안에서 발생**했다는 점을 보세요. 쪼갰다면 전체를 돌리지 않고 이 한 줄로 잡혔습니다.

**쪼개는 기준**(2차에서 약속했던 ②): 줄 수가 아니라 **"한 문장으로 이름 붙일 수 있는가"**.

| 덩어리 | 한 문장 | 함수로? |
|---|---|---|
| 로그 → 유저별 목록 | "로그를 유저별로 묶는다" | ✅ |
| 상품 목록 → 순위 카드 | "점수로 정렬해 상위 n개에 순위를 매긴다" | ✅ |
| `list(dict.fromkeys(items))` | "중복 제거" | ❌ 이름이 코드보다 길다 |

## 추천 시스템 연결점

이 함수는 **Retrieval → dedup → Ranking → Post-processing** 파이프라인의 축소판입니다.

| 이번 코드 | 실제 파이프라인 |
|---|---|
| 유저별 클릭 상품 모으기 | **Retrieval** — 최근 조회/구매 기반 후보 생성 (실제로는 임베딩 ANN 검색) |
| `dict.fromkeys` 중복 제거 | **dedup** — 여러 retriever가 낸 후보 병합 |
| `scores.get(...)`로 정렬 | **Ranking** — 실제로는 LightGBM·reranker 모델 점수 |
| `[:n]` + 순위 부여 | **Post-processing** — top-k 자르기, 응답 페이로드 구성 |
| 없으면 0점 | **결측 처리** — 점수 없는 후보(신상품)를 죽일지 살릴지 |

2차에서 `if item in scores`로 **없는 상품을 버렸던 것**이 실무에서 가장 값비싼 종류의 버그입니다. 에러가 안 나고, 추천이 여전히 나오고, 다만 신상품이 조용히 사라집니다. FS `is_displayed`가 하루 늦어 신상품이 후보에서 빠졌던 이슈와 같은 모양이에요. 이번에 그 줄을 지운 것이 이 문제의 실전 교훈입니다.

**안정 정렬**도 그대로 이어집니다. 파이썬 `sorted`에서 공짜로 얻던 성질이 `np.argsort`(기본 quicksort)와 `pandas.sort_values`(기본 quicksort)에서는 **`kind="stable"`을 명시해야** 유지됩니다. No.12에서 이미 만났고, Phase 3에서 다시 만납니다.

## 복습 체크리스트

- [ ] `.get(k, 기본값)`과 `if k in d` 필터를 함께 쓰지 않았는가 (둘은 정반대 의도)
- [ ] 함수 파라미터 이름에 재할당하지 않았는가
- [ ] `defaultdict`를 쓴 이유가 `.append`/`+=`인가 — 대입만 하면 `{}`
- [ ] `[:n]`을 순위 부여 **전에** 했는가
- [ ] `enumerate(..., start=1)`만으로 `(순위, 원소)` 리스트가 나온다는 걸 아는가
- [ ] 변수명이 `k`, `v`가 아니라 실제 값을 말하는가
- [ ] 문제에 없던 엣지 케이스를 스스로 만들어 돌려봤는가
- [ ] "안정 정렬"을 한 문장으로 설명할 수 있는가 / numpy·pandas에서 왜 명시해야 하는가

---

<br>

# (아카이브) 2차 리뷰

# No.11 리뷰 (2차) — 유저별 추천 카드 만들기 (Phase 1 종합 복습)

**결과**: 재도전 (규칙 1·2·3·4·7 통과 / 규칙 5·6에 버그 3건 — 전부 **에러 없이 조용히** 틀림)
**핵심 배울 점**: **파라미터 이름을 루프 안에서 재할당하지 않는다.** `scores`를 덮어쓰는 순간, 다음 유저부터 원본 dict가 사라진다.
**성장 포인트**: 1차의 최대 버그였던 `for k, v in d:`(`.items()` 누락)를 **두 곳 모두 정확히** 고쳤습니다. 모듈명 `collections`도 `user_collections`로 바꿨습니다. 그리고 **규칙 3·4(정렬 + 동점 처리)를 힌트 없이 통과**했습니다 — 1차에서 미도달이던 구간입니다.

## 제출 풀이

```python
user_collections = defaultdict(list)
for user, item in logs:
    user_collections[user].append(item)

user_collections = {k: list(dict.fromkeys(v)) for k, v in user_collections.items()}

result = defaultdict(list)
for user, items in user_collections.items():
    scores = [(item, scores.get(item, 0)) for item in items if item in scores]   # ← ①②
    scores = sorted(scores, key=lambda x: -x[1])

    result[user] = [(order + 1, item[1]) for order, item in enumerate(scores)][:n]  # ← ③
return dict(result)
```

실행 결과:

```
{'u1': [(1, 30), (2, 30)], 'u2': []}          ← 기대: {'u1': [(1,'딸기'),(2,'수박')], 'u2': [(1,'우유')]}
{'u1': [(1, 30), (2, 30), (3, 10)], 'u2': []}
{}                                             ← 규칙 7 ✅
```

정렬 순서는 **맞았습니다**. 딸기·수박이 사과보다 앞이고, 동점인 딸기·수박이 클릭 순서를 지켰습니다. 남은 건 "무엇을 담을지"와 "누구를 남길지" 세 군데입니다.

## 짚은 점

### ① `scores = [...]` — 파라미터를 루프 안에서 덮어쓴다 (가장 중요)

`scores`는 함수가 **받은 인자**입니다. 루프 첫 바퀴에서 이 이름에 리스트를 대입하는 순간, 원본 dict는 사라집니다. 두 번째 유저부터는 `scores`가 **리스트**입니다.

```
[u1] 진입 시점 scores 타입: dict
[u1] 재할당 후 scores: [('사과', 10), ('딸기', 30), ('수박', 30)]
[u2] 진입 시점 scores 타입: list      ← 원본이 사라졌다
[u2] 재할당 후 scores: []
```

그래서 `u2`가 빈 리스트가 됩니다. `'우유' in [('사과',10), ...]` → 리스트 안에 그런 튜플이 없으니 `False`.

**왜 에러가 안 났나** — `in`은 dict에도 list에도 둘 다 동작하는 연산자이기 때문입니다. 타입이 바뀌어도 문법은 성립하고, 결과만 조용히 달라집니다. 1차의 `for k, v in d:`와 **정확히 같은 종류의 버그**입니다: *문법은 통과, 의미는 붕괴*.

> 규칙 하나로 만들어 두세요: **함수 파라미터 이름에는 절대 재할당하지 않는다.** 중간 결과에는 새 이름을 준다 (`scored_items`, `ranked` 등).

여기에 1차 리뷰 ④(같은 이름에 다른 타입 재할당 금지)가 그대로 재발했습니다. 이번엔 대상이 **파라미터**라 피해가 더 큽니다 — 지역변수는 그 함수 안에서만 헷갈리지만, 파라미터를 덮으면 **호출자가 넘긴 데이터 자체를 잃습니다.**

### ② `if item in scores` — 규칙 5를 정반대로 구현했다

규칙 5는 "`scores`에 없는 상품은 **0점으로 본다**"입니다. **버리라는 게 아닙니다.** `if item in scores`는 없는 상품을 결과에서 제외해 버립니다.

`scores.get(item, 0)`을 이미 쓰고 있으니 **필터가 아예 필요 없습니다.** `.get(key, 기본값)`의 존재 이유가 바로 "없어도 에러 내지 말고 기본값" 이거든요. 필터를 붙이면 `.get`의 두 번째 인자가 영원히 쓰이지 않는 죽은 코드가 됩니다.

```python
[(item, scores.get(item, 0)) for item in items]              # 없으면 0점 ✅
[(item, scores.get(item, 0)) for item in items if item in scores]   # 없으면 삭제 ❌
```

### ③ `item[1]` — 튜플의 어느 칸인지

`scores` 리스트의 원소는 `('사과', 10)` 형태입니다.

```
item[0] → ['사과', '딸기', '수박']   ← 상품명
item[1] → [10, 30, 30]              ← 점수
```

출력이 `(1, 30)`으로 나온 이유입니다. 최종 출력은 `(순위, **상품**)`이니 `item[0]`.

**이 실수를 구조적으로 막는 법**: 튜플을 인덱스로 꺼내지 말고 **풀어서 받으세요.** `enumerate`가 이미 `(순번, 원소)`를 주는데 그 원소가 또 튜플이라 2중 인덱싱이 된 상황입니다.

```python
for order, (item, score) in enumerate(scored_items, start=1):   # 이름으로 꺼내면 헷갈릴 수 없다
```

### ④ `[:n]`은 순위를 매기기 **전에**

지금은 `enumerate`로 전부 순위를 매긴 뒤 잘라냅니다. 결과는 같지만(순위가 1부터 순서대로라 앞 n개가 곧 1~n), **1000개 상품 중 3개를 뽑을 때 997개에 헛수고로 번호를 붙입니다.** 규칙 6도 "상위 n개만 남기고 → 순위를 매긴다" 순서입니다. 코드가 규칙 문장과 같은 순서로 읽히는 게 좋습니다.

### ⑤ `enumerate(..., start=1)` — No.06에서 배운 인자

`order + 1`도 동작하지만, `enumerate`에는 시작 번호 인자가 있습니다. `+1`이 코드 여기저기 흩어지면 어디선가 하나를 빠뜨립니다.

```python
list(enumerate(ranked, start=1))    # → [(1, '딸기'), (2, '수박')]
```

덤: `enumerate`가 만드는 것이 이미 `(순번, 원소)` 튜플이라, **`list()`만 씌우면 최종 출력 형태 그대로**입니다. 컴프리헨션조차 필요 없습니다.

### ⑥ `result = defaultdict(list)` — 1차 리뷰 ⑤ 재발

`result[user] = ...`는 **직접 대입**이라 defaultdict의 이점(없는 키 자동 생성)을 전혀 쓰지 않습니다. 마지막에 `dict(result)`로 되돌린 건 좋은 판단이지만, **애초에 `result = {}`로 시작하면 변환도 필요 없습니다.**

## 수정 지점 정리 (조립은 직접)

| 줄 | 지금 | 바꿀 방향 |
|---|---|---|
| `scores = [...]` | 파라미터 덮어쓰기 | 새 이름 (`scored_items` 등) |
| `if item in scores` | 없는 상품 삭제 | **삭제**. `.get(item, 0)`이 이미 처리 |
| `item[1]` | 점수를 담음 | `item[0]` 또는 `for order, (item, score) in ...` |
| `[...][:n]` | 전부 매긴 뒤 자름 | 자른 뒤 매기기 |
| `order + 1` | 수동 +1 | `enumerate(..., start=1)` |
| `result = defaultdict(list)` | 대입만 하는데 defaultdict | `result = {}` |

한 가지 더 — `(상품, 점수)` **짝을 만들 필요 자체가 없습니다.** 최종 출력에 점수가 남지 않으니 점수는 정렬할 때만 있으면 됩니다. 정렬 key 안에서 `scores.get(...)`을 꺼내 쓰면 중간 리스트가 사라지고 ①·③이 **동시에 발생 불가능**해집니다.

```python
ranked = sorted(unique_items, key=lambda it: -scores.get(it, 0))[:n]
```

> 좋은 설계는 실수를 고치는 게 아니라 **실수할 자리를 없앱니다.** 튜플을 안 만들면 `item[1]`을 틀릴 수 없고, 새 이름을 안 만들면 파라미터를 덮을 일이 없습니다.

## 약속했던 공개 ①~④

### ① 규칙 4가 저절로 되는 이유 — 정렬의 **안정성(stable sort)**

파이썬의 `sorted`/`list.sort`는 **안정 정렬**입니다: 정렬 키가 **같은** 원소들은 **원래 순서를 그대로 유지**합니다.

```python
sorted([('a',1), ('b',1), ('c',1), ('d',0)], key=lambda x: -x[1])
# → [('a', 1), ('b', 1), ('c', 1), ('d', 0)]     a·b·c 순서 그대로
```

`unique_items`가 이미 **첫 클릭 순서**이므로, 점수로만 정렬하면 동점 그룹 안에서는 클릭 순서가 보존됩니다. 규칙 4를 위한 코드가 한 줄도 필요 없던 이유입니다. No.08에서 dict 순서가 저절로 지켜졌던 것과 같은 계열 — **자료구조·도구가 이미 보장하는 성질을 알면 코드가 줄어듭니다.**

⚠️ 이 성질은 **numpy에는 없습니다.** No.12에서 본 `np.argsort`는 기본이 quicksort라 불안정합니다. 동점 순서를 지켜야 하면 `kind="stable"`을 명시해야 합니다. Phase 3~4에서 자주 물리는 지점입니다.

### ② 함수를 쪼개는 기준

줄 수가 아니라 **"한 문장으로 이름 붙일 수 있는가"** 입니다.

| 덩어리 | 한 문장 | 함수로 뺄까? |
|---|---|---|
| 로그 → 유저별 목록 | "로그를 유저별로 묶는다" | ✅ `group_clicks_by_user(logs)` |
| 상품 목록 → 순위 카드 | "상품을 점수로 정렬해 상위 n개에 순위를 매긴다" | ✅ `rank_items(items, scores, n)` |
| `dict.fromkeys` 한 줄 | "중복 제거" | ❌ 이름이 코드보다 길다 |

쪼개면 **테스트가 쉬워집니다.** `rank_items(["사과","딸기"], {...}, 2)`만 따로 돌려보면 이번 버그 ①②③이 전부 그 함수 안에서 드러납니다. 지금은 전체를 돌려야만 보입니다. 나중에 model-hub 코드를 읽을 때 "왜 이렇게 잘게 나눠놨지?" 싶은 함수들이 대부분 이 이유입니다.

### ③ 이 함수는 추천 파이프라인의 어디인가

**Retrieval(후보 생성) → Ranking(정렬) → Post-processing(top-k·순위 부여)** 전체의 축소판입니다.

| 이번 코드 | 실제 파이프라인 |
|---|---|
| 유저별 클릭 상품 모으기 | **Retrieval** — 최근 조회/구매 기반 후보 생성 (실제로는 임베딩 ANN 검색) |
| `dict.fromkeys` 중복 제거 | **dedup** — 여러 retriever가 낸 후보 합치기 |
| `scores.get(item, 0)`로 정렬 | **Ranking** — 실제로는 LightGBM/reranker 모델 점수 |
| `[:n]` + 순위 부여 | **Post-processing** — top-k 자르기, 응답 페이로드 구성 |
| `scores`에 없으면 0점 | **결측 처리** — 신상품처럼 점수가 없는 후보를 죽일지 살릴지 |

마지막 줄이 특히 실무 그대로입니다. 이번에 `if item in scores`로 **없는 상품을 버렸는데**, 실제 서비스에서 이 한 줄이 곧 **신상품이 추천에 영원히 안 뜨는 버그**입니다. FS `is_displayed`가 하루 늦어 신상품이 후보에서 빠졌던 이슈와 같은 모양입니다.

### ④ pandas로 옮기면

```python
df = pd.DataFrame(logs, columns=["user", "item"]).drop_duplicates()   # 규칙 1·2
df["score"] = df["item"].map(scores).fillna(0)                        # 규칙 5
df = df.sort_values("score", ascending=False, kind="stable")          # 규칙 3·4
df["rank"] = df.groupby("user").cumcount() + 1                        # 규칙 6
df[df["rank"] <= n]
```

5줄입니다. 다만 **`kind="stable"`을 안 쓰면 규칙 4가 깨집니다** — pandas 기본 정렬은 quicksort(불안정)입니다. 파이썬 `sorted`에서 저절로 되던 것이 여기서는 명시해야 합니다. Phase 3에서 이 줄을 다시 만납니다.

## 추천 시스템 연결점

이번 버그 3개는 **전부 예외를 던지지 않았습니다.** `{'u1': [(1, 30)], 'u2': []}` — 형태가 그럴듯해서 눈으로 안 보면 통과했다고 착각합니다.

- `scores` 섀도잉 → 첫 유저만 맞고 나머지는 전부 빈 값 (**일부만 틀리는 버그**가 가장 늦게 발견됩니다)
- `item[1]` → 상품 자리에 점수. 하류에서 `product_no`로 조회하면 그때야 터집니다
- `if item in scores` → 커버리지가 조용히 줄어듭니다. 지표가 며칠 뒤 이상해져야 발견

세 번째가 실무에서 가장 비쌉니다. 에러 로그가 없으니 알림도 안 오고, "추천 개수가 좀 적네" 정도로 넘어갑니다. `bq-safety`의 "조용히 틀리는 함정" 절, 발송 퍼널 진단에서 단계별 건수를 찍어보는 습관이 전부 같은 대응입니다 — **중간 산출물의 건수와 샘플을 눈으로 본다.**

## 복습 체크리스트

- [ ] 함수 파라미터 이름에 재할당하지 않았는가 (중간 결과에는 새 이름)
- [ ] `.get(k, 기본값)`을 쓰면서 `if k in d` 필터를 같이 붙이지 않았는가 (둘은 정반대 의도)
- [ ] 튜플을 `x[0]`/`x[1]`로 꺼내는 대신 `for a, b in ...`로 풀어 받았는가
- [ ] `[:n]`을 순위 부여 **전에** 했는가
- [ ] `enumerate(..., start=1)`을 썼는가 (`+1` 수동 계산 회피)
- [ ] `defaultdict`를 쓴 이유가 "없는 키 접근"인가 — 대입만 하면 `{}`
- [ ] "안정 정렬" 한 문장으로 설명할 수 있는가 / numpy·pandas에서는 왜 명시해야 하는가
