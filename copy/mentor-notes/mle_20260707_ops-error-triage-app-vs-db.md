# 운영 에러 판별: 우리쪽(pod) vs DB 서버 — traceback 기반 트리아지

> 2026-07-07 | twotower daily infer + pgvector 적재 장애 두 건을 진단하며 정리
> 핵심 질문: KPO/Airflow 태스크가 실패했을 때, 원인이 **우리쪽(애플리케이션 pod)** 인지 **DB 서버(PostgreSQL)** 인지 어떻게 빠르게 가르는가
> 정리본: [배치 실패 트리아지 — 애플리케이션(pod) vs DB 서버 vs 인프라](../docs/concepts/mle_20261207_ops-error-triage-app-vs-db.md)

---

## 결론 먼저

- **Airflow 로그에 Python traceback이 있으면** → 로그만으로 판별 가능 (kubectl 불필요)
- **traceback 없이 로그가 뚝 끊기면** → 인프라(OOMKilled/eviction) 의심 → kubectl / remote_pod 필요

이유: OOMKilled은 커널이 SIGKILL로 즉사시켜 Python이 traceback을 남길 틈이 없다. traceback이 남았다는 것 자체가 "프로세스가 예외를 잡고 정상 종료했다 = 애플리케이션/DB 레벨"이라는 신호다.

---

## 판별 플로우

```
Airflow 태스크 실패
│
├─ 로그에 Python traceback 있음?
│   ├─ 있음 → 예외 클래스로 판별 (kubectl 불필요)
│   │        ├─ psycopg2.errors.* / DB 드라이버 예외 → ★ DB 서버 ★
│   │        │     └ 메시지에 maintenance_work_mem / work_mem / shared_buffers 등 PG 파라미터 확인
│   │        └─ MemoryError(파이썬 내장) / 로직 예외      → ★ 우리 코드 ★
│   │
│   └─ 없음 (로그가 특정 지점에서 끊김) → 인프라 의심 → 아래 remote_pod / kubectl
│
├─ remote_pod 덤프의 terminated 확인 (Airflow 로그 맨 끝에 자동 첨부, pod 삭제돼도 남음)
│   ├─ exit_code: 1,   reason: Error      → 애플리케이션 정상 예외 (위 traceback 참고)
│   ├─ exit_code: 137, reason: OOMKilled  → ★ pod 메모리 초과 (우리쪽, memory limit 상향) ★
│   └─ reason: Evicted / DisruptionTarget → 노드/인프라 (spot 회수, drain)
│
└─ pod가 아직 살아있는지 / 진행 중인지 봐야 함 → 이때만 kubectl 필수
      kubectl -n <ns> get pod <pod>
      kubectl -n <ns> logs <pod> --tail --timestamps   # UI 로그 끊겨도 여기엔 최신이 찍힘
```

## 우리쪽 vs DB 서버 판별표

| 관찰 | 우리쪽 (pod / Python) | DB 서버 (PostgreSQL) |
|------|----------------------|----------------------|
| 예외 클래스 | `MemoryError`(내장), 또는 traceback 없이 종료 | `psycopg2.errors.*` / DB 드라이버 예외 |
| 에러 발생 라인 | numpy/pandas/`pickle.load`/list 생성 | `cur.execute()`, `conn.commit()`, DB I/O |
| 메시지 파라미터 | (없음) | `maintenance_work_mem`, `work_mem` 등 PG 서버 파라미터 |
| pod exit_code | 137 / OOMKilled | 1 / Error (정상 예외) |

---

## 실제 사례 두 건 (대비)

### 사례 1: pgvector 적재 실패 → 로그만으로 DB 서버 확정
```
psycopg2.errors.ProgramLimitExceeded: memory required is 6700 MB, maintenance_work_mem is 64 MB
  └ persist_dsd.py:204  cur.execute(query)   # CREATE INDEX (ivfflat)
remote_pod: terminated {exit_code: 1, reason: 'Error'}   # OOMKilled 아님
```
- `psycopg2.errors.*` + `cur.execute` + `maintenance_work_mem` 세 단서 → **DB 서버 메모리 문제 확정**
- `CREATE INDEX`는 PostgreSQL 서버 내부에서 서버 RAM으로 수행 → 클라이언트(pod) 메모리 무관. pod 상향 무의미.
- INSERT는 성공(chunk 처리), 인덱스 빌드만 실패. → kubectl 없이 로그만으로 완결.

### 사례 2: infer 로그 스트림 단절 → kubectl 필요했음
- 로그가 특정 청크에서 **traceback 없이** 멈춤 → 로그만으론 hang/OOM/스트림단절 구분 불가
- `kubectl get pod` → Running(83분+), `kubectl logs --tail` → 최신 로그 진행 중 → **로그 스트림만 단절, 프로세스 정상**임을 확인
- traceback이 없었기 때문에 kubectl이 반드시 필요했던 케이스

---

## 핵심 개념 (왜 이렇게 갈리는가)

- **서버-사이드 실행**: `CREATE INDEX`, 집계 쿼리 등은 DB 서버가 자기 자원으로 수행. 클라이언트는 SQL을 "요청"만 함. → DB 서버 메모리(`maintenance_work_mem` 등)가 병목이면 클라이언트 리소스는 무관.
- **psycopg2 예외 = 서버의 대답**: psycopg2는 드라이버일 뿐. `psycopg2.errors.*`는 서버가 SQLSTATE와 함께 돌려준 에러를 파이썬 예외로 변환한 것. → 예외 네임스페이스만 봐도 "서버가 거부했다"를 안다.
- **SIGKILL vs 예외**: OOMKilled/eviction은 커널이 SIGKILL → 프로세스 즉사 → traceback 없음. 애플리케이션/DB 예외는 파이썬이 잡아 스택 남기고 exit 1.

관련 장애일지:
- `work-log/recommendation/output/20260707_ops-error-twotower-pgvector-index-oom.md`
- `work-log/recommendation/output/20260707_ops-error-twotower-infer-log-stream.md`
