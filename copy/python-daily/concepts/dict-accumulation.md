# 개념 노트 — 딕셔너리 누적 패턴 (accumulator pattern)

> 출처: No.01~03이 어려웠던 이유 분석. 이 셋의 공통 뼈대가 "누적 패턴"이다.

## 한 문장

**"빈 그릇(딕셔너리)을 만들어 두고, 데이터를 하나씩 돌면서 그릇을 조금씩 채워나간다."**

거의 모든 집계·그룹핑 코드가 이 뼈대다. 뼈대는 항상 똑같고, "채우는 방법"만 바뀐다.

## 뼈대 (항상 이 3단계)

```python
def 무언가_모으기(데이터):
    result = {}                 # 1. 빈 그릇 준비
    for 원소 in 데이터:          # 2. 하나씩 순회
        # 3. 그릇을 채운다 ← 여기만 문제마다 다름
        ...
    return result               # 4. 다 채운 그릇 반환
```

## "채우는 방법" 3가지 변형

### 변형 A — 개수 세기 (값이 숫자, +1)  → No.01
```python
result = {}
for x in items:
    result[x] = result.get(x, 0) + 1   # 없으면 0에서 시작, 있으면 +1
```
- 핵심: `result.get(x, 0)` = "있으면 그 값, 없으면 0". 처음 보는 key도 에러 없이 0부터.

### 변형 B — 값 합치기 (값이 숫자, +금액)
```python
result = {}
for category, amount in records:
    result[category] = result.get(category, 0) + amount   # +1 대신 +amount
```
- 변형 A와 거의 같다. `+1`이 `+amount`로 바뀐 것뿐.

### 변형 C — 리스트에 모으기 (값이 리스트, append)  → No.03
```python
result = {}
for user, item in logs:
    result.setdefault(user, []).append(item)   # 없으면 빈 리스트 만들고, 거기에 추가
```
- 핵심: `result.setdefault(user, [])` = "있으면 그 리스트, 없으면 빈 리스트로 만들어 반환" → 항상 리스트 → append.

## 왜 헷갈렸나: "없을 때 어떻게 시작하나"가 관건

세 변형 모두 진짜 어려운 지점은 딱 하나: **"이 key를 처음 볼 때 초기값을 어떻게 주나?"**

| 목적 | 초기값 | 방법 |
|------|--------|------|
| 세기/합치기 | `0` | `result.get(k, 0)` |
| 리스트 모으기 | `[]` | `result.setdefault(k, [])` |
| (둘 다) 자동으로 | 자동 | `defaultdict(int)` / `defaultdict(list)` → [[defaultdict]] 노트 |

이 표 하나가 No.01·03의 전부다.

## 다 채운 뒤 다루기 (No.02)

그릇을 다 채우면, 이제 **꺼내서** 정렬·최댓값 등을 한다.

```python
counts = {"A": 3, "B": 2, "C": 1}

counts.items()      # [("A",3), ("B",2), ("C",1)]  ← (키,값) 쌍 목록
counts.keys()       # ["A","B","C"]
counts.values()     # [3, 2, 1]

# 값 기준 정렬 (No.02)
sorted(counts.items(), key=lambda kv: -kv[1])

# 값이 가장 큰 key 하나
max(counts, key=counts.get)     # "A"
```

## 손으로 따라가보기 (study 방법 — 강력 추천)

코드를 눈으로만 보지 말고, **종이/주석에 `result`가 매 단계 어떻게 변하는지 직접 적어본다.**

`count_clicks(["A", "B", "A"])`:
```
시작:        result = {}
"A" 만남:    result에 A 없음 → get("A",0)=0 → 0+1 → result = {"A": 1}
"B" 만남:    result에 B 없음 → get("B",0)=0 → 0+1 → result = {"A": 1, "B": 1}
"A" 만남:    result에 A 있음 → get("A",0)=1 → 1+1 → result = {"A": 2, "B": 1}
반환:        {"A": 2, "B": 1}
```

이 "상태 추적"을 3~4번 손으로 해보면 패턴이 몸에 붙는다. 머리로 이해하는 것과 손이 기억하는 건 다르다.

## 복습 체크리스트

- [ ] 누적 패턴 4단계 뼈대(빈 그릇 → 순회 → 채우기 → 반환)를 안 보고 쓸 수 있다
- [ ] "처음 본 key 초기값 주기"를 `get(k, 0)` / `setdefault(k, [])`로 구분해 쓴다
- [ ] `.items()` / `.keys()` / `.values()`의 차이를 말할 수 있다
- [ ] `result` 상태를 손으로 따라가며 코드 실행을 시뮬레이션할 수 있다

## 관련 노트
- [[defaultdict]] — 초기값을 자동으로 주는 도구
