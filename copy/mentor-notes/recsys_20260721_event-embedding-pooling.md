# 기획전(event) 임베딩 pooling — mean pooling 결함과 개선안

> **⚠️ 결과 갱신 (2026-08-05)**
> - **§4의 P0(pooling_mode 교체)는 topk_mean 반영 후 다양성 붕괴로 롤백**(PR#101), 최종 방향은 **`mean_norm`(= 정규화 centroid)** — 성능책이 아니라 스케일 정합 조치. `‖centroid‖` p50 0.932, 기획전 **내부** 유저 랭킹은 불변(W0-1 ratio 1.000), 기획전 **간** 선택·floor 해석만 변화. 현재 `scorer.py`·`config.yaml` **미구현**, floor 0.10→0.15 권고.
> - **§P2(기획전명 fine-tuning의 경량 대체)는 검토 후 기각** — A/B0/B0b 3종 모두 실패(DSD-1603). A는 target이 곧 `mean_norm`이라 상한에 갇힘.
> - **⚠️ 이 노트의 `hit@1` 기반 비교는 폐기.** hit@1이 기획전 **멤버 수에 단조 증가**(Spearman +0.803)하는 결함이 발견되어, 멤버 수 중립 **W0 지표 세트**로 대체됐다. "topk/max가 mean보다 8~9배" 류 결론은 인용하지 말 것.
> - 결과 문서: `work-log/marketing-personalization/output/candidate-retrieval/20260805-event-pool-and-pooling-improvement.md`
>
> 작성일: 2026-07-21
> 맥락: candidate_retrieval의 event(기획전) 캠페인 스코어링 정확도 저하 원인 진단 + 개선안(attention vs fine-tuning) 검토
> 코드: `kurly-dsd-personalized-recommendation-model-hub/src/projects/candidate_retrieval/scripts/scorer.py`
>       (`_build_membership`, `_topk_on_device`, `score_global_pool`)
> 정리본: [묶음 엔티티(기획전·브랜드·컬렉션) 임베딩](../docs/concepts/recsys_20261207_set-entity-embedding.md)

---

## 0. 배경 — event는 왜 pooling이 필요한가

candidate_retrieval은 Two-Tower 유저/아이템 임베딩(128-dim, **L2-normalized → 내적=코사인=선호점수**)의 내적으로 pool 내 개인화 순위를 매긴다.

- 다른 캠페인(newitems/costsaving/regular): 추천 단위 = **content_no(상품) 1:1** → 점수 = `u·i` = 순수 코사인.
- **event(기획전)**: 추천 단위 = 상품집합(1 기획전 = N 멤버 content_no). 임베딩이 상품 단위라, 기획전 점수를 만들려면 멤버 상품 점수들을 하나로 합쳐야 함(=pooling).

현재 방식 = **산술평균(mean pooling)**. `scorer.py`가 행 정규화 membership 행렬 `S[i,c]=1/|item_i|`를 만들고 `item_score = scores @ Sᵀ`로 선형 평균을 낸다.

증상: event만 구매전환 lift가 약함(2차 평가 ×1.09, 조건부 배포). regular ×21.6 / costsaving ×4.2 대비 확연히 저조. hit@10은 강한데 전환이 약한 패턴.

---

## 1. 문제 진단 — mean pooling의 3대 결함

### (A) 이질적 멤버 희석 — 목적함수가 클릭 심리와 어긋남
`item_score = mean_c(u·content_c)` = 유저와 **모든 멤버를 균등 가중**한 평균.
유저는 기획전 안 상품 100개 중 **꽂힌 1~2개** 때문에 클릭·구매한다. mean은 그 강한 신호를 무관심한 N-1개에 묻어버린다.
- mean이 재는 것: "이 유저가 멤버들의 *평균*을 좋아하는가"
- 정답 신호: "이 유저가 *최소 하나라도* 강하게 좋아하는가"
→ 측정 대상 자체가 어긋나 있다.

### (B) 크기 편향 — 분산 붕괴
mean은 크기(N)로 정규화되지만 **분산은 정규화 안 된다.** 멤버 수↑ → 중심극한정리로 평균이 모집단 평균에 수렴 → 점수가 중앙으로 압축.
→ **큐레이션된 대형 기획전일수록 유저 간 순위 변별력이 사라진다.** 소형 기획전은 반대로 고분산(노이즈). "hit@10은 강한데 전환 lift 약함"과 정합.

### (C) 코사인 스케일 파괴 (★ 가장 결정적)
mean pooling은 수학적으로 유저와 **멤버 임베딩의 평균벡터(centroid)** 의 내적과 같다:
```
score(E) = (1/N) Σ_j (u·i_j) = u · centroid,   centroid = (1/N) Σ_j i_j
```

**핵심: 단위벡터들을 평균내면 centroid의 길이는 1이 아니다** (서로 상쇄돼 짧아짐).

| 멤버 상품들의 방향 | ‖centroid‖ |
|---|---|
| 서로 비슷함(응집된 기획전) | ≈ 1.0 |
| 90° 흩어짐(2개 직교) | ≈ 0.71 |
| 정반대(2개 180°) | ≈ 0.0 |

따라서:
```
score(E) = ‖centroid‖ × cos(u, centroid) = (진짜 코사인 [-1,1]) × ‖centroid‖(<1, 다양성에 반비례)
```

- 1:1 캠페인 점수 = **순수 코사인 [-1,1]**
- event 점수 = **코사인 × (1 미만의, 기획전마다 다른 축소계수)**

**"event만 다른 스케일"의 의미** (숫자 예):
- 일반 상품: 유저가 코사인 0.3 선호 → 점수 **0.3**
- 기획전(멤버 흩어짐 ‖c‖=0.6): 같은 코사인 0.3 선호 → 점수 **0.3 × 0.6 = 0.18**

같은 선호도인데 event만 축소되고, 축소계수가 기획전마다 다르다(다양한 대형 기획전일수록 더 깎임).

**파급 = score_floor 오캘리브레이션:**
1. `score_floor`(코사인 컷)가 1:1 캠페인과 event에서 **다른 의미**를 가짐 → event만 floor를 0.15→0.10으로 따로 내려야 했던 근본 이유. **floor를 손봐도 근본이 안 잡힘.**
2. event 점수에 "유저 선호"뿐 아니라 "기획전 응집도(‖c‖)"가 뒤섞임 → 다양한 대형 기획전은 유저가 좋아해도 점수가 깔려 floor 밑으로 → **노출 자체가 안 되는 구조적 편향.**

---

## 2. 개선안 1 — attention / pooling 계열 (학습 불필요)

멤버 점수 `s_j = u·i_j`(각각 순수 코사인)를 합치는 **연산만** 교체. 학습 파라미터 없음 → cold-start 완전 견고, 즉시 A/B.

### 수식
```
mean(현재):   score = (1/N) Σ s_j
max:          score = max_j s_j
top-k mean:   score = mean(상위 k개 s_j)
softmax(T):   w_j = softmax(s_j / T);  score = Σ w_j s_j     # T→0: max, T→∞: mean
```

### 왜 (C)를 자동 해결하나
max/top-k/softmax는 **개별 코사인 값 `s_j`(단위벡터끼리라 진짜 코사인)** 를 대상으로 하므로 pooled 점수가 [-1,1] 코사인 스케일에 머문다. centroid(비단위벡터)를 안 만들어 길이 왜곡이 없다 → **event floor가 다른 캠페인과 같은 의미**를 되찾음.

### max vs top-k mean — top-k mean이 기본 권장
- **max**: 스케일은 복원하지만 크기 편향을 mean과 **반대로**(대형 과대평가 — 큰 기획전은 아무 유저나 좋아할 멤버가 하나쯤 있음) 만들고, 잘못 포함된 멤버 1개(outlier)에 취약.
- **top-k mean(k=3~5)**: `|event|`와 무관하게 항상 k개만 평균 → **크기 완전 중립** + outlier 강건. → 기본값 후보.
- **softmax(T)**: 이를 연속 튜닝판으로 일반화. T sweep로 mean↔max 사이 최적점.

### 구현 (scorer.py, event만 영향)
`score_global_pool`의 `is_identity=False` 경로만 수정. `scores @ Sᵀ`(선형평균)를 sparse segment-reduce로 교체:
```python
# max:       out.scatter_reduce_(1, pair_item_idx, g, reduce='amax')   # g = scores[:, pair_content_idx]
# softmax(T): 세그먼트별 softmax(g/T) 가중합
# topk_mean:  세그먼트 내 정렬 후 상위 k 평균
```
- **`is_identity=True`(다른 캠페인) 경로는 절대 무영향** — event pool만 바뀜.
- event는 `n_item` 작아 `[c, P]` 메모리 여유. 기존 user_chunk 로직 재사용.

---

## 3. 개선안 2 — 기획전명 fine-tuning (검토했으나 비권장)

### 아이디어
기획전을 "멤버 집계"가 아니라 **기획전명 텍스트 임베딩**으로 표현. item tower가 이미 상품명 GTE(3840-dim)를 쓰므로, 기획전명도 같은 방식으로 인코딩 + user space 정렬 학습.

### 방법론 (권장 구성이었다면: event tower 추가, user tower freeze)
1. 데이터: `(유저, 기획전, label)`, positive=발송 후 기획전 상품 클릭·구매
2. feature: 기획전명 → GTE 인코딩 (전처리 필수)
3. 구조: `e_E = EventTower(GTE(name_E))`, `score = u·e_E`. **user tower freeze**로 기존 space 정렬 + 주력 태스크 보존
4. loss: in-batch softmax / BPR
5. 서빙: 새 기획전명 → GTE → event tower → 128-dim

### 왜 비권장인가 (cold-start·비용·리스크 최악)
| 축 | 문제 |
|---|---|
| **Cold-start(치명적)** | 기획전은 매일 새로 생기고 수명 수일. fine-tuning은 학습 시점에 지식을 굽는데, 앱푸시의 존재 이유인 "오늘 새 기획전"에 학습된 임베딩이 없음. (추론 시점 텍스트 인코딩을 쓸 거면 그건 fine-tuning이 아니라 아래 경량 대체) |
| **레이블 희소** | (user, event, click) 삼중항 필요한데 event는 짧게 살고 반복 안 됨 → 비정상성·고분산·과거 네이밍 과적합 |
| **텍스트 노이즈** | `"260716 [하코야] … 외 2종(택1)"` — 날짜·브랜드·"택N"은 boilerplate. 날짜는 순수 노이즈인데 고빈도라 오히려 latch 위험. 슬러그 기획전(`w76cyzj1`)은 텍스트 자체가 없어 미적용 |
| **space 정렬** | event-name만 별도 학습 시 두 번째 미정렬 부분공간 위험. joint 재학습하면 레이블 희소 재발 + **주력 content_no 태스크(강한 regular/newitems) 회귀 리스크** |
| **비용/속도** | 조건부 배포 캠페인 하나 위해 전체 twotower 재학습·재검증 → "학습 불필요·즉시 A/B" 원칙 정면 위배 |

### 단, 진짜 갭은 있다 → 경량 대체
사용자가 겨냥한 "테마 semantic 반영"은 mean/pooling이 **못하는** 진짜 갭이다. 다만 전체 재학습이 아니라:
- 기획전명(cleaned) → 기존 GTE → **GTE(3840)→128 정렬 projection만 학습**(얇은 층 하나).
→ fine-tuning의 취지를 리스크·비용 최소로 근사. **pooling 최적화가 정체될 때의 다음 카드.**

---

## 4. 최종 결론 & 우선순위

> **event 부진의 절반 이상은 학습이 아니라 mean pooling 연산 결함**(신호 희석 + 코사인 스케일 파괴로 인한 floor 오캘리브레이션)이다. pooling만 바꾸면 학습 없이·cold-start 걱정 없이·즉시 A/B로 검증 가능하다.

| 단계 | 내용 | 비용 |
|---|---|---|
| **P0** | `scorer.py`에 `pooling_mode` 분기 → `{mean(baseline), max, topk_mean(k=3,5), softmax(T)}` 를 같은 유저셋에 재스코어, 기존 평가(hit@k·전환 lift)로 비교 | 학습 0, GPU 재학습 0 (event pool만 재스코어) |
| **P0.5** | pooling 모드별 floor 재캘리브레이션 — floor가 postprocess SQL에 있어 **GPU 재실행 없이 sweep 무료** | 0 |
| **P1** | 오프라인 우승안 GrowthBook A/B → event 조건부배포 → 정식배포 승격 | 배포만 |
| **P2** | (P0 정체 시만) 기획전명 GTE + 경량 정렬 projection (fine-tuning 아님) | 중 |

**하지 말 것**: 전체 twotower를 기획전명으로 fine-tuning (cold-start 미해결 + 주력 태스크 회귀 + 즉시 A/B 불가).

### 일반화 교훈
- **집계(pooling)는 그냥 평균이 아니다.** 단위벡터의 평균은 코사인 스케일을 깨뜨린다 → 임베딩 유사도를 집계할 땐 "무엇을 재려는지(선호 최대 vs 평균)"와 "스케일 보존" 둘 다 확인.
- 학습(fine-tuning)에 손대기 전에 **추론 연산 결함**부터 배제하라 — 학습 없이 고칠 수 있는 문제를 학습으로 풀면 cold-start·비용·회귀 리스크를 공짜로 떠안는다.

---

## 연결
- 코드: `candidate_retrieval/scripts/scorer.py` (`score_global_pool`, `_build_membership`, `_topk_on_device`)
- 관련 노트: `recsys_20260429_twotower-user-tower.md`(UserTower 구조), `recsys_20260414_contentembv2-architecture.md`(GTE item tower), `recsys_20260403_retrieval-vs-ranking-embedding.md`, `recsys_20260512_offline_eval_metrics.md`
- work-log: `marketing-personalization/project.md`(candidate_retrieval event 캠페인)
- 후속(2026-10-07): mean_norm에 남는 방향 상쇄 · 브랜드/컬렉션 확장 · B1 set encoder / B2 ID 임베딩 → `recsys_20261007_entity-embedding-same-space.md`
