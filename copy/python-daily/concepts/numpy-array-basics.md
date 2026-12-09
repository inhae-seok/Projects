# numpy 배열 기초 — 만들기 · dtype · shape

**핵심 한 줄**: 리스트는 "값을 담는 상자", 배열은 **"타입과 모양이 정해진 격자"**다. numpy의 함정은 대부분 **dtype**과 **shape**에서 나온다.

> 나온 곳: No.10(dtype·반환타입) · No.13(shape·size) · No.14(문자열 배열)
> 이어지는 노트: [[numpy-indexing]] · [[axis-and-keepdims]] · [[numpy-sorting]]

---

## 1. 리스트와 배열은 연산자가 다르게 동작한다

같은 `*`와 `+`인데 뜻이 정반대입니다. 여기서부터 감을 잡아야 합니다.

```python
[1, 2] * 2                        # [1, 2, 1, 2]     ← 이어붙이기(반복)
np.array([1, 2]) * 2              # [2 4]            ← 모든 원소에 곱하기

[1, 2] + [3, 4]                   # [1, 2, 3, 4]     ← 이어붙이기
np.array([1,2]) + np.array([3,4]) # [4 6]            ← 원소별 덧셈
```

**배열의 연산은 전부 "원소별"입니다.** 이걸 벡터 연산이라고 하고, `for` 루프가 필요 없어지는 이유입니다.

## 2. dtype — 배열은 한 가지 타입만 담는다

리스트는 아무거나 섞어 담지만, 배열은 **전체가 하나의 타입**입니다. 그래서 만들 때 numpy가 "가장 넓은 타입"으로 통일합니다.

```python
np.array([1, 2, 3]).dtype        # int64
np.array([1, 2, 3.0]).dtype      # float64    ← 하나만 실수여도 전부 실수
np.array([1, 2, "a"])            # ['1' '2' 'a']   dtype='<U21'
                                 #   ↑ 문자 하나 섞이면 숫자까지 문자열이 된다
```

마지막 줄이 위험합니다 — **에러가 아니라 조용히 문자열 배열**이 되고, 그다음 `.mean()`에서야 터집니다.

### 정수 배열의 함정 (No.10에서 만난 것)

```python
x = np.array([7, 7, 7])      # int64
x - x.min()                  # [0 0 0]     ← 점이 없다 = 정수
x / 2                        # [3.5 3.5 3.5]   ← 나눗셈만 실수를 만든다
```

**정수끼리 더하고 빼면 결과도 정수**입니다. 정규화 함수가 어떤 입력에는 float를, 어떤 입력에는 int를 돌려주면 호출한 쪽이 무너집니다.

**해결은 입구에서 한 번**:
```python
arr = np.array(scores, dtype=float)   # 여기서 정하면 이후 모든 분기가 float
arr.astype("float64")                 # 이미 만든 배열을 바꿀 때
```

### 문자열 배열은 고정 폭이다 (No.14)

```python
a = np.array(["A", "B"])     # dtype='<U1'   ← "유니코드 1글자"
a[0] = "APPLE"
a[0]                         # 'A'            ← 잘렸다. 에러 없음

np.array(["APPLE", "B"]).dtype   # '<U5'      ← 만들 때 가장 긴 것 기준
```

만들 때의 최대 길이로 폭이 고정되고, 나중에 더 긴 값을 넣으면 **말없이 잘립니다.** 문자열은 numpy에 오래 두지 말고 필요한 곳에서만 쓰세요.

## 3. shape / ndim / size — 셋을 구분한다

```python
m = np.array([[1,2],[3,4],[5,6]])
m.shape    # (3, 2)   ← 모양. 3행 2열
m.ndim     # 2        ← 차원 수
m.size     # 6        ← 원소 총 개수
```

⚠️ **`.size`는 "크기(길이·norm)"가 아니라 "개수"입니다.** 변수명에 `size`를 쓰면 읽는 사람이 개수로 읽어요. 벡터의 길이는 `np.linalg.norm`이고, 변수명은 `norm`으로.

**`.shape`은 numpy에서 가장 자주 찍는 값입니다.** 에러가 나면 십중팔구 shape이 안 맞아서고, 에러가 안 나는데 답이 틀려도 대개 shape입니다. **한 단계마다 찍으세요.**

```python
print(x.shape)   # 습관으로 만들 것
```

## 4. 경계에서는 파이썬 기본 타입으로 되돌린다

numpy는 **계산 안에서** 쓰고, 함수 밖으로 나갈 때는 되돌립니다.

```python
arr.tolist()      # ndarray → list  (중첩 배열이면 중첩 리스트)
int(arr[0])       # np.int64 → int
float(arr.mean()) # np.float64 → float
```

**왜 필요한가**:
- `json.dumps(ndarray)` → `TypeError: Object of type ndarray is not JSON serializable`
- 함수 시그니처가 `-> list[str]`인데 `ndarray`를 주면 타입 힌트가 거짓말이 된다
- numpy 문자열은 고정 폭이라 밖에서 다루면 위험(위 2절)

No.10 · No.14에서 반복해 나온 지점입니다.

## 5. 0으로 나누면 에러가 아니라 `nan`

```python
np.array([1., 0.]) / np.array([1., 0.])
# RuntimeWarning: invalid value encountered in divide
# [ 1., nan]
```

**경고일 뿐 멈추지 않습니다.** `nan`은 이후 계산에 전염되고(`nan + 1 = nan`), 정렬하면 맨 뒤로 밀리고, 비교는 전부 `False`가 됩니다(`nan == nan`도 `False`).

임베딩 영벡터, 분모가 0인 정규화에서 실제로 나옵니다. 만나면 **의도적으로 결정**하세요 — 0점으로 볼지, 아예 제외할지.

```python
np.where(norms == 0, 1, norms)     # 0을 1로 바꿔 나눔 → 결과 0점
arr[norms != 0]                    # 아예 제외
np.isnan(arr).any()                # 섞였는지 확인
```

## 자주 쓰는 생성 함수

| 함수 | 하는 일 |
|---|---|
| `np.array(lst, dtype=float)` | 리스트 → 배열 (**dtype을 여기서 정한다**) |
| `np.zeros(n)` / `np.ones(n)` | 0 / 1로 채운 배열. 기본 float |
| `np.zeros_like(a)` | `a`와 **모양도 dtype도** 같은 0 배열 (a가 int면 결과도 int — 주의) |
| `np.arange(n)` | `0 ~ n-1`. 파이썬 `range`의 배열판 |
| `np.reshape(a, (m,n))` / `a.reshape(...)` | 모양 바꾸기. `-1`은 "알아서 계산" |

## 복습 체크리스트

- [ ] `[1,2]*2`와 `np.array([1,2])*2`의 결과가 왜 다른가
- [ ] `np.array([1, 2, "a"])`의 dtype은? 왜 위험한가
- [ ] 정수 배열에서 `x - x.min()`이 int로 남는 이유 / 어디서 막는가
- [ ] `.shape` / `.ndim` / `.size`가 각각 무엇인가 — `.size`는 왜 "크기"가 아닌가
- [ ] 함수 밖으로 나갈 때 무엇으로 되돌리는가 / 안 하면 어디서 터지는가
- [ ] 0으로 나누면 무슨 일이 일어나는가 — 멈추는가?
