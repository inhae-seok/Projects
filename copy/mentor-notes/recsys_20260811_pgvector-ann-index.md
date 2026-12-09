# pgvector를 임베딩 서빙 저장소로 쓰는 이유와 ANN 인덱스(IVFFlat vs HNSW)

> 작성일: 2026-08-11
> 맥락: twotower pgvector 적재가 ivfflat 인덱스 빌드 OOM(요구 6.7GB)으로 중단됐다가, 원인이 데이터량이 아니라 `lists` 설정임을 확인하고 재개하는 과정에서 정리
> 코드: `kurly-dsd-personalized-recommendation-model-hub/src/common/persist_dsd.py`
>       (`persist`, `_create_new_table`, `_insert_embeddings_pg`, `_create_vector_index`, `_swap_tables`)
> 관련: `work-log/recommendation/output/20260707_ops-error-twotower-pgvector-index-oom.md` (장애일지), DSD-1619
> 정리본: [recsys_20260116_vectordb-retrieval](../docs/concepts/recsys_20260116_vectordb-retrieval.md)

---

## 0. 배경 — 임베딩은 어디에 두어야 하는가

Two-Tower가 만드는 산출물은 유저 128-dim × 5.8M, 아이템 128-dim × 12만이다. 이걸 어디에 두느냐는 **누가 어떻게 읽느냐**로 갈린다.

| 사용처 | 접근 패턴 | 저장소 |
|--------|----------|--------|
| 추천 API(retrieval) | "이 유저와 가까운 상품 K개" — **온라인 ANN**, 수십 ms | **pgvector** |
| DS 분석·오프라인 평가 | 전체 스캔, 조인, 집계 | BigQuery |
| 거버넌스·PIT 재현 | 피처 정의·발견 | Feast registry (`online=False`) |

핵심은 **"온라인 ANN이 필요한가"** 다. 유저 벡터 하나로 12만 아이템 중 상위 K를 찾는 연산은 SELECT로 표현되지만, 인덱스 없이 하면 12만 번의 거리 계산(brute force)이다. 12만 정도는 버틸 수 있어도 아이템이 수백만이 되거나 QPS가 붙으면 무너진다. **ANN 인덱스는 정확도를 조금 포기하고 이 비용을 로그 스케일로 낮추는 장치다.**

### 왜 전용 벡터 DB가 아니라 pgvector인가

| 대안 | 채택하지 않은 이유 |
|------|-------------------|
| Redis 배치 top-K | 유저별 top-K를 **미리 계산해 저장**하는 방식. 실시간 컨텍스트(방금 본 상품) 반영 불가, 유저 수 × K만큼 저장 폭증 |
| Feast online store | pgvector를 정식 지원(`vector_enabled`, `retrieve_online_documents`)하지만 **ANN 인덱스를 자동 생성하지 않는다**(`feast apply`는 B-tree/GIN만). 게다가 online store는 project 단위 단일이라 FeatureView별 라우팅 불가 |
| Pinecone/Milvus 등 전용 | 조직에 운영 선례·담당이 없음. 신규 인프라 도입 비용 |
| BigQuery `VECTOR_SEARCH` | 실제로 쓰고 있으나 **배치·분석용**. 쿼리당 수 초, 온라인 서빙 지연 요건 미달 |

pgvector의 실질적 이점은 **"PostgreSQL이기 때문에" 생기는 것들**이다.

- 벡터 검색과 **SQL 필터를 한 쿼리에서** 결합 (`WHERE is_display = 1 ORDER BY embedding <=> $1`)
- 기존 RDS 운영 체계(백업·모니터링·권한)를 그대로 재사용
- 트랜잭션 안에서 테이블 교체(swap) 가능 → 무중단 갱신
- 조직에 이미 `dsd-pgvector` 클러스터가 있고 collabembv1·contentembv1이 같은 방식으로 적재 중

즉 pgvector 선택은 "가장 빠른 벡터 DB라서"가 아니라 **운영 총비용이 가장 낮아서**다.

---

## 1. ANN 인덱스의 두 갈래

정확한 최근접 탐색(exact k-NN)은 전수 비교라 O(N). ANN은 **탐색 공간을 미리 구조화**해 일부만 보고 답을 낸다. 구조화 방식이 두 계열로 나뉜다.

- **분할(partition) 계열 = IVFFlat** — 공간을 클러스터로 나눠두고, 쿼리와 가까운 클러스터만 열어본다
- **그래프(graph) 계열 = HNSW** — 벡터들을 이웃 링크로 엮어두고, 가까운 쪽으로 그래프를 타고 내려간다

pgvector는 둘 다 제공한다.

---

## 2. IVFFlat — 클러스터를 나눠 일부만 스캔

### 원리

1. **빌드**: 전체 벡터를 표본 추출해 k-means를 돌려 `lists`개 중심점(centroid)을 만들고, 각 벡터를 가장 가까운 중심에 배정한다
2. **검색**: 쿼리 벡터와 가까운 중심 상위 `probes`개를 고르고, **그 클러스터에 속한 벡터만** 거리 계산한다

```sql
CREATE INDEX ON items USING ivfflat (embedding vector_cosine_ops) WITH (lists = 2408);
SET ivfflat.probes = 49;   -- 조회 세션 파라미터. 기본값 1
```

정답이 열지 않은 클러스터에 있으면 놓친다 — 이것이 recall 손실의 원인이고, `probes`를 키우면 회복되지만 느려진다.

### 파라미터

| 파라미터 | 위치 | 권장값 | 의미 |
|---|---|---|---|
| `lists` | 인덱스 정의(빌드 시 고정) | 행 ≤1M: `rows/1000`<br>행 >1M: **`sqrt(rows)`** | 클러스터 개수 |
| `probes` | **조회 세션**(`SET`) | `sqrt(lists)`부터 시작 | 열어볼 클러스터 수. 기본 1 |

**`probes`가 인덱스가 아니라 조회 세션 값**이라는 점이 실무에서 중요하다. 적재하는 쪽(우리)이 정할 수 없고, 조회하는 쪽(추천 API)이 커넥션마다 `SET` 해야 한다. 기본값이 1이라 **아무도 설정하지 않으면 클러스터 하나만 보고 recall이 바닥**이 된다.

### 빌드 메모리 — lists의 제곱에 비례한다 (실측으로 확인)

pgvector 소스(`ivfkmeans.c` / `ivfbuild.c` / `ivfutils.c`) 기준:

```
numSamples = max(50 × lists, 10000)          # 단, 테이블 튜플 수 상한
지배항(lower bounds) = numSamples × lists × 4 bytes
→ 샘플이 상한에 걸리지 않으면 사실상 200 × lists² 바이트
```

`IvfflatCheckMemoryUsage`가 이 값을 `maintenance_work_mem`과 비교해 초과하면 **ERROR로 실패**한다(경고가 아니라 실패).

| lists | numSamples | 요구 메모리 |
|---|---|---|
| 5,800 | 290,000 | **6.3GB** |
| 2,408 | 120,400 | 1.08GB |
| 1,500 | 75,000 | 0.45GB |
| 120 | 10,000 (최소값 적용) | 0.005GB |

**여기서 얻은 교훈: 요구 메모리는 데이터 건수가 아니라 `lists`가 결정한다.** 유저가 5.8M이든 2만이든, `lists`가 같으면 요구량은 같다(샘플 상한에만 걸리지 않으면). 2026-07-06 prod 실패의 실제 원인도 "유저가 많아서"가 아니라 `user_lists=5800`이었다 — `rows/1000` 공식을 1M 초과 구간에 잘못 적용한 값이었고, `sqrt(5.8M)=2408`이 맞았다.

### 특징

- 빌드가 **빠르고 가볍다** (HNSW 대비)
- **테이블에 데이터가 있어야** 의미 있는 인덱스가 나온다 (k-means 학습 단계가 있으므로). 빈 테이블에 만들면 recall이 망가진다
- 데이터가 계속 삽입되면 클러스터 배분이 낡아져 **주기적 재빌드가 필요**하다

---

## 3. HNSW — 다층 그래프를 타고 내려간다

### 원리

벡터들을 노드로 하는 **계층적 그래프**를 만든다. 상위 층은 희소하게 멀리 연결(고속도로), 하위 층은 촘촘하게 근처 연결(골목길). 검색은 최상위 층에서 시작해 가까운 쪽으로 이동하다가 더 못 가면 아래 층으로 내려가고, 최하위 층에서 후보를 모은다.

```sql
CREATE INDEX ON items USING hnsw (embedding vector_cosine_ops) WITH (m = 16, ef_construction = 64);
SET hnsw.ef_search = 40;
```

### 파라미터 (pgvector 기본값)

| 파라미터 | 기본값 | 의미 |
|---|---|---|
| `m` | **16** | 노드당 이웃 링크 수. 클수록 정확·무거움 |
| `ef_construction` | **64** | 빌드 시 후보 리스트 크기. 클수록 그래프 품질↑·빌드 느림 |
| `ef_search` | **40** | 검색 시 후보 리스트 크기. 크면 recall↑·속도↓ (IVFFlat의 `probes`에 대응) |

### 특징

- **speed-recall 트레이드오프가 IVFFlat보다 우수** (같은 recall에서 더 빠름)
- 대신 **빌드가 느리고 메모리를 더 쓴다**. 그래프가 `maintenance_work_mem`에 들어가야 빠르고, 넘치면 디스크를 쓰며 크게 느려진다
- **데이터가 없어도 인덱스를 만들 수 있다** — 학습 단계가 없어 삽입될 때마다 그래프에 편입된다. 증분 삽입 환경에 유리
- 재빌드 없이 계속 쓸 수 있다

---

## 4. 비교와 선택 기준

| 축 | IVFFlat | HNSW |
|---|---|---|
| 빌드 시간 | 빠름 | 느림 |
| 빌드 메모리 | `lists²`에 비례 (조절 가능) | 그래프 전체 (데이터량에 비례) |
| 쿼리 성능 | 보통 | **우수** |
| 같은 recall에서 속도 | 느림 | **빠름** |
| 빈 테이블에 생성 | ✗ (학습 필요) | **✓** |
| 증분 삽입 | 배분이 낡아짐 → 재빌드 필요 | 자연스럽게 편입 |
| 조회측 튜닝 노브 | `ivfflat.probes` | `hnsw.ef_search` |

**선택 기준**

- **전량 교체(batch swap) + 빌드 비용 민감 → IVFFlat**
- **증분 갱신 + 쿼리 성능 우선 + 빌드 자원 여유 → HNSW**

---

## 5. 우리 적재 구조에서의 함의

`persist_dsd.BasePersist.persist`는 **Full Table Swap** 방식이다.

```
_create_new_table(tbl_new)      # 매번 새 테이블
  → _insert_embeddings_pg       # chunk 3,000씩 INSERT
  → _create_vector_index        # ← ivfflat 빌드 (매 실행 새로 만듦)
  → _swap_tables                # tbl → tbl_old, tbl_new → tbl, drop old
```

무중단 갱신이라는 장점이 있지만, **인덱스를 매 배치 새로 빌드한다**는 뜻이기도 하다. 그래서

- **빌드 비용이 곧 일일 운영 비용**이다 → 빌드가 무거운 HNSW보다 IVFFlat이 이 구조에 맞다
- 인덱스 빌드가 swap 직전에 있으므로, **여기서 실패하면 실테이블이 갱신되지 않는다**(신규 적재였다면 테이블 자체가 생기지 않음). 2026-07-06이 정확히 이 케이스 — INSERT는 성공했지만 인덱스에서 죽어 서빙 테이블이 만들어지지 않았다
- IVFFlat의 단점인 "증분 삽입 시 배분 노후화"는 **매번 전량 재빌드하므로 애초에 발생하지 않는다**

즉 이 구조에서 IVFFlat 선택은 합리적이다. 다만 그 대가로 **빌드 메모리가 매일 걸리는 관문**이 되므로 `lists`를 권장식대로 유지하는 게 중요하다.

---

## 6. 운영 함정 체크리스트

1. **`maintenance_work_mem`은 DB 서버 파라미터다.** `CREATE INDEX`는 PostgreSQL 서버 내부에서 서버 RAM으로 수행되므로 **클라이언트(KPO pod) 메모리를 올려도 무의미**하다. traceback에 `psycopg2.errors.*` + `maintenance_work_mem`이 보이면 DB 문제로 확정할 수 있다.

2. **Aurora 기본값은 인스턴스 메모리에 연동된다.**
   ```
   maintenance_work_mem = GREATEST({DBInstanceClassMemory/63963136*1024}, 65536)  # KB
   ```
   → 4GB 인스턴스 ≈ 67MB, 8GB ≈ 134MB. 벡터 인덱스 빌드에는 턱없이 작으므로 **세션 한정 `SET`으로 올려야 한다.** 단 `shared_buffers`가 인스턴스 메모리의 절반가량을 이미 점유하므로 남는 양 안에서 잡아야 한다.

3. **writer/reader 구성을 확인하라.** 인덱스 빌드는 쓰기 작업이라 **writer에서만** 일어난다. reader가 아무리 커도 소용없다(2026-07-06 prod는 writer 4GB / reader 32GB의 역전 구성이었다).

4. **`lists`를 바꾸면 조회측 `probes`도 따라와야 한다.** 권장은 `sqrt(lists)`. 방치해도 장애는 아니지만(느려질 뿐) 튜닝 중이라면 전달 필요.

5. **테이블에 데이터가 적으면 빌드 부하가 재현되지 않는다.** 샘플 수가 `블록 수 × 페이지당 최대 튜플 수`로 상한되므로, 검증 목적으로 부하를 재현하려면 최소 `50 × lists` 행 이상을 넣어야 확실하다.

---

## 7. 한 줄 정리

- **pgvector를 쓰는 이유**: 벡터 검색을 SQL·기존 RDS 운영 체계 안에서 해결 — 성능 1위라서가 아니라 총비용이 낮아서
- **IVFFlat**: 공간을 `lists`개로 쪼개 `probes`개만 스캔. 빌드가 가벼워 **전량 교체 배치에 적합**. 빌드 메모리는 데이터량이 아니라 **`lists²`에 비례**
- **HNSW**: 다층 그래프 탐색. 쿼리 성능·recall 우수하고 증분 삽입에 강하지만 **빌드가 무겁다**

---

## 8. 조회 측 — 서빙 API는 probes를 어떻게 쓰나 (2026-10-13 추가)

> 질의: "pgvector에 적재한 임베딩을 어떻게 조회하고, 속도 개선 파라미터는 어떻게 잡나"
> 표기: **[실측]** 코드 직접 확인 / **[권장]** pgvector 문서·일반론 / **[추론]** 근거 미확인

### 조회 쿼리 — 연산자가 인덱스 opclass와 맞아야 인덱스를 탄다

```sql
SET ivfflat.probes = 14;                       -- 세션(또는 SET LOCAL로 트랜잭션) 단위
SELECT id, 1 - (embedding <=> :q) AS score     -- cosine distance → 유사도
FROM item_emb
ORDER BY embedding <=> :q                      -- ORDER BY 거리 + LIMIT 이 ANN 패턴
LIMIT 50;
```

- **[권장]** `vector_cosine_ops`로 만든 인덱스는 **`<=>`만** 탄다. `<#>`(내적)·`<->`(L2)로 정렬하면 seq scan으로 빠진다. `EXPLAIN`에서 `Index Scan using ..._ivfflat` 확인
- **[권장]** `WHERE` 필터를 붙이면 인덱스가 probes 범위에서 먼저 k개를 뽑은 뒤 거르므로 결과가 LIMIT보다 적게 나올 수 있다 → pgvector 0.8+의 `SET ivfflat.iterative_scan = relaxed_order` 또는 probes 상향

### 파라미터 2단 구조

| 단계 | 파라미터 | 누가 정하나 | 우리 값 |
|---|---|---|---|
| 빌드 | `lists` | 적재(model-hub) | **[실측]** twotower `user_lists 2408` / `item_lists 193` (`configs/config.yaml`) |
| 조회 | `ivfflat.probes` | 서빙 API | **[실측]** `PGVECTOR_IVFFLAT_PROBES: int = 11` (서빙 레포 `fastapi/src/app/core/config.py:186`), 커넥션 풀 생성 시 `SET` (`database/pool.py:62`) |

- **[실측]** probes=11은 커밋 `efb93b5`에서 **lists 100~120 기준**(sqrt≈10~11)으로 정한 값이다. item_lists가 193으로 늘었으니 sqrt(193)≈**14**가 권장 시작점
- **[추론]** 11로 두면 장애는 아니고 recall이 조금 낮을 뿐이다. 실제 손실 크기는 측정 전이라 모른다 → 아래 방법으로 재고 결정

### recall 측정 — exact 결과를 정답으로 쓴다

```sql
-- 정답: 인덱스 끄고 전수 계산
SET enable_indexscan = off;  SELECT id FROM item_emb ORDER BY embedding <=> :q LIMIT 50;
-- 후보: probes 바꿔가며
SET enable_indexscan = on;   SET ivfflat.probes = 11;  SELECT ... ;  -- 14, 20 ...
```
쿼리 샘플 수백 개로 `|ANN ∩ exact| / 50`의 평균과 지연(p50/p95)을 같이 보고, **recall이 포화되는 최소 probes**를 고른다. perf 환경에서 측정 권장(운영 DB 부하 회피).

### 다른 레버

| 레버 | 효과 | 비고 |
|---|---|---|
| HNSW (`m`, `ef_construction`, 조회 `hnsw.ef_search`) | 같은 recall에서 더 빠름 | 빌드가 무거워 매일 전량 재빌드 구조(§5)와 상충 |
| `SET LOCAL` | 요청별로 probes 다르게 | 트랜잭션 안에서만 유효 — 풀 공유 커넥션 오염 방지 |
| `lists` 재산정 | 클러스터 크기 조정 | 바꾸면 probes도 함께(§6-4) |
