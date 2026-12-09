# KFP 아티팩트 전달 메커니즘

> 작성일: 2026-03-31  
> 기반 코드베이스: kurly-dsd-personalized-recommendation-model-hub  
> 관련 프로젝트: contentembv1
> 정리본: [KFP 스텝 간 아티팩트 전달 — MinIO, file_outputs, MLflow, Airflow XCom 비교](../docs/concepts/mlops_20261207_kfp-artifact-passing.md)

---

## Part 1: MinIO와 artifact 개념

### MinIO — 클러스터 내부의 S3

AWS S3와 완전히 동일한 API를 쓰지만 외부가 아닌 쿠버네티스 클러스터 내부에 배포된 오브젝트 스토리지.  
KFP와 MLflow 둘 다 파일 저장 백엔드로 MinIO를 사용한다.

```
클러스터 내부
┌─────────────────────────────────────┐
│  KFP        MLflow        MinIO     │
│  (오케스트레이터)  (실험 추적)   (파일 저장소) │
│      │           │            ▲    │
│      └───────────┴────────────┘    │
│         둘 다 파일 저장은 MinIO로    │
└─────────────────────────────────────┘
```

### artifact 용어 정리

- **KFP artifact**: `file_outputs`에 선언한 파일. KFP가 자동으로 MinIO에 업로드/다운로드해줌
- **MLflow artifact**: `mlflow.log_artifact()`로 직접 올린 파일. MLflow UI에서 실험별로 조회 가능
- 둘 다 저장 위치는 MinIO지만, 관리 주체(KFP vs MLflow)가 다름

---

## Part 2: KFP 스텝 간 아티팩트 전달

### `file_outputs` + `dsl.InputArgumentPath` 동작 원리

```python
# pipeline.py — preprocess 정의
file_outputs={
    "raw_data":  "text_emb.npy",
    "meta_data": "meta.pkl"
}

# pipeline.py — train에 전달
train = self.op_train(
    dsl.InputArgumentPath(preprocess.outputs["raw_data"]),
    dsl.InputArgumentPath(preprocess.outputs["meta_data"]),
).set_display_name("train").after(preprocess)
```

**단계별 동작**:

1. preprocess 컨테이너가 로컬에 `text_emb.npy` 생성
2. 스텝 완료 시 KFP가 `file_outputs` 선언을 보고 MinIO에 자동 업로드
3. `preprocess.outputs["raw_data"]` → MinIO에 올라간 파일의 위치 참조 (파일 자체가 아님)
4. `dsl.InputArgumentPath(...)` → "train 컨테이너 시작 전에 저 파일을 로컬로 내려받아서 경로를 CLI 인자로 주입해줘"라는 KFP 지시어
5. train 컨테이너가 실제로 받는 CLI:

```bash
python3 kfp/train.py \
  --raw-data-path  /tmp/kfp_outputs/abc123/text_emb.npy \
  --meta-data-path /tmp/kfp_outputs/abc123/meta.pkl
```

**train.py 입장에서는 그냥 로컬 파일 경로** — MinIO 존재를 몰라도 됨

흐름 정리:

```
preprocess 컨테이너
  └─ text_emb.npy 로컬 생성
       │  KFP 자동 업로드
       ▼
    MinIO: s3://mlpipeline/artifacts/.../text_emb.npy
       │  KFP 자동 다운로드 + 경로 주입
       ▼
train 컨테이너
  --raw-data-path /tmp/.../text_emb.npy  ← 로컬 파일로 읽음
```

### `.after(preprocess)` — 실행 순서 선언

`dsl.InputArgumentPath`만으로는 순서가 보장되지 않는 경우가 있어서 명시적으로 추가.  
`.set_display_name("train")`은 KFP UI 표시 이름으로 동작에는 무관.

### train → infer 간 전달은 MLflow 경유 (KFP artifact 아님)

```python
# train.py
mlflow.pytorch.log_model(self.best_model, artifact_path="best_model")

# infer.py
mlflow.artifacts.download_artifacts(f"runs:/{self.run_id}/best_model/data/model.pth")
```

train의 `model.pth`는 `file_outputs`가 아닌 MLflow에 직접 저장 → infer가 `run_id`로 직접 조회.  
KFP artifact와 MLflow artifact가 혼용되는 지점.

---

## Part 3: KFP vs Airflow — 아티팩트 전달 비교

Airflow에도 태스크 간 데이터 전달 메커니즘(XCom)이 있지만 구조적 한계가 있음.

| | Airflow | KFP |
|--|---------|-----|
| 설계 목적 | 범용 워크플로우 오케스트레이션 | ML 파이프라인 특화 |
| 태스크 간 데이터 전달 | XCom (메타데이터 DB 저장, 소용량만 현실적) | file_outputs + MinIO (대용량 파일 가능) |
| 대용량 전달 우회법 | 직접 S3 경로 관리 (쓰고 읽는 코드 수동 작성) | 자동 처리 |
| 실험 추적 | 없음 (외부 연동 필요) | MLflow 내장 연동 |

**Airflow XCom 한계**:

```python
# 가능 — 문자열, 숫자 등 소용량
ti.xcom_push(key="ecr_tag", value="v1.0.0")

# 현실적으로 불가 — MB 단위 배열은 메타데이터 DB 한계 초과
ti.xcom_push(key="embeddings", value=np_array)
```

collabembv1 DAG에서 태그 문자열만 XCom으로 넘기고 실제 데이터(item_dataset.pkl, model.pth)는 S3 경유하는 이유가 이것.  
KFP의 `file_outputs`는 이 과정을 선언 하나로 추상화한 것.

---

## Part 4: MinIO TTL

MinIO 자체에 자동 TTL 없음. S3와 동일하게 버킷 수준 lifecycle 정책을 명시적으로 설정해야 함.

```json
{
  "Rules": [{
    "Expiration": { "Days": 30 },
    "Filter": { "Prefix": "artifacts/" },
    "Status": "Enabled"
  }]
}
```

**주의**: contentembv1 pipeline.py의 `set_ttl_seconds_after_finished(30)`은 MinIO 파일 TTL이 아님.

```python
# pipeline.py:161 — K8s Workflow 오브젝트 TTL (파이프라인 완료 후 30초 뒤 K8s 리소스 삭제)
# MinIO에 저장된 text_emb.npy, meta.pkl 등 파일과 무관
dsl.get_pipeline_conf().set_ttl_seconds_after_finished(30)
```

lifecycle 정책 미설정 시 매주 실행마다 artifact 세트가 MinIO에 누적됨 → 용량 확인 필요.
