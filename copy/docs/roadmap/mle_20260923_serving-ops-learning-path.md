# 모델 서빙 API 운영을 위한 학습 로드맵 (DS → 서빙·인프라)

> 작성: 2026-09-23
> 계기: PR #54(Triton KEDA replicas 충돌) 검토 중 KEDA·ArgoCD·Triton이 모두 처음 듣는 개념이라 운영·이슈 대응이 어려움
> 지형도: [infra-map.md](../../mentor-notes/infra-map.md) — 이 로드맵의 진도표로 쓴다
> 관련: [mle_20260403_serving-skill-backlog.md](./mle_20260403_serving-skill-backlog.md)
> ⚠️ 책 제목·출판사·판본·번역본 유무는 Claude 학습 데이터(2026-06) 기준 — 구매 전 확인

---

## 0. 무엇을 배워야 하나

부족한 건 ML이 아니라 **"모델 바깥"**이다. 서빙 API 운영은 다섯 층이다.

| 층 | 모르면 생기는 일 (실제 사례) | 지형도 |
|---|---|---|
| 1. 컨테이너·쿠버네티스 | 파드 재시작, NotReady, replicas, 노드 축출을 읽지 못함 | ②~⑥ |
| 2. 배포 (GitOps·ArgoCD) | 머지했는데 반영 안 됨, 수동 Sync, KEDA↔selfHeal 충돌(PR #54) | ⑧ |
| 3. 모델 서빙 구조 | API 서버와 Triton이 왜 나뉘는지, ranker가 어디서 도는지 | ④·⑨ |
| 4. API 서버 동작 | perf 타임아웃 원인(이벤트 루프 블로킹), 신규 커넥션 워밍 | ⑤ |
| 5. 운영·관측 | 지연 p99, 빈 응답, "원인이 뭐야"에 답하기 | 전체 |

---

## 1단계 — 쿠버네티스 기초 (최우선, 2~3주)

| 자료 | 용도 | 판단 |
|---|---|---|
| **『시작하세요! 도커/쿠버네티스』** (용찬호, 위키북스) | **첫 책** | 도커부터 쌓아 올려서 도커도 처음인 경우에 맞다. 실습 환경 제약이 적다 |
| 『쿠버네티스 완벽 가이드』 (아오야마 마사야, 길벗) | **두 번째 책 / 사전** | 리소스별로 필드까지 다루는 두꺼운 레퍼런스. 첫 책으로는 무겁고, 첫 책 이후 "이 필드 뭐지"를 찾는 용도로 좋다 |
| 『컨테이너 인프라 환경 구축을 위한 쿠버네티스/도커』 (조훈 외, 길벗) | 선택 | 실습이 충실하나 **Vagrant+VirtualBox 기반이라 Apple Silicon Mac에서 실습 환경 구성이 까다로울 수 있다** |
| 인프런 「대세는 쿠버네티스」 | 강의 대안 | 개념 그림이 좋음 |
| [kubernetes.io/ko](https://kubernetes.io/ko/docs/concepts/) 개념 문서 | 사전 | 워크로드·서비스·스케줄링 |

- 위 세 책은 2020~2021년 출간이라 **쿠버네티스 버전이 오래됐다.** 도커 런타임(dockershim)이 1.24에서 제거됐고 일부 API 버전(예: `autoscaling/v2beta2`)도 사라졌다. 개념 학습에는 지장 없지만, 명령어·YAML이 안 먹으면 버전 차이부터 의심한다
- **연결 방법**: Deployment를 배운 날 `triton/templates/deployment.yaml`과 `fastapi/k8s/` overlay를 같이 연다

## 2단계 — ML 시스템 전체 구조 (1단계와 병행)

- **『머신러닝 시스템 설계』** (칩 후옌, 한빛미디어 / *Designing Machine Learning Systems*) — **가장 먼저 살 책.** 7장(배포와 예측 서비스)과 8장(분포 변화와 모니터링)이 업무와 직결된다
- [Made With ML](https://madewithml.com) — 학습부터 서빙·CI/CD까지 한 흐름으로
- (대안) [DataTalksClub MLOps Zoomcamp](https://github.com/DataTalksClub/mlops-zoomcamp)

## 3단계 — 우리 스택의 도구별 문서 (이슈가 날 때 해당 페이지만)

| 도구 | 먼저 볼 페이지 | 필요했던 이슈 |
|---|---|---|
| ArgoCD · [argo-cd.readthedocs.io](https://argo-cd.readthedocs.io) | Core Concepts → Automated Sync Policy → Diffing Customization | 수동 Sync, selfHeal, `ignoreDifferences` |
| Triton · [triton-inference-server/tutorials](https://github.com/triton-inference-server/tutorials) | Conceptual Guide Part 1~2 | Triton의 역할, API 서버와 분리된 이유 |
| FastAPI · [fastapi.tiangolo.com](https://fastapi.tiangolo.com) | "Concurrency and async / await" | perf 타임아웃(이벤트 루프 블로킹) |
| KEDA · [keda.sh](https://keda.sh) | Concepts → Cron scaler | 야간 0대 (정의는 `kurly-dsd-mlops-k8s-nodes/keda/`) |
| Karpenter · [karpenter.sh](https://karpenter.sh) | Concepts → NodePools, Disruption | 9/18 Triton 노드 교체 장애, GPU 노드 생성·삭제 |

Triton 한 줄: **모델 추론만 전담하는 NVIDIA 서버 프로그램.** 우리는 FastAPI가 요청 처리·후보 추출을 하고 ranker 점수 계산만 Triton에 맡긴다.

## 4단계 — 운영·장애 대응

- **『사이트 신뢰성 엔지니어링』** (구글, 제이펍 / 원문 [sre.google/books](https://sre.google/books/) 무료) — 6장 "분산 시스템 모니터링"(네 가지 황금 신호)과 postmortem 장만 먼저
- (대안) *Reliable Machine Learning* (Chen·Murphy 외, O'Reilly) — 번역본 미확인

---

## 책별 추천 챕터 (목차는 2026-09-23 출판사 페이지로 확인, 절 내용은 제목 기준 추정)

### 『시작하세요! 도커/쿠버네티스』 개정판 (2021-06) — 통독용
| 구분 | 장 | 우리 사례 |
|---|---|---|
| 필독 | 1 도커란? · 2 도커 엔진 | 서빙 이미지 빌드, torch CPU 휠로 이미지 축소 |
| 필독 | 6 쿠버네티스 시작하기 | 파드·ReplicaSet·Deployment·Service — 재시작, revision, NotReady |
| 필독 | 7 리소스의 관리와 설정 | 네임스페이스·ConfigMap·Secret — reranker ConfigMap 핫배포 |
| 필독 | 11 배포를 위한 고급 설정 | 리소스 제한·스케줄링 — OOM(exit 137), Triton GPU nodeSelector·toleration |
| 필독 | 12 커스텀 리소스와 컨트롤러 | KEDA ScaledObject·ArgoCD Application이 CRD — ArgoCD가 ScaledObject 의미를 모르는 이유 |
| 필요 시 | 8 인그레스 · 10 ServiceAccount·RBAC · 14 모니터링 | 서비스 주소·stg 503 / IRSA·kubectl Forbidden / Prometheus |
| 건너뜀 | 3 스웜 · 4 컴포즈 · 5 설치 · 9 PV/PVC · 13 기타 오브젝트 | 미사용이거나 EKS가 대신함. 로컬 실습용 설치만 훑기 |

### 『쿠버네티스 완벽 가이드』 (2021-07, k8s 1.18) — 사전용
| 장 | 찾아볼 때 |
|---|---|
| 5 워크로드 API · 6 서비스 API | Deployment 업데이트 전략(`maxUnavailable`), Service 동작 |
| 9 리소스 관리와 오토 스케일링 | requests/limits, HPA — KEDA가 내부적으로 HPA를 만든다 |
| 10 헬스 체크와 컨테이너 라이프사이클 | readiness/liveness/startup probe — `/ready`, prod readinessProbe 부재 백로그 |
| 11 메인터넌스와 노드 정지 | drain·PDB — Karpenter 축출, 9/18 Triton 노드 교체 장애 |
| 12 유연한 고급 스케줄링 | taint·toleration·affinity — GPU 노드 배치 |
| 14 매니페스트 범용화 OSS | Helm·Kustomize — `triton/` 차트, `overlays/` 구조 |
| 16 컨테이너 로그 집계 · 17 CI/CD | 로그 수집 / GitOps (ArgoCD 수록 여부 미확인) |

### 『머신러닝 시스템 설계』
7장(모델 배포와 예측 서비스) · 8장(데이터 분포 시프트와 모니터링) · **10장(MLOps 인프라와 도구 — 지형도 전체의 개론)** · 9장(프로덕션 테스트: A/B·섀도·카나리)은 선택

### 『사이트 신뢰성 엔지니어링』 (원서 장 번호)
6장 분산 시스템 모니터링 → 12장 효과적인 문제 해결 → 15장 포스트모템 문화 → 4장 서비스 수준 목표(SLO)

---

## 공부 방식

1. **이론 1 : 우리 코드 1** — 개념을 읽은 날 우리 레포에서 같은 것을 찾는다
2. **이슈가 가장 좋은 교재** — 이슈 중 `/mlops-explain`으로 질문 → 지형도에 누적 → 한 달 뒤 `/mlops-explain --map`으로 빈 층 확인 → 다음 챕터
3. **우선순위**: 『머신러닝 시스템 설계』 7·8장 → 『시작하세요! 도커/쿠버네티스』 → 이슈마다 도구 공식 문서 → 『쿠버네티스 완벽 가이드』는 사전으로

## 진도

| 단계 | 상태 | 메모 |
|---|---|---|
| 1. 쿠버네티스 기초 | 미시작 | |
| 2. ML 시스템 구조 | 미시작 | |
| 3. 도구 문서 | 부분 | KEDA·ArgoCD sync 개념은 PR #54로 지형도 ④-3·⑧-6에 정리 |
| 4. 운영·관측 | 미시작 | |
