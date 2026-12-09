# PEPLER: 설명 가능한 추천을 위한 개인화 프롬프트 학습

> 작성일: 2026-01-15 (파일 수정일 기준)
> 원제: Personalized Prompt Learning for Explainable Recommendation

**저자**: Lei Li, Yongfeng Zhang, Li Chen  
**학회/저널**: ACM Transactions on Information Systems (ACM TOIS), Vol. 41, No. 4, 2023  
**링크**: https://dl.acm.org/doi/10.1145/3580488

---

### 1. 연구 배경 및 동기

#### 문제 정의
- 전통적인 추천 시스템은 개인화된 추천을 제공하지만, 왜 이러한 추천이 이루어졌는지에 대한 설명이 부족함
- 설명 가능한 추천(Explainable Recommendation)은 사용자가 추천 아이템을 더 잘 이해하고, 시스템에 대한 신뢰를 높이는 데 중요함
- 자연어 생성(Natural Language Generation)을 통한 설명 생성이 주목받고 있음

#### 기존 연구의 한계
- 대부분의 기존 연구들은 RNN 기반 모델(LSTM, GRU) 또는 소규모 사전학습되지 않은 Transformer를 사용
- GPT 시리즈와 같은 강력한 사전학습된 Transformer 모델들이 설명 생성에 충분히 활용되지 못함
- **핵심 문제**: 추천 시스템에서 필수적인 사용자/아이템 ID가 사전학습 모델이 학습한 단어들과 본질적으로 다른 의미 공간(semantic space)에 존재
  - ID를 사전학습 모델에 효과적으로 융합하는 방법이 필요

---

### 2. 제안 방법론

#### 핵심 아이디어: Prompt Learning 활용
논문은 최근 prompt learning 연구에서 영감을 받아 두 가지 접근 방식을 제안:

#### 2.1 Discrete Prompt Learning (이산 프롬프트 학습)

##### 모델 아키텍처
- **기본 구조**: 사전학습된 언어 모델(GPT-2 등) + Feature-based Prompt Template
- **입력 형식**: `"[User Features] [Item Features] [Template Text]"`

##### 구현 상세
1. **Feature 추출 및 변환**
   - 사용자 ID → 사용자 관련 특성 단어로 변환 (예: 선호 카테고리, 과거 행동 패턴)
   - 아이템 ID → 아이템 속성 단어로 변환 (예: 호텔의 경우 "luxury", "downtown", "pool" 등)
   
2. **Prompt Template 설계**
   - 수작업으로 설계된 템플릿 사용
   - 예시: `"User likes [user_features]. Item has [item_features]. Explanation:"`
   - 템플릿은 모델이 특정 주제에 대해 설명을 생성하도록 유도

3. **생성 프로세스**
   ```
   Input: Feature-based Prompt → Pre-trained LM → Output: Natural Language Explanation
   ```

##### 장단점
- **장점**: 
  - 사전학습 모델의 어휘와 자연스럽게 정렬
  - 해석 가능한 특성을 통해 설명 생성 방향 제어 가능
- **단점**: 
  - ID의 고유 식별 정보 손실 (features만으로는 특정 사용자/아이템 복원 불가)
  - 수작업 feature engineering 필요
  - Feature 선택에 따라 성능 변동 가능

---

#### 2.2 Continuous Prompt Learning (연속 프롬프트 학습)

##### 모델 아키텍처
- **기본 구조**: Embedding Layer + Pre-trained Transformer (GPT-2)
- **핵심 아이디어**: ID 벡터를 연속적인(continuous) 벡터로 직접 입력

##### 구현 상세
1. **ID 임베딩**
   - 사용자 임베딩: $\mathbf{u} \in \mathbb{R}^d$ (무작위 초기화)
   - 아이템 임베딩: $\mathbf{v} \in \mathbb{R}^d$ (무작위 초기화)
   - 차원 $d$는 사전학습 모델의 hidden dimension과 동일하게 설정

2. **입력 구성**
   ```
   [u_emb] [v_emb] [text_tokens] → Transformer Layers → Generated Explanation
   ```
   - ID 임베딩을 텍스트 토큰의 임베딩과 동일한 공간에 배치
   - 사전학습 모델은 이를 "가상의 토큰"처럼 처리

3. **Forward Pass**
   - Position encoding 추가 후 Transformer의 self-attention mechanism 적용
   - ID 벡터와 텍스트 토큰 간 상호작용을 통해 personalized explanation 생성

##### 핵심 도전과제와 해결책
- **문제**: ID 임베딩(무작위 초기화)과 사전학습 모델(대규모 말뭉치 학습)의 학습 단계 불일치
  - ID 벡터: 학습 초기 단계 (random initialization)
  - 사전학습 모델: 이미 학습 완료 단계
  - 결과: 학습 불안정성 및 성능 저하

---

#### 2.3 학습 전략 (Training Strategies)

연속 프롬프트 학습의 간극을 해소하기 위한 두 가지 학습 전략 제안:

##### 1. Sequential Tuning (순차 튜닝)
**접근 방법**: 2단계 학습 프로세스

- **Stage 1: ID Embedding Pre-training**
  - 추천 태스크로 ID 임베딩만 먼저 학습
  - 목적 함수: Rating prediction 또는 ranking loss
  - 사전학습 모델은 freeze (학습하지 않음)
  
- **Stage 2: Joint Fine-tuning**
  - 설명 생성 태스크로 전체 모델 fine-tuning
  - ID 임베딩과 사전학습 모델을 함께 학습
  - 목적 함수: Cross-entropy loss for text generation

**효과**: ID 임베딩이 어느 정도 학습된 후 사전학습 모델과 결합되어 학습 안정성 향상

##### 2. Recommendation as Regularization (정규화로서의 추천)
**접근 방법**: Multi-task Learning with Regularization

- **손실 함수 구성**:
  ```
  L_total = L_explanation + λ · L_recommendation
  ```
  - $L_{explanation}$: 설명 생성 손실 (cross-entropy)
  - $L_{recommendation}$: 추천 손실 (rating prediction MSE 또는 ranking loss)
  - $λ$: 정규화 계수 (하이퍼파라미터)

- **학습 프로세스**:
  - 설명 생성과 추천 태스크를 동시에 학습
  - 추천 태스크가 ID 임베딩의 표현 학습을 가이드
  - ID 임베딩이 추천에 유용한 정보를 보존하도록 정규화

**효과**: 
- ID 임베딩이 추천 관련 정보를 유지하면서 설명 생성에도 기여
- 단일 손실 함수로 end-to-end 학습 가능
- 추천 정확도와 설명 품질 동시 향상

##### 학습 전략 비교
| 측면 | Sequential Tuning | Recommendation as Regularization |
|------|-------------------|----------------------------------|
| 학습 방식 | 2단계 순차 학습 | 동시 학습 (multi-task) |
| 구현 복잡도 | 중간 | 낮음 |
| 학습 안정성 | 높음 | 중간 |
| 추천-설명 균형 | Stage별 조정 | λ로 조정 |
| 최종 성능 | 논문 결과상 더 우수 | 효율적이지만 약간 낮음 |

---

### 3. 실험 및 결과

#### 실험 설정
- **데이터셋**: 3개의 데이터셋에서 평가
- **비교 대상**: 강력한 베이스라인 모델들

#### 주요 결과
- **연속 프롬프트 학습 + 제안된 학습 전략**이 3개 데이터셋 모두에서 강력한 베이스라인들을 **일관되게 outperform**
- 사전학습된 Transformer 모델을 설명 가능한 추천에 효과적으로 활용 가능함을 입증

---

### 4. 기여 및 의의

#### 학술적 기여
1. 사전학습된 대규모 언어 모델을 설명 가능한 추천 시스템에 활용하는 새로운 접근법 제시
2. Prompt learning을 추천 시스템에 적용하는 창의적인 방법론 개발
3. ID 임베딩과 사전학습 모델 간의 학습 단계 차이를 해결하는 효과적인 학습 전략 제안

#### 실무적 의의
- GPT와 같은 강력한 언어 모델을 추천 시스템에 통합할 수 있는 실용적 방법 제공
- 사용자가 이해하기 쉬운 자연어 설명을 통해 추천 시스템의 신뢰도와 사용성 향상

---

### 5. 한계점 및 향후 연구 방향

#### 잠재적 한계
- 대규모 사전학습 모델 사용에 따른 계산 비용
- 모델 크기가 클수록 커스터마이징이 어려운 점

#### 향후 연구 방향
- 더 효율적인 프롬프트 설계 방법 탐구
- 다양한 추천 도메인에 대한 확장성 검증
- 사용자 피드백을 활용한 설명 품질 개선

---

### 6. 핵심 포인트 요약

✅ **문제**: 사전학습 언어 모델을 추천 시스템에 통합하기 어려움 (ID와 단어 간 의미 공간 차이)  
✅ **해결책**: Prompt learning을 활용한 이산/연속 프롬프트 학습 방법  
✅ **혁신**: ID 벡터와 사전학습 모델 간 학습 단계 차이를 해소하는 학습 전략  
✅ **결과**: 3개 데이터셋에서 베이스라인 대비 우수한 성능 달성  
✅ **의의**: GPT 같은 대규모 언어 모델을 추천 설명 생성에 효과적으로 활용 가능

---

**리뷰 작성일**: 2026년 1월 15일
