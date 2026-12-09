# Gate Fusion & Two-Stage 학습 — Two-Tower dual-sequence 맥락

> 작성일: 2026-06-12
> 맥락: Two-Tower exp12(클릭 dual-sequence) warm 희석 문제 해결 방향 논의
> 코드: `kurly-dsd-personalized-recommendation-model-hub/src/projects/twotower/scripts/user_tower.py`
> 정리본: [Two-Tower 학습 기법 — user tower 설계 · in-batch softmax/Log-Q · negative · gated fusion · two-stage](../docs/concepts/recsys_20261207_two-tower-training.md)

---

## 1. Gate Fusion 이란

### 왜 fusion이 필요한가
Two-Tower retrieval은 유저를 **벡터 하나**로 표현해 item 벡터와 내적한다. exp12는 유저를 두 시퀀스로 인코딩한다:
- 구매 시퀀스 → `buy_transformer` → `buy_cls` (128-dim)
- 클릭 시퀀스 → `clk_transformer` → `clk_cls` (128-dim)

벡터가 2개라 retrieval에 쓰려면 하나로 합쳐야 한다(=fusion).

### fusion 방법 비교
| 방법 | 수식 | 한계 |
|---|---|---|
| concat | `[buy; clk]` (256-dim) | 차원 2배, item tower도 맞춰야 |
| 단순 평균 | `(buy+clk)/2` | 모든 유저 50:50 고정 |
| **gate** | `g·buy + (1−g)·clk` | 비율 `g`(0~1 스칼라)를 유저별 동적 결정 |

gate의 의도: "이 유저는 구매가 중요한가 클릭이 중요한가"를 유저마다 학습. g=1이면 구매 100%, g=0이면 클릭 100%.

### 우리 구현 (`user_tower.py` L279-300)
```python
g = sigmoid(gate_mlp([buy_cls, clk_cls, has_buy, has_clk]))   # bias +2.0 → 시작 g≈0.88
# 단일 채널은 gate 미개입:
#   buy만(warm·무클릭) → buy_cls 그대로 (exp11 동일 경로)
#   clk만(cold·무구매) → clk_cls 그대로
#   both              → g·buy_cls + (1−g)·clk_cls   ← gate 작동
```
- `seq_mask`는 True=패딩. 빈 채널은 `has_buy`/`has_clk`(0/1)로 마스킹.
- bias +2.0 초기화로 buy 우세 출발(exp11 복제) — cold·단일채널이 억압되지 않게 단일채널은 gate를 안 거치게 설계.

---

## 2. warm 희석 = gate 입력이 거칠어서 g를 못 높이는 것

exp12 평가: warm 전 구간 -2~5% 손해. 진단 결과:
- **warm의 99.9%가 클릭 보유** → 거의 전부 both 경로 → gate가 항상 클릭을 섞음.
- gate가 보는 구매 신호는 `has_buy`(0/1)뿐 → **구매 1건 유저와 50건 유저를 똑같이 봄**. "구매 충분하니 클릭 닫아라(g↑)"를 학습할 입력이 없음.

### 핵심 구분: gate 출력 g는 AS-IS에서도 유저별로 다르다
"고정"인 것은 입력 정보의 **거칠기**(0/1 플래그)이지 g값 자체가 아니다. AS-IS는 "구매 있다/없다"만 구분, 강도(많다/적다)는 구분 못 함.

---

## 3. A안 — gate 입력 강화 (구매 강도 신호 추가)

### 구현: forward 내부에서 이미 들어오는 텐서로 계산 → 파이프라인 변경 0
```python
buy_len = (~seq_mask).sum(dim=1, keepdim=True).float()       # 구매 시퀀스 길이
clk_len = (~clk_seq_mask).sum(dim=1, keepdim=True).float()
buy_len_norm = log1p(buy_len)/log(max_seq_len+1)             # 0~1 정규화
clk_len_norm = log1p(clk_len)/log(max_seq_len+1)
recency = last_ord_dt_num.unsqueeze(-1)                       # 이미 forward 인자

gate_in = cat([buy_cls, clk_cls, has_buy, has_clk,
               buy_len_norm, clk_len_norm, recency])           # 258 → 261-dim
```
- `__init__`: `gate_mlp = MLPLayers([d_model*2+2, ...])` → `[d_model*2+5, ...]`
- 변경 파일 `user_tower.py` 한 곳. `datasets.py`/`trainer.py`는 `seq_mask`·`last_ord_dt_num` 이미 전달 → 무변경.
- 효과: gate가 "구매 길이 vs 클릭 길이 상대 풍부도"를 봐서 warm(구매>>클릭)에서 g↑(클릭 닫기) 학습 가능.

---

## 4. Two-stage — "어떤 축이냐"가 전부

### (A) 유저 축 two-stage (우리가 한 exp2/exp9-a) → warm 희석과 무관
```
stage1: warm만 학습 → stage2: warm+cold 함께 학습(lr=1e-6)
```
- 목적: cold pair가 warm 표현 손상시키지 않게 **유저** 기준 분리.
- 결과: warm 보존됐지만 cold 학습 실패(recall@5 -40%) → joint 대비 이득 없어 기각.
- warm 희석은 *한 유저 안 buy/clk 채널 fusion* 문제(채널 축)라 **직교**. 학습 순서 바꿔도 gate fusion 구조 그대로.

### (B) 채널 축 two-stage (buy freeze) → 직접 해결책
```
stage1: 구매 채널만으로 user+item tower 학습 (buy 표현 확립 = exp11 복제)
stage2: buy_transformer 동결 → clk_transformer + gate만 학습
```
- warm 보존: buy 표현이 stage1에서 굳고 stage2에서 안 바뀜. (Step 0에서 본 클릭 미보유 warm 382명 손해=joint 학습의 buy/item tower 오염까지 차단)
- recsys-architect의 "클릭 채널 학습 격리(stop-gradient)"와 같은 계열.

---

## 5. B안에서 click이 "전혀" 영향 안 주나? → 두 층위가 다름

최종 임베딩 경로: `seq_out = g·buy_cls + (1−g)·clk_cls` → fusion_mlp

| 구성요소 | buy freeze 시 | 효과 |
|---|---|---|
| buy 인코더(`transformer`, `cls_token`) | **동결** | buy_cls 벡터가 click 학습으로 변질 안 됨 (층위 1) |
| `clk_transformer` / `gate_mlp` / `fusion_mlp` | 학습됨 | **최종 임베딩에 `(1−g)·clk`는 여전히 반영** (층위 2) |

→ freeze는 "buy 표현 오염 차단"이지 "추천에서 click 제거"가 아니다. **buy 충분 유저도 click이 gate 통해 반영되고, 반영 정도는 조정 가능**:
1. A안 결합 — gate가 buy_len 보고 g 조절 (구매 풍부→클릭 적게, 0 아님)
2. gate floor/ceiling — `g = 0.3 + 0.7·sigmoid(...)`로 click 최소 기여 보장
3. residual — `seq_out = buy + α·(1−g)·clk`로 α 상한 통제

---

## 6. 실험 진행 원칙 (이번 케이스 교훈)

"A 결과 좋으면 어차피 A+B" 는 **미검증 전제**. A 단독 먼저 돌리는 게 맞다:
- A는 거의 공짜(3줄). A만으로 warm 회복하면 B 불필요.
- B는 A 강화판이 아니라 **cold 이득(exp12 유일 장점)을 위협하는 새 리스크** (exp9-a two-stage cold -40% 전례).
- 동시 변경 = 원인 분리 불가 → 문제 시 결국 A 단독 재실험 → 더 느려짐.

| A 단독 결과 | 다음 |
|---|---|
| warm 회복 + cold 유지 | exp13 확정, B 불필요 |
| warm 회복 + cold 손해 | gate floor 추가 (B 아님) |
| warm 회복 부족 | A+B 결합 |

→ **단일 변수 원칙은 "원인 분리" 가치 외에 "재실험 회피"로 시간도 아낀다.**

---

## 연결
- 실험 전략: `work-log/recommendation/output/20260506_twotower/20260612_twotower-offline-eval-exp12.md`
- 관련 노트: `recsys_20260429_twotower-user-tower.md` (UserTower 기본 구조), `recsys_20260512_offline_eval_metrics.md`
