# No.06 리뷰 — 추천 리스트에 순위 매기기 (enumerate)

**결과**: 정답 ✅ (3개 테스트 케이스 모두 통과)
**핵심 배울 점**: ① `enumerate(seq, start=1)`로 시작 번호 지정, ② 계산은 흩뿌리지 말고 출발점에서 정한다, ③ 번호 세기는 수동 카운터 대신 enumerate에 맡긴다
**성장 포인트**: enumerate + 리스트 컴프리헨션을 한 줄로 조합 👏

---

## 제출 풀이

```python
def add_ranks(item_ids):
    return [(order + 1, item_id) for order, item_id in enumerate(item_ids)]
```

No.04(컴프리헨션) + enumerate 조합. 완벽히 정답.

## 한 끗 더: start=1로 +1 제거

```python
return [(rank, item_id) for rank, item_id in enumerate(item_ids, start=1)]
```

- `order + 1`: "0부터 세고 결과에서 +1" 계산이 코드에 흩어짐.
- `start=1`: "애초에 1부터 센다"를 출발점에 못 박음 → +1 고민 불필요. 변수명도 `rank`가 의도 명확.
- 둘 다 정답. `+1`이 더 명확한 경우도 있음(0-기반 인덱스 병용 시). 감각: 계산을 흩뿌리기보다 출발점에서 정한다.

## 왜 수동 카운터를 피하나

```python
rank = 0
for item_id in item_ids:
    rank += 1                     # 깜빡하면 전부 같은 순위, 위치 틀리면 off-by-one
    result.append((rank, item_id))
```
- 증가 줄 누락/위치 오류로 버그. 줄 증가. rank 값 사람이 추적.
- enumerate는 번호 관리를 파이썬에 위임 → 실수 여지 제거.
- No.05 `range(len())` 회피와 동일 원리: 직접 세지 말고 세는 도구에 맡겨라.

## enumerate는 zip과 형제

- `zip(a, b)` → `(a원소, b원소)`
- `enumerate(a)` → `(번호, a원소)` ≈ `zip(번호들, a)`
- 둘 다 "여러 흐름 나란히 순회" 도구.

## 복습 체크리스트

- [ ] `enumerate(seq, start=1)`로 1부터 순번을 매길 수 있다
- [ ] 수동 카운터(`rank += 1`)의 버그 위험을 설명할 수 있다
- [ ] enumerate와 zip이 같은 계열(나란히 순회)임을 안다
- [ ] 순위가 추천 평가지표(Recall@k/NDCG@k)의 기반임을 안다
