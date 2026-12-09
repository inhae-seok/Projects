# 배치 실패 트리아지 — 애플리케이션(pod) vs DB 서버 vs 인프라

> 정리일: 2026-12-07
> 원재료: [운영 에러 판별: 우리쪽 vs DB 서버](../../mentor-notes/mle_20260707_ops-error-triage-app-vs-db.md)

## 한 줄 요약

로그에 Python traceback이 있으면 **예외 네임스페이스**만 보고 애플리케이션 문제인지 DB 서버 문제인지 가를 수 있다. traceback 없이 로그가 끊기면 인프라(OOMKilled·eviction)를 의심하고, 이때만 kubectl이 필요하다.

## 개념

### traceback이 남았다는 것 자체가 단서다

| 종료 방식 | 누가 끝냈나 | traceback |
|---|---|---|
| OOMKilled·eviction | 커널·kubelet이 SIGKILL → 프로세스 즉사 | **없음** (남길 틈이 없음) |
| 애플리케이션·DB 예외 | Python이 예외를 잡아 스택을 남기고 exit 1 | **있음** |

### 판별 흐름

```
태스크 실패
├─ traceback 있음 → 예외 클래스로 판별 (kubectl 불필요)
│   ├─ DB 드라이버 예외 (예: psycopg2.errors.*) → DB 서버
│   │     └ 메시지에 서버 파라미터(maintenance_work_mem, work_mem 등)가 보이면 확정
│   └─ MemoryError(내장) / 로직 예외 → 애플리케이션 코드
├─ traceback 없음 (로그가 특정 지점에서 끊김) → 인프라 의심
│   └─ 종료 상태 확인 (Airflow KPO는 로그 끝에 pod 상태 덤프를 남겨, pod가 삭제돼도 볼 수 있음)
│       ├─ exit_code 1 / Error       → 정상 예외 (위로)
│       ├─ exit_code 137 / OOMKilled → pod 메모리 초과 (limit 상향)
│       └─ Evicted / DisruptionTarget → 노드 회수·drain
└─ 아직 실행 중인지 봐야 할 때만 kubectl
      kubectl get pod … / kubectl logs … --tail --timestamps
```

### 판별표

| 관찰 | 애플리케이션 (pod) | DB 서버 |
|---|---|---|
| 예외 클래스 | `MemoryError`, 또는 traceback 없이 종료 | DB 드라이버 예외 |
| 발생 라인 | numpy·pandas·`pickle.load`·리스트 생성 | `cur.execute()`, `conn.commit()` |
| 메시지의 파라미터 | 없음 | DB 서버 설정 이름 |
| exit code | 137 / OOMKilled | 1 / Error |

### 왜 이렇게 갈리나

- **서버 사이드 실행**: `CREATE INDEX`·집계 쿼리는 DB 서버가 자기 자원으로 수행한다. 클라이언트는 SQL을 요청만 하므로, DB 메모리가 병목이면 pod 리소스를 늘려도 효과가 없다.
- **드라이버 예외 = 서버의 대답**: `psycopg2.errors.*`는 서버가 SQLSTATE와 함께 돌려준 에러를 Python 예외로 바꾼 것이다. 네임스페이스만 봐도 "서버가 거부했다"를 알 수 있다.

## 언제 쓰나 / 함정

- KPO·배치 태스크 실패 알림을 받은 직후, kubectl을 열기 전에 먼저 적용한다.
- **함정**: DB 서버 메모리 에러를 보고 pod 메모리를 올리는 것 — 실행 주체가 달라 무의미하다.
- **함정**: traceback이 없을 때 로그만으로 hang / OOM / 로그 스트림 단절을 구분할 수 없다. pod 상태와 `kubectl logs`의 최신 출력을 함께 봐야 한다 → [KPO 장기 실행 배치](airflow_20261207_kpo-long-running-batch.md)

## 우리 사례

- 벡터 DB 적재 실패: DB 드라이버 예외 + `execute` 라인 + 서버 메모리 파라미터 세 단서로 로그만으로 DB 서버 문제로 확정. 인덱스 빌드만 실패하고 INSERT는 성공했다. → [원본](../../mentor-notes/mle_20260707_ops-error-triage-app-vs-db.md)
- 인퍼런스 로그 중단: traceback이 없어 kubectl로 확인했고, 프로세스는 정상이며 로그 스트림만 끊긴 것이었다. → [원본](../../mentor-notes/mle_20260707_ops-error-triage-app-vs-db.md)
