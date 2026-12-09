# KPO 장기 실행 배치의 단절과 재실행

> 정리일: 2026-12-07
> 원재료: [Airflow 6분 벽·zombie task](../../mentor-notes/airflow_20260317_6분벽-zombie-task.md) · [KPO 장기 실행 배치 운영 이슈](../../mentor-notes/airflow_20260511_kpo-batch-pipeline-ops.md) · [KPO 로그 스트림 TLS idle 단절](../../mentor-notes/mle_20260723_kpo-log-stream-tls-disconnect.md)

## 한 줄 요약

KPO 태스크가 "실패"로 끝나도 **파드는 멀쩡히 돌고 있을 수 있다** — Airflow가 파드를 감시하는 통로(heartbeat·로그 스트림)가 끊긴 것이므로, 어느 단계·어느 통로에서 끊겼는지 먼저 가르고, 재실행은 새 DAG run으로, 적재는 멱등하게 한다.

## 개념

### 1. 태스크 생명주기 — 어디서 죽었는지가 원인을 가른다

```
scheduled → queued → running → success / failed
                         └─ zombie: running으로 기록됐지만 실행 주체가 없음 → failed 처리
```

| 죽은 단계 | 1차 의심 | 로그 단서 |
|---|---|---|
| queued에서 오래 머묾 | 이미지 풀, 노드 부족 | `ImagePullBackOff` |
| running 시작 직후 | `startup_timeout_seconds` 초과 | `Pod did not start within...` |
| running 중 일정 시간 후 | zombie 판정 / 로그 스트림 idle 단절 | `Zombie task detected` / `[base] None` 반복 |
| running 중 불규칙 | OOM, 노드 축출 | `OOMKilled`, exit 137 |

KPO 파드 기동은 **스케줄링 → 이미지 풀 → 컨테이너 시작** 순이며, 대용량 이미지(PyTorch 등)는 이미지 풀이 가장 오래 걸린다. `startup_timeout_seconds`의 provider 기본값(120초)이 대용량 이미지와 맞지 않을 수 있다. `image_pull_policy="IfNotPresent"`는 노드 캐시를 재사용해 풀 시간을 줄인다.

### 2. Zombie task와 heartbeat

- Worker는 실행 중 주기적으로 DB에 heartbeat를 기록하고, Scheduler는 "마지막 heartbeat가 임계값보다 오래됐나"를 주기적으로 검사한다.
- Airflow 기본 `scheduler_zombie_task_threshold`는 300초. 판정 임계값 + 검사 주기가 겹쳐 "6분 근처에서 죽는" 체감 현상("6분 벽")을 만든다.
- heartbeat 단절 원인: worker 비정상 종료(OOM·노드 재시작), worker 과부하, 네트워크 단절, 파드 축출.

> ⚠️ 원본 간 불일치: 6분 벽 노트는 검사 주기를 `task_runner_check_interval: 60s`로 설명하면서 같은 노트의 설정 예시에는 `ZOMBIE_DETECTION_INTERVAL = 10`을 둔다. "300+60=6분" 산식은 원본의 설명이며 검증되지 않았다. 또한 장기 실행 KPO에서 실제로 관측된 일정 주기 실패는 이후 노트에서 zombie가 아니라 **로그 스트림 idle 단절(아래 3)** 로 확정되었다 — `[base] None` 반복이 보이면 3을 먼저 본다.

### 3. KPO 로그 스트림과 TLS idle 단절 (핵심)

`get_logs=True`인 KPO는 `read_namespaced_pod_log(follow=True)` HTTP 연결로 로그를 따라가며, **이 로그 follow와 파드 완료 감시가 같은 연결에 묶여 있다.**

```
컨테이너 stdout 묵음 (버퍼링 / tqdm 비활성 / 긴 배치 루프)
  → 로그 스트림에 데이터 없음
  → 중간 네트워크 계층(API server ↔ 프록시 ↔ LB)의 idle timeout으로 연결 회수
  → KPO가 스트림 EOF/예외를 파드 완료로 오판 → task failed
  (컨테이너는 계속 실행 중 = orphan pod)
```

| 오해 | 실제 |
|---|---|
| "KPO는 N분 로그 없으면 실패시킨다" | KPO에 그런 임계값은 없다. 실패 트리거는 **중간 네트워크의 idle timeout**이고 환경마다 다르다 |
| `[base] None`이 찍히니 연결은 살아 있다 | `[base] None`은 pod_manager 자체 polling 로그일 뿐. 컨테이너 stdout 데이터가 흐르지 않으면 idle로 간주된다 |

묵음을 만드는 두 원인:
- **Python stdout 버퍼링** — 파이프 환경에서는 블록 단위 버퍼링이라 `print`/`logging`이 즉시 나가지 않는다 → `PYTHONUNBUFFERED=1`
- **`tqdm(disable=not sys.stdout.isatty())` 관용구** — 파이프 환경(isatty=False)에서 `\r` 로그 오염을 막으려는 의도는 맞지만, **대체 로그가 없으면 완전 묵음**이 된다

대응 레이어:

| 레이어 | 방법 | 트레이드오프 |
|---|---|---|
| 애플리케이션 | **시간 기반** 진행 로그(예: 30초마다) | 가장 확실·저비용. 정석 |
| KPO 설정 | `get_logs=False` | 문제 소멸, 대신 UI 실시간 로그 상실 |
| provider 버전 | 신버전의 재연결 로직 | 호환성 검증 필요, 환경 의존 |
| 인프라 | idle timeout 상향 | 공용 인프라라 손대기 어려움 |

```python
last_log_t = time.time()
for i, batch in enumerate(loader):
    ...
    if time.time() - last_log_t >= 30:   # 건수 기반(i % N) 금지: 처리 느리면 묵음
        logger.info(f"batch {i}/{total}")
        last_log_t = time.time()
```

로그량은 목적이 아니라 **연결 keep-alive**가 목적이므로 촘촘한 쪽이 유리하다.

### 4. exit 137 — `reason`으로 가른다

| reason | 의미 | 조치 방향 |
|---|---|---|
| `OOMKilled` | 메모리 limit 초과 | 증설 또는 청크 처리, 규모 제한 |
| `EvictionByEvictionAPI` | 노드 정리(Karpenter 등) 중 축출 | `karpenter.sh/do-not-disrupt: "true"` |

OOM은 디스크 크기가 아니라 **역직렬화(pickle 등) 피크 + 결과 객체 구성**까지 합친 메모리 상주량으로 본다.

### 5. task clear 재실행 함정

`task clear`는 **같은 dag_run을 재사용**하고, pod_manager가 이전 경과 시간을 `sinceSeconds`로 요청해 오래된 로그부터 받으려다 연결이 더 빨리 실패한다.
→ 재실행은 **새 DAG run(Trigger DAG)** 으로. 수동 트리거 DAG는 기준일을 `Param`/conf로 오버라이드할 수 있게 설계한다.
→ 이미 끊긴 태스크의 파드가 아직 Running이면 `kubectl logs`로 실제 완주를 확인한 뒤 Mark Success로 복구할 수 있다.

### 6. BQ streaming buffer 충돌 — 배치 적재는 Load Job

| 방식 | 특징 | 배치 |
|---|---|---|
| `insert_rows_json` (streaming insert) | 데이터가 streaming buffer에 수 시간 잔류, 그동안 해당 파티션 DML 불가 | ❌ |
| Load Job + `WRITE_TRUNCATE` + 파티션 데코레이터(`table$YYYYMMDD`) | 파티션을 원자적으로 교체, DELETE 없이 멱등 | ✅ |

재시도가 "DELETE 후 재삽입"이면 1차 실행의 streaming buffer 때문에 `BadRequest`로 막힌다.

### 7. 이슈는 연쇄로 온다

```
dev 규모 제한 누락 → 전체 데이터 처리 → 로그 단절로 failed
  → task clear → 더 빨리 실패
  → 새 run → 샘플링 버그로 규모 여전 → 다음 태스크에서 OOM
  → 증설 후 재실행 → 앞 실행의 streaming buffer와 DML 충돌
```

## 언제 쓰나 / 함정

- **KPO 태스크 failed인데 파드는 Running** → 로그 스트림 단절 의심. 실패를 코드 버그로 단정하기 전에 파드 상태부터 본다
- **모든 KPO에 `PYTHONUNBUFFERED=1`**, 장기 루프에는 **시간 기반** 로그를 기본으로 넣는다
- **"N분이니 그보다 짧게 찍으면 된다"는 가정 금지** — idle timeout은 KPO가 아니라 네트워크가 정한다
- **재실행은 새 DAG run** — task clear 금지
- **dev는 규모 상한 필수**, 상한을 하드코딩으로 꺼두지 않는다. 유형별(예: warm/cold) 상한은 **독립** 예산으로 — 단일 예산이면 한쪽이 다 소진해 다른 쪽이 0이 되는 버그
- **BQ 파티션 배치 적재는 Load Job `WRITE_TRUNCATE`** — streaming insert + DML 재시도는 충돌
- exit 137은 OOM과 축출이 같다 — `reason` 필드 확인

## 우리 사례

- [6분 벽·zombie task](../../mentor-notes/airflow_20260317_6분벽-zombie-task.md) — 학습 Pod가 일정 시간대에 failed/zombie 처리되는 현상을 이해하려고 생명주기·heartbeat·KPO 기동 단계·`startup_timeout_seconds`를 정리한 기초 노트
- [KPO 장기 실행 배치 운영 이슈](../../mentor-notes/airflow_20260511_kpo-batch-pipeline-ops.md) — 추천 모델(twotower) 임베딩 적재 배치에서 로그 단절 → task clear → OOM → streaming buffer 충돌이 연쇄로 발생. dev 샘플링 분기·warm/cold 독립 상한·Load Job 전환으로 정리
- [KPO 로그 스트림 TLS idle 단절](../../mentor-notes/mle_20260723_kpo-log-stream-tls-disconnect.md) — twotower 일일 학습이 loss 정상 수렴 중 중단. tqdm 비활성 + 대체 로그 부재로 stdout이 묵음이었던 것이 원인. 시간 기반 로그 추가로 대응하고 다른 모델 루프 점검 체크리스트를 남김
