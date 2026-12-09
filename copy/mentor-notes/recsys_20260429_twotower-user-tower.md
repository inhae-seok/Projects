> 작성일: 2026-04-29  
> 참고 레포: `kurly-dsd-personalized-recommendation-model-hub`  
> 관련 티켓: DSD-1142

# Two-Tower User Tower 설계 원칙

> 정리본: [Two-Tower 학습 기법 — user tower 설계 · in-batch softmax/Log-Q · negative · gated fusion · two-stage](../docs/concepts/recsys_20261207_two-tower-training.md)

## 1. 왜 시퀀스 브랜치만 Transformer인가?

User Tower가 처리하는 데이터는 성격이 근본적으로 다른 두 종류다.

| 입력 | 성격 | 핵심 질문 |
|------|------|----------|
| 구매/조회 시퀀스 | 순서 있는 시계열 | "어떤 순서로 어떤 아이템을 봤는가?" |
| 프로필/집계 피처 | 순서 없는 정적 속성 | "이 유저는 어떤 사람인가?" |

Transformer의 핵심은 self-attention — 시퀀스 내 아이템 간 상호의존성을 포착하는 것이다.

- "오징어 먹물 파스타 → 생크림 → 베이컨" 순서로 조회 → "이 유저는 파스타 요리를 계획 중" 이라는 맥락을 attention이 잡아낸다.
- 반면 "30대 여성, 신규 가입, 서울 물류센터"는 순서 관계가 없다. 46개 스칼라 값에 attention을 걸어봐야 의미 있는 관계가 없으므로 MLP로 충분하다.

**데이터 구조에 맞는 귀납적 편향(inductive bias)을 선택**하는 것이 핵심.

---

## 2. 타임스탬프 기반 Positional Encoding

### 표준 PE의 문제

표준 Transformer PE는 "1번째 토큰, 2번째 토큰..." 같은 위치 인덱스를 sin/cos으로 인코딩한다.
추천에선 "50일 전 구매"와 "1일 전 구매"가 모두 position 1이 될 수 있어 시간 간격 정보가 사라진다.

### 타임스탬프 PE

경과 시간(Δt) — 현재로부터 각 이벤트가 얼마나 전에 발생했는지 — 를 PE 입력으로 사용한다.

```python
pe_input = log1p(Δt_days)   # 시간 압축
encoded = sin(pe_input / 10000^(2i/d))
```

`log1p`를 쓰는 이유: 이벤트 간격이 1일~수백일까지 극단적으로 비선형 → log 압축으로 스케일 정규화.

```
Δt=1일   → log1p(1) ≈ 0.7
Δt=30일  → log1p(30) ≈ 3.4
Δt=365일 → log1p(365) ≈ 5.9
```

### 중요 구분: "이벤트 간 간격"이 아니라 "현재로부터 경과 시간"

[A, B, C] 시퀀스, A→B 텀 10초, B→C 텀 3일인 경우:

```
현재 시점 T 기준:
  A: T - 3일 10초 전  → log1p(3.0001) ≈ 1.386
  B: T - 3일 전       → log1p(3.0000) ≈ 1.386  ← A와 거의 동일
  C: T - 방금         → log1p(0.001)  ≈ 0.001
```

A-B를 강하게 attend하는 이유:
- "A→B 텀이 10초라서" (인접 이벤트 간격이 작아서) ❌
- "A와 B 둘 다 현재로부터 3일 전이라서" (절대 시점이 비슷해서) ✅

반례:
```
A: 90일 전  → log1p(90) ≈ 4.51
B: 3일 전   → log1p(3)  ≈ 1.39
C: 0일 전   → log1p(0)  ≈ 0

A-B 텀: 87일, B-C 텀: 3일
→ B-C가 서로 가깝게 attend (둘 다 최근)
→ A는 고립됨
```

**PE는 "언제 일어났는가(절대 시간 위치)"를 표현하고, attention은 그 위치가 비슷한 이벤트끼리 강하게 연결된다.**

---

## 3. 아키텍처 요약

```
User Tower
├── Sequence Branch (Transformer)
│   ├── input: SID 시퀀스 (max 50 events) + 행동 타입 + 경과 시간
│   ├── Positional Encoding: log1p-scaled 경과 시간 기반
│   ├── 4-layer Encoder, CLS 토큰 방식
│   └── output: 128-dim
├── Profile+Aggregate Branch (MLP)
│   ├── input: 프로필 46-dim + 집계 43-dim
│   └── output: 64-dim
└── Fusion MLP
    ├── input: 192-dim (128+64)
    └── output: 128-dim (L2 정규화)
```

---

## 4. Positive Pair 구성: 구매 직전 시퀀스 → 구매 아이템

이벤트 로그에서 **구매 이벤트를 기준점으로** 잘라서 만든다.

```
유저 전체 이벤트 로그:
  [조회A] → [장바구니B] → [조회C] → [구매D] → [조회E] → [구매F]

Pair 생성:
  Pair 1: 컨텍스트=[조회A, 장바구니B, 조회C]  /  타겟=D
  Pair 2: 컨텍스트=[조회A, ..., 구매D, 조회E]  /  타겟=F
```

"현재 행동 맥락이 주어졌을 때, 다음에 살 아이템을 예측" — 추천 본질 그 자체를 학습하는 것.

---

## 5. In-Batch Sampled Softmax Loss: 코사인 유사도 행렬 → 대각선이 정답

### 작동 원리 (배치 크기 4 예시)

배치: (u1, i1), (u2, i2), (u3, i3), (u4, i4) — 각 유저의 Positive Pair

**Step 1: 유사도 행렬 계산**

유저 임베딩 4개 × 아이템 임베딩 4개 → 4×4 코사인 유사도 행렬.

```
         i1    i2    i3    i4
u1  → [0.9,  0.2,  0.1,  0.3]
u2  → [0.1,  0.8,  0.2,  0.1]
u3  → [0.2,  0.1,  0.9,  0.2]
u4  → [0.3,  0.2,  0.1, 0.85]
```

정답은 항상 (i, i) 위치 = **대각선**.

**Step 2: 행마다 Cross-Entropy**

각 행을 분류 문제로 본다: u1은 {i1, i2, i3, i4} 중 i1을 골라야 한다.

```
u1 행: softmax([0.9, 0.2, 0.1, 0.3]) → 인덱스 0(i1)의 확률을 최대화
```

### In-Batch Negative

별도 negative 샘플링 없이 **대각선 외 나머지가 자동으로 negative**.

```
u1 기준:
  i1 → Positive (실제 구매 아이템)
  i2, i3, i4 → In-Batch Negative (다른 유저의 구매 아이템)
```

배치 크기 256 → 유저 1명당 255개 negative 자동 생성.

### temperature=0.07의 역할

유사도를 temperature로 나눈 뒤 softmax 적용.

```
온도 높음(0.5): softmax 부드러움 → 학습 신호 약함
온도 낮음(0.07): softmax 날카로움 → positive와 negative 격차를 강하게 벌림
```

0.07은 낮은 값 — positive 점수를 끌어올리고 negative는 강하게 억제하는 압박.
