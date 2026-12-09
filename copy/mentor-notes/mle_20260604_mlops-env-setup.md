# MLOps 환경 구성 — Airflow KPO / 로컬 / Kubeflow 노트북

> 레포: `kurly-dsd-personalized-recommendation-model-hub`
> 작성: 2026-06-04
> 정리본: [실행 환경 구성 — Airflow KPO / 로컬 / Kubeflow 노트북, 그리고 uv·Jupyter 커널](../docs/concepts/mle_20261207_execution-environments.md)

---

## 전체 흐름

```
로컬 개발
  ↓ git push (dev/main)
GitHub Actions
  ├── airflow_deploy.yaml : S3 sync → Airflow DAG 갱신
  └── upload_image_*.yaml : Docker build → ECR push
            ↓
Airflow KPO (EKS 실행)
  ├── init container : S3에서 src/ 코드 pull
  ├── main container : ECR 이미지 + 코드 실행
  └── 외부 접근 : AWS SA → SM → GCP SA → BigQuery / S3 / MLflow
```

---

## 1. Airflow KPO 환경

### 1-1. AWS 인증 — Service Account IAM Role

KPO pod는 `service_account_name: "eks-platform-for-s3"` SA에 IAM Role이 바인딩되어 있어서
**별도 credential 없이** boto3, aws-cli가 동작한다.

```python
# airflow/dags/airflow_dag_twotower.py
_kpo_common = {
    "namespace": "airflow-tasks",
    "service_account_name": "eks-platform-for-s3",   # ← 여기가 핵심
    ...
}
```

SA가 가진 권한:

| 대상 | 용도 |
|------|------|
| S3 `airflow-dags-data-dev` / `airflow-mlops-dags` | DAG sync (init container) |
| S3 `dsd-personalized-recommendation-model-hub(-prod)` | preprocess 캐시, GTE 캐시 |
| ECR `personalized-recommendation-model-hub/*` | 이미지 pull |
| Secrets Manager `dsd-personalized-recommendation-model-hub` | 앱 시크릿 일괄 조회 |
| ECR `describe-images` | `get_latest_ecr_tag_func()` 호출 |

### 1-2. GCP / BigQuery 인증 — SM 경유 SA JSON

GCP 직접 credential이 없으므로 AWS SM에서 GCP SA JSON을 꺼내 변환:

```python
# src/common/secret.py
class AWSSecret:
    def get_credentials(self):
        smsn = os.getenv("GCP_SA_SECRET_NAME")      # SM 키 이름을 env로 전달
        if smsn:
            return self._get_gcp_credentials(smsn)  # SM → SA JSON → Credentials

    def _get_gcp_credentials(self, secret_name):
        sa_info = eval(self._get_aws_secret(secret_name))
        return service_account.Credentials.from_service_account_info(sa_info)
```

`CredentialManager.set()` 한 번 호출로 두 가지 처리:
1. SM `dsd-personalized-recommendation-model-hub` → k/v 시크릿을 `os.environ`에 일괄 주입
   (`MLFLOW_TRACKING_URI`, `SLACK_WEBHOOK_URL`, `GCP_SA_SECRET_NAME` 등)
2. `GCP_SA_SECRET_NAME` 키로 SM에서 GCP SA JSON 로드 → Credentials 반환

### 1-3. 환경변수 주입 경로

```
DAG 정의 (env_vars dict)
  ├── ENV, TARGET_DATE, MODEL_NAME, PYTHONPATH       ← DAG 하드코딩
  ├── EXPERIMENT_VERSION, TT_MAX_WARM_TRAIN_USERS 등 ← dag_run.conf 템플릿
  └── MLFLOW_TRACKING_URI, SLACK_WEBHOOK_URL 등      ← airflow_deploy.yaml이 SM에서 읽어 주입
```

**airflow_deploy.yaml 배포 시 시크릿 주입 흐름:**
```yaml
- name: Fetch config from AWS Secrets Manager
  run: |
    aws secretsmanager get-secret-value \
      --secret-id "dsd-personalized-recommendation-model-hub" \
    | jq 'to_entries | map("\(.key)=\(.value)")' >> $GITHUB_ENV
# SLACK_WEBHOOK_URL, MLFLOW_TRACKING_URI 등이 Actions 환경변수로 세팅됨
# 이후 S3 sync 시 해당 값들이 DAG 코드와 함께 S3에 올라가는 게 아니라,
# DAG 파일의 env_vars dict에 이미 참조 방식으로 들어있음
```

> **중요:** env_vars는 DAG 파일에 Jinja 템플릿(`{{ dag_run.conf.get(...) }}`)으로 정의.
> 시크릿 값은 Airflow worker에서 실행 시점에 SM을 직접 조회하거나, 이미 주입된 환경변수를 참조.

### 1-4. S3 init container 코드 sync 패턴

ECR 이미지에는 라이브러리만 포함하고, **실행할 src/ 코드는 S3에서 매 실행마다 pull**한다.
→ 코드 변경 시 Docker rebuild 없이 S3 sync만으로 반영 가능.

```python
# init container: s3 sync → /home/repo
s3_init_container = models.V1Container(
    image="amazon/aws-cli:2.8.5",
    name="s3-sync",
    args=["s3", "sync",
          f"s3://{aws.conf.s3_bucket}/dags/{ENV.lower()}/{repo_name}",
          f"/home/{repo_name}", "--delete"],
)
# main container: /root/repo_name 에 마운트된 코드를 실행
arguments=[f"cd {_repo_path} && python3 src/projects/twotower/airflow/main.py --mode train"]
```

### 1-5. MLflow 접근

클러스터 내부 DNS 기반이라 **별도 인증 없이** 접근 가능.

| 환경 | URI |
|------|-----|
| dev | `http://mlflow.dev.data.kurlycorp.kr/` |
| prod | `http://mlflow.data.kurlycorp.kr/` |

`aws.conf.mlflow_tracking_uri`에서 읽어 `MLFLOW_TRACKING_URI` 환경변수로 주입.

---

## 2. 로컬 개발 환경

### 2-1. AWS 인증
```bash
# ~/.aws/credentials에 dev 프로파일 등록
# prod는 saml2aws login 별도 필요
export AWS_PROFILE=dev
python3 src/projects/twotower/airflow/main.py --mode train
```

SA가 없으므로 boto3는 **프로파일 기반** 으로 SM / S3 / ECR 접근.

### 2-2. GCP / BigQuery 인증

KPO와 동일하게 `CredentialManager.set()` 호출 → SM에서 자동 수령 (AWS 인증 선행 필요).

로컬 탐색/노트북 용도라면 ADC 방식도 사용 가능:
```bash
gcloud auth application-default login
```

### 2-3. 필수 환경변수

```bash
export ENV=dev                            # BQ 프로젝트, S3 버킷 분기
export TARGET_DATE="2026-06-03 00:00:00"  # 미설정 시 datetime.now() 사용
export PYTHONPATH=/path/to/repo
export MLFLOW_TRACKING_URI="http://mlflow.dev.data.kurlycorp.kr/"
# AWS 인증 있으면 아래는 CredentialManager.set()으로 자동 로드
# export GCP_SA_SECRET_NAME="..."
# export SLACK_WEBHOOK_URL="..."
```

### 2-4. 의존성 설치
```bash
# KPO 컨테이너와 동일한 패키지 환경 (uv 사용)
uv pip install torch==2.1.0 --extra-index-url https://download.pytorch.org/whl/cu121 --system
uv pip install -r src/projects/twotower/docker/requirements.txt --system
```

GPU 없는 로컬: config.yaml의 `device: cuda`가 자동 CPU fallback
```python
torch.device("cuda" if torch.cuda.is_available() else "cpu")
```

---

## 3. Kubeflow 노트북 환경

> 레퍼런스: `preprocess_debug.ipynb` (contentembv2)

### 3-1. 기본 환경 특성

| 항목 | 값 |
|------|-----|
| 실행 경로 | `/home/jovyan/kurly-dsd-personalized-recommendation-model-hub/` |
| Python 버전 | 3.8 (JupyterHub 기반) |
| 인증 | KPO와 동일 — SA IAM Role로 AWS 자동 인증 |
| GPU | 사용 가능 (노트북 서버 스펙에 따라 다름) |

### 3-2. PYTHONPATH 세팅

노트북 파일이 `notebooks/` 하위에 있어서 레포 루트까지 상대경로로 올라감:

```python
# notebooks/ → project/ → projects/ → src/ → repo_root (4단계)
REPO_ROOT = "../../../../"
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)
```

### 3-3. 패키지 설치 패턴

노트북 서버 이미지에 패키지가 **이미 대부분 설치**되어 있음.
누락 패키지만 선택적으로 pip install:

```python
def _is_installed(pkg_spec: str) -> bool:
    name = pkg_spec.split("==")[0].strip()
    try:
        importlib.metadata.version(name)
        return True
    except importlib.metadata.PackageNotFoundError:
        return False

# requirements.txt 파싱 → 미설치만 pip install
to_install = [pkg for pkg in req_lines if not _is_installed(pkg)]
if to_install:
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", *to_install])
    print("설치 완료 — 커널 재시작 후 처음부터 다시 실행")
```

> **주의:** 설치 후 커널 재시작 필요. 재시작 전에는 새 패키지 import가 안 됨.

### 3-4. 인증 — CredentialManager

SA IAM Role이 노트북 서버 pod에도 바인딩되어 있어서 로컬과 달리 AWS_PROFILE 불필요:

```python
from src.common.utils import CredentialManager
CredentialManager().set()
# → SM에서 GCP SA JSON 로드 → os.environ 업데이트 → BigQuery 사용 가능
```

### 3-5. 환경변수 오버라이드

KPO에서는 DAG가 env_vars로 주입하지만, 노트북은 **직접 os.environ 세팅**:

```python
# 특정 날짜 지정 (미지정 시 datetime.now())
# os.environ["TARGET_DATE"] = "2026-04-16 00:00:00"

# 10k 샘플링 여부 (기본값 True)
# os.environ["DEV_SAMPLING"] = "True"

configs = Configs()   # ← 이 시점에 환경변수 읽힘
```

> **패턴:** `os.environ` 세팅 → `Configs()` 인스턴스화 순서가 중요.
> Configs는 `Field(default_factory=lambda: os.environ.get(...))` 방식이라 인스턴스화 시점에 env를 읽음.

### 3-6. 모듈 reload 패턴

노트북에서 코드 수정 후 재실행 시 Python 모듈 캐시를 우회:

```python
import importlib
import src.projects.contentembv2.kfp.preprocess as preprocess_mod
importlib.reload(preprocess_mod)

from src.projects.contentembv2.kfp.preprocess import BasePreprocessor
```

> **주의:** `importlib.reload()` 후에 반드시 `from ... import ...` 재실행 필요.
> reload 전에 import한 심볼은 이전 버전 그대로임.

### 3-7. Python 3.8 호환성 처리

Kubeflow 노트북은 Python 3.8이라 `backports.zoneinfo` 가 필요:

```python
try:
    import backports.zoneinfo
except ModuleNotFoundError:
    # Python 3.9+에서는 표준 zoneinfo로 패치
    import zoneinfo, types
    _backports = types.ModuleType('backports')
    _backports.zoneinfo = zoneinfo
    sys.modules['backports'] = _backports
    sys.modules['backports.zoneinfo'] = zoneinfo
```

타입 힌트도 Python 3.8 기준: `Optional[str]` 사용 (또는 `from __future__ import annotations`).

---

## 4. 환경별 비교 요약

| 항목 | Airflow KPO | 로컬 | Kubeflow 노트북 |
|------|------------|------|----------------|
| **AWS 인증** | SA IAM Role (자동) | `~/.aws/credentials` 프로파일 | SA IAM Role (자동) |
| **GCP 인증** | SM → SA JSON → Credentials | 동일 또는 ADC | SM → SA JSON → Credentials |
| **환경변수 주입** | DAG `env_vars` dict | 로컬 shell export | `os.environ` 직접 세팅 |
| **코드 위치** | S3 sync (init container) | 로컬 레포 | `/home/jovyan/레포` (마운트) |
| **패키지** | Docker 이미지에 포함 | `uv pip install` | 이미지에 대부분 포함, 누락만 pip |
| **MLflow** | 클러스터 내부 DNS | 동일 URI (외부 접근) | 동일 URI |
| **GPU** | Karpenter NodePool 스케줄 | 로컬 GPU (없으면 CPU fallback) | 노트북 서버 스펙 |
| **BQ 프로젝트** | `ENV` env로 자동 분기 | 동일 | `ENV` 미설정 시 dev 기본값 |

### dev/prod 리소스 분기

| 항목 | dev | prod |
|------|-----|------|
| BQ 프로젝트 | `service-kurlydata-dev` | `service-kurlydata` |
| S3 캐시 버킷 | `dsd-personalized-recommendation-model-hub` | `...-prod` |
| S3 DAG sync | `airflow-dags-data-dev` | `airflow-mlops-dags` |
| ECR registry | `759518045127.dkr.ecr...` | `368175631214.dkr.ecr...` |
| EKS 클러스터 | `eks-dev-mlops-platform` | `eks-dp-mlops-platform` |
| MLflow | `mlflow.dev.data.kurlycorp.kr` | `mlflow.data.kurlycorp.kr` |
| max_users (config.yaml) | 500 | 1,000,000 |

---

## 5. 핵심 설계 포인트

1. **인증 레이어 분리**: AWS 인증(SA/프로파일) → SM → GCP SA JSON 순서로 계층화.
   GCP credential을 코드/이미지에 포함하지 않고 런타임에 SM에서 수령.

2. **이미지와 코드 분리**: ECR 이미지 = 라이브러리 레이어, S3 = 실행 코드.
   코드 핫픽스 시 Docker rebuild 없이 git push → S3 sync만으로 반영 가능.

3. **ENV 환경변수 하나로 분기**: `service-kurlydata` vs `service-kurlydata-dev`,
   `dsd-...-prod` vs `dsd-...` 등 모든 리소스 주소가 `ENV` 하나로 자동 선택됨.

4. **Configs 인스턴스화 타이밍**: `Configs()`는 `Field(default_factory=...)` 패턴이라
   인스턴스화 시점에 환경변수를 읽음 → `os.environ` 세팅 후 `Configs()` 호출 순서 중요.
