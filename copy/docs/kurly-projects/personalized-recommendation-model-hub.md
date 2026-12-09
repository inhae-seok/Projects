# kurly-dsd-personalized-recommendation-model-hub

개인화 추천 모델들을 플러그인 아키텍처로 관리하는 허브 레포지토리.
현재 3개의 모델(CollabEmbV1, ContentEmbV1, RerankV1)을 포함하며, KFP + Airflow 이중 배포 구조를 사용한다.

---

## 디렉토리 구조

```
kurly-dsd-personalized-recommendation-model-hub/
├── .github/workflows/          # CI/CD 워크플로우
├── airflow/
│   ├── dags/                   # Airflow DAG 파일
│   ├── images/                 # Airflow executor Docker 이미지
│   └── utils/
├── kfp/                        # 범용 KFP 래퍼 (모델 공통)
│   ├── pipeline.py             # 파이프라인 컴파일 CLI
│   ├── preprocess.py
│   ├── train.py
│   ├── infer.py
│   ├── persist.py
│   └── upload.py               # Kubeflow에 파이프라인 업로드
├── src/
│   ├── common/                 # 공통 기반 클래스 및 유틸
│   │   ├── kfp_abc.py          # 추상 기반 클래스 (플러그인 인터페이스)
│   │   ├── k8s.py              # K8s 설정 헬퍼
│   │   ├── data_handler.py     # S3/BigQuery 핸들러
│   │   ├── persist.py          # DB 저장 기반 클래스
│   │   ├── persist_dsd.py      # DSD 전용 저장 클래스
│   │   ├── utils.py            # 설정 로딩, Credentials 관리
│   │   └── secret.py           # AWS Secrets Manager 연동
│   ├── projects/
│   │   ├── collabembv1/        # 협업 필터링 임베딩 모델
│   │   ├── contentembv1/       # 콘텐츠 임베딩 모델 (VQ)
│   │   └── rerankerv1/         # 리랭킹 모델
│   └── demo/                   # 데모 서비스
└── utils/
    ├── k8s.py
    └── kfp_alert.py            # KFP Slack 알림
```

각 모델 프로젝트의 내부 구조:
```
src/projects/{model}/
├── airflow/
│   ├── main.py                 # Airflow 실행 엔트리포인트
│   └── configs.py
├── configs/
│   ├── config_dev.yaml
│   └── config_prod.yaml
├── docker/
│   ├── Dockerfile
│   └── requirements.txt
├── kfp/                        # KFP 파이프라인 구현체
│   ├── pipeline.py
│   ├── preprocess.py
│   ├── train.py
│   ├── infer.py
│   └── persist.py
├── query/                      # BigQuery SQL
└── scripts/                    # 모델 핵심 로직
    ├── model.py
    ├── preprocess.py
    ├── infer.py
    └── dataset.py
```

---

## 아키텍처: 플러그인 패턴

### 핵심 원리

`src/common/kfp_abc.py`에 정의된 추상 기반 클래스를 각 모델이 구현하고,
`kfp/*.py` 범용 래퍼가 `importlib`으로 모델별 구현체를 동적 로딩한다.

```python
# kfp/preprocess.py (범용 래퍼)
preprocessor = importlib.import_module(
    f"src.projects.{args.model}.kfp.preprocess"
).BasePreprocessor()
preprocessor.preprocess()
```

```bash
# 파이프라인 컴파일 CLI
python kfp/pipeline.py --model collabembv1 --image-uri <ECR_URI>
```

### 추상 기반 클래스

| 클래스 | 주요 메서드 | 설명 |
|--------|-------------|------|
| `PreprocessorBaseClass` | `load_data()`, `preprocess()`, `save()` | 데이터 전처리 |
| `TrainerBaseClass` | `load_data()`, `train()`, `save()` | 모델 학습 |
| `InfererBaseClass` | `load_data()`, `load_model()`, `load_artifacts()`, `infer()` | 추론 |
| `PersistBaseClass` | `load_embeddings()`, `persist()` | DB 저장 |
| `PipelineBaseClass` | `create_pipeline()` | KFP 파이프라인 정의 |

---

## 모델 상세

### 1. CollabEmbV1 (협업 임베딩)

**목적:** 구매 이력 기반 사용자/아이템 임베딩 생성

**원천 데이터** (`query/purchase_history.sql`):

| 테이블 | 설명 |
|--------|------|
| `bq-datafarm.data_warehouse.std_ord_prd_1d` | 주문-상품 일별 데이터 (메인) |
| `bq-datafarm.data_warehouse.cust_target_master_1d` | 고객 마스터 (UUID 매핑) |

- **데이터 유형:** 사용자 구매 행동 데이터
- **조회 기간:** 최근 365일 (설정 가능)
- **주요 컬럼:** cust_no, content_no, ord_dt, content_nm, group_ord_cd, m_uuid
- **필터 조건:** 유효 주문(deal_status < 40), 유효 상품, CC* 센터
- **전처리:** 사용자별 구매 시퀀스 생성 → 시맨틱 ID 인코딩 → 시퀀스 패딩(max_len=256), 최소 구매 2건 이상 사용자만 포함

**아키텍처:**
- T5 인코더 기반 seq2seq 모델
- 입력: 아이템 시맨틱 ID 시퀀스 (구매 이력)
- 출력: 사용자 임베딩 + 아이템 임베딩

**모델 구조** (`scripts/model.py`):
- T5 config: d_model=128, num_layers=4, num_heads=6
- 주문 포지션 임베딩 + 레이어 포지션 임베딩 결합
- 계층적 시맨틱 표현: 4개 코드북 레이어, 각 256 항목
- 최종 임베딩 차원: 16

**데이터 흐름:**
```
BigQuery (구매 이력)
    ↓ Preprocess
  - 사용자별 구매 이력 그룹핑
  - 시맨틱 ID 인코딩
  - 시퀀스 패딩 (max_len=256)
    ↓ Inference (GPU)
  - 아이템 임베딩 생성 (1회 forward)
  - 사용자 임베딩 배치 생성
    ↓ Persist
  PostgreSQL (pgvector) + BigQuery
```

**주요 하이퍼파라미터:**

| 파라미터 | 값 | 설명 |
|----------|-----|------|
| `item_embedding_dim` | 16 | 임베딩 차원 |
| `num_codebook_layers` | 4 | 코드북 레이어 수 |
| `codebook_size` | 256 | 코드북 크기 |
| `max_history_len` | 256 | 최대 시퀀스 길이 |
| `epochs` | 15 | 학습 에폭 |
| `batch_size` | 1024 | 학습 배치 크기 |
| `infer_batch_size` | 64 | 추론 배치 크기 |
| `lr` | 0.001 | 학습률 (AdamW) |

**DB 저장 테이블:**
- 사용자: `member_embeddings_collabembv1_p`
- 아이템: `contents_product_embeddings_collabembv1_p`

---

### 2. ContentEmbV1 (콘텐츠 임베딩)

**목적:** 상품 콘텐츠(텍스트, 카테고리, 속성) 기반 아이템 임베딩 생성

**원천 데이터** (`query/order_product_info.sql`):

| 테이블 | 설명 |
|--------|------|
| `bq-datafarm.data_warehouse.core_prd_info_1d` | 상품 기본 정보 |
| `bq-datafarm.data_warehouse.prd_info_1d` | 상품 메타데이터 |
| `bq-marketkurly.pms.contents_products_view` | PMS 상품 검색 데이터 |
| `bq-marketkurly.cms.mk_goods_view` | CMS 상품 설명 데이터 |
| `service-kurlydata.product_notice_info.product_image_ocr` | 상품 이미지 OCR 텍스트 |
| `bq-datafarm.data_warehouse.std_ord_prd_1d` | 주문 데이터 (상품 필터링용) |

- **데이터 유형:** 상품 속성/콘텐츠 데이터
- **조회 기간:** 최근 365일 주문 기반 상품 필터링
- **주요 컬럼:** content_no, content_nm, 가격, 카테고리(3단계), 검색 텍스트, 상품 설명, 썸네일 이미지
- **전처리:** 다중 소스 텍스트 결합 → HTML/특수문자 클리닝 → sentence-transformer 텍스트 임베딩 → item2index/item2feature 매핑 생성

**아키텍처:**
- Vector Quantization(VQ) 오토인코더
- 고차원 아이템 피처를 이산 표현 후 밀집 임베딩으로 압축

**모델 구조** (`scripts/model.py`):

- **VectorQuantizer:** VQ 코드북
  - 코드북 크기: 256 × 4 레이어 (계층적 양자화)
  - Beta=0.25 (commitment loss 가중치)
  - K-means 초기화 지원
  - Sinkhorn 알고리즘으로 미분 가능한 양자화 지원

- **ContentEmbModelV1:** 오토인코더
  - 인코더 MLP: 2048 → 1024 → 512 → 256 → 128 → 64 → 32
  - 각 인코더 스테이지에 VQ 레이어 삽입
  - 디코더 MLP: 대칭 구조
  - 배치 정규화 + 드롭아웃 지원
  - 다중 손실: 재구성 + 양자화 + 카테고리 예측

**데이터 흐름:**
```
BigQuery (상품 메타데이터)
    ↓ Preprocess
  - 텍스트 피처 추출
  - sentence-transformer로 텍스트 임베딩
    ↓ Train (GPU, conditional)
  - VQ 오토인코더 학습
  - collision rate로 best model 추적
  - MLflow로 실험 추적 및 모델 등록
    ↓ Inference (GPU)
  - 학습된 모델로 인코더 추론
  - 최종 레이어 임베딩 추출
    ↓ Persist
  PostgreSQL (pgvector) + BigQuery
```

**KFP DAG 구조:**
```
parse_intervals
    ↓
preprocess
    ├─[RUN_TRAIN=true]→ train → infer → persist
    └─[RUN_TRAIN=false]→ infer → persist
```

**주요 하이퍼파라미터:**

| 파라미터 | 값 | 설명 |
|----------|-----|------|
| `num_emb_list` | [256, 256, 256, 256] | 레이어별 VQ 코드북 크기 |
| `e_dim` | 16 | 출력 임베딩 차원 |
| `layers` | [2048, 1024, 512, 256, 128, 64, 32] | 오토인코더 hidden 크기 |
| `beta` | 0.25 | VQ commitment loss 가중치 |
| `sk_epsilons` | [0, 0, 0, 0.003] | Sinkhorn epsilon (마지막 레이어만 활성화) |
| `epochs` | 5000 | 최대 학습 에폭 |
| `quant_loss_weight` | 1.0 | VQ 손실 가중치 |
| `catg_loss_weight` | 0.1 | 카테고리 예측 손실 가중치 |
| `kmeans_init` | true | K-means 코드북 초기화 |

**DB 저장 테이블:**
- 아이템: `item_embeddings_contentembv1`

---

### 3. RerankV1 (리랭킹)

**목적:** 검색/추천 결과를 사용자 컨텍스트 기반으로 재정렬

**원천 데이터** (`query/item_info.sql`, `query/user_info.sql`):

| 테이블 | 설명 |
|--------|------|
| `bq-datafarm.data_warehouse.core_prd_info_1d` | 상품 카탈로그 |
| `bq-datafarm.data_science.dashboard_runout_alarm_1d_v2` | 판매 통계/재고 데이터 |
| `bq-datafarm.data_warehouse.std_ord_prd_1d` | 주문 이력 (사용자 센터 매핑) |

- **아이템 데이터:** content_no, center_cd(CC02/CC03/CC04), base_price, master_cd, 7일 평균 판매량(avg_cnt_7d) — 조회 기간: 최근 7일
- **사용자 데이터:** cust_no/member_no, center_cd, 최근 주문일 — 조회 기간: 최근 12개월
- **전처리:** 아이템-센터별 가격/판매 정보 + 사용자 센터 친화도 → Redis 캐싱 (TTL 25시간)

**로직** (`rerank.py`):
- 스코어 계산: 유사도(80%) + 판매량 랭크(20%)
- 센터 필터링: Redis에서 사용자/아이템 센터 매칭
- 파이프라인:
  1. Redis에서 사용자 센터 조회
  2. Redis에서 아이템 속성 배치 조회
  3. 판매량 랭크 정규화
  4. 복합 스코어 계산 및 정렬
  5. 리랭크 결과 + 디버그 정보 반환

---

## 배포 구조

### Airflow (정기 추론)

- 매일 새벽 1시(KST) 실행
- KubernetesPodOperator로 GPU 노드에서 실행
- 최신 ECR 이미지 태그 자동 조회

**Task 순서:**
1. `get_latest_ecr_tag` - ECR에서 최신 이미지 태그 조회
2. `inference-retrieval` - 임베딩 생성 (GPU Pod)
3. `push_embeddings` - DB 저장
4. `cleanup` - 임시 파일 정리

**볼륨 구성:**
- Init container: S3에서 코드 다운로드
- EmptyDir: 컨테이너 간 데이터 공유
- `/dev/shm`: 성능 향상용 메모리 백엔드

### KFP (학습 파이프라인)

- 컨테이너별 리소스 분리 (GPU/CPU 노드)
- MLflow를 통한 모델 버전 관리
- 조건부 실행 (`RUN_TRAIN` 플래그)

**노드 리소스:**

| 타입 | CPU req | CPU limit | MEM req | MEM limit | GPU |
|------|---------|-----------|---------|-----------|-----|
| GPU 노드 | 6 | 8 | 16GB | 32GB | 1 |
| CPU 노드 | 4 | 8 | 16GB | 32GB | - |

---

## CI/CD 워크플로우

### 이미지 빌드 (`upload_image_template.yaml`)

1. Dockerfile 변경 감지 (변경 없으면 스킵)
2. ECR 로그인
3. Docker BuildKit으로 빌드 (레이어 캐시 활용)
4. ECR 푸시: git SHA 앞 6자리 태그
5. 캐시 레이어: `personalized-recommendation-model-hub-cache/{model}:latest`

### KFP 파이프라인 배포 (`kfp_deploy_template.yaml`)

1. Docker 이미지 빌드
2. AWS Secrets Manager에서 크리덴셜 조회
3. `python kfp/pipeline.py --model {model} --image-uri {image}` 파이프라인 컴파일
4. `python kfp/upload.py --model {model}` Kubeflow에 업로드 (버전 자동 증가)
5. Slack 완료 알림

### Airflow DAG 배포 (`airflow_deploy.yaml`)

1. DAG ID 중복 검사 (`test_for_dag_id_duplicate.py`)
2. S3 sync: DAG 파일 + src/ 코드 업로드
   - Prod: `s3://airflow-mlops-dags/dags/prod/`
   - Dev: `s3://airflow-dags-data-dev/dags/dev/`
3. Slack 완료 알림

---

## Docker 전략

```dockerfile
FROM nvidia/cuda:12.1.1-cudnn8-runtime-ubuntu20.04

# 의존성만 설치 (uv 사용)
COPY requirements.txt ./
RUN uv pip install -r requirements.txt --system

# 애플리케이션 코드는 복사하지 않음
# Init container가 Git clone으로 코드 주입
CMD ["sleep", "3600"]
```

**코드와 의존성 분리:**
- 이미지: 의존성 레이어만 (변경 빈도 낮음)
- 코드: Init container가 Git clone으로 주입 (매 실행마다 최신)
- 효과: 코드 변경 시 이미지 재빌드 불필요

---

## DB 저장 패턴 (`src/common/persist.py`)

```
임베딩 파일 로드 (torch tensor)
    ↓
메타데이터 로드 (idx2user, idx2item 매핑)
    ↓
PostgreSQL 테이블 생성 (pgvector 확장)
- 날짜 파티셔닝
- VECTOR(embedding_dim) 컬럼
    ↓
청크 단위 삽입 (chunk_size=3000)
- PostgreSQL: execute_values 배치 삽입
- BigQuery: WRITE_APPEND LoadJob
```

---

## 설정 관리

**Config 로딩:**
```python
# src/common/utils.py
config = load_config(model_name, env)  # DEV/STG/PROD
config.model.kwargs.item_embedding_dim  # dot-notation 접근
```

**시크릿 관리:**
- AWS Secrets Manager에서 런타임에 조회
- Singleton 패턴으로 캐싱
- Init container가 `/aws_env/.env`에 기록

**주요 환경변수:**

| 변수 | 설명 |
|------|------|
| `ENV` | DEV / STG / PROD |
| `TARGET_DATE` | 추론 기준 날짜 |
| `GCP_SA_SECRET_NAME` | BigQuery 서비스 어카운트 |
| `MLFLOW_TRACKING_URI` | MLflow 서버 URL |
| `SLACK_WEBHOOK_URL` | 에러 알림 웹훅 |

---

## 전체 데이터 플로우

```
코드 푸시 (GitHub)
    ↓
CI/CD 트리거
    ├─ 이미지 빌드 → ECR
    ├─ KFP 파이프라인 컴파일 → Kubeflow
    └─ DAG 파일 → S3

스케줄 실행 (Airflow)
    ↓
KubernetesPodOperator
    ├─ Init: Git clone (코드 주입)
    ├─ Init: Secrets Manager (크리덴셜)
    └─ Main: 모델 추론 (GPU)
    ↓
임베딩 저장
    ├─ PostgreSQL (pgvector) - 서빙 용도
    └─ BigQuery - 분석 용도
```
