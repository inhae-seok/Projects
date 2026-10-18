---
tags:
  - mentor-note
  - moc
---

# 멘토 노트 인덱스

> 멘토링·코드 분석·논문 리뷰로 쌓은 학습 노트 목차.
> 파일명 규칙: `<분류>_<YYYYMMDD>_<주제>.md` · 분류 = `recsys` / `mle` / `dl` / `airflow` / `dev-tools`
> 관련: [`backlog.md`](backlog.md)(학습 예정 항목) · [`../context/`](../context)(회사 프로젝트 맥락 문서)

**아래 목록은 각 노트의 `topic` · `summary` 프로퍼티에서 자동 생성됩니다.** 노트를 추가할 때 두 값만 채우면 여기 저절로 올라옵니다. 수기로 유지하는 건 [읽는 순서](#읽는-순서)와 [주제별 역참조](#주제별-역참조) 두 섹션뿐입니다.

> [!note] Dataview 필요
> 아래 표는 Dataview 플러그인이 있어야 렌더링됩니다 (설정 → 커뮤니티 플러그인 → `Dataview` 설치·활성화).
> GitHub 웹에서는 코드블록으로만 보입니다 — 수기 섹션은 정상적으로 보입니다.

---

## 추천 시스템

### Two-Tower

```dataview
TABLE WITHOUT ID file.link AS 노트, summary AS "다루는 것", dateformat(date, "yy-MM-dd") AS 작성
FROM "career/docs/mentor-notes"
WHERE topic = "Two-Tower"
SORT date ASC
```

맥락 문서: [`03-two-tower.md`](../context/recommendation/universal-embedding/03-two-tower.md) · [`01-architecture.md`](../context/recommendation/universal-embedding/01-architecture.md)

### 임베딩 모델

```dataview
TABLE WITHOUT ID file.link AS 노트, summary AS "다루는 것", dateformat(date, "yy-MM-dd") AS 작성
FROM "career/docs/mentor-notes"
WHERE topic = "임베딩 모델"
SORT date ASC
```

맥락 문서: [`content-embedding-v1-model-background.md`](../context/recommendation/details/content-embedding-v1-model-background.md)

### 평가 지표

```dataview
TABLE WITHOUT ID file.link AS 노트, summary AS "다루는 것", dateformat(date, "yy-MM-dd") AS 작성
FROM "career/docs/mentor-notes"
WHERE topic = "평가 지표"
SORT date ASC
```

### 설계 원칙과 함정

```dataview
TABLE WITHOUT ID file.link AS 노트, summary AS "다루는 것", dateformat(date, "yy-MM-dd") AS 작성
FROM "career/docs/mentor-notes"
WHERE topic = "설계 원칙과 함정"
SORT date ASC
```

## 딥러닝 기초

```dataview
TABLE WITHOUT ID file.link AS 노트, summary AS "다루는 것", dateformat(date, "yy-MM-dd") AS 작성
FROM "career/docs/mentor-notes"
WHERE topic = "딥러닝 기초"
SORT date ASC
```

## 인프라 운영

```dataview
TABLE WITHOUT ID file.link AS 노트, summary AS "다루는 것", dateformat(date, "yy-MM-dd") AS 작성
FROM "career/docs/mentor-notes"
WHERE topic = "인프라 운영"
SORT date ASC
```

## 개발 환경

```dataview
TABLE WITHOUT ID file.link AS 노트, summary AS "다루는 것", dateformat(date, "yy-MM-dd") AS 작성
FROM "career/docs/mentor-notes"
WHERE topic = "개발 환경"
SORT date ASC
```

## 미분류

`topic`을 아직 안 넣은 노트. **비어 있어야 정상입니다** — 여기 뭔가 뜨면 그 노트에 `topic`·`summary`를 채우세요.

```dataview
TABLE WITHOUT ID file.link AS 노트, dateformat(date, "yy-MM-dd") AS 작성
FROM "career/docs/mentor-notes"
WHERE !topic AND file.name != "00-index" AND file.name != "backlog"
SORT file.name ASC
```

---

## 읽는 순서

날짜순이 아니라 **개념 의존 순서**입니다. 각 노트의 "선행 노트" 표기를 따라 정리했습니다.

**Two-Tower** — 구조 → 융합 기법 → 버그 사례 → 심화 Q&A

1. [`recsys_20260429_twotower-user-tower.md`](recsys_20260429_twotower-user-tower.md) — User Tower 기본 구조
2. [`recsys_20260612_gate-fusion-twostage.md`](recsys_20260612_gate-fusion-twostage.md) — gate fusion과 two-stage 개념
3. [`recsys_20260703_twotower-training-fusion.md`](recsys_20260703_twotower-training-fusion.md) — In-batch·Log-Q·HNM 정의 **(허브 노트)**
4. [`recsys_20260613_twotower-cold-click-path.md`](recsys_20260613_twotower-cold-click-path.md) — 위 구조에서 실제로 터진 버그
5. [`recsys_20261007_twotower-negatives-gate-fusion-qa.md`](recsys_20261007_twotower-negatives-gate-fusion-qa.md) — negative·Log-Q·gate 심화
6. [`recsys_20261007_twotower-hnm-twostage-qa.md`](recsys_20261007_twotower-hnm-twostage-qa.md) — HNM 실체 규명·two-stage 상세

3번을 4번보다 먼저 읽는 이유: 버그 노트가 gated fusion 4경로 마스킹을 전제로 설명합니다.

**평가 지표** — 전체 지도 → retrieval 실무 → 랭킹 확장

1. [`recsys_20260409_offline-evaluation-metrics.md`](recsys_20260409_offline-evaluation-metrics.md) — 지표 분류 체계
2. [`recsys_20260512_offline_eval_metrics.md`](recsys_20260512_offline_eval_metrics.md) — Recall/Lift/Novelty 실무 해석
3. [`recsys_20260608_lift-vs-auc-ranking-eval.md`](recsys_20260608_lift-vs-auc-ranking-eval.md) — 랭킹·타겟팅으로 확장

---

## 주제별 역참조

여러 노트를 가로지르는 개념. 개념 노트를 따로 만들기 전까지 여기서 찾습니다.

| 개념 | 다루는 노트 |
|---|---|
| In-batch negative / Log-Q | 💡 [`Log-Q Correction`](../concepts/Log-Q Correction.md) · [`20260703`](recsys_20260703_twotower-training-fusion.md) §1 · [`20261007-negatives`](recsys_20261007_twotower-negatives-gate-fusion-qa.md) §3·§5 · [`20260429`](recsys_20260429_twotower-user-tower.md) §5 |
| Gated fusion / dual-sequence | [`20260612-gate`](recsys_20260612_gate-fusion-twostage.md) · [`20260703`](recsys_20260703_twotower-training-fusion.md) §2 · [`20261007-negatives`](recsys_20261007_twotower-negatives-gate-fusion-qa.md) §6 |
| Hard negative mining | [`20260703`](recsys_20260703_twotower-training-fusion.md) §3 · [`20261007-hnm`](recsys_20261007_twotower-hnm-twostage-qa.md) |
| Cold start | [`20260612-coldstart`](recsys_20260612_retrieval-coldstart-calibration.md) §2 · [`20260613`](recsys_20260613_twotower-cold-click-path.md) |
| Lift@K | [`20260512`](recsys_20260512_offline_eval_metrics.md) §2·§3 · [`20260608`](recsys_20260608_lift-vs-auc-ranking-eval.md) |
| 편향 보정 | [`20260813`](recsys_20260813_position-bias-pal.md)(position) · [`20260512`](recsys_20260512_offline_eval_metrics.md) §3(popularity) · [`20260703`](recsys_20260703_twotower-training-fusion.md) §1(Log-Q) |
| 임베딩 공간 설계 | [`20260325`](dl_20260325_embedding-space-mismatch.md) · [`20260403`](recsys_20260403_retrieval-vs-ranking-embedding.md) |

---

## 빈 칸

다른 노트가 참조하지만 아직 이 보관함에 없는 문서.

- **`recsys_20261007_콘텐츠 임베딩 모델 v2-rqvae-sid-qa.md`** — [`20260414`](recsys_20260414_content-embedding-v2-architecture.md) 말미에 후속으로 예고됨 (RVQ·코드북 생성·SID 활용·TIGER/LC-Rec 출처·성능 측정)
- **`mle_serving_20260403_skill-backlog.md`** — [`backlog.md`](backlog.md)가 ONNX 등 5개 항목에서 참조하지만 부재. 이름이 바뀌었는지 확인 필요
- 사내 실험 로그 4건(`20260427_twotower-feature-design`, `20260607_...exp9-a`, `20260611_...exp12-dual-sequence`, `20260615_...exp12-c`) — 회사 레포 문서라 보관함 밖
