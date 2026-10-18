---
date: 2026-04-03
tags:
  - mentor-note
  - recsys
topic: '설계 원칙과 함정'
summary: 'Ranking 임베딩을 ANN 검색에 쓸 수 없는 이유 — metric space vs candidate-aware'
---

# Retrieval vs Ranking — 임베딩 공간 설계 차이

> 출처: 코드 분석 (랭커 모델 v1)

## 핵심 인사이트

**Ranking 임베딩은 Retrieval(ANN 검색)에 쓸 수 없다.** 두 시스템이 요구하는 임베딩 공간의 성질이 근본적으로 다르기 때문이다.

| 관점 | Retrieval 임베딩 | Ranking 임베딩 |
|------|-----------------|---------------|
| **목적** | 수백만 아이템 중 관련 있는 것을 빠르게 검색 | 이미 추려진 N개 후보의 상대적 순위 결정 |
| **공간 성질** | 거리(cosine/inner product) = 관련성 (metric space) | 거리 의미 없음 |
| **사전 계산** | 가능 (인덱스에 저장 후 재사용) | 불가 (후보마다 다른 표현) |
| **학습 방식** | Contrastive Learning (InfoNCE, BPR) | Cross-entropy / BCE |
| **예시** | Two-tower, DPR | DCNv2, TransAct |

---

## Retrieval 임베딩 (Metric Space)

**목표**: 유사 아이템들을 임베딩 공간에서 가깝게 배치

```
유저 u의 과거 행동 → 유저 임베딩
아이템 i → 아이템 임베딩
cos_sim(u, i) ≈ 클릭/구매 확률
```

**학습 원리**:
- Positive pair (실제 클릭/구매 아이템): 임베딩 거리 줄임
- Negative pair (클릭하지 않은 아이템): 임베딩 거리 늘림
- → 임베딩 공간 자체가 유사도 검색에 최적화됨

**Retrieval 단계에서의 사용**:
```
아이템 임베딩 i_1, i_2, ..., i_M 미리 계산 → HNSW 인덱스에 저장
쿼리: 유저 u → 유저 임베딩 계산 → ANN으로 Top-K 유사 아이템 빠르게 검색
```

---

## Ranking 임베딩 (Candidate-Aware)

**목표**: 이미 후보로 추려진 N개 아이템을 유저별로 최적 순서로 정렬

랭커 모델 v1의 TransAct 모델:
```python
def forward(self, 
    item_emb_sequence,        # 유저 과거 행동 [B, L, D]
    candidate_item_emb,       # 후보 N개 [B, N, D]
    ...):
    
    # 핵심: candidate_item_emb가 인풋으로 필요
    X_fused = _early_fusion(item_emb_sequence, action_type_sequence, 
                           candidate_item_emb)
    # 유저 시퀀스를 N개 후보 각각과 pair로 만들어 Transformer 입력
    # 출력: [B, N] 스코어 (각 후보의 순위)
```

**특징**:
- **후보를 알아야 임베딩 계산 가능** → 각 (유저, 후보) 쌍마다 다른 표현 생성
- 임베딩 공간에 절대 위치가 없음 → 코사인 거리로 검색 불가
- 학습: BCE 또는 Cross-entropy (순위 손실)

**ANN 검색이 불가능한 이유**:
```
Retrieval 단계: 후보가 아직 정해지지 않음
→ TransAct 모델을 실행할 수 없음
→ 아이템 임베딩을 미리 계산해서 인덱스에 저장할 수 없음
```

---

## NTP Loss vs Contrastive Loss

**랭커 모델 v1의 협업 임베딩 모델 v2** (학습 방식):
- **NTP(Next Token Prediction)** 손실
- Semantic ID 시퀀스에서 다음 토큰 예측
- Sequential 태스크 → 임베딩 공간이 metric space를 보장하지 않음
- 따라서 두 임베딩의 거리 = 관련성이라는 보장 없음

**Contrastive Learning** (Retrieval 모델):
- Positive pair: 가깝게, Negative pair: 멀게 직접 최적화
- → 임베딩 공간 자체가 유사도 검색에 최적화됨
- 예: Two-tower에서 유저-구매아이템 pair는 가깝게, 유저-미구매아이템은 멀게

---

## 설계 원칙

1. **Retrieval 단계**: Contrastive learning으로 학습된 Two-tower 모델 사용
   - 유저/아이템 임베딩을 미리 계산해서 ANN 인덱스에 저장
   - 빠른 검색 가능

2. **Ranking 단계**: Candidate-aware 모델 (TransAct, DCNv2) 사용
   - 후보 N개를 입력으로 받아 최적 순위 계산
   - 정확도 우선

3. **Cold-start 처리**: Ranking 모델에서만 처리
   - Retrieval 단계에서 후보가 없으면 랜덤 또는 인기도 기반 fallback
   - Ranking에서 유저/아이템 정보가 없으면 경험적 스코어 대체

---

## 관련 코드 위치

| 개념 | 파일 | 설명 |
|------|------|------|
| TransAct early_fusion | `랭커 모델 v1/models/transact/model.py` | 후보를 유저 시퀀스와 early fusion |
| Candidate-aware 출력 | `랭커 모델 v1/models/transact/model.py` line ~111 | `forward()` 후보마다 다른 표현 |
| 협업 임베딩 모델 v2 NTP loss | `랭커 모델 v1/models/협업 임베딩 모델 v2/model.py` | Sequential ID 시퀀스 학습 |
| Cold-start fallback | `랭커 모델 v1/deploy/sdk/랭커 모델 v1_sdk/dataset.py` line ~111 | 임베딩 없을 시 경험적 스코어 |
