# No.08 리뷰 — 카테고리별 상품 묶기 (복습: 누적 패턴 C)

**결과**: 정답 ✅ (4/4 케이스 통과)
**핵심 배울 점**: `defaultdict(list)` + `.append()`가 그룹핑의 표준형. `+= [x]`도 동작하지만 임시 리스트를 매번 만든다(6배 느림).
**성장 포인트**: No.03 리뷰에서 짚었던 **`dict(result)` 변환을 스스로 적용**. `if key not in result` 분기를 버리고 `defaultdict(list)`를 골라 쓴 것도 이번 문제의 목적 그대로.

## 제출 풀이

```python
def group_by_category(items: list[tuple[str, str]]) -> dict[str, list[str]]:
    from collections import defaultdict

    result = defaultdict(list)
    for category, item in items:
        result[category] += [item]

    return dict(result)
```

실행 결과:
```
{'과일': ['사과', '딸기'], '정육': ['삼겹살']}
{}
{'유제품': ['우유']}
{'과일': ['사과', '사과']}
```

## 짚은 점

### 1. `result[category] += [item]` → `.append(item)`

동작은 정확합니다. 리스트의 `+=`는 `extend`와 같은 **제자리(in-place) 연산**이라 새 리스트로 갈아치우지 않습니다.

```python
a = ['사과']; b = a
a += ['딸기']
a is b   # True ← 같은 객체 그대로. 그래서 defaultdict 안의 리스트도 정상 누적
```

문제는 **매 반복마다 `[item]`이라는 임시 리스트를 하나씩 새로 만들고 버린다**는 것. 100만 번 기준 실측:

```
append : 0.008 s
+= [x] : 0.052 s      ← 약 6배
```

```python
result[category].append(item)   # 임시 리스트 없음. "하나 추가"라는 의도도 더 직접적
```

`+= [x]`는 "여러 개를 이어 붙일 때"(`result[c] += new_items`) 쓰는 도구입니다. 한 개면 `append`.

### 2. `import`는 파일 맨 위로

```python
from collections import defaultdict   # ← 파일 상단

def group_by_category(...):
    result = defaultdict(list)
```

**WHY**: ① PEP8 규칙 ② 함수 안 import는 호출할 때마다 모듈 조회를 반복합니다(캐시 덕에 싸긴 하지만 공짜는 아님) ③ 더 중요한 건 **이 파일이 뭘 의존하는지 맨 위만 보면 알 수 있어야** 한다는 것. 함수 안에 숨으면 파일 전체를 뒤져야 압니다.

예외는 있습니다 — 무거운 라이브러리(torch 등)를 특정 분기에서만 쓸 때 로딩을 미루는 **지연 import**. 지금은 해당 없음.

### 3. 잘한 점 — `dict(result)` 변환

No.03 리뷰에서 "defaultdict는 반환 후에도 없는 키를 조회만 해도 그 키를 만들어버린다"고 짚었는데, 이번에 짚어주지 않았는데도 스스로 넣었습니다. 피드백이 다음 문제에 이어진 좋은 신호예요.

## 약속했던 3가지 공개

### ① 리스트 순서가 자동으로 지켜지는 이유

`{"과일": ["사과", "딸기"]}`에서 사과가 먼저인 건 우연이 아닙니다.

- **리스트**: `append`는 항상 끝에 붙으니 등장 순서 그대로 — 당연.
- **딕셔너리(키 순서)**: Python 3.7부터 **삽입 순서 유지가 언어 명세로 보장**됩니다. `{"과일": ..., "정육": ...}`에서 과일이 먼저 나오는 것도 보장된 동작.

그래서 "순서를 지키려고" 별도 코드를 쓸 필요가 없습니다. 단, **`set`은 순서 보장이 없습니다** (아래 ②에서 바로 문제가 됨).

### ② 중복을 없애야 한다면

제약 2번을 뒤집어 `[("과일","사과"), ("과일","딸기"), ("과일","사과")]` → `["사과", "딸기"]`가 되게 하려면:

```python
# 방법 A — defaultdict(set): 중복 자동 제거, 단 순서 보장 없음
result = defaultdict(set)
for category, item in items:
    result[category].add(item)      # append가 아니라 add

# 방법 B — 리스트로 모은 뒤 dict.fromkeys로 중복 제거 (순서 유지)
list(dict.fromkeys(["사과", "딸기", "사과"]))   # ['사과', '딸기']
```

`dict.fromkeys`가 순서를 지키는 이유가 바로 ①입니다 — 키의 삽입 순서가 보장되니까. 추천에서는 **노출 순서가 곧 랭킹**이라 방법 B를 쓸 일이 훨씬 많습니다.

### ③ `itertools.groupby`의 함정 (중요)

"그룹핑은 groupby 한 줄이면 되는데?"라는 말을 보게 될 텐데, **파이썬의 groupby는 SQL의 GROUP BY가 아닙니다.**

```python
from itertools import groupby
items = [("과일","사과"), ("정육","삼겹살"), ("과일","딸기")]
{k: [p for _, p in g] for k, g in groupby(items, key=lambda x: x[0])}
# → {'과일': ['딸기'], '정육': ['삼겹살']}      ← 사과가 사라졌다!
```

`itertools.groupby`는 **연속으로 붙어 있는 같은 값만** 묶습니다. 위에서 "과일"이 떨어져 두 번 나오니 **두 개의 별개 그룹**이 되고, dict로 만들 때 뒤엣것이 앞엣것을 덮어씁니다. 에러 없이 조용히 데이터가 사라지는 유형이라 특히 위험합니다.

- 쓰려면 **먼저 같은 키로 정렬**해야 합니다(`sorted(items, key=...)`) → 그럼 O(n log n).
- 지금 쓴 `defaultdict` 루프는 정렬 불필요, O(n). **더 빠르고 더 안전합니다.**

결론: 그룹핑은 groupby가 아니라 **`defaultdict(list)`가 파이썬 표준 답안**입니다.

## 추천 시스템 연결점

`{카테고리: [상품...]}`은 **카테고리 다양성 제약**을 거는 실제 자료구조입니다. 추천 결과가 삼겹살·목살·차돌박이로 도배되지 않게 "한 카테고리당 최대 3개"를 적용할 때:

```python
by_category = group_by_category(candidates)          # 지금 짠 함수
picked = [p for items in by_category.values() for p in items[:3]]   # 각 3개까지
```

여기서 ①의 순서 보장이 결정적입니다 — 리스트가 스코어 내림차순으로 쌓였다면 `[:3]`이 곧 "그 카테고리 상위 3개"가 되니까요. 순서가 깨지는 `set`을 썼다면 이 코드가 무너집니다.

누적 패턴 3변형(세기 / 합치기 / 모으기)을 이걸로 완주했습니다.

## 복습 체크리스트

- [ ] 리스트에 하나 추가는 `.append(x)`, 여러 개 이어 붙일 때만 `+= [...]`
- [ ] import는 파일 상단에 두는 이유를 설명할 수 있다 (예외: 지연 import)
- [ ] dict의 키 순서가 Python 3.7+에서 보장된다는 걸 알고, `set`은 아니라는 것도 안다
- [ ] 순서를 지키며 중복을 제거할 때 `list(dict.fromkeys(...))`를 쓴다
- [ ] `itertools.groupby`가 "연속된 값만" 묶는다는 함정을 설명할 수 있다
- [ ] 그룹핑의 표준 답은 `defaultdict(list)` + `append`임을 안다
