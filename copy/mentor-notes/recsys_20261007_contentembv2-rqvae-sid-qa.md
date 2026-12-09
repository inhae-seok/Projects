# contentembv2 Q&A — RQ-VAE·코드북·SID · 출처(TIGER/LC-Rec) · 성능 측정 · 개선 포인트

> 작성일: 2026-10-07
> 맥락: 범용 임베딩 문서를 읽으며 contentembv2의 RVQ·SID를 질의응답으로 정리
> 코드 기준: `origin/main` `src/projects/contentembv2/scripts/{model,layers,trainer,infer}.py`, `configs/config.yaml`, `airflow/monitor.py`
> 근거 문서: `work-log/recommendation/output/20260414_contentembv2/`(20260421 분석·20260422 weights 실험·20260514 prod 검증·20260908 커버리지 확대) · `work-log/recommendation/context/contentembv2-arch-review.md`
> 선행 노트: `recsys_20260414_contentembv2-architecture.md`(구조·train/infer 분리·category loss·재학습 주기) · `recsys_20260429_collabembv1-rvq-input.md`
> 표기: **[기록]** 문서 / **[실측]** 코드·외부 레포 직접 확인 / **[추론]** 근거 미확인
> 정리본: [RQ-VAE · RVQ · 코드북 · Semantic ID](../docs/concepts/recsys_20261207_rqvae-semantic-id.md)

---

## 1. 전체 구조 — 하나의 RQ-VAE

```
상품 텍스트 4필드 → GTE-multilingual-base(고정) → 768 × 4 = 3072
[Encoder] 3072 → 2048 → 1024 → 512 → 256 → 128 → 64 → 32 → 16
   x_e (16) ──→ ★ 저장: 연속 임베딩 (pgvector item_dim=16, rankerv1이 사용)
   │     └→ [카테고리 분류 헤드] 대/중/소
[RVQ] 4단 × 256 코드 → ★ 저장: SID 4자리
   x_q = c1+c2+c3+c4 (16)
[Decoder] 16 → … → 3072  (원래 GTE 입력 복원)
```

| loss | 내용 | 가중치 [실측 config] |
|---|---|---|
| 복원 | decoder 출력 vs 3072 입력 (MSE) | 1.0 |
| RVQ | codebook loss + 0.25 × commitment loss (4단 평균) | 1.0 (`quant_loss_weight`) |
| 카테고리 | `x_e`로 대/중/소 분류, 가중치 0.05/0.25/2.0 | 0.1 (`catg_loss_weight`) |

- **decoder는 `x_e`가 아니라 양자화된 `x_q`를 복원한다** [실측] → RVQ는 오토인코더 옆의 별도 작업이 아니라 **encoder–decoder 사이의 병목**. 전체가 하나의 RQ-VAE.
- 저장되는 16차원은 **양자화 전 `x_e`** (`get_embeddings`), SID는 `get_indices(use_sk=False)` [실측].

## 2. RVQ — 잔차를 단계별로 코드화

```python
residual = x
for quantizer in self.vq_layers:          # 4단
    x_res, loss, indices = quantizer(residual)   # 가장 가까운 코드 벡터
    residual = residual - x_res                  # 남은 잔차를 다음 단으로
    x_q = x_q + x_res
```

- 직관: 주소를 시 → 구 → 동 → 번지로 좁혀 가기. 1단은 굵은 군집, 뒤로 갈수록 미세한 보정.
- **forward 안에서 잔차가 줄어드는 건 구조 자체**다. 학습이 하는 일은 4단 합 `x_q`가 `x_e`에 가깝도록 **코드북과 encoder를 함께 조정**하는 것.

## 3. 코드북은 어떻게 만들어지나

코드북 = `nn.Embedding(256, 16)` × 4단 (16차원 벡터 256개짜리 학습 가능한 표).

| 단계 | 내용 [실측] |
|---|---|
| ① 초기화 | `kmeans_init: true` — 학습 첫 forward에서 그 단 입력(1단 `x_e`, 2단부터 잔차)으로 sklearn KMeans(256군집, 100회) → 중심점이 초기값. **첫 배치 1024개만 사용**(군집당 평균 4개 → 초기값이 거칠 수 있음) |
| ② 학습 | `codebook_loss = MSE(x_q, x.detach())` → 코드 벡터를 배정된 입력의 중심으로 이동(온라인 k-means와 유사) / `commitment_loss = MSE(x_q.detach(), x)`, β=0.25 → encoder 출력을 코드 근처에 붙잡음 |
| ③ gradient 전달 | straight-through: `x_q = x + (x_q - x).detach()` — argmin은 미분 불가라 backward에서 gradient를 그대로 통과 |
| ④ 균등 배정 | `sk_epsilons: [0, 0, 0, 0.003]` — **4단만 학습 중 Sinkhorn**으로 256개 코드를 고르게 사용(충돌 감소 목적 [추론]). 추론·검증은 argmin |

### "2단부터 코드북 = 앞 단 잔차들의 중심점"인가 → 기본적으로 맞다. 단 세 가지 차이
1. **공유 코드북** — 2단 코드북은 1단 군집마다 따로 있지 않고 **모든 잔차를 함께 군집화**한 256개 하나. 2단 코드 5번 = "1단 37번의 하위 군집"이 아니라 **어느 1단에서 왔든 같은 잔차 방향**. → **SID는 엄밀한 트리가 아니다** (계층 k-means라면 256×256개 코드북)
2. **대상이 움직인다** — 잔차는 encoder와 앞 단 코드북으로 정해지고 둘 다 학습 중 바뀜. 군집화할 공간과 중심점을 함께 학습
3. **4단은 최근접 배정이 아니다** — 학습 중 Sinkhorn 균등 배정 → 순수 Voronoi 중심이 아님

## 4. RVQ를 빼면 16차원 임베딩도 달라진다

"RQ-VAE는 SID 생성 목적이니 빼도 임베딩 성능은 같다"는 **성립하지 않는다**. RVQ가 `x_e`를 바꾸는 경로:

| 경로 | 영향 |
|---|---|
| 복원 gradient가 양자화를 거쳐 옴 | "양자화 후에도 복원 잘 되는" `x_e`를 학습 — 양자화 없는 해와 다름 |
| commitment loss | `x_e`를 코드 벡터 쪽으로 당김 → 군집 형태로 모이는 압력 |
| 정보 병목 | 256⁴ 조합으로 제한 → 중요한 정보 우선 압축 |

- 빼면 [추론]: 복원·미세 유사도는 좋아질 수 있고, 군집 구조·카테고리 구분은 약해질 수 있다. **RVQ ablation 기록 없음.** 판정은 사용처(rankerv1) 기준으로 해야 한다.
- 대안 설계: ① 오토인코더만 학습해 `x_e` 확정 → ② 고정된 `x_e`에 RVQ를 따로 적용(2단계). 임베딩은 양자화 영향을 안 받지만 SID가 복원 목적과 분리된다.

## 5. 출처 — TIGER 계열, 구현은 LC-Rec

- **[기록]** 코드 docstring의 참고 문헌은 **SoundStream**(RVQ 원조)뿐. work-log의 "TIGER 설계를 따름"은 인수인계 분석 시점의 추론(원 작성자 기록 없음).
- **[실측] LC-Rec(ICDE 2024, `RUCAIBox/LC-Rec` `index/models/`)과 코드 대조**

| 항목 | LC-Rec | contentembv2 |
|---|---|---|
| `VectorQuantizer` 인자 | `n_e, e_dim, beta=0.25, kmeans_init, kmeans_iters, sk_epsilon, sk_iters` | 동일 |
| `center_distance_for_constraint` | 있음 | 동일 |
| `RQVAE` 인자 | `in_dim, num_emb_list, e_dim, layers, dropout_prob, bn, loss_type, quant_loss_weight, beta, kmeans_init, kmeans_iters, sk_epsilons, sk_iters` | 동일 (+카테고리) |
| 기본값 | `kmeans_iters=100, sk_iters=50, lr=1e-3, epochs=5000, beta=0.25` | 동일 |
| encoder 층 | `[2048,1024,512,256,128,64]` | + `32` |
| `e_dim` / 코드북 / `bn` | 32 / 3×256 / False | 16 / 4×256 / True |

- 계보: SoundStream(2021) → RQ-VAE(Lee et al., CVPR 2022) → **TIGER**(Rajput et al., NeurIPS 2023, 상품 텍스트→RQ-VAE→SID→생성형 검색) → **LC-Rec**(Zheng et al., ICDE 2024, SID를 LLM 추천에 활용·구현 공개) → contentembv2(+카테고리 헤드)
- SID 충돌 처리: TIGER는 충돌 상품에 구분 토큰을 덧붙임 / LC-Rec·contentembv2는 **마지막 단 Sinkhorn**. (LC-Rec 논문의 uniform semantic mapping 설명은 기억 기반 — 인용 시 원문 확인)
- 소개 시 표현: "TIGER의 RQ-VAE 기반 SID 생성 방식을 따르며, LC-Rec 공개 구현을 기반으로 카테고리 분류 loss를 추가했다"
- `contentembv2-arch-review.md` §2에 반영 완료(2026-10-07)

## 6. SID 개념과 활용

**SID = 4단에서 고른 코드 번호 4개의 묶음** — 상품을 의미가 담긴 짧은 코드로, **단어(토큰)처럼** 다룰 수 있게 한다(토큰 수 256×4=1,024로 고정).

| | 상품 ID | 임베딩(16) | SID |
|---|---|---|---|
| 형태 | 정수 1개 | 실수 16개 | 정수 4개 |
| 의미 | 없음 | 연속 유사도 | 이산·계층적 유사도 |
| 신규 상품 | 정보 없음 | 즉시 | 즉시 |

### 실측 성질 [기록 · prod 2026-05-14, 9/11 재학습 이전]
| 단 | 서로 다른 조합 | 충돌률 |
|---|---|---|
| 1자리 | 256 | 100% |
| 2자리 | 25,266 | 92.98% |
| 3자리 | 74,663 | 55.01% |
| 4자리 | 96,571 | 30.71% |
- 1자리 ≈ 소카테고리(GTE 입력의 카테고리 문자열 + 카테고리 loss). 4자리도 고유하지 않다.

### 활용
| 용도 | 상태 |
|---|---|
| 행동 시퀀스 토큰 (Two-Tower User Tower, collabembv1) — 단별 임베딩 합산 = RVQ 복원과 같은 구조, 비슷한 상품 간 패턴 전이 | 사용 중 |
| 상품 피처 (Two-Tower Item Tower) | 사용 중 |
| 생성형 검색 — 다음 상품 SID를 한 자리씩 생성(256지선다 × 4). LLM 어휘에 SID 토큰 추가(LC-Rec) | 장기 로드맵. **선행: 고유성 처리** |
| 다양성 제어(같은 앞자리 개수 제한)·중복 제거(4자리 동일) | 후보 |
| prefix 묶음으로 후보군·신규 상품 연결 | 후보 |
| 유저 취향 프로필(SID 앞자리 분포) → 세그먼트·타겟팅 | 후보 |

### 주의
| 성질 | 영향 |
|---|---|
| **재학습하면 바뀐다** | 9/16 dev에서 학습·추론 코드북 불일치로 일치율 0.25% [기록] → 코드북 버전 고정 필수 |
| 엄밀한 트리 아님 | 앞자리 묶음은 1~2자리 정도까지 의미 |
| 고유하지 않음 | 상품 ID 대체 불가 |
| 텍스트 기반 의미 | "같이 사는 상품"이 아니라 "비슷하게 설명된 상품" |

## 7. 성능 측정 방식

**구조적(내재) 지표만 쓰고 하류 성능은 직접 잰 적 없다.**

| 지표 | 정의 |
|---|---|
| Coverage | 대상 상품 중 임베딩 저장 비율 |
| Collision Rate | 다른 상품이 같은 SID 4자리를 갖는 비율. **정의 2종** — MLflow `(N − unique)/N` vs 충돌 그룹 참여 비율 (5/14 prod: 13.86% vs 22.75%) |
| CR 보정 후 | 같은 상품명 옵션·색상 변형 제거 |
| 단별 CR 단조 감소 | RVQ 각 단이 구분을 더하는가 |
| 코드북 활용률 | 256개 중 사용 수 |
| 카테고리 purity | SID1 버킷 내 최다 카테고리 비율 |
| 엔트로피·gini·응집도·카테고리별 ΔCR·loss | 분포·쏠림·국소 붕괴·수렴 |

| 시점 | 방식 |
|---|---|
| 학습 중 | `trainer.py` — **CR 최저 체크포인트 선택**. 검증은 `use_sk=False`라 추론과 측정 방식 일치 [실측] |
| 매일 | `monitor.py` → BQ `contentemb_quality_metrics` + Slack (coverage, CR raw/보정, SID1 purity) |
| 주요 변경 | 검증 노트북 일괄 판정 |

이력 [기록]: 04-21 구조 분석 / 04-22 `category_weights` 실험(기존 `[0.05,0.25,2.0]` 유지) / 05-14 prod 첫 검증(Coverage 99.4% vs v1 50.8%, CR 보정 22.75%) / 09-11 커버리지 확대 9항목 전부 통과(CR 16.36%, SID1 활용 256/256, 진열 대카테고리 purity 0.966, Coverage 100% 193,476개)

### 한계
1. **[기록] CR 25% 임계값·CR 기준 체크포인트 선택이 하류 recall과 연결된다는 근거 없음**
2. **[추론] purity는 구조상 높게 나오기 쉽다** — GTE 입력에 카테고리 문자열 + 카테고리 loss
3. 16차원 연속 임베딩 자체는 거의 평가 안 함. rankerv1 v1→v2 평가는 지표 NaN(백로그 #19)

## 8. 개선 포인트 (우선순위)

| 순위 | 항목 | 근거 | 비용 |
|---|---|---|---|
| **P0-1** | **하류 지표 만들기** — 임베딩 최근접 상품 중 실제 함께 구매·조회 비율. CR·purity와 같은 방향인지 확인. **나머지 모든 개선의 전제** | 기록(9/08 남은 과제) | 낮음 |
| P0-2 | 체크포인트 선택 기준을 하류 지표로 | 추론 | 낮음 |
| P1-3 | **SID 버전 고정** — 학습 코드북 버전 저장·추론 강제, 이전 코드북 warm start | 기록(9/16 사고) | 중간 |
| P1-4 | dev 설정 버그 — `overrides.dev` `epochs` 미적용 | 기록 | 낮음 |
| 점검 | k-means 초기화 표본 확대(첫 배치 1024 → 수만) | 실측 | 낮음 |
| 점검 | CR 보정 로직 날짜·옵션 패턴 정규화 | 기록 | 낮음 |
| 점검 | Python 3.8 이미지 전환(백로그 #15, contentembv2 앞순위 권장) | 기록 | 중간 |
| P2-8 | **카테고리 중복 해소** — SID1≈소카테고리인데 item tower는 카테고리를 별도 피처로 받음. 텍스트에서 카테고리 빼거나 비중 축소 후 비교 | 기록+추론 | 중간 |
| P2-9 | **협업 신호 추가** — 함께 구매 상품을 가깝게 하는 보조 loss (LETTER, CIKM 2024 계열 — 원문 확인 필요). 콜드 스타트 강점 유지 확인 | 추론 | 높음 |
| P2-10 | 생성형 검색용 SID 고유성 — 충돌 상품에 구분 자리(TIGER 방식) | 기록(CR 16~22%) | 중간 |
| P2-11 | 이미지 입력 추가(신선·패션) | 추론 | 높음 |

**하지 않아도 되는 것** [기록]: 코드북 확대(조합 42.9억 중 15만 사용 — 포화 아님, Two-Tower `N_SID = 257` 하드코딩 연쇄 수정) / 하이퍼파라미터 튜닝(목표 지표 부재).

## 연결
- 구조 기초: `recsys_20260414_contentembv2-architecture.md`
- collabembv1의 RVQ(SID) 입력: `recsys_20260429_collabembv1-rvq-input.md`
- Two-Tower의 SID 사용(시퀀스·Item Tower): `recsys_20261007_twotower-negatives-gate-fusion-qa.md` §1
