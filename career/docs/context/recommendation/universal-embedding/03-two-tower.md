# Two-Tower 임베딩 상세

---

## 1. 개요

Two-Tower는 **유저와 아이템을 동일한 128-dim 표현 공간에 임베딩**해, 유저 벡터로 아이템을 직접 ANN 검색(retrieval)할 수 있게 하는 모델이다.

- **핵심 가치**: 콘텐츠 신호(텍스트·카테고리)와 행동 신호(구매 시퀀스)를 **한 모델에서 결합** → cold-start와 협업 신호를 동시에 커버
- **구조**: 독립된 두 타워(User Tower / Item Tower)가 각각 임베딩을 생성하고, 내적(dot product)으로 매칭
- **학습**: In-batch softmax + Log-Q Popularity Correction
- **서빙**: item 임베딩을 pgvector HNSW에 색인 → user 임베딩을 query로 Top-K 후보 생성

> 한 문장: **"유저와 상품을 같은 지도 위에 놓고, 가까운 상품을 추천한다."**

### 왜 Two-Tower인가 (기존 모델 대비)

| | contentemb | collabemb | **Two-Tower** |
|---|---|---|---|
| 입력 신호 | 텍스트만 | 구매 시퀀스(SID)만 | **텍스트 + 행동 결합** |
| user↔item 공간 | 분리 | 분리(별도 projection) | **동일 공간 (직접 매칭)** |
| cold-start | 강함 | 약함 | **강함 (텍스트 타워)** |
| retrieval 적합성 | 간접 | item projection 필요 | **user emb → ANN 직접** |

---

## 2. 아키텍처

```
   User Tower                                Item Tower
 ┌──────────────────────┐              ┌──────────────────────┐
 │ 행동 시퀀스(SID seq)  │              │ GTE 텍스트 임베딩      │
 │ + 프로필(center/등급) │              │ + 카테고리(대/중/소)   │
 │ + 집계(카테고리비율,  │              │ + 가격 + SID           │
 │   구매주기 버킷)      │              │                        │
 └──────────┬───────────┘              └──────────┬───────────┘
    Transformer Encoder                   Text Branch + Struct Branch
    (+ time positional enc)                       │
            │                                Fusion MLP
        Fusion MLP                                │
            │                                      │
   user emb (128-dim)  ◄──── dot product ────►  item emb (128-dim)
                              │
                       In-batch softmax Loss
                       (+ Log-Q correction, temperature=0.07)
```

### 2.1 Item Tower

상품의 **콘텐츠·구조 정보**를 128-dim으로 인코딩한다. (`ItemTower`, config `gte_dim=3072, text_out_dim=256, struct_out_dim=64, emb_out_dim=128`)

| 피처 그룹 | 피처 | 인코딩 | 비고 |
|----------|------|--------|------|
| **텍스트** | 콘텐츠 임베딩 모델 v2 GTE 임베딩 | Text Branch MLP (3072 → 256) | 콘텐츠 임베딩 모델 v2 GTE 캐시 **재사용** (별도 인코더 학습 불필요) |
| **카테고리** | catg_1 / catg_2 / catg_3 (대/중/소) | Embedding lookup | `LABEL_ENC`, vocab은 `category_meta.sql` 고정 |
| **가격** | main_price | Quantile bucket → Embedding | `QUANTILE_BUCKET` |
| **ID** | SID (4-level) | RVQ 코드 → Embedding | 콘텐츠 임베딩 모델 v2 SID |

```
GTE(3072) ──→ Text Branch ──→ 256 ─┐
카테고리/가격/SID ─→ Struct Branch ─→ 64 ─┴─→ Fusion MLP ──→ item emb (128)
```

> Item Tower의 텍스트 신호는 **콘텐츠 임베딩 모델 v2 GTE 캐시를 그대로 가져와** 쓴다(S3 공유). 별도 텍스트 인코더를 학습하지 않으므로 콘텐츠 임베딩과 표현이 정합한다.

### 2.2 User Tower

유저의 **행동 시퀀스 + 프로필 + 집계 통계**를 128-dim으로 인코딩한다. (`UserTower`)

| 피처 그룹 | 피처 | 인코딩 |
|----------|------|--------|
| **구매 시퀀스** | 구매·장바구니 상품의 SID 시퀀스 (90일, 최근 `max_seq_len`=70건) + 행동 타입(구매/장바구니) | Transformer Encoder (buy) + time positional encoding |
| **클릭 시퀀스** | 상품 상세 조회(`view_product_detail`) SID 시퀀스 (14일, 최근 `clk_max_seq_len`=30건) | 별도 Transformer Encoder (clk) + time positional encoding |
| **프로필** | center, grade, age_catg, sex, join_days | Embedding / FIXED_MAP / Quantile bucket |
| **집계 통계** | 카테고리 선호 비율(catg_ratio), 구매 주기 버킷(cycle bucket) | Numerical / Quantile bucket |

- **시퀀스 인코더**: 유저가 구매한 상품들을 SID 시퀀스로 받아 Transformer로 인코딩. 시퀀스 아이템 임베딩은 SID level 1~4 RVQ 계층 합산으로 구성 (Exp 6에서 도입)
- **구매 주기 버킷**: `cycle_quantiles`로 16-버킷 분위수화 → `encoders.pkl` 저장 (infer 시 재사용)
- **dual-sequence · gated fusion (Exp 12-c)**: 구매·클릭을 **별도 Transformer**로 인코딩해 클릭이 구매 표현을 희석하지 않게 한다(Exp 10 기각 사유). SID 임베딩은 두 채널이 공유.
  - 두 채널이 모두 있으면 `g = σ(gate_mlp([buy_cls, clk_cls, has_buy, has_clk, buy_len, clk_len]))`로 `g·buy_cls + (1−g)·clk_cls` 가중합. gate bias +2.0 초기화(σ≈0.88, 구매 우세에서 출발)
  - 한 채널만 있으면 그 채널을 그대로 사용(구매만 → buy_cls / 클릭만인 cold → clk_cls), 둘 다 없으면 프로필만
  - 클릭은 **입력 전용** — positive label에는 넣지 않는다
- **vocab 크기 동적 결정**: `n_center=len(encoders["center_enc"])` 등 — 하드코딩 없이 `encoders.pkl`에서 결정 (CUDA OOB 방지)

### 2.3 Output

| 산출물 | 형태 | 저장 위치 | 용도 |
|--------|------|----------|------|
| **twotower_item** | 128-dim `ARRAY<FLOAT64>` | `<bq-table>{phase}_1d` | pgvector HNSW ANN 색인 |
| **twotower_user** | 128-dim `ARRAY<FLOAT64>` | `user_embeddings_twotower_{phase}_1d` | ANN query 벡터 |

BQ 스키마: `base_date`(파티션) / `content_no` or `m_uuid` / `embedding`(FLOAT64 REPEATED) / `model_version` / `created_at`. 파티션 데코레이터 `table$YYYYMMDD` + `WRITE_TRUNCATE`로 멱등 교체.

---

## 3. 학습

### 3.1 학습 신호 — Label Pair

미래 구매를 정답으로 삼아 (유저, 정답 아이템) pair를 만든다. **시퀀스는 과거, 라벨은 미래**로 분리해 데이터 누수(leakage)를 막는다.

```
user_events  (과거 90일 구매 시퀀스)  →  User Tower 입력
user_labels  (end_dt 이후 N일 구매)   →  정답 아이템 (label pair)
```

- `user_labels.sql`: 학습 기준일(end_dt) **이후** N일간 구매 상품 → **PIT(Point-in-Time) 안전**
- label pair는 warm·cold 유저 모두 포함, cold 유저는 `is_cold_start=True` 플래그
- 라벨 정의: label_days 전체 구매 포함, `gmv > 0` 조건으로 증정품 제외

> ⚠️ in-period train_pairs(시퀀스 기간 내 pair 생성)는 PIT 위반이라 제거됨 — `label_pairs` 단독 사용으로 수정 (2026-05-12)

### 3.2 Loss & Negative Sampling

```python
# In-batch softmax (Sampled Softmax)
# 배치 내 다른 유저의 정답 아이템을 negative로 사용
# Log-Q Correction: 인기 아이템이 negative로 과다 추출되는 편향 보정 (Yi et al., 2019)
temperature = 0.07
```

| 항목 | 값 | 비고 |
|------|-----|------|
| Loss | In-batch softmax | 배치 내 negative 효율 활용 |
| Negative Sampling | In-batch + **Log-Q Popularity Correction** | 인기 편향 보정 (활성화됨) |
| Hard Negatives | **미구현** | Exp 8은 HNM이 아니라 cross-batch negative(FIFO 큐로 이전 배치 아이템을 negative에 추가) — 인기 상품 중복으로 false negative 누적, recall@50 −6.1%로 기각. 유저별로 어려운 negative를 직접 선별하는 HNM은 미시도 |
| temperature | 0.07 | |

**Loss 해석 기준**: In-batch softmax loss는 `log(batch_size)=log(256)≈5.545`가 랜덤 수준. 이보다 낮아야 의미 있는 학습. (val_loss > 5.6이면 학습 실패 신호 — Exp 4 기각 근거)

### 3.3 warm / cold 동시 학습

`is_cold`(last_ord_dt 90일 무구매)로 유저를 구분하되, **단일 모델에서 함께 학습**한다.

- **warm 유저**: 행동 시퀀스를 Transformer로 인코딩
- **cold 유저**: 구매 시퀀스가 비어 있음 → 최근 14일 클릭이 있으면 **클릭 채널 + 프로필**, 클릭도 없으면 **프로필만**으로 임베딩 생성 (Exp 12-c에서 cold 클릭 누락 버그 수정)
- MLflow 지표를 `best_val_loss` / `best_val_loss_warm` / `best_val_loss_cold`로 분리 로깅 → cold-start 성능 별도 추적

| Phase | experiment_version | 학습 구성 |
|-------|--------------------|----------|
| phase0 | `phase0` | warm only (baseline, `max_cold_train_users=0`) |
| phase1 | `phase1` | **warm + cold 동시** (현재 운영, DAG 기본값) |
| phase2 | `phase2` | warm 학습 후 cold fine-tuning (미구현) |

### 학습 설정 (config.yaml)

| 파라미터 | dev | prod | 설명 |
|---------|-----|------|------|
| `max_warm_train_users` | 1,500,000 | 1,500,000 | warm 학습 상한 (dev도 prod와 동일 규모, `overrides.dev`) |
| `max_cold_train_users` | 1,000,000 | 1,000,000 | cold 학습 상한 |
| `max_seq_len` | 70 | 70 | 유저별 최근 구매·장바구니 이벤트 수 (BQ QUALIFY와 동기화) |
| `clk_max_seq_len` | 30 | 30 | 유저별 최근 클릭 이벤트 수 (14일 cut) |
| `batch_size` | 256 | 256 | |
| `lr` | 1e-4 | 1e-4 | |
| `epochs` / `patience` | 20 / 2 | 20 / 2 | early stopping (`min_delta=0.008` 미만 개선은 미개선으로 카운트) |

---

# → 랭커 모델 v1(Triton) → re랭커 모델 v1 → 센터/재고 필터 → Top-K
```

| 단계 | 저장소 | 내용 |
|------|--------|------|
| user 벡터 조회 | Redis (fallback PG) | point lookup |
| 후보 검색 | pgvector **HNSW** | item emb 색인, user emb query로 Top-K |
| 정밀 랭킹 | 랭커 모델 v1 (Triton) | retrieval 후보 재정렬 |

- HNSW 파라미터: `m=16, ef_construction=128, ef_search=200` (128-dim, ~50K items 기준)
- 협업 임베딩 모델 v1 item은 기존 **IVFFlat 유지** → Two-Tower만 HNSW 적용하는 점진 전환 (Phase 3 종료 시 collab 제거)

---

## 7. 다른 임베딩과의 관계

```
콘텐츠 임베딩 모델 v2  ──(GTE 캐시 S3 공유)──→  Two-Tower Item Tower 텍스트 신호
             ──(SID)───────────────→  Two-Tower User/Item Tower 시퀀스·ID 피처

협업 임베딩 모델 v1   ──(현행 retrieval)───→  Phase 3에서 Two-Tower로 단계적 대체
```

| 임베딩 | Two-Tower와의 관계 |
|--------|-------------------|
| **contentemb (GTE)** | Item Tower 텍스트 입력으로 **재사용** — 별도 인코더 불필요, 표현 정합 |
| **SID** | User Tower 시퀀스 + Item Tower ID 피처로 사용 (level 1~4 계층 합산) |
| **collabemb** | retrieval 역할이 겹침 → Two-Tower 검증 후 Phase 3에서 종료 예정 |

> Two-Tower는 contentemb·SID를 **입력으로 흡수**하고, collabemb의 **retrieval 역할을 대체**하는 통합 지점이다.
