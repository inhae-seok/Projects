# No.04 — 추천 후보 필터링

**난이도**: ⭐⭐ (입문+)
**주제**: 리스트 컴프리헨션 (조건 필터링 + 값 추출)
**소요 예상**: 15~20분

---

## 문제

추천 시스템은 모델이 매긴 **점수(score)**를 기준으로, 점수가 너무 낮은 후보는 걸러냅니다(이걸 score threshold, post-filter라고 부릅니다).

`(상품ID, 점수)` 튜플의 리스트와 최소 점수 `min_score`가 주어질 때, **점수가 `min_score` 이상인 상품의 ID만** 원래 순서대로 담은 리스트를 반환하는 함수 `filter_candidates`를 완성하세요.

## 입력

- `items` (list of tuple): `[(상품ID, 점수), ...]` — 점수는 float
- `min_score` (float): 이 값 **이상**(`>=`)인 상품만 남긴다

## 출력

- list of str: 조건을 통과한 **상품 ID만** 담은 리스트 (점수는 버림), 원래 순서 유지

## 예시

```python
filter_candidates([("A", 0.9), ("B", 0.3), ("C", 0.75)], 0.7)
# → ["A", "C"]          # B는 0.3 < 0.7 이라 탈락, 점수는 버리고 ID만

filter_candidates([("A", 0.5), ("B", 0.5)], 0.5)
# → ["A", "B"]          # 경계값 0.5는 통과 (>= 이므로)

filter_candidates([], 0.7)
# → []

filter_candidates([("A", 0.1)], 0.9)
# → []                  # 통과한 게 없으면 빈 리스트
```

## 제약

1. 기준은 **이상(`>=`)** — 경계값(`min_score`와 정확히 같은 점수)은 통과시킨다.
2. 결과에는 **ID만** 담는다 (점수는 버린다).
3. 원래 순서를 유지한다.

---

## 이번 문제의 목표: 두 가지 방법으로 풀어보기

이번엔 **같은 문제를 두 방식으로** 풀어보세요. 이게 오늘의 핵심 학습입니다.

**방법 1 — for문으로 (지금까지 하던 방식)**
```python
def filter_candidates(items, min_score):
    result = []
    for item_id, score in items:
        if score >= min_score:
            result.append(item_id)
    return result
```

**방법 2 — 리스트 컴프리헨션으로 (한 줄)**

방법 1의 for/if/append를 **한 줄로 압축**하는 문법이 있습니다. 아래 빈칸을 채워보세요:

```python
def filter_candidates(items, min_score):
    return [ ______ for item_id, score in items if ______ ]
```

- `[ 무엇을담을지 for 변수 in 리스트 if 조건 ]` 구조입니다.
- "무엇을 담을지" = 결과 리스트에 넣고 싶은 값 (여기선 상품 ID)
- "if 조건" = 통과 조건 (여기선 점수 기준)

`solution.py`에는 두 버전 모두 작성할 수 있게 함수 2개를 만들어뒀어요. 둘 다 채워보고 "코멘트해줘" 하시면, 컴프리헨션을 언제 쓰고 언제 피해야 하는지 알려드릴게요.
