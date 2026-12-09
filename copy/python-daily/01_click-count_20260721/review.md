# Day 1 리뷰 — 클릭 로그 집계

**결과**: 정답 ✅ (3개 테스트 케이스 모두 통과)
**핵심 배울 점**: "셀 때마다 다시 훑지 말고, 한 번 훑으면서 세기"

---

## 제출 풀이

```python
def count_clicks(clicks: list[str]) -> dict[str, int]:
    res = {}
    for x in sorted(set(clicks)):
        res[x] = clicks.count(x)
    return res
```

로직 명확하고 정답. `set`으로 중복 제거 + `sorted`로 정리하는 감각도 좋음.

## 짚은 점: `.count()`를 반복문 안에서 호출

```python
for x in sorted(set(clicks)):
    res[x] = clicks.count(x)   # ← 매번 리스트 전체를 다시 훑음
```

- `clicks.count(x)`는 호출할 때마다 리스트 전체를 처음부터 끝까지 스캔한다.
- 이걸 고유 상품 개수(`u`)만큼 반복 → 대략 `u × n`번 연산 (n = 로그 길이).
- 6개짜리는 순식간이지만, **추천 시스템 클릭 로그는 수백만 행** → 실제 데이터에서 병목.
- 원리: 집계는 리스트를 **한 번만** 지나가면 된다.

## 더 파이썬다운 방법 2가지

### ① `dict.get` — 한 번만 훑기 (기본기)

```python
def count_clicks(clicks):
    res = {}
    for x in clicks:                 # 리스트를 딱 한 번만 순회
        res[x] = res.get(x, 0) + 1   # 없으면 0에서 시작, 있으면 +1
    return res
```

`res.get(x, 0)` = "res에 x가 있으면 그 값, 없으면 0" → `if x in res` 분기를 한 줄로 대체.

### ② `collections.Counter` — 실무 표준

```python
from collections import Counter

def count_clicks(clicks):
    return dict(Counter(clicks))
```

`Counter`는 개수 세기 전용 도구. 실제 레포에서 빈도 집계는 거의 이걸 사용.

## 참고: `sorted`는 불필요

- 출력 key 순서는 채점하지 않으므로 정렬은 요구사항 아님. 정렬은 공짜가 아니라 필요 없으면 빼는 습관.
- 단, "항상 같은 순서로 보고 싶다"는 의도였다면 합리적 선택 — 의도가 있었는지가 중요.

## 복습 체크리스트

- [ ] `dict.get(key, default)` 패턴을 안 보고 쓸 수 있다
- [ ] `Counter(리스트)`로 빈도 딕셔너리를 만들 수 있다
- [ ] "반복문 안에서 전체 스캔" 안티패턴을 스스로 발견할 수 있다
