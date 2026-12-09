추천 시스템의 핵심인 **Vector DB(Vector Store)** 도입에 대해 상세히 설명해 드립니다.

> 원재료: [pgvector ANN 인덱스](../../mentor-notes/recsys_20260811_pgvector-ann-index.md)

앞서 설명한 **"깔때기(Funnel) 구조"의 1단계(Retrieval, 후보 생성)**를 담당하는 가장 중요한 인프라입니다. 수천만 개의 상품 중에서 유저가 좋아할 만한 50~100개를 **0.1초 내**에 찾아내는 역할을 합니다.

---

### 1. 🧐 Vector DB란 무엇인가요?

기존의 RDB(관계형 데이터베이스)나 NoSQL이 "정확한 값(Keyword Match)"을 찾는 도구라면, Vector DB는 **"의미(Semantics)가 비슷한 것"**을 찾는 도구입니다.

* **저장 데이터:** 텍스트나 이미지가 아닌, 이를 숫자로 변환한 **벡터(Embedding, 예: `[0.12, -0.54, 0.99, ...]`)**를 저장합니다.
* **검색 방식:** **ANN(Approximate Nearest Neighbor)** 알고리즘을 사용하여, 공간상에서 거리가 가장 가까운(유사한) 데이터를 고속으로 검색합니다.
* **추천에서의 역할:** "이 유저의 행동 패턴 벡터와 가장 거리가 가까운 상품 벡터 100개를 찾아줘"를 수행합니다.

---

### 2. 🏛️ 아키텍처 내 위치 및 역할

* Feature Store 내 "Vector Store"라는 별도의 특화된 컴포넌트로 관리
   * 유저의 취향을 압축적으로 설명하는 피처로, Feature Registry에 등록하고, 관리(Lineage, Owner)되어야 하는 대상
   * 다만, 일반 feature store와는 연산 방식에서 차이 존재
      * 일반 Feature Store (Redis): "Key가 user:123인 값을 줘." (Exact Match)
      * Vector DB: "이 벡터랑 가장 거리가 가까운 놈을 찾아줘." (Similarity Search / ANN)

* 관리 방향: "Loose Coupling (느슨한 결합)"
   * **Modelin**: 임베딩 생성은 **모델링 파이프라인(CT)** 의 일부로 관리(Embedding Model 학습 -> 추론)
   * **Storage**: 생성된 임베딩은 Vector DB에 저장하되, 이를 **"Feature Store의 특수한 저장소"**로 취급
   * **Registry**: feature_registry YAML에 `type: VECTOR` 등을 추가하여 메타데이터는 통합 관리하는 것이 Best Practice

이전 대화에서 구축 중이신 **Feature Store** 및 **Serving Layer**와 다음과 같이 연결됩니다.

```mermaid
graph LR
    User[User Request] -->|1. Recent Actions| API[Recommendation API]
    API -->|2. Get Sequence| Redis[Redis Feature View]
    
    subgraph RetrievalLayer["Retrieval: Vector DB"]
        Redis -->|3. User Embedding| Model[Embedding Model]
        Model -->|4. Vector Query| VDB[(Vector DB)]
        VDB -->|5. Similar Item IDs| API
    end
    
    subgraph RankingLayer["Ranking: Feature Store"]
        API -->|6. Item Features| FS[Feature Store]
        FS -->|7. Scoring| Ranker[Ranking Model]
    end
```

1. **Embedding Pipeline (준비):**
   * 미리 학습된 모델(Two-Tower 등)을 통해 유저와 아이템을 벡터로 변환하여 Vector DB에 적재해 둡니다.


2. **Online Retrieval (실시간):**
   * 유저가 들어오면 실시간 행동(Redis)을 기반으로 **User Vector**를 만듭니다.
   * Vector DB에 이 벡터를 던져서 유사한 아이템 ID들을 받아옵니다. (Candidate Generation)



---

### 3. 🏆 Vector DB 추천 (선택 가이드)

현재 시장에는 수많은 Vector DB가 존재합니다. 팀의 인프라 상황과 운영 역량에 맞춰 선택해야 합니다.

#### 1) Redis (RediSearch) ⭐ [강력 추천]

현재 Redis를 Feature Store의 Online Serving용으로 사용 중이시라면, **가장 도입하기 쉬운 선택지**입니다.

* **장점:**
* **속도:** 인메모리 기반이라 지연 시간(Latency)이 압도적으로 빠름 (sub-millisecond).
* **관리 용이성:** 별도의 DB를 또 구축할 필요 없이, 기존 Redis에 모듈만 올리면 됩니다.
* **단점:** 메모리 비용이 비쌉니다. (데이터가 TB 단위로 넘어가면 부담)

#### 2) Milvus (밀버스)

대규모 트래픽과 데이터(수억 건 이상)를 다루는 엔터프라이즈 환경의 표준입니다.

* **장점:** 오픈소스 중 기능이 가장 강력하며, 클라우드 네이티브(K8s) 아키텍처로 확장이 쉽습니다.
* **단점:** 초기 구축과 운영 난이도(K8s 지식 필요)가 높습니다.

#### 3) Pinecone (파인콘)

인프라 관리가 귀찮고, 돈으로 시간을 사고 싶다면 최적입니다.

* **장점:** 완전 관리형(SaaS)이라 설치/운영이 필요 없습니다. 개발자 경험(DX)이 매우 좋습니다.
* **단점:** 데이터 양이 많아지면 비용이 급격히 증가합니다. 외부망 통신 레이턴시가 발생할 수 있습니다.

#### 4) Elasticsearch / OpenSearch

이미 검색엔진(ELK)을 쓰고 있다면 고려해 볼 만합니다.

* **장점:** 키워드 검색과 벡터 검색을 결합한 **하이브리드 검색(Hybrid Search)**에 유리합니다.
* **단점:** 전용 Vector DB보다는 벡터 검색 성능(속도/정확도)이 다소 떨어질 수 있습니다.

---

### 4. `pgvector` 소개

`pgvector`는 개발자들 사이에서 "Vector DB 도입의 진입 장벽을 없앤 일등 공신"으로 불립니다.

#### 📌 정의

PostgreSQL(포스트그레스) 데이터베이스에 **벡터 저장 및 유사도 검색 기능**을 추가해 주는 **오픈소스 확장 플러그인(Extension)**입니다.

#### 🛠️ 특징

1. **인프라 통합:** 별도의 Vector DB(Milvus, Pinecone)를 설치할 필요 없이, 기존에 쓰던 RDB(Postgres)에 테이블 하나만 더 만들면 됩니다.
2. **SQL 친화적:**
```sql
SELECT * FROM items ORDER BY embedding <-> '[0.1, 0.2, ...]' LIMIT 5;

```
3. **가성비:** 수억 건의 데이터가 아니라면(수십~수백만 건 수준), 성능도 준수하고 비용도 가장 저렴합니다.
4. **HNSW 지원:** 최신 버전에서는 성능이 좋은 인덱싱 알고리즘(HNSW)을 지원하여 검색 속도가 매우 빨라졌습니다.

#### ⚖️ 언제 써야 하나?

* **추천:** "우리 팀은 이미 PostgreSQL을 메인 DB로 쓰고 있고, 데이터가 수백만 건 이하다." -> **무조건 `pgvector`로 시작하세요.**
* **비추천:** "데이터가 1억 건이 넘고, 0.01초의 극한의 성능이 필요하다." -> 전용 DB(Milvus 등)로 가야 합니다.


**Feature Store와 Vector DB가 통합된 아키텍처**

```mermaid
graph TD
    subgraph FeatureRegistry["Feature Registry"]
        YAML[feature_views.yaml]
    end

    subgraph ModelingPipeline["Modeling Pipeline"]
        Raw[Raw Data] -->|Train| EmbModel[Embedding Model]
        EmbModel -->|Inference| Vectors[Vectors]
    end

    subgraph StorageLayer["Storage Layer"]
        VDB[(Vector DB)]
        FS[(Feature Store)]
    end

    subgraph ServingLayer["Serving Layer"]
        User[User]
        API[API]
    end

    Vectors -->|Write| VDB
    Vectors -->|Write| FS
    User -->|Request| API
    API -->|Retrieval| VDB
    API -->|Ranking| VDB
    API -->|Features| FS
```

**시니어의 조언:**

BigQuery 콘솔에서 조회하듯, DBeaver나 pgAdmin에서 조회하면 아래와 같이 보입니다.

**쿼리:**

```sql
SELECT * FROM item_embeddings LIMIT 3;

```

**결과 (테이블 형태):**

| item_id | item_name | category | embedding (vector) |
| --- | --- | --- | --- |
| 101 | 애플 에어팟 프로 | Electronics | `[0.12, -0.05, 0.88]` |
| 102 | 제주 삼다수 2L | Food | `[-0.55, 0.30, -0.12]` |
| 103 | 나이키 러닝화 | Fashion | `[0.08, -0.02, 0.75]` |

> **💡 포인트:**
> * `embedding` 컬럼은 겉보기엔 숫자 배열(`[]`) 문자열처럼 보이지만, 내부적으로는 고속 연산이 가능한 바이너리 형태로 저장됩니다.
> * **조회:** `FROM item_embeddings` 처럼 **테이블명**으로 접근합니다.
> 
> 

---

#### 용도별 구현 방법 (Retrieval vs Ranking)

벡터 DB에 데이터가 저장되어 있을 때, 두 단계에서의 **SQL 사용 패턴**이 완전히 다릅니다.

① Retrieval (후보 생성) 단계

**"내 벡터랑 가장 가까운 놈 100개 찾아줘"** (Similarity Search)

이 단계에서는 **거리(Distance) 연산자**를 사용하여 정렬합니다. 인덱스(HNSW)를 타기 때문에 수백만 건 중에서도 0.01초 만에 가져옵니다.

* **상황:** 유저가 방금 '나이키 신발'을 클릭함. 이 유저의 행동 벡터가 `[0.1, -0.01, 0.8]`일 때.
* **SQL 구현:**
```sql
SELECT 
    item_id, 
    item_name,
    -- (옵션) 유사도 점수 계산 (1 - 코사인 거리)
    1 - (embedding <=> '[0.1, -0.01, 0.8]') as similarity_score
FROM 
    item_embeddings
ORDER BY 
    -- [핵심] <=> 연산자: 코사인 거리 순 정렬 (가장 가까운 순)
    embedding <=> '[0.1, -0.01, 0.8]' 
LIMIT 100;

```


* **결과:** 유저 벡터와 가장 방향이 비슷한 상품 100개의 ID 리스트 반환.

② Ranking (랭킹/정교화) 단계

**"이 상품 ID들의 벡터값 내놔"** (Feature Lookup)

이 단계에서는 유사도 검색을 하지 않습니다. Retrieval 단계에서 넘어온 후보 아이템(ID List)의 **벡터값 자체**를 가져와서, 딥러닝 모델(Ranker)의 Input Feature로 넣어줍니다.

* **상황:** Retrieval에서 상품 ID `[101, 103, 500]`이 후보로 선정됨. 랭킹 모델이 이 상품들의 상세 벡터가 필요함.
* **SQL 구현:**
```sql
SELECT 
    item_id,
    embedding  -- [핵심] 벡터 값 자체를 조회 (Feature로 사용)
FROM 
    item_embeddings
WHERE 
    item_id IN (101, 103, 500); -- Primary Key로 콕 집어서 조회

```


* **결과:** ID에 매핑되는 벡터 배열 `[0.12, ...]` 반환 -> 모델 서버로 전송.

---

⚡ 요약 비교

| 구분 | **Retrieval (후보 생성)** | **Ranking (피처 추출)** |
| --- | --- | --- |
| **목적** | **"비슷한 거 찾아줘"** | **"이 ID의 데이터(벡터) 줘"** |
| **핵심 연산** | **ANN Search** (근사 유사도 검색) | **Exact Match** (PK 조회) |
| **SQL 키워드** | `ORDER BY vector <=> '...'` | `WHERE id IN (...)` |
| **속도** | 인덱스 활용하여 매우 빠름 (Top-N) | Key-Value 조회 수준으로 즉시 반환 |
| **역할** | 1,000만 개 → 100개 추리기 | 100개 상품의 상세 정보 모델에 주입 |

---

### 5. 📝 도입 시 체크리스트 (구현 단계)

1. **차원(Dimension) 결정:** 임베딩 모델에 따라 벡터 크기(예: 128, 256, 768 등)가 결정됩니다. 차원이 클수록 정확하지만 느려집니다. (보통 64~128 차원으로 시작 추천)
2. **인덱스 타입 선택:**
   * **HNSW (Hierarchical Navigable Small World):** 속도와 정확도 밸런스가 가장 좋아 **표준**으로 쓰입니다.
   * **IVF (Inverted File):** 메모리를 아끼고 싶을 때 사용합니다.


3. **거리 측정 방식 (Metric):**
   * **Cosine Similarity (코사인 유사도):** 추천 시스템에서 가장 많이 씁니다. (방향성 중시)
   * **L2 / Euclidean:** 거리 기반.
   * **IP (Inner Product):** 내적 (속도 빠름).



---

## pgvector와 ANN 인덱스 (IVFFlat vs HNSW)

### 왜 pgvector인가 — 성능 1위가 아니라 운영 총비용

| 대안 | 한계 |
|---|---|
| 배치 top-K를 KV 저장소에 미리 저장 | 실시간 컨텍스트(방금 본 상품) 반영 불가, 유저 수 × K 저장 폭증 |
| Feast online store(pgvector 지원) | `feast apply`는 B-tree/GIN만 만들고 **ANN 인덱스는 자동 생성 안 함**, online store가 project 단위 단일 |
| 전용 벡터 DB(Pinecone·Milvus 등) | 운영 선례·담당이 없으면 신규 인프라 도입 비용 |
| BigQuery `VECTOR_SEARCH` | 배치·분석용. 쿼리당 수 초라 온라인 서빙 지연 요건 미달 |

pgvector의 이점은 "PostgreSQL이라서" 생긴다 — 벡터 검색 + SQL 필터를 한 쿼리로, 기존 RDB 운영 체계(백업·모니터링·권한) 재사용, 트랜잭션 안 테이블 swap으로 무중단 갱신.

### ANN 두 계열

| | IVFFlat (분할 계열) | HNSW (그래프 계열) |
|---|---|---|
| 원리 | k-means로 `lists`개 클러스터 → 쿼리와 가까운 `probes`개 클러스터만 스캔 | 다층 그래프(상위=고속도로, 하위=골목길)를 타고 내려가며 탐색 |
| 빌드 파라미터 | `lists` (빌드 시 고정) | `m`(기본 16), `ef_construction`(기본 64) |
| 조회 파라미터 | `ivfflat.probes` (기본 **1**) | `hnsw.ef_search` (기본 40) |
| 빌드 시간·메모리 | 빠름·가벼움, 메모리 ∝ `lists²` | 느림·무거움, 그래프 전체(데이터량 비례) |
| 같은 recall에서 속도 | 느림 | **빠름** |
| 빈 테이블에 생성 | ✗ (k-means 학습 필요) | ✓ |
| 증분 삽입 | 클러스터 배분이 낡음 → 재빌드 필요 | 자연스럽게 편입 |

**선택 기준**: 전량 교체(batch swap) + 빌드 비용 민감 → IVFFlat / 증분 갱신 + 쿼리 성능 우선 + 빌드 자원 여유 → HNSW.
매 배치 새 테이블을 만들고 인덱스를 빌드한 뒤 swap하는 구조라면 빌드 비용이 곧 일일 운영 비용이고, IVFFlat의 "배분 노후화"는 매번 재빌드하므로 발생하지 않는다.

### IVFFlat 파라미터 권장식

| 파라미터 | 권장 |
|---|---|
| `lists` | 행 ≤ 1M: `rows/1000` / 행 > 1M: **`sqrt(rows)`** |
| `probes` | `sqrt(lists)`부터 시작, recall이 포화되는 최소값 선택 |

빌드 메모리(pgvector 소스 기준):

```
numSamples = max(50 × lists, 10000)      # 테이블 튜플 수 상한
지배항 ≈ numSamples × lists × 4 bytes ≈ 200 × lists² bytes
```

→ **요구 메모리는 데이터 건수가 아니라 `lists`가 결정한다.** `maintenance_work_mem`을 넘으면 경고가 아니라 ERROR로 실패한다.

### 조회 패턴과 recall 측정

```sql
SET ivfflat.probes = 10;                       -- 세션(또는 SET LOCAL) 단위
SELECT id, 1 - (embedding <=> :q) AS score
FROM item_emb
ORDER BY embedding <=> :q                      -- ORDER BY 거리 + LIMIT = ANN 패턴
LIMIT 50;
```

- recall 측정: `SET enable_indexscan = off`로 exact 결과를 정답으로 두고, probes를 바꿔가며 `|ANN ∩ exact| / K` 평균과 지연(p50/p95)을 함께 본다. 운영 DB가 아닌 성능 환경에서 측정

### 함정

1. **연산자가 인덱스 opclass와 맞아야 인덱스를 탄다** — `vector_cosine_ops` 인덱스는 `<=>`만 탄다. `<->`(L2)·`<#>`(내적)로 정렬하면 seq scan. `EXPLAIN`으로 `Index Scan` 확인 (위 §4 예시의 `<->`는 L2 연산자다)
2. **`probes`는 인덱스가 아니라 조회 세션 값** — 적재 측이 정할 수 없고 조회 측(서빙 API)이 커넥션마다 `SET`해야 한다. 기본 1이라 아무도 안 정하면 recall이 바닥. 요청별로 다르게 쓰려면 `SET LOCAL`(풀 공유 커넥션 오염 방지)
3. **`lists`를 바꾸면 `probes`도 따라와야 한다** — 방치해도 장애는 아니고 recall이 낮아질 뿐
4. **`WHERE` 필터 + ANN** — probes 범위에서 먼저 k개를 뽑은 뒤 거르므로 결과가 LIMIT보다 적을 수 있다 → pgvector 0.8+ `ivfflat.iterative_scan = relaxed_order` 또는 probes 상향
5. **`maintenance_work_mem`은 DB 서버 파라미터** — `CREATE INDEX`는 서버 RAM으로 돈다. 클라이언트(배치 pod) 메모리를 올려도 무의미. traceback에 `psycopg2.errors.*` + `maintenance_work_mem`이면 DB 문제
6. **Aurora 기본값은 인스턴스 메모리 연동**(`GREATEST({DBInstanceClassMemory/63963136*1024}, 65536)` KB)이라 벡터 인덱스 빌드에는 작다 → 세션 한정 `SET`으로 올리되 `shared_buffers` 점유분을 뺀 범위 안에서
7. **인덱스 빌드는 쓰기 작업이라 writer에서만 일어난다** — reader가 커도 소용없다. writer/reader 사양 역전 여부 확인
8. **swap 직전에 빌드가 있으면 빌드 실패 = 서빙 테이블 미갱신**(신규 적재면 테이블 자체 미생성)
9. **데이터가 적으면 빌드 부하가 재현되지 않는다** — 샘플 수가 튜플 수로 상한되므로 검증 시 최소 `50 × lists` 행 이상

### 우리 사례

- [pgvector ANN 인덱스](../../mentor-notes/recsys_20260811_pgvector-ann-index.md) — Two-Tower 임베딩 적재가 IVFFlat 빌드 메모리 초과로 중단됐는데, 원인은 데이터량이 아니라 1M 초과 구간에 `rows/1000` 공식을 잘못 적용한 `lists` 값이었다(`sqrt(rows)`로 정정). Full Table Swap 구조라 IVFFlat 선택은 유지하고, 이후 서빙 API의 `probes`가 예전 `lists` 기준으로 고정돼 있어 재산정·recall 측정이 필요하다는 점도 정리
