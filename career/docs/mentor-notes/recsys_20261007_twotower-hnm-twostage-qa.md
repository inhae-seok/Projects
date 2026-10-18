---
date: 2026-10-07
tags:
  - mentor-note
  - recsys
topic: 'Two-Tower'
summary: 'Q&A — Exp 8은 hard negative 선별이 아니었다(FIFO 큐의 실체), two-stage 상세'
---

# Two-Tower Q&A — Hard Negative Mining(Exp 8)의 실체와 FIFO 큐 · Two-stage 학습(Exp 2·9-A)

> 맥락: [`03-two-tower.md`](../context/recommendation/universal-embedding/03-two-tower.md)의 "Hard Negatives: ANN-based HN 실험 후 기각" 문장을 따라가다, Exp 8이 실제로는 hard negative 선별이 아니었음을 확인하고 정리
> 근거: `<internal-doc>`, `20260607_twotower-offline-eval-exp9-a.md` / Exp 8 구현 커밋 `feacb5e`(2026-06-04, `QueuedSoftmaxLoss`) — revert `1225769`(2026-06-05)로 현재 main에는 없음 / two-stage는 `origin/main` `airflow/train.py` `_train_two_stage()`
> 선행 노트: [`recsys_20260703_twotower-training-fusion.md`](recsys_20260703_twotower-training-fusion.md) §3 · [`recsys_20260612_gate-fusion-twostage.md`](recsys_20260612_gate-fusion-twostage.md) §4 · [`recsys_20261007_twotower-negatives-gate-fusion-qa.md`](recsys_20261007_twotower-negatives-gate-fusion-qa.md)
> 표기: **[기록]** 문서·커밋 / **[실측]** 코드 직접 확인 / **[추론]** 근거 미확인 / **[가정]** 설명용 수치

---

## 1. 결론 먼저

| 질문 | 답 |
|---|---|
| Exp 8은 Hard Negative Mining이었나? | **아니다.** 이전 배치 아이템을 negative에 추가한 **negative 풀 확장(Cross-Batch Negative Sampling)** 이다. 어려운 negative를 고르는 단계가 없었다 |
| 진짜 HNM(유저별로 헷갈리는 상품 선별)은 시도했나? | **미시도.** 열린 과제 |
| Exp 8 실패 원인 | 인기 상품 복사본이 큐에 보정 없이 수십 개씩 쌓여 **정답을 오답으로 가르침**(false negative). 그 잘못된 신호를 user tower만 떠안음 |
| Two-stage는? | 유저 축(warm 먼저 → cold 추가)은 **기각**. 막으려던 "cold가 warm을 희석"이 joint 학습에서도 일어나지 않았다. 채널 축(구매 먼저 → 클릭)은 미실험 |
| 공통 교훈 | 두 실험 모두 **문제가 실제로 있는지 확인하기 전에 해결책부터 적용**했다 |

## 2. 큐(queue)란

- 먼저 들어온 것이 먼저 나가는 줄(FIFO). 크기가 정해진 보관함에 최근 배치 아이템 벡터를 담고, 꽉 차면 가장 오래된 것부터 밀어낸다.
- 구현은 **원형 버퍼**: 데이터를 옮기지 않고 덮어쓸 위치(`queue_ptr`)만 시계바늘처럼 돌린다.
- 큐 1024칸 = 배치(256) 4스텝 분량, 8192칸 = 32스텝 분량.

```
스텝 4: [배치1][배치2][배치3][배치4]  ← 가득 참
스텝 5: [배치2][배치3][배치4][배치5]  ← 배치1 밀려남
```

## 3. Exp 8 구조 [실측 · feacb5e]

```python
all_items = torch.cat([item_emb, self.queue.clone().detach()], dim=0)   # (B+Q, D)
logits = user_emb @ all_items.T / temperature                          # (B, B+Q)
# Log-Q correction: 배치 항목(앞 B개)만 적용, queue 항목은 0
...
if self.training:
    self._enqueue(item_emb)        # loss 계산 후 이번 배치 아이템을 큐에 추가
```

- 큐에는 **아이템 벡터만** 저장한다(상품 ID 없음, 유저 벡터 없음). `detach()` 상태라 gradient가 흐르지 않는다.
- 설정: Exp 8 큐 8192·T=0.07 / Exp 8-b 큐 1024·T=0.10. 시작 시 큐는 무작위 벡터로 채워진다.

## 4. 어떻게 "어렵게" 만드나 — 간접 효과

**softmax는 헷갈리는 오답에 gradient를 몰아준다.**

```
정답 logit의 gradient = p₊ − 1
오답 logit의 gradient = p_j     ← 모델이 그 오답에 준 확률만큼 밀어냄
```

- 이미 점수가 낮은 쉬운 오답은 p_j≈0이라 거의 영향이 없고, 비슷한 오답일수록 많이 학습된다.
- 큐는 후보 풀을 키워 **헷갈리는 상품이 우연히 섞일 확률**을 높인다.
  [가정] 유저에게 헷갈리는 상품이 12만 중 100개면 → 255개: ≈18% / 1279개: ≈64% / 8447개: ≈99.9%
- 큐 아이템은 이전 배치 정답이라 **유저와 무관한 무작위 상품**이고 대부분 쉬운 오답이다. 즉 어려운 negative를 **넣은** 게 아니라 **들어올 기회를 늘린** 것.
- 학계 명칭: Cross-Batch Negative Sampling (Wang et al., SIGIR 2021).

## 5. 구조적 부작용 4가지

### ① 인기 상품 복사본 누적 — false negative의 실체
- 큐는 구매 순서대로 채워져 같은 상품이 여러 번 들어간다. 복사본 수는 구매 빈도에 비례한다. [가정] 우유 X가 학습 쌍의 1%면 큐 8192에 약 82개, 1024에 약 10개.
- 유저 u의 정답이 X인데 큐의 X 복사본이 오답으로 계산된다 → "가까워져라"와 "멀어져라"를 동시에 가르친다.
- **[실측] 큐에는 Log-Q 미적용**(log_prob=0). [추론·계산] 배치의 정답 X는 `−log q` 가산점(+4.6)을 받고 복사본은 받지 않으므로, 복사본 1개의 비중은 정답의 e^−4.6 ≈ 1%. 그러나 82개면 합산 ≈ 0.8로 정답과 맞먹는다(큐 1024면 ≈ 0.1). in-batch에서 Log-Q로 상쇄했던 인기 편향이 **보정 없는 복사본 누적**으로 되살아난 셈.
- [기록] 사후 분석: "인기 상위 ~1000개가 큐에 상시 존재", "큐를 줄여도 해결 안 됨" — 위 계산과 일치.

### ② staleness
- 큐 벡터는 최대 4~32스텝 전 item tower의 출력이고 갱신되지 않는다. [추론] lr 1e-4·짧은 지연이라 영향은 작았을 것.

### ③ gradient가 user tower로만
- `detach()` 때문에 큐 negative는 user tower만 움직이고 item tower는 건드리지 않는다. ①의 잘못된 신호를 user tower가 전부 떠안는다. [추론, 미검증] 상위 K 집중 하락(MRR −10.3%)과의 연관.

### ④ val_loss 비교 불가
- val에서도 기존 큐를 써서 loss를 계산한다(enqueue만 안 함) → 256+Q지선다 loss. temperature도 다르다(0.07 vs 0.10). 랜덤 기준선 5.55 vs 7.15.
- 사후 분석의 "val_loss가 더 높다(4.9329 > 4.9155)"는 비교 불가능한 값의 비교 → **기각 근거는 recall로 충분**.

## 6. Exp 8 결과 [기록 · 캐시 버그 수정 후 확정 수치, Exp 7 대비]

| 지표 | Exp 7 | Exp 8-b (큐 1024) | 변화 |
|---|---|---|---|
| warm recall@50 | 0.2098 | 0.1969 | **−6.1%** |
| warm recall@5 | 0.0748 | 0.0667 | −10.8% |
| MRR@50 | 0.2755 | 0.2470 | −10.3% |
| cold recall@50 | 0.1197 | 0.1083 | −9.5% |

- 첫 평가의 −26%는 infer 캐시 버그 오염. 순수 손상은 약 −6%.

## 7. 진짜 Hard Negative Mining — 직접 선별

| 방식 | 고르는 법 |
|---|---|
| ANN 기반 (ANCE 등) | 현재 모델로 유저의 Top-K를 검색 → 정답 제외 나머지를 negative로 |
| 배치 내 선별 | 배치에서 유저와 유사도가 가장 높은 몇 개에 큰 가중치 |
| 도메인 규칙 | 같은 소카테고리의 다른 상품, 노출됐는데 안 산 상품 |

- **직접 고를수록 false negative 위험이 커진다.** "가까운데 정답이 아닌 상품" = "좋아하지만 이번엔 안 샀을 뿐인 상품"일 수 있다.
- 실무에서는 최상위를 일부러 피한다. Facebook EBR(Huang et al., 2020): Top-K 중 101~500위를 hard negative로, 1~100위는 제외. 반복 구매가 많은 추천 도메인에서 특히 중요.

## 8. 재시도한다면 — 상품 ID 마스킹

**마스킹 = 해당 칸의 logit을 −∞로 바꿔 softmax 분모에서 제외.** exp(−∞)=0 → p_j=0 → gradient 0. 행(유저)마다 따로 적용.

```python
self.register_buffer("queue_ids", torch.full((queue_size,), -1, dtype=torch.long))   # 큐에 ID 추가 필요
same_item = pos_item_ids.unsqueeze(1) == self.queue_ids.unsqueeze(0)                  # (B, Q)
queue_logits = queue_logits.masked_fill(same_item, float("-inf"))
```

- 효과: 정답 상품의 복사본이 사라져 "가까워져라" 신호만 남는다. 인기 상품을 정답으로 가진 유저(다수)에게 효과가 가장 크다. 비용은 (B, Q) 비교 한 번.
- 남는 문제

| 문제 | 대책 |
|---|---|
| 좋아하지만 이번 정답은 아닌 상품(평소 사는 바나나) | 유저 구매 이력 마스킹(비용 큼) |
| 정답과 무관한 인기 상품의 반복 압력 | 큐에도 Log-Q, 또는 큐 내 중복 제거 |
| **배치 내 같은 상품 중복** | 같은 마스킹을 배치 부분에도 적용 |

- **[실측] 마지막 항목은 지금 운영 loss(`loss.py`)에도 해당**한다 — 배치 내 중복 마스킹 없음. TensorFlow Recommenders retrieval task의 `remove_accidental_hits`가 같은 기능.
- 저비용 선행 측정 후보: 학습 쌍으로 배치를 구성해 배치당 중복 정답 비율 계산(GPU 불필요). 높으면 큐 실험보다 **운영 모델에 배치 마스킹을 먼저** 넣는 편이 싸고 확실하다.

## 9. MoCo는 false negative를 어떻게 다뤘나

| 종류 | MoCo (이미지) | 우리 (상품) |
|---|---|---|
| **동일 대상 중복** | 사실상 없음 — 이미지마다 고유, epoch당 1회, 큐 65,536 / 데이터 128만 ≈ 5% | 인기 상품이 수십 번 상시 중복 |
| **의미적 충돌** (다른 강아지 / 비슷한 요거트) | 있었지만 감수 — 과제 정의(instance discrimination)상 정당한 오답이고, 1000클래스가 고르게 분포해 편향이 없음 | 인기 상품에 집중 |

- MoCo는 동일 대상 중복을 **장치로 해소한 게 아니라 데이터 구조상 생기지 않았다.** 상품 ID 마스킹은 MoCo가 공짜로 누리던 고유성을 인위적으로 만드는 장치.
- 의미적 충돌 후속 연구: Debiased Contrastive Learning(Chuang et al., 2020 — 오답 중 일부가 정답이라 가정해 loss 보정) / False Negative Cancellation(Huynh et al., 2022 — 너무 비슷한 오답 제거·정답 전환) / Supervised Contrastive(Khosla et al., 2020 — 같은 클래스 전부 정답).
- **momentum encoder는 false negative 대책이 아니라 staleness 대책**(큐 벡터를 만드는 인코더를 천천히 갱신, momentum 0.999).
- (논문 세부 수치는 기억 기반 — 인용 시 원문 대조)

## 10. Two-stage 학습

### 개념
```
Stage 1: warm만 20 epoch      → 구매 시퀀스 표현 확립
Stage 2: warm + cold 5 epoch (lr 매우 작게) → cold 흡수
```
동기: cold는 시퀀스가 비어 신호가 약하니, 처음부터 섞으면 warm 표현을 망칠 수 있다(희석).

### 결과 [기록 · Exp 9-A, stage2 lr 1e-6, Exp 7 대비]
| 구분 | 결과 |
|---|---|
| warm | 변화 없음 — recall@50 0.2098 → 0.2084 (−0.7%) |
| cold | **악화** — recall@5 −40.6%, NDCG@50 −16.7%, HitRate@50 −5.5% |

### 기각 이유 [기록]
1. lr 1e-6은 warm을 지켰지만 같은 이유로 cold(Profile 분기)도 못 배웠다
2. joint 학습도 warm을 잃지 않았다 → 막으려던 희석이 애초에 없었다
3. joint에서는 cold 쌍이 처음부터 Profile 분기를 형성 → cold 구조적 우위
4. 악화가 상위 K에 집중(첫 화면 품질 손상)

Exp 2(dev 1M)에서도 기각, Exp 9-A로 종결. 현재 `two_stage: false`.

### 코드 잔재 [실측]
- `train.py` `_train_two_stage()` 분기 유지. **9-B 변형**(Stage 2에서 cold 쌍만 + item tower freeze → user tower만 조정)이 `item_tower_freeze_stage2` 옵션으로 구현돼 있으나 실행 기록 없음.

### 나누는 축이 핵심 (`recsys_20260612_gate-fusion-twostage.md`)
| 축 | 방식 | 겨냥한 문제 |
|---|---|---|
| 유저 축 (Exp 2·9-A) | warm 먼저 → cold | cold의 warm 희석 → 실제로 없어 기각 |
| 채널 축 (미실험) | 구매 채널만 먼저 → `buy_transformer` 동결 → 클릭 채널 + gate만 학습 | 클릭의 구매 표현 오염(Exp 12 warm 희석) |

- 채널 축은 Exp 12-b가 gate 입력 강화로 warm을 회복하면서 실행되지 않았다. `origin/main`에 해당 코드 없음.
- freeze는 "클릭 제거"가 아니라 "구매 표현 보호" — 동결 후에도 `(1−g)·clk`로 클릭은 반영된다.

## 11. 문서 수정 대상 (2026-10-07 `03-two-tower.md` 반영 완료)

- [`03-two-tower.md`](../context/recommendation/universal-embedding/03-two-tower.md) §3.2 "Hard Negatives: ANN-based HN 실험 후 기각" → 두 번 틀림(ANN 아님, 선별 아님). 제안 문구:
  > Cross-batch negative(FIFO 큐로 이전 배치 아이템을 negative에 추가, Exp 8) — 인기 상품 중복으로 false negative 누적, recall@50 −6.1%로 기각. 유저별로 어려운 negative를 직접 선별하는 Hard Negative Mining은 미시도.
- 사후 분석의 "현재 코드 상태: `QueuedSoftmaxLoss` 보존"은 revert `1225769`로 사실과 다름.

## 연결
- In-batch·Log-Q·false negative 기초: [`recsys_20261007_twotower-negatives-gate-fusion-qa.md`](recsys_20261007_twotower-negatives-gate-fusion-qa.md) §3·§5
- 기존 HNM 요약: [`recsys_20260703_twotower-training-fusion.md`](recsys_20260703_twotower-training-fusion.md) §3
- 채널 축 two-stage 논의: [`recsys_20260612_gate-fusion-twostage.md`](recsys_20260612_gate-fusion-twostage.md) §4~5
