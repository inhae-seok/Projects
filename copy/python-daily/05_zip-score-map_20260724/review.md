# No.05 리뷰 — 상품·점수 짝짓기 (zip + dict 컴프리헨션)

**결과**: 정답 ✅ (3개 테스트 케이스 모두 통과)
**핵심 배울 점**: ① `dict(zip(...))`가 짝짓기 최단 코드, ② 변형·필터 필요 시 딕셔너리 컴프리헨션, ③ `zip`은 짧은 쪽에서 조용히 멈춤 → 전제 있으면 `strict=True`
**성장 포인트**: `range(len())` 대신 `zip`을 스스로 선택함 👏

---

## 제출 풀이

```python
def build_score_map(item_ids, scores):
    result = {}
    for item_id, score in zip(item_ids, scores):
        result[item_id] = score
    return result
```

zip 정확히 사용, range(len()) 회피. 좋은 풀이.

## 더 짧게 (2단계)

```python
# ① 딕셔너리 컴프리헨션 (No.04 리스트 컴프리헨션의 형제)
return {item_id: score for item_id, score in zip(item_ids, scores)}

# ② dict(zip()) — 짝지어 그대로 담을 땐 이게 최고
return dict(zip(item_ids, scores))
```

- `zip`이 `(키, 값)` 짝을 내놓고, `dict()`가 그걸 바로 딕셔너리로 만듦.
- **언제 뭘 쓰나**: 그대로 담기 → `dict(zip())` / 변형·필터하며 담기 → 딕셔너리 컴프리헨션
  ```python
  {i: round(s, 2) for i, s in zip(item_ids, scores) if s >= 0.5}
  ```

## range(len())을 피하는 이유

```python
for i in range(len(item_ids)):        # ❌
    result[item_ids[i]] = scores[i]
```
- 매번 인덱싱을 눈으로 따라가야 함 / off-by-one·잘못된 리스트 인덱싱 실수 유발 / 의도 안 드러남.
- 격언: 인덱스가 정말 필요한 게 아니면 `range(len())` 금지. 번호가 필요하면 `enumerate`(다음 학습).

## zip 길이 불일치 함정 (중요)

```python
dict(zip(['A','B','C'], [0.9, 0.3]))          # → {'A':0.9,'B':0.3}  (C 조용히 손실!)
dict(zip(['A','B','C'], [0.9, 0.3], strict=True))  # → ValueError (3.10+)
```
- `zip`은 짧은 쪽에서 멈추고 나머지를 **에러 없이 버림** → 배열 길이 어긋나면 결과가 틀려도 에러 안 남 → 디버깅 어려움.
- 방어: 같은 길이 전제면 `strict=True`(Python 3.10+). 3.8 컨테이너면 `assert len(a) == len(b)`.

## 복습 체크리스트

- [ ] 두 리스트 동시 순회를 `zip`으로 짤 수 있다 (range(len) 안 씀)
- [ ] `dict(zip(a, b))`로 짝짓기를 한 줄로 만들 수 있다
- [ ] 딕셔너리 컴프리헨션 `{k: v for ...}`을 쓸 수 있다
- [ ] `zip`이 짧은 쪽에서 멈춘다는 걸 알고, 전제가 있으면 `strict=True`/assert로 방어한다
