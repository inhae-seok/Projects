# MMoE 구조 정리 + expert는 왜 서로 다른 전문가가 되나

> 작성일: 2026-11-04
> 맥락: ESMM·ESCM² 리뷰([ESMM·ESCM² 리뷰](./20261015_ESMM-ESCM2-paper-review.md) 2.3절 "backbone MMoE")를 읽다가 MMoE 구조를 질의. Gemini 정리본을 보완하고, "강제하는 장치가 없는데 expert가 어떻게 분화하나"를 정리
> 선행 노트: [MMoE 논문 리뷰](./20260119_MMoE-paper-review.md)(개요)
> 표기: **[기록]** 논문·2차 요약 근거 / **[추론]** 일반 원리에서 끌어낸 설명, 이 논문에서 측정된 것은 아님

---

## 0. 먼저: 이름이 같은 논문 두 편

| | **Multi-gate MoE** (이 노트) | **Multimodal Interaction Experts** |
|---|---|---|
| 논문 | Ma et al., Google, KDD 2018 | Yu et al., EMNLP 2024 ([arXiv 2311.09580](https://arxiv.org/pdf/2311.09580)) |
| 나누는 대상 | **task** (CTR / CVR) | **modality 상호작용** (redundancy / uniqueness / synergy) |
| expert 분화 | 데이터를 나누지 않음. 학습 중 gate가 **암묵적으로** 분배 | 단일 modality 예측 결과로 데이터를 **미리 나누고** expert별로 학습 |

ESCM²(SIGIR 2022)의 backbone은 Multi-gate MoE다. multimodal MMoE는 그보다 나중에 나왔다.

---

## 1. 구조 (CTR · CVR, expert 3개)

![MMoE 구조 — CTR·CVR, expert 3개](./20261104_MMoE-assets/mmoe-structure.png)

task $k \in \{\text{CTR}, \text{CVR}\}$, expert $n=3$개일 때:

$$
g^k(x) = \mathrm{softmax}(W_k\, x) \in \mathbb{R}^{n}, \qquad \sum_{i=1}^{n} g^k_i(x) = 1
$$

$$
z^k = \sum_{i=1}^{n} g^k_i(x)\, f_i(x), \qquad \hat{y}_k = h^k\!\left(z^k\right)
$$

$$
\mathcal{L} = w_{\text{CTR}}\, \mathcal{L}_{\text{CTR}} + w_{\text{CVR}}\, \mathcal{L}_{\text{CVR}}
\quad \text{(임베딩·expert·gate·tower를 한 번에 학습)}
$$

| 구성요소 | 개수 | 구조 | 입력 → 출력 | 공유 |
|---|---|---|---|---|
| 임베딩 | 1 | lookup 테이블 | 범주 ID → 벡터, concat해 x | 모든 task |
| **Expert f_i** | n (여기선 3) | MLP + ReLU **[기록]** | x → d차원 벡터. **모든 expert의 출력 차원이 같아야** 가중합이 된다 | 모든 task |
| **Gate g^k** | task 수 (2) | `softmax(W_gk · x)`, W_gk ∈ ℝ^{n×d} **[기록]** | **x** → 합이 1인 n개 가중치 (샘플마다 다름) | task 전용 |
| **Tower h^k** | task 수 (2) | MLP + 마지막 sigmoid | z^k → 확률 | task 전용 |

### 공유 범위로 본 MMoE의 위치 — 임베딩만 공유 vs Figure 1 (a)(b)(c)

차이는 **두 task가 어디까지 같은 파라미터를 쓰고, tower 입력 표현이 task마다 다른가**에 있다. 논문 Figure 1에는 임베딩이 그려져 있지 않지만, 넷 모두 임베딩은 공유한다.

| 구조 | 공유하는 것 | task 전용 | tower 입력 $z^k$ | task마다 표현이 다른가 |
|---|---|---|---|---|
| **임베딩만 공유** (ESMM 원형) | 임베딩 | 임베딩 위 **MLP 전체** | $\mathrm{emb}(x)$ → task별 MLP가 처음부터 따로 가공 | ✅ 완전히 따로 |
| **(a) Shared-Bottom** (= expert 1개) | 임베딩 + **하단 MLP $f$** | 작은 tower | $f(x)$ — 모든 task 동일 | ❌ 같음 |
| **(b) OMoE** (gate 1개를 모든 task가 공유) | 임베딩 + expert + **gate** | tower | $\sum_i g_i(x)\, f_i(x)$ — 모든 task 동일 | ❌ 같음 (샘플마다 섞는 비율만 다름) |
| **(c) MMoE** (task마다 gate) | 임베딩 + expert | **gate** + tower | $\sum_i g^k_i(x)\, f_i(x)$ | ✅ gate가 정하는 만큼 다름 |

단계별로 바뀌는 것:
- **임베딩만 공유 → (a)**: 공유 범위가 하단 MLP까지 넓어진다. 데이터가 적은 CVR이 CTR 표현을 더 빌려 쓰지만, task가 충돌하면 공유 하단이 어느 쪽에도 맞지 않는다(negative transfer)
- **(a) → (b)**: 하단을 expert 여럿으로 나누고 gate가 샘플마다 섞는다. 표현이 **입력에 따라** 달라지지만 모든 task가 **같은 표현**을 받으므로 task 충돌은 그대로다
- **(b) → (c)**: gate를 task마다 둬서 표현이 **task에 따라서도** 달라진다. 논문 기여의 핵심이 이 단계다

**MMoE는 양 끝을 흉내 낼 수 있다 [추론 — 구조상 성립, 실제 수렴은 데이터에 달림]**
- 두 gate가 같아지면 → (b)와 같다 (task가 비슷할 때)
- 각 gate가 서로 다른 expert 하나만 고르면(one-hot) → task마다 하단이 따로인 **임베딩만 공유** 구조와 같다 (task가 충돌할 때)

즉 MMoE는 "임베딩만 공유"와 "하단까지 공유" 사이의 적정 지점을 **데이터로 학습**한다. 개발 순서상 ESMM 원형(임베딩만 공유)을 먼저 두고 MMoE를 나중에 비교하면, **하단을 일부 공유해서 얻는 이득이 있는지**를 확인할 수 있다.

**[기록]** 논문 주장: task 간 상관이 낮을수록 MMoE의 우위가 커진다(synthetic 실험에서 상관을 조절해 확인).

---

## 2. Gemini 정리본에서 고친 것

| Gemini 원문 | 보완 |
|---|---|
| 그림에서 expert 출력이 gate로 들어감 | **gate 입력은 expert 출력이 아니라 x다.** gate는 "이 샘플을 보고" 비율을 정하고, expert 출력은 그 비율로 섞이기만 한다 |
| "f_1은 과거 행동 패턴, f_2는 아이템 유사도, f_3는 계절성으로 분화될 수 있다" | **보장되지 않는 비유다.** expert에 의미를 지정하는 장치가 없고, 원 논문도 expert별 역할을 측정하지 않았다(§4~6) |
| 임베딩 언급 없음 | 실무에서 x는 임베딩 concat이고, **임베딩 층은 모든 task가 공유**한다. 즉 MMoE 아래에는 공유 하단이 여전히 있다 |
| expert = "Deep MLP" | 원 논문 기준으로는 MLP + ReLU다. 깊이는 구현마다 다르다(1층인 경우도 흔하다) |
| 학습 방식 언급 없음 | task별 손실을 가중합해 **모든 구성요소를 동시에** 학습한다. expert를 따로 학습하는 단계는 없다 |
| gate가 하는 일 = 비율 결정 | 맞다. 덧붙이면 gate는 **선형 1층**이라 표현력이 작다. 비율을 정할 뿐 특징 추출은 하지 않는다 |

---

## 3. ESMM · ESCM²에 꽂으면

MMoE는 "tower가 받을 표현을 어떻게 만드느냐"를, ESMM·ESCM²는 "tower 출력을 어떻게 엮고 무엇에 맞춰 학습하느냐"를 정한다. 서로 다른 축이라 함께 쓸 수 있다.

MMoE가 만든 두 출력 $\hat{o} = h^{\text{CTR}}(z^{\text{CTR}})$, $\hat{r} = h^{\text{CVR}}(z^{\text{CVR}})$ 위에 ESMM·ESCM² 손실을 건다.

$$
\mathcal{L}_{\text{CTR}} = \mathrm{CE}(o,\, \hat{o}), \qquad
\mathcal{L}_{\text{CTCVR}} = \mathrm{CE}(o \cdot r,\; \hat{o} \cdot \hat{r}), \qquad
\underbrace{\mathcal{L}_{\text{CVR}} = \frac{o \cdot \mathrm{CE}(r,\, \hat{r})}{\hat{o}}}_{\text{ESCM}^2\text{-IPS만}}
$$

위 1장의 `L = w_CTR·L_CTR + w_CVR·L_CVR`이 ESMM에서는 CVR을 직접 학습하지 않고 **곱 ô·r̂로 학습**하는 형태로 바뀐다.

### 3-1. ESCM² backbone으로 쓸 때 — tower 3개면 gate도 3개

MMoE에서 "task"는 **자기 손실을 갖는 출력 head** 단위다. ESCM²-DR의 Imputation tower도 손실이 있으므로 task 하나로 취급한다.
→ **tower마다 gate를 하나씩 두고, 모든 gate가 같은 expert들을 공유**한다.

| 모드 | tower | gate |
|---|---|---|
| ESCM²-IPS | CTR, CVR | 2 |
| ESCM²-DR | CTR, CVR, **Imputation** | 3 |

**[실측]** PaddleRec 재현 구현(`models/multitask/escm2/net.py`·`dygraph_model.py`, 최종 커밋 2023-05-05 `0445177`). 저자 공식 코드는 아니다. 원문은 "backbone MMoE"라고만 적었다.

| 구성요소 | PaddleRec 구현 |
|---|---|
| 공유 임베딩 | 필드별 임베딩 sum pooling → concat (`concat_emb`) |
| Expert | 8개 (`config_bigdata.yaml`), 각 `Linear(→16) + ReLU` 1층 |
| Gate | `softmax(Linear(concat_emb))`. **`counterfact_mode == "DR"`이면 `gate_num = 3`**, 아니면 2 (config의 `gate_num` 값이 아니라 코드가 정함) |
| Tower | gate당 하나, `Linear(→8) + ReLU + Linear(→2) + softmax` |
| 1/pCTR 가중치 | **`stop_gradient = True`** — 가중치 경로로는 CTR tower에 gradient가 가지 않는다. 상한 15로 clip |

각 tower의 손실과 학습 샘플:

| tower | 걸리는 손실 | 학습 샘플 |
|---|---|---|
| CTR | $\mathcal{L}_{\text{CTR}}$, $\mathcal{L}_{\text{CTCVR}}$ (곱 경유) | 노출 전체 |
| CVR | $\mathcal{L}_{\text{CTCVR}}$ (곱 경유), $\mathcal{L}_{\text{CVR}}$ (IPS 또는 DR) | 전체 / 클릭 |
| Imputation | 샘플별 CVR 손실 $\delta$를 $\hat{\delta}$로 예측. 손실 $= \frac{o}{\hat{o}}\,(\delta - \hat{\delta})^2$ | 노출 전체 |

세 손실의 gradient가 모두 공유 expert로 흘러간다. **Imputation(오차 예측)이라는 보조 task도 expert 표현을 함께 만든다.**

**도입 시 판단할 점 [추론]**
- IPS(gate 2개)부터 시작한다. 논문 Table 5에서도 DR이 IPS보다 항상 낫지는 않았다(Ali-CCP Train: DR 1.38배 vs IPS 1.07배 과대추정)
- DR로 확장할 때 Imputation tower가 expert를 공유할지 정한다. 공유하면 보조 task가 CTR·CVR 표현을 끌고 갈 수 있다. 대안은 Imputation 입력 쪽 expert 출력에 stop-gradient를 걸어 **읽기만 하게** 하는 것이다

### 3-2. backbone은 두 축으로 나눠 고른다

"backbone"이라는 말에는 서로 다른 두 선택이 섞여 있다.

| 축 | 선택지 | 무엇을 정하나 |
|---|---|---|
| **① 공유 방식** | 임베딩만 공유(ESMM 원형) → Shared-Bottom → **MMoE** → PLE | task끼리 표현을 **얼마나, 어떻게** 나누나 |
| **② tower 내부** | MLP → DCN-V2 / DeepFM(피처 교차) → DIN(행동 시퀀스 attention) | 각 tower가 피처를 **어떻게 조합**하나 |

- **[기록]** ESMM 원 논문: ①은 임베딩만 공유, ②는 MLP. tower는 DIN·W&D 등으로 바꿀 수 있다고 명시(ESMM §2.3)
- **[기록]** ESCM² 실험: ①에 MMoE
- ESMM·ESCM²는 **학습 프레임(출력 구조 + 손실)**이므로 ①·②와 독립이다. 어느 조합에도 얹을 수 있다

---

## 4. 강제하는 장치가 없는데 expert는 어떻게 분화하나

### 4-1. 완전히 같게 시작하면 영원히 같다 (대칭성)

expert 파라미터와 gate의 행이 **모두 똑같이** 초기화됐다고 하자.
- 세 expert의 출력이 같다 → gate 가중치도 같다 → 각 expert가 받는 gradient가 같다
- 업데이트 후에도 셋은 같다. 이게 끝까지 반복된다

그래서 분화하려면 **처음에 무언가 달라야** 한다. 이걸 대칭 깨짐(symmetry breaking)이라 하고, 그 역할을 랜덤 초기화가 맡는다.
일반 MLP에서 은닉 뉴런 1번과 2번이 서로 다른 특징을 배우는 것도 같은 원리다. 뉴런에 역할을 지정하는 장치도 없다. **[추론 — 일반 신경망 원리]**

### 4-2. 작은 차이를 키우는 것은 gate의 피드백 루프

**expert i가 받는 gradient** — gate가 준 비중 $g^k_i(x)$만큼만 학습 신호를 받는다:

$$
\frac{\partial \mathcal{L}}{\partial f_i(x)} = \sum_{k} \; g^k_i(x) \cdot \frac{\partial \mathcal{L}_k}{\partial z^k}
$$

**gate 쪽 gradient** (softmax 미분). 손실을 줄이는 방향을 $d^k = -\partial \mathcal{L}_k / \partial z^k$, gate의 softmax 입력을 $s^k_i$라 하면:

$$
-\frac{\partial \mathcal{L}}{\partial s^k_i}
= g^k_i \left( \underbrace{\langle d^k,\, f_i \rangle}_{\text{expert } i\text{가 맞는 정도}}
\;-\; \underbrace{\sum_{j} g^k_j \, \langle d^k,\, f_j \rangle}_{\text{현재 섞인 평균}} \right)
$$

괄호 안이 양수(평균보다 쓸모 있음)면 $s^k_i$가 커져 $g^k_i$가 올라간다.

해석:
1. 어떤 샘플·task에서 expert i가 **평균보다 쓸모 있으면** gate가 i의 비중을 올린다
2. 비중이 오른 expert i는 그 샘플·task에서 **학습 신호를 더 많이 받아** 더 잘 맞춰진다
3. 더 잘 맞춰졌으니 1이 다시 강화된다

이 양의 피드백(rich-get-richer)이 expert마다 "주로 업데이트받는 영역(입력 구간 × task)"을 갈라 놓는다.
gate가 **x에 따라** 다른 비율을 내기 때문에 분화는 task별로만이 아니라 **입력 구간별**로도 일어난다. **[추론 — 위 수식에서 직접 도출]**

---

## 5. 초기값의 영향이 그렇게 강한가

**분화가 일어나는 데는 강한 초기값이 필요 없다.** 다만 이 질문은 세 가지로 나눠 봐야 한다.

| 역할 | 결정하는 것 | 비유 |
|---|---|---|
| **초기값** (+ 데이터 순서, dropout 등 학습 중 랜덤성) | **누가** 어떤 역할을 맡을지 | 언덕 꼭대기 공이 처음 어느 쪽으로 기울어 있었나 |
| **피드백 루프** (§4-2) | 작은 차이를 **얼마나 크게** 키우나 | 공이 굴러 내려가는 경사 |
| **데이터·task 구조** | 맡을 **역할의 목록** 자체 (CTR과 CVR이 다른 피처를 필요로 하는가) | 언덕 아래 골짜기가 몇 개, 어디에 있나 |

"모두 같은 상태"는 언덕 꼭대기처럼 **불안정한 균형점**이다. 아주 작은 차이도 학습이 진행되며 커진다. 그래서 초기값은 "강해서"가 아니라 "**어느 쪽으로 갈지 정하는 방아쇠**"라서 중요하다.
분화의 **내용**(어떤 역할들이 생기나)은 초기값보다 데이터와 task 구조가 정한다. **[추론]**

### 5-1. 초기값은 실제로 어떻게 설정하나

**expert별로 따로 설계하지 않는다.** 모든 expert를 **같은 분포에서 독립적으로** 뽑는다. 분포는 같고, 뽑힌 값만 서로 다르다. 그 차이가 §4-1의 대칭을 깨는 데 충분하다.

| 구성요소 | PyTorch 기본값 | TensorFlow/Keras 기본값 | 흔한 명시적 선택 |
|---|---|---|---|
| Expert·Tower (`Linear`/`Dense`) 가중치 | Kaiming uniform(`a=√5`) → 사실상 $U(-1/\sqrt{\text{fan\_in}},\, 1/\sqrt{\text{fan\_in}})$ | Glorot(Xavier) uniform | ReLU 층은 He(Kaiming), sigmoid 출력층은 Xavier |
| bias | $U(-1/\sqrt{\text{fan\_in}},\, 1/\sqrt{\text{fan\_in}})$ | 0 | 0 |
| Gate (`Linear` 1층) | 위와 같음 | 위와 같음 | 기본값 그대로, 또는 **0으로 초기화**해 처음엔 모든 expert를 $1/n$로 고르게 섞기 **[추론]** — expert가 이미 서로 다르므로 gate가 균등해도 대칭은 깨진다 |
| 임베딩 | $\mathcal{N}(0, 1)$ | $U(-0.05,\, 0.05)$ | 작은 분산의 정규분포 |

**[미확인]** 원 논문이 어떤 초기화를 썼는지는 확인하지 못했다(원문 미확인). 위 표는 프레임워크 기본값이다.

```python
import copy

import torch
import torch.nn as nn

torch.manual_seed(42)  # 시드가 "어느 expert가 어떤 역할을 맡을지"를 정한다 (§6)

# ✅ expert마다 생성자를 따로 호출 → 같은 분포에서 독립적으로 초기화
experts = nn.ModuleList([Expert(d_in, d_out) for _ in range(n_experts)])

# ❌ 같은 객체를 n번 참조 → 파라미터 자체를 공유. expert가 사실상 1개
experts = nn.ModuleList([Expert(d_in, d_out)] * n_experts)

# ❌ 하나를 만들고 deepcopy → 값이 똑같이 시작. gate 행까지 같으면 끝까지 분화하지 않고,
#    gate만 다르면 분화가 느리고 약하다 [추론]
base = Expert(d_in, d_out)
experts = nn.ModuleList([copy.deepcopy(base) for _ in range(n_experts)])
```

위 두 ❌ 패턴은 에러 없이 학습이 돌아서 놓치기 쉽다. "expert를 늘렸는데 성능이 그대로"라면 먼저 의심할 곳이다.

---

## 6. 초기값을 바꾸면 전문 분야가 달라지나

| 무엇이 | 바뀌나 | 근거 |
|---|---|---|
| **expert 번호와 역할의 대응** (1번이 CTR용이었는데 3번이 됨) | **바뀐다** | expert는 서로 바꿔 끼워도 모델이 같다(순열 대칭). 번호에는 의미가 없다 **[추론 — 구조상 확실]** |
| **역할 분해 자체** (어떤 묶음으로 나뉘나) | **바뀔 수 있다.** task 구조가 뚜렷하면 비슷하게, task가 비슷하거나 expert가 남으면 매번 다르게 나뉠 가능성이 크다 | **[추론]** — 원 논문에 측정 없음 |
| **예측 성능** | **비교적 안정적이다** | **[기록]** 원 논문의 trainability 분석: 랜덤 초기화를 바꿔 반복했을 때 MMoE가 Shared-Bottom보다 성능 분산이 작았다(2차 요약 기준, 원문 수치 미확인) |

정리하면 **"성능은 시드에 덜 민감하지만, expert의 해석은 시드마다 달라질 수 있다."**
그래서 "expert 2 = 가격 전문가" 같은 해석은 시드 하나만 보고 내리면 안 된다.

---

## 7. 분화가 잘 안 되는 경우

피드백 루프는 너무 세게 돌면 **한쪽으로 쏠린다.**

| 현상 | 내용 | 대응 |
|---|---|---|
| **collapse / polarization** | gate가 거의 한 expert에만 가중치를 줘서 나머지 expert가 학습을 못 받음 | PLE(Tencent, RecSys 2020)가 MMoE에서 이 쏠림을 지적하고 task 전용 expert + 공유 expert로 구조를 나눴다 **[기록 — 기억 기반, 원문 미확인]** |
| **중복** | 여러 expert가 사실상 같은 표현을 배움 | expert 수가 필요 이상일 때 생기기 쉽다 **[추론]** |
| 참고 | sparse MoE(Shazeer et al., 2017)는 같은 쏠림 때문에 expert 사용량을 고르게 하는 보조 손실을 추가했다 | "초기값만으로 다양성이 보장되지 않는다"는 간접 근거 |

---

## 8. 직접 확인하는 방법 (우리 모델에 쓸 때)

1. **시드 3~5개로 반복 학습**하고 task별 AUC 분산을 본다 → 성능 안정성 확인
2. **gate 가중치를 세그먼트별로 평균**한다 (예: 신규/기존 유저, 카테고리, 할인 여부) → expert가 입력 구간별로 갈리는지
3. **시드 간 expert 대응**: 같은 검증 샘플에 대한 expert 출력끼리 유사도(CKA 등)를 계산하고, 헝가리안 매칭으로 짝을 지어 역할이 재현되는지 확인
4. **expert ablation**: expert 하나의 출력을 0으로 만들고 task별 성능 하락을 본다 → gate 가중치가 아니라 실제 기여도
5. 쏠림 점검: expert별 gate 가중치 평균이 한 expert에 0.9 이상 몰리면 collapse를 의심

---

## 출처

- Ma et al., *Modeling Task Relationships in Multi-task Learning with Multi-gate Mixture-of-Experts*, KDD 2018 — [ACM](https://dl.acm.org/doi/pdf/10.1145/3219819.3220007) · [Google Research](https://research.google/pubs/modeling-task-relationships-in-multi-task-learning-with-multi-gate-mixture-of-experts/)
  - gate 수식·expert 구조·trainability는 2차 요약([Marovi AI](https://marovi.ai/Modeling_Task_Relationships_in_Multi-task_Learning_with_Multi-gate_Mixture-of-Experts)) 기준. ACM 원문은 자동 접근이 막혀 대조하지 못함
- Yu et al., *MMoE: Enhancing Multimodal Models with Mixtures of Multimodal Interaction Experts*, EMNLP 2024 — [arXiv 2311.09580](https://arxiv.org/pdf/2311.09580)
- Tang et al., *Progressive Layered Extraction (PLE)*, RecSys 2020 — 원문 미확인
- Shazeer et al., *Outrageously Large Neural Networks: The Sparsely-Gated Mixture-of-Experts Layer*, ICLR 2017 — 원문 미확인
