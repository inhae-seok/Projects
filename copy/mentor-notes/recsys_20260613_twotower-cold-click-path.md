# Two-Tower cold 유저 클릭 시퀀스 누락 (설계-구현 불일치 버그)

> 작성: 2026-06-13 / 모델: Two-Tower Exp 12-b / 레포: kurly-dsd-personalized-recommendation-model-hub
> 정리본: [Two-Tower 학습 기법 — user tower 설계 · in-batch softmax/Log-Q · negative · gated fusion · two-stage](../docs/concepts/recsys_20261207_two-tower-training.md)

## 핵심 사실

Two-Tower UserTower의 gated fusion은 4경로 하드 마스킹(`user_tower.py` L301-308):

```python
both = has_buy * has_clk
seq_out = ( both * (g*buy_cls + (1-g)*clk_cls)   # ① 둘 다 → gated (g 개입)
          + has_buy*(1-has_clk) * buy_cls         # ② buy만 (gate 미개입)
          + (1-has_buy)*has_clk * clk_cls )       # ③ clk만 (gate 미개입)
          # ④ 둘 다 없음 → seq_out=0, profile branch만
```

- gate `g`(입력에 seq_len 포함)는 **① both 경로에만** 곱해짐.
- **cold 유저는 `has_buy=0 AND has_clk=0` → ④ profile-only 경로.** 클릭 채널을 전혀 못 봄.

## 왜 cold가 클릭을 못 보는가 (코드 근거)

| 위치 | 코드 | 결과 |
|------|------|------|
| `preprocess.py:453` | `df_events[isin(sampled_warm)]` | buy 시퀀스 warm만 (cold 무구매 → 정상) |
| `preprocess.py:521` | `df_click_events[isin(sampled_warm)]` | **클릭도 warm만 → cold 클릭 누락 (버그)** |
| `feature_builder.py` build_user_records | cold = buy/clk 모두 `[]` | cold 빈 시퀀스 확정 |

buy는 cold가 90일 무구매라 빈 게 자연스럽지만, **클릭은 cold도 BQ에 데이터가 존재**(평가 노트북 기준 cold의 ~80%가 클릭 보유)하는데 `sampled_warm` 필터로 버려진다. buy 로직을 복붙하며 필터를 안 바꾼 copy-paste 버그.

## 설계 의도와 정면 충돌 → 버그 확정

exp12 설계 문서(`20260611_twotower-exp12-dual-sequence.md`)는 cold 클릭 사용을 핵심 목적으로 명시:
- L37 "cold(has_buy=0): g→0 (클릭만으로 user emb 생성)"
- L82 "cold의 user 입력에 클릭 시퀀스가 생겨 emb가 의미를 가진다"
- L103 "cold + 클릭보유 = 핵심 개선 타깃, 본 설계의 ROI"

→ 설계가 cold 클릭 사용을 의도했으나 구현에서 누락. **의도된 설계가 아니라 버그.**

## 평가 오염

exp12 평가의 "클릭보유 cold R@5 +9.8%"는 모델이 클릭을 활용해서가 아니라(못 함), 평가 시점 BQ 클릭 유무로 cold를 분할한 통계 노이즈. 재실행 시 −1.8%로 뒤집힘 → "dual-sequence가 cold에 작동한다"는 exp12 결론은 환상이었음.

**교훈**: 세그먼트 분할 지표(클릭보유/미보유)가 "모델이 그 신호를 입력으로 받는다"를 보장하지 않는다. 입력 파이프라인을 코드로 확인해야 평가 해석이 유효하다.

## 수정 방향

- `preprocess.py:521` `sampled_warm` → `sampled_warm | sampled_cold` + `build_click_sequences`가 cold도 처리.
- **train Phase 2 동반 필수**(`max_cold_train_users>0`) — clk_transformer가 cold 분포를 학습해야 infer 시 OOD 회피.
- 리스크: ① df_click_events에 cold 추가 → 행 수 급증 → TLS timeout/OOM (배포 전 dev 행수 확인) / ② cold train 추가로 공유 파라미터 변동 → warm 비퇴행 모니터.
- 검증: cold HitRate@50 (cold 라벨 희소 → recall 대신) Go/No-Go.

관련: [[reference_feature_store_interaction_seq]] [[project_twotower_cold_definition]] [[feedback_event_source_change_memory]]
