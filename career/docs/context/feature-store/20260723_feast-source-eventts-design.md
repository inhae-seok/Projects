# Feast 소스 등록 방식과 event_timestamp 설계 (의도 vs 실제)

> 작성 2026-07-23. Feature Store materialize 검증 중 정리.
> 관련 코드: `feature_store/fs_libs/feast_helper.py:139-158`, `fs_libs/materialize.py:137-159`,
> `feature_registry/feature_views/sql/view/create_*.sql`

## 한 줄 요약

Feast는 소스를 **시계열(master)**로 등록하고 `event_timestamp`를 **실제 관측 시각**으로 쓰도록 설계됐지만,
우리는 **online 적재 비용 절감**을 위해 **view(최신 파티션 1개)**를 등록하고 `event_timestamp`를
**`base_date`(최신 배치적재일)로 고정**했다. 그 대가로 **PIT(get_historical_features)를 포기**한 상태.

---

## 1. Feast의 원래 데이터 모델

Feast는 FeatureView를 `(entity, features, event_timestamp)`를 가진 **시계열 테이블**로 본다.

- **`event_timestamp` = "그 피처 값이 실제로 유효해진/관측된 시각"** (when the value became known)
- 소스는 **append-only 시계열**을 기대: 같은 엔티티가 여러 event_timestamp 행을 가짐

이 timestamp를 축으로 두 연산을 수행:

| 연산 | 용도 | event_ts 활용 |
|------|------|------|
| `get_historical_features` (**PIT join**) | 학습셋 생성 | 라벨 시점 **이전**의 최신 피처를 조인 → **data leakage 방지** |
| `materialize` → `get_online_features` | 서빙 | 각 엔티티의 최신 피처를 online store에 upsert |

배치 스냅샷 소스(master `_1d`)를 등록할 땐 `base_date`가 관측 시점 역할을 하는 게 자연스럽다.
→ master 등록이면 `base_date`별 시계열이 보존되어 **PIT가 가능**하다.

## 2. 우리가 실제로 설정한 방식

- **소스 = serving view** (`sql/view/create_*.sql`), master가 아님
  - item 계열 view: `MAX(base_date)` INNER JOIN → **최신 파티션 1개만** 노출
  - `<bq-table>` view: **최근 7일** 읽어 유저별 집계 (아래 §4 참조)
- **`event_timestamp = TIMESTAMP(base_date, 'Asia/Seoul')`** 억지 주입 (`feast_helper.py:150-157`)
  - item view는 행이 최신 파티션뿐 → 모든 행 event_ts가 **동일(최신 base_date)** → 시간축이 사실상 **상수**

결과: Feast에 등록됐으나 **"시계열"이 아니라 "현재값 KV 테이블"**이 됨.
→ `get_historical_features`는 여러 과거 시점 행이 필요한데 view엔 최신 1개뿐이라 **PIT 원천 불가**.

## 3. 트레이드오프 (master vs view) — 왜 이렇게 했나

같은 "소스 등록" 선택이 online 비용과 offline 기능을 동시에 좌우한다. **모순이 아니라 양면.**

| 소스 등록 | online materialize 비용 | offline PIT 기능 |
|------|------|------|
| **master 직접** | 🔴 비쌈 — Feast materialize가 `WHERE TIMESTAMP(base_date) BETWEEN ...`로 **파생 컬럼 필터** → 파티션 프루닝 불가 → **전체 파티션 풀스캔** | ✅ 가능 (시계열 보존) |
| **view (현행)** | 🟢 쌈 — 최신 1파티션만 스캔 | ❌ 불가 (시계열 버림) |

- **핵심 사실**: Feast materialize 경로(`pull_latest_from_table_or_query`, v0.54)는
  `BigQuerySource.date_partition_column`을 **무시**하고 `event_timestamp` 필터만 건다.
  → master 직접 소스는 프루닝이 안 됨. view가 이 비용을 피하려는 선택.
- **비효율 판단은 "PIT를 쓸 거냐"에 달림**:
  - online-only(현재)면 master의 풀스캔 비용은 **순손실** (기능 안 쓰니 이득 없음) → view가 합리적
  - PIT를 쓰면 그 비용은 **기능의 대가** → master가 정석
- **정석 해법 = 소스 분리**: offline PIT용 master 등록 + online 서빙용 view/최근Nd 분리
  (학습은 가끔 돌리니 풀스캔 감내, 서빙은 매일이니 프루닝 필수)
- 풀스캔 비용은 FV마다 다름: `ord`(작은 숫자 컬럼)는 저렴, `text_attributes`(OCR·텍스트)·
  `journey_seq`(array)는 비쌈 → master 전환 시 FV별 실측 필요

## 4. item FV vs user FV — event_ts 분포가 다르다 (중요)

| | item view (ord/attributes 등) | `<bq-table>` (user) |
|---|------|------|
| view 정의 | `MAX(base_date)` 파티션 1개 | **최근 7일** 읽어 유저별 집계, `base_date=MAX(base_date)` |
| event_ts | 모든 행 = 오늘 (**단일값**) | **유저별로 다름** = 그 유저의 마지막 활동일 |
| 오늘 활동 없는 엔티티 | 애초에 오늘 파티션에 없음 | view엔 존재하나 **event_ts가 과거** |

→ user FV는 "어제가 마지막 활동인 유저"가 오늘 view에 `event_ts=어제`로 존재한다.
**materialize window가 event_ts 분포(최근 7일)를 다 덮지 않으면 과거 활동 유저가 누락**된다.

## 5. materialize vs materialize_incremental — 적재 동작은 동일

두 API의 유일한 차이는 **window의 `start` 계산 방식**뿐. window 확정 후 동작은 같은 코드 경로.

```
공통: WHERE event_ts BETWEEN start AND end   (BETWEEN = 양쪽 포함)
     → ROW_NUMBER() OVER(PARTITION BY entity ORDER BY event_ts DESC)
     → _feast_row=1 (엔티티별 최신 1행)
     → online upsert
```

- `materialize(start, end)`: start 명시
- `materialize_incremental(end)`: start = 이전 실행의 end (registry에 저장)
- **"incremental"의 뜻**: online 증분 적재가 아니라, **소스 읽기 시간범위의 start를 이전 지점부터 자동 설정**.
  online에는 언제나 upsert(엔티티별 최신값 덮어쓰기) → "view 전체를 매일 재적재".
- 정상 작동 시 결과물은 동일. **차이는 견고성뿐** (incremental은 start가 event_ts와 어긋나면 window 빗나감).

## 6. 현재 상태 · 부채 · 참고 포인트

- **현재는 online-only 사용**: Feast의 offline PIT 기능(절반)을 안 쓰고 online materialize만 사용.
  → 사실상 "일배치 결과를 Redis에 밀어넣는 KV 동기화 도구"로 운용 중.
- **암묵적 부채 3가지**:
  1. event_ts 왜곡 → 학습 재사용 시 PIT 불가 / leakage 위험
  2. offline 재사용성 상실 (master 시계열을 등록층에서 버림)
  3. `materialize_incremental`이 스냅샷 소스와 안 맞아 **0건 버그** 유발
     (별도 이슈, `feast_postgres_oom` 메모리 / 내부 백로그 #4 참조)
- **"왜 view인가"는 실수가 아니라 트레이드오프의 결과** — 다만 지금은 명시적으로 문서화되지 않아
  같은 의문이 반복 발생. 이 문서가 그 참조점.
- **향후 판단 기준**:
  - PIT 당장 불필요 + online-only → view 유지 OK
  - 학습 피처 재사용/PIT 필요 시 → master 등록 전환 + 소스 분리 + 프루닝 비용 FV별 실측
