# No.02 리뷰 — 인기 상품 Top-N

**결과**: 정답 ✅ (4개 테스트 케이스 모두 통과, 동점 처리 포함)
**핵심 배울 점**: ① 다중 기준 정렬 = 튜플 key, ② 숫자 내림차순 = `-` 트릭, ③ 편한 도구도 요구사항을 못 맞추면 안 쓴다
**성장 포인트**: Day 1에서 배운 `Counter`를 스스로 적용함 👏

---

## 제출 풀이

```python
def top_n_items(clicks: list[str], n: int) -> list[tuple[str, int]]:
    from collections import Counter
    res = dict(Counter(clicks))
    res = sorted(res.items(), key=lambda kv: (-kv[1], kv[0]))
    return res[:n]
```

사실상 실무에서 그대로 쓰는 수준. 힌트의 튜플 정렬 트릭을 정확히 적용함.

## 왜 `-kv[1]`에 마이너스가 붙나

- `sorted()`는 **오름차순만** 한다.
- 원하는 정렬: 횟수 **내림차순** + 동점이면 ID **오름차순** → 방향이 서로 반대.
- `reverse=True`는 둘 다 뒤집어서 ID까지 내림차순 → 못 씀.
- 해결: 숫자를 음수로 뒤집으면 오름차순 정렬 결과가 내림차순이 됨. `-3 < -2 < -1` → 3이 맨 앞.
- `key`가 튜플 `(-kv[1], kv[0])`을 반환 → 파이썬은 튜플을 첫 원소부터 비교, 같으면 다음 원소. = "1순위, 2순위 기준" 구조.

## `Counter.most_common()`의 함정

```
Counter(['B','A','C']).most_common()  →  [('B',1), ('A',1), ('C',1)]   # 등장 순서 유지, ID 정렬 안 함
sorted(..., key=lambda kv:(-kv[1],kv[0])) → [('A',1), ('B',1), ('C',1)]  # 요구사항 충족
```

- `most_common(n)`은 동점 시 ID 정렬을 보장하지 않음 (등장 순서 유지).
- 동점 처리 규칙이 있으면 → 명시적 `sorted(key=...)`가 더 정확.
- 동점 규칙이 없으면 → `Counter(clicks).most_common(n)` 한 줄로 충분.
- 교훈: **도구의 한계를 알고 고른다.** 편한 지름길이 항상 정답은 아님.

## 작은 개선점

`dict(Counter(clicks))`의 `dict()` 래핑 불필요 — Counter는 이미 dict의 하위 타입이라 `.items()` 바로 사용 가능.

```python
counts = Counter(clicks)
return sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:n]
```

## (심화) 마이너스 트릭의 한계

`-kv[1]`은 값이 **숫자**라서 가능. 문자열 키를 내림차순 정렬하려면 `-` 불가 → 다른 방법 필요.

## 복습 체크리스트

- [ ] 정렬 기준이 2개일 때 `key`가 튜플 `(1순위, 2순위)`를 반환하게 짤 수 있다
- [ ] 숫자 필드를 내림차순 정렬할 때 `-` 트릭을 안 보고 쓸 수 있다
- [ ] `most_common()`이 동점 처리를 보장하지 않는다는 걸 설명할 수 있다
- [ ] "점수 계산 → 정렬 → 상위 N개"가 추천 랭킹의 기본 구조임을 안다
