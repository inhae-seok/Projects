# 추천·타겟팅 오프라인 평가 지표

> 정리일: 2026-12-07
> 원재료: [오프라인 평가 지표 분류](../../mentor-notes/recsys_20260409_offline-evaluation-metrics.md) · [Recall 해석·Lift·Novelty 가이드](../../mentor-notes/recsys_20260512_offline_eval_metrics.md) · [Lift@K vs AUC](../../mentor-notes/recsys_20260608_lift-vs-auc-ranking-eval.md)

## 한 줄 요약

정확도 지표(Recall·NDCG 등)의 절대값은 **baseline과 비교해야** 의미가 생기고, baseline을 무엇으로 두느냐(uniform random / 인기 Top-K / 전체 평균 반응률)에 따라 "Lift"가 서로 다른 질문에 답한다. 정확도는 Novelty 같은 품질 지표와, 전역 지표(AUC)는 구간 지표(lift@K)와 **짝으로** 읽는다.

## 개념

### 1. 지표 분류 체계

```
오프라인 평가 지표
├── 정확도 (Accuracy)
│   ├── 순위 고려 없음: Recall@K, Precision@K, HitRate@K, F1@K
│   └── 순위 고려:     NDCG@K, MRR@K, MAP@K
├── 예측 오차: RMSE, MAE
└── 다양성·품질: Coverage, Diversity(ILD), Novelty, Serendipity
```

### 2. 정확도 지표 — 순위 고려 없음

| 지표 | 정의 | 특징 |
|------|------|------|
| **Recall@K** | `\|top K ∩ 정답\| / \|정답\|` | 회수율. 정답이 여러 개일 때 의미(1개면 HitRate와 같음) |
| **Precision@K** | `\|top K ∩ 정답\| / K` | 정밀도. K가 커지면 떨어지는 경향 → Recall과 trade-off |
| **HitRate@K** | 유저별 (정답 ≥1개 → 1) 평균 | 가장 관대. next-item prediction에서 주로 사용 |
| **F1@K** | Precision·Recall 조화평균 | 단독 사용은 드묾 |

### 3. 정확도 지표 — 순위 고려

| 지표 | 정의 | 특징 |
|------|------|------|
| **NDCG@K** | `DCG@K / IDCG@K`, `DCG = Σ rel(i)/log₂(i+1)` | 상위 정답에 가중. 상위 노출이 중요할 때, 정답 여러 개일 때 |
| **MRR@K** | `mean(1 / 첫 정답 순위)` | 첫 정답만 본다(1등=1.0, 2등=0.5, 5등=0.2, K 밖=0). 정답 1개 상황에 적합 |
| **MAP@K** | `AP = Σ[Precision@i × rel(i)] / \|정답\|`의 유저 평균 | IR 표준. 해석이 직관적이나 계산 복잡 |

MAP 예시 (정답={A,C,F}, top 5=[A,B,C,D,F]): `AP@5 = (1/1 + 2/3 + 3/5) / 3 ≈ 0.76`

### 4. 예측 오차 지표

RMSE(`√mean((ŷ-y)²)`, 큰 오차에 민감)·MAE(`mean|ŷ-y|`). 명시적 평점 예측용이라, implicit feedback·순위 추천이 주류가 되며 비중이 줄었다.

### 5. 다양성·품질 지표

정확도만으로는 필터 버블·인기 편중을 못 잡는다.

| 지표 | 정의 | 낮으면 |
|------|------|--------|
| **Coverage** | 추천에 등장한 unique 아이템 / 전체 아이템 | 인기 상품 집중(long-tail 문제) |
| **ILD** | top K 아이템 간 평균 pairwise 거리 | 비슷한 아이템만 추천 |
| **Novelty@K** | `mean_user mean_topK[-log₂ P(item)]`, `P(item) = 학습 기간 해당 아이템 상호작용 수 / 전체` | 인기 아이템 위주 |
| **Serendipity** | Novelty + Relevance 동시 만족 | 정량화 어려워 Human Eval 병행 |

### 6. Baseline 대비 해석 — Recall의 Lift

**Recall@K 절대값만으로 좋고 나쁨을 판단하지 않는다.** 후보 풀 크기에 따라 random으로도 얻는 Recall이 달라지기 때문이다.

```
Random Recall@K ≈ K / |item_pool|          (단순형)
예) 풀 10,000개, K=100 → random recall 1%
```

세 가지 기준선:

```
"뭘 추천해야 할지 모르겠다"  → Uniform Random    ← Uniform Lift 분모
"모르면 인기 상품 줘"        → Popularity Top-K  ← Popularity Lift 분모
"이 유저 취향을 학습해서 줘" → 모델              ← 측정 대상
```

**Uniform Lift@K** — 후보 풀 크기 보정. 풀 크기가 다른 모델끼리 비교할 때 필수.

```
Uniform_Lift@K = Recall@K / (K × avg|GT ∩ pool| / (|pool| × avg|GT|))
```

- 단순형(`K/|pool|`)에 "정답 중 풀 안에 들어 있는 비율"을 곱해 보정한 형태
- 같은 Recall이라도 **큰 풀에서 뽑은 모델이 더 어려운 일을 한 것**

**Popularity Lift@K** — 인기 편향 보정. 분모는 "모든 유저에게 인기 Top-K를 똑같이 추천했을 때의 Recall".

```
Popularity_Lift@K = Recall@K / mean_user[|GT ∩ Top-K-popular| / |GT|]
```

| 값 | 의미 |
|----|------|
| < 1 | 인기 추천보다 못함 — 개인화가 역효과 |
| ≈ 1 | 개인화 효과 없음 |
| > 1 | 진짜 개인화 효과 |

**Recall 분모 두 가지** — `recall_full`(분모 `|GT|`, 비즈니스 직결, 의사결정 기준) vs `recall_covered`(분모 `|GT ∩ 임베딩 보유 아이템|`, 후보 풀 내 ranking 품질 진단용). 풀 크기가 다른 모델끼리 `recall_covered`를 직접 비교하면 분모가 달라 불공정하다.

### 7. 타겟팅의 Lift@K vs AUC

유저를 줄 세워 상위 일부에게만 발송하는 **타겟팅** 문제에서는 다른 종류의 lift를 쓴다.

```
lift@K = (상위 K% 유저의 실제 반응률) / (전체 평균 반응률)
```

| | AUC | lift@K |
|---|---|---|
| 보는 것 | **전체 쌍**의 순위 정확도 | **상위 K%** 구간 집중도 |
| 질문 | 반응자가 비반응자보다 위일 확률? | 상위 K%에 반응이 평균의 몇 배? |
| 범위 | 0.5(랜덤)~1.0 | 1.0(랜덤)~1/base |
| 관점 | 전역·통계적 (모델 건강성) | 국소·운영적 (발송 전략) |
| 용도 | 학습 정상 여부·라벨 오염·누수 진단 | 발송량 vs 성과 의사결정 |

- 공통점: 둘 다 **순위** 지표 — score에 단조 변환을 해도 불변, calibration(절대 확률)과 무관
- AUC는 하위권 순서까지 균등하게 센다 → "상위 일부만 발송"할 때는 쓰지 않는 구간 정확도까지 섞인다. 반대로 lift@K는 K 밖을 전혀 안 본다 → **대체가 아니라 상보**
- 전체 발송(broadcast) 대비 가치는 lift로만 표현된다(AUC는 broadcast와 비교 불가)

운영 확장 — 발송량–커버리지 곡선:

```
coverage(K)        = 상위 K% 발송 시 확보 반응 / 전체 반응
efficiency_lift(K) = coverage(K) / K     (발송 1건당 random 대비 효율)
```

> ⚠️ 원본 간 불일치(용어): "Lift"가 원본마다 다른 정의로 쓰인다. ① Uniform Lift = Recall / random Recall(후보 풀 보정) ② Popularity Lift = Recall / 인기 Top-K Recall ③ 타겟팅 lift@K = 상위 K% 반응률 / 전체 평균 반응률. 앞의 둘은 retrieval(유저→아이템 목록), 셋째는 타겟팅(캠페인→유저 순위)용이다. 원본(Lift vs AUC 노트)도 "다른 종류"라고 명시하므로, 수치를 인용할 때는 어느 lift인지 반드시 붙인다. 또 Uniform Lift의 random baseline은 한 노트 안에서도 단순형(`K/|pool|`)과 보정형(GT 풀 포함률 반영) 두 가지가 나온다 — 리포트에는 보정형 식을 명시한다.

## 언제 쓰나 / 함정

**지표 선택 가이드**

| 상황 | 적합한 지표 |
|------|-----------|
| 정답이 유저당 1개 (next-item) | HitRate@K, MRR@K, NDCG@K |
| 정답이 여러 개 | Recall@K, MAP@K, NDCG@K |
| 상위 노출이 특히 중요 | NDCG@K, MRR@K |
| 후보 풀 크기가 다른 모델 비교 | Uniform Lift@K |
| 개인화의 순수 기여 확인 | Popularity Lift@K |
| 인기 편중·long-tail 확인 | Novelty, Coverage |
| 다양성 | Coverage, ILD@K |
| 세그먼트별 분석 | 슬라이스별 Recall@K + NDCG@K |
| 타겟팅 모델 건강성 | AUC (train/val 괴리로 누수·오염 탐지) |
| 발송량 결정 | lift@K, 발송량–커버리지 곡선 |

**Recall × Novelty 조합 해석**

| Recall | Novelty | 해석 |
|--------|---------|------|
| 높음 | 높음 | 이상적 — 개인화 + 다양성 |
| 높음 | 낮음 | 인기 편향이지만 잘 맞춤 |
| 낮음 | 높음 | 엉뚱한 상품 추천 — **위험** |
| 낮음 | 낮음 | 단순 인기 추천보다 못함 |

**함정**

- Recall 절대값만 보고 모델 우열 판단 — 풀 크기가 다르면 뒤집힐 수 있다. Uniform Lift로 보정
- 비교 리포트는 Recall(full) · Uniform Lift · Popularity baseline Recall · Popularity Lift · Novelty를 **한 표에** 나란히 둔다
- **base 반응률이 극히 작으면 lift는 noise** — base 절대 크기·표본 수를 함께 확인
- AUC가 높아도 상위 집중(lift)이 약할 수 있고, 그 반대도 가능 → 둘 다 본다
- Cold 유저(이력 없음)는 직접 평가 불가 → 테스트 기간에 **첫 구매한 cold 유저를 surrogate**로 쓴다
- 클릭 로그 기반 오프라인 지표는 노출 위치 편향으로 낙관될 수 있다 → [랭킹·타겟팅 편향과 calibration](recsys_20261207_ranking-bias-calibration.md)

## 우리 사례

- **GLIDE 논문 리뷰 중 지표 체계 정리** — 분류·정의·선택 가이드의 출처. [노트](../../mentor-notes/recsys_20260409_offline-evaluation-metrics.md)
- **collab vs twotower 오프라인 비교 설계** — 두 모델의 item 임베딩 풀 크기가 달라 Uniform/Popularity Lift·Novelty·paired bootstrap을 평가 스크립트에 추가하기로 하고, Phase별 Go/No-Go(warm 회귀 허용폭·cold 카테고리 적중·아이템 커버리지 조건)를 정의했다. 구체 임계값은 원본 참조. [노트](../../mentor-notes/recsys_20260512_offline_eval_metrics.md)
- **camp_ranker(캠페인 개인화 랭커) 평가** — AUC로 라벨 오염 전후 모델 건강성을 진단하고, lift@K·발송량–커버리지 곡선으로 "하위 구간 발송 절감 시 손실이 작다"를 보였다. 신상품 캠페인처럼 base 구매율이 극히 낮은 경우 lift가 불안정했다. [노트](../../mentor-notes/recsys_20260608_lift-vs-auc-ranking-eval.md)
