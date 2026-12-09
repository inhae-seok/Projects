# 멀티 캠페인 랭킹 모델의 설계 함정 — 라벨 레벨 / prior 편향 / calibration

> 작성: 2026-06-09 · 맥락: camp_ranker(유저×4종 캠페인 클릭 확률 예측, 단일 LightGBM binary)
> 관련: recsys_20260608_lift-vs-auc-ranking-eval.md (lift vs AUC)
> 정리본: [랭킹·타겟팅 모델의 편향과 Calibration](../docs/concepts/recsys_20261207_ranking-bias-calibration.md)

## 공통 뿌리: 라벨이 "캠페인 레벨 클릭"

camp_ranker의 `click_yn`은 **푸시(캠페인) open** 여부지 아이템 클릭이 아니다
(`braze_currents_open`). 학습 단위는 `(cust_no, delivery_date, campaign_label)` 1행, 아이템 1개.
아래 3가지 설계 이슈가 전부 이 "라벨=캠페인 레벨"에서 파생된다.

---

## 1. 캠페인별 후보 아이템이 복수가 되면 — 이슈 발생

라벨이 캠페인 레벨이라, 아이템이 복수가 되면 같은 `(유저,캠페인)`의 **동일 라벨이 여러 아이템 행에 복제**된다. 피처도 대부분 유저·캠페인 종속(아이템 종속은 `item_pool_size` 정도)이라 거의 동일 행 중복.

- **학습 가중 왜곡**: 후보 많은 유저가 과대 가중
- **rank 계산 붕괴**: `groupby("cust_no").rank()`가 캠페인 단위 전제 → 한 캠페인 여러 행이면 유저 내 4종 랭킹 의미 깨짐
- **평가 불일치**: `load_eval_data`가 `(date, cust_no, campaign_label)` 단위 dedup → 학습/평가 단위 어긋남

→ 아이템 단위로 가려면 **아이템 레벨 라벨**(어떤 아이템 클릭)이 필요한데 푸시 클릭엔 없음. 현재 설계는 아이템 1개(top1) 전제가 맞고, 복수는 별도 설계(아이템 모델 또는 2단) 필요.

## 2. 후보 아이템의 랭킹/스코어를 input으로 — 우려 4가지

후보 스코어는 업스트림 추천(`crmitemrec4_costsaving.total_rank`, `crmrec_userprd_union.retail_dc_rate` 등)에서 옴.

1. **캠페인 간 스케일·의미 불일치**: costsaving=total_rank, regular=retail_dc_rate, newitems=rnk — 정의·스케일 제각각. 한 컬럼에 넣으면 비교 불가
2. **약한 신호**: 라벨이 캠페인 클릭(아이템 무관)이라 아이템 랭킹은 "구매"엔 신호여도 "클릭"엔 약함
3. **외부 의존성·드리프트**: 업스트림 스코어 정의 변경 시 피처 분포 흔들림
4. **누수 위험**: 후보 스코어가 발송 이후 정보 포함 시 PIT 위반

→ 클릭 모델엔 실익 작고 리스크 큼. 구매 정렬로 갈 때만(캠페인별 percentile 정규화 전제) 의미.

## 3. 여러 캠페인 한 모델 랭킹 — prior 편향 (핵심)

### 문제
```
predict_proba(u, c) ≈ f( prior_c , user_signal_{u,c} )
                         캠페인 인기도   개인 취향
```
`is_unbalance`는 전역 pos weight라 **캠페인별 prior를 보정 안 함** → score에 캠페인 인기도가 섞임.
유저 내 4종 비교 시 **인기 캠페인(event, base 1.7%)이 구조적으로 우세** → 개인화가 prior에 묻힘.

### 데이터로 확인된 증상
- `top1_share` event 51.8% 쏠림, feature importance `total_camp_ctr_90d`(캠페인 인기도) gain 압도
- **유저 내 캠페인 순위(hit@1)는 baseline과 비슷**(prior 지배) vs **캠페인 내 유저 순위(lift 5배)는 강함**(prior가 캠페인 내 상수라 무영향)

### ranking이면 calibration 자체는 덜 중요
AUC·lift는 순위만 보므로 절대 확률 안 맞아도 무관. 진짜 문제는 **캠페인 간 score 비교 시 prior 편향**.

### 해결 (방안3 모델분리는 불가 — 유저 내 비교하려면 단일 모델 필수)

두 방안의 변환은 모두 **캠페인 내 단조** → 캠페인 내 lift 보존, 캠페인 간 비교만 재조정.

**방안1: 캠페인 내 정규화** (모델 그대로, infer 후처리)
- 1a z-score: `(score - μ_c) / σ_c`
- 1b **lift 변환**: `score / base_ctr_c` — "평균 대비 몇 배", 우리 lift 개념과 동일 (추천)
- 1c percentile: 캠페인 내 분위수 (robust하나 간격 손실)
- 장점: 재학습 불필요, 간단 / 단점: prior가 additive·multiplicative라는 단순 가정

**방안2: 캠페인별 calibration** (raw score → 실제 확률)
- Platt: `sigmoid(a_c·logit(s)+b_c)`, 2-param 피팅 → 소수 캠페인도 안정
- Isotonic: 캠페인별 단조 매핑, 유연하나 데이터 많이 필요(과적합 주의)
- val로 캠페인별 calibrator 피팅 → 저장 → infer 적용
- 장점: 원칙적, **절대 확률 필요 시(임계값 발송·기대 클릭수)** 유효 / 단점: 학습·서빙 복잡도↑

| 기준 | 방안1 정규화 | 방안2 calibration |
|------|------------|------------------|
| 목적 | 캠페인 간 순위 비교 | 절대 확률 보정 |
| 복잡도 | 낮음(후처리) | 중(calibrator) |
| 절대확률 | ✗ | ✓ |
| 추천 | **랭킹 목적이면 1b부터** | 확률 활용 시 |

### 공통 주의
- **train/eval/infer 일관 적용** — hit@1(유저 내) 평가도 정규화 score로 재계산. lift(캠페인 내)는 영향 없음
- **PIT** — μ/σ/base/calibrator는 학습 기간 데이터로만
- **효과 검증 필수** — prior 제거가 hit@1 개선하는지 ablation. 개인화 신호가 prior보다 약하면 정규화가 노이즈만 키울 수 있음
- **선결 질문** — "유저 내 캠페인 선택"이 실제 운영 결정인지. MAB가 캠페인 정하고 모델은 캠페인 내 타겟팅만 하면 이 보정 자체가 불필요
