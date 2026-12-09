# Two-Tower 임베딩 공유(Shared Item Embedding) 검토

> 2026-12-07 · 계기: 이봉호님 문의(S&D 모델개발 Tribe「개인화 추천 모델 개편」12/4 자료와 비교) — 슬랙 C091KAJALMC p1796617786822839
> 참고 자료: https://docs.google.com/presentation/d/1-j3aqgFKr2kbH5NxXKQ7kQbMT-c7ZcnFyfz-9MRUWMY/edit
> 정리본: [Two-Tower 학습 기법 — user tower 설계 · in-batch softmax/Log-Q · negative · gated fusion · two-stage](../docs/concepts/recsys_20261207_two-tower-training.md)

## 1. 현재 구조 — "SID 공유"와 "임베딩 공유"는 다르다

| 구분 | 공유 여부 | 내용 |
|---|---|---|
| SID 코드(정수 번호) | ✅ 공유 | contentembv2(RQ-VAE)가 만든 `sid_1~4`(각 0~255)를 두 타워가 같은 값으로 입력 |
| 번호→벡터 임베딩 테이블 | ❌ 분리 | User: `sid_emb_1~4` 각 `Embedding(257,128)`, 4레벨 합산(`user_tower.py:95-98,177`) / Item: `Embedding(257,8)` 1개를 4레벨이 공유(`item_tower.py:49,84-87`) |

- 두 테이블은 Two-Tower 학습에서 처음부터 따로 학습(contentembv2 codebook으로 초기화 안 함. `use_pretrained`는 이전 TT 가중치 로드)
- User Tower 시퀀스 입력 = SID 합산 + action + time PE. GTE(3840)·카테고리·가격은 Item Tower에만
- 4레벨 합산이라 시퀀스 구분력은 거칠지 않음(사용 조합 약 15만, 상품 12만 — 메모리 기록). 한계는 "구분력"이 아니라 "시퀀스에 콘텐츠 정보(GTE·가격·카테고리)가 없음"
- 모든 상품을 커버하므로 커버리지는 공유의 근거가 아님(시퀀스 내 SID 결손 0.43%만 padding)
- ⚠️ `user_tower.py:94` 주석·Exp12 문서의 "item tower와 정렬 유지 위해 공유"는 **User Tower 내부 buy/clk 시퀀스 간 공유**를 뜻함. 타워 간 공유 아님

```
contentembv2 ──(sid 37)──┬─▶ User: sid_emb_1[37] → 128d ┐ 서로 다른
                         └─▶ Item: sid_emb[37]   → 8d   ┘ 학습 파라미터
```

## 2. 레퍼런스 계보

| | 우리 Two-Tower | S&D Core Model |
|---|---|---|
| 계보 | 검색·매칭형 Two-Tower — YouTube DNN 골격 + 사내 rankerv1 시퀀스 Transformer(CLS) | 순차 추천 — SDM 계열로 추정(슬라이드 "SDM" 표기) / SASRec·BERT4Rec 관례 |
| 기본 가정 | 유저·상품은 이종 피처를 가진 별개 객체 | 유저 = 상품 시퀀스, 상품은 단일 공간 |
| 임베딩 공유 | 없음(기본형) | 공유(기본형) |
| 시퀀스 | 구매 + 클릭 이중 시퀀스(90일) | M(90일·50개) / D(14일·15개) / H(직전 세션·10개, 매시간) + Gated Fusion |

- 우리 설계 근거 문서: `work-log/archive/universal-embedding/output/20260413_architecture-plan.md`(참고: YouTube DNN, PinSage, rankerv1). Loss = in-batch sampled softmax + Log-Q(원전 Yi et al. 2019로 추정, 문서 미인용)
- SASRec §3.4 Shared Item Embedding: 파라미터 감소·과적합 완화 목적. **같은 임베딩은 비대칭 전이(A→B≠B→A) 표현이 어렵다**고 논문이 직접 지적, self-attention 비선형 변환으로 보완
- SDM 원문이 입력/출력 임베딩을 묶는지는 **미확인**
- S&D 슬라이드: collabembv1 대비 Recall@300 +57%, Coverage@300 +137%, **Cold Item Recall@300 −56%**(평가기간 구매 ≤1 상품). 공유 임베딩과의 인과는 미검증

링크
- YouTube DNN (RecSys 2016): https://research.google/pubs/deep-neural-networks-for-youtube-recommendations/ · PDF https://static.googleusercontent.com/media/research.google.com/ko//pubs/archive/45530.pdf
- Yi et al. Sampling-Bias-Corrected (RecSys 2019): https://research.google/pubs/sampling-bias-corrected-neural-modeling-for-large-corpus-item-recommendations/ (링크 미검증)
- SASRec: https://arxiv.org/abs/1808.09781 (미검증) · SDM: https://arxiv.org/abs/1909.00385 (미검증)

## 3. 공유 방법 3안

| 안 | 변경 | 시퀀스 상품 벡터 | 비용 |
|---|---|---|---|
| A. SID 테이블 공유 | `sid_emb`를 양 타워 공용(Item 쪽 128d + `Linear(128→32)`) | SID 기반 그대로 | 작음, 기대효과도 작음 |
| B. 텍스트 투영층 공유 | Item의 `text_proj`(GTE→256)를 시퀀스에도 적용: `x = sid_sum + seq_proj(text_proj(gte[seq]))` | SID + GTE | 중간 — **1순위 권장** |
| C. Item Tower 출력 투입 | 과거 상품마다 Item Tower 통과(출력 128 = d_model 128) 후 sid 합산 자리에 사용 | 후보와 동일 함수 | 큼 |

- C-1 end-to-end: 배치 512 × L70 × 2시퀀스 ≈ 7만 item forward/배치(유니크 dedup 필요), GTE 조회 메모리 부담 — 기존 OOM 이력과 상충
- C-2 직전 모델 item_emb(12만×128)를 고정 피처로 조회: 싸지만 gradient 없음(엄밀한 공유 아님)

## 4. 분리 vs 공유 장단점

공유의 이점
1. 이력 상품과 후보가 같은 공간 → "최근 본 것과 비슷한 후보"를 내적만으로 표현
2. 상품 표현에 학습 신호 집중 — 정답(드묾) + 타 유저 이력 등장(잦음)이 같은 파라미터로 → 롱테일 표현에 유리(추정)
3. 시퀀스에 콘텐츠 정보(가격·상품명 차이) 반영(B·C안)

공유의 비용·리스크
1. **비대칭 관계 손실 → 재구매·유사상품 쏠림**(일반론, 미검증)
   - u = Transformer(v_A, v_B…), score = u·v_X → X가 이력 상품 A면 v_A가 u의 재료라 u를 이력 평균 근처에만 둬도 점수가 오르는 지름길
   - 분리 구조는 h_A ≠ v_A라 이 지름길이 없고, 보완 관계(라면→김치)를 표현할 자유도가 있음
   - 장보기는 정답의 상당수가 재구매 → 지름길이 보상받아 보완관계 학습 전에 수렴 가능
   - 공유 → 유사도 편향 → 가장 유사한 건 자기 자신 → 재구매
   - 완화책: 기본 표현은 공유하되 시퀀스 쪽에 별도 투영 head
   - 참고: 우리 TT는 현재 재구매 recall이 collab보다 낮음(Repeat@K 37% vs 49.2%, Exp12 진단) → 실제 우려의 핵심은 "신규 발견·탐색성 감소"
2. **운영: 가중치 버전 불일치는 아님**(두 타워 항상 동시 재학습). 실제 비용은 **유저 인퍼런스 입력 의존 확대** — 지금 일일 유저 인퍼런스·증분 시퀀스 캐시는 SID만 필요, 공유 시 이력 상품의 GTE·카테고리·가격 필요 → 데이터 의존·연산량 증가

## 5. 결론 / 다음

- 우리 TT는 YouTube DNN 계열이라 shared embedding을 고려하지 않음. 해당 실험 이력 없음(Exp0~13)
- 시도한다면 B안 → 효과 시 C-1. 성공 기준은 구매 recall만이 아니라 **전체 recall + 신규 구매 recall + Novelty**(재구매 recall만 오른 결과를 개선으로 읽지 않기)
- 미해결: SDM 원문 tying 여부, S&D Item Encoder 입력(ID/콘텐츠) — 김영·염은지님 확인 가능
