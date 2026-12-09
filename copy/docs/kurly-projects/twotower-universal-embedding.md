# Two-Tower 범용 임베딩 구축

> 작성일: 2026-11-05 | 기간: 2026-04 ~ (운영 중) | 에픽: [DSD-1141](https://kurly0521.atlassian.net/browse/DSD-1141)(2Q) → [DSD-1558](https://kurly0521.atlassian.net/browse/DSD-1558)(3Q)
> 코드: `kurly-dsd-personalized-recommendation-model-hub/src/projects/twotower/`
> 원천 문서: [산출물 인덱스](../../../work-log/recommendation/output/20260506_twotower/README.md) · [실험 종합(최종)](../../../work-log/recommendation/output/20260506_twotower/20260615_twotower-evaluation-summary.md) · [모델 상세](../../../work-log/archive/universal-embedding/output/20260612_universal-embedding-intro/03-two-tower.md) · [Confluence 온라인 A/B](https://kurly0521.atlassian.net/wiki/spaces/DataSpace/pages/5941464700/retrieval+RuleBased)

이 문서의 뼈대는 세 질문이다.

1. 문제 정의와 그 문제를 고른 이유
2. 가설과 검증 지표, 그 지표를 택한 근거
3. 결과와 실행된 액션, 임팩트(수치)

---

## 1. 문제 정의

### 배경 — 팀에 범용 임베딩이 필요했다

추천·마케팅 개인화가 각자 후보를 만들고 있어, 여러 지면이 함께 쓸 수 있는 **공용 유저·상품 표현**이 없었다.

기존 운영 임베딩 collabembv1은 **구매 기반 협업 임베딩**이라 범용으로 쓰기 어려웠다.

| 한계 | 실측 |
|------|------|
| 상품 커버리지 | 활성 상품의 **40.8%**만 임베딩 보유. 구매 이력이 있는 상품만 학습된다 |
| 유저 커버리지 | warm 활성 유저의 **72.1%**("2회 이상 구매" 조건). **cold 유저(90일 무구매)는 0%** — 추천 불가 |
| 신호 | 구매만 사용. 클릭·장바구니 같은 탐색 신호를 쓰지 못한다 |

### 목표

Two-Tower 기반 임베딩으로 아래 세 가지를 한 모델에서 해결한다.

1. **cold-start 해소** — 구매가 없는 유저도 프로필·클릭으로 임베딩을 만든다
2. **추천 대상 확장** — 구매 이력이 있는 상품에서 **전 상품**으로 넓힌다 (텍스트 타워가 신상품도 커버)
3. **탐색 시그널 강화** — 구매 외에 클릭·장바구니 담기를 학습에 쓴다

**왜 Two-Tower인가** — 유저와 상품이 같은 128차원 공간에 놓여, 유저 벡터로 상품을 바로 ANN 검색(user→item)할 수 있다. 콘텐츠 신호(텍스트·카테고리)와 행동 신호(시퀀스)를 한 모델에서 결합하므로 cold-start와 협업 신호를 함께 다룬다.

| | contentemb | collabemb | **Two-Tower** |
|---|---|---|---|
| 입력 신호 | 텍스트만 | 구매 시퀀스만 | **텍스트 + 행동** |
| user↔item 공간 | 분리 | 동일 공간 | **동일 공간** |
| cold-start | 강함 | 약함 | **강함** |

---

## 2. 모델 설계

### 2-1. 전체 구성 — 콘텐츠 임베딩을 먼저 만들고, Two-Tower가 입력으로 흡수한다

| 임베딩 | 역할 |
|--------|------|
| **콘텐츠 임베딩**(contentembv2) | 텍스트·속성이 비슷한 상품을 찾는다. 모수 확보, Two-Tower 입력(GTE·SID) 제공 |
| **Two-Tower** | 사용자 취향 기준으로 비슷한 상품을 찾는다. 개인화 retrieval |

### 2-2. 콘텐츠 임베딩 (contentembv2)

- **피처**: 상품명, 브랜드, 카테고리, 검색어, 설명(short description·OCR·CMS 설명)
- **구조**: GTE(사전학습 언어모델, 고정, 3072차원) → encoder로 16차원 압축 → decoder로 복원(복원 loss 최소화). 압축 표현에 **RQ-VAE**(코드북 256 × 4레벨)를 걸어 **Semantic ID(SID) 4자리**를 함께 만든다
- **loss**: `복원 loss + 양자화 loss + 카테고리 loss`. 3072→16 압축은 192:1이라 복원 loss만으로는 무엇을 남길지 자유도가 크다. 카테고리 head를 붙여 "최소한 카테고리는 구분하라"는 제약을 준다
- **평가 지표**

| 지표 | 정의 | 결과 (prod, 2026-05-14) |
|------|------|------|
| Coverage | 활성 상품 중 임베딩 보유 비율 | **99.4%** (v1 50.8%) |
| Collision Rate(CR) | 서로 다른 상품이 같은 SID 4자리를 갖는 비율. 동일 상품명(옵션 변형) 보정 후 | **22.75%** (임계 ≤25%) |
| 카테고리 purity | SID1 버킷이 카테고리 경계를 따르는가 | 소카테고리의 **86%**가 단일 SID1에 집중 |
| 정성 평가 | 충돌 샘플이 실제로 의미가 유사한가 | 반려동물·닭/오리고기 등 텍스트가 실제로 비슷한 상품군에서 충돌 |

- best 모델은 loss가 아니라 **CR 최솟값**으로 고른다. loss가 낮아도 코드북이 붕괴하면 CR이 높을 수 있어서다

### 2-3. Two-Tower 아키텍처

```
   User Tower                                Item Tower
 ┌──────────────────────┐              ┌──────────────────────┐
 │ 구매·장바구니 SID 시퀀스 │              │ GTE 텍스트 임베딩      │
 │ 클릭 SID 시퀀스         │              │ + 카테고리(대/중/소)   │
 │ + 프로필(센터/등급/연령  │              │ + 가격 버킷 + SID      │
 │   /성별/가입경과일)     │              │                        │
 │ + 집계(카테고리 비율,   │              │                        │
 │   구매주기 버킷)        │              │                        │
 └──────────┬───────────┘              └──────────┬───────────┘
   Transformer ×2 (buy / clk)            Text Branch + Struct Branch
   (+ time positional enc)                        │
     → gated fusion → Fusion MLP              Fusion MLP
            │                                      │
   user emb (128-dim)  ◄──── dot product ────►  item emb (128-dim)
                              │
                       In-batch softmax loss
                       (+ Log-Q correction, τ=0.07)
```

**Item Tower**

| 피처 | 인코딩 |
|------|--------|
| GTE 텍스트 임베딩 (contentembv2 캐시 재사용) | Text Branch MLP 3072 → 256 |
| 카테고리 대/중/소 | 임베딩 lookup |
| 가격 | 분위수 버킷 → 임베딩 |
| SID 4레벨 | 레벨 공통 테이블(257×8)에서 레벨별 8차원 lookup → **concat** 32차원 |

텍스트 브랜치(256)와 구조 브랜치(64)를 concat해 Fusion MLP로 128차원을 만든다.

**User Tower**

| 피처 | 인코딩 |
|------|--------|
| 구매·장바구니 시퀀스 (90일, 최근 70건) + 행동 타입 | Transformer(buy) + time PE |
| 클릭 시퀀스 (상품 상세 조회, 14일, 최근 30건) | Transformer(clk) + time PE |
| 프로필: 센터·등급·연령대·성별·가입 경과일 | 임베딩 / 분위수 버킷 |
| 집계: 카테고리 선호 비율, 구매 주기(16버킷) | 수치 / 분위수 버킷 |

- 시퀀스 토큰은 처음부터 상품 ID가 아니라 SID 임베딩이었다. Exp 5_b까지는 SID level 1만, **Exp 6_b부터 level 1~4 임베딩의 합**을 쓴다
  - 합산은 **상품 하나 안의 레벨 축**에서 일어난다. 레벨별 테이블(`nn.Embedding(257, 128)` × 4)에서 128차원 벡터 4개를 꺼내 원소별로 더하므로 `(B, L, 128)` × 4 → `(B, L, 128)`. 시퀀스 길이 L은 그대로이고, 상품 간 요약은 Transformer 뒤 CLS에서만 일어난다 (`user_tower.py:95-98`, `:177-180`)
  - SID **코드**는 contentembv2(RQ-VAE)가 만들지만, 코드에 붙는 **벡터**는 Two-Tower가 랜덤 초기화 후 행동 데이터로 학습한다(콘텐츠 임베딩 벡터를 불러오지 않는다). 콘텐츠 임베딩은 "어떤 상품끼리 같은 칸을 쓸지"를 정하고, 칸의 의미는 행동이 채운다
  - Item Tower는 같은 SID를 **concat**(8×4=32차원)으로 쓴다. 타워마다 결합 방식이 다르며, 두 방식을 같은 자리에서 비교한 실험은 없다
- **구매·클릭 분리(dual-sequence)와 gated fusion** — 두 채널을 서로 다른 Transformer로 인코딩하고 gate로 합친다.
  - `g = σ(MLP[buy_cls, clk_cls, has_buy, has_clk, buy_len, clk_len])`, `seq_out = g·buy_cls + (1−g)·clk_cls`
  - warm은 g→1로 구매 표현을 보호하고, 구매가 없는 cold는 g→0으로 클릭만으로 임베딩을 만든다
  - 클릭은 **입력 전용**이다. 정답 라벨에는 넣지 않는다
  - 결합 방식 비교: concat+projection은 cold에서 빈 클릭 채널이 노이즈로 들어와 △, **gated sum 채택**

**학습**

- **라벨**: 학습 기준일 이후 구매(+장바구니 담기) graded label. 시퀀스는 과거, 라벨은 미래로 나눠 누수를 막는다(PIT)
- **warm + cold 동시 학습** — warm 학습 후 cold fine-tuning(two-stage)은 cold recall@5 −40.6%로 기각했다
- **loss**: In-batch softmax + Log-Q popularity correction. 배치 안 다른 유저의 정답 상품을 negative로 쓰고, 인기 상품이 negative로 과다 추출되는 편향을 보정한다(Yi et al., 2019)

```
L = -(1/B) Σ_u log [ exp(z(u,i⁺)) / Σ_{j∈B} exp(z(u,j)) ]
z(u,j) = s(u,j)/τ - log Q(j)     # s=내적, τ=0.07, Q(j)=인기 기반 샘플링 확률
```

- 랜덤 수준 loss는 `log(256) ≈ 5.545`다. 이보다 낮아야 학습된 것이다(운영 모델 best_val_loss 4.95)
- 학습 설정: warm 1.5M · cold 1.0M 상한, batch 256, lr 1e-4, early stopping(patience 2, `min_delta=0.008`)
- 컴퓨팅: `twotower-gpu` 노드풀 (g6.4xlarge GPU), train 주 1회 · infer 일 1회

### 2-4. 서비스 제공

```
Airflow DAG(twotower): preprocess → train | infer → upload_to_bq → monitor(커버리지·챔피언 게이트)
```

1. **PostgreSQL(pgvector) 적재** — ivfflat 인덱스. 벡터를 `lists`개 클러스터로 나눠 두고, 조회 시 쿼리와 가까운 `probes`개 클러스터만 탐색한다 (item `lists` 193 / `probes` 11)
2. **추천 API retriever** — 서빙 API `cart-based-recommended` 프로젝트의 retriever가 Two-Tower 상품 임베딩으로 후보를 뽑는다
3. **BQ 적재(DS 공유용)** — `recommendation_model_hub.{user,item}_embeddings_twotower_1d`. 마케팅 앱푸시 candidate_retrieval이 이 테이블로 user→item 후보를 만든다

---

## 3. 실험 설계

### 3-1. 목표

1. 커버리지를 넓히는 과정에서 **기존 warm 유저 성능은 하한으로 지킨다**
2. 그 위에서 **cold 유저 recall**과 **탐색성(novelty 등)**을 개선한다

### 3-2. 설계

**baseline** — 기존 협업 임베딩 collabembv1. 대체할 대상이므로 "바꿔도 되는가"를 같은 유저·같은 상품 풀에서 직접 판정한다. 초기 성공 기준은 "공통풀 recall@50 ≥ collab + warm 유저 커버리지 ≥ 60%"였고 Exp 3에서 달성했다. 다만 상위 순위(recall@10·NDCG)가 크게 뒤져 2단계는 그 격차를 줄이는 데 집중했고, 3단계부터 warm recall을 하한으로 두고 cold·탐색을 개선하는 방향으로 진행했다(아래 3-3 단계별 흐름).

**평가 셋업**

| 항목 | 값 |
|------|-----|
| 학습 기준일 | 2026-05-01 |
| 정답(GT) | 2026-05-02 ~ 05-09 구매 (`gmv_kurly > 0`, 증정품 제외) |
| warm / cold | 최근 90일 구매 이력 유무 |
| 공정 비교 | collab과 비교할 때는 두 모델 공통 상품 풀(~31k) 기준 recall. 실험 간 비교는 **동일 유저 교집합**(gt 407,643명)으로 재계산 |

**평가 지표 — warm recall은 하한, cold recall·탐색성은 개선 대상**

| 구분 | 지표 | 근거 |
|------|------|------|
| **하한 (guardrail)** | warm 구매 GT **recall@K** ≥ 현 최선 × 0.97 / item coverage ≥ 0.95 | 비즈니스 KPI가 구매다. 기존 협업 임베딩이 커버하던 warm 유저 성능은 지키되, 소폭(3%) 하락까지는 허용해 탐색 쪽 실험이 구매 recall 하나로 기각되지 않게 했다 |
| **개선 대상** | cold 구매 GT recall@K | 협업 임베딩이 추천하지 못하던 cold 유저가 Two-Tower 도입의 핵심 명분이다. warm과 분리해야 cold 개선이 warm 변동에 가려지지 않는다 |
| **개선 대상** | 탐색성 — Novelty(인기도 기반)·시장 미구매율·평균 인기도, 카테고리 폭(중분류 수·CatHitRate) / 보조: 개인 미구매율 | 구매 recall만 보면 인기 상품 회수에 보상이 쏠려 베스트셀러 위주 추천이 된다 |
| 보조 | NDCG·HitRate·신규/재구매 분해 recall | 진단용 |
| 온라인 위임 | CTR·CVR·매출 | 탐색성이 매출에 주는 효과는 A/B로만 판단. 오프라인은 분포 차이까지만 본다 |

> 정답(GT)은 구매로 고정했다 — 클릭을 학습 입력으로 넣고 클릭으로 평가하면 순환 논리가 된다.
> retrieval은 정밀 정렬이 아니라 정답을 후보에 넣는 것이 역할이라 recall을 본다.

**탐색성 지표의 기준 — 시장 vs 유저**

| 지표 | 기준 | 정의 |
|------|------|------|
| Novelty | 시장 | `mean(-log2 pop(i))`, i ∈ Top-K — 학습 기간 구매 수 기반 자기정보량. 덜 팔린 상품일수록 크고, 유저 정보는 들어가지 않는다 (`offline_eval.py:426`, `:541`) |
| 시장 미구매율 | 시장 | 추천 중 시장에서 90일간 팔리지 않은 상품 비율 |
| 개인 미구매율 | 유저 | 추천 중 그 유저가 과거 180일 안에 사지 않은 상품 비율. 구매 이력 수에 강하게 연동(Spearman −0.81~−0.88)돼 보조로만 봤다 |
| 신규 recall | 유저 | 실제로 처음 산 상품을 후보에 넣었는가 (4단계 primary) |

- novelty는 개념상 "사용자가 모르는 항목"(사용자 기준)으로 설명되지만, 오프라인에서는 "안다"를 관측할 수 없어 인기도 기반 자기정보량을 대리 지표로 쓰는 경우가 통상적이다. 우리 Novelty는 이 인기도 기반 정의다. 사용자 기준에 가까운 지표는 개인 미구매율이다

### 3-3. 단계별 실험 흐름

| 단계 | 실험 | 목표 | 판정 기준 | 주요 시도 | 결과 |
|------|------|------|----------|----------|------|
| 1 | Exp 0~3 | collab을 대체할 수 있나 | 공통풀 recall@50 ≥ collab, warm 커버리지 ≥ 60% | warm·cold 통합 학습(구매 신호만, cold는 프로필), 학습 유저 2배 | 공통풀 R@50 collab 대비 +6.4%로 역전. 단 공통풀 R@10 −27.6%, NDCG@10 −43.4%, 전체 R@50 −8.4% |
| 2 | Exp 4~11 | **상위 순위 격차 해소** | 공통풀 recall@K≤20 (2026-05-29 확정). NDCG·MRR은 격차 진단용. Exp 6_b부터 전체 recall@50 병행 | 행동 신호 확장(탐색·찜·클릭 혼합 ❌ → 장바구니 행동·라벨 ✅), SID 1→1~4 합 ✅, negative 강화(배치 512 △, hard negative ❌) | 공통풀 R@10 collab 역전(Exp 7 +8.9%), NDCG@10 격차 −43% → −7% |
| 3 | Exp 12~12-c | cold·탐색 보강 | warm recall ≥ 현 최선 × 0.97, cold recall·탐색성 개선, NDCG@10·20 비퇴행 | 클릭을 별도 시퀀스로 분리해 gate로 결합, gate에 구매·클릭 시퀀스 길이 입력, cold 유저 클릭 반영 | cold R@50 +20%. 탐색성은 미개선(인기 쏠림 심화) |
| 4 | Exp 13 | 신규(첫구매) 발굴 특화 | 신규 recall ↑, 전체 recall ≥ 0.97 × 12-c, 재구매 비퇴행 | 처음 사는 상품의 정답 가중치 1.3배 | 신규 +0.6~1.3%, 재구매 −3.2~−6.9%, 다양성 지표도 노이즈 수준 → 기각 |

- **1→2단계**: Exp 3 이후 NDCG·MRR@10 −43% 격차의 원인으로 네 가지 가설(in-batch negative 부족, 시퀀스 집계 단위, SID 계층 미활용, 프로필의 시퀀스 희석)을 세우고 주 지표를 낮은 K로 바꿨다 ([격차 진단](../../../work-log/recommendation/output/20260506_twotower/20260522_twotower-vs-collabembv1-diagnosis.md))
- **2→3단계**: 다양성 분석에서 구매 recall 단일 축이 탐색형 모델을 구조적으로 불리하게 평가한다는 것을 확인해, warm recall은 하한으로, cold·탐색성은 개선 대상으로 재정의했다
- **4단계의 목표**는 시장 기준 novelty가 아니라 유저 기준 신규 구매 recall이었다. 재구매는 단순 빈도 룰이 모델보다 2.1배 잘 맞히므로 모델은 신규 발굴에 특화하자는 가설이었다
- NDCG는 성공 기준으로 쓰지 않았다. 2단계에서는 진단, 3단계에서는 비퇴행 조건, 이후는 관찰 지표다

**상위 순위 지표 추이 (warm, collab 대비)**

| 시점 | 공통풀 R@10 | NDCG@10 | MRR@10 |
|------|------------|---------|--------|
| collab | 0.1214 | 0.1297 | 0.2863 |
| Exp 3 | 0.0884 (−27.6%) | 0.0735 (−43.4%) | 0.1639 (−42.7%) |
| Exp 5_b | 0.0888 (−26.9%) | 0.0723 (−44.3%) | 0.1603 |
| Exp 6_b | **0.1265 (+4.2%)** | 0.1174 (−9.5%) | 0.2662 |
| Exp 7 | **0.1322 (+8.9%)** | 0.1210 (−6.7%) | 0.2706 |
| Exp 12-c | 공통풀 R@20 +14.9%, R@50 +28.5% | R@5·NDCG@5·MRR@5는 여전히 collab 우위 | |

### 3-4. 실험 계보 — 무엇이 채택·기각됐나

| 가설 | 실험 | 결론 |
|------|------|------|
| cold 유저 통합 학습 | Exp 1·3 | ✅ collab 첫 역전(공통풀 recall@50 +6.4%), cold 커버리지 0% → 77.6% |
| in-batch negative 확대 (batch 512) | Exp 5_b | ✅ 방향 유효 |
| 주문 단위 시퀀스(mean pooling) | Exp 5_a | ❌ 주문 내 상품 정보 소실 |
| 시퀀스 토큰 SID level 1 → 1~4 합산 + 시퀀스 길이 50→70 (동시 변경) | Exp 6_b | ✅ Exp 5_b 대비 recall(전체)@50 +21.9%, collab 대비 공통풀 +25% |
| 장바구니 **행동** 시퀀스 추가 | Exp 7 | ✅ |
| 클릭을 **구매 시퀀스에 혼합** | Exp 4·10 | ❌ 클릭 노이즈가 구매 선호를 희석(warm −6%) |
| cross-batch negative (FIFO 큐) | Exp 8 | ❌ recall@50 −6.1%. 인기 상품 중복으로 false negative 누적. 단 탐색성은 전 실험 최고 |
| two-stage (warm → cold fine-tuning) | Exp 2·9-A | ❌ cold recall@5 −40.6% |
| 장바구니 **graded label** | Exp 11 | ✅ warm/cold recall +12% |
| 클릭 **별도 채널** + gated fusion | Exp 12 | △ 단독은 warm −2~5% |
| gate 입력에 시퀀스 길이 추가 | Exp 12-b | ✅ warm 회복 (Exp 11 추월) |
| cold 클릭 시퀀스 복원 (버그 수정) | **Exp 12-c** | ✅ **최종 채택** — cold recall@50 +20% (vs 12-b) |
| 첫 구매 graded boost 1.3 (신규 발굴 특화) | Exp 13 | ❌ 신규 recall +0.6~1.3% 미미, 재구매 −3.2~−6.9% |

**핵심 패턴**
- 장바구니는 구매 의도가 강한 신호(전환율 47%)라 라벨·행동 어느 쪽으로 넣어도 성공했다
- 클릭은 **어떻게 넣느냐**가 갈랐다. 구매 시퀀스에 섞으면 노이즈지만, 별도 채널 + gate로 warm 희석을 막으면 구매가 없는 cold에서 유일한 개인화 신호가 된다
- warm/cold를 나눠 평가했기 때문에 cold 클릭 누락 버그를 찾았다. 통합 지표만 봤다면 놓쳤을 개선이다

---

## 4. 결과

### 4-1. 오프라인 — 최종 모델 Exp 12-c

**warm 유저** (gt 407k, 전체 상품 풀)

| 지표 | collab | Exp 6_b | **Exp 12-c** | vs collab |
|------|:--:|:--:|:--:|:--:|
| 유저 커버리지 | 72.1% | 60.7% | **100%** | — |
| Recall@20 | 0.1409 | 0.1391 | 0.1609 | +14.2% |
| NDCG@20 | 0.1358 | 0.1279 | 0.1439 | +6.0% |
| Recall@50 | 0.1861 | 0.2058 | **0.2380** | **+27.9%** |
| NDCG@50 | 0.1517 | 0.1520 | 0.1717 | +13.2% |
| HitRate@50 | 0.6437 | 0.6804 | 0.7233 | +12.4% |

**cold 유저** (gt 41k) — collab은 cold 추천 불가

| 지표 | Exp 6_b | **Exp 12-c** | vs 6_b |
|------|:--:|:--:|:--:|
| 유저 커버리지 | 77.6% | **100%** | — |
| Recall@20 | 0.0669 | 0.1025 | +53.2% |
| Recall@50 | 0.1171 | **0.1655** | +41.3% |
| NDCG@50 | 0.0573 | 0.0871 | +52.0% |
| HitRate@50 | 0.3308 | 0.4003 | +21.0% |

**커버리지**
- 상품: collab **40.8% → 100%** (활성 상품 전체)
- 유저: 활성 warm 3,298,943명 · 활성 cold 2,510,708명 **각 100%** (2026-07-01 실측, 활성 = 최근 90일 로그인)

**목표 대비 판정**

| 목표 | 결과 |
|------|------|
| ① 커버리지 확대 + warm 하한 유지 | ✅ 커버리지 100%이면서 warm recall@50 collab 대비 +27.9% |
| ② cold recall 개선 | ✅ cold recall@50 0.1655 (collab은 cold 추천 불가, Exp 11 대비 +23%) |
| ② 탐색성 개선 | ❌ **미해결** — 카테고리 폭은 늘었지만 Novelty·롱테일은 후퇴. 아래 trade-off |

**trade-off / 한계**
- **top 정밀도**: Recall@5·NDCG@5·MRR@5는 collab 우위. K≥10부터 역전되며, 후보 회수가 목적인 retrieval에서는 영향이 작다
- **롱테일 후퇴**: Exp 12-c는 평균 인기도 0.940(전 실험 최고), 시장 미구매율 5.0%(최저)로 가장 구매 특화된 모델이다. 카테고리 폭(중분류 24.18개, collab 18.60개 대비 +30%)은 늘었지만 롱테일은 줄었다
- **모델 무관 베스트셀러 쏠림**: 모델을 바꿔도 top-K 상위 약 60%가 시장 베스트셀러로 고정된다. 라벨·채널 실험으로는 바뀌지 않으므로, 탐색 강화는 인기 편향 보정·re-ranking 단계의 과제로 분리했다
- **신규 vs 재구매**: collab 대비 우위는 전적으로 **신규 발굴**에서 나왔다(신규 recall@50 0.0581 → 0.1433, +147%). 재구매는 collab이 우위라 두 모델은 상호 보완 프로파일이다

### 4-2. 운영 반영

| 시점 | 내용 |
|------|------|
| 2026-06 | Exp 12-c prod 배포 ([DSD-1317](https://kurly0521.atlassian.net/browse/DSD-1317)) — 학습 주 1회 · 인퍼런스 일 1회, 챔피언 게이트 |
| 2026-07-20 | 마케팅 앱푸시 4개 캠페인의 후보 로직을 룰베이스 → 범용 임베딩으로 정례화 |
| 2026-09-09 | pgvector 매일 적재 재개 ([DSD-1619](https://kurly0521.atlassian.net/browse/DSD-1619)) → 서빙 API `cart-based-recommended` retriever |
| 2026-09-16 | 커버리지 확대 재학습 — 학습 상품 129k → 193k, CC(주류) recall 유의 저하 없음, MC(나우) recall@50 +16.68% ([PR #129](https://github.com/thefarmersfront/kurly-dsd-personalized-recommendation-model-hub/pull/129)) |

### 4-3. 온라인 — 마케팅 앱푸시 A/B

> 출처: [Confluence — 기존 RuleBased 로직 대체](https://kurly0521.atlassian.net/wiki/spaces/DataSpace/pages/5941464700/retrieval+RuleBased) (유저마케팅팀 전달 결과, 2026-11-05 원문 확인)

- **설계**: 2026-07-07 ~ 07-19, Braze 랜덤 버킷으로 전체 모수 50:50 분할. 기존안(룰베이스) vs 범용 임베딩 적용안으로 앱푸시 발송
- **대상**: 정기구매·알뜰맞춤·신상품·기획전 4개 캠페인의 후보 상품 로직
- **비교 대상 주의**: collab 대비가 아니라 **룰베이스 대비**다. 임베딩 + score 하한선(`score_floor`)을 포함한 retrieval 전체의 효과다

| 지표 (임베딩안 vs 룰베이스) | 결과 |
|------|------|
| 모수 | **+26.6%** |
| 모수당 매출 | **+32.5%** |
| 매출증분 | **+66.5%** |
| 순증건수 | **+75.3%** |

- **score 하한선이 성과의 트리거** — 초기에는 하한 없이 전 고객에 발송해 기존안보다 저조했다. 7/9 하한 도입은 모수가 크게 줄었고, **7/16 재조정 이후** 일별 매출증분이 뚜렷하게 양전환했다
- **정례화 후**(7/20~): 6월 동일 주차·동일 요일 대비 모수 +143.86%, 매출증분 +119.11% — A/B가 아닌 전후 비교다
- 오프라인 사전 검증(2026-06-15 기준): 룰베이스 대비 발송 모수 1.64~2.62배(하한 적용 기준), hit@1은 신상품 외 3개 캠페인에서 우위(신상품 ×0.47)

---

## 5. Q&A

### Q1. collaborative 임베딩과 Two-Tower의 차이는?

두 모델 모두 유저와 상품을 **같은 128차원 공간**에 놓고 유사도로 후보를 찾는다. 행동 시퀀스를 Transformer 계열로 인코딩하는 것도 같다. 차이는 **입력 신호**, **상품을 표현하는 방식**, **학습 목표**에서 나온다.

> collabembv1 구조는 레포의 `src/projects/collabembv1/scripts/model.py`(추론 코드)와 README(2026-03 스냅샷) 기준이다. 학습 코드는 레포에 없어 loss 구성은 README 서술을 따른다.

**구조**

| | collabembv1 | Two-Tower |
|---|---|---|
| 입력 신호 | 구매만 (최근 90일, 2회 이상 주문 유저) | 구매·장바구니·클릭 + 프로필·집계 피처 |
| 유저 인코더 | 구매 상품의 SID 4토큰을 펼쳐 한 시퀀스로(최대 256토큰) → **T5 encoder**(4층) → projection Transformer(4층) | 구매·장바구니 / 클릭 시퀀스를 각각 **Transformer encoder**로(상품 1개 = SID 4레벨 합 1토큰, 최대 70·30) → gate → 프로필·집계와 Fusion MLP |
| 위치 정보 | SID 레벨 위치(layer PE) + 주문 순서(order PE) + T5 relative position bias | 이벤트 경과 시간(time PE) |
| 상품 인코더 | 콘텐츠 임베딩(contentembv1, 16차원) + SID 임베딩 → Linear + Transformer(4층) | GTE 텍스트(3072) → MLP 256 + 카테고리·가격·SID → MLP 64 → Fusion MLP |
| 상품 대상 | 구매 기반 contentembv1의 상품 목록(`item_dataset.pkl`, 2026-01-09 생성본 고정) → 커버리지 40.8% | 활성 상품 전체 → 100% |
| 유저 대상 | 2회 이상 구매 warm만 → cold 0% | 프로필·클릭으로 cold도 생성 → 100% |

**학습 목표 — 블록보다 이 차이가 크다**

| | collabembv1 | Two-Tower |
|---|---|---|
| 방식 | **생성형**: T5 encoder-decoder가 다음 구매 상품의 SID 4자리를 한 자리씩 생성 | **대조 학습**: 유저 벡터와 정답 상품 벡터의 내적을 배치 안 다른 상품보다 크게 |
| loss | 생성(CE) + 증류(decoder → 유저 임베딩, KL·ListMLE) + 유저·상품 유사도 BCE | in-batch softmax + Log-Q 보정(τ=0.07) |
| 임베딩의 성격 | 생성 모델의 encoder 상태를 projection으로 뽑은 **부산물**. 증류·BCE로 검색 공간을 보정 | 검색에 쓸 공간을 **직접 최적화** |

T5 encoder도 Transformer encoder의 한 종류다. 기본 블록(self-attention → feed-forward)은 같고 위치 표현(relative bias vs 절대 위치)·정규화(RMSNorm pre-norm vs LayerNorm)·decoder와 쌍을 이루는지가 다르다. collab은 사전학습 가중치 없이 T5 구조만 쓴다.

**성능 프로파일** (오프라인, 2026-05-01 학습 기준 · 이후 1주 구매 정답)

| 지표 | collabembv1 | Two-Tower | 비교 대상 |
|---|---|---|---|
| warm recall@50 | — | collab 대비 +27.9% | Exp 12-c |
| 신규(첫구매) recall@50 | 0.0581 | **0.1433** (+147%) | Exp 12-c, 공통 warm 5만 표본 |
| 재구매 recall@50 | **0.4463** | 0.4379 | 같음 |
| 추천 중 재구매 비율(Repeat@K) | **49.2%** | 37% | Exp 12-b |
| recall@5 | **0.0878** | 0.0817 | Exp 12-b — top5 정밀도는 collab 우위, K≥10부터 역전 |
| 중분류 수 (top50 평균) | 18.60 | **24.18** | Exp 12-c, 10,000명 표본 |
| 평균 인기도 (↑ = 인기 상품 쏠림) | 0.917 | 0.940 | 같음 — 둘 다 베스트셀러 위주 |

두 모델은 대체라기보다 상호 보완이다. collab은 이미 산 상품을 다시 추천하는 **재구매 리마인드**에, Two-Tower는 **처음 사는 상품 발굴**에 강하다. 단 재구매는 단순 빈도순 룰이 모델보다 2.1배 잘 맞히므로(재구매 recall@50 룰 0.9311 vs Exp 12-c 0.4379), 재구매 자리는 룰로도 채울 수 있다.

### Q2. SID를 도입했을 때의 이점은?

- **코드 공유로 희소 상품의 신호 보강** — 행동 시퀀스의 토큰을 SID 임베딩으로 쓰면 같은 코드를 가진 상품끼리 임베딩을 공유한다. 구매가 드문 상품이 시퀀스에 나와도 비슷한 상품이 학습한 신호로 표현된다. 구매 이력이 없는 상품 자체를 표현하는 것은 Item Tower(GTE 텍스트)의 역할이다
  - Two-Tower 시퀀스는 처음부터 SID였다. 상품 ID 토큰과 비교한 실험은 없고, 이 항목은 설계 근거다
- **계층 구조** — SID1은 소카테고리 3~4개를 묶은 클러스터, SID2는 소카테고리 내 세부, SID3·4는 미세한 텍스트 차이를 나타낸다. 4레벨 임베딩을 합산하면 거친 취향과 세밀한 취향을 함께 담는다
- **합산은 pooling이 아니다** — 합산은 상품 하나의 레벨별 벡터 4개를 더해 그 상품의 토큰 하나를 조립하는 것이고(시퀀스 길이 유지), pooling은 여러 상품의 벡터를 하나로 요약하는 것이다(상품 구분 소실). 주문 안 상품을 평균으로 묶은 pooling(Exp 5_a)은 "주문 내 개별 SID 정보 소실 → item-level attention 불가"로 기각됐다
- **6_b가 상위 순위를 끌어올린 이유 (추정)** — level 1은 256개 군집(소카테고리 3~4개 묶음)이라 같은 군집 상품이 시퀀스에서 모두 같은 토큰이었다. 2~4레벨을 더하자 같은 군집 안에서도 상품이 구분되며, 정밀한 순위가 필요한 R@10(+42.5%)·NDCG@10(+62.4%)이 특히 올랐다. 원인을 직접 검증한 기록은 없다. 합산을 택한 근거도 기록에 없으나, SID가 RQ-VAE의 잔차 코드라 레벨 벡터를 더하는 구조와 맞는다
- **어휘 압축** — 상품 ~13만 개 대신 코드북 256 × 4레벨이라 임베딩 테이블이 작고 희소 상품도 안정적이다
- **실측** — Exp 6_b는 Exp 5_b(SID level 1만) 대비 ① level 1~4 합산 ② `max_seq_len` 50→70을 함께 바꿨다. recall(전체)@50 0.1688 → 0.2058(**+21.9%**), NDCG@10 +62.4%로 첫 큰 도약이었고, collab 대비로는 공통풀 recall@50 +25%다. 두 변수를 동시에 바꿔 SID 단독 효과는 분리되지 않았다(후속으로 계획한 level ablation은 미실행). dev에서 처음 돌린 Exp 6은 GTE 캐시 오염으로 −14.2%가 나와 기각됐다가, prod 재실험(6_b)으로 번복됐다
- **주의할 점** — SID가 바뀌면 시퀀스 의미가 통째로 바뀐다. 2026-09 contentembv2 재학습으로 코드북이 재배정되자 같은 상품의 SID 일치율이 0.25%로 떨어졌고, 구 코드북으로 학습한 모델을 신 코드북으로 인퍼런스한 dev에서 recall@50 −67.5%가 나왔다. SID 생산 모델과 소비 모델의 버전을 함께 관리해야 한다

### Q3. 개발 시 성능상 이슈와 해소 방법

| 이슈 | 원인 | 해소 |
|------|------|------|
| 전체 모수 인퍼런스 OOMKilled | BQ 적재 시 전체 records·JSON·BytesIO 동시 구성(~25GB 피크), 배치 tensor를 list에 누적 후 `torch.cat` | 제너레이터 + 10만 행 청크 Load Job(64Gi → 8Gi), numpy 사전 할당, 단계별 `del` + `gc.collect()`, `twotower-gpu` 노드풀 전환 ([메모리 최적화 이력](../../../work-log/recommendation/output/20260506_twotower/ops/20260520_fullscale-memory-opt.md)) |
| prod train timeout | train_pairs 규모 변동으로 epoch 시간 증가, 미세 개선에도 학습 지속 | early stopping에 `min_delta=0.008` 도입 ([PR #86](https://github.com/thefarmersfront/kurly-dsd-personalized-recommendation-model-hub/pull/86)) |
| pgvector ivfflat 인덱스 빌드 OOM | 필요 메모리를 데이터량이 아니라 `lists`가 결정 | user `lists` 5,800 → 2,408(필요 메모리 6.3GB → 1.08GiB) + DB writer 상향 ([장애일지](../../../work-log/recommendation/output/20260707_ops-error-twotower-pgvector-index-oom.md)) |
| 커버리지 확대 후 save 단계 OOM | preprocess 후에도 원본 DataFrame 6개 상주 | `del` + `gc.collect()`, GPU 메모리 48 → 56Gi |
| 학습–인퍼런스 SID 스큐 | contentembv2 재학습으로 코드북 재배정 | prod는 재학습으로 해소. 근본적으로는 SID 버전 고정 필요 (Q2) |

---

## 6. 남은 과제

| 과제 | 상태 |
|------|------|
| 탐색 강화 — 인기 편향 보정 / re-ranking 다양성 (헤비 유저 대상) | 백로그 |
| Positive pair 노이즈 — 묶음 구매를 주문 단위로 그룹핑 | 백로그 ([성능 개선 과제 묶음](../../../work-log/recommendation/backlog/20261019_embedding-performance-improvement.md)) |
| item2item 품질 검증 — user→item으로만 학습·평가됨 | 장바구니 기반 연관상품 오픈 게이트 |
| ivfflat `probes`·user `lists` 재산정 | recall 영향 미측정 |
| 카테고리 vocab 원천 통일 + unknown 인덱스 분리 | 다음 재학습과 묶음 |
| 오프라인 평가 지표 정기 BQ 적재 | 미반영 |
