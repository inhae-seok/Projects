---
date: 2026-07-03
tags:
  - mentor-note
  - recsys
topic: 'Two-Tower'
summary: 'In-batch Softmax + Log-Q / dual-sequence + gated fusion / HNM(Exp 8) 개념 정의'
---

# Two-Tower 학습·융합 기법 — In-batch Softmax + Log-Q / dual-sequence + gated fusion

> 맥락: [범용 임베딩] Two-Tower 모델 구축기 문서화 중 개념 정리
> 관련: `src/projects/twotower/scripts/loss.py`, `model.py`

---

## 1. In-batch Softmax + Log-Q Correction (base 학습 loss)

### 학습 목표
유저 u에게 정답 아이템 i⁺가 **다른 모든 아이템보다** 유사도가 높도록 임베딩 학습. 이상적 softmax:
```
정답 확률 = exp(s(u,i⁺)) / Σ_{전체 아이템 j} exp(s(u,j))     # s = user_emb·item_emb (내적)
```
문제: 전체 아이템 ~12만 개 → 매 스텝 분모에 12만 개 계산 불가.

### In-batch Softmax (Sampled Softmax)
전체 아이템 대신 **같은 배치(256) 안 다른 유저들의 정답 아이템**을 negative로 재사용.
- 배치 (u₁,i₁)…(u₂₅₆,i₂₅₆) → 유저 u₁의 정답 i₁, 나머지 255개가 자동 negative
- 분모 12만 → 256개로 축소
- **목적**: negative를 따로 샘플링/저장 없이 배치가 공짜로 제공 → 대규모 아이템에서도 효율적. 배치 크기 = negative 개수(255)

### Log-Q Correction
함정: in-batch negative는 **인기 아이템일수록 배치에 자주 등장** → negative로 과다 추출 → 모델이 인기 아이템 유사도를 과하게 낮춤(인기 편향). 정답이 인기 아이템일 때도 억눌림.

보정: 아이템 j의 배치 등장 확률 Q(j)(≈인기도)를 로짓에서 뺌.
```
z(u,j) = s(u,j)/τ - log Q(j)     # τ=0.07 (temperature)
```
- 인기 아이템(Q 큼) → log Q(j) 커서 로짓 많이 깎임 → "자주 등장한 만큼" 페널티 상쇄
- 편향된 in-batch 샘플링을 **진짜 전체 softmax에 가깝게(unbiased) 근사**

**한 줄**: In-batch Softmax로 배치 내 255개를 negative로 써서 효율적으로 학습, Log-Q로 인기 아이템 과다 페널티 편향 보정.
출처: Yi et al., 2019 (Google Two-Tower, "Sampling-Bias-Corrected Neural Modeling")

---

## 2. dual-sequence + gated fusion (Exp 12 계열)

### 배경 문제
클릭을 구매 시퀀스에 그냥 섞으면(Exp 10) 클릭이 구매 선호를 희석. 구매=강하고 희소, 클릭=약하고 노이즈 많음 → 한 시퀀스에 섞으면 Transformer가 클릭에 휩쓸림.

### dual-sequence (이중 시퀀스 채널)
구매·클릭 시퀀스를 **각각 별도 Transformer 채널**로 인코딩 → `e_buy`, `e_click` (안 섞이고 각자 특성 보존)

### gated fusion (게이트 융합) — 실제 구현 (`user_tower.py`)
단순 평균/concat이 아니라 **학습된 gate로 가중 융합**:
```
g = sigmoid(gate_mlp(gate_in))          # (B, 1) — 유저당 스칼라 하나, 0~1
e_user = g · buy_cls + (1-g) · clk_cls   # 두 채널 모두 있을 때만
```
- **g는 유저당 스칼라 1개**: buy_cls·clk_cls는 각 128-dim 벡터, g는 숫자 하나로 "구매 채널 비중"(0~1) 결정. `(B,1)` = 배치 유저 각자의 g가 하나씩
- **gate_mlp 입력**: `concat([buy_cls(128), clk_cls(128), has_buy(1), has_clk(1), buy_len(1), clk_len(1)])` = **260-dim** (6요소, 대부분 벡터)
- **gate_mlp = MLPLayers(다층 비선형)** — logistic regression과 형태는 같으나(입력→sigmoid 스칼라) 다층 확장
- **단일 채널은 gate 미개입**: cold(구매 없음)→clk_cls 그대로 / warm+무클릭→buy_cls 그대로 / 둘 다 있을 때만 gated
- **bias +2.0 초기화** → σ(2)≈0.88 → 학습 시작 시 구매 우세(exp11 동작 복제)에서 출발
- **g에 정답 라벨 없음** → 최종 추천 loss(구매 recall softmax)를 줄이는 방향으로 **end-to-end 학습**. "g=X가 정답"을 감독하지 않고, 추천이 잘 되게 하려다 gate가 스스로 비중을 학습 (gate/attention 계열의 핵심)

### gate 입력에 seq_len 추가 (Exp 12-b)
- `buy_len`/`clk_len = log1p(시퀀스 길이)`를 gate_mlp 입력에 추가 → gate가 "구매 풍부도"를 단서로 g 조절 → warm에서 클릭이 구매 신호를 희석하지 않게 차단
- log1p 압축(0~~4.3)으로 별도 정규화 없이 MLP가 스케일 흡수
- 단, g는 seq_len 단독이 아니라 **6요소를 종합**해 산출 (seq_len은 추가 단서 중 하나)

### cold 클릭 복원 (Exp 12-c)
cold는 구매가 없어 클릭이 유일 신호인데 버그로 누락 → 복원하자 cold 도약(R@50 +20%, NDCG@50 +40%).

**한 줄**: 클릭을 구매와 별도 채널로 인코딩(dual-sequence)하고 유저 상황에 따라 gate로 비중 조절(gated fusion)해, 구매 신호는 지키면서 클릭 이점(특히 cold)만 취함.
비유: 구매/클릭을 각자 다른 "귀"로 듣고, 상황 봐서 어느 귀를 더 믿을지 볼륨 조절.

---

## 3. Hard Negative Mining (Exp 8, 기각) — false negative와 논문 비교

### 개념: easy vs hard negative
- **easy**: 유저 취향과 무관한 아이템(육류 유저↔세제) — 이미 점수 낮아 **학습 신호 작음**
- **hard**: 정답과 헷갈릴 만큼 비슷하나 정답 아닌 것(A요거트↔B요거트) — 결정 경계 근처, 구분하도록 배우면 **정밀도↑**
- base(in-batch)는 배치 내 **랜덤 255개** → 대부분 easy, hard 비중 낮음("easy만"은 아님)
- **easy/hard를 명시 구분하지 않음**: In-batch softmax가 성질상 **유사도 높은(hard) negative에 자동으로 큰 gradient** 부여

### 구현: MoCo식 FIFO 큐 (직접 선별 아님)
- 이전 배치 item_emb를 큐(Q=8192)에 축적 → negative = in-batch(255) ∪ 큐(Q)
- **hard를 ANN으로 직접 고르는 게 아니라** 풀을 키워 hard 포함 확률↑, 강조는 softmax에 맡김
- MoCo(He et al., 2020) 큐를 **loss level로 단순화**(momentum encoder 없음)

### 실패 원인: false negative
- 인기 아이템(바나나)이 큐에 상주 → 취향 비슷한 다른 유저의 **실제 정답을 negative로 오인** → recall -6.1%
- 큐를 줄이면 false negative는 줄지만 hard 효과도 함께 사라져 **net benefit 없음** → 기각

### 논문에선 왜 덜 문제였나 (비교)
- **MoCo(이미지 self-sup)**: ① 인기 편향 없음(무작위 이미지가 같은 클래스일 확률 낮음) ② momentum encoder로 큐 임베딩 일관성 유지
- **ANCE(텍스트 dense retrieval, arxiv 2007.00808)**: hard를 ANN으로 명시 선별 + **정답(labeled positive) 제외**, 후속(RocketQA)은 **denoised hard negative**로 false negative 제거
- **우리 취약점 3가지**: ① MoCo 큐 단순화(momentum 생략) ② false-negative 필터(정답 제외·denoising) 없음 ③ **추천 특유의 극단적 인기 편향**(소수 인기 아이템이 다수 유저의 공통 정답)
- **교훈**: HNM 자체가 틀린 게 아니라 **추천용 false-negative 완화(정답 제외·인기 debiasing·denoising) 미적용**이 원인. (논문 세부는 인용 시 원문 대조 권장)

---

## 연결 개념
- 세 기법 모두 **retrieval 학습에서 "정답을 상위로, 노이즈는 억제"** 하는 장치 — In-batch/Log-Q·HNM은 negative 구성·편향, dual-seq/gate는 입력 신호 융합 차원
- graded label(Exp 11)·first-purchase boost(Exp 13)는 같은 loss에 **sample weight**를 얹은 변형: `L = Σ w·CE / Σ w`
- 후속 Q&A(negative=구매빈도 직관, Log-Q 균형 해석, gate 가중합 상쇄 위험, concat 대안): [`recsys_20261007_twotower-negatives-gate-fusion-qa.md`](recsys_20261007_twotower-negatives-gate-fusion-qa.md)
- HNM 실체(Exp 8 = cross-batch negative)·FIFO 큐 부작용·마스킹·MoCo 비교·two-stage 상세: [`recsys_20261007_twotower-hnm-twostage-qa.md`](recsys_20261007_twotower-hnm-twostage-qa.md)
