---
date: 2026-10-07
tags:
  - mentor-note
  - recsys
topic: 'Two-Tower'
summary: 'Q&A — SID 선택 이유, in-batch negative 직관, Log-Q 오해 교정, gate 가중합 상쇄 위험'
---

# Two-Tower Q&A — 피처 설계 이유 · In-batch negative 직관 · Log-Q · gated fusion 가중합 위험

> 질의: 2026-10-06~07
> 맥락: [`03-two-tower.md`](../context/recommendation/universal-embedding/03-two-tower.md)(범용 임베딩 소개 문서)를 읽으며 Item/User Tower 설계 이유, Loss, dual-sequence gate를 질의응답으로 정리
> 코드 기준: `origin/main` — `src/projects/twotower/scripts/{item_tower,user_tower,loss,feature_builder,trainer}.py`, `airflow/train.py`, `configs/config.yaml`
> 선행 노트: [`recsys_20260703_twotower-training-fusion.md`](recsys_20260703_twotower-training-fusion.md)(In-batch·Log-Q·gate 개념 정의) · [`recsys_20260612_gate-fusion-twostage.md`](recsys_20260612_gate-fusion-twostage.md) · [`recsys_20260429_twotower-user-tower.md`](recsys_20260429_twotower-user-tower.md)
> 표기: **[기록]** 문서·주석 근거 / **[실측]** 코드 직접 확인 / **[추론]** 근거 미확인

---

## 1. 행동 시퀀스에 GTE 대신 SID를 쓴 이유

- **[기록]** 설계 문서·커밋 어디에도 이유가 적혀 있지 않다. 4/13 아키텍처 플랜부터 "신규 SID 기반 행동 시퀀스"로 정해졌고, 협업 임베딩 모델 v1의 SID 시퀀스(T5 인코딩) 구조를 승계한 것으로 보인다.
- **[추론] 크기**: GTE 시퀀스면 유저당 70건 × 3072 × 4B ≈ 0.86MB, 배치 256이면 입력만 ≈220MB. preprocess 저장 비용도 크다. SID는 이벤트당 정수 4개.
- **[추론] 일반화**: 비슷한 상품이 같은 코드를 공유 → "이 계열을 산 유저" 패턴이 다른 상품으로 전이. content_no ID 임베딩(19만, 희소·신상품 불가)을 압축한 효과.
- **정정한 주장**: "GTE는 고정 벡터라 projection이 필요하다"는 SID 선택의 근거가 못 된다. projection은 Linear 1층이고 Item Tower도 `text_proj`로 그렇게 쓴다. 실제 차이는 "3072차원 전체를 하나의 선형 변환으로 바꾸느냐(projection) vs 코드마다 독립 벡터(SID)"이며, 어느 쪽이 나은지 비교 실험은 없다.
- **[실측]** `user_tower.py` 주석은 SID 임베딩을 "item tower와 정렬 유지"하려고 공유한다고 쓰지만, **두 타워의 SID 임베딩은 별개 파라미터**다(User 128-dim / Item 8-dim). 공유는 구매·클릭 채널 사이에서만 이뤄지고, 타워 간 정렬은 loss로만 맞춰진다.

## 2. 가격을 분위수 버킷 → 임베딩한 이유

- 수치를 그대로 넣는 것도 가능하다(`log1p(price)` → `Linear(1, 8)`). "못 넣어서"가 아니다.
- **[기록]** 아키텍처 플랜 119·135행: 콘텐츠 임베딩 모델 v1은 가격을 텍스트(`"19900"`)로 넣어 수치 관계를 학습할 수 없었다 → `log transform + bucketization`. 버킷을 고른 이유는 적혀 있지 않다.
- **[추론] 핵심 이점은 비선형성**: Linear는 "비쌀수록 단조 증감"만 표현하기 쉽다. 버킷별 벡터는 "중간 가격대 선호" 같은 임의의 모양을 학습한다. 이상치에도 강하다.
- **치우침은 분위수 버킷 자체가 해결**한다: 각 버킷에 같은 개수가 들어가도록 경계를 자르므로 분포 모양과 무관하다.
- **[실측]** `feature_builder.py`에 `log_transform=True`가 걸려 있지만, 분위수 버킷은 단조 변환에 불변이다. 경계와 값 양쪽에 log를 적용하면 배정 결과는 같다. → `log1p`는 버킷 결과에 사실상 영향이 없다(무해).

## 3. In-batch softmax — negative는 어디서 오나

```
        아이템1  아이템2  ...  아이템256
유저1  [ 정답 ]   neg     ...    neg      ← 256지선다 1문제
유저2    neg    [ 정답 ]  ...    neg
...
```
- 배치 = (유저, 미래 구매 아이템) 쌍 256개. 유저 1의 정답이 아이템 1이면 **아이템 2~256의 255개가 negative**. 배치당 256문제를 동시에 푼다.
- negative를 따로 뽑지 않고 **다른 유저의 정답을 빌려 쓴다.** 유저 1이 아이템 2를 싫어하는지는 확인하지 않는다(가정).
- **메타와 negative 선정은 별개다.** 메타(GTE·카테고리·가격·SID)는 Item Tower가 벡터를 만드는 **입력**. 어떤 아이템이 배치에 들어오느냐는 **학습 쌍 = 구매 기록**이 정한다.
- **그래서 negative 분포 = 정답 분포 = 구매 빈도 분포.** 1만 명이 산 우유는 배치 하나에 평균 ~2.6번(256 × 1%) 들어와 255명에게 negative가 된다. 10명이 산 희귀템은 거의 안 들어온다. 설계 의도가 아니라 배치 구성 방식의 부작용이다.
- **[실측]** 같은 배치에 같은 아이템이 두 번 정답으로 나오면 false negative가 생기지만, 이를 막는 마스킹이 없다(`loss.py`, `labels = arange(B)`). 영향 크기는 측정하지 않았다.

| 방식 | negative 분포 | 특징 |
|---|---|---|
| In-batch (현재) | 구매 빈도 비례 | 공짜. 인기 편향 → Log-Q 필요 |
| 균등 무작위 | 전체 상품 균등 | 편향 없지만 쉬운 negative 위주라 정보 적음. 추가 비용 |
| Mixed Negative Sampling | 혼합 | Google 절충안. 미구현 |

## 4. L2 정규화와 temperature

- **L2 정규화 = 벡터 길이를 1로 맞추는 것.** `[3, 4]` → 길이 5 → `[0.6, 0.8]`. 코드: `F.normalize(out, p=2, dim=-1)`.
- 효과 ① 방향만 비교 → 내적 = 코사인 유사도(-1~1). ② 인기 아이템 벡터를 길게 늘려 모든 유저와 내적을 키우는 꼼수를 차단.
- 범위가 좁으므로 **temperature 0.07로 나눠 약 [-14, 14]로 넓힌다** → softmax가 날카로워져 gradient가 커진다.
- loss 기준선: 랜덤 = log(256) ≈ 5.545. 9/15 재학습 `best_val_loss` 4.95077.

## 5. Log-Q correction — "희귀 상품 우대"가 아니다

`q_j` = 학습 쌍에서 아이템 j가 정답으로 나온 횟수 / 전체 쌍 수 (`train.py:79`). `logit -= log(q_j)`.

| | 인기 P (q=1%) | 희귀 R (q=0.01%) |
|---|---|---|
| negative로 등장하는 빈도 | 매우 자주 | 드물게 |
| 보정 없이 받는 누적 압력 | **과도** → 점수가 실제보다 낮아짐 | 적음 |
| `−log q` 가산 | +4.6 | +9.2 |
| 1회당 누르는 세기 | 약하게 | 세게 |
| 누적 압력 | **균형** | **균형** |

- 핵심은 **"등장 빈도 × 1회당 세기"의 균형**. 결과적으로 모든 아이템을 공평하게 뽑았을 때와 비슷한 압력이 걸린다(Yi et al., 2019: 전체 softmax의 unbiased 근사).
- "희귀 상품을 맞히면 loss가 더 줄어든다"는 기계적으로는 맞다(가산점 덕에 loss가 낮게 시작). 하지만 그 결과 모델은 R의 원래 점수를 굳이 높이지 않아도 되므로, **희귀 우대가 아니라 인기 상품이 부당하게 깎이는 걸 되돌리는 장치**다.
- 가산점은 **학습 때만**. 서빙은 보정 없는 내적.
- 0703 노트의 "인기 아이템은 로짓이 많이 깎임"은 **상대적으로** 맞는 표현이다. `log q`가 음수라 절대값으로는 모든 로짓이 올라가고, 인기 상품이 덜 올라간다.
- **[실측]** 학습 loss는 `label_weight`(구매 1.0 / 장바구니 0.5) 가중 평균, validation loss는 비가중(`trainer.py:268`) → train/val loss가 엄밀히 같은 척도가 아니다.

## 6. dual-sequence · gated fusion 메커니즘

### 채널 구성 [실측 · config.yaml]
| | 구매 채널 | 클릭 채널 |
|---|---|---|
| 이벤트 | 구매 + 장바구니 | `view_product_detail` |
| 기간 / 길이 | 90일 / 최근 70건 | 14일 / 최근 30건 |
| 행동 타입 임베딩 | 있음 | 없음 |
| label 사용 | 구매 1.0 · 장바구니 0.5 | **입력 전용**(recall 하한 보호, 문서 기록) |

- 공유: SID 임베딩 / 분리: Transformer·CLS (클릭이 구매 CLS attention을 점유하지 못하게 — Exp 10 희석의 재발 방지)
- CLS 토큰 = 시퀀스 앞의 "요약 칸". `out[:, 0]`이 시퀀스 요약.

### gate는 "차원을 나눠 갖기"가 아니라 "모든 차원의 가중 평균"
```
buy_cls = [1.0, 0.5, -0.2, ...], clk_cls = [0.0, 1.0, 0.8, ...], g = 0.8
seq_out = 0.8×buy + 0.2×clk = [0.8, 0.6, 0.0, ...]   # 128차원 전부에 같은 비율
```
- g = 0.8은 "128차원 중 80%를 buy에서"가 **아니다.** 두 물감을 8:2로 섞는 것.
- 256(+4)차원 concat은 **gate 입력에만** 쓰인다. 출력은 섞인 128차원.
- **비중은 길이 규칙이 아니라 학습된 MLP가 정한다.** 입력 260차원 중 길이는 2개. 나머지 256개는 두 요약 벡터 자체라 시퀀스 "내용"도 g에 영향을 준다. g에는 정답 라벨이 없고 추천 loss로 end-to-end 학습된다.

### 4갈래 라우팅 [실측 · user_tower.py forward]
| 상태 | seq_out |
|---|---|
| 구매 O · 클릭 O | `g·buy + (1−g)·clk` |
| 구매 O · 클릭 X | `buy_cls` |
| 구매 X · 클릭 O (cold) | `clk_cls` |
| 둘 다 X | 0 → Profile만 |

- 단일 채널에 gate를 걸면 bias +2.0(σ≈0.88) 때문에 cold의 클릭이 `0.12×clk`로 깎인다 → 그래서 둘 다 있을 때만 gate.

### 미검증
- 길이 입력(Exp 12-b) 효과 미입증 — 구매가 짧은 구간 개선폭이 오히려 컸고, 단독 ablation이 없다.
- **g 분포 측정 기록 없음.** "warm g→1 / cold g→0"은 설계 의도이지 측정값이 아니다.
- 클릭 복원 혜택을 받는 cold는 전체 cold의 16.5%(42만, 6/13 측정). 평가셋 cold는 클릭 보유율 80% → 평가 개선폭이 실제로는 약 1/6로 희석.

## 7. 가중합의 방향 문제 — 상쇄 위험

- 방향이 반대인 두 벡터를 섞으면 상쇄된다(`[1,0]`과 `[-1,0]`을 0.5:0.5 → 0). 방향이 다르기만 해도 길이가 줄고, g≈0.5일수록 심하다. 좌표계가 다르면 섞는 것 자체가 무의미하다.
- **[추론] 이 모델에서 덜한 이유**: ① buy_cls·clk_cls는 고정 공간의 최종 임베딩이 아닌 중간값이고, gate·Fusion MLP와 end-to-end로 학습되어 "섞어도 쓸모 있는 형태"로 밀린다 ② 같은 SID 임베딩에서 출발 ③ 이후 Fusion MLP(비선형) + L2 정규화.
- **남는 위험(미측정)**

| 위험 | 확인 방법 |
|---|---|
| 상쇄 → seq_out 약화 | `cos(buy_cls, clk_cls)` 분포, `‖seq_out‖/‖buy_cls‖` |
| seq_out이 짧아져 Profile 쏠림 | 위 비율을 g 구간별로 |
| g가 스칼라 1개라 차원별 선택 불가 | 차원별 gate 비교 실험 |

운영 체크포인트에 배치 몇 개만 통과시키면 저렴하게 확인 가능.

## 8. concat + projection, 그리고 처음 설계한다면

- **concat + projection은 "구매가 비었을 때만 클릭"이 아니다.** 두 채널을 항상 나란히 넣는다: `[buy | clk | has_buy | has_clk]`(258) → MLP → 128. 빈 채널은 0 마스킹 + 플래그로 "정보 없음"을 구분.

| | gated sum (현재) | concat + projection |
|---|---|---|
| 섞는 방식 | 같은 자리 차원끼리 더함 | 층이 어떤 값을 얼마나 쓸지 학습 |
| 비중 | 유저당 스칼라 1개 | 출력 차원마다 다른 조합 |
| 상쇄 | 있음 | **없음** |
| 좌표계 정렬 | 필요 | 불필요 |

- **[기록]** 당시 concat 기각 사유: "cold에서 빈 clk가 noise로 유입". **[추론]** 지금은 `clk_cls *= has_clk` 마스킹 후 결합하므로 이 근거는 약해졌다.
- **실험 없이 처음 설계한다면 → concat + 2층 MLP 추천** [추론]
  - 상쇄가 구조적으로 없음 / 2층 MLP면 유저별 동적 비중까지 표현 / YouTube DNN(2016)도 행동 채널 벡터를 concat → MLP
  - 더 단순하게: `[buy, clk, profile]`(320)을 기존 Fusion MLP에 바로 넣으면 gate 모듈이 사라진다
  - 잃는 것과 보완: bias +2.0 안전장치 → **clk 입력 가중치 0 초기화**로 같은 효과 / g 해석성 → clk를 0으로 바꾸는 ablation으로 기여도 측정 / 파라미터 증가는 무시할 수준
- **교체는 별개 판단**: 현 gated sum은 Exp 12-c로 검증된 운영 구조. 교체 근거는 구조적 추론뿐 → 7절의 저비용 측정으로 상쇄가 실제 문제인지 먼저 보고, 그다음 결합부만 바꾼 ablation 후 결정.

## 9. 문서-코드 불일치 (03-two-tower.md, 2026-10-07 확인 → 같은 날 문서 수정 완료)

| 항목 | 문서 | 코드 |
|---|---|---|
| GTE 차원 | 3072 | 3072 — **문서가 맞음** (정정: 처음엔 `item_tower.py` 기본값 3840을 보고 "코드는 3840"이라 잘못 판단했다. 실행 시 `train.py`·`infer.py`가 `config.yaml`의 `gte_dim: 3072`를 명시 전달하고 `feature_builder.GTE_DIM=3072`. 3840은 콘텐츠 임베딩 모델 v1 5필드 시절 잔재로, `item_tower.py` 기본값·docstring과 `20260427_twotower-feature-design.md`에만 남아 있다) |
| `max_seq_len` | 50 → 70으로 수정 | **70** |
| `max_warm_train_users` | 100K / 300K | **1,500,000** |
| `max_cold_train_users` | None | **1,000,000** |
| dual-sequence · gate | 없음 | Exp 12-c 운영 중 |

## 10. Loss 공식 — 내적은 "구매확률"과 어떻게 연결되나 (2026-10-13 추가)

> 질의: "user·item 내적이 구매확률에 가깝도록 학습하는 것 같은데 공식에서 어떻게 연결되나" / "정답을 대각선에 두고 그 비율을 최대화하는 건가"

### 공식 [실측 · `loss.py`]

```
z_ij = ⟨u_i, v_j⟩ / τ  −  log q_j            τ = 0.07, q_j = 아이템 j의 학습 쌍 내 빈도
ℓ_i  = −log( exp(z_ii) / Σ_j exp(z_ij) )      행 단위 softmax CE, labels = arange(B)
L    = Σ_i w_i ℓ_i / Σ_i w_i                  w = 구매 1.0 / 장바구니 0.5
```

- **대각선 = 정답, 나머지 = negative** — 맞다. 배치 B×B 로짓 행렬에서 행 i의 정답 열이 i라서 `labels = arange(B)` 한 줄로 끝난다. 학습은 행마다 `exp(z_ii) / Σ_j exp(z_ij)`를 키운다
- **행 방향만** 계산한다(유저→아이템). 열 방향(아이템→유저) 대칭 loss는 없다

### gradient — 무엇을 밀고 당기나

| 로짓 | ∂ℓ_i/∂z | 의미 |
|---|---|---|
| 정답 z_ii | p_ii − 1 (음수) | 정답 내적을 키운다. 이미 확신(p≈1)하면 거의 0 |
| negative z_ij | p_ij (양수) | negative 내적을 줄인다. **헷갈리는(p 큰) negative일수록 강하게** |

→ hard negative를 따로 고르지 않아도 softmax가 자동으로 가중한다(0703 노트 §3과 연결).

### 확률과의 관계 [이론 · 미실측]

- softmax 출력 `p_ij`는 "**이 배치 후보 중** 정답이 j일 확률"이다. Log-Q로 샘플링 편향을 보정하면 전체 카탈로그 softmax의 근사가 되어, 수렴 시 대략 `s(u,v)/τ ≈ log P(v|u) + c(u)`
- 즉 내적은 **한 유저 안에서 아이템 간 상대 순위**를 담는 로그 확률이다. `c(u)`가 유저마다 달라서
  - 같은 유저 내 순위 비교 ✅
  - 서로 다른 유저 간 점수 비교 ❌, "구매확률 30%" 같은 **보정된 절대 확률 ❌**
- 절대 확률이 필요하면(예: 발송 임계값) 별도 calibration(Platt·isotonic) 또는 랭커 출력을 써야 한다

### 주의 [실측]

- 같은 아이템이 한 배치에 두 번 정답으로 오면 다른 행에서는 negative로 취급된다(false negative). 마스킹 없음 — §3과 동일 이슈

## 연결
- 개념 정의: [`recsys_20260703_twotower-training-fusion.md`](recsys_20260703_twotower-training-fusion.md) (In-batch·Log-Q·gate·HNM)
- gate 입력 강화 논의: [`recsys_20260612_gate-fusion-twostage.md`](recsys_20260612_gate-fusion-twostage.md)
- cold 클릭 누락 버그: [`recsys_20260613_twotower-cold-click-path.md`](recsys_20260613_twotower-cold-click-path.md)
- 실험 원문: `<internal-doc>`, `20260615_twotower-offline-eval-exp12-c.md`
- 후속: HNM(Exp 8)·two-stage(Exp 2·9-A) Q&A → [`recsys_20261007_twotower-hnm-twostage-qa.md`](recsys_20261007_twotower-hnm-twostage-qa.md)
