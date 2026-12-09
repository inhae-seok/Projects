# Position Bias와 PAL — 클릭 로그로 랭킹을 학습할 때 반드시 걸리는 함정

> 작성일: 2026-08-13
> 맥락: 카테고리탭 추천순 정렬 개선(DSD-1626) 착수 검토 중, 노출 기반 graded label로 LTR을 학습하는 설계에서 position bias 보정 방식을 정하며 정리
> 관련: `work-log/archive/recommendation-category-sort/output/20260813_direction-review.md` §4
> 원논문: [PAL — a position-bias aware learning framework for CTR prediction in live recommender systems](https://dl.acm.org/doi/10.1145/3298689.3347033) (Huawei, RecSys 2019)
> 정리본: [랭킹·타겟팅 모델의 편향과 Calibration](../docs/concepts/recsys_20261207_ranking-bias-calibration.md)

---

## 0. 배경 — 클릭 로그는 공짜지만 공짜가 아니다

랭킹 모델을 학습할 때 가장 쉽게 구할 수 있는 라벨은 클릭이다. 사람이 라벨링할 필요도 없고, 매일 수억 건이 쌓인다.

문제는 **클릭 로그가 랜덤 샘플이 아니라는 것**이다. 유저는 우리가 정렬해서 보여준 순서대로 봤다. 그 로그로 다시 정렬을 학습하면, 모델이 배우는 것은 "무엇이 좋은가"가 아니라 **"지금 정렬이 무엇을 위에 뒀는가"**다.

```
현재 정렬이 A를 1위에 둠
  → A가 클릭을 많이 받음
    → 모델이 "A는 좋다"고 학습
      → A를 또 1위에 둠  → (반복)
```

이걸 그대로 두면 나타나는 증상:

| 증상 | 왜 |
|------|-----|
| 오프라인 NDCG는 오르는데 온라인 A/B는 flat | 모델이 기존 정렬을 재현하는 데 성공한 것 |
| 신상품이 영원히 상위로 못 올라옴 | 상위 노출이 없으니 클릭도 없고, 클릭이 없으니 상위 노출도 없음 |
| 인기 상품 쏠림이 시간이 갈수록 심해짐 | 피드백 루프가 매 배치마다 증폭 |

**정렬 모델을 클릭으로 학습하는 순간, position bias 보정은 선택이 아니라 필수 설계 요소다.**

---

## 1. Position bias의 정체 — 선택 편향(selection bias)

핵심은 **"클릭 안 함"이 두 가지를 섞고 있다**는 것.

```
클릭 안 함  =  ① 봤는데 별로여서 안 눌렀다      ← 진짜 관련도 신호
            +  ② 아예 못 봤다 (아래에 있어서)   ← 위치 때문
```

②를 ①로 착각하면 하위 노출 상품이 전부 "나쁜 상품"으로 학습된다. 실제로는 **평가받을 기회조차 없었던** 상품인데.

그래서 보정의 목표는 하나다 — **②를 ①에서 떼어내는 것.**

---

## 2. PAL의 아이디어 — 클릭을 곱셈으로 분해

PAL이 세우는 가정은 두 줄이다.

> - **봤는지(examination) 여부는 위치에만 의존한다**
> - **본 다음 클릭할지(relevance)는 상품에만 의존한다**

이 가정을 그대로 수식으로 옮기면:

```
P(클릭=1 | 상품 x, 위치 p)  =  P(봤다 | 위치 p)  ×  P(클릭 | 봤다, 상품 x)

      bCTR (관측된 클릭)     =   ProbSeen(p)     ×      pCTR(x)
                                 [위치 모듈]          [관련도 모듈]
                                 입력: 위치만          입력: 상품 피처만
```

| 단계 | 동작 |
|------|------|
| **학습** | 두 모듈의 **곱**이 실제 관측 클릭과 맞도록 **동시에** 학습 |
| **서빙** | `ProbSeen`을 **버리고** `pCTR(x)`만 점수로 사용 → 위치 정보 없이 추론 가능 |

직관적으로는 위치 모듈이 **스펀지** 역할을 한다. "이건 1위라서 클릭됐다"는 부분을 위치 모듈이 전부 빨아들이므로, 관련도 모듈에는 위치로 설명되지 않는 **잔차 = 진짜 관련도 신호**만 남는다.

논문 실험에서는 실서비스 CTR·CVR이 **3~35% 개선**됐다. 구현 난이도 대비 효과가 좋은 편이라 실무에서 가장 먼저 시도할 만한 보정이다.

### 왜 "곱셈"인가

덧셈이 아니라 곱셈인 게 중요하다. 못 본 아이템(`ProbSeen ≈ 0`)은 `bCTR ≈ 0`이 되고, 그 샘플의 gradient가 `pCTR` 쪽으로 거의 흐르지 않는다. **"평가 기회가 없었던 상품은 관련도 학습에서 자동으로 발언권이 약해진다"**는 성질이 구조에서 나온다. 덧셈이면 이게 안 된다.

---

## 3. 대안 비교 — 4가지 방식

### ① Position as Feature (PAF) — 흔한 오해

단일 모델 `f(x, pos)`에 position을 그냥 피처로 넣고, 추론 시 `pos=1`로 고정.

**문제**: 모델이 pos를 다른 피처와 자유롭게 교호작용시키므로 **위치 효과가 분리된다는 보장이 없다**. 특히 트리 모델에서는 모든 상품에 `pos=1`을 넣는 순간, 실제로 1위였던 상품만 존재하던 특징공간 영역으로 **외삽**하게 되어 예측이 왜곡된다.

PAL과의 차이는 한 문장이다 — **PAF는 분리되기를 기대하고, PAL은 분리를 구조로 강제한다.**

### ② IPW (Inverse Propensity Weighting)

propensity(= `ProbSeen(p)`)를 **별도로 추정**한 뒤, 샘플 가중치를 `1/propensity`로 준다.

| 장점 | 단점 |
|------|------|
| 이론적으로 unbiased 추정량 | propensity 추정이 별도 과제 (개입 실험 or 랭크 자연변동 활용) |
| 모델 구조 무관 | 하위 순위에서 `1/작은값` → **가중치 폭발, 분산 급증** |

propensity를 서비스 개입 없이 추정하는 실용적 방법은 [Position Bias Estimation for Unbiased LTR in eCommerce Search (arXiv 1812.09338)](https://arxiv.org/abs/1812.09338) 참고 — 같은 상품이 시간에 따라 자연히 랭크가 바뀌는 것을 이용한다.

### ③ PAL

bias를 **함께 학습**하므로 별도 추정 단계가 없고 분산도 안정적이다. 대신 §2의 곱셈 가정에 의존한다.

### ④ Two-Tower ULTR — ⚠️ 이름 충돌 주의

**추천 모델의 Two-Tower와 완전히 다른 것이다.** 같은 이름이라 혼동하기 쉽다.

| | 추천 Two-Tower | **ULTR Two-Tower** |
|---|---|---|
| 타워 1 | User Tower (유저 피처 → 임베딩) | **Relevance Tower** (상품 피처 → 관련도) |
| 타워 2 | Item Tower (상품 피처 → 임베딩) | **Observation Tower** (위치 → 관측 확률) |
| 결합 | dot product (유사도) | **곱셈** (관측 클릭) |
| 목적 | 개인화 retrieval | **position bias 보정** |
| 임베딩 | 핵심 산출물 | **무관** |

즉 ULTR Two-Tower는 **PAL의 신경망 일반화**다. `ProbSeen`과 `pCTR`을 각각 신경망 타워로 두고 곱한 것. 최근 연구에서 **식별가능성(identifiability) 문제**가 지적됐다 — 두 타워의 곱이 같아지는 해가 여러 개라 관련도와 bias의 분해가 유일하지 않을 수 있다([arXiv 2508.21698](https://arxiv.org/pdf/2508.21698)). 도입한다면 이 부분 검증이 필요하다.

---

## 4. 실무 적용 — LightGBM은 네이티브로 지원한다

별도 구현이 필요 없다. LightGBM `lambdarank`가 **4.1.0부터** position 정보를 받아 bias factor를 내부에서 함께 학습한다(unbiased LambdaMART 계열, PAL과 같은 발상).

```python
ds = lgb.Dataset(X, label=y_graded, group=group_sizes)
ds.set_position(position_array)          # 노출 순위 (0-based)

params = {
    "objective": "lambdarank",
    "lambdarank_position_bias_regularization": 0.1,   # 클수록 추정 bias를 약하게
}
```

- 추론 시엔 position을 넘기지 않는다 — 학습된 bias factor는 점수에 적용되지 않는다
- `lambdarank_position_bias_regularization` 기본값은 `0.0`. 데이터가 적거나 하위 순위 노출이 희소하면 bias factor가 과추정되므로 **0보다 크게 주는 게 안전**하다

> 공식 문서 원문: *"used only in `lambdarank` application when positional information is provided and position bias is modeled. larger values reduce the inferred position bias factors"* — new in 4.1.0

---

## 5. 가정이 깨지는 지점 (실전 체크리스트)

PAL의 가정은 "1차원 리스트, 위에서부터 순서대로 봄"이다. 실제 지면은 그렇지 않은 경우가 많다.

| 상황 | 무엇이 깨지나 | 대응 |
|------|-------------|------|
| **그리드 레이아웃** (2~4열) | position이 실제로는 (행, 열) 2차원. 열 위치 효과가 관련도로 샌다 | rank와 column index를 나눠서 위치 모듈 입력으로 |
| **무한스크롤** | "노출"의 정의가 애매. API 응답 포함 ≠ 화면에 보임 | 노출 로그가 **뷰포트 기준**인지 확인. 아니면 PAL 이전에 라벨 자체가 틀림 |
| **지면·카테고리별 레이아웃 상이** | 단일 bias factor로 뭉뚱그려짐 | 그룹별로 bias factor 분리 학습 |
| **상단 프로모션·배너 삽입** | 같은 rank라도 실제 노출 확률이 다름 | 배너 유무를 위치 모듈 입력에 포함 |

정리하면 — **`position` 컬럼을 넣기 전에 "이 지면에서 position이 실제로 무엇을 의미하는가"를 먼저 확인해야 한다.**

---

## 6. position 로그가 아예 없다면

PAL도, IPW도, 라벨 정규화도 **전부 position이 있어야 성립한다.** 그래서 이런 프로젝트에서 "노출 로그에 position 필드가 있는가"는 최우선 확인 항목이 된다.

없을 때의 대안:

1. **서빙 시점 점수 스냅샷이 남아 있으면 정렬을 재현해 rank 복원** — 가장 현실적
2. 그마저 없으면 보정 없이 baseline을 만들고, 온라인 A/B가 오프라인 대비 얼마나 떨어지는지로 편향 크기를 **역추정** — 느리고 비싸다
3. 장기적으로는 **랜덤 exploration 슬롯** 확보. 편향 없는 평가셋을 만드는 유일한 정공법이고, 부수적으로 신상품 cold start도 해결한다

---

## 7. 한 문단 요약

> 클릭 로그로 랭킹을 학습하면 모델은 "무엇이 좋은가"가 아니라 "현재 정렬이 무엇을 위에 뒀는가"를 배운다. 원인은 **"클릭 안 함"이 '봤는데 별로'와 '아예 못 봄'을 섞고 있기 때문**이다.
> **PAL은 클릭을 `ProbSeen(위치) × pCTR(상품)`으로 곱셈 분해해, 위치 모듈이 위치 효과를 흡수하게 만들고 서빙 때는 관련도 모듈만 쓴다.**
> LightGBM `lambdarank`가 4.1.0부터 이를 네이티브 지원하므로 도입 비용은 거의 없다. **단, position 로그가 전제**이고, 그리드·무한스크롤 지면에서는 "position이 무엇인가"부터 정의해야 한다.

## 함께 볼 것

- [[recsys_20260409_offline-evaluation-metrics]] — 오프라인 지표가 낙관 편향되는 이유와 직결
- [[recsys_20260612_retrieval-coldstart-calibration]] — 노출 기회 부족 → cold start 문제 공통
- [[recsys_20260608_lift-vs-auc-ranking-eval]] — 랭킹 평가 지표 선택
