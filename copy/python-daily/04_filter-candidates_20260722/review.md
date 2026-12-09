# No.04 리뷰 — 추천 후보 필터링 (리스트 컴프리헨션)

**결과**: 정답 ✅ (loop/comprehension 두 버전 모두 4개 케이스 통과, 결과 일치)
**핵심 배울 점**: ① for↔컴프리헨션 부품 대응, ② `if` 위치 2가지(필터=뒤 / 값선택=앞+else), ③ 부수효과엔 쓰지 말 것

---

## 제출 풀이

```python
# 방법 1 — for문
def filter_candidates_loop(items, min_score):
    result = []
    for item_id, score in items:
        if score >= min_score:
            result.append(item_id)
    return result

# 방법 2 — 컴프리헨션 (경계값 >= 정확)
def filter_candidates(items, min_score):
    return [item_id for item_id, score in items if score >= min_score]
```

## for문 → 컴프리헨션 부품 대응

```python
[ item_id  for item_id, score in items  if score >= min_score ]
   ↑담을값        ↑반복                      ↑필터조건(맨 뒤)
```

읽기 순서 ≠ 실행 순서. "무엇을(맨 앞) / 어디서 돌며(가운데) / 어떤 조건일 때만(맨 뒤)".

## ⚠️ 가장 흔한 함정: `if` 위치 2가지

```python
# ① 필터링(걸러내기): if가 맨 뒤, else 없음 → 결과 개수 줄 수 있음
[x for x in items if cond]

# ② 조건부 값(삼항): if...else가 맨 앞, else 필수 → 결과 개수 그대로
[a if cond else b for x in items]
```

- 거를 때 → `if` 뒤, else 없음
- 값을 고를 때 → `if...else` 앞
- 헷갈리면 SyntaxError 또는 개수 오류. 이번 문제는 ①(필터링).

## 언제 쓰고 언제 피하나

| 쓰기 좋음 ✅ | 피함 ❌ |
|------------|--------|
| 단순 변환/필터 | if/elif/else 여러 갈래 |
| 한 줄에 읽힘 | 한 줄이 너무 길다 → for문이 명확 |
| 결과 리스트가 목적 | 부수효과 목적 |

부수효과 금지 예:
```python
[print(x) for x in items]   # ❌ 쓰레기 [None,...] 생성 → 그냥 for문 쓸 것
```
→ 컴프리헨션은 "새 리스트를 돌려받을 때"만.

## loop 버전은 버리나?

아니오. 단순 필터는 컴프리헨션 선호, 조건 3~4개로 얽히면 loop가 더 읽힘. 기준 = 짧은 게 아니라 **읽기 쉬운 것**.

## 추천 시스템 연결점

이 한 줄 = post-filter / score threshold. model-hub의 점수 기반 후보 필터링 코드가 이 형태.

## 복습 체크리스트

- [ ] for/if/append 3줄을 컴프리헨션 한 줄로 바꿀 수 있다
- [ ] 필터 `if`(맨 뒤)와 삼항 `if...else`(맨 앞)를 구분해서 쓴다
- [ ] 부수효과(print 등)엔 컴프리헨션을 쓰지 않는다
- [ ] "짧은 코드"가 아니라 "읽기 쉬운 코드"가 기준임을 안다
