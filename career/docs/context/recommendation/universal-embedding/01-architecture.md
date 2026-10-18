# 범용 임베딩 아키텍처

---

## 1. 개요 — 왜 범용 임베딩인가

범용 임베딩은 **상품과 유저를 동일한 표현 공간(latent space)의 벡터로 인코딩**해, 여러 다운스트림 서비스가 공유하는 기반 자산이다.

- **재사용성**: 추천(retrieval/ranking)·검색·타게팅이 동일 임베딩을 입력으로 사용 → 모델별 중복 피처 엔지니어링 제거
- **일관성**: 서비스 간 동일 표현 공간 → 결과의 정합성 확보
- **확장성**: 신규 모델은 임베딩을 입력 피처로 받기만 하면 됨 (Feature Store 경유)

핵심 설계 원칙은 **"표현 학습(임베딩 생성)과 활용(서비스)의 분리"** 다. 임베딩은 배치로 생성·저장하고, 서빙 시점에는 lookup + 거리 연산만 수행한다.

---

## 2. 임베딩 라인업

| ID | 모델 | 유형 | 차원 | 입력 신호 | 핵심 강점 |
|----|------|------|------|----------|----------|
| `contentemb` | 콘텐츠 임베딩 모델 v2 | item latent | 16-dim | 상품 텍스트(4필드) | cold-start(신상품) 대응 |
| `sid` | 콘텐츠 임베딩 모델 v2 | item semantic ID | 4 × INT(0~255) | contentemb RVQ 양자화 | 의미 기반 이산 분류 코드 |
| `collabemb_user` / `collabemb_item` | 협업 임베딩 모델 v1 | user / item | 128-dim | 구매 이력(SID 시퀀스) | 협업 신호 반영 |
| `twotower_user` / `twotower_item` | Two-Tower | user / item | 128-dim | 콘텐츠 + 행동 시퀀스 | user↔item 동일 공간 매칭 |

> **GTE 3840-dim raw embedding은 Feature Store에 저장하지 않는다.** Two-Tower Item Tower 학습 시 콘텐츠 임베딩 모델 v2 파이프라인이 직접 생성하므로 이중 저장 불필요.

### 모델 계보

```
상품 텍스트
   │
   ▼
[콘텐츠 임베딩 모델 v2] GTE → Autoencoder → RVQ
   │  ├─→ contentemb (16-dim 연속 벡터)
   │  └─→ SID (4-level 이산 코드)
   │
   ├──────────────► [협업 임베딩 모델 v1]  SID 시퀀스 → 협업 임베딩(128-dim)
   │
   └──────────────► [Two-Tower]    콘텐츠 + 행동 → user/item 임베딩(128-dim)
```

콘텐츠 임베딩 모델 v2의 출력(콘텐츠 임베딩 + SID)이 다른 모델의 **입력 피처**가 되는 계층 구조다.

---

## 3. 콘텐츠 임베딩 (contentemb)

> 📄 상세 페이지: **[콘텐츠 임베딩 상세](./02-content-embedding.md)** — Input/Output·모델 구조·v1 대비 차이점

상품 텍스트만으로 표현을 생성한다. 구매 이력이 없는 **신상품도 즉시 임베딩 가능**한 것이 가장 큰 장점이다.

### 구조 (콘텐츠 임베딩 모델 v2)

```
[상품 텍스트 4필드: content_nm / categories / search_text / description]
  → GTE(gte-multilingual-base, Frozen) → 각 768-dim
  → concat → 3072-dim
  → Encoder MLP [3072 → 2048 → … → 32 → 16]
  → x_e: 16-dim (연속 임베딩)  ← contentemb
    ├─→ Category Head: Linear(16, 35/181/772) → CrossEntropy (보조 태스크)
    └─→ RVQ 4-level × 256 codeword
          → Semantic ID: 정수 4개 (각 0~255)  ← SID
          → x_q: 16-dim (양자화 임베딩)
              → Decoder MLP [16 → … → 3072] → Reconstruction Loss (MSE)
```

| 항목 | 내용 |
|------|------|
| 백본 | GTE-multilingual-base (PLM, **고정/Frozen**) |
| 입력 | 상품 텍스트 4필드 × 768 = 3072-dim (v1의 price 필드 제거 — GTE가 수치 관계 학습 불가) |
| 출력 | 16-dim 잠재 벡터 + 4개 SID |
| 학습 손실 | Reconstruction(MSE) + Quantization + Category(보조) |
| 모델 선택 기준 | `best_collision_rate` (Collision Rate 최소 체크포인트) |
| 대상 | 전체 노출 상품 (`raw_product_info.sql`) |

### Category Loss (보조 태스크)

3072→16 극단적 압축에서 Reconstruction Loss만으로는 encoder의 보존 자유도가 너무 높다.
Category Loss는 양자화 **전** `x_e`에 직접 작용해 **"최소한 카테고리를 구분할 정보는 보존하라"** 는 inductive bias를 건다.

```python
loss_total = loss_recon + quant_loss_weight * quant_loss + catg_loss_weight * loss_catg
# catg_loss_weight = 0.1, category_weights = [0.05, 0.25, 2.0]  # [대, 중, 소]
```

소카테고리 가중치 2.0은 커머스에서 소카테고리 유사성이 추천 품질에 직결된다는 판단. 단 16-dim→772-class는 capacity 한계가 있어 top-5 accuracy를 모니터링한다.

## 4. SID — Semantic ID

### 정의

SID는 contentemb를 **RVQ(Residual Vector Quantization)** 로 양자화한 **4-level 이산 코드**다.
각 레벨은 0~255 범위의 정수이며, 상품 하나가 `[sid_1, sid_2, sid_3, sid_4]` 4개 코드를 갖는다.

```
contentemb (16-dim 연속 벡터)
  → RVQ Level 1: 256개 codeword 중 최근접 → sid_1   (잔차 계산)
  → RVQ Level 2: 잔차를 256개 codeword로     → sid_2   (잔차 계산)
  → RVQ Level 3: ...                          → sid_3
  → RVQ Level 4: ... (Sinkhorn 적용)          → sid_4
```

각 레벨은 이전 레벨의 **잔차(residual)** 를 양자화하므로, 레벨이 깊어질수록 더 세밀한 구분을 담당한다. (계층적 coarse→fine 구조)

### 왜 RVQ인가

- **TIGER(NeurIPS 2023)** 설계를 따름 — 추천에서 Semantic ID 생성에 검증된 방식
- 협업 임베딩 모델 v1이 4-level SID를 시퀀스 입력으로 받는 인터페이스가 이미 확립됨
- `vocab_size = 4 × 256 + 1 = 1025` 하드코딩 → 레벨/코드워드 수 변경 시 downstream 전체 재학습 필요

### Sinkhorn 설정 (`sk_epsilons: [0.0, 0.0, 0.0, 0.003]`)

마지막 레벨에만 Sinkhorn을 적용한다.
- 레벨 1~3: 자연 데이터 분포 반영 (KMeans 초기화로 collapse 방지)
- 레벨 4: 잔차 에너지가 낮아 codebook collapse에 취약 → Sinkhorn으로 균등화

### 활용

- **협업 임베딩 모델 v1 입력**: SID 시퀀스를 T5 encoder 입력 vocab으로 사용
- **Two-Tower User Tower 입력**: 유저 행동 시퀀스의 아이템을 SID 계층 합산으로 임베딩 (Exp 6에서 level 1~4 RVQ 계층 합산 적용)

---

## 5. 협업 임베딩 (collabemb)

> 📄 상세 페이지: **[협업 임베딩 상세](./04-collab-embedding.md)** — Input/Output·T5 Encoder 구조·SID 토큰화·서빙·Phase 3 종료 계획

유저의 **구매 이력(SID 시퀀스)** 으로부터 user/item 임베딩을 학습한다. "함께 구매되는 상품" 같은 협업 신호를 반영한다.

| 항목 | 내용 |
|------|------|
| 모델 | 협업 임베딩 모델 v1 |
| 구조 | TIGER 계열 (Transformer 기반 Next-Item Prediction) |
| 입력 | SID 시퀀스 (콘텐츠 임베딩 모델 v2가 생성한 4-level codebook index) |
| 출력 | user/item embedding 각 128-dim |
| 갱신 | 일배치 |
| 서빙 | pgvector IVFFlat ANN (Phase 3 종료 예정) |

> contentemb(콘텐츠 신호)가 cold-start를 담당하고, collabemb(협업 신호)가 행동 기반 정밀도를 담당하는 상호 보완 구조다.

---

## 6. Two-Tower 임베딩

> 📄 상세 페이지: **[Two-Tower 임베딩 상세](./03-two-tower.md)** — Item/User Tower·학습(label pair/loss)·데이터 파이프라인·실험 현황

콘텐츠와 행동을 **함께** 학습해 user와 item을 **동일 공간**에 임베딩한다. user 임베딩으로 item을 직접 ANN 검색할 수 있어 retrieval에 최적이다.

### 구조

```
User Tower                         Item Tower
  행동 시퀀스(SID) + 집계 피처        콘텐츠 임베딩(GTE) + 메타
        │                                │
   Fusion MLP                       Fusion MLP
        │                                │
   user emb (128-dim)               item emb (128-dim)
        └──────────► dot product ◄───────┘
                         │
                       Loss (In-batch softmax)
```

| 구성요소 | 내용 |
|----------|------|
| Item Tower | 콘텐츠 임베딩 모델 v2 GTE(3840-dim) → Fusion MLP → 128-dim (별도 텍스트 인코더 실험 불필요, GTE 재사용) |
| User Tower | 행동 시퀀스(SID 계층 합산) + 집계 피처 → Fusion MLP → 128-dim |
| Negative Sampling | **In-batch + Log-Q Popularity Correction** (Yi et al., 2019) — 인기 편향 보정 |
| Hard Negatives | 미구현 (실험 결과 기각) |
| Retrieval | item emb → pgvector **HNSW** ANN, user emb를 query로 Top-K 검색 |

# → 랭커 모델 v1(Triton) → re랭커 모델 v1 → 센터/재고 필터 → Top-K
```

---

## 9. 용어 정리

| 용어 | 설명 |
|------|------|
| 임베딩 (embedding) | 상품·유저의 특징을 고정 길이 실수 벡터로 인코딩한 표현 |
| latent space | 임베딩 벡터가 위치하는 표현 공간. 거리가 가까울수록 유사 |
| GTE | gte-multilingual-base. 텍스트 → 768-dim 벡터로 인코딩하는 사전학습 언어모델 |
| RVQ | Residual Vector Quantization. 잔차를 반복 양자화해 다단계 이산 코드 생성 |
| SID | Semantic ID. RVQ로 생성한 4-level 이산 분류 코드 |
| Collision Rate | 서로 다른 상품이 동일 코드로 양자화되는 비율 (낮을수록 구분력 좋음) |
| In-batch negative | 배치 내 다른 샘플을 negative로 사용하는 학습 기법 |
| Log-Q Correction | 인기 아이템이 negative로 자주 뽑히는 편향을 보정 |
| ANN | Approximate Nearest Neighbor. 근사 최근접 이웃 검색 |
| HNSW / IVFFlat | pgvector의 ANN 인덱스 알고리즘 |
| PIT join | Point-in-Time join. 이벤트 시점 기준 피처 조인 (누수 방지) |
