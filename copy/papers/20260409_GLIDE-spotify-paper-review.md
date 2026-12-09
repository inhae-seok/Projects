# GLIDE: Spotify의 Semantic ID 기반 생성형 팟캐스트 추천 시스템

> 작성일: 2026-04-09
> 참고 레포: -
> 관련 논문: arXiv:2603.17540 (2026.03)

---

**논문 정보**
- **제목**: Deploying Semantic ID-based Generative Retrieval for Large-Scale Podcast Discovery at Spotify
- **저자**: Edoardo D'Amico, Marco De Nadai, Praveen Chandar 외 (Spotify)
- **출처**: arXiv:2603.17540, 2026년 3월 18일 공개 (ACM 학회 게재 예정)

---

## 목차

1. [한 줄 요약](#1-한-줄-요약)
2. [문제 설정](#2-문제-설정)
3. [아키텍처 핵심 (GLIDE)](#3-아키텍처-핵심-glide)
4. [실험 설계 & 결과](#4-실험-설계--결과)
5. [강점](#5-강점)
6. [아쉬운 점 / 의문점](#6-아쉬운-점--의문점)
7. [우리 팀 적용 관점](#7-우리-팀-적용-관점)
8. [참고: 개념 설명 (LLM·Semantic ID 입문)](#8-참고-개념-설명-llmsemantic-id-입문)

---

## 1. 한 줄 요약

LLM을 추천 시스템에 실제로 프로덕션 배포한 사례. Semantic ID로 카탈로그를 토큰화하고, CF 임베딩을 soft prompt로 주입해 cold-start와 개인화를 동시에 해결했다.

---

## 2. 문제 설정

팟캐스트 추천의 특성 [§1]:
- **습관 소비(habitual)**: 이미 팔로우하는 쇼를 계속 듣는 패턴 → 기존 추천이 잘 해결
- **신규 발견(discovery)**: 아직 듣지 않은 콘텐츠로의 확장 → 기존 CF 기반이 취약

논문은 이 두 가지를 하나의 모델로 제어 가능하게 만드는 것을 목표로 한다. [§1]

### Discovery의 명확한 정의 [§3]

| 구분 | 조건 |
|------|------|
| Habitual | 최근 28일 내 해당 쇼 청취 ≥ 10분 |
| Non-habitual & Familiar | 과거 청취 기록 있으나 최근 28일 내 10분 미만 |
| Non-habitual & Unfamiliar | 청취 기록 없음 (완전 신규) |

> 이 정의가 이후 학습 타겟, 평가 슬라이스, 컨트롤 토큰 설계 전체를 일관되게 관통한다. **문제 정의가 가장 잘 된 부분.** [§3, §4.3.1, §5.1]

---

## 3. 아키텍처 핵심 (GLIDE)

GLIDE = **G**rounded **L**LM for **I**nterest **D**iscovery r**E**commendations [§1]

```
[Llama 3.2 1B Backbone]  [§5]
        │
        ├─ Stage 1: Semantic Grounding  [§4.2, Fig.1]
        │   SID ↔ 텍스트 양방향 번역 학습
        │   (backbone freeze → SID 임베딩만 학습 → LoRA로 transformer 적응)
        │
        └─ Stage 2: Instruction Tuning  [§4.3, Fig.1]
            입력: [System] + [Soft Prompt] + [텍스트 메타] + [최근 청취 SID] + [Task Instruction]
            출력: 추천 에피소드 SID 시퀀스
```

### 3.1 입력 4종 [§4, Fig.2]

| 입력 | 형태 | 역할 |
|------|------|------|
| 최근 청취 이력 | SID 시퀀스 (시간순) | 단기 인텐트 |
| 유저 컨텍스트 | 텍스트 (locale, affinity topics) | 경량 메타 |
| 장기 선호 | CF 임베딩 → 2-layer MLP → soft prompt token 1개 | 장기 개인화 |
| Task Instruction | `"familiar"` / `"unfamiliar"` 컨트롤 토큰 | 추천 목표 제어 |

### 3.2 Semantic ID 구성 [§4.1, §4.1.1]

에피소드 텍스트(제목+설명) → BGE-M3 기반 인코더 → 연속 임베딩 → **R-KMeans 잔차 양자화 (K=256, M=4)** → 4개 토큰 시퀀스

```
에피소드 → <SID1=13> <SID2=65> <SID3=188> <SID4=7>
```

LLM 어휘 확장량: M × K = **1,024개 토큰** 추가 (카탈로그 크기와 무관) [§4.1.1]

**CF 기반 SID 대신 콘텐츠 기반 SID를 선택한 이유** [§4.1]:
- **Cold-start**: 새 에피소드는 CF 신호가 없어도 즉시 표현 가능
- **안정성**: CF 임베딩은 유저 행동에 따라 계속 변동 → train-serve mismatch 발생

계층적 의미 구조: 앞 토큰은 coarse(뉴스), 뒤로 갈수록 fine-grained(스포츠뉴스) [§4.1.1]

### 3.3 Soft Prompt 개인화 [§4.1.2]

유저 CF 임베딩 `v_u` → 2-layer MLP projection → hidden dimension `d_LLM` 크기의 벡터 1개 → prompt 앞에 삽입

```
기존: "이 유저는 경제, 테크, 스포츠를 좋아하며..." (수백 토큰)
Soft Prompt: [MLP(v_u)] → 1개 가상 토큰
```

컨텍스트 길이 절감 + 장기 선호 보존 동시 달성 [§4.1.2]

### 3.4 2단계 학습 [§4.2, §4.3, Fig.1]

**Stage 1 - Semantic Grounding** [§4.2]
- SID ↔ 텍스트 양방향 번역 목적함수
- Step 1: backbone freeze → SID 토큰 임베딩만 학습
- Step 2: 임베딩 freeze → LoRA로 Transformer blocks 적응
- CF 신호는 이 단계에서 의도적으로 제외

**Stage 2 - Instruction Tuning** [§4.3]
- 실제 추천 task 학습 + MLP projection 공동 학습
- Multi-task: familiar / unfamiliar 컨트롤 토큰으로 두 목표 분리

### 3.5 학습 데이터 편향 완화 [§4.3.1]

| 전략 | 목적 |
|------|------|
| Cross-surface sampling | 특정 surface의 피드백 루프 방지 |
| Exploration upweighting | 랜덤 배치 스트림에 높은 샘플링 가중치 (exposure bias 완화) |
| Popularity capping | 인기 에피소드의 학습 기여량 제한 |

### 3.6 서빙 [§4.4]

- **Collision 해결** [§4.4.1]: 동일 SID를 가진 에피소드 중 popularity 기반 tie-breaker로 선택 (일 1회 갱신)
- **Beam Search 30빔** [§4.4.4]: 30개 후보 생성 → lookup table로 episode ID 매핑 → downstream ranker 전달
- **초기 배포 병목** [§4.4.4]: 30빔 decoding 시 CPU orchestration 지연 + GPU underutilization 발생 → orchestration layer 스케일링 + serving config 튜닝으로 **8× throughput 개선**, beam width 14 → 30 확대

---

## 4. 실험 설계 & 결과

백본: Llama 3.2 1B [§5]

### 4.1 평가 프레임워크 [§5.1]

| 평가 방법 | 지표 | 특징 |
|----------|------|------|
| 오프라인 retrieval | Recall@30, HitRate@30, NDCG@30 | familiar / unfamiliar 슬라이스 분리 |
| 인간 평가 | 관심 정렬, 신선도, 다양성, 친숙도 | failure mode 포착 (로케일 불일치, 이미 소비한 콘텐츠 등) |
| LLM judge | 관심 정렬 (topic/host/style/tone 분해) | 스케일 가능, recall과 보완적 |

### 4.2 오프라인 결과 [§5.2.1, Table 1]

| 모델 | Recall@30 | NDCG@30 |
|------|-----------|---------|
| SID-only (baseline) | - | - |
| SID + Text | +25.0% | +28.2% |
| **GLIDE (full)** | **+29.9%** | **+31.2%** |

**Non-Habitual Unfamiliar 세그먼트** [§5.2.1, Table 1]:
- SID + Text: +18.1% / +14.7%
- GLIDE: **+29.5% / +35.4%**

Unfamiliar 구간에서 GLIDE 우위가 가장 크다 → CF soft prompt가 interaction signal이 없는 구간에서 가장 큰 역할. [§5.2.1]

### 4.3 양자화 방법 비교 [§5.2.2, Table 2]

| 방법 | HR@30 | Intra-Bucket Similarity |
|------|-------|------------------------|
| RQ-VAE (baseline) | - | 0.657 |
| R-LFQ | +4.76% | 0.713 |
| **R-KMeans** | **+9.52%** | **0.856** |

- R-KMeans가 성능 + 시맨틱 일관성 모두 압도적 [§5.2.2, Table 2]
- RQ-VAE/R-LFQ는 codebook collapse, 초기화 민감성 등 학습 불안정 문제 [§5.2.2]

### 4.4 멀티태스크 ablation [§5.2.3]

- **Unfamiliar 컨트롤 토큰**: unfamiliar Recall@30 **+11.8%** (vs 단일 태스크)
- **Familiar 컨트롤 토큰**: familiar Recall@30 **+4.9%** (vs 단일 태스크)

단일 모델로 두 가지 discovery 목표를 분리 제어 실증 [§5.2.3]

### 4.5 Semantic Grounding ablation [§5.2.4]

Grounding 단계 없이 바로 instruction tuning한 경우 대비: Recall@5 **+8.34%** 향상 [§5.2.4]

### 4.6 Beam Search ablation [§5.2.5, Table 3]

| 디코딩 전략 | Scope | Δ Recall@30 |
|-----------|-------|-------------|
| Beam Search | 4 tokens (full) | - |
| Sampling | 4 tokens (full) | **-27.07%** |
| Sampling | Prefix Ceiling (3 tokens) | -26.17% |
| Sampling | Prefix Ceiling (2 tokens) | -12.53% |

앞 2개 토큰(coarse)은 sampling으로도 포착되지만, 뒤 2개 토큰(fine-grained) 정밀도에서 급격히 성능 하락 → Beam Search 필수 [§5.2.5, Table 3]

### 4.7 LLM Judge [§5.2.6, Fig.3]

- 개발 반복 4회 동안 Interest Alignment: 0.44 → 0.76 → 0.85 → 0.91 [§5.2.6, Fig.3]
- 한 번의 평가 라운드에서 **오프라인 recall 기준 우수 모델**이 LLM judge & 인간 평가에서는 열등하게 평가됨 → 분석 결과 **popularity bias** 때문 (인기 에피소드를 맞춰 recall 상승, 관심 정렬은 낮음) [§5.2.6]

### 4.8 온라인 A/B 테스트 [§5.3]

- 기간: 21일 / 대상: 영어권 활성 유저 / 규모: 셀당 ~20M impressions
- Treatment: GLIDE를 기존 candidate pool에 추가 소스로 통합 (풀 교체 아님)
- GLIDE candidates가 treatment 그룹 추천의 ~34% 담당

| 지표 | 결과 |
|------|------|
| Non-habitual streams/user | **+5.4%** (α < 0.01) |
| New-show non-habitual streams | **+14.3%** (α < 0.01) |
| 전반적 engagement/satisfaction | 회귀 없음 |

[§5.3]

---

## 5. 강점

**1. 프로덕션 현실성이 높음** [§4.4, §5.3]
빔 서치 30빔 → GPU/CPU 병목 발견 → orchestration 튜닝으로 8× throughput 개선 같은 서빙 디테일이 구체적. 비용/레이턴시 제약 내에서 달성했다는 점 명시.

**2. 평가 설계가 체계적** [§5.1, §5.2.6]
Recall/NDCG(offline) + Human(정성) + LLM judge(스케일) 세 축 병행. LLM judge가 recall과 불일치한 케이스를 사례로 들어 각 평가 방법의 한계를 명확히 보여줌.

**3. 문제 정의와 모델 설계의 일관성** [§3, §4.3.1, §5.1]
habitual/non-habitual 정의 → 학습 타겟 → 컨트롤 토큰 → 평가 슬라이스까지 하나의 개념이 전체를 관통.

**4. 기존 인프라 재활용** [§4.1.2]
CF 임베딩을 soft prompt로 주입 → 기존 personalization 모델 교체 없이 LLM에 장기 선호 주입. 레거시 시스템과의 공존 전략.

---

## 6. 아쉬운 점 / 의문점

**[MUST] 오프라인-온라인 갭 설명 부족** [§5.2.1, §5.3]
오프라인 Recall@30 기준 SID+Text 대비 GLIDE가 ~5%p 더 좋은데, 온라인 +5.4% 리프트가 GLIDE의 고유 기여인지 불분명. Treatment에서 GLIDE candidates가 34%를 차지하면 나머지 66%는 기존 시스템. **GLIDE-only candidate와 기존 candidate 각각의 CTR/stream 기여도를 분리 분석하지 않음.**

**[MUST] Collision rate 미공개** [§4.4.1]
SID collision이 실제로 얼마나 발생하는지 수치가 없음. Popularity tie-breaker의 영향 범위를 알 수 없다. Collision이 잦을수록 모델 생성 품질과 실제 서빙 결과의 괴리가 커진다.

**[SHOULD] "10분 / 28일" 임계값 sensitivity 분석 없음** [§3]
habitual 정의가 전체 학습 타겟과 평가를 결정하는 핵심 파라미터인데, 다른 임계값에서의 행동 변화가 없음.

**[SHOULD] Long-tail 에피소드 성능 분석 없음** [§4.1, §5.2.1]
SID의 핵심 장점 중 하나가 cold-start/long-tail 일반화라고 했지만 [§4.1], interaction이 적은 에피소드에 대한 Recall이 어떻게 달라지는지 별도 분석 없음.

**[NIT] Soft prompt MLP 구조 ablation 없음** [§4.1.2]
2-layer MLP projection 외 다른 구조(linear, attention-based 등)와 비교 없음. 현재 선택이 최선인지 불명확.

**[NIT] 영어권 시장 한정** [§5.3]
BGE-M3가 multilingual이라고 언급했지만 [§4.1], A/B 테스트는 English-speaking markets만. 다국어 환경의 SID 안정성 검증 필요.

---

## 7. 우리 팀 적용 관점

**바로 가져올 수 있는 아이디어:**

| 아이디어 | 근거 | 적용 방향 |
|----------|------|----------|
| CF soft prompt 주입 | §4.1.2 | 기존 유저 임베딩 모델을 LLM에 붙이는 방법. 개인화 추천을 LLM 기반으로 확장할 때 직접 적용 |
| Habitual/Non-habitual 이분법 | §3 | 재구매/신규 상품 추천을 구분하는 학습 타겟 설계에 응용. "28일 내 구매 여부 + 구매 빈도"로 habitual 정의 가능 |
| R-KMeans SID | §4.1.1, §5.2.2 | RQ-VAE보다 학습 안정적이고 성능도 좋음. 상품 임베딩 기반 SID 구성 시 시작점으로 적합 |
| 멀티태스크 컨트롤 토큰 | §4.3.1 | 추천 목표(탐색 vs 재구매)를 inference time에 전환하는 패턴 |

**주의할 점:**

- Llama 3.2 1B도 beam search 30빔 서빙에 별도 serving 최적화가 필요했음 [§4.4.4]. 레이턴시 SLO 없이 무작정 도입은 위험
- SID 재계산 주기 관리 필요 — 임베딩 모델 업데이트 시 SID mapping이 바뀌면 학습-서빙 불일치 발생 [§4.1]

---

## 8. 참고: 개념 설명 (LLM·Semantic ID 입문)

*LLM이나 Generative Retrieval이 낯선 분들을 위한 보충 설명*

---

### A. 기존 추천 vs 생성형 추천

**기존 방식 (Retrieval)**
```
유저 → 유저 임베딩 벡터 → ANN 검색 → 가장 가까운 아이템 후보
```
모든 아이템을 벡터 공간에 미리 인덱싱, 유저와 아이템의 유사도 계산으로 검색.

**생성형 방식 (Generative Retrieval)** [§2 Related Work - Generative Recommendations]
```
유저 + 컨텍스트 → LLM → 아이템 ID를 "생성"
```
LLM이 언어 모델처럼 다음 토큰을 예측하듯, 추천할 아이템의 식별자를 직접 생성. 별도 ANN 인덱스 불필요.

핵심 장점: LLM의 세계 지식과 언어 이해를 활용해 콘텐츠 의미 기반 추천 가능.

---

### B. Semantic ID란? [§4.1, §4.1.1]

문제: LLM은 텍스트 토큰을 다루는데, 아이템 ID(`episode_12345`)는 숫자라 LLM이 의미를 알 수 없다.

해결: 아이템의 **내용(텍스트)**을 임베딩으로 변환 → **군집화(양자화)**로 짧은 코드 시퀀스로 압축

```
에피소드 "경제 전망 2026"
  → BGE-M3 인코더 [§4.1]
  → [0.2, -0.5, 0.8, ...] (768차원 벡터)
  → R-KMeans 양자화 (K=256, M=4) [§4.1.1]
  → <SID1=13> <SID2=65> <SID3=188> <SID4=7>  ← LLM이 생성할 토큰
```

**왜 4개 토큰?** 계층적 의미 구조를 만들기 위해. 1번 토큰은 큰 카테고리(뉴스), 2번은 세부 카테고리(경제뉴스), 3~4번은 더 세밀한 의미. 마치 우편번호처럼 coarse → fine. [§4.1.1]

**R-KMeans (잔차 k-means) 작동 방식** [§4.1.1]:
1. 전체 벡터를 256개 군집 중 가장 가까운 것에 배정 → 1번 토큰
2. 남은 오차(잔차)를 다시 256개 군집에 배정 → 2번 토큰
3. 이를 4번 반복

RQ-VAE보다 학습이 안정적이고 codebook collapse 문제가 없음. [§5.2.2, Table 2]

---

### C. Soft Prompt란? [§4.1.2]

LLM에 입력을 줄 때 보통 텍스트로 준다. 하지만 유저의 장기 선호를 텍스트로 표현하면 매우 길어진다.

**Soft Prompt**: 학습된 벡터를 텍스트 토큰 자리에 직접 꽂는 방식.

```
기존 텍스트: "이 유저는 경제, 테크, 스포츠를 좋아하며..."  (수백 토큰)
Soft Prompt: [CF 임베딩 → MLP → 1개 가상 토큰]  (토큰 1개)
```

LLM은 이 가상 토큰을 처리하면서 유저의 선호 정보를 내부적으로 활용. 컨텍스트 길이가 줄고, 유저 개인화 정보는 보존. [§4.1.2]

---

### D. 2단계 학습 왜 필요한가? [§4.2, Fig.1]

**문제**: SID 토큰을 LLM 어휘에 추가해도, LLM은 그게 무슨 의미인지 모른다. 처음부터 추천 task를 학습시키면 SID가 의미 없는 노이즈로 취급될 수 있다.

**Stage 1 - Semantic Grounding** [§4.2]:
SID ↔ 텍스트 양방향 번역 학습
- `<SID1=13><SID2=65>...` → "경제 전망 팟캐스트"
- "경제 전망 팟캐스트" → `<SID1=13><SID2=65>...`

LLM이 SID를 의미 있는 표현으로 인식하게 만드는 과정. Grounding 없이 instruction tuning만 하면 Recall@5 기준 -8.34%. [§5.2.4]

**Stage 2 - Instruction Tuning** [§4.3]:
실제 추천 task 학습. 유저 이력을 보고 다음에 들을 에피소드 SID를 생성.

---

### E. Beam Search vs Greedy Decoding [§5.2.5, Table 3]

LLM이 SID를 생성할 때 토큰을 하나씩 고른다.

**Greedy**: 매 스텝마다 가장 확률 높은 토큰 1개만 선택 → 빠르지만 전체 시퀀스 최적이 아닐 수 있음

**Beam Search (30빔)**: 항상 상위 30개 후보를 유지하며 탐색 → 느리지만 다양한 고품질 후보 생성

이 논문에서 greedy 대비 beam search(30) 제거 시 Recall@30이 **-27%** 하락. [§5.2.5, Table 3]
SID의 coarse 부분(앞 2개 토큰)은 greedy로도 잘 찾지만, fine-grained 부분(뒤 2개 토큰)에서 실패가 많았음.

---

### F. LoRA란? [§4.2]

LLM 전체 파라미터를 fine-tuning하면 수십억 개 파라미터를 모두 업데이트 → 비용이 크고 기존 지식이 날아갈 수 있음 (catastrophic forgetting).

**LoRA (Low-Rank Adaptation)**: 원래 가중치 행렬 옆에 작은 보조 행렬 2개만 학습.

```
기존 가중치 W (수억 파라미터) → 동결
보조 행렬 A × B (수백만 파라미터) → 학습
실제 출력 = W + A×B
```

파라미터의 약 1~5%만 학습하면서도 task-specific 적응 효과. GLIDE에서는 Stage 1의 두 번째 스텝에서 backbone에 LoRA 적용. [§4.2]
