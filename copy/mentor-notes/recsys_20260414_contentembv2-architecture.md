> 작성일: 2026-04-14  
> 참고 레포: `kurly-dsd-personalized-recommendation-model-hub`  
> 브랜치: `feature/contentembv2`  

# contentembv2 모델 아키텍처 학습 노트

> 정리본: [RQ-VAE · RVQ · 코드북 · Semantic ID](../docs/concepts/recsys_20261207_rqvae-semantic-id.md)

## 목차

1. [전체 구조 개요](#1-전체-구조-개요)
2. [Train / Infer 역할 분리](#2-train--infer-역할-분리)
3. [Category Loss](#3-category-loss)
4. [학습 주기 및 재학습 영향](#4-학습-주기-및-재학습-영향)

---

## 1. 전체 구조 개요

### 두 단계 분리

- **GTE (`gte-multilingual-base`, frozen)**: 텍스트 → 숫자 벡터 변환. 가중치 학습 안 함.
  - 4개 필드(content_nm, categories, search_text, description) × 768-dim → concat → **3072-dim**
  - v1은 5필드(+ price) × 768 = 3840-dim, v2는 price 제거로 4필드 = 3072-dim

- **학습 모델 (Autoencoder + RVQ)**: GTE 출력을 압축·색인화
  - `in_dim=3072` → Encoder MLP → `e_dim=16` → RVQ → Decoder MLP → `3072`

### 모델 구조 흐름

```
상품 텍스트
    ↓ GTE (frozen)
3072-dim
    ↓ Encoder MLP [2048 → 1024 → 512 → 256 → 128 → 64 → 32 → 16]
16-dim (연속 임베딩)
    ↓ RVQ (4 레벨, 각 256 코드워드)
x_q (16-dim 양자화 임베딩) + Semantic ID (정수 4개)
    ↓ Decoder MLP (역방향)
3072-dim (복원)
```

---

## 2. Train / Infer 역할 분리

### Train에서 학습하는 것

세 가지 Loss를 동시에 최적화:

| Loss | 역할 |
|------|------|
| **Reconstruction Loss** (MSE) | 3072→16→3072 복원 — 정보 보존 검증 신호 |
| **Quantization Loss** | RVQ 코드북이 encoder 출력에 가까워지도록 |
| **Category Loss** | 16-dim 안에 카테고리 정보를 명시적으로 녹이는 보조 신호 |

> Decoder와 Reconstruction Loss가 있는 이유: encoder만 있으면 16-dim이 "무엇을 보존해야 하는지" 학습 신호가 없음. 복원 능력 = 정보 손실 최소화 검증.

### Infer에서 생성하는 것

| 결과물 | 메서드 | 용도 |
|--------|--------|------|
| `item_emb.pt` | `get_embeddings()` | 16-dim 연속 벡터 — ANN/벡터 검색 |
| `item_indices.pkl` | `get_indices()` | 정수 4개 Semantic ID — 생성형 추천 |

### RVQ (Residual Vector Quantizer) 역할

- 연속 16-dim 벡터를 이산 정수 4개로 변환
- 생성형 추천에서 상품을 "토큰 시퀀스"로 다루기 위해 필요
- 4레벨 잔차 반복 양자화: Level 1 근사 → 잔차 → Level 2 근사 → ...
- 이론적 ID 공간: 256^4 ≈ 43억 가지
- **Collision Rate**: 다른 상품이 같은 Semantic ID를 공유하는 비율 — 모델 선택 기준 지표

---

## 3. Category Loss

### 원천 데이터

BQ 상품 테이블 `categories` 컬럼 — `;` 구분 문자열 → 대/중/소 3단계로 파싱

```
"과일;사과;부사"  →  [대: "과일", 중: "사과", 소: "부사"]
→  [대 id: 3, 중 id: 47, 소 id: 312]
```

클래스 수: 대 35개, 중 181개, 소 772개

### 왜 카테고리를 "예측"하게 만드나 (auxiliary task)

Reconstruction Loss만으로는 16-dim이 카테고리 구분력을 가질 보장이 없음.  
`nn.Linear(16, 772)` 분류기를 달고 카테고리를 맞추게 하면 → 역전파 신호가 16-dim으로 전달 → 16-dim 공간에서 같은 소카테고리 상품끼리 가까워짐.

추천 실익: ANN 검색 시 카테고리 일관성 향상.

### 가중치 설계 의도

```python
category_weights = [0.05, 0.25, 2.0]  # [대, 중, 소]
```

- 대카테고리(35개): 너무 쉬워서 낮게 → 쉬운 분류에 capacity 낭비 방지
- 소카테고리(772개): 어렵고 세밀 → 높게 → 추천에서 실제로 중요한 세부 구분 우선 학습
- 대카테고리를 0으로 두지 않는 이유: 계층적 일관성 유지

---

## 4. 학습 주기 및 재학습 영향

### 재학습 방식별 영향 비교

| 방식 | 임베딩 공간 변화 | Semantic ID 연속성 | downstream 재학습 |
|------|----------------|-------------------|-----------------|
| **from scratch** | 완전 재구성 | 보장 없음 | 반드시 필요 |
| **파인튜닝** (`use_pretrained=True`) | 점진적 변화 | 대부분 유지 | 권장 |
| **infer only** (`RUN_TRAIN=false`) | 변화 없음 | 완전 유지 | 불필요 |

### downstream coupling

- **two-tower**: item_emb.pt를 입력 피처로 쓰면 → from scratch 재학습 시 공간 불일치 → two-tower도 재학습 필요
- **생성형 추천**: Semantic ID를 vocab으로 사용 → from scratch 시 "단어 사전"이 무효화 → 생성형 모델도 재학습 필요

> **from scratch는 downstream 모델과 재학습 일정을 동기화하지 않고 단독 실행 금지.**

### 권장 운영 패턴

| 주기 | 액션 | 플래그 |
|------|------|--------|
| **주간** | 신규 상품 커버리지 확장 | `RUN_TRAIN=false` |
| **분기** | 파인튜닝 (Collision Rate 추이 기준) | `use_pretrained=True` |
| **6개월+** | from scratch (downstream 동기화 필수) | `use_pretrained=False` |

### Collision Rate를 재학습 트리거로 활용

- 월간 Collision Rate 추이 모니터링
- 지속 상승 → 파인튜닝 또는 from scratch 검토 신호
- `RUN_TRAIN=false`만 반복하면 점진적 품질 저하 가능

후속(2026-10-07): RVQ·코드북 생성·SID 개념/활용·출처(TIGER/LC-Rec)·성능 측정·개선 포인트 → `recsys_20261007_contentembv2-rqvae-sid-qa.md`
