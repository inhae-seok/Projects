# No.10 리뷰 — 추천 점수 정규화 (numpy 입문)

**결과**: 부분정답 — **계산은 4/4 전부 맞음**, 다만 반환 **타입**이 2군데 어긋남 (화면 출력만으로는 안 보이는 종류)
**핵심 배울 점**: numpy에서는 **값이 맞아도 `dtype`이 틀릴 수 있다.** 그리고 그 오차는 나중에 조용히 데이터를 깎아먹는다.
**성장 포인트**: 제약 1번(루프·컴프리헨션 금지)을 완벽히 지켜 **벡터 연산만으로** 해결. 가드 절(No.09)도 스스로 적용. numpy의 핵심 감각인 "배열 통째로 계산"은 첫 문제에 제대로 잡았다.

## 제출 풀이

```python
def normalize_scores(scores: list[float]) -> np.ndarray:
    if not scores:
        return []

    scores = np.array(scores)
    min_score = scores.min()
    max_score = scores.max()
    if min_score == max_score:
        result = scores - min_score
    else:
        result = (scores - min_score) / (max_score - min_score)
    return result
```

실행 결과:
```
[0.  0.5 1. ]
[0. 1.]
[0 0 0]      ← 기대: [0. 0. 0.]   (점이 없다)
[]           ← ndarray가 아니라 list
```

## 짚은 점 — 화면으로는 안 보이는 두 가지

타입까지 찍어보면 이렇습니다.

| 입력 | 출력 | 타입 | dtype |
|------|------|------|-------|
| `[1, 3, 5]` | `[0. 0.5 1. ]` | ndarray | float64 ✅ |
| `[7, 7, 7]` | `[0 0 0]` | ndarray | **int64** ❌ |
| `[]` | `[]` | **list** ❌ | (없음) |

### 1. `[0 0 0]` — 점이 없다는 건 정수 배열이라는 뜻

`np.array([7, 7, 7])`는 입력이 전부 정수라 **int64 배열**로 만들어집니다. 거기서 `scores - min_score`를 하면 정수끼리 뺀 거라 결과도 정수. 반면 `/` 나눗셈은 항상 실수를 만들기 때문에 다른 두 케이스는 float가 된 겁니다.

**같은 함수가 입력에 따라 다른 타입을 뱉는다** — 이게 문제입니다. 왜 위험한지:

```python
a = np.array([0, 0, 0])     # int64
a[0] = 0.7
a                            # [0 0 0]    ← 0.7이 통째로 사라진다
```

numpy 배열은 **한 가지 타입만 담는 상자**라, int 상자에 실수를 넣으면 소수점 아래를 **말없이 버립니다.** 에러도, 경고도 없습니다. 정규화된 점수는 어차피 0~1 사이 소수인데 그걸 담을 상자가 int라면, 이후 어떤 연산을 해도 전부 0으로 뭉개집니다.

### 2. `return []` — 빈 리스트는 빈 배열이 아니다

출력이 똑같이 `[]`로 보이지만 하나는 파이썬 `list`, 하나는 `np.ndarray`입니다. 타입 힌트도 `np.ndarray`라고 약속해놨고요.

호출한 쪽에서 `result.mean()`이나 `result * 2`를 하는 순간 갈립니다 — 배열이면 동작하고, 리스트면 `AttributeError`거나 `[]`가 두 번 반복된 엉뚱한 결과가 나옵니다. **"비어 있으니 뭘 주든 상관없겠지"가 안 통하는 이유**예요.

### 고치는 법 — 한 곳만 손대면 둘 다 해결

```python
def normalize_scores(scores: list[float]) -> np.ndarray:
    arr = np.array(scores, dtype=float)      # ← 여기서 타입을 못 박는다

    if arr.size == 0:
        return arr                            # 이미 float64 빈 배열
    if arr.min() == arr.max():
        return np.zeros_like(arr)             # arr가 float이니 결과도 float

    return (arr - arr.min()) / (arr.max() - arr.min())
```

- **`dtype=float`를 입구에서 한 번** 주면 이후 모든 연산이 float로 흘러갑니다. 타입 문제를 매 분기마다 신경 쓰지 않아도 되죠.
- 빈 입력도 `np.array([], dtype=float)`가 이미 원하는 그것이라 **그대로 반환**하면 됩니다.
- `arr.size == 0`은 배열의 원소 개수 검사입니다. (`if not arr`는 원소가 2개 이상이면 "참/거짓이 모호하다"며 에러를 내므로 numpy에서는 쓰지 않습니다.)

### 3. 작은 것 — 파라미터 이름 재사용

```python
scores = np.array(scores)     # 리스트로 받은 이름에 배열을 다시 담음
```

값이 덮이는 건 문제없지만 **타입까지 바뀝니다.** 아래로 내려갈수록 `scores`가 리스트인지 배열인지 헷갈리고, 디버깅할 때 "위쪽 scores"와 "아래쪽 scores"를 구분해야 해요. 위 수정본처럼 `arr` 같은 새 이름을 주면 그 경계가 눈에 보입니다.

## 약속했던 4가지 공개

### ① 제약 2번을 빼먹고 그냥 나눴다면 — 조용한 오염

파이썬이라면 `ZeroDivisionError`로 즉시 멈춥니다. numpy는 **멈추지 않습니다.**

```python
arr = np.array([7.0, 7.0, 7.0])
(arr - arr.min()) / (arr.max() - arr.min())
# RuntimeWarning: invalid value encountered in divide
# → array([nan, nan, nan])
```

**경고(warning)일 뿐 에러가 아니라서 프로그램은 그대로 진행합니다.** 그리고 `nan`("숫자가 아님")은 **전염됩니다**:

```python
nan + 5        # nan
np.mean([nan, 1, 2])   # nan      ← 하나만 섞여도 전체 평균이 오염
nan == nan     # False            ← 자기 자신과도 다르다
```

마지막 줄이 특히 고약합니다. `if x == nan:`으로는 절대 못 잡아요(항상 False). `np.isnan(x)`을 써야 합니다.

그래서 추천 파이프라인에서 **점수 전부가 같은 날**(신규 카테고리라 후보가 하나뿐이라거나, 모델이 상수를 뱉었다거나) 정규화를 거치면 nan이 퍼지고, 랭킹이 통째로 무너지는데 **에러 로그에는 아무것도 안 남습니다.** 제약 2번은 교과서적 예외 처리가 아니라 실제로 나는 사고예요.

### ② `np.zeros_like` vs `np.zeros` — 힌트가 반쪽이었습니다

문제의 힌트에서 `np.zeros_like(arr)`을 권했는데, 정확히는 이렇습니다.

```python
np.zeros_like(np.array([7, 7, 7])).dtype    # int64     ← 원본 dtype을 그대로 물려받는다
np.zeros(3).dtype                            # float64   ← 항상 float
```

`zeros_like`는 "**모양도 타입도** 원본과 같은 0 배열"입니다. 그래서 원본이 int면 결과도 int — 위 1번 문제가 그대로 재발합니다. `dtype=float`로 입구를 막았을 때만 `zeros_like`가 안전해요.

| | 모양 | dtype |
|---|---|---|
| `np.zeros_like(arr)` | arr와 같음 | **arr와 같음** |
| `np.zeros(len(arr))` | 지정한 크기 | 항상 float64 |

### ③ 왜 루프보다 빠른가 (100만 개 실측)

```
컴프리헨션 : 0.0221 s
numpy      : 0.0014 s      → 약 15배
```

이유는 두 가지입니다.

1. **연산이 C로 내려간다** — 파이썬 루프는 한 바퀴마다 "이 변수 타입이 뭐지?"를 매번 확인합니다. numpy 배열은 **전부 같은 타입임이 보장**되니 그 확인을 한 번만 하고 나머지는 C 코드가 훑습니다. (배열이 한 타입만 담는 게 제약이 아니라 **속도의 근거**인 셈)
2. **메모리가 한 줄로 붙어 있다** — 파이썬 리스트는 여기저기 흩어진 객체들의 주소 목록이지만, numpy 배열은 숫자가 연속으로 놓여 CPU가 한 번에 여러 개를 가져옵니다.

임베딩 100만 개 × 128차원 같은 규모에서는 이 차이가 "몇 초 vs 몇 분"이 됩니다.

### ④ 이 코드가 나오는 실제 자리

**여러 추천 소스의 점수를 합칠 때** 반드시 거칩니다. collab 모델이 0~1을, twotower가 -5~120을, rule-based가 0~10을 뱉는데 그대로 더하면 twotower가 결과를 독식하죠. 각 소스를 0~1로 맞춘 뒤 가중합을 하는 게 표준이고, 그 앞단이 정확히 이 함수입니다.

이때 실무에서 쓰는 변형 둘:
- **분모에 아주 작은 수 더하기**: `(arr - lo) / (hi - lo + 1e-9)` — 제약 2번을 if 없이 넘기는 흔한 트릭. 다만 "전부 같은 값"이 0이 아니라 0에 가까운 잡값이 되므로, 지금처럼 **명시적으로 처리하는 쪽이 의도가 분명**합니다.
- **z-score 정규화**: `(arr - arr.mean()) / arr.std()` — 이상치가 심할 때. min-max는 극단값 하나가 전체 스케일을 왜곡하거든요.

## 추천 시스템 연결점

`np.array` · 벡터 연산 · dtype은 임베딩을 다루는 모든 코드의 바닥입니다. model-hub에서 `embedding.shape`, `emb.astype(np.float32)`, `np.dot(user_emb, item_emb.T)` 같은 코드를 보게 되는데, 그중 `astype(np.float32)`가 오늘 배운 dtype 이야기 그대로예요 — 임베딩을 float64로 두면 메모리가 두 배라 float32로 낮춰 저장합니다.

## 복습 체크리스트

- [ ] `[0 0 0]`과 `[0. 0. 0.]`의 차이(dtype)를 보고 구분할 수 있다
- [ ] int 배열에 실수를 넣으면 **에러 없이 잘린다**는 걸 안다
- [ ] `np.array(x, dtype=float)`로 입구에서 타입을 못 박는 습관
- [ ] numpy에서 빈 배열 검사는 `arr.size == 0` (`if not arr`는 에러)
- [ ] 0으로 나누면 예외가 아니라 **warning + nan**이고, nan은 전파되며 `==`로 못 잡는다
- [ ] `np.zeros_like`는 dtype까지 물려받는다는 걸 안다
- [ ] 벡터 연산이 빠른 이유 2가지(타입 확인 생략 / 연속 메모리)를 말할 수 있다
