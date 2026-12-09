# 개념 노트 — `defaultdict`와 factory 인자

> 출처: No.03(유저별 클릭 묶기) 학습 중 질문 — "왜 `defaultdict()`가 아니라 `defaultdict(list)`로 정의하나?"

## 핵심 한 줄

`defaultdict(...)`의 괄호 안에는 **"기본값을 만들어낼 함수(default factory)"**를 넣는다. `defaultdict`는 없는 key를 만날 때마다 그 함수를 호출해 **매번 새 기본값**을 만들어 넣는다.

## factory별 동작

| 코드 | 없는 key 접근 시 | 용도 |
|------|-----------------|------|
| `defaultdict()` | `KeyError` (평범한 dict와 동일) | 의미 없음 |
| `defaultdict(list)` | `list()` 호출 → `[]` | 그룹핑 `{유저: [상품...]}` |
| `defaultdict(int)` | `int()` 호출 → `0` | 카운팅 `{상품: 횟수}` |
| `defaultdict(set)` | `set()` 호출 → 빈 집합 | 중복 없는 그룹핑 |

- 인자를 안 주면 factory가 `None` → 평범한 딕셔너리와 똑같아짐(없는 key 접근 시 KeyError) → defaultdict를 쓰는 의미가 없음.

## 왜 `list`이고 `list()`가 아닌가 (가장 중요)

```python
defaultdict(list)     # ✅ 함수 자체를 넘김 (레시피)
defaultdict(list())   # ❌ 미리 만든 빈 리스트 하나 (완성된 요리)
```

- `defaultdict`는 factory를 **저장해뒀다가 새 key가 생길 때마다 그때그때 호출**한다. 그래서 함수 이름 `list`만 넘긴다(괄호 없이).
- `list()`처럼 결과를 넘기면: factory는 "호출 가능한 함수"여야 하는데 `[]`는 함수가 아니라 부적합. (설령 우회해도 모든 key가 같은 리스트 하나를 공유하는 버그로 이어짐.)

**비유**: `defaultdict`에게 주는 건 **"요리 레시피(list)"** 지 **"다 만든 요리 한 접시(list())"**가 아니다. 손님(새 key)이 올 때마다 레시피로 **새 접시를 매번 새로 만들어야** 각자 자기 리스트를 가진다.

## 실행 예시

```python
from collections import defaultdict

# ① 인자 없음 → 평범한 dict처럼 KeyError
d0 = defaultdict()
d0['x'].append(1)          # KeyError('x')

# ② defaultdict(list) → key마다 독립된 빈 리스트
d1 = defaultdict(list)
d1['u1'].append('A')
d1['u2'].append('B')
print(dict(d1))            # {'u1': ['A'], 'u2': ['B']}

# ③ defaultdict(int) → int() = 0, 카운팅용
c = defaultdict(int)
for x in ['A', 'B', 'A']:
    c[x] += 1              # 없는 key는 0에서 시작
print(dict(c))            # {'A': 2, 'B': 1}
```

## 지금까지 배운 것과의 연결

No.01 카운팅을 `defaultdict(int)`로 다시 쓰면:
```python
res = defaultdict(int)
for x in clicks:
    res[x] += 1           # res.get(x, 0) + 1 과 동일
```
→ `dict.get` 패턴(No.01)과 `defaultdict`(No.03)가 같은 문제를 푸는 두 방법임을 확인.

## 관련 노트

- [[No.01 review]] — `dict.get(key, 0)` 카운팅 패턴
- [[No.03 review]] — `setdefault` vs `defaultdict` 그룹핑
