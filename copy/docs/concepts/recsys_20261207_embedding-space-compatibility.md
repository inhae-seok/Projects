# 임베딩 공간 정합 (Embedding Space Compatibility)

> 정리일: 2026-12-07
> 원재료: [임베딩 공간 불일치](../../mentor-notes/dl_20260325_embedding-space-mismatch.md) · [Retrieval vs Ranking 임베딩](../../mentor-notes/recsys_20260403_retrieval-vs-ranking-embedding.md) · [재학습과 벡터 공간 호환성](../../mentor-notes/recsys_20261127_embedding-retraining-compatibility.md)

## 한 줄 요약

임베딩 벡터의 숫자는 **"무엇을 의미하도록, 어느 회차에 학습됐는가"** 안에서만 뜻이 있다. 다른 목적(loss)·다른 모델·다른 학습 회차의 벡터를 섞어 내적하면 에러 없이 의미 없는 값이 나오는 **silent failure**가 생기므로, 같은 공간끼리만 쓰거나 명시적으로 정렬한다.

## 개념

### 1. 공간 불일치 — 왜 섞으면 안 되나

- 임베딩 차원이 같아도, 각 축의 의미는 **학습 목표(loss)**가 정한다
- 서로 다른 공간의 벡터를 내적해도 **항상 숫자가 나온다** → 코드 에러로는 발견되지 않음
- 오프라인 지표(recall@K 등)로 검증하지 않으면 모른 채 배포될 수 있다

```
✅ Retrieval:  모델A user emb × 모델A item emb   (같은 공간에서 contrastive 학습)
✅ Ranking:    모델B(user, 모델A item emb) → MLP → score   (MLP가 이질적 입력을 처리하도록 학습)
❌ 혼용:       모델B user emb × 모델A item emb (ANN 검색)   (다른 공간 직접 곱)
```

### 2. Retrieval 임베딩 vs Ranking 임베딩

| 관점 | Retrieval 임베딩 | Ranking 임베딩 |
|------|-----------------|---------------|
| 목적 | 거대 카탈로그에서 관련 후보를 빠르게 검색 | 추려진 N개 후보의 상대 순위 결정 |
| 공간 성질 | 거리(cosine/inner product) = 관련성 (metric space) | 거리에 의미 없음 |
| 사전 계산 | 가능 (인덱스 저장 후 재사용) | 불가 (후보마다 다른 표현) |
| 학습 방식 | Contrastive (InfoNCE, BPR) | Cross-entropy / BCE |
| 예시 | Two-tower, DPR | DCNv2, TransAct |

- **Retrieval**: positive pair는 가깝게, negative pair는 멀게 직접 최적화 → 공간 자체가 유사도 검색용
- **Ranking(candidate-aware)**: 후보를 입력으로 받아 (유저, 후보) 쌍마다 다른 표현을 만든다 → 후보가 정해지기 전인 retrieval 단계에서는 실행 불가, ANN 인덱스에 넣을 수 없다
- **Next-token prediction(NTP) 같은 sequential loss**도 metric space를 보장하지 않는다 → 두 벡터의 거리 = 관련성이라는 보장이 없다

설계 원칙: retrieval은 contrastive two-tower(미리 계산 → ANN), ranking은 candidate-aware 모델(정확도 우선).

### 3. 재학습하면 공간이 바뀐다

- 임베딩은 내적·거리 같은 **상대 관계만** 학습한다. 공간 전체를 회전해도 loss가 같으므로 축 방향이 정해지지 않는다
- 따라서 같은 데이터로 처음부터(scratch) 다시 학습해도 다른 공간이 나온다 (무작위 초기화·배치 순서·GPU 비결정성). **버그가 아니다** — 막는 게 아니라 "바뀌어도 깨지지 않게" 설계한다

**가중치 재학습과 임베딩 재계산을 분리**한다.

| 단계 | 주기 | 하는 일 |
|---|---|---|
| 가중치 재학습 | 드물게 | 관계 패턴 갱신 (공간이 바뀜) |
| 인퍼런스(임베딩 재계산) | 자주 | 고정 가중치로 최신 행동·신규 아이템 반영 (공간 유지) |

적정 재학습 주기는 "모델 나이별 오프라인 recall 감소 곡선"으로 측정해 정한다.

### 4. ID 룩업 vs 피처 기반(inductive) — 두 축을 섞지 않는다

| 축 | ID 룩업 (`nn.Embedding(n_ids, d)`) | 피처 기반 (속성 → 신경망 → 벡터) |
|---|---|---|
| ① 재학습 없이 신규 유저·아이템 벡터 생성 | 불가 (학습된 행 없음) | 가능 |
| ② scratch 재학습 시 기존 벡터 유지 | 전부 바뀜 | 전부 바뀜 |

ID가 고유해도 그 ID의 **벡터 값**은 유지되지 않는다. 신규만 영향받는 것처럼 보이는 건 warm-start로 기존 행이 거의 안 움직일 때뿐이고, 그때도 조금씩 드리프트한다.

### 5. Warm-start

- 정의: 새 학습을 무작위 초기값이 아니라 **직전 모델 가중치에서 시작** (반대: scratch). incremental training·fine-tuning 계열
- 효과: 빠른 수렴, 직전 공간과 가까운 곳에서 출발해 공간 변화가 작다
- 한계: ① 공간 일치를 **보장하지 않는다** — 회차마다 드리프트 누적 ② 오래된 패턴·초기 실수가 남는 편향 → 주기적으로 scratch를 섞기도 한다 ③ 구조 변화(vocab 크기·차원)가 있으면 가중치를 그대로 못 싣는다

### 6. 호환성 전략 (비용 낮은 순)

| 방식 | 원리 | 한계 |
|---|---|---|
| A. 버전 묶음 (업계 기본) | 벡터에 `model_version`을 달고 같은 버전끼리만 사용. 상류가 바뀌면 하류도 재학습·재색인 | 하류 재학습 비용, 과거 이력은 재추론 필요 |
| B. 회전 불변 피처로 전달 | 원본 벡터 대신 같은 버전 안에서 계산한 cosine 점수·top-k 이웃·군집 ID를 넘김 | 정보 손실, 군집 재학습 시 ID도 바뀜 |
| C. warm-start + 근접 제약 | 직전 가중치에서 시작 + 앵커 벡터가 멀어지지 않게 L2/distillation loss | 강할수록 새 패턴을 덜 배움, 드리프트 0 아님 |
| D. 사후 정렬 | 앵커로 새→구 공간 직교 변환 (orthogonal Procrustes) | 회전·반사만 보정 |
| E. 하위 호환 학습 (BCT) | 새 모델이 구 모델 출력과도 맞도록 loss 추가 → 신·구 혼용 가능 (Shen et al., CVPR 2020) | 구현 복잡, 성능 일부 희생 |

서로 다른 **목적**의 모델 간 혼용(§1)에는 추가로: projection layer(한쪽 벡터를 상대 공간으로 변환하는 선형층만 contrastive로 학습) / 각자 공간에서만 사용 / 같은 공간에서 처음부터 재학습(가장 비쌈).

| 소비 방식 | 권장 |
|---|---|
| 검색 (user·item 함께 사용) | A — 한 회차의 user·item을 함께 교체 |
| 하류 모델이 벡터를 피처로 학습 | A 또는 B, 소비자가 늘면 C·E |
| 장기 이력을 피처로 사용 | A + 고정 체크포인트로 이력 재추론 |

## 언제 쓰나 / 함정

**이 개념이 필요한 순간**
- "다른 모델의 임베딩을 fallback으로 쓰자" (커버리지 보완)
- 여러 임베딩을 섞어 최종 점수를 만들 때 (ensemble)
- 새 모델 임베딩으로 기존 ANN retrieval을 교체·개선할 때, 모델 버전 업그레이드
- 임베딩을 하류 모델 **피처**로 쓸 때 (특히 여러 기간 파티션을 이어 붙일 때)

**체크리스트**
- [ ] 두 임베딩의 학습 loss가 같은가, 같은 공간에서 학습됐는가
- [ ] 같은 **학습 회차(model_version)** 인가 — 기간을 이어 붙인 학습셋에 버전이 섞이지 않았나
- [ ] 혼용하려면 projection/adapter가 필요한가
- [ ] 오프라인 평가(recall@K, NDCG)를 반드시 수행했는가

**함정**
- "공간이 달라 못 쓴다"를 **생산 쪽 학습 방식 탓**으로 진단하면 warm-start 같은 엉뚱한 해법으로 간다. 먼저 **사용처가 버전을 섞고 있나**를 본다 — warm-start로는 버전 혼용이 해소되지 않는다
- 이력 재추론용 체크포인트는 **학습셋 기간 이전에 학습 종료된 것**이어야 한다. 이후 모델로 과거 벡터를 만들면 그 기간 행동을 이미 본 출력이 피처로 들어가는 누수
- warm-start 로드가 실패해도 경고만 남기고 scratch로 진행하는 구현은 조용히 공간을 바꾼다. 매 학습마다 범주형 vocab(encoder)을 새로 만들면 카테고리 하나만 늘어도 embedding shape가 달라져 로드가 실패한다 → 이전 vocab에 정렬 + 신규 행만 확장 + 로드 실패 시 fail

> ⚠️ 원본 간 불일치: ① rankerv1의 CollabEmbV2 학습 방식이 [임베딩 공간 불일치 노트](../../mentor-notes/dl_20260325_embedding-space-mismatch.md)에는 "BCE ranking loss로 클릭/구매 예측"으로, [Retrieval vs Ranking 노트](../../mentor-notes/recsys_20260403_retrieval-vs-ranking-embedding.md)에는 "Semantic ID 시퀀스의 NTP loss"로 적혀 있다. 어느 쪽이든 metric space가 아니라는 결론은 같지만, 학습 방식 기술은 코드로 재확인이 필요하다. ② Retrieval vs Ranking 노트는 "cold-start는 ranking 모델에서만 처리, retrieval은 랜덤·인기 fallback"을 설계 원칙으로 두지만, [재학습 호환성 노트](../../mentor-notes/recsys_20261127_embedding-retraining-compatibility.md)와 [content cold-start 노트](../../mentor-notes/recsys_20260612_retrieval-coldstart-calibration.md)는 피처 기반 two-tower가 retrieval 단계에서 신규 아이템 벡터를 만들 수 있다고 본다. 후자는 ID 룩업 retrieval에 한정된 원칙으로 읽는 것이 맞아 보이나(추정) 원본에 명시는 없다.

## 우리 사례

- **CollabEmbV1 / V2 혼용 검토** — V1(contrastive, user·item 같은 공간)과 V2(item embedding 없음)를 섞어 FAISS 검색하면 silent failure. 현 파이프라인은 각자 공간에서만 사용(retrieval=V1끼리, ranking=V2+MLP). [노트](../../mentor-notes/dl_20260325_embedding-space-mismatch.md)
- **rankerv1 코드 분석** — TransAct가 후보를 early fusion으로 입력받는 candidate-aware 구조라 ANN 검색에 쓸 수 없음을 확인. [노트](../../mentor-notes/recsys_20260403_retrieval-vs-ranking-embedding.md)
- **Two-Tower 벡터를 ESMM 피처로 사용** — "주차마다 공간이 달라 못 쓴다"는 진단을 재검토해, 원인을 생산 쪽(Two-Tower는 행마다 model_version 보유, user·item 동일 회차)이 아니라 **사용처가 여러 버전 파티션을 이어 붙인 것**으로 정정. 해법은 학습 기간 이전 체크포인트 하나로 재추론. model-hub Two-Tower는 ID 임베딩이 없는 완전 피처 기반이며 warm-start 옵션은 현재 미사용. [노트](../../mentor-notes/recsys_20261127_embedding-retraining-compatibility.md)
