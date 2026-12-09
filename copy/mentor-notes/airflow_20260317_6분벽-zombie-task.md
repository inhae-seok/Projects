# Airflow "6분 벽" 완전 이해 가이드

> 주제: airflow | 날짜: 2026-03-17 | 출처: airflow-dag-specialist
> 정리본: [KPO 장기 실행 배치의 단절과 재실행](../docs/concepts/airflow_20261207_kpo-long-running-batch.md)

---

### 1. Airflow "6분 벽"이란?

#### 무슨 현상인가

DAG을 트리거하거나 KPO 태스크를 실행했는데, **항상 6분 근처에서 태스크가 failed 또는 zombie로 처리**되는 현상이다. 실제로 Pod는 멀쩡히 실행 중인데 Airflow가 먼저 "이 태스크 죽었다"고 판단해버린다.

#### 왜 하필 6분인가

6분은 단일 설정값이 아니다. 여러 타임아웃 설정이 겹쳐서 만들어지는 구간이다.

```
[Airflow Scheduler 입장]
태스크가 queued 상태로 너무 오래 있거나,
running 상태인데 heartbeat가 안 오면
→ "이 태스크 zombie야" 판정

관련 설정값들:
- scheduler_zombie_task_threshold: 300s (5분)  ← 핵심
- task_runner_check_interval: 60s             ← 체크 주기
  → 300 + 60 = 최대 360초(6분)까지 zombie 판정 지연 가능
```

즉, "zombie 판정 기준(5분) + 체크 주기(1분) = 6분"이 현장에서 경험하는 벽이다.

**DS가 알아야 하는 이유**: 모델 학습 전처리처럼 초기 세팅에 시간이 걸리는 태스크는 이 구간에서 억울하게 죽을 수 있다.

---

### 2. Airflow Task 생명주기

#### 전체 흐름

```
[DAG 트리거]
      |
      v
  scheduled      ← Scheduler가 "이 태스크 실행할 시간이다" 판단
      |
      v
   queued        ← Worker 자리 기다리는 중 (줄 서기)
      |
      v
  running        ← Worker가 태스크 실제 실행 중
      |
   +--+--+
   |     |
   v     v
success failed   ← 정상 종료 / 에러 종료

* 특수 상태: zombie (running인데 신호 끊김) → 자동으로 failed 처리
```

#### 각 단계에서 무슨 일이 일어나는가

**scheduled**: Scheduler가 DAG 파일을 파싱하고 실행 조건(시간, 앞 태스크 완료 여부)을 확인. 조건이 맞으면 태스크를 DB에 "queued 대기열"에 올린다.

**queued**: 실행을 기다리는 상태. Worker 자리가 날 때까지 대기. KPO라면 이 단계에서 Kubernetes API에 Pod 생성 요청을 보낸다. **여기서 오래 걸리면 이미지 풀 시간, 노드 부족 등이 원인이다.**

**running**: Worker가 태스크 코드를 실제로 실행하는 상태. KPO는 이 상태에서 Pod의 로그를 폴링하며 살아있는지 확인. **이 상태에서 heartbeat가 끊기면 zombie 판정 위험이 있다.**

**DS가 알아야 하는 이유**: "태스크 실패"가 실제 코드 버그인지, 인프라 타임아웃인지 구분하려면 어느 단계에서 죽었는지 알아야 한다.

---

### 3. Heartbeat 메커니즘

#### 개념: "나 살아있어요" 신호

Airflow Worker는 태스크를 실행하면서 주기적으로 Airflow DB에 "현재 시각"을 기록한다. 이것이 heartbeat다.

```
[Worker] ─── 30초마다 ──→ [Airflow DB] last_heartbeat = now()
[Scheduler] ─ 주기적으로 ─→ DB 조회: "last_heartbeat가 너무 오래됐나?"
```

비유: 등산 중에 30분마다 안전센터에 문자를 보내는 것. 문자가 끊기면 수색대가 출동한다.

#### heartbeat가 끊기는 주요 원인
- Worker 프로세스가 비정상 종료됨 (OOM, 노드 재시작)
- Worker가 너무 바빠서 heartbeat 전송이 지연됨
- KPO에서 네트워크 단절

#### 관련 설정

```python
# airflow.cfg 또는 환경변수
AIRFLOW__SCHEDULER__SCHEDULER_HEARTBEAT_SEC = 5           # Scheduler 자체 heartbeat 주기
AIRFLOW__SCHEDULER__ZOMBIE_DETECTION_INTERVAL = 10        # Zombie 체크 주기 (초)
AIRFLOW__SCHEDULER__SCHEDULER_ZOMBIE_TASK_THRESHOLD = 300 # 이 시간(초) 이상 heartbeat 없으면 zombie
```

**DS가 알아야 하는 이유**: heartbeat 설정을 모르면 "내 모델 학습 코드가 잘못됐나?" 삽질을 하게 된다. 실제로는 인프라 신호 문제인 경우가 많다.

---

### 4. Zombie Task

#### 무엇인가

Running 상태로 기록되어 있는데 실제로는 Worker가 죽어버린 태스크. 좀비처럼 "살아있다고 기록"되어 있지만 실제로는 없는 상태다.

#### 언제 발생하는가

| 상황 | 설명 |
|------|------|
| Worker 노드 재시작 | EKS 노드가 갑자기 내려감 |
| OOM Killed | 메모리 부족으로 Worker 프로세스가 OS에 의해 강제 종료 |
| 네트워크 파티션 | Worker는 살아있지만 Airflow DB와 통신 불가 |
| Pod Eviction | KPO Pod가 리소스 부족으로 퇴출됨 |

#### Airflow가 감지하는 방식

```sql
-- Scheduler가 주기적으로 실행
SELECT * FROM task_instance
WHERE state = 'running'
  AND latest_heartbeat < NOW() - INTERVAL '300 seconds'
-- 조건에 걸리면 state를 'failed'로 변경 + zombie 이벤트 로그 기록
```

#### KPO의 zombie 감지는 조금 다르다

KPO는 Worker가 "Pod 상태를 폴링"하는 방식이라 heartbeat 메커니즘이 일반 태스크와 다르게 동작한다.

```
[KPO Worker] → K8s API 폴링: "이 Pod 아직 Running이야?"
               Pod 상태가 응답 없으면 → 태스크 failed 처리
```

**DS가 알아야 하는 이유**: 모델 학습 Pod가 갑자기 사라졌을 때 zombie log를 보면 원인(OOM인지, 노드 문제인지)을 추적할 수 있다.

---

### 5. KPO Pod가 뜨는 과정과 타임아웃 설정

#### Pod가 뜨는 전체 과정

```
[Airflow KPO 태스크 실행]
        |
        v
1. K8s API에 Pod 생성 요청 전송
        |
        v
2. K8s Scheduler가 Pod를 적합한 노드에 배치
   (노드 리소스 확인, affinity 룰 적용)
        |
        v
3. 해당 노드의 kubelet이 이미지 풀 시작
   (ECR에서 이미지 다운로드)
        |
        v
4. 컨테이너 시작 (python -m src.train 실행)
        |
        v
5. KPO Worker가 Pod 로그 폴링 + 상태 모니터링
```

#### 각 단계별 소요 시간

| 단계 | 일반 소요 시간 | 느려질 수 있는 상황 |
|------|--------------|-------------------|
| Pod 스케줄링 | 수 초 | 노드 부족, GPU 노드 경합 |
| 이미지 풀 | 30초 ~ 3분 | ECR 이미지 크기, 캐시 미스 |
| 컨테이너 시작 | 수 초 | 초기화 코드 복잡도 |

**이미지 풀이 핵심 원인인 경우가 많다.** 4GB짜리 PyTorch 이미지를 매번 풀하면 쉽게 5분을 넘긴다.

#### 타임아웃 관련 주요 KPO 설정

```python
from airflow.providers.cncf.kubernetes.operators.kubernetes_pod import KubernetesPodOperator

task = KubernetesPodOperator(
    task_id="train_model",
    image=f"{ECR_URI}:{IMAGE_TAG}",

    # Pod가 Running 상태가 될 때까지 기다리는 최대 시간 (초)
    # 기본값: 120초 → 이미지 풀이 오래 걸리면 여기서 죽음
    startup_timeout_seconds=600,

    # 전체 태스크 실행 타임아웃
    execution_timeout=timedelta(hours=3),

    # IfNotPresent: 노드에 캐시된 이미지 있으면 재사용 → 풀 시간 단축
    # Always: 매번 새로 풀 → 느리지만 항상 최신 이미지 보장
    image_pull_policy="IfNotPresent",

    retries=2,
    retry_delay=timedelta(minutes=3),
    is_delete_operator_pod=True,
    get_logs=True,
)
```

**DS가 알아야 하는 이유**: `startup_timeout_seconds` 기본값(120초)이 대용량 PyTorch 이미지와 맞지 않아 "이미지 풀 중에 타임아웃"이 자주 발생한다. 이 설정 하나로 해결되는 경우가 많다.

---

### 6. "6분 벽" 이슈 해결 체크리스트

#### 진단 순서

```
[1단계] 언제 죽는가?
    - queued 상태에서 죽음   → 이미지 풀 / 노드 부족
    - running 시작 직후 죽음 → startup_timeout_seconds
    - running 6분 후 죽음   → zombie_task_threshold
    - running 중 랜덤하게 죽음 → OOM / heartbeat 지연

[2단계] 로그에 뭐라고 나오는가?
    - "Zombie task detected"        → zombie_task_threshold 문제
    - "Pod did not start within..." → startup_timeout_seconds 문제
    - "OOMKilled"                   → 메모리 리소스 설정 문제
    - "ImagePullBackOff"            → ECR 접근 / 이미지 태그 문제
```

#### 상황별 권장 설정

| 상황 | 주요 원인 | 권장 수정 |
|------|----------|---------|
| 4GB+ PyTorch 이미지 | 이미지 풀 > 120초 | `startup_timeout_seconds=600` |
| GPU 노드 경합 | 스케줄링 대기 길어짐 | `startup_timeout_seconds=900` |
| 전처리 초기화 5분+ | zombie 판정 선행 | `ZOMBIE_TASK_THRESHOLD=900` |
| OOM으로 반복 실패 | memory limit 부족 | `limits.memory` 2배 증가 |

---

### 요약

| 개념 | 핵심 한 줄 |
|------|-----------|
| 6분 벽 | zombie threshold(5분) + 체크 주기(1분)가 합쳐진 현상 |
| Task 생명주기 | queued에서 오래 걸리면 이미지/노드 문제, running에서 죽으면 heartbeat/OOM 문제 |
| Heartbeat | Worker가 주기적으로 "살아있음"을 DB에 기록하는 신호 |
| Zombie task | Running으로 기록됐지만 Worker가 실제로는 없는 상태 |
| Pod 시작 과정 | 스케줄링 → 이미지 풀 → 컨테이너 실행, 이미지 풀이 가장 오래 걸림 |
| 핵심 설정값 | `startup_timeout_seconds`, `ZOMBIE_TASK_THRESHOLD`, `image_pull_policy` |
