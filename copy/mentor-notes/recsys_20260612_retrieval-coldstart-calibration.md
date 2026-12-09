# Retrieval 직접 추천 / 신상품 content cold-start / Score Calibration

> 2026-06-12 | 맥락: 마케팅 앱푸시(신상품·정기구매·알뜰맞춤) 추천에 정교한 모델이 필요한지 검토하며 정리
> 정리본: [랭킹·타겟팅 모델의 편향과 Calibration](../docs/concepts/recsys_20261207_ranking-bias-calibration.md)

## TL;DR

- **Retrieval 출력을 그대로 추천에 쓰는 건 흔하고 정당하다.** 후보 풀이 비즈니스 룰로 이미 좁혀지거나 정밀도 요구가 낮은 채널(앱푸시/이메일)에서는 2-stage(retrieval→ranking)가 불필요.
- 신상품 cold-start는 **item tower만 cold**이므로 content 임베딩으로 메울 수 있다.
- Calibration은 retrieval 점수(순위용)를 실제 구매율 기반 **확률**로 변환 → 임계값 컷·케이스 간 비교를 가능하게 함. **순위는 바꾸지 않음.**

---

## 1. Retrieval만으로 추천 — 언제 충분한가

### 2-stage(retrieval → ranking)가 필요한 조건
- 후보 카탈로그가 수십만~수천만이라 전체 스코어링이 latency/비용상 불가능 → retrieval로 좁히고 ranking이 정밀 재정렬
- 노출 슬롯이 비싸 미세 순위 차이가 매출에 직결(메인 홈 상단 등)

### Retrieval 단독으로 충분한 조건
- 후보 풀이 이미 작거나 룰로 prefilter됨
- 채널 정밀도 요구가 낮음(앱푸시는 슬롯 1개, 톤이 "제안"이라 ranking 미세 정렬 이득 거의 없음)
- 실사례: YouTube candidate generation, "비슷한 상품", 대부분의 이메일/푸시 캠페인

### 마케팅 앱푸시 3개 케이스 분석
세 케이스 모두 **비즈니스 룰이 retrieval의 본래 역할(거대 카탈로그 축소)을 이미 수행** → 남는 건 좁혀진 풀 안의 개인화 순위뿐.

| 케이스 | 후보 풀 | 권장 방식 | 정교한 모델 |
|--------|---------|----------|:---:|
| 신상품 | 신상품(수십~수천) | content 임베딩 유사도 (cold-start 주의) | ❌ |
| 정기구매 | 본인 구매이력(개인당 수십개) | **룰**: 재구매주기 도래 × 최근성 | ❌ |
| 알뜰맞춤 | 할인 상품 풀 | user_emb × 할인상품 item_emb 유사도 | ❌ |

- **알뜰맞춤**: 가장 깔끔한 retrieval 적용. 할인 상품으로 prefilter 후 VECTOR_SEARCH top-k.
- **정기구매**: retrieval조차 과함. 임베딩 유사도보다 "재구매 주기 도래 + 최근 구매" 룰이 더 강력하고 설명 가능.
- **신상품**: retrieval 가능하나 cold-start 주의(아래).

---

## 2. 신상품 content 임베딩을 개인화에 쓰는 원리

### 오해와 교정
- 오해: "content 임베딩 = 텍스트 유사도라 개인화에 못 씀"
- 교정: content 임베딩 *자체*는 "상품이 무엇인가"만 담아 개인화 정보 없음이 맞음. 개인화는 **그 임베딩을 user 표현과 같은 공간에 정렬**할 때 생김. two-tower가 이 일을 함.

### 구조
```
item tower: GTE 텍스트 임베딩(3072) → MLP → item_emb (공유 공간 128d)
user tower: 유저 행동 시퀀스        → MLP → user_emb (같은 공유 공간 128d)
학습 목표: 유저가 실제 구매한 아이템의 item_emb가 그 user_emb와 가까워지도록
```

학습 후 item tower는 단순 "텍스트 인코더"가 아니라 **"텍스트 → 구매선호 공간 변환기"**가 됨.
→ 출력은 텍스트 유사도가 아니라 **학습된 선호 유사도**.

### 예시
유저가 과거 "유기농 비건 두부"를 자주 샀다면 user_emb는 그 콘텐츠 방향으로 학습됨.
신상품 "유기농 비건 템페"는 **구매이력 0**이지만 item tower가 텍스트만으로 임베딩 생성 → 두부 근처에 위치 → user_emb와 가까움 → 추천됨. (협업 신호 없이 content로 cold-start 메움)

### 핵심 통찰
신상품은 **item tower만 cold**. user_emb는 기존 행동으로 멀쩡하므로 신상품 item_emb만 content로 채우면 내적은 정상 작동.

### 한계
콘텐츠가 비슷해도 실제 구매 패턴이 다른 축(가격대, 브랜드 충성도, 프로모션 민감도)은 텍스트에 안 담겨 못 잡음. → warm 상품보다 신뢰도 낮음. 초기 노출 대비 구매율 같은 실관측 신호가 쌓이면 보정.

---

## 3. Score Calibration

### retrieval 점수의 문제
`s = user_emb · item_emb`(내적/코사인)는 **상대 순위용 점수이지 확률이 아님.**
- 스케일이 유저마다 제멋대로(어떤 유저는 전반적으로 높고 어떤 유저는 낮음)
- `s=0.8`이 "구매확률 80%"를 의미하지 않음
- 케이스 간 비교 불가(신상품 0.7 ≠ 알뜰맞춤 0.7의 실제 구매율)

### 처리 흐름
```
1. retrieval로 (user, item, score) 생성
2. 과거 발송→전환 로그에서 (score, 구매여부 0/1) 쌍 수집
3. score를 구간(bin)으로 나눠 각 구간 실제 구매율 측정
     예: 0.6~0.7 → 1.2%, 0.7~0.8 → 3.0%
4. 매핑을 함수로 fit
5. 새 score → calibrated probability → 임계값 컷
```

### 방법
- **Isotonic regression**: 비모수적, 단조성만 가정, 구간별 실제 비율로 매핑. 데이터 충분 시 정확.
- **Platt scaling (logistic)**: `p = sigmoid(a·s + b)`, 파라미터 2개만 학습. 데이터 적을 때 안정적.

```python
from sklearn.isotonic import IsotonicRegression
# scores: retrieval 점수, labels: 발송 후 실제 구매 여부(0/1)
cal = IsotonicRegression(out_of_bounds="clip").fit(scores, labels)
prob = cal.predict(new_scores)   # 0~1 보정 확률
```

### 효과
1. **절대 임계값 컷** — "구매확률 5% 이상만 푸시" → 발송량/스팸 제어
2. **케이스 간 통일 척도** — 신상품/정기구매/알뜰맞춤을 같은 확률로 비교 → "오늘 어떤 케이스 푸시할지" 결정
3. **기대 전환 기반 우선순위/예산 배분**

### 중요한 성질
- calibration은 **단조 변환 → 순위를 바꾸지 않음.** "어떤 상품 추천"은 그대로, "발송 가치/케이스 선택"만 결정.
- 케이스 내 순위만 쓸 거면 불필요 / 컷·케이스 간 선택 필요해지면 추가.
- **라벨(발송 후 실제 구매)이 필요** → 초기엔 불가, 푸시 며칠 돌려 데이터 쌓인 뒤 얹는 게 자연스러운 순서.

---

## 관련 노트
- `recsys_20260609_multi-campaign-ranker-calibration.md` — 멀티 캠페인 ranker calibration
- `recsys_20260512_offline_eval_metrics.md` — 오프라인 평가 지표
