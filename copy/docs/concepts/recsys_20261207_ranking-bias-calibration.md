# 랭킹·타겟팅 모델의 편향과 Calibration

> 정리일: 2026-12-07
> 원재료: [Position Bias와 PAL](../../mentor-notes/recsys_20260813_position-bias-pal.md) · [멀티 캠페인 랭커 calibration](../../mentor-notes/recsys_20260609_multi-campaign-ranker-calibration.md) · [Retrieval 직접추천·content cold-start·calibration](../../mentor-notes/recsys_20260612_retrieval-coldstart-calibration.md)

## 한 줄 요약

로그로 학습한 점수에는 **"무엇이 좋은가" 외의 성분** — 노출 위치(position bias), 그룹 인기도(prior), 모델별 스케일 — 이 섞인다. 학습 단계에서 분리하거나(PAL·IPW), 추론 후 그룹 내 단조 변환(정규화·calibration)으로 걸러낸다. 단조 변환은 **그룹 내 순위를 바꾸지 않고** 그룹 간 비교·절대 임계값만 가능하게 한다.

## 개념

### 1. Position bias — 클릭 로그의 선택 편향

클릭 로그는 랜덤 샘플이 아니다. 유저는 우리가 정렬한 순서대로 봤다.

```
클릭 안 함 = ① 봤는데 별로여서 안 눌렀다   ← 진짜 관련도 신호
           + ② 아예 못 봤다(아래에 있어서) ← 위치 때문
```

②를 ①로 착각하면 피드백 루프가 생긴다: 현재 정렬이 A를 위에 둠 → A가 클릭을 받음 → 모델이 "A는 좋다" 학습 → A를 또 위에 둠.

| 증상 | 이유 |
|------|-----|
| 오프라인 NDCG는 오르는데 온라인 A/B는 flat | 모델이 기존 정렬 재현에 성공한 것 |
| 신상품이 상위로 못 올라옴 | 노출 없음 → 클릭 없음 → 노출 없음 |
| 인기 쏠림이 시간이 갈수록 심화 | 루프가 배치마다 증폭 |

→ 정렬 모델을 클릭으로 학습하면 position bias 보정은 **필수 설계 요소**다.

### 2. PAL — 클릭을 곱셈으로 분해

가정: 봤는지(examination)는 **위치에만**, 본 뒤 클릭할지(relevance)는 **상품에만** 의존한다.

```
P(클릭 | x, p) = P(봤다 | p) × P(클릭 | 봤다, x)
   bCTR        =  ProbSeen(p) ×    pCTR(x)
                 [위치 모듈]      [관련도 모듈]
```

- **학습**: 두 모듈의 곱이 관측 클릭에 맞도록 동시 학습. **서빙**: `ProbSeen`을 버리고 `pCTR(x)`만 사용
- 위치 모듈이 "위에 있어서 클릭됐다" 성분을 흡수하는 스펀지 역할 → 관련도 모듈엔 잔차(진짜 관련도)만 남는다
- **곱셈인 이유**: 못 본 아이템(`ProbSeen≈0`)은 gradient가 `pCTR`로 거의 흐르지 않는다 → 평가 기회가 없던 상품의 발언권이 구조적으로 약해진다
- 원논문(Huawei, RecSys 2019)은 실서비스 CTR·CVR 개선을 보고했다

**대안 비교**

| 방식 | 핵심 | 장점 | 단점 |
|------|------|------|------|
| PAF (position as feature) | `f(x, pos)`, 추론 시 `pos=1` 고정 | 간단 | 분리 보장 없음. 트리 모델은 `pos=1` 외삽으로 왜곡 — **분리를 기대할 뿐 강제하지 않음** |
| IPW | propensity 별도 추정 후 `1/propensity` 가중 | 이론적 unbiased, 모델 무관 | propensity 추정이 별도 과제, 하위 순위 가중치 폭발·분산 급증 |
| PAL | bias를 함께 학습 | 별도 추정 불필요, 분산 안정 | 곱셈 가정 의존 |
| ULTR Two-Tower | Relevance tower × Observation tower (PAL의 신경망 일반화) | 유연 | 식별가능성 문제(분해가 유일하지 않을 수 있음) 지적됨 |

> ULTR Two-Tower는 추천 retrieval의 Two-Tower(user·item 임베딩 dot product)와 **이름만 같고 전혀 다른 것**이다.

propensity를 개입 없이 추정하는 방법: 같은 상품의 랭크가 시간에 따라 자연스럽게 바뀌는 것을 이용 (arXiv 1812.09338).

**LightGBM 네이티브 지원** — `lambdarank`가 4.1.0부터 position을 받아 bias factor를 함께 학습한다(unbiased LambdaMART 계열).

```python
ds = lgb.Dataset(X, label=y_graded, group=group_sizes)
ds.set_position(position_array)        # 노출 순위
params = {"objective": "lambdarank",
          "lambdarank_position_bias_regularization": 0.1}  # 클수록 bias 약하게
```

- 추론 시 position을 넘기지 않는다. 정규화 기본값은 0 → 데이터가 적거나 하위 노출이 희소하면 bias 과추정이므로 0보다 크게

### 3. Prior 편향 — 여러 그룹을 한 모델로 랭킹할 때

여러 캠페인(그룹)의 반응 확률을 단일 모델로 예측해 **유저 내에서 그룹끼리 비교**하면:

```
score(u, c) ≈ f( prior_c , user_signal_{u,c} )
                그룹 인기도   개인 취향
```

- 전역 클래스 가중(`is_unbalance` 등)은 그룹별 prior를 보정하지 않는다 → **인기 그룹이 구조적으로 우세**, 개인화가 prior에 묻힌다
- 진단 신호: 특정 그룹으로 top1 쏠림, 그룹 인기도 피처의 importance 압도, **유저 내 그룹 순위(hit@1)는 baseline 수준인데 그룹 내 유저 순위(lift)는 강함** — prior는 그룹 내에선 상수라 후자에 영향이 없다
- 순위만 볼 거면 calibration 자체는 덜 중요하다. 문제는 **그룹 간 score 비교**다

| 기준 | 방안1 그룹 내 정규화 (후처리) | 방안2 그룹별 calibration |
|------|------------|------------------|
| 방법 | z-score `(s-μ_c)/σ_c` · **lift 변환 `s / base_c`** · percentile | Platt `sigmoid(a_c·logit(s)+b_c)` · Isotonic |
| 목적 | 그룹 간 순위 비교 | 절대 확률 보정 |
| 복잡도 | 낮음, 재학습 불필요 | 중 (calibrator 피팅·저장·서빙) |
| 절대 확률 | ✗ | ✓ (임계값 발송·기대 반응 수) |
| 한계 | prior가 단순 additive/multiplicative라는 가정 | Isotonic은 데이터 많이 필요 |

두 방안 모두 **그룹 내 단조** → 그룹 내 lift 보존, 그룹 간 비교만 재조정. 그룹별로 모델을 분리하면 유저 내 비교가 불가능해진다.

### 4. 라벨 레벨 불일치

라벨이 **그룹(캠페인) 레벨**(예: 푸시 open)인데 아이템을 여러 개 붙이면 같은 라벨이 여러 아이템 행에 복제된다.
- 후보 많은 유저가 과대 가중, 유저 내 rank 계산 의미 붕괴, 학습/평가 단위 어긋남
- 아이템 단위로 가려면 **아이템 레벨 라벨**이 필요 → 없으면 아이템 1개 전제를 유지하거나 별도 설계(아이템 모델·2단)
- 업스트림 추천의 랭크·점수를 피처로 넣으면: 그룹마다 정의·스케일 불일치, 그룹 레벨 라벨엔 약한 신호, 업스트림 변경 시 드리프트, 발송 이후 정보가 섞이면 PIT 위반

### 5. Retrieval 점수 calibration

`s = user_emb · item_emb`는 **상대 순위용 점수이지 확률이 아니다** — 유저마다 스케일이 다르고, 케이스(풀) 간 같은 값이 같은 반응률을 뜻하지 않는다.

```
1. retrieval로 (user, item, score) 생성
2. 과거 발송→전환 로그에서 (score, 전환 0/1) 수집
3. score 구간별 실제 전환율 측정 → 매핑 함수 fit (Isotonic / Platt)
4. 새 score → calibrated probability → 임계값 컷
```

```python
from sklearn.isotonic import IsotonicRegression
cal = IsotonicRegression(out_of_bounds="clip").fit(scores, labels)
prob = cal.predict(new_scores)
```

- Isotonic: 비모수·단조성만 가정, 데이터 충분할 때 정확. Platt: 파라미터 2개, 데이터 적을 때 안정
- 효과: 절대 임계값 컷(발송량 제어), 케이스 간 통일 척도, 기대 전환 기반 예산 배분
- **단조 변환이라 순위를 바꾸지 않는다** — "무엇을 추천"은 그대로, "보낼 가치·어느 케이스"만 결정

### 6. Retrieval 단독 추천과 content cold-start

**2-stage(retrieval → ranking)가 필요한 조건**: 카탈로그가 커서 전체 스코어링 불가 / 노출 슬롯이 비싸 미세 순위가 매출 직결.
**Retrieval 단독으로 충분한 조건**: 후보 풀이 이미 작거나 비즈니스 룰로 prefilter됨 / 채널 정밀도 요구가 낮음(푸시·이메일 등 슬롯이 적고 "제안" 톤). 예: YouTube candidate generation, "비슷한 상품".

**Content 임베딩으로 신상품 cold-start 메우기**
- content 임베딩 *자체*에는 개인화 정보가 없다. 개인화는 그것을 **user 표현과 같은 공간에 정렬**할 때 생긴다 — two-tower의 item tower가 "텍스트 → 구매선호 공간 변환기"가 된다
- 신상품은 **item tower만 cold** — user 벡터는 기존 행동으로 정상이므로, item 벡터를 content로 채우면 내적이 작동한다
- 한계: 텍스트에 안 담기는 축(가격대, 브랜드 충성도, 프로모션 민감도)은 못 잡는다 → warm 상품보다 신뢰도 낮음. 실관측 신호가 쌓이면 보정
- 노출 기회 부족이라는 점에서 position bias의 신상품 문제와 뿌리가 같다 — 장기 정공법은 **랜덤 exploration 슬롯**

## 언제 쓰나 / 함정

| 상황 | 할 일 |
|------|------|
| 클릭·노출 로그로 정렬 모델 학습 | position bias 보정 (PAL / LightGBM lambdarank position) |
| 여러 그룹을 한 모델로 예측 후 유저 내 비교 | 그룹 내 정규화(lift 변환부터) |
| 절대 확률이 필요 (임계값 발송, 기대 반응 수) | 그룹별·케이스별 calibration |
| 그룹·케이스 내 순위만 사용 | 정규화·calibration 불필요 |

**함정**
- **PAL 가정이 깨지는 지면**: 그리드(위치가 행·열 2차원 → 열 index 분리), 무한스크롤(API 응답 포함 ≠ 화면 노출 → 뷰포트 기준 노출 로그인지 확인), 지면별 레이아웃 상이(그룹별 bias factor), 상단 배너 삽입(배너 유무를 위치 입력에). **position 컬럼을 넣기 전에 그 지면에서 position이 무엇을 뜻하는지 먼저 정의**
- **position 로그가 없으면** PAL·IPW 모두 불가 → 서빙 시점 점수 스냅샷으로 rank 복원 / 보정 없는 baseline의 온라인-오프라인 격차로 편향 역추정 / 랜덤 exploration 슬롯 확보
- 정규화·calibration은 **train/eval/infer 일관 적용**하고, μ·σ·base·calibrator는 **학습 기간 데이터로만**(PIT)
- prior 제거가 실제로 hit@1을 개선하는지 **ablation** — 개인화 신호가 prior보다 약하면 정규화가 노이즈만 키운다
- **선결 질문**: "유저 내 그룹 선택"이 실제 운영 결정인가? 다른 장치(예: MAB)가 그룹을 정하고 모델은 그룹 내 타겟팅만 한다면 이 보정 자체가 불필요
- calibration은 **발송 후 전환 라벨**이 있어야 하므로 초기엔 불가 → 운영 데이터가 쌓인 뒤 얹는다

## 우리 사례

- **카테고리탭 추천순 정렬 개선 착수 검토** — 노출 기반 graded label로 LTR을 학습하는 설계에서 position bias 보정 방식(PAL·LightGBM lambdarank position)을 정하며 정리. 노출 로그의 position 필드 유무가 최우선 확인 항목이 됨. [노트](../../mentor-notes/recsys_20260813_position-bias-pal.md)
- **camp_ranker(유저 × 캠페인 4종 클릭 예측, 단일 LightGBM)** — 라벨이 캠페인 레벨 open이라 아이템 복수화·업스트림 스코어 피처화에 리스크. 인기 캠페인 쏠림으로 유저 내 순위는 prior에 지배되고 캠페인 내 lift는 강한 증상을 확인, 그룹 내 lift 변환을 우선 권고. [노트](../../mentor-notes/recsys_20260609_multi-campaign-ranker-calibration.md)
- **마케팅 앱푸시(신상품·정기구매·알뜰맞춤) 모델 필요성 검토** — 세 케이스 모두 비즈니스 룰이 후보를 이미 좁혀 2-stage 불필요로 판단: 신상품=content 임베딩 유사도(cold-start 주의), 정기구매=재구매주기×최근성 룰, 알뜰맞춤=할인 풀 prefilter 후 user·item 임베딩 유사도. 케이스 간 비교·임계값 컷이 필요해지면 calibration을 얹는다. [노트](../../mentor-notes/recsys_20260612_retrieval-coldstart-calibration.md)
