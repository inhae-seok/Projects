> 작성일: 2026-05-12
> 참고 레포: `kurly-dsd-personalized-recommendation-model-hub`
> 관련 티켓: DSD-1142

# 추천 모델 오프라인 평가 지표 가이드

> 정리본: [추천·타겟팅 오프라인 평가 지표](../docs/concepts/recsys_20261207_offline-evaluation-metrics.md)

## 목차

1. [Recall@K 해석 원칙](#1-recallk-해석-원칙)
2. [Uniform Lift@K — 후보 풀 크기 보정](#2-uniform-liftk--후보-풀-크기-보정)
3. [Popularity Lift@K — 인기 편향 보정](#3-popularity-liftk--인기-편향-보정)
4. [Novelty@K — Long-tail 추천 능력](#4-noveltyk--long-tail-추천-능력)
5. [지표 조합 해석](#5-지표-조합-해석)

---

## 1. Recall@K 해석 원칙

**Recall@K 절대값만으로 좋고 나쁨을 판단하지 않는다.** 항상 random baseline과 비교한다.

```
Random Recall@K = K / |item_pool|
```

예: 전시 아이템 30,000개, K=200
- Random Recall@200 = 200 / 30,000 = **0.67%**
- 모델 Recall@200 = 0.28 = **28%**
- → **42배 lift** — 의미 있는 수준

### Recall 분모 두 가지

| 지표 | 분모 | 역할 |
|------|------|------|
| `recall_full` | `\|GT\|` (전체 구매 아이템) | **Primary** — 비즈니스 직결 |
| `recall_covered` | `\|GT ∩ item_emb\|` | **진단용** — 후보 풀 내 ranking 품질 |

- Go/No-Go는 `recall_full` 기준
- 두 모델의 item_emb 풀 크기가 다를 때 `recall_covered` 직접 비교는 불공정 (분모가 달라짐)

---

## 2. Uniform Lift@K — 후보 풀 크기 보정

collab vs twotower처럼 **item_emb 풀 크기가 다른 모델**을 비교할 때 필수.

```
Uniform_Lift@K = Recall@K / (K × avg(|GT ∩ item_pool|) / (|item_pool| × avg(|GT|)))
```

**핵심**: 후보 풀이 작을수록 random baseline이 높아지므로, 같은 Recall@K라도 큰 풀에서 뽑은 모델이 더 우수.

```python
def compute_lift_at_k(recall_full, n_items, ground_truth, item_ids_set, k_list):
    avg_gt_size = np.mean([len(gt) for gt in ground_truth.values()])
    avg_gt_in_pool = np.mean([len(gt & item_ids_set) for gt in ground_truth.values()])
    lift = {}
    for k in k_list:
        random_recall = k * avg_gt_in_pool / (n_items * avg_gt_size)
        lift[k] = recall_full[k] / random_recall if random_recall > 0 else 0.0
    return lift
```

예시:
- collab: item_pool 10k, Recall@200=0.28 → Lift=14배
- twotower: item_pool 50k, Recall@200=0.20 → Lift=50배
- → Recall 절대값은 collab 우위지만, **ranking 품질은 twotower가 3.5배 우수**

---

## 3. Popularity Lift@K — 인기 편향 보정

**"모든 유저에게 인기 Top-K를 동일하게 추천했을 때의 Recall"** 이 분모.

```
Popularity_Lift@K = Recall@K / Popularity_Baseline_Recall@K

Popularity_Baseline_Recall@K = mean over users [|GT ∩ Top-K-popular| / |GT|]
```

```python
top_k_popular = sorted(pool_pop, key=pool_pop.get, reverse=True)[:k]
popularity_recall = mean([len(gt & top_k_popular) / len(gt) for gt in ground_truth.values()])
```

### 해석

| 값 | 의미 |
|----|------|
| Lift < 1 | 인기 추천보다 못함 — **개인화가 오히려 역효과** |
| Lift ≈ 1 | 인기 추천과 비슷 — 개인화 효과 없음 |
| Lift > 1 | 인기 추천을 이김 — **진짜 개인화 효과** |

### 세 baseline 정리

```
"뭘 추천해야 할지 모르겠다"  → Uniform Random    ← Uniform_Lift 분모
"모르면 인기 상품 줘"        → Popularity Top-K  ← Popularity_Lift 분모
"이 유저 취향을 학습해서 줘" → 모델              ← 우리가 측정하는 것
```

---

## 4. Novelty@K — Long-tail 추천 능력

추천된 아이템들이 얼마나 비인기 아이템인지 측정.

```
Novelty@K = mean over users [ mean over Top-K items [ -log₂(P(item)) ] ]

P(item) = 학습 기간 구매 횟수 / 전체 구매 횟수
```

- P 작을수록(비인기) → `-log₂(P)` 큼 → Novelty 높음
- Popularity baseline Novelty보다 **모델 Novelty가 높으면**: long-tail 아이템 실제 노출 중

### 해석 원칙 — Recall과 함께 봐야 함

| Recall | Novelty | 해석 |
|--------|---------|------|
| 높음 | 높음 | 이상적 — 개인화 + 다양성 |
| 높음 | 낮음 | 인기 편향이지만 잘 맞춤 |
| 낮음 | 높음 | 이상한 상품 추천 — **위험** |
| 낮음 | 낮음 | 단순 인기 추천보다 못함 |

twotower의 cold 유저 커버로 인해 Novelty가 자연스럽게 올라가는 게 목표.

---

## 5. 지표 조합 해석

### 최종 비교 리포트 형식

```
| 지표                  | collab  | twotower | 해석                    |
|-----------------------|---------|----------|------------------------|
| Recall@200 (full)     | 0.280   | 0.200    | 절대 성능               |
| Uniform_Lift@200      | 14.0x   | 50.0x    | 후보 풀 크기 보정       |
| Popularity_Recall@200 | 0.200   | 0.150    | 인기 추천만 해도 이 정도 |
| Popularity_Lift@200   | 1.40x   | 1.33x    | 개인화 순수 기여        |
| Novelty@200           | 12.1    | 13.5     | 높을수록 long-tail      |
```

### Phase별 Go/No-Go 기준

| Phase 전환 | 조건 |
|-----------|------|
| Phase 0 → 1 | warm Recall@200 ≥ collab × 0.95 + item_cov ≥ 0.85 |
| Phase 1 → 2 | warm 회귀 ≤ 5% + cold cat_hit_rate@200 ≥ 0.30 |
| Phase 2 성공 | cold Recall@200 ≥ Phase1 × 1.10 + warm 회귀 ≤ 3% |

### cold 유저 평가 방법

구매 이력 없는 cold 유저의 평가는 **test 기간 첫 구매 cold 유저를 surrogate**로 사용.

```python
cold_purchasers = cold_users & set(test_df.m_uuid) & set(twotower_user_emb)
cold_gt = build_ground_truth(test_df, cold_purchasers)
```

---

## 구현 위치

`src/projects/twotower/scripts/offline_eval.py`

- `compute_ranking_metrics()` — 현재 구현됨 (Recall·NDCG·MRR·HitRate·Cat)
- `compute_lift_at_k()` — P0 추가 예정
- `compute_popularity_baseline()` — P0 추가 예정
- `compute_novelty_at_k()` — P0 추가 예정
- `load_item_popularity()` — P0 추가 예정
- `paired_bootstrap()` — P0 추가 예정
