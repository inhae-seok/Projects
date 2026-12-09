# 기획전(event) 텍스트 임베딩 — 경량 정렬 projection (distillation vs contrastive)

> **⚠️ 결론 갱신 (2026-08-05): 이 카드는 검토 완료·기각.** A/B0/B0b 3개 타깃 정의 모두 통제군 대비 우위 실패 → 이름 축 종결(DSD-1603). A는 target이 서빙 시점 계산 가능해 **상한이 곧 `mean_norm`**(W0-1 0.595) / B0는 통제군과 구분 불가(2.226 vs 2.236, `e_name` pairwise cos 0.879) / B0b는 3일 중 2일 0.38~0.44. 결과 문서: `work-log/marketing-personalization/output/candidate-retrieval/20260805-event-pool-and-pooling-improvement.md` §3.
> **또한 이 노트가 인용하는 `hit@1` 수치는 폐기됨** — hit@1이 기획전 멤버 수에 단조 증가(Spearman +0.803)하는 결함이 발견되어 W0 지표 세트로 대체. 아래 §0의 hit 비교는 참고용 이력으로만 읽을 것.
> 아래 본문은 착수 전 개념 설계로 보존한다.
>
> 작성일: 2026-07-23
> 맥락: candidate_retrieval event 캠페인. P0(pooling) 오프라인 검토 결과 효과 미미 → P2(기획전명 텍스트 임베딩) 개념 심화.
> 선행 노트: `recsys_20260721_event-embedding-pooling.md` (mean pooling 결함 진단 + P0~P2 로드맵)
> 코드: `candidate_retrieval/scripts/scorer.py`, 노트북 `notebooks/event_pooling_comparison.ipynb`
> 정리본: [묶음 엔티티(기획전·브랜드·컬렉션) 임베딩](../docs/concepts/recsys_20261207_set-entity-embedding.md)

---

## 0. 왜 이 카드가 열렸나 — P0(pooling)의 한계

pooling은 "유저가 **멤버 상품들**을 좋아하나"만 잰다. "이 기획전이 **무엇에 관한 것인가(테마)**"는 구조적으로 못 본다.

노트북 §7 오프라인 결과가 이를 뒷받침:
- mean → top1이 `nonghal25`에 78.9% 쏠림 / max·topk_mean → `110 바캉스 원스톱`에 **96.8% 쏠림** (eff_n 1.1)
- 원인: 멤버 많은 **대형 기획전**은 아무 유저나 좋아할 멤버가 하나쯤 있어 max/topk가 전 유저에게 그걸 뽑음(노트 0721의 "max 크기 편향 대형 과대평가" 실증).
- RB(MAB) eff_n 12.9 대비 개인화가 사실상 죽음.

→ **pooling 변형(mean/max/topk/softmax) 어느 것도 "테마↔유저" 매칭이라는 빠진 축을 못 채운다.** 이 축이 P2의 대상.

---

## 1. 핵심 아이디어 — GTE로 기획전과 상품을 같은 공간에

item tower는 이미 `상품 텍스트 → GTE(3840) → [projection head] → 128-dim`. 기획전명도 텍스트라 동일 경로로 128-dim event 임베딩을 만들 수 있다:

> **GTE 입력은 상품명 단독이 아니다(§6 판정 근거).** contentembv2 GTE 입력 4필드 = `content_nm` + **`categories`**(`"대카테고리:…; 중카테고리:…; 소카테고리:…"` 문자열) + `search_text` + `description`(**brand_name** + master_name + short_description + ocr_text + cms_description 등 6종 concat). `contentembv2/scripts/data_processor.py` 참조.
> → "하겐다즈 바닐라 파인트"처럼 상품명에 카테고리어가 없어도 소카테고리 "아이스크림"이 텍스트에 이미 있다. 실증: SID1이 소카테고리와 거의 1:1(단일 버킷 집중 86%, `level1_category_purity 0.935`), 당시 결론이 "GTE가 소카테고리를 너무 강하게 인코딩해 category_weights 조정으로도 경계를 못 바꿈" — 카테고리 정보가 GTE 벡터를 지배하는 수준.
> → **남는 리스크는 어휘 층위**: `categories`는 분류 카테고리(전시 아님)라 "당충전·바캉스·복날" 같은 마케팅 테마 어휘는 GTE 사전학습 상식에만 의존.

```
기획전명(cleaned) → GTE(3840) → [정렬 projection] → e_event(128)
score = u · e_event          # 순수 코사인 (mean pooling의 centroid 스케일 파괴 없음)
```

이러면 pooling과 달리 "테마 semantic"이 점수에 직접 들어간다. van den Oord(2013)가 오디오→CF latent factor를 예측해 신곡 cold-start를 푼 것과 **구조 동일**(오디오→텍스트, WMF→two-tower item space).

---

## 2. "경량 정렬 projection"이 정확히 뭔가

**projection** = 한 공간 벡터를 다른 공간으로 옮기는 학습 가능한 함수. 최소 형태는 행렬 하나:

```
e_event = W · GTE(기획전명)     # W: (128 × 3840), 또는 얇은 MLP
```

GTE 출력 3840-dim을 우리 128-dim 공간에 차원+방향 맞춤(=정렬). **"경량"의 본질 = 무엇을 freeze/학습하느냐:**

```
기획전명 → [GTE: freeze] → 3840 → [projection W: 학습] → 128 → u·e_event
             (안 건드림)              (이것 하나만 학습)
```

GTE도 user tower도 다 얼리고 **W 하나만** 학습. fine-tuning은 tower/GTE를 통째로 다시 굽는 것, 이건 마지막 정렬 층 하나만 배움.

이 프레임의 일반 명칭: **linear probing / adapter (parameter-efficient transfer learning)** — "큰 사전학습 인코더 freeze + 얇은 층만 학습".

---

## 3. fine-tuning vs 경량 projection — cold-start가 갈림길

| | 전체 fine-tuning (비권장) | 경량 정렬 projection |
|---|---|---|
| 학습 대상 | event tower/tower 전체 → **기획전 표현 자체** | GTE→user space **정렬 매핑 W만** |
| 새 기획전 | 학습에 없던 기획전은 표현 없음 → **cold-start 치명** | GTE가 임의 텍스트를 추론 시점 인코딩 → **cold-start 없음** |
| 레이블 | (user,event,click) 대량 필요 | 적어도 됨(범용 매핑이라 전이) |
| 주력 태스크 회귀 | user/regular 손상 위험 | freeze라 무영향 |
| 비용 | 대 | 소 |

**cold-start를 없애는 진짜 이유** = "구매 라벨을 쓰냐"가 아니라 **"event-특정 표현을 배우냐 vs 범용 텍스트→유저공간 매핑을 배우냐"**. W 하나만 배우면 후자(일반 매핑)라 처음 보는 기획전에도 전이됨. GTE는 사전학습에서 이미 "아이스크림"의 의미를 아니까, 오늘 만든 기획전도 인코딩만 하면 W가 올바른 위치로 보낸다.

---

## 4. 두 학습 방식 A / B — target(=학습 신호)이 다름

W를 학습하려면 "GTE 벡터를 유저 공간 **어디에** 놓을지" target이 필요. 이 target을 뭘로 두느냐가 갈래.

### A. distillation / embedding regression — 구매 라벨 **없이**

```
데이터 1행 = (기획전명, 멤버 상품들)          # 유저·구매 없음
입력 x = GTE(cleaned 기획전명)  [3840]
타깃 y = normalize(mean(멤버들의 item_emb))  [128]   # 얼린 item_emb에서 계산
예측 ŷ = W · x                              [128]
loss = 1 − cos(ŷ, y)   (또는 MSE)
업데이트 = W만
```

- 구매를 **직접 라벨로 안 씀**. 단 "구매신호가 사라진 게 아니라 간접 반영" — target인 128-dim item 공간 자체가 two-tower가 클릭·구매로 만든 공간이라 `u·i`가 이미 선호를 잼. W는 "그 공간에 텍스트를 올바로 얹는 법"만 배움.
- **⚠️ A안의 상한 = 정규화된 centroid (= `mean_norm`) — 2026-08-04 실측으로 확인, A 기각.** target `normalize(mean(멤버 item_emb))`는 **P0 mean pooling의 centroid를 정규화한 것**이라, 학습이 잘 돼도 `mean_norm`을 넘지 못한다(W0-1 **0.595**, 4:20, p=0.0015). A가 개선하는 건 셋뿐이고(①코사인 스케일 복원=floor 오캘리브레이션 해소 ②멤버 구성 노이즈 smoothing ③슬러그·신규 기획전 커버) **그 셋은 `mean_norm` 자체로 학습 없이 얻어진다** → A를 별도로 둘 이유가 없었음. 교훈: **target이 기존 baseline의 변형이면 그 baseline이 상한**이므로, 학습 착수 전 target 정의만으로 상한을 먼저 판정할 수 있다.
- 극단적으로 W 학습 없이 **기존 item head 재사용**도 가능(학습 0). A의 존재 이유는 기획전명 분포(날짜·대괄호 boilerplate)가 상품명과 달라, 이를 얇은 어댑터로 보정하는 것.
- 계보: van den Oord 2013(content→latent factor 회귀), DropoutNet 2017. teacher(기존 임베딩)를 student(W·GTE)가 재현 → **distillation의 정의에 부합.**

### B. contrastive alignment — 구매를 **직접**

```
데이터 1행 = (유저, 기획전, label)           # positive = 발송 후 기획전 상품 클릭/구매
입력 u = user_emb[유저]           [128] (freeze)
     e = W · GTE(cleaned 기획전명) [128] (W만 학습)
score = u · e
loss  = in-batch softmax / BPR   # positive (u,e) 당기고 batch 내 다른 기획전 밀기
업데이트 = W만 (u, GTE 모두 freeze)
```

- 구매를 직접 반영. two-tower 학습과 같은 대조학습이지만 **움직이는 건 W 하나** → tower 오염 없음.
- **distillation 아님.** teacher 흉내가 아니라 두 공간을 공동 정렬하는 contrastive. 계보: CLIP(2021), DSSM/two-tower(Yi et al. 2019).
- 님 팀 two-tower가 쓰는 in-batch softmax+logQ를 그대로 재사용 → 사실상 "인코더만 얼린 mini two-tower".

### 스펙트럼 요약

| | 학습 대상 | 구매 반영 | cold-start | 비용 |
|---|---|---|---|---|
| item head 재사용 | 없음(0) | 간접 | 없음 | 0 |
| A. distillation 정렬 | W 하나 | 간접 | 없음 | 소 |
| B. contrastive 정렬 | W 하나 | **직접** | 없음 | 소~중 |
| ~~전체 fine-tuning~~ | tower 전체 | 직접 | **치명** | 대 |

---

## 5. 학습은 어떻게 돌리나 — two-tower와 "같이" 아님, "바로 뒤에"

**공동 학습(joint) 금지.** two-tower loss에 event loss를 얹어 함께 backprop하면 공유 파라미터(user tower)가 event 신호에 딸려 움직여 **주력 태스크 회귀**. 그래서 decouple:

```
[1단계] two-tower 학습(기존 그대로) → user_emb, item_emb, item head 산출 → freeze
                                              │
[2단계] 그 산출물을 얼린 재료로 소비하는 별도 학습 → W만 산출 (수분, 소형 job)
```

**운영 커플링 주의:** `u`를 특정 two-tower 버전에서 얼려 쓰므로, two-tower 재학습으로 공간이 회전하면 **W도 재학습**해야 정합 유지. W가 작아 싸고, two-tower train 직후 2단계를 이어 붙이면 자동 동기화(joint 아님, **sequential**).

**추론(daily candidate_retrieval):** `기획전명 → GTE → W → e_event → u·e_event`를 scorer.py의 event 분기에 pooling 대체/보완으로 삽입.

---

## 6. 님 직관(3 예시) 매핑 — 되는 것/주의할 것

| 기획전 예시 | 판정 | 이유 |
|---|---|---|
| "당충전 아이스크림 특가전" → 아이스크림 관심 유저 | ✅ 최적 | GTE가 아이스크림 semantic 잡음 → projection이 아이스크림 구매 유저 근처로 |
| "그녀의빵공장 브랜드 특가전" → 브랜드 관심 유저 | ⚠️ 조건부 | 고유명사/신생 브랜드는 GTE가 semantic 약할 수 있음(텍스트 임베딩 한계) |
| "축산 복날 특가전" → 복날 상품 **검색** 유저 | ❌ 이 부분만 안 됨 | user_emb는 **구매 시퀀스** 기반이지 검색 로그가 아님. "복날 semantic↔복날 **구매**자"는 되나 "검색 유저"는 별개 과제(user feature에 검색 시퀀스 추가 필요) |

+ 슬러그 기획전(`w76cyzj1`)은 텍스트가 없어 미적용 → pooling fallback. + 텍스트 클리닝 필수(날짜·`[마켓][특가전]`·`(하나카드)`·"외 N종" 제거, 날짜는 고빈도 노이즈라 latch 위험).

---

## 7. 우선순위 & 하이브리드 (pooling과 배타 아님)

pooling="실물 상품 적합도", 이름 임베딩="테마 적합도" → 서로 다른 축이라 **결합**이 자연스럽다:

```
event_score = α · pool(멤버 코사인) + β · (u · e_name)
```

- 대형 기획전이 pooling 점수를 독식해도 이름 semantic은 유저마다 다른 테마로 분산 → §7의 96% 쏠림(diversity 붕괴) 완화 기대.

**실무 순서 (전부 GPU 재학습 0, 오프라인 시작):**
0. ~~**`u · normalize(centroid)` 를 §7 표에 먼저 추가**~~ → **실제로 이 항목이 `mean_norm`으로 정식화되어 개선의 본선이 되었다(2026-08-05).** A안의 상한이자 P0의 스케일 파괴만 제거한 비교군이라, A를 학습할 이유 자체를 없앴다. 현재 상태: `scorer.py` `mean_norm` 분기 + `config.yaml` **미구현**, floor 0.10→0.15 권고. 아래 1~4는 기각된 이름 축 경로이므로 실행하지 않는다
1. 기획전명 클리닝 → GTE → **기존 item head 통과**(학습 0) → `e_name` 생성
2. 노트북 같은 유저셋에 `u·e_name` top1 재스코어 → diversity(eff_n)·hit@1을 §7 표에 한 줄 추가 ← **가설 검증 최단 경로.** 0번과 결과가 비슷하면 "GTE가 결국 멤버 평균과 같은 정보만 준다"는 뜻이라 2안 전체를 재검토
3. 부족하면 A(distillation) → 그래도 부족하면 B(구매 지도)
4. 하이브리드 `α·pool + β·name` sweep → RB eff_n 12.9 근접도 확인

---

## 8. 참고 자료

**A(distillation/embedding regression) — 님 아이디어와 가장 정확히 일치:**
- van den Oord et al., "Deep content-based music recommendation" (NeurIPS 2013) — CF latent factor를 먼저 학습, **content(오디오)로부터 그 factor를 회귀 예측**해 cold-start 해결. 딱 한 편이면 이것.
  https://paperswithcode.com/paper/deep-content-based-music-recommendation
- DropoutNet: Addressing Cold Start (NeurIPS 2017) — dropout으로 "CF 임베딩 없는 cold 상황"을 학습 시 강제, content만으로 같은 공간 벡터 산출.
  https://papers.nips.cc/paper/7081-dropoutnet-addressing-cold-start-in-recommender-systems

**B(contrastive alignment):**
- CLIP, Radford et al. (2021, arXiv:2103.00020) — 두 인코더 출력을 **projection + 대조손실**로 공동 공간 정렬. B와 동일 메커니즘.
  https://arxiv.org/pdf/2103.00020

**팀 맥락:**
- Yi et al., "Sampling-Bias-Corrected Neural Modeling for Large Corpus Item Recommendations" (Google, RecSys 2019) — 팀 two-tower의 in-batch softmax+logQ 출처. B의 loss로 재사용.

**읽는 순서:** van den Oord 2013(A) → CLIP(B).

---

## 일반화 교훈

- **distillation(A) ≠ contrastive alignment(B).** A는 teacher 임베딩 재현(구매 간접), B는 두 공간 공동 정렬(구매 직접). 공통 뼈대는 "frozen encoder + 얇은 층(linear probe/adapter)".
- **cold-start를 없애는 건 라벨 유무가 아니라 "범용 매핑을 배우냐"다.** 범용 인코더(GTE) 위에 얇은 정렬 층만 학습하면, 처음 보는 입력에도 전이된다.
- **학습(fine-tuning) 손대기 전에 추론 연산 결함(pooling)부터 배제** → 그래도 남는 진짜 갭(테마 semantic)만 최소 리스크로 학습(경량 projection).
- **학습 방식을 고르기 전에 "그 방식의 target이 무엇인지"로 상한을 먼저 계산하라.** target이 기존 baseline의 변형이면(A안 target = 정규화된 centroid), 학습을 아무리 잘해도 그 baseline을 못 넘는다. **상한이 학습 없이 계산 가능하면 그것을 먼저 측정**해서 착수 여부를 판단한다.
- **텍스트 임베딩의 커버리지를 "그 단어가 상품명에 있나"로 판단하지 말 것** — 인코더 입력 필드 구성을 먼저 확인해야 한다(여기선 카테고리·브랜드가 이미 입력에 포함).

## 연결
- 선행: `recsys_20260721_event-embedding-pooling.md` (pooling 결함 진단, P0~P2 로드맵)
- 관련: `recsys_20260429_twotower-user-tower.md`, `recsys_20260414_contentembv2-architecture.md`(GTE item tower)
- work-log: `marketing-personalization/project.md` (candidate_retrieval event 캠페인)
