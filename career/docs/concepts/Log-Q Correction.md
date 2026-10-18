---
tags:
  - concept
  - recsys
status: draft
---

# Log-Q Correction

> **한 줄** — In-batch negative가 인기도에 비례해 뽑히는 편향을, 로짓에서 `log q`를 빼서 되돌리는 보정.
> 출처: Yi et al., 2019 — *Sampling-Bias-Corrected Neural Modeling for Large Corpus Item Recommendations* (Google Two-Tower)

```
z(u, j) = s(u, j) / τ  −  log q(j)
```

- `s(u,j)` — 유저·아이템 임베딩의 내적 (L2 정규화 후이므로 코사인 유사도)
- `τ` — temperature (0.07). 코사인 범위 [-1,1]을 약 [-14,14]로 넓혀 gradient를 키움
- `q(j)` — 아이템 j가 **학습 쌍에서 정답으로 등장한 비율** (등장 횟수 / 전체 쌍 수)

---

## 왜 필요한가

In-batch softmax는 negative를 따로 뽑지 않고 **같은 배치 안 다른 유저의 정답 아이템을 빌려 씁니다.** 배치 256이면 유저 1명당 255개 negative가 공짜로 생깁니다.

그 대가가 **negative 분포 = 정답 분포 = 구매 빈도 분포**라는 점입니다. 설계 의도가 아니라 배치 구성 방식의 부작용입니다.

> 1만 명이 산 우유는 배치 하나에 평균 ~2.6번(256 × 1%) 들어와 255명에게 negative가 됩니다. 10명이 산 희귀템은 거의 안 들어옵니다.

보정이 없으면 인기 아이템이 negative로 과다 추출되어 **누적 페널티가 과도하게 쌓이고**, 정답이 인기 아이템일 때조차 점수가 억눌립니다.

## 어떻게 동작하나 — "빈도 × 세기"의 균형

| | 인기 P (q=1%) | 희귀 R (q=0.01%) |
|---|---|---|
| negative로 등장하는 빈도 | 매우 자주 | 드물게 |
| 보정 없이 받는 누적 압력 | **과도** | 적음 |
| `−log q` 가산 | +4.6 | +9.2 |
| 1회당 누르는 세기 | 약하게 | 세게 |
| **누적 압력** | **균형** | **균형** |

자주 등장하는 아이템은 한 번에 약하게, 드물게 등장하는 아이템은 한 번에 세게 누릅니다. 곱이 맞춰지면서 **모든 아이템을 공평하게 뽑았을 때와 비슷한 압력**이 걸립니다 — 즉 전체 softmax의 unbiased 근사입니다.

## 흔한 오해 세 가지

**① "희귀 상품을 우대하는 보정이다"** → 아닙니다.
희귀 상품은 `−log q` 가산점이 커서 loss가 낮게 시작하는 건 기계적으로 맞습니다. 하지만 그래서 모델은 희귀 상품의 **원래 점수를 굳이 높이지 않아도 됩니다.** 희귀 우대가 아니라 **인기 상품이 부당하게 깎이던 걸 되돌리는** 장치입니다.

**② "인기 아이템의 로짓이 깎인다"** → 상대적으로만 맞습니다.
`q < 1`이므로 `log q`는 음수, `−log q`는 양수입니다. **절대값으로는 모든 로짓이 올라가고**, 인기 상품이 덜 올라갈 뿐입니다.

**③ "서빙에도 적용된다"** → 아닙니다. 가산점은 **학습 때만**. 서빙은 보정 없는 내적입니다.

## 인접 개념과의 경계

| 개념 | 무엇의 편향인가 | 어디서 보정 |
|---|---|---|
| **Log-Q correction** | **negative 샘플링** 빈도 | 학습 로짓 |
| [Position Bias / PAL](../mentor-notes/recsys_20260813_position-bias-pal.md) | **노출 위치**에 따른 클릭 | 학습 구조(곱셈 분해) |
| Popularity Lift@K | 평가 시 **인기 편향** | 평가 지표 |

셋 다 "관측된 데이터가 균등하지 않다"는 같은 문제의식이지만, **보정 지점이 다릅니다** — 각각 샘플링·노출·평가.

## 보정이 깨진 사례 — Exp 8 cross-batch negative

Log-Q는 **배치 안 negative에만** 적용됩니다. Exp 8은 FIFO 큐로 이전 배치 아이템을 negative에 추가했는데, **큐 항목에는 Log-Q가 적용되지 않았습니다**(`log_prob=0`).

결과: 배치의 정답 X는 `−log q` 가산점(+4.6)을 받고 큐의 X 복사본은 받지 않으므로 복사본 1개의 비중은 정답의 `e^−4.6 ≈ 1%`. 그러나 **82개면 합산 ≈ 0.8로 정답과 맞먹습니다.** in-batch에서 Log-Q로 상쇄했던 인기 편향이 **보정 없는 복사본 누적으로 되살아난** 셈입니다.

사후 분석의 "인기 상위 ~1000개가 큐에 상시 존재", "큐를 줄여도 해결 안 됨"이 이 계산과 일치합니다. recall@50 −6.1%로 기각.

→ **교훈: negative 집합을 늘릴 때 Log-Q를 함께 확장하지 않으면 보정이 무효화됩니다.** 대안은 큐에도 Log-Q 적용, 또는 큐 내 중복 제거.
상세: [`recsys_20261007_twotower-hnm-twostage-qa`](../mentor-notes/recsys_20261007_twotower-hnm-twostage-qa.md) §5

## 대안

| 방식 | negative 분포 | 특징 |
|---|---|---|
| In-batch + Log-Q (현재) | 구매 빈도 비례 → 보정 | 공짜. 추가 비용 없음 |
| 균등 무작위 샘플링 | 전체 상품 균등 | 편향 없지만 쉬운 negative 위주라 정보가 적음. 추가 비용 |
| Mixed Negative Sampling | 혼합 | Google 절충안. 미구현 |

---

## 참조 노트

- [`recsys_20260703_twotower-training-fusion`](../mentor-notes/recsys_20260703_twotower-training-fusion.md) §1 — 개념 정의, 수식, 출처
- [`recsys_20261007_twotower-negatives-gate-fusion-qa`](../mentor-notes/recsys_20261007_twotower-negatives-gate-fusion-qa.md) §3 negative가 어디서 오나 · §4 L2 정규화와 temperature · §5 오해 교정
- [`recsys_20260429_twotower-user-tower`](../mentor-notes/recsys_20260429_twotower-user-tower.md) §5 — 유사도 행렬 대각선이 정답인 구조
- [`recsys_20261007_twotower-hnm-twostage-qa`](../mentor-notes/recsys_20261007_twotower-hnm-twostage-qa.md) §5 — 큐 미적용으로 보정이 깨진 사례
- 📗 [`03-two-tower.md`](../context/recommendation/universal-embedding/03-two-tower.md) · [`01-architecture.md`](../context/recommendation/universal-embedding/01-architecture.md) — 운영 설정(temperature 0.07, 활성화 상태)

**코드 참조** — `q_j` 산출 `train.py:79` · 마스킹 없는 `labels = arange(B)` `loss.py` · 정규화 `F.normalize(out, p=2, dim=-1)`

## 이력서에서 이 개념을 쓰는 곳

[`00-참조맵.md`](../../portfolio/00-참조맵.md) §1 범용 임베딩 🏗 — "in-batch softmax + **인기 보정**으로 학습"이 이것입니다.

## 미해결

- **false negative 마스킹 없음** — 같은 배치에 같은 아이템이 두 번 정답으로 나오면 false negative가 생기지만 막는 코드가 없습니다(`labels = arange(B)`). **영향 크기 미측정.**
- train/val loss 척도 불일치 — 학습은 `label_weight`(구매 1.0 / 장바구니 0.5) 가중 평균, validation은 비가중(`trainer.py:268`)
