# 콘텐츠 임베딩 모델 v1 모델 배경지식

> 목적: 임베딩/RQ-VAE 개념 이해 (WHY 중심)  
> 연관 문서: `콘텐츠 임베딩 모델 v1-model.md` (핵심 코드), `콘텐츠 임베딩 모델 v1-kfp.md` (파이프라인)

---

## 1. 왜 임베딩이 필요한가

"이 상품과 비슷한 상품 찾기"를 컴퓨터로 하려면 **상품을 숫자 벡터로 표현**해야 함.

벡터로 표현하면 **거리 계산**으로 유사도를 구할 수 있음:
```
[김치 16-dim 벡터] vs [깍두기 16-dim 벡터] → 거리 가까움 → 유사한 상품
[김치 16-dim 벡터] vs [샴푸 16-dim 벡터]   → 거리 멀음  → 관련 없는 상품
```

이 모델의 목표: **상품 텍스트 정보 → 16-dim 벡터** 변환기를 학습

---

## 2. GTE 임베딩 — 텍스트를 숫자로

`Alibaba-NLP/gte-multilingual-base`는 문장을 768-dim 벡터로 변환하는 언어모델.

5개 필드를 각각 임베딩 후 이어붙임(concat) → **3,840-dim**:

| 필드 | 예시 |
|------|------|
| content_nm | "제주 감귤 1kg" |
| price | "3900" |
| categories | "대카테고리:과일; 중카테고리:감귤류; ..." |
| search_text | "감귤 귤 제주도 ..." |
| description | "당도 높고 신선한 ..." |

**왜 필드별로 따로 임베딩하나?** 하나의 긴 텍스트로 합치면 언어모델이 필드 의미를 섞어버릴 수 있음. 필드별 독립 임베딩 후 concat하면 각 필드 정보가 보존됨.

---

## 3. Autoencoder — 왜 3840을 16으로 줄이나

3,840-dim은 너무 커서 실시간 유사도 검색에 비효율적 → Autoencoder로 압축

```
[Encoder] 3840 → 2048 → 1024 → 512 → 256 → 128 → 64 → 32 → 16  (압축)
[Decoder] 16   → 32  → ...  → 3840                               (복원)
```

학습 목표: Decoder가 16-dim에서 원래 3840-dim을 최대한 복원 → 16-dim이 핵심 정보를 담도록 강제

> 비유: JPEG 압축처럼 핵심 정보는 살리고 용량을 줄이는 것

---

## 4. Vector Quantization(VQ) — 연속 벡터를 이산 코드로

Encoder가 만든 16-dim 벡터(연속값)를 **미리 정해둔 코드북(256개 벡터) 중 하나로 교체**

```
인코더 출력: [0.13, -0.45, 0.77, ...]  ← 무한히 다양한 실수값
                    ↓ 가장 가까운 코드북 벡터 찾기 (L2 거리)
코드북 #127:  [0.11, -0.43, 0.79, ...]  ← 256개 중 하나로 스냅
```

**왜 굳이 이산화(코드북으로 교체)하나?**
- 비슷한 상품들이 **같은 코드북 벡터**를 공유하면서 자연스럽게 그룹화됨
- `indices = 127` 한 숫자로 상품을 식별 가능 → 검색 효율화

---

## 5. RVQ — VQ를 4번 반복하는 이유

단일 VQ(코드북 256개) → 표현 경우의 수 256가지뿐 → 상품 수십만 개에 부족

**Residual VQ**: "틀린 부분(잔차)을 또 양자화"를 반복

```python
residual = x_e              # 원본

# 레벨 1: 코드북 A에서 가장 가까운 벡터 → 코드 #127
x_res1 = quantizer1(residual)
residual = residual - x_res1  # 아직 표현 못한 잔차

# 레벨 2: 코드북 B에서 잔차 양자화 → 코드 #43
x_res2 = quantizer2(residual)
residual = residual - x_res2

# 레벨 3~4: 반복 → 코드 #211, #88

x_q = x_res1 + x_res2 + x_res3 + x_res4  # 최종 양자화 벡터
indices = [127, 43, 211, 88]              # → Semantic ID
```

표현 가능 경우의 수: 256⁴ = **약 42억 가지** → 수십만 상품을 고유하게 식별 가능

---

## 6. Semantic ID — (127, 43, 211, 88)이 뭔가

4-tuple 코드 `(127, 43, 211, 88)`이 **상품의 이산 ID**

핵심 특성:
- **비슷한 상품은 앞 레벨 코드가 같음**: 감귤류 상품들은 레벨 1 코드가 #127로 같을 수 있음
- **레벨이 깊어질수록 세분화**: 레벨 1은 대략적 카테고리, 레벨 4는 세부 구분

활용처:
- 추천 시스템의 **Beam Search** (다음 추천 상품 코드 예측)
- 유사 상품 검색 시 레벨 1 코드 공유 상품끼리 후보군 구성

---

## 7. 손실 함수 — 각 항목이 모델에 무엇을 가르치는가

```python
loss_total = loss_recon + 1.0 * quant_loss + 0.1 * loss_catg
```

| 손실 | 가르치는 것 |
|------|------------|
| **Reconstruction** (MSE) | "16-dim에서 원래 3840-dim을 복원할 수 있어야 한다" → 정보 손실 최소화 |
| **Quantization** | "코드북이 실제 데이터 분포에 가까워야 한다" + "인코더 출력이 코드북에 가까워야 한다" |
| **Category** (CrossEntropy × [0.05, 0.25, **2.0**]) | "16-dim 벡터만 봐도 대/중/소 카테고리를 맞춰야 한다" → 의미적 구조 반영 |

소카테고리 가중치(2.0)가 가장 높은 이유: 소카테고리가 상품 유사도에 가장 직접적인 영향을 주기 때문

---

## 8. Collision Rate — 왜 모델 품질 지표로 쓰나

```python
# 전체 상품의 Semantic ID를 "127-43-211-88" 문자열로 변환 후 중복 체크
collision_rate = (전체 상품 수 - 고유 ID 수) / 전체 상품 수
```

- Collision Rate = 0 → 모든 상품이 서로 다른 ID → 완벽한 구분
- Collision Rate = 0.3 → 30%의 상품이 다른 상품과 같은 ID 공유 → 검색 품질 저하

**왜 Loss가 아닌 이걸 Best 모델 기준으로 쓰나?** Loss가 낮아도 ID 충돌이 많으면 실제 검색 성능이 나쁠 수 있음. 최종 사용 목적(고유 ID로 상품 구분)에 직접 연결된 지표.

---

## 9. Feature Masking — 왜 필드를 일부러 지우나

```python
# 학습 시 50% 확률로 5개 필드 중 일부를 0으로 마스킹 (mask_prob=0.3)
if random.random() < 0.5:
    masked_data = apply_masking(data, feature_dim=768, mask_prob=0.3)
```

**목적**: description이 없는 신상품, 검색어가 빈 상품 등 **실제 데이터의 불완전함**에 강건하게 만들기

특별 규칙:
- description 없는 상품 → content_nm 마스킹 금지 (유일한 정보이므로)
- description 있는 상품 → content_nm / description 중 최소 하나는 반드시 보존

> 비유: 시험 공부 시 교과서 일부를 가리고 외우는 것. 일부가 없어도 전체를 추론할 수 있는 능력을 키우는 것

---

## 10. 참고 문헌

### 핵심 논문 (직접 연관)

| 논문 | 저자 | 학회/연도 | 연관성 |
|------|------|-----------|--------|
| **Recommender Systems with Generative Retrieval** (TIGER) | Rajput et al. | NeurIPS 2023 | 콘텐츠 임베딩 모델 v1과 가장 직접 연관. 아이템 텍스트 → RQ-VAE → Semantic ID → Transformer 추천 전체 파이프라인 제안. 4-level Semantic ID, Collision Rate 개념의 출처 |
| **Autoregressive Image Generation using Residual Quantization** (RQ-VAE) | Lee et al. | CVPR 2022 | Residual Vector Quantization + VAE 조합 원본 논문. 이미지 생성에 처음 적용, TIGER에서 추천으로 전이 |
| **Neural Discrete Representation Learning** (VQ-VAE) | van den Oord et al. | NeurIPS 2017 | VQ + Straight-Through Estimator 원조. Commitment Loss / Codebook Loss 손실 함수 정의 출처 |

### 관련 논문 (배경 이해용)

| 논문 | 저자 | 학회/연도 | 연관성 |
|------|------|-----------|--------|
| **Generating Diverse High-Fidelity Images with VQ-VAE-2** | Razavi et al. | NeurIPS 2019 | 다중 레벨 VQ 계층 구조 발전 |
| **Self-Attentive Sequential Recommendation** (SASRec) | Kang & McAuley | ICDM 2018 | Semantic ID를 입력으로 받는 Transformer 추천 모델 |
| **TransAct: Transformer-based Realtime User Action Model for Recommendation at Pinterest** | Xia et al. | KDD 2023 | README에서 참조. 실시간 행동 기반 추천 |

### 읽는 순서

```
VQ-VAE (NeurIPS 2017)   ← VQ 기본 개념, Straight-Through Estimator
    ↓
RQ-VAE (CVPR 2022)      ← Residual 반복 양자화
    ↓
TIGER (NeurIPS 2023)    ← 추천 시스템 적용 + Semantic ID 전체 파이프라인
```

> TIGER 논문 하나만 읽어도 콘텐츠 임베딩 모델 v1 설계 의도의 90%를 이해할 수 있음
