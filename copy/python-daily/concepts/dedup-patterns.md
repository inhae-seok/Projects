# 개념 노트 — 중복 제거 패턴 4가지

> 출처: No.08(카테고리별 상품 묶기)에서 "중복 제거된 버전으로 반환해야 한다면?" 질문에서 정리.

## 한 문장

**"중복을 *어디서* 거르느냐"에 따라 4가지가 나오고, 갈리는 기준은 딱 두 개 — 순서를 지켜야 하나 / 데이터가 큰가.**

## 기준 문제

```python
[("과일","사과"), ("정육","삼겹살"), ("과일","딸기"), ("과일","사과")]
# → {"과일": ["사과", "딸기"], "정육": ["삼겹살"]}      ← 사과 한 번만
```

## A) `set`으로 모으기 — 가장 짧지만 순서를 잃는다

```python
from collections import defaultdict

def group_by_category(items: list[tuple[str, str]]) -> dict[str, list[str]]:
    result = defaultdict(set)
    for category, item in items:
        result[category].add(item)          # append → add
    return {c: list(v) for c, v in result.items()}
```

- `set`은 중복을 알아서 막지만 **삽입 순서를 보장하지 않는다**
- 반환 타입을 맞추려면 마지막에 `list()` 필요
- 짧은 예시에서는 우연히 순서가 맞아 보일 수 있어 **오히려 위험**

## B) 다 모은 뒤 마지막에 거르기 — 순서 유지 ✅ 기본 선택

```python
from collections import defaultdict

def group_by_category(items: list[tuple[str, str]]) -> dict[str, list[str]]:
    result = defaultdict(list)
    for category, item in items:
        result[category].append(item)
    return {c: list(dict.fromkeys(v)) for c, v in result.items()}   # ← return 한 줄만 다름
```

- 원래 그룹핑 코드에서 **`return` 한 줄만** 바뀐다 → 최소 변경, 가장 읽기 쉬움
- `dict.fromkeys`가 순서를 지키는 원리는 [[dict-fromkeys]] 참조

## C) 넣기 전에 확인 — 직관적이지만 느려질 수 있다

```python
for category, item in items:
    if item not in result[category]:
        result[category].append(item)
```

- 읽기는 제일 쉽다
- 단, `item not in 리스트`는 **리스트를 앞에서부터 훑는 검사**라 항목이 쌓일수록 검사 비용이 커진다 (전체 O(n²))
- 카테고리당 수십 개면 문제없고, 수천~수만 개면 체감된다

## D) `seen` 집합 + 리스트 — 순서 유지 + 빠른 확인

```python
from collections import defaultdict

def group_by_category(items: list[tuple[str, str]]) -> dict[str, list[str]]:
    result = defaultdict(list)
    seen = defaultdict(set)
    for category, item in items:
        if item not in seen[category]:      # 집합 조회는 해시 한 번 → 크기 무관
            seen[category].add(item)
            result[category].append(item)
    return dict(result)
```

- C의 리스트 스캔을 집합 조회로 바꾼 것
- **순서(리스트)와 빠른 중복 검사(집합)를 분업**시키는 패턴 — 대용량 처리에서 자주 보인다

## 선택 기준

| 상황 | 선택 |
|------|------|
| 순서 상관없고 짧게 | A (`set`) |
| **순서 유지, 데이터 보통 크기** | **B** ← 기본값. 최소 변경, 가장 읽기 쉬움 |
| 순서 유지 + 카테고리당 항목 수천 개↑ | D |
| (C는 B로 대체 가능 — 굳이 먼저 고를 이유가 적다) | |

## "중복"의 기준이 값 자체가 아닐 때 → D만 가능

상품명이 아니라 `content_no` 기준으로 걸러야 한다면:

```python
if item.content_no not in seen[category]:     # 검사 키
    seen[category].add(item.content_no)
    result[category].append(item)             # 담는 값은 객체 전체
```

**검사할 키와 담을 값이 다를 때**는 A·B로는 안 되고 D 구조라야 자연스럽다. D를 알아둘 값어치가 여기 있다.

## 추천 시스템 연결점

추천에서는 **리스트 순서가 곧 노출 랭킹**이라 순서를 잃는 A는 거의 쓰지 않는다.
여러 소스(collab / twotower / rule-based)에서 올라온 후보를 합칠 때 같은 상품이 중복 등장하는데, 이때의 dedup 코드가 대부분 B 아니면 D 형태다.

## 복습 체크리스트

- [ ] `set`이 중복은 막지만 순서를 보장하지 않는다는 걸 안다
- [ ] 순서를 지키며 중복 제거할 때 `list(dict.fromkeys(...))`를 쓴다
- [ ] `x not in 리스트`와 `x not in 집합`의 비용 차이를 설명할 수 있다
- [ ] 검사 키와 담는 값이 다를 때 `seen` 집합 패턴(D)을 쓸 수 있다
- [ ] 4가지 중 상황에 맞는 걸 고르는 기준(순서 / 크기)을 말할 수 있다

## 관련 노트

- [[dict-fromkeys]] — 방법 B의 핵심 부품
- [[defaultdict]] — 네 방법 모두의 그릇
- [[dict-accumulation]] — 누적 패턴 변형 C(리스트에 모으기)의 확장판
