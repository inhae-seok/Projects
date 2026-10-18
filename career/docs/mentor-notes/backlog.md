---
tags:
  - mentor-note
  - backlog
---

# 역량 백로그

> 학습이 필요한 기술을 역할·난이도별로 기록합니다.
> 분류: `mle` / `ds` / `de` / `python` × `기초` / `중급` / `고급`
> 상세 학습 노트: `personal-dev/docs/mentor-notes/` 또는 `personal-dev/docs/`

---

## MLE

### Kubernetes Taint & Toleration

| 항목 | 내용 |
|------|------|
| 분류 | mle-기초 |
| 등록일 | 2026-04-08 |
| 상태 | 미학습 |
| 관련 문서 | [`mle_20260408_k8s-taint-toleration.md`](mle_20260408_k8s-taint-toleration.md) |
| 한 줄 요약 | DAG 전용 노드 격리 메커니즘. Taint + Toleration 둘 다 매칭돼야 Pod 스케줄링됨. 격리 비용(노드 낭비) 트레이드오프 인지 필요 |

### ONNX

| 항목 | 내용 |
|------|------|
| 분류 | mle-기초 |
| 등록일 | 2026-04-03 |
| 상태 | 미학습 |
| 관련 문서 | `personal-dev/docs/mentor-notes/mle_serving_20260403_skill-backlog.md` |
| 한 줄 요약 | PyTorch 모델을 Triton 서빙 가능 형식으로 변환할 때 필요. `dynamic_axes` 이해 필수 |

### TensorRT INT8

| 항목 | 내용 |
|------|------|
| 분류 | mle-중급 |
| 등록일 | 2026-04-03 |
| 상태 | 미학습 |
| 관련 문서 | `personal-dev/docs/mentor-notes/mle_serving_20260403_skill-backlog.md` |
| 한 줄 요약 | 실시간 서빙 레이턴시(~20ms) 달성의 핵심. calibration 데이터 품질이 모델 정확도에 직결 |

### Triton Inference Server

| 항목 | 내용 |
|------|------|
| 분류 | mle-기초 |
| 등록일 | 2026-04-03 |
| 상태 | 미학습 |
| 관련 문서 | `personal-dev/docs/mentor-notes/mle_serving_20260403_skill-backlog.md` |
| 한 줄 요약 | 랭커 모델 v1 실시간 추론 엔진. config.pbtxt 이름·타입이 SDK와 정확히 일치해야 함 |

### Python SDK 패키징

| 항목 | 내용 |
|------|------|
| 분류 | mle-기초 |
| 등록일 | 2026-04-03 |
| 상태 | 미학습 |
| 관련 문서 | `personal-dev/docs/mentor-notes/mle_serving_20260403_skill-backlog.md` |
| 한 줄 요약 | 랭커 모델 v1_sdk를 수정·배포할 때 모델러 책임. 버전 업 없이 배포하면 API 서버가 구버전 사용 |

### tritonclient

| 항목 | 내용 |
|------|------|
| 분류 | mle-기초 |
| 등록일 | 2026-04-03 |
| 상태 | 미학습 |
| 관련 문서 | `personal-dev/docs/mentor-notes/mle_serving_20260403_skill-backlog.md` |
| 한 줄 요약 | SDK가 Triton과 통신하는 라이브러리. InferInput dtype 불일치 시 400 에러 |

---

## DS

---

## DE

---

## Python
