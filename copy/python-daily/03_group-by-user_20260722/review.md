# No.03 리뷰 — 유저별 클릭 묶기

**결과**: 정답 ✅ (3개 테스트 케이스 모두 통과)
**핵심 배울 점**: ① 의미 있는 변수명, ② `setdefault`/`defaultdict`로 "없으면 만들고 추가" 패턴 단축, ③ `defaultdict` 자동생성 함정

---

## 제출 풀이

```python
def group_by_user(logs: list[tuple[str, str]]) -> dict[str, list[str]]:
    res = {}
    for k, v in logs:
        if k not in res:
            res[k] = [v]
        else:
            res[k].append(v)
    return res
```

튜플 언패킹 사용, if/else 그룹핑 패턴 정확히 구현. 가장 읽기 쉬운 버전.

## 짚은 점 ① 변수명

`k, v`(key/value 관성) → 실제 의미인 `user, item`으로. 코드는 미래의 내가 읽는 것 → 의미가 드러나는 이름이 주석을 대신함.

## 짚은 점 ② setdefault vs defaultdict

현재 코드의 미묘한 중복: "리스트에 넣기"가 `= [v]`와 `.append(v)` 두 곳에 나뉨.

### 방법 A — setdefault (import 불필요)
```python
res = {}
for user, item in logs:
    res.setdefault(user, []).append(item)
return res
```
- `setdefault(user, [])` = "user 있으면 그 값, 없으면 빈 리스트로 만들어 반환" → 항상 리스트 → 바로 append.

### 방법 B — defaultdict (실무 표준)
```python
from collections import defaultdict
res = defaultdict(list)
for user, item in logs:
    res[user].append(item)   # 없는 key 접근 시 자동 [] 생성
return dict(res)
```
- `defaultdict(list)` = 없는 key 접근 시 자동으로 `[]` 생성.

### defaultdict 함정
- 반환 후에도 "없는 key 접근 → 자동 생성" 성질 유지 → 나중에 `res["없는키"]` 조회 시 빈 항목이 생김.
- 방지: 마지막에 `dict(res)`로 평범한 dict 변환.
- (테스트는 `defaultdict == dict`가 True라 그냥도 통과하지만 반환 타입 정리 권장.)

### 선택 기준
- import 없이 간결 → setdefault
- 반복 그룹핑 많음 → defaultdict
- 명시적 if/else도 가장 읽기 쉬워서 나쁘지 않음. 단, 두 도구를 알아야 남의 코드 독해 가능.

## 추천 시스템 연결점

`{유저: [상품, ...]}` = 유저 상호작용 시퀀스. 시퀀스 추천 모델의 직접 입력 형태.
No.01(집계) → No.02(랭킹) → No.03(유저별 시퀀스) = 추천 데이터 기본 3형태 완주.

## 복습 체크리스트

- [ ] 튜플 언패킹 `for user, item in logs:`를 자연스럽게 쓴다
- [ ] `dict.setdefault(key, [])`가 왜 "항상 리스트를 돌려주는지" 설명할 수 있다
- [ ] `defaultdict(list)`로 그룹핑을 짤 수 있고, 반환 시 `dict()` 변환 이유를 안다
- [ ] `{유저: [상품...]}`이 추천 학습 데이터의 기본 형태임을 안다
