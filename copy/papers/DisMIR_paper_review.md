# DisMIR: Disentangled Multi-interest Representation Learning for Sequential Recommendation

> **논문 정보**
> - **학회**: KDD 2024 (The 30th ACM SIGKDD Conference on Knowledge Discovery and Data Mining)
> - **저자**: Yingpeng Du, Ziyan Wang, Zhu Sun, Yining Ma, Hongzhi Liu, Jie Zhang
> - **소속**: Nanyang Technological University, SUTD, Peking University
> - **DOI**: https://doi.org/10.1145/3637528.3671800

---

## 1. 한줄 요약

> 사용자의 **다중 관심사(multi-interest)**를 서로 겹치지 않게(disentangled) 학습하기 위해, 글로벌 아이템 동시구매 패턴 기반의 **아이템 파티션(Item Partition)**을 Spectral Clustering과 MRF 기반 Contrastive Learning으로 수행하고, 이를 Multi-interest 추천 모델과 Multi-task Learning으로 통합하는 방법(DisMIR)을 제안한다.

---

## 2. 배경 지식: 왜 이 논문이 필요한가?

### 2.1 Sequential Recommendation이란?

사용자의 **시간순 행동 시퀀스**(예: 상품 조회 → 장바구니 → 구매)를 바탕으로, 다음에 관심 가질 아이템을 예측하는 추천 문제이다.

```
유저 행동 시퀀스: [노트북] → [마우스] → [어댑터] → [요가매트] → [프로틴] → [운동화]
                 ←── 전자기기 관심사 ──→    ←──── 운동/건강 관심사 ────→
```

기존 방법(GRU4Rec, SASRec 등)은 사용자를 **단일 벡터(single representation)**로 표현하는데, 이는 위 예시처럼 **여러 관심사가 혼재된 현실**을 제대로 반영하지 못한다.

### 2.2 Multi-interest Recommendation이란?

사용자의 선호를 **하나의 벡터가 아닌 여러 개의 벡터(multi-interest representations)**로 표현하는 접근법이다.

```
기존 (single-interest):
  유저 → [0.3, 0.1, 0.7, ...] (1개 벡터)

Multi-interest:
  유저 → 관심사1: [0.9, 0.1, 0.2, ...] (전자기기)
         관심사2: [0.1, 0.8, 0.3, ...] (운동/건강)
         관심사3: [0.2, 0.3, 0.9, ...] (식료품)
```

대표적인 방법으로 **Capsule Network**(Dynamic Routing) 기반의 MIND, ComiRec 등이 있다.

### 2.3 Capsule Network 기반 Multi-interest 모델 (핵심 배경)

Capsule Network는 입력 아이템 임베딩들을 여러 "캡슐(interest)"로 라우팅하는 메커니즘이다.

```
사용자의 최근 κ개 아이템 시퀀스: [e1, e2, ..., eκ]

f번째 관심사 캡슐:
  m_f = Σ(i=1 to κ) b_if · W · e_i

여기서:
  - e_i: i번째 아이템 임베딩 (d차원)
  - W: 변환 행렬 (d×d)
  - b_if: 아이템 e_i가 f번째 관심사에 속할 확률 (routing weight)

라우팅 가중치 b_if는 softmax로 계산:
  b_if = exp(c_if) / Σ_f' exp(c_if')
  c_if = e_i^T · W · v_f  (아이템과 squashed 관심사 벡터의 유사도)
```

**직관적으로**: 각 아이템이 어떤 관심사에 얼마나 "라우팅"될지를 학습하여, 비슷한 아이템들이 같은 관심사로 모이도록 한다.

### 2.4 핵심 문제: Interest Collapse (관심사 붕괴)

실제로 학습시키면, multi-interest 표현들이 **서로 비슷하게 수렴**하는 문제가 빈번하게 발생한다. 이 논문은 이를 두 가지 유형으로 명확히 정의한다:

#### (A) Item-level Collapse (아이템 수준 붕괴)

```
이상적인 배정:                     Item-level Collapse:
  관심사1: [노트북, 마우스, 어댑터]    관심사1: [노트북, 마우스, 요가매트] ← 요가매트가 잘못 배정!
  관심사2: [요가매트, 프로틴, 운동화]   관심사2: [어댑터, 프로틴, 운동화]   ← 어댑터가 잘못 배정!
```

관련 있는 아이템들이 **다른 관심사로 잘못 배정**되는 현상. 기존 정규화(regularization) 방식은 "관심사들이 비슷해지지 마라"는 소극적 제약만 걸기 때문에, 아이템의 올바른 배정을 직접 보장하지 못한다.

#### (B) Facet-level Collapse (관심사 수준 붕괴)

```
이상적인 배정:                      Facet-level Collapse:
  관심사1: [노트북, 마우스, 어댑터]     관심사1: [노트북, 마우스, 어댑터,
  관심사2: [요가매트, 프로틴, 운동화]              요가매트, 프로틴, 운동화] ← 대부분의 아이템!
  관심사3: [사과, 우유, 빵]            관심사2: [사과]                    ← 거의 비어있음
                                     관심사3: [우유, 빵]
```

여러 관심사가 **하나로 합쳐지는** 현상. 기존 re-adjustment 방식(Re4 등)에서 두 관심사가 우연히 같은 대표 아이템을 공유하면 발생한다.

---

## 3. DisMIR의 핵심 아이디어

### 3.1 발상의 전환: 소극적 정규화 → 적극적 아이템 파티션

| 기존 접근법 | DisMIR |
|------------|--------|
| "관심사들이 비슷해지지 **마라**" (소극적) | "관련 아이템들을 같은 그룹으로 **묶어라**" (적극적) |
| Regularization: 관심사 간 상관관계 최소화 | Item Partition: 글로벌 동시구매 패턴으로 아이템 그룹핑 |
| Item-level 또는 Facet-level collapse에 취약 | 두 가지 collapse를 이론적으로 동시 완화 |

**핵심 인사이트**: 같이 구매되는 아이템들(예: 노트북+마우스+어댑터)은 같은 사용자 "관심사"를 반영한다. 따라서 이런 **동시구매(co-purchase) 패턴**을 글로벌하게 분석하여 아이템을 그룹으로 파티셔닝하면, 이 파티션이 자연스럽게 multi-interest 학습의 가이드 역할을 한다.

### 3.2 전체 프레임워크 개요

```
┌──────────────────────────────────────────────────────────────────────┐
│                        DisMIR 전체 아키텍처                            │
│                                                                      │
│  ┌─────────────────────────────────┐  ┌───────────────────────────┐  │
│  │   Item Partition Optimization   │  │  Multi-interest Learning  │  │
│  │                                 │  │                           │  │
│  │  1. Item-Confidence Graph 구축   │  │  Capsule Network          │  │
│  │     (글로벌 동시구매 패턴)          │  │    ↓                      │  │
│  │           ↓                     │  │  F개 관심사 벡터 생성         │  │
│  │  2. Confidence MRF (S)          │  │    ↓                      │  │
│  │     Partition MRF (Z)           │  │  Attention 기반             │  │
│  │           ↓                     │  │  동적 선호도 계산             │  │
│  │  3. Sub-graph Sampling          │  │    ↓                      │  │
│  │           ↓                     │  │  Pairwise Ranking Loss    │  │
│  │  4. Contrastive Learning        │  │  (L_Rec)                  │  │
│  │     (L_Partition)               │  │                           │  │
│  └────────────┬────────────────────┘  └─────────────┬─────────────┘  │
│               │                                     │                │
│               │      ┌──────────────────┐           │                │
│               └──────┤  Shared Params   ├───────────┘                │
│                      │  Item Embeddings │                            │
│                      │  = Partition Wts │                            │
│                      └──────────────────┘                            │
│                               │                                      │
│                    L = L_Rec + λ · L_Partition                        │
│                    (Multi-task Learning)                              │
└──────────────────────────────────────────────────────────────────────┘
```

---

## 4. 방법론 상세

### 4.1 Step 1: Item Partition 문제 정의

#### Item-Confidence Graph 구축

전체 유저-아이템 상호작용 데이터에서 **아이템 간 동시구매 신뢰도 그래프** G = (V, E)를 구축한다.

```
노드: 모든 아이템 (N개)
엣지 가중치: S_ij = co(i,j) / Σ_j co(i,j)

여기서 co(i,j) = 아이템 i와 j를 동시에 상호작용한 유저 수
특성: Σ_j S_ij = 1 (행 합이 1, 즉 확률 분포)
```

**예시**:
```
co(노트북, 마우스) = 5000명이 둘 다 구매
co(노트북, 요가매트) = 100명이 둘 다 구매

→ S(노트북, 마우스) >> S(노트북, 요가매트)
→ 노트북과 마우스는 같은 그룹으로 파티셔닝될 가능성 높음
```

#### Non-overlapped Partition (비중첩 파티션)

각 아이템이 **정확히 하나의 그룹**에만 속하는 경우:

```
최적화 목표:
  OPT = max Σ_{i≠j} Σ_k w_ik · w_jk · S_ij  -  Σ_i log Σ_j Σ_k w_ik · w_jk

  제약: Σ_k w_ik = 1,  w_ik ∈ {0, 1}

여기서:
  - w_ik = 1: 아이템 i가 그룹 k에 속함
  - 첫 번째 항: 같은 그룹 내 아이템 쌍의 신뢰도 합 최대화
  - 두 번째 항: trivial solution 방지 (모든 아이템을 한 그룹에 넣는 것 방지)
```

#### Theorem 1: Spectral Clustering과의 등가성 (핵심 이론)

위 최적화 문제가 **spectral clustering**과 등가임을 증명한다:

```
OPT ∝ -Σ_k Cut(A_k, Ā_k) + N · entropy(|A_k|/N)

여기서:
  - {A_1, ..., A_K}: 아이템 파티션 그룹들
  - Cut(A_k, Ā_k): 그룹 A_k와 나머지 그룹 사이의 엣지 가중치 합 (절단 비용)
  - entropy(|A_k|/N): 그룹 크기 분포의 엔트로피
```

**이것이 왜 두 가지 collapse를 동시에 해결하는가?**

| 목표 | 수학적 의미 | 해결하는 문제 |
|------|-----------|-------------|
| **Cut 최소화** (-Σ Cut) | 그룹 간 절단 비용을 최소화 → 관련 아이템은 같은 그룹에 | **Item-level collapse 완화** |
| **Entropy 최대화** (+ N·entropy) | 그룹 크기가 균형 잡히도록 → 한 그룹에 쏠리지 않게 | **Facet-level collapse 완화** |

**Item-level collapse 완화 직관**:

```
아이템 i가 그룹 A_k1의 아이템들과 더 관련 있다면:
  Cut(i, A_k1) > Cut(i, A_k2)

만약 i를 잘못 A_k2에 배정하면:
  Cut(A_k1-i, A_k2+i) > Cut(A_k1+i, A_k2-i)  ← 절단 비용 증가!

→ Cut 최소화 목표가 올바른 배정을 유도함
```

**Facet-level collapse 완화 직관**:

```
두 그룹의 크기가 N1 ≈ M1 (균형) vs N2 << M2 (불균형):

Cut 관점: N2*M2 < N1*M1 이므로 불균형 솔루션이 엣지가 적어 유리
Entropy 관점: 불균형 → 엔트로피 감소 → 패널티!

→ Entropy 최대화가 균형 잡힌 파티션을 유도하여 facet-level collapse 방지
```

#### Overlapped Partition (중첩 파티션)

현실에서는 하나의 아이템이 여러 그룹에 속할 수 있다 (예: 호박 = 식재료 + 할로윈 장식).

```
w_ik를 {0,1} → 실수값(R)으로 완화:

  OPT = max Σ_{i≠j} Σ_k w_ik · w_jk · S_ij  -  Σ_i log Σ_j exp(Σ_k w_ik · w_jk)
```

**Theorem 2**: 이는 **Overlapped Spectral Clustering**과 등가:

```
OPT = -tr(W^T · L · W) + Σ_i log [exp(Σ_k w_i,k · w_i,k) / Σ_j exp(Σ_k w_i,k · w_j,k)]

여기서 L = I - S (라플라시안 행렬)
```

첫 번째 항 `-tr(W^T·L·W)`는 전통적 spectral clustering 목적함수이고, 두 번째 항은 **repulsion regularization**으로 그룹 간 분리를 강화한다.

### 4.2 Step 2: MRF 기반 효율적 최적화

#### 문제: 직접 Spectral Clustering은 비효율적

- 전통 spectral clustering의 계산 복잡도: O(N^3) 또는 O(N^2 log N)
- 추천 시스템에서 아이템 수 N은 수십만~수백만 → **직접 계산 불가능**

#### 해결: Markov Random Field (MRF) 기반 근사

두 개의 MRF를 정의한다:

```
1. Item-Confidence MRF (S):
   - 노드: 모든 아이템
   - 엣지: S_ij (동시구매 신뢰도)
   - 역할: "어떤 아이템들이 함께 구매되는가?"

2. Item-Partition MRF (Z):
   - 노드: 모든 아이템
   - 엣지: Z_ij = exp(Σ_k w_ik · w_jk) (같은 그룹에 속할 가능성)
   - 역할: "어떤 아이템들이 같은 그룹에 있는가?"
```

#### Sub-graph Sampling

대규모 MRF에서 직접 비교하는 대신, **작은 서브그래프를 샘플링**한다.

```
Definition 1. (유도 확률 분포)
  MRF의 n개 변수와 관계 R로부터, 각 노드가 정확히 1개의 out-going edge를 갖는
  서브그래프 Y의 확률 분포 P(Y|R)를 정의:

  P(Y|R) = V_R(Y) · Ω(Y) / Σ_{Y∈Y} V_R(Y) · Ω(Y)

  여기서:
  - Ω(Y): 각 노드가 정확히 1개 out-going edge를 갖는지 체크
  - V_R(Y): 서브그래프 Y의 엣지 점수 곱
```

**직관**: 각 아이템이 자신과 가장 관련 있는 하나의 아이템을 "가리키는" 간단한 그래프를 샘플링한다.

#### Cross-Entropy Loss로의 근사 (Theorem 3)

핵심 근사 정리:

```
max OPT  ⟺  max E_{P(Y|S)} [log P(Y|Z)]

= 두 MRF 사이의 cross-entropy를 최대화
= Confidence MRF(S)가 "실제 정답" 역할
= Partition MRF(Z)가 이를 맞추도록 학습
```

**직관**: 동시구매 패턴(S)으로부터 샘플링된 서브그래프를, 아이템 파티션(Z)이 잘 설명하도록 학습하는 것이다.

#### Contrastive Learning으로 최종 최적화 (Theorem 4)

Cross-entropy loss를 노드별로 분해하면, **contrastive learning** 형태가 된다:

```
L_Partition = Σ_i E_{M(Y_i|S_i)} [ log exp(Σ_k w_ik · w_jk) / Σ_j' exp(Σ_k w_ik · w_j'k) ]

실제 학습 과정:
  각 아이템 i에 대해:
    1. Confidence Graph에서 이웃 j를 S_i 확률로 샘플링 → positive
    2. 나머지 N_v개 아이템을 negative로 사용
    3. i와 j의 파티션 가중치 내적을 높이고, 나머지와는 낮추는 contrastive loss
```

**이것은 결국 SimCLR/InfoNCE와 유사한 형태!**

```
L_Partition = Σ_i [ -log exp(sim(w_i, w_j)) / Σ_j' exp(sim(w_i, w_j')) ]

여기서 sim(w_i, w_j) = Σ_k w_ik · w_jk (파티션 가중치의 내적)
```

**복잡도 비교**:

| 방법 | 복잡도 |
|------|--------|
| 전통 Spectral Clustering | O(N^3) |
| 효율적 Spectral Clustering | O(N^2 log N) |
| **DisMIR (MRF + Contrastive)** | **O(N · K · N_v)** |

N >> N_v, N >> K이므로 훨씬 효율적이다. (논문에서 N_v = 100 사용)

### 4.3 Step 3: Multi-task Representation Learning

#### Multi-interest 추천 모듈

Capsule Network로 사용자의 F개 관심사 벡터를 생성한 뒤, attention으로 동적 선호도를 계산:

```
1. Capsule Network로 관심사 생성:
   m_u1, ..., m_uF = Capsule([e_1, ..., e_κ])

2. Attention으로 동적 선호도:
   a_{u,f} = exp(m_uf^T · ē_u) / Σ_f' exp(m_uf'^T · ē_u)
   여기서 ē_u = Average([e_1, ..., e_κ])

3. 최종 스코어:
   score(u, i) = Σ_f a_{u,f} · (m_uf^T · e_i)
```

#### 추천 손실 함수

BPR(Bayesian Personalized Ranking) 스타일의 pairwise loss:

```
L_Rec = Σ_{u,i,j} log σ(score(u,i) - score(u,j))

여기서 (u, i, j): 유저 u가 아이템 i는 소비했지만 j는 소비하지 않음
Hard negative: negative 후보 중 가장 높은 score를 갖는 아이템 j를 선택
```

#### 핵심: Shared Representation으로 연결

**아이템 임베딩 = 파티션 가중치**로 직접 연결한다:

```
e_i = [w_i1, w_i2, ..., w_iK]  (아이템 임베딩 = 파티션 가중치 벡터)
d = K  (임베딩 차원 = 파티션 그룹 수)
```

**이것이 왜 강력한가?**
- 파티션 학습이 아이템 임베딩을 직접 구조화한다
- 같은 그룹의 아이템은 유사한 임베딩을 갖게 되어 같은 관심사로 라우팅될 확률이 높아진다
- 이를 통해 파티션 정보가 capsule network의 라우팅 메커니즘에 자연스럽게 반영된다

#### 최종 Multi-task Loss

```
L = L_Rec + λ · L_Partition

여기서 λ: 두 태스크 간 trade-off 계수
```

---

## 5. 실험 결과

### 5.1 데이터셋

| Dataset | Users | Items | Interactions | 도메인 |
|---------|-------|-------|-------------|--------|
| **Gowalla** | 165,506 | 174,605 | 2,061,264 | 위치 기반 체크인 |
| **Retail Rocket** | 33,708 | 81,635 | 356,840 | 이커머스 (Taobao) |
| **Amazon Books** | 603,668 | 367,982 | 8,898,041 | 도서 리뷰 |

- 전처리: 5회 미만 상호작용 유저/아이템 필터링
- 분할: 시간순 8:1:1 (train:valid:test)
- 평가: 처음 80% 시퀀스로 추론 → 마지막 20% 아이템 예측

### 5.2 주요 성능 비교 (RQ1)

**Baselines**:
- Single-interest: DNN, GRU4Rec
- Multi-interest: MIND (캡슐넷), ComiRec (self-attention routing), Re4 (backward-flow), UMI (프로필 기반), PIMIRec (주기성+상호작용), REMI (라우팅 정규화, SOTA)

**결과** (R@20, HR@20, ND@20 기준):

| Dataset | 최강 Baseline (REMI) | DisMIR | 평균 개선율 |
|---------|---------------------|--------|-----------|
| Gowalla | R@20: 0.1300 | **0.1384** | **+4.95%** |
| Retail Rocket | R@20: 0.2129 | **0.2385** | **+9.29%** |
| Amazon Books | R@20: 0.0839 | **0.0887** | **+10.28%** |

모든 데이터셋의 **모든 메트릭**에서 통계적으로 유의미한 개선 (p < 0.05).

**주요 관찰**:
1. 일부 multi-interest 모델(MIND, ComiRec)은 single-interest 모델(GRU4Rec)보다 성능이 **낮은** 경우도 있음 → collapse 문제의 심각성을 입증
2. 데이터 규모가 클수록(Amazon Books) 개선 폭이 더 큼 → 글로벌 동시구매 패턴의 풍부함이 도움

### 5.3 Ablation Study (RQ2)

| 변형 | 설명 | 결과 |
|------|------|------|
| **MIR** | 파티션 없이 multi-interest만 (λ=0) | 성능 하락 |
| **MIR-RV** | 파티션 대신 Routing Variation 정규화 [REMI] | Item-level collapse에 취약 |
| **MIR-BF** | 파티션 대신 Backward Flow [Re4] | Facet-level collapse에 취약 |
| **w/o DPI** | 관심사별 동적 선호도 제거 | 성능 하락 |
| **DisMIR** | 전체 모델 | **최고 성능** |

#### Collapse 문제의 정량적 분석

100명 유저를 샘플링하여 관심사 분포를 통계적으로 분석:

| 메트릭 | DisMIR | MIR | MIR-RV | MIR-BF |
|--------|--------|-----|--------|--------|
| **관심사 간 유사도** (낮을수록 좋음) | **72.1** | 99.1 | 85.5 | 57.4* |
| **그룹 크기 MIN/MAX** | 12.7/40.1 | 12.1/42.7 | 12.2/42.4 | 8.9/50.7 |
| **그룹 크기 STD** (낮을수록 좋음) | **10.8** | 12.0 | 11.8 | **16.8** |

*MIR-BF의 유사도가 낮은 것은 facet-level collapse로 하나의 관심사만 지배적이기 때문 (좋은 것이 아님)

**해석**:
- **MIR-RV** (정규화): 유사도 85.5로 높음 → **item-level collapse** (아이템 혼재)
- **MIR-BF** (re-adjustment): STD 16.8, MIN/MAX gap 최대 → **facet-level collapse** (그룹 불균형)
- **DisMIR**: 유사도 낮고(72.1) + STD 낮음(10.8) → **두 문제 모두 완화**

#### t-SNE 시각화

논문의 Figure 3에서 한 유저의 아이템 임베딩을 t-SNE로 시각화한 결과:

```
DisMIR:  명확한 클러스터 분리 (색상별로 뚜렷한 군집)
MIR:     Item-level + Facet-level collapse 모두 관찰
MIR-RV:  녹색/파란색 점이 혼재 (item-level collapse)
MIR-BF:  대부분 녹색 점 (facet-level collapse, 하나의 관심사 지배)
```

### 5.4 플러그인으로의 활용 (RQ3)

DisMIR의 파티션 태스크를 기존 모델에 추가한 결과:

| 기존 모델 | 파티션 없음 → 있음 | 효과 |
|----------|--------------|------|
| **MIND** | 향상됨 | 정규화 없는 모델에서 효과 큼 |
| **ComiRec** | 향상됨 | 정규화 없는 모델에서 효과 큼 |
| **REMI** | 향상됨 | 이미 정규화가 있어 개선 폭은 작지만 여전히 유효 |

→ DisMIR의 item partition은 **플러그인 형태**로 어떤 multi-interest 모델에든 적용 가능하다.

### 5.5 하이퍼파라미터 분석 (RQ4)

| 파라미터 | 최적값 | 가이드라인 |
|---------|--------|-----------|
| **λ** (trade-off) | 데이터별 상이 (0.01~1.0) | Grid search 권장 |
| **F** (관심사 수) | 4~8 (데이터별 상이) | Grid search 권장 |
| **N_v** (contrastive negative 수) | **100** | 100 고정 권장 |
| **K** (파티션 그룹 수) | **64** | K>64에서 성능 증가 둔화 → 64 권장 |

**구현 팁**:
- 임베딩 차원 d = K = 64
- 변환 행렬 W = 항등 행렬 (LightGCN에서 영감)
- One-time routing (효율성을 위해 라우팅 반복 없음)
- Adam optimizer, lr = 1e-3

---

## 6. 이론적 기여 정리

이 논문의 이론적 흐름을 정리하면:

```
Item Partition 문제 정의 (Eq.3, Eq.4)
        │
        ▼
Theorem 1, 2: Spectral Clustering과의 등가성 증명
  → Item-level collapse 완화: Cut 최소화
  → Facet-level collapse 완화: Entropy 최대화
        │
        ▼
Lemma 4.1, 4.2: 파티션 문제의 각 항을 MRF 확률분포로 재정의
        │
        ▼
Theorem 3: 전체 파티션 문제 = 두 MRF 간 Cross-Entropy
        │
        ▼
Theorem 4: Cross-Entropy = Contrastive Learning으로 분해
  → 효율적 최적화 가능: O(N·K·N_v)
```

---

## 7. 강점과 한계

### 강점

1. **이론적 탄탄함**: Item partition → Spectral clustering → MRF → Contrastive learning으로 이어지는 수학적 프레임워크가 명확하다.
2. **두 가지 collapse 동시 해결**: 기존 방법들이 하나만 해결하거나 둘 다 해결하지 못한 반면, 이론적으로 두 문제를 동시에 다룬다.
3. **플러그인 호환성**: 기존 multi-interest 모델(MIND, ComiRec, REMI 등)에 L_Partition만 추가하면 되므로 범용적이다.
4. **효율성**: O(N^3) → O(N·K·N_v)로 대규모 아이템셋에서도 실용적이다.
5. **보조 정보 불필요**: 카테고리 등 외부 지식 없이 동시구매 패턴만으로 작동한다.

### 한계 및 개선 가능성

1. **글로벌 동시구매 그래프의 품질**: cold-start 아이템이나 상호작용이 희소한 경우 co-occurrence가 불충분할 수 있다.
2. **파티션 그룹 수 K의 고정**: K를 사전에 정해야 하며, 데이터에 따라 최적 K가 다르다.
3. **시간 동적성 부재**: 글로벌 동시구매 패턴이 시간에 따라 변화할 수 있으나, 이를 반영하지 않는다 (예: 시즌 상품).
4. **Capsule Network 기반**: Transformer 기반 sequential model(SASRec, BERT4Rec)과의 결합은 직접 실험되지 않았다.
5. **온라인 실험 부재**: 오프라인 실험만 진행되어 실제 서비스 적용 효과는 검증되지 않았다.

---

## 8. 실무 적용 시 고려사항

### 8.1 커머스 캠페인 개인화에의 시사점

이 논문의 핵심 아이디어인 "사용자는 여러 관심사를 가지고 있으며, 이를 분리해서 모델링해야 한다"는 캠페인 개인화에 직접적으로 적용 가능하다:

```
사용자의 다중 관심사 = 캠페인 타입별 관심사와 유사한 구조

관심사1: 알뜰맞춤 → 할인 상품에 반응하는 가격 민감 관심사
관심사2: 신상품  → 새로운 트렌드에 반응하는 탐색 관심사
관심사3: 정기구매 → 반복 구매 패턴의 관심사
관심사4: 기획전  → 테마/시즌별 관심사
```

### 8.2 Two-Tower + DisMIR 조합 가능성

기존 Two-Tower 모델의 User Tower에서 시퀀스 인코딩 부분을 DisMIR의 multi-interest 모듈로 대체/보완할 수 있다:

```
기존: User Tower → single user_embedding (d=128)
개선: User Tower → F개의 interest_embedding (F×d)
     → 캠페인 타입별 관련 관심사를 attention으로 선택
     → campaign-aware multi-interest retrieval
```

### 8.3 구현 시 체크리스트

| 항목 | 상세 |
|------|------|
| **동시구매 그래프 구축** | 전체 유저-아이템 상호작용에서 co-occurrence 계산 (BigQuery에서 가능) |
| **파티션 학습** | Contrastive loss → PyTorch에서 구현, N_v=100개 negative sampling |
| **Capsule Network** | MIND의 오픈소스 구현 활용 가능 |
| **Multi-task Loss** | L_Rec + λ · L_Partition, λ는 validation set으로 tuning |
| **서빙** | 파티션 가중치 = 아이템 임베딩이므로 기존 ANN 인덱스(FAISS) 활용 가능 |

---

## 9. 관련 논문 맵

이 논문을 이해하기 위한 핵심 관련 논문들:

```
Sequential Recommendation 기초
├── GRU4Rec (Hidasi et al., 2015) — RNN 기반 세션 추천
├── SASRec (Kang & McAuley, 2018) — Self-Attention 기반
└── BERT4Rec (Sun et al., 2019) — Bidirectional Transformer 기반

Multi-interest Recommendation
├── MIND (Li et al., 2019) — Capsule Network 기반 (Tmall 적용) ★
├── ComiRec (Cen et al., 2020) — Self-Attention routing ★
├── Re4 (Zhang et al., 2022) — Backward-flow re-adjustment ★
└── REMI (Xie et al., 2023) — Routing variation regularization ★

Disentangled Representation Learning
├── MacridVAE (Ma et al., 2019) — VAE 기반 disentangled
├── DGCF (Wang et al., 2020) — Graph CF에서 disentangled
└── DisMIR (본 논문, 2024) — Item partition 기반 ★

이론적 기반
├── Spectral Clustering Tutorial (Von Luxburg, 2007) — Spectral clustering 이론
├── Capsule Networks (Sabour et al., 2017) — Dynamic routing
└── Contrastive Learning = Spectral Clustering (Tan et al., 2023) — 핵심 이론적 영감 ★
```

---

## 10. 핵심 용어 정리

| 용어 | 설명 |
|------|------|
| **Multi-interest** | 사용자의 다중 관심사. 하나의 벡터가 아닌 F개의 벡터로 표현 |
| **Disentangled** | 얽혀있지 않은, 분리된. 각 관심사가 서로 다른 측면을 명확히 포착 |
| **Interest Collapse** | 다중 관심사 표현이 서로 비슷하게 수렴하는 문제 |
| **Item-level Collapse** | 관련 아이템들이 다른 관심사로 잘못 배정되는 현상 |
| **Facet-level Collapse** | 여러 관심사가 하나로 합쳐지는 현상 (그룹 불균형) |
| **Spectral Clustering** | 그래프 라플라시안의 고유벡터를 이용한 클러스터링 |
| **MRF (Markov Random Field)** | 변수 간 조건부 독립 관계를 그래프로 표현하는 확률 모델 |
| **Capsule Network** | 입력을 여러 "캡슐"로 라우팅하여 part-whole 관계를 포착하는 신경망 |
| **Contrastive Learning** | 양성 쌍은 가깝게, 음성 쌍은 멀게 학습하는 자기지도 학습 |
| **Item-Confidence Graph** | 아이템 간 동시구매 빈도를 엣지로 연결한 글로벌 그래프 |
| **Routing Weight (b_if)** | 아이템 i가 관심사 f에 배정되는 확률 |
| **Co-occurrence** | 두 아이템이 같은 유저에 의해 동시에 상호작용되는 빈도 |

---

## 11. 결론

DisMIR은 multi-interest 추천의 핵심 문제인 **interest collapse**를 이론적으로 명확히 정의하고, **spectral clustering 관점에서 item-level과 facet-level collapse를 동시에 해결**하는 프레임워크를 제안한다. MRF 기반 contrastive learning으로 효율적 최적화를 달성하며, 기존 multi-interest 모델에 플러그인으로 적용 가능하다는 범용성이 강점이다.

특히 커머스 도메인에서 사용자가 식료품, 전자기기, 건강식품 등 다양한 카테고리에 걸친 관심사를 갖는 상황에서, 이러한 관심사를 명확히 분리하여 캠페인별 정밀 타겟팅에 활용할 수 있다는 점에서 실무적 가치가 높다.
