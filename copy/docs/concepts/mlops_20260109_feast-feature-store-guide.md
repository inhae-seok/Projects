
# 🥑 Feast (Feature Store) 상세 가이드

## 1. Feast란 무엇인가?

Feast(Feature Store)는 머신러닝 모델의 학습(Training)과 서빙(Serving)에 사용되는 데이터를 일관성 있게 관리하고 제공하기 위한 오픈소스 프레임워크입니다. 데이터 엔지니어링과 ML 모델링 사이의 **"표준 인터페이스"** 역할을 수행합니다.

> **핵심 철학:** Feast는 직접 연산(Compute)을 수행하거나 데이터를 저장(Storage)하지 않습니다. 대신, 기존의 인프라(BigQuery, Redis 등)를 **연결하고 관리(Manage)**하는 오케스트레이터 역할을 합니다.

---

## 2. Feast 아키텍처

Feast는 인프라의 각 레이어를 다음과 같은 컴포넌트로 관리합니다.

### 🏛️ 데이터 흐름

`[Data Sources] -> [Offline Store] -> (Materialize) -> [Online Store]`

* **Registry:** 피처 정의와 메타데이터를 저장하는 중앙 저장소 (GCS, S3, Local 등)
* **Offline Store:** 과거 데이터를 조회하여 학습용 데이터셋 생성 (BigQuery, Snowflake 등)
* **Online Store:** 최신 피처 값을 저장하고 초고속 실시간 서빙 (Redis, DynamoDB 등)

---

## 3. 핵심 개념 (Core Concepts)

### 1) Entity (엔티티)

* 피처를 식별하는 **고유 키(Join Key)**입니다.
* 예: `user_id`, `product_id`

### 2) Feature View (피처 뷰)

* 특정 데이터 소스에서 가져온 **피처들의 논리적 묶음**입니다.
* 소스 위치, 엔티티 매핑, TTL(유효기간) 정보를 포함합니다.

### 3) Feature Service (피처 서비스)

* 특정 모델이 사용하기 위해 여러 피처 뷰에서 필요한 피처만 골라 담은 **최종 메뉴판**입니다.
* 모델 버전별로 피처 구성을 관리할 수 있게 해줍니다.

---

## 4. 주요 워크플로우

### Step 1. 정의 및 배포

`features.py`에 피처를 정의하고 레지스트리에 반영합니다.

```bash
$ feast apply

```

### Step 2. 데이터 동기화 (Materialization)

오프라인 스토어의 데이터를 온라인 스토어(Redis)로 적재합니다.

```bash
$ feast materialize-incremental $(date -u +"%Y-%m-%dT%H:%M:%S")

```

### Step 3. 데이터 조회

* **Offline (학습용):** `get_historical_features()` - 시점 정확성(Point-in-Time)이 보장된 데이터 조회.
* **Online (서빙용):** `get_online_features()` - 저지연(Low-latency) 실시간 조회.

---

## 5. Feast의 기능 범위 (Scope)

### ✅ Feast가 직접 해주는 것

* **피처 중앙 관리:** 모든 피처 정의를 한곳에서 관리하고 팀원과 공유.
* **PIT Join:** 복잡한 시간 기반 조인 로직을 자동으로 처리하여 데이터 누출(Leakage) 방지.
* **환경 일관성:** 학습 시 사용한 피처와 서빙 시 사용하는 피처의 일관성 보장.
* **데이터 동기화:** 배치 데이터를 실시간 저장소로 옮기는 작업 관리.

### 🚫 Feast가 하지 않는 것

* **복잡한 전처리:** SQL이나 Spark를 통한 집계 연산은 미리 수행되어 있어야 함 (dbt, Airflow 활용).
* **워크플로우 스케줄링:** 매일 데이터를 옮기는 작업은 Airflow 같은 스케줄러가 호출해줘야 함.
* **데이터 저장소 제공:** Redis나 BigQuery 같은 DB 인프라 관리.