# Airflow KPO 장기 실행 배치 파이프라인 운영 이슈

> 작성일: 2026-05-11  
> 참고 레포: `kurly-dsd-personalized-recommendation-model-hub`  
> 관련 티켓: DSD-1142
> 정리본: [KPO 장기 실행 배치의 단절과 재실행](../docs/concepts/airflow_20261207_kpo-long-running-batch.md)

## 목차

1. [TLS Handshake Timeout — 로그 단절 구조 이해](#1-tls-handshake-timeout)
2. [task clear 재실행 시 더 빨리 실패하는 이유](#2-task-clear-sinceSeconds-누적)
3. [OOMKilled — 메모리 초과 진단과 dev/prod 규모 분리](#3-oomkilled)
4. [BigQuery streaming buffer 충돌 — 배치에서 Load Job을 써야 하는 이유](#4-bq-streaming-buffer-충돌)
5. [이슈 연쇄 패턴](#5-이슈-연쇄-패턴)

---

## 1. TLS Handshake Timeout

### 왜 발생하는가

Python 프로세스는 stdout을 기본적으로 **8KB 단위로 버퍼링**한다.  
즉, `print()` / `logging.info()`를 호출해도 버퍼가 차기 전까지는 실제로 출력이 나가지 않는다.

Airflow의 `pod_manager`는 컨테이너 로그를 스트리밍으로 받아서 UI에 표시한다.  
로그가 오랫동안 오지 않으면 `polling fallback` 모드로 전환되어 5분마다 `[base] None`을 출력한다.  
이 상태가 지속되면 결국 TLS 연결이 끊어지고 Airflow는 task를 **실패로 처리**하지만,  
**컨테이너(실제 스크립트)는 계속 실행 중**이다.

```
Python stdout 버퍼링 → 로그 미전달 → pod_manager polling fallback
  → [base] None 반복 → TLS 연결 단절 → Airflow task failed
  (but 컨테이너는 계속 살아 있음)
```

### 핵심 해결책

**`PYTHONUNBUFFERED: "1"`** — Python stdout 버퍼링을 해제해서 출력을 즉시 flush한다.  
모든 KPO task의 `env_vars`에 선제적으로 추가해야 한다.

**시간 기반 로그** — 대용량 처리 루프에서 30초마다 진행 상황을 출력한다.

```python
# ❌ 건수 기반 — 처리 속도가 느리면 수십 초 묵음 구간 발생
if i % 10000 == 0:
    logging.info(f"{i}건 처리")

# ✅ 시간 기반 — 항상 30초 이내에 로그가 나옴
if time.time() - _last_log_t >= 30:
    logging.info(f"진행 중: {i+1:,} / {total:,}")
    _last_log_t = time.time()
```

---

## 2. task clear sinceSeconds 누적

### 왜 재실행하면 더 빨리 실패하는가

Airflow에서 `task clear`로 재실행하면 **동일한 `dag_run`을 재사용**한다.  
`pod_manager`는 이전 실행의 경과 시간을 `sinceSeconds=N`으로 기억하고,  
재실행 시 "N초 이전 로그부터 받아오라"는 요청을 보낸다.  
N이 크면 클수록 오래된 로그를 받으려다 TLS 연결 자체가 더 빨리 실패한다.

```
task clear → 동일 dag_run 재사용 → sinceSeconds=이전 경과 시간(예: 4850초)
  → "4850초 전 로그부터 받아라" → TLS handshake 조기 실패
```

### 올바른 재실행 방법

**항상 새 DAG run("Trigger DAG")으로 재실행** — sinceSeconds가 0에서 다시 시작된다.

`schedule_interval=None` DAG는 `Param`으로 기준일을 오버라이드할 수 있도록 설계해야 한다:
```python
# Trigger DAG w/ config
{"target_date": "2026-05-11 00:00:00"}
```

---

## 3. OOMKilled

### exit_code 137의 두 가지 의미

exit_code 137은 OOMKilled와 Karpenter 축출 모두 동일하게 발생한다.  
**`reason` 필드로 구분해야 한다.**

| reason | 의미 | 조치 |
|--------|------|------|
| `OOMKilled` | 메모리 limit 초과 | memory 증설 또는 청크 처리 |
| `EvictionByEvictionAPI` | Karpenter가 노드 정리 중 pod 축출 | `karpenter.sh/do-not-disrupt: "true"` 추가 |

### 왜 OOM이 발생했는가 (twotower 사례)

`user_embeddings.pkl` 약 500만 명 처리:
- `float32 × 500만 × 128dim = 약 2.5GB`
- pickle 역직렬화 시 메모리 피크: 원본 크기의 약 2배
- 결과 records 구성까지 포함하면 **6GB+ 이상** → 16GB KPO 한도 초과

### dev/prod 규모 분리 패턴 (필수)

dev에서도 동일한 코드를 돌리되, 처리 규모를 제한해야 한다.  
**`DEV_SAMPLING: "False"` 하드코딩은 절대 금지** — dev에서 전체 데이터 처리 시 TLS timeout + OOM 연쇄 발생.

```python
# DAG env_vars
env_vars={
    **_env_common,
    "DEV_SAMPLING": "True" if ENV == "dev" else "False",
}
```

```yaml
# config.yaml
infer:
  max_warm_users: 100000   # dev 기본값 (각 유형 독립 상한)
  max_cold_users: 100000

overrides:
  prod:
    infer:
      max_warm_users: ~    # null = 제한 없음
      max_cold_users: ~
```

**warm/cold 샘플링 독립 분리의 중요성:**  
단일 budget 방식(`max_infer_users=100K`)을 쓰면 warm 유저가 100K를 전부 소진해  
cold_budget = max(0, 100K - 100K) = 0 이 되어 cold start 유저가 전혀 처리되지 않는 버그 발생.

---

## 4. BQ streaming buffer 충돌

### streaming insert vs Load Job의 근본 차이

BQ에는 두 가지 데이터 삽입 방식이 있다:

| 방식 | 특징 | 배치 적합성 |
|------|------|-----------|
| `insert_rows_json` (streaming insert) | 실시간 삽입, 수 시간 streaming buffer 잔류 | ❌ |
| Load Job (`load_table_from_file`) | 배치 적재, WRITE_TRUNCATE 지원 | ✅ |

### 왜 충돌이 발생했는가

```
1차 실행: insert_rows_json으로 파티션에 삽입
  → streaming buffer에 데이터 잔류 (수 시간)
  
2차 실행(재시도): DML DELETE로 오늘 파티션 데이터 삭제 시도
  → BadRequest: streaming buffer가 있는 파티션은 DML 불가
```

### 올바른 패턴 — Load Job WRITE_TRUNCATE

파티션 데코레이터(`table_id$YYYYMMDD`)에 Load Job을 쓰면 **파티션 전체를 원자적으로 교체**한다.  
DELETE 없이도 멱등성이 보장된다.

```python
# 파티션 데코레이터로 오늘 파티션 지정
partition_table = f"{table_id}${base_date.replace('-', '')}"

body = "\n".join(json.dumps(r, ensure_ascii=False) for r in records)

job_config = bigquery.LoadJobConfig(
    write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE,  # 파티션 교체
    schema=schema,
    source_format=bigquery.SourceFormat.NEWLINE_DELIMITED_JSON,
)
job = client.load_table_from_file(
    io.BytesIO(body.encode()), partition_table, job_config=job_config
)
job.result()
```

**배치 파이프라인에서 BQ 파티션에 적재할 때는 항상 Load Job WRITE_TRUNCATE가 정답.**

---

## 5. 이슈 연쇄 패턴

실제로 이 이슈들은 하나씩 따로 오지 않고 연쇄적으로 발생한다:

```
dev 샘플링 미적용 (DEV_SAMPLING="False" 하드코딩)
  └─ 전체 데이터(500만+) 처리 → TLS timeout → task failed
       └─ task clear 재실행 → sinceSeconds 누적 → 더 빨리 TLS 실패
            └─ 새 DAG run 재실행 → 샘플링 버그(cold=0)로 규모 여전히 큼
                 └─ infer 성공 → upload task에서 pkl 500만 명 처리 → OOM
                      └─ 메모리 증설 후 재실행 → 이전 streaming insert buffer 잔류 → DML 충돌
```

### 운영 원칙 요약

| 원칙 | 이유 |
|------|------|
| 모든 KPO에 `PYTHONUNBUFFERED: "1"` | Python stdout 버퍼링 해제 → 로그 즉시 전달 |
| 로그는 시간 기반(30초) | 건수 기반은 처리 느릴 때 묵음 구간 → TLS 단절 |
| dev는 항상 샘플링 상한 적용 | TLS + OOM 사전 차단 |
| warm/cold 독립 상한 | 단일 budget 방식은 cold=0 버그 발생 |
| 재실행은 새 DAG run | task clear는 sinceSeconds 누적으로 TLS 조기 실패 |
| BQ 배치 적재는 Load Job WRITE_TRUNCATE | streaming buffer 충돌 원천 차단, 멱등성 보장 |
