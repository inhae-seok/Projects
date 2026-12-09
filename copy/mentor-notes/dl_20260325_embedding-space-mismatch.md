# 임베딩 공간 불일치 (Embedding Space Mismatch)

> 주제: deeplearning | 날짜: 2026-03-25 | 출처: mle-mentor / code-mentor
> 정리본: [임베딩 공간 정합 (Embedding Space Compatibility)](../docs/concepts/recsys_20261207_embedding-space-compatibility.md)

## 핵심 개념

임베딩은 128개 숫자 벡터이지만, **"그 숫자들이 무엇을 의미하도록 학습됐느냐"가 모델마다 다르다**.

다른 목적으로 학습된 임베딩끼리는 직접 dot product 하면 **의미 없는 숫자**가 나온다. 이것이 **임베딩 공간 불일치**의 핵심이다.

---

## CollabEmbV1 vs CollabEmbV2 비교 (Kurly 모델 기준)

| 특성 | CollabEmbV1 | CollabEmbV2 |
|------|-----------|-----------|
| **학습 목표** | user-item similarity (contrastive) | 클릭/구매 예측 (BCE ranking) |
| **item embedding** | ✅ user와 같은 공간에 존재 | ❌ 없음 |
| **FAISS retrieval** | ✅ 바로 사용 가능 | ❌ item pair 없어 불가능 |

### 왜 다른가?

- **V1**: contrastive loss로 학습 → user 임베딩과 positive item 임베딩이 같은 벡터 공간에서 가까워지도록 최적화
- **V2**: BCE ranking loss로 학습 → user와 context feature로 클릭/구매 확률을 직접 예측. item embedding 자체가 없고, user embedding만 있음

---

## 혼용하면 안 되는 이유 (핵심)

```
CollabEmbV2 user emb × CollabEmbV1 item emb (FAISS 검색)
```

이렇게 하면?
- ❌ **에러 없이 돌아감** — 숫자도 나옴
- ❌ **근데 의미 없는 추천이 나옴** — 서로 다른 공간의 벡터를 곱하기 때문
- ❌ **오프라인 지표(recall@K) 검증 없이는 모른 채 배포될 수 있어서 위험**

벡터 내적 자체는 항상 값을 반환하므로, 코드 에러로는 발견되지 않는 **silent failure**가 발생한다.

---

## 안전한 사용 패턴

```
✅ Retrieval:  V1 user emb × V1 item emb (FAISS)
   - 같은 공간에서 학습됨

✅ Ranking:    V2(user, V1 item emb) → MLP → score
   - MLP 내부에서 이질적 입력을 처리하도록 설계됨

❌ 혼용:       V2 user emb × V1 item emb (FAISS)
   - 다른 공간의 벡터 직접 곱하기
```

---

## 해결 방법 3가지

### 1. Projection Layer (추천)
V2 user embedding을 V1 공간으로 변환하는 선형 레이어 추가 학습

```python
# V1 item embedding과 contrastive loss로 projection 레이어만 학습
projection_layer = nn.Linear(128, 128)
projected_v2_user = projection_layer(v2_user_emb)

# 이제 V1 item emb와 같은 공간에서 dot product 가능
similarity = torch.matmul(projected_v2_user, v1_item_emb.T)
```

**비용**: 중간 (projection 레이어만 학습)
**효과**: 즉각적 (기존 V1, V2 모델 재학습 불필요)

### 2. 각자의 공간에서만 사용 (현재 Kurly 파이프라인)
- **Retrieval**: V1끼리 사용 (FAISS)
- **Ranking**: V2 + MLP (독립적)

**비용**: 없음 (기존 구조 유지)
**효과**: 검증된 방식

### 3. 새로 학습 (근본 해결, 가장 비쌈)
V2를 처음부터 V1 item embedding과 같은 공간에서 contrastive 학습

**비용**: 높음 (전체 모델 재학습)
**효과**: 완벽한 통합

---

## 언제 이 개념이 필요한가

1. **임베딩 커버리지 보완**
   - "다른 모델의 임베딩을 fallback으로 쓰자"는 아이디어가 나올 때

2. **여러 임베딩 혼합 (Ensemble)**
   - V1과 V2 임베딩을 섞어서 최종 점수를 만들려 할 때

3. **새 모델로 기존 파이프라인 개선**
   - 새 모델의 임베딩으로 기존 FAISS retrieval을 개선하려 할 때

4. **모델 버전 업그레이드**
   - 기존 V1을 V2로 교체할 때, 두 임베딩의 호환성 검토 필수

---

## 실전 체크리스트

새로운 임베딩 도입 시 반드시 확인:

- [ ] 두 임베딩의 학습 손실함수(loss) 확인
- [ ] 둘이 같은 공간에서 학습됐는가?
- [ ] 혼용하려면 projection/adapter 레이어 필요한가?
- [ ] 오프라인 평가(recall@K, NDCG) 반드시 수행할 것
- [ ] 코드 레벨에서 embedding space mismatch 검증 추가 (e.g., 학습 목표가 같은지 문서화)
