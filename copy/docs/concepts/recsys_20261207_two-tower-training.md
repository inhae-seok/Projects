# Two-Tower 학습 기법 — user tower 설계 · in-batch softmax/Log-Q · negative · gated fusion · two-stage

> 정리일: 2026-12-07
> 원재료: [User Tower 설계](../../mentor-notes/recsys_20260429_twotower-user-tower.md) · [Gate Fusion·Two-stage](../../mentor-notes/recsys_20260612_gate-fusion-twostage.md) · [학습·융합 기법](../../mentor-notes/recsys_20260703_twotower-training-fusion.md) · [HNM·Two-stage Q&A](../../mentor-notes/recsys_20261007_twotower-hnm-twostage-qa.md) · [Negative·Gate Q&A](../../mentor-notes/recsys_20261007_twotower-negatives-gate-fusion-qa.md) · [임베딩 공유 검토](../../mentor-notes/recsys_20261207_twotower-shared-embedding.md) · [cold 클릭 누락 버그](../../mentor-notes/recsys_20260613_twotower-cold-click-path.md)

## 한 줄 요약

유저·아이템을 각자의 타워로 벡터화하고 **배치 안 다른 정답을 negative로 쓰는 softmax(+Log-Q 보정)** 로 학습한다. negative 구성·인기 편향·입력 채널 융합·학습 순서가 성능을 좌우하며, 각 장치는 "그 문제가 실제로 있는지" 확인한 뒤 적용해야 한다.

## 개념

### 1. User Tower — 데이터 구조에 맞는 inductive bias

| 입력 | 성격 | 인코더 |
|---|---|---|
| 구매·조회 시퀀스 | 순서 있는 시계열 — "어떤 순서로 무엇을 봤나" | Transformer(self-attention, CLS 토큰으로 요약) |
| 프로필·집계 피처 | 순서 없는 정적 속성 — "어떤 사람인가" | MLP (attention 걸 관계가 없음) |

두 브랜치 출력을 Fusion MLP로 합치고 L2 정규화해 유저 벡터 하나를 만든다.

**타임스탬프 기반 positional encoding**
- 표준 PE는 위치 인덱스(1번째, 2번째…)만 인코딩 → "1일 전"과 "50일 전"이 같은 위치가 될 수 있어 시간 정보가 사라진다.
- 대신 **현재로부터 경과 시간** Δt를 `log1p`로 압축해 sin/cos 입력으로 쓴다 (간격이 1일~수백일로 비선형이라 log 압축).
- 주의: "이벤트 간 간격"이 아니라 "현재 기준 절대 시점"이다. 현재로부터 비슷한 시점의 이벤트끼리 강하게 attend한다.

**Positive pair 구성** — 구매 이벤트를 기준점으로 잘라 `컨텍스트 = 구매 직전까지의 이벤트`, `타겟 = 그 구매 아이템`. "현재 맥락에서 다음에 살 아이템"을 학습.

### 2. In-batch sampled softmax

이상적 목표는 전체 카탈로그 softmax지만 분모 계산이 불가능하다. 대신 **같은 배치의 다른 유저 정답을 negative로 재사용**한다.

```
z_ij = ⟨u_i, v_j⟩ / τ − log q_j          # Log-Q 보정 포함
ℓ_i  = −log( exp(z_ii) / Σ_j exp(z_ij) )  # 행 단위 CE, labels = arange(B)
L    = Σ_i w_i ℓ_i / Σ_i w_i              # (선택) sample weight
```

- B×B 로짓 행렬에서 **대각선 = 정답, 나머지 = negative**. 배치 크기 B면 유저당 B−1개 negative가 공짜로 생긴다.
- graded label·특정 구매 가중 같은 변형은 같은 loss에 sample weight `w`를 얹는 형태다.
- **negative 분포 = 정답 분포 = 구매 빈도 분포.** 인기 아이템일수록 배치에 자주 등장해 negative로 과다 추출된다 — 설계 의도가 아니라 배치 구성의 부작용.
- **gradient**: 정답 로짓 `p_ii − 1`, negative 로짓 `p_ij`. 모델이 헷갈려하는(p 큰) negative일수록 강하게 밀어낸다 → hard negative를 따로 고르지 않아도 softmax가 자동 가중.
- **내적의 의미**: Log-Q로 보정하면 수렴 시 대략 `s(u,v)/τ ≈ log P(v|u) + c(u)`. 같은 유저 안 아이템 순위 비교는 가능하지만, 유저 간 점수 비교나 보정된 절대 확률(예: 발송 임계값)로는 쓸 수 없다 → 필요하면 calibration(Platt·isotonic)이나 랭커 출력 사용.

| negative 방식 | 분포 | 특징 |
|---|---|---|
| In-batch | 구매 빈도 비례 | 공짜. 인기 편향 → Log-Q 필요 |
| 균등 무작위 | 전체 균등 | 편향 없지만 쉬운 negative 위주, 추가 비용 |
| Mixed Negative Sampling | 혼합 | 두 방식의 절충 |

### 3. Log-Q correction — "희귀 우대"가 아니라 "인기 과벌 상쇄"

`q_j` = 학습 쌍에서 아이템 j가 정답으로 나온 비율. 로짓에서 `log q_j`를 뺀다 (Yi et al., 2019).

| | 인기 아이템 (q 큼) | 희귀 아이템 (q 작음) |
|---|---|---|
| negative로 등장 | 자주 | 드물게 |
| `−log q` 가산 | 작음 | 큼 |
| 누적 압력 | 균형 | 균형 |

- 핵심은 **"등장 빈도 × 1회당 세기"의 균형** → 전체 softmax의 unbiased 근사.
- 희귀 정답을 맞히면 loss가 더 줄어드는 건 기계적으로 맞지만, 효과는 인기 아이템이 부당하게 깎이는 걸 되돌리는 것.
- **학습 때만** 적용. 서빙은 보정 없는 내적.

### 4. L2 정규화와 temperature

- L2 정규화 → 내적 = 코사인 유사도(−1~1). 인기 아이템 벡터를 길게 늘려 모든 유저와 내적을 키우는 꼼수를 차단.
- 범위가 좁으므로 1보다 작은 τ로 나눠 넓힌다(τ가 작을수록 logit 범위가 1/τ배로 커짐) → softmax가 날카로워져 positive–negative 격차를 강하게 벌림. τ가 크면 softmax가 부드러워 학습 신호가 약해진다.
- 랜덤 기준선 loss = log(B) (배치 B지선다). τ나 후보 수가 다르면 loss 값끼리 직접 비교할 수 없다.

### 5. Negative 확장과 Hard Negative Mining

**easy vs hard**: easy는 취향과 무관해 이미 점수가 낮은 아이템(학습 신호 작음), hard는 정답과 헷갈릴 만큼 비슷한 아이템(결정 경계 근처, 정밀도↑).

| 기법 | negative를 어떻게 얻나 | 성격 |
|---|---|---|
| **Cross-Batch Negative Sampling** (Wang et al., 2021) | FIFO 큐(원형 버퍼)에 이전 배치 아이템 벡터를 쌓아 in-batch에 추가 | 풀 확장. hard를 **고르지 않고** 섞일 확률만 높임, 강조는 softmax에 맡김 |
| MoCo식 큐 (He et al., 2020) | 위와 같은 큐 + momentum encoder | momentum encoder는 **staleness 대책**(false negative 대책 아님) |
| **진짜 HNM** — ANN 기반(ANCE 등) | 현재 모델로 Top-K 검색 → 정답 제외 나머지 | 직접 선별 |
| 배치 내 선별 | 배치에서 유사도 최상위 몇 개에 큰 가중 | 직접 선별 |
| 도메인 규칙 | 같은 소카테고리 다른 상품, 노출됐는데 안 산 상품 | 직접 선별 |

**큐 방식의 구조적 부작용**
1. **인기 아이템 복사본 누적 → false negative**: 큐는 구매 순으로 채워져 인기 아이템이 여러 개 상주한다. 유저의 정답과 같은 아이템 복사본이 negative로 계산돼 "가까워져라/멀어져라"를 동시에 가르친다. 큐에 Log-Q를 적용하지 않으면 in-batch에서 상쇄했던 인기 편향이 되살아난다.
2. **staleness**: 큐 벡터는 과거 스텝 item tower 출력이며 갱신되지 않는다.
3. **gradient 편중**: 큐는 `detach()` 상태라 user tower만 움직인다 → 잘못된 신호를 user tower가 전부 떠안음.
4. **val loss 비교 불가**: 후보 수(B+Q)·τ가 다르면 loss 척도가 달라진다 → 판정은 recall 같은 랭킹 지표로.

**false negative 완화**
- **상품 ID 마스킹** — 같은 아이템 칸의 로짓을 −∞로(softmax 분모에서 제외). 큐뿐 아니라 **배치 내 중복 정답**에도 필요하다(TensorFlow Recommenders의 `remove_accidental_hits`와 같은 기능).
- 유저 구매 이력 마스킹(비용 큼), 큐에도 Log-Q 적용 또는 큐 내 중복 제거.
- 직접 선별할수록 위험이 커진다 — "가까운데 정답 아님" = "좋아하지만 이번엔 안 샀을 뿐"일 수 있다. 실무 예: Facebook EBR(Huang et al., 2020)은 Top-K 최상위를 일부러 피하고 중간 순위를 hard negative로 쓴다. 반복 구매가 많은 도메인일수록 중요.
- 의미적 충돌 후속 연구: Debiased Contrastive Learning, False Negative Cancellation, Supervised Contrastive. RocketQA 등은 denoised hard negative 사용.
- MoCo(이미지)에서 덜 문제였던 이유: 이미지마다 고유해 동일 대상 중복이 데이터 구조상 거의 없고, 클래스 분포가 고르다. 추천은 소수 인기 아이템이 다수 유저의 공통 정답이라 편향이 극단적이다.

> (원 노트 표기) 논문 세부 수치·내용은 기억 기반이 섞여 있어 인용 시 원문 대조 필요.

### 6. Dual-sequence + gated fusion

**문제**: 강하고 희소한 신호(구매)와 약하고 노이즈 많은 신호(클릭)를 한 시퀀스에 섞으면 Transformer가 약한 신호에 휩쓸려 강한 신호가 희석된다.

**dual-sequence**: 채널별로 별도 Transformer·CLS로 인코딩(attention 점유 방지). 아이템 코드 임베딩 같은 하위 표현은 채널 간 공유 가능.

**fusion 방법 비교**

| 방법 | 수식 | 특징 |
|---|---|---|
| concat | `[a; b]` | 차원 증가 |
| 단순 평균 | `(a+b)/2` | 모든 유저 50:50 고정 |
| **gated sum** | `g·a + (1−g)·b`, `g = σ(MLP(gate_in))` | 유저당 스칼라 g를 동적으로 결정 |
| concat + projection | `[a | b | has_a | has_b]` → MLP | 출력 차원마다 다른 조합, 상쇄 없음 |

**gated sum의 요점**
- g는 **유저당 스칼라 1개**이며 "차원을 나눠 갖기"가 아니라 **모든 차원의 가중 평균**(두 물감을 섞는 것). gate MLP 입력에 두 채널 벡터를 concat해 넣어도 출력은 섞인 같은 차원.
- g에는 정답 라벨이 없다 → 추천 loss로 **end-to-end 학습**.
- **단일 채널은 gate를 거치지 않게 라우팅**: 둘 다 있으면 gated / 한쪽만 있으면 그 채널 그대로 / 둘 다 없으면 0 → 프로필 브랜치만. (단일 채널에 gate를 걸면 초기 bias 때문에 유일한 신호가 깎인다.)
- **bias 초기화로 출발점 제어**: 큰 양수 bias(σ(bias)가 1에 가깝도록)로 시작하면 기존 단일 채널 모델에 가까운 동작에서 출발.
- **gate 입력의 거칠기**: 채널 유무 플래그(0/1)만 주면 "구매 1건"과 "구매 다수"를 구분 못 해, 강한 채널이 충분할 때 약한 채널을 닫는 법을 배울 수 없다 → 채널 길이(`log1p(len)`) 같은 강도 신호를 추가. 단, g는 길이 규칙이 아니라 입력 전체(채널 벡터 내용 포함)로 산출된다.
- **약한 채널 최소 기여 보장/통제 옵션**: gate floor(`g = a + (1−a)·σ(...)`), residual(`out = a + α·(1−g)·b`, α 상한).

**가중합의 상쇄 위험** — 방향이 다른 두 벡터를 섞으면 길이가 줄고(반대 방향이면 0), g≈0.5일수록 심하다. 좌표계가 다르면 섞는 것 자체가 무의미. end-to-end 학습·공유 하위 임베딩·후속 비선형 MLP+L2로 완화될 수는 있다(추론). 확인 방법: `cos(a, b)` 분포, `‖out‖/‖a‖`를 g 구간별로, 차원별 gate 비교.

**처음 설계한다면** concat + 2층 MLP가 구조적으로 상쇄가 없고 유저별 동적 비중도 표현한다(원 노트 추론, YouTube DNN도 채널 벡터 concat → MLP). gate의 안전장치는 약한 채널 입력 가중치 0 초기화로, 해석성은 채널 제거 ablation으로 대체 가능. 다만 이미 검증된 구조를 교체하는 건 상쇄가 실제 문제인지 측정 후 결합부만 바꾼 ablation으로 판단.

### 7. Two-stage 학습 — "어느 축으로 나누나"가 전부

| 축 | 방식 | 겨냥한 문제 |
|---|---|---|
| 유저 축 | stage1: 신호 풍부한 유저(warm)만 → stage2: 신호 약한 유저(cold) 추가, 아주 작은 lr | cold가 warm 표현을 희석 |
| 채널 축 | stage1: 강한 채널만으로 학습 → stage2: 강한 채널 인코더 동결, 약한 채널 인코더 + gate만 학습 | 약한 채널이 강한 채널 표현을 오염 |

- 두 축은 **직교**한다. 유저 축으로 순서를 바꿔도 한 유저 안 채널 융합 구조는 그대로.
- 유저 축의 함정: stage2 lr을 아주 작게 하면 warm은 지키지만 **같은 이유로 cold도 못 배운다.** joint 학습에서는 cold 쌍이 처음부터 해당 브랜치를 형성한다.
- 채널 축 freeze는 "약한 채널 제거"가 아니라 "강한 채널 **표현 보호**" — 동결 후에도 `(1−g)·b`로 약한 채널은 최종 임베딩에 반영된다.
- stop-gradient로 약한 채널 학습을 격리하는 것도 같은 계열.

### 8. 타워 간 임베딩 공유 (Shared Item Embedding)

"아이템 코드(정수) 공유"와 "코드→벡터 임베딩 테이블 공유"는 다르다. 같은 코드를 입력받아도 테이블이 분리돼 있으면 타워 간 정렬은 loss로만 맞춰진다.

| 계보 | 기본 가정 | 임베딩 공유 |
|---|---|---|
| 검색·매칭형 Two-Tower (YouTube DNN 계열) | 유저·아이템은 이종 피처를 가진 별개 객체 | 없음 |
| 순차 추천 (SASRec·BERT4Rec 관례) | 유저 = 아이템 시퀀스, 아이템은 단일 공간 | 있음 |

- SASRec은 파라미터 감소·과적합 완화 목적으로 공유하며, **같은 임베딩은 비대칭 전이(A→B ≠ B→A) 표현이 어렵다**고 직접 지적하고 self-attention 비선형으로 보완한다.

| 공유 방법 | 내용 | 비용 |
|---|---|---|
| A. 코드 임베딩 테이블 공유 | 양 타워가 같은 코드 테이블 사용(+차원 투영) | 작음, 기대효과도 작음 |
| B. 텍스트 투영층 공유 | 아이템 쪽 텍스트 투영을 시퀀스 입력에도 적용 | 중간 |
| C. Item Tower 출력 투입 | 이력 아이템마다 Item Tower 통과 | 큼(end-to-end는 메모리 부담). 직전 모델 출력을 고정 피처로 조회하면 싸지만 gradient 없음 |

**장단점**
- 이점: 이력과 후보가 같은 공간 → "최근 본 것과 비슷한 후보"를 내적만으로 표현 / 아이템 표현에 학습 신호 집중(롱테일 유리, 추정) / 시퀀스에 콘텐츠 정보 반영(B·C).
- 리스크: **비대칭 관계 손실 → 재구매·유사상품 쏠림**(일반론, 미검증). 유저 벡터가 이력 아이템 벡터로 만들어지면 "이력 평균 근처"에 두기만 해도 이력 아이템 점수가 오르는 지름길이 생긴다. 분리 구조는 이 지름길이 없고 보완 관계(라면→김치)를 표현할 자유도가 있다. 완화책: 기본 표현은 공유하되 시퀀스 쪽에 별도 투영 head.
- 운영: 두 타워를 항상 함께 재학습하면 버전 불일치는 아니지만, **유저 인퍼런스의 입력 의존이 확대**된다(이력 아이템의 콘텐츠 피처 필요).
- 성공 기준: 재구매 recall만 오른 결과를 개선으로 읽지 말고 전체 recall + 신규 구매 recall + Novelty를 함께 본다.

## 언제 쓰나 / 함정

| 상황 | 쓸 것 | 함정 |
|---|---|---|
| 대규모 카탈로그 retrieval 학습 | in-batch softmax + Log-Q | 배치 내 동일 정답 중복 → false negative. 마스킹 없으면 영향 측정부터 |
| 더 많은/어려운 negative가 필요 | cross-batch 큐 또는 진짜 HNM | 큐 = 선별 아님. 인기 복사본 누적·큐 Log-Q 미적용 시 false negative. 직접 선별은 최상위를 피하고 정답·이력 마스킹 |
| 성격 다른 행동 신호 결합 | dual-sequence + fusion | 섞으면 희석. gated sum은 상쇄 위험, 단일 채널 라우팅 필수, gate 입력이 플래그뿐이면 강도 판단 불가 |
| 표현 보호가 필요 | 채널 축 two-stage / stop-gradient | 유저 축 two-stage는 다른 문제를 겨냥. 작은 lr은 보호와 학습을 함께 막음 |
| 이력–후보 공간 정렬 | 임베딩 공유(투영 head 포함) | 재구매·유사상품 쏠림, 유저 인퍼런스 입력 의존 확대 |

공통 교훈
- **문제가 실제로 있는지 먼저 확인하고 해결책을 적용한다** — 희석·false negative가 정말 생기는지 저비용 측정(배치당 중복 정답 비율, g 분포, 채널 벡터 cos) 먼저.
- **단일 변수 원칙**: 거의 공짜인 변경을 단독으로 먼저 돌린다. 동시 변경은 원인 분리가 안 돼 결국 재실험 → 더 느려진다.
- **세그먼트 지표 ≠ 입력 사용 보장**: "클릭 보유 유저 지표가 올랐다"가 "모델이 클릭을 입력으로 받는다"를 뜻하지 않는다. 입력 파이프라인을 코드로 확인해야 해석이 유효.
- 평가셋 세그먼트 비율이 모집단과 다르면 개선폭이 실제 서비스에서는 희석된다.
- 기법 이름은 구현으로 판정한다 — "HNM"이라 불렀어도 선별 단계가 없으면 negative 풀 확장이다.

## 우리 사례

- **User Tower 기본 구조** — 시퀀스는 Transformer(CLS, 경과 시간 log1p PE), 프로필·집계는 MLP로 분리하고 구매 기준 positive pair·in-batch softmax로 학습. → [User Tower 설계](../../mentor-notes/recsys_20260429_twotower-user-tower.md)
- **Loss 정식화·Log-Q·negative 직관** — 운영 loss는 행 방향 in-batch softmax + Log-Q + sample weight. 배치 내 동일 정답 마스킹이 없음(영향 미측정), train/val loss 가중 방식 차이로 척도가 엄밀히 같지 않음. 행동 시퀀스에 SID를 쓴 이유는 기록 없음(추론만). → [Negative·Gate Q&A](../../mentor-notes/recsys_20261007_twotower-negatives-gate-fusion-qa.md)
- **Exp 8 ("HNM")** — 실체는 FIFO 큐 기반 cross-batch negative였고 선별 단계 없음. 인기 상품 복사본 누적(큐 Log-Q 미적용)으로 false negative가 생겨 기각. 진짜 HNM은 미시도. → [HNM·Two-stage Q&A](../../mentor-notes/recsys_20261007_twotower-hnm-twostage-qa.md) · 초기 요약 [학습·융합 기법 §3](../../mentor-notes/recsys_20260703_twotower-training-fusion.md)
- **dual-sequence + gated fusion (Exp 12 계열)** — 클릭을 구매 시퀀스에 섞자 희석(Exp 10) → 채널 분리 + gate. warm 희석 진단은 "gate 입력이 0/1 플래그뿐" → 채널 길이 입력 추가로 회복(Exp 12-b, 단독 ablation은 없음). g 분포·상쇄 여부는 미측정. → [Gate Fusion·Two-stage](../../mentor-notes/recsys_20260612_gate-fusion-twostage.md) · [학습·융합 기법](../../mentor-notes/recsys_20260703_twotower-training-fusion.md)
- **cold 클릭 누락 버그** — 설계는 cold 클릭 사용이었으나 전처리 필터 copy-paste로 누락, 이후 복원(Exp 12-c). → [cold 클릭 누락 버그](../../mentor-notes/recsys_20260613_twotower-cold-click-path.md)
- **Two-stage** — 유저 축(Exp 2·9-A)은 기각: warm 이득 없이 cold 학습 실패, joint에서도 희석이 없었음. 채널 축은 gate 입력 강화로 warm이 회복돼 미실험. → [HNM·Two-stage Q&A §10](../../mentor-notes/recsys_20261007_twotower-hnm-twostage-qa.md)
- **임베딩 공유 검토** — 현재는 SID 코드만 공유, 임베딩 테이블은 타워별 분리(코드 주석의 "공유"는 User Tower 내부 채널 간). 공유 실험 이력 없음, 시도 시 B안(텍스트 투영층 공유) 우선. → [임베딩 공유 검토](../../mentor-notes/recsys_20261207_twotower-shared-embedding.md)

> ⚠️ 원본 간 불일치: Exp 8에 대해 0703 노트는 "큐를 줄이면 false negative는 줄지만 hard 효과도 사라짐"이라 쓰고, 1007 Q&A는 사후 분석 기록을 근거로 "큐를 줄여도 해결 안 됨"이라 쓴다. 기각 결론은 같으며 최신(1007)의 해석을 따랐다.
>
> ⚠️ 원본 간 불일치: gate 입력 강화안(0612)은 길이 2개 + recency를 제안했지만, 구현을 기술한 0703·1007 노트는 길이 2개만 추가된 것으로 기록한다(제안 vs 구현 차이).
>
> ⚠️ 원본 간 불일치: Item Tower 텍스트 입력 차원을 임베딩 공유 노트(1207)는 이전 값으로, Negative·Gate Q&A(1007)는 config 기준 현재 값으로 적고 "이전 값은 잔재"라고 정정했다. 수치는 원본 참조.
