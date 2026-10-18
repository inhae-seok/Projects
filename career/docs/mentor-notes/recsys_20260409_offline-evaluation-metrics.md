---
date: 2026-04-09
tags:
  - mentor-note
  - recsys
topic: '평가 지표'
summary: '지표 전체 분류 체계 — 순위 고려 유무, 예측 오차, 다양성. 선택 가이드'
---

# 추천 시스템 오프라인 평가 지표

> 출처: GLIDE 논문 리뷰 (arXiv:2603.17540)

## 지표 분류 체계

```
오프라인 평가 지표
├── 정확도 (Accuracy)
│   ├── 순위 고려 없음: Recall@K, Precision@K, HitRate@K, F1@K
│   └── 순위 고려:     NDCG@K, MRR@K, MAP@K
├── 예측 오차: RMSE, MAE
└── 다양성·품질: Coverage, Diversity, Novelty, Serendipity
```

---

## 순위 고려 없는 지표

### Recall@K
전체 정답 중 top K 안에 담긴 비율. **회수율** 중심.
```
Recall@K = |top K ∩ 정답| / |정답|
```
- 정답이 여러 개일 때 의미 있음 (정답 1개면 HitRate와 동일)
- 추천 coverage 관점에서 자주 사용

### Precision@K
top K 추천 중 실제 정답 비율. **정밀도** 중심.
```
Precision@K = |top K ∩ 정답| / K
```
- K가 클수록 떨어지는 경향 (분모가 커짐). Recall과 trade-off 관계

### HitRate@K (HR@K)
유저별 이진값(정답 ≥1개면 1, 없으면 0)의 평균.
```
HR@K = mean([1 if |top K ∩ 정답| > 0 else 0 for each user])
```
- 가장 관대한 지표. 정답이 1개인 next-item prediction에서 가장 많이 사용

### F1@K
Precision과 Recall의 조화평균. 단독으로 쓰이는 경우는 드묾.
```
F1@K = 2 × Precision@K × Recall@K / (Precision@K + Recall@K)
```

---

## 순위를 고려하는 지표

### NDCG@K
순위가 높은 정답일수록 더 많은 점수. **랭킹 품질** 측정.
```
DCG@K  = Σ rel(i) / log₂(i+1)
NDCG@K = DCG@K / IDCG@K   (0~1로 정규화)
```
- 서빙에서 상위 노출이 중요한 경우에 적합. 여러 정답이 있을 때 특히 유의미

### MRR@K (Mean Reciprocal Rank)
첫 번째 정답이 몇 순위에 있는가. **첫 번째 정답**에 집중.
```
RR (유저 1명) = 1 / (첫 번째 정답의 순위)
MRR@K = mean(RR for each user)
```

| 첫 정답 순위 | RR |
|------------|-----|
| 1등 | 1.000 |
| 2등 | 0.500 |
| 5등 | 0.200 |
| top K 밖 | 0.000 |

- 두 번째 이후 정답은 무시 → 정답이 1개인 상황에 잘 맞음

### MAP@K (Mean Average Precision)
순위별 Precision을 정답이 나올 때마다 평균.
```
AP@K (유저 1명) = Σ [Precision@i × rel(i)] / |정답|
MAP@K = mean(AP@K for each user)
```
예시 (정답={A,C,F}, top 5 = [A, B, C, D, F]):
```
순위 1 → A 정답: Precision@1 = 1/1 = 1.00
순위 3 → C 정답: Precision@3 = 2/3 = 0.67
순위 5 → F 정답: Precision@5 = 3/5 = 0.60
AP@5 = (1.00 + 0.67 + 0.60) / 3 = 0.76
```
- 정보 검색(IR) 분야 표준 지표. NDCG보다 해석이 직관적이나 계산 복잡

---

## 예측 오차 지표 (Rating Prediction)

명시적 평점(1~5점) 예측 모델에 사용. implicit feedback 기반이 주류가 되면서 사용 빈도 감소.

```
RMSE = √(mean((예측 평점 - 실제 평점)²))   ← 큰 오차에 민감
MAE  = mean(|예측 평점 - 실제 평점|)
```
- Netflix Prize(2009) 시절 주요 지표. 평점 예측보다 순위 추천이 더 실용적이라는 인식 확산 후 비중 감소

---

## 다양성·품질 지표

정확도만으로는 필터 버블, 인기 상품 편중을 잡아내지 못함.

| 지표 | 정의 | 낮으면 |
|------|------|--------|
| **Coverage** | 추천에 등장한 unique 아이템 / 전체 아이템 | 인기 상품에만 집중 (long-tail 문제) |
| **ILD** (Intra-List Diversity) | top K 아이템 간 평균 pairwise 거리 | 비슷한 아이템만 추천 |
| **Novelty** | mean(-log₂(popularity(i))) | 인기 아이템 위주 추천 |
| **Serendipity** | Novelty + Relevance 동시 만족 | 정량화 어려워 Human Eval 병행 |

---

## 지표 선택 가이드

| 상황 | 적합한 지표 |
|------|-----------|
| 정답이 유저당 1개 (next-item) | HitRate@K, MRR@K, NDCG@K |
| 정답이 여러 개 (multi-label) | Recall@K, MAP@K, NDCG@K |
| 상위 노출이 특히 중요 | NDCG@K, MRR@K |
| 단순 coverage 확인 | HitRate@K, Recall@K |
| 다양성 측정 | Coverage, ILD@K |
| 인기 편중 문제 확인 | Novelty, Coverage |
| 세그먼트별 분석 필요 | 슬라이스별 Recall@K + NDCG@K |
