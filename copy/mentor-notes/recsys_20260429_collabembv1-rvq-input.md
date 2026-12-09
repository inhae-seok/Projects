# collabembv1 모델 이해 — RVQ 토크나이징 / Input / Loss / 시퀀스 길이

> 작성일: 2026-04-29  
> 참고 문서: `work-log/recommendation/context/details/collabembv1-model.md`  
> 관련 모델: collabembv1 (kurly-dsd-personalized-recommendation-model-hub)
> 정리본: [RQ-VAE · RVQ · 코드북 · Semantic ID](../docs/concepts/recsys_20261207_rqvae-semantic-id.md)

---

## 1. RVQ — Layer별 code와 토큰의 의미

### 배경: RVQ (Residual Vector Quantization)

ContentEmbV1이 아이템 임베딩을 **압축**할 때 사용하는 방법.  
하나의 아이템을 4단계로 근사화한다.

```
아이템 원본 임베딩 (고차원 벡터)
  ↓ Layer 0: 가장 큰 덩어리 포착 → code 100 (256개 중 100번 클러스터)
  ↓ Layer 1: Layer 0이 못 잡은 잔차 포착 → code 50
  ↓ Layer 2: Layer 1이 못 잡은 잔차 포착 → code 200
  ↓ Layer 3: Layer 2가 못 잡은 잔차 포착 → code 10
```

- **code**: 해당 레이어 codebook(256개 클러스터)에서 이 아이템이 속하는 클러스터 인덱스 (0~255)
- 4개 code 조합 → 아이템 1개의 "주소" (256⁴ = 4억 가지 표현 가능)

### 왜 토큰으로 변환하는가?

Layer 0의 code 50과 Layer 1의 code 50은 **다른 의미**다.  
T5가 구분할 수 있도록 offset을 더해 전체 vocab 내에서 고유한 ID를 부여한다.

```
Layer 0, code 50 → 0×256 + 50 = 50    (vocab 0~255)
Layer 1, code 50 → 1×256 + 50 = 306   (vocab 256~511)
Layer 2, code 50 → 2×256 + 50 = 562   (vocab 512~767)
Layer 3, code 50 → 3×256 + 50 = 818   (vocab 768~1023)

vocab_size = 4×256 + 1 = 1025  (1024 = pad token)
```

**code** = 레이어 내 상대적 위치  
**토큰** = 전체 vocab에서의 절대 위치

---

## 2. Input 데이터 흐름

```
BigQuery (90일 구매 이력, 최소 2회 주문 사용자)
  ↓ Preprocessor
{user_id, history: [[item_idx, ...], ...]}
  ↓ InferenceDataset
Semantic ID 시퀀스 (flatten, 최대 256 토큰)
  ↓
token_embed + order_pe (몇 번째 주문?) + layer_pe (4-layer 중 어느 레이어?)
  ↓
T5 Encoder (d_model=128, num_layers=4)
```

- 의존: ContentEmbV1이 먼저 생성한 `item_dataset.pkl` (item_embeddings, item_semantic_ids)

---

## 3. 목표변수 (Loss) — 미래 시점 구매

Collaborative Filtering 계열의 전형적인 패턴:

```
Input  : 90일 구매 이력 (t-90 ~ t)
Target : 이후 구매 아이템 (t+1 이후) ← 미래 시점
```

구체적인 방식은 두 가지 중 하나일 가능성:

| 방식 | 설명 |
|------|------|
| **Next-item prediction** | 시퀀스 마지막 아이템 제외 → input, 마지막 아이템 → target |
| **Future window** | 90일 이력 → input, 이후 N일 구매 → positive target |

⚠️ `trainer.py`가 레포에 없어 정확한 loss 함수 / negative sampling 전략 미확인 → 담당자 문의 필요

---

## 4. 구매 시퀀스 최대 길이

- 최대 256 토큰 (`max_history_len: 256`)
- 1 아이템 = 4 토큰 → **최대 64개 아이템**
- 초과 시 truncation 방향(앞/뒤)은 코드 확인 필요

---

## 미확인 사항 (담당자 문의 필요)

| 항목 | 내용 |
|------|------|
| Loss 함수 | BPR? InfoNCE? negative sampling 전략? |
| 목표변수 정확한 구성 | Next-item vs Future window |
| Truncation 방향 | 오래된 구매부터 자르는가, 최신부터인가 |
| trainer.py 위치 | 별도 레포 또는 이전 브랜치에 존재하는지 |
