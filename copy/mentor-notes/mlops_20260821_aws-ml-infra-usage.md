# 우리 ML 인프라의 AWS 사용 구조 — 서비스별 역할과 트레이드오프

> 계기: contentembv1 배치 장애 진단 중 "AWS의 어느 기능을 우리가 쓰고 있는가"가 정리되지 않아 파악.
> 관점: 서비스 카탈로그가 아니라 **우리 파이프라인의 어느 칸을 메우는가**로 정리한다.
> 지형도 색인 → `infra-map.md` ①-1
> 정리본: [AWS 위 ML 인프라 구성 — 서비스별 역할과 트레이드오프](../docs/concepts/mlops_20261207_aws-ml-infra-tradeoffs.md)

---

## 0. 큰 그림 — AWS ML 기능의 6개 축과 우리의 갈림길

| 축 | 대표 서비스 | 우리 |
|---|---|---|
| 컴퓨팅 | EKS, ECS/Fargate, EC2, Batch, Lambda | **EKS만** |
| 컨테이너·아티팩트 | ECR, S3 | **둘 다** (역할 분담, §2) |
| 데이터 | S3, Redshift, Athena, Glue, RDS/Aurora, DynamoDB, ElastiCache, MSK | **Aurora PG + S3** (웨어하우스는 GCP BigQuery) |
| ML 매니지드 | **SageMaker**(학습·튜닝·서빙·파이프라인·피처스토어), Bedrock | **미사용** |
| 권한·시크릿 | IAM, IRSA, Secrets Manager, KMS | **IAM/IRSA + SM** |
| 운영 | CloudWatch, Step Functions, EventBridge, Karpenter | **Karpenter** |

**갈림길이 하나 있었고 우리는 이미 선택한 상태다.** SageMaker 계열로 가면 학습·서빙·레지스트리를 AWS가 정의한 방식으로 조립하게 되고, EKS + 오픈소스로 가면 조립은 우리가 하되 구성 요소가 표준(k8s·OCI·PostgreSQL·MLflow)으로 남는다.
우리는 후자여서 **AWS 고유 결합이 IRSA / Secrets Manager / Aurora / ECR 네 곳에 국지화**되어 있다.

특징 하나 더: **컴퓨팅은 AWS, 데이터 웨어하우스는 GCP BigQuery인 하이브리드**다. SM에 GCP 서비스 계정 키가 들어있는 이유가 이것이고, 인증 관련 함정 대부분이 이 접착면에서 나온다.

---

## 1. EKS + Karpenter — 실행 계층

### EKS (Elastic Kubernetes Service)

**AWS가 k8s 컨트롤 플레인(API 서버·etcd·스케줄러)을 운영해주는 매니지드 k8s.** 우리는 워커 노드와 워크로드만 신경 쓴다.

| 환경 | 클러스터 |
|---|---|
| dev | `eks-dev-mlops-platform` |
| prod | `eks-dp-mlops-platform` |

- 클러스터가 **계정 분리와 1:1**이다 → `AWS_PROFILE`과 `KUBECONFIG`가 항상 짝으로 움직인다
- 우리 워크로드가 전부 여기서 돈다: Airflow KPO task 1개 = Pod 1개, KFP 스텝 = Argo Workflow 노드, 서빙 API = Deployment
- `~/.kube/config`는 전역 공유 파일이라 환경별로 분리하지 않으면 dev/prod가 섞인다

### Karpenter — 노드 오토스케일러

**파드가 Pending이면 그 파드의 `requests`·`nodeSelector`에 맞는 EC2 인스턴스를 즉석에서 골라 띄우고, 비면 정리한다.**

기존 Cluster Autoscaler와의 차이: CA는 미리 정의된 노드그룹(ASG)의 대수만 조절한다. Karpenter는 **인스턴스 타입 자체를 파드 요구량에 맞춰 선택**한다.

우리에게 의미:
- **GPU 노드를 상시 켜두지 않는다.** `contentembv1-gpu` NodePool은 학습 파드가 뜰 때만 노드가 생긴다. 주 1회 학습(twotower)·일 1회 인퍼런스인 배치 성격에 잘 맞는다
- 부작용: **consolidation(노드 정리)으로 장기 실행 파드가 축출될 수 있다** → 긴 배치엔 `karpenter.sh/do-not-disrupt` 어노테이션이 필요
- `requests`를 잘못 크게 잡으면 큰 인스턴스가 조용히 뜬다 → 비용이 코드 한 줄에 달려 있다

---

## 2. ECR vs S3 — 둘 다 저장소인데 왜 나뉘는가

핵심 질문이었던 부분. **저장 대상의 형식과, 누가 언제 꺼내는지가 다르다.**

| | ECR | S3 |
|---|---|---|
| 저장 단위 | **컨테이너 이미지** (레이어 묶음 + 매니페스트 + 태그) | **임의 객체** (파일 아무거나) |
| 접근 방법 | docker push/pull 프로토콜(OCI Distribution API)만 | HTTP·SDK(boto3)·CLI로 아무 프로세스나 GET/PUT |
| 누가 꺼내나 | **kubelet** — 파드를 띄우기 *전에* `image:` 필드를 보고 pull | **컨테이너 안의 프로세스** — 뜬 *다음* 코드가 읽음 |
| 특성 | 레이어 중복 제거·캐싱, 태그/다이제스트, 취약점 스캔 | 버전관리, 라이프사이클, prefix 구조, 대용량 |

**판단 기준 한 줄: 컨테이너가 뜨기 전에 필요하고 이미지 형태면 ECR, 뜬 다음 프로세스가 읽는 데이터면 S3.**

### 우리 실물

**ECR** (dev `759518045127…` / prod `368175631214…`)

- 모델별 이미지: `upload_image_{collabembv1,contentembv1,contentembv2,twotower,ranker,reranker,candidate_retrieval}.yaml` 워크플로우가 빌드→push
- 인증은 GitHub Actions의 `aws-actions/amazon-ecr-login`
- 이미지 **태그가 배포 버전**이다 → ArgoCD Image Updater가 태그를 감지해 매니페스트를 갱신

**S3** — 용도가 셋이고 성격이 다르다

| 버킷·용도 | 무엇이 들어가나 | 왜 이미지가 아니라 S3인가 |
|---|---|---|
| `airflow-dags-data-dev`, `airflow-mlops-dags` | **DAG 파일 + `src/` 코드** | 코드만 바뀌었을 때 **이미지 재빌드 없이 배포**하기 위함. GitHub Actions가 `aws s3 sync` → initContainer(aws-cli)가 파드 안으로 받아온다 |
| `triton-inference-server-repository-k8s{,-prod}` | rankerv1 **모델 가중치(Triton)** | 수백MB~GB를 이미지에 넣으면 pull 시간·레지스트리 용량이 폭증. S3에 두고 initContainer가 받아 emptyDir에 올린다 |
| GTE 임베딩 캐시 | 전처리 산출물(날짜 키) | 재실행 시 오래 걸리는 전처리를 건너뛰기 위한 **데이터** |

### 이 레포의 지배적 패턴

**이미지 = "환경"(의존성), S3 = "코드·데이터·가중치".**

이 분리가 있는 이유는 배포 속도다. 의존성은 거의 안 바뀌고 코드는 매일 바뀌는데, 둘을 같은 이미지에 넣으면 코드 한 줄 수정에 이미지 빌드+push+pull이 붙는다.

부작용도 있다 — S3는 **브랜치 공유 자원**이라 feature 브랜치가 `src/common`을 `--delete`로 통째 sync하면 **마지막 push가 이긴다.** "dev 에러인데 내 코드는 정상"의 1순위 원인.

**예외: contentembv1(KFP)만 코드를 S3가 아니라 런타임 git clone으로 받는다** → private repo라 GitHub PAT가 필요하고, 그게 지금 다루는 장애의 뿌리다. (→ `mlops_20260821_kfp-github-pat-secret-injection.md`)

---

## 3. Secrets Manager — 자격증명 중앙 저장소

**시크릿을 KMS로 암호화해 보관하고, IAM으로 누가 읽을 수 있는지 통제하고, 버전(AWSCURRENT / AWSPREVIOUS)으로 교체 이력을 남기는 서비스.**

k8s Secret과의 차이가 중요하다:

| | k8s Secret | AWS Secrets Manager |
|---|---|---|
| 저장 위치 | etcd (기본 base64 — **암호화가 아니다**) | AWS 관리 저장소 + KMS 암호화 |
| 범위 | 네임스페이스·클러스터 안 | 계정 전체 (클러스터 밖에서도 접근) |
| 이력 | 없음 | 버전·`LastChangedDate` |

우리 사용:

- 담긴 것: **GCP 서비스 계정 키**(BigQuery 접근 — 하이브리드 접착점), GitHub PAT(`dsd_github_personal_access_token`), pgvector DSN(`pg_write_dsn`·`display_pg_dsn`)
- 코드 접점은 **`src/common/secret.py`의 `AWSSecret` 한 곳**뿐 — 이게 나중에 이식성을 크게 좌우한다
- 이 클래스가 SM 값을 읽어 `os.environ.update()`로 주입한다 → **import 시점의 ENV와 `set()` 이후의 ENV가 다르다.** 환경 분기가 뒤집히는 함정의 정체
- 권한이 갈라진다: `DescribeSecret`만 있으면 **값은 못 봐도 언제 바뀌었는지는 알 수 있다** → 시크릿 교체 시점 추적에 쓸 수 있는 진단 수단

---

## 4. IAM / IRSA — "누가" 접근하는가

**IAM**: AWS 전체 권한 체계. `누가(principal)` `무엇에(resource)` `어떤 행동(action)`을 할 수 있는지 정책으로 기술.

**IRSA (IAM Roles for Service Accounts)**: k8s ServiceAccount에 IAM role ARN을 annotation으로 붙이면, 파드 안의 SDK가 OIDC 토큰으로 STS AssumeRole을 해서 **임시 자격증명**을 얻는 방식.

없었으면 어떻게 했을까 — 이게 IRSA의 존재 이유다:

| 대안 | 문제 |
|---|---|
| 노드 IAM role 공유 | 그 노드의 **모든 파드가 같은 권한** → 과다 권한 |
| 액세스 키를 이미지·ENV에 심기 | 유출 위험, 로테이션 불가 |

**→ IRSA는 "파드 단위 최소 권한"을 키 없이 만드는 방법.**

우리에게 나타나는 결과: **파드는 SM/S3를 읽는데 내 사람 계정은 못 읽는 상황이 정상이다.** 권한 주체가 아예 다르기 때문. 진단할 때 "값을 볼 수 없어서 못 고치는" 구간이 여기서 생긴다.

로컬 CLI는 별도 경로 — 사내 IdP로 `saml2aws login --idp-account {dev|prod}` → STS 임시 자격증명이 `~/.aws/credentials`에 기록된다. 영구 키를 두지 않는 대신 **만료되면 `UnrecognizedClientException`**.

---

## 5. Aurora PostgreSQL + pgvector — 벡터 검색 계층

**Aurora는 AWS가 PostgreSQL 호환으로 재구현한 엔진이고, 일반 RDS와의 결정적 차이는 스토리지가 인스턴스에서 분리되어 있다는 점이다.**

- 클러스터 전체가 **공유 볼륨 하나**(6-way 복제)를 본다 → reader 추가가 데이터 복사 없이 즉시
- 그 볼륨에 **쓸 수 있는 인스턴스는 정확히 1대**(writer). 나머지는 같은 볼륨을 읽기만 한다
- 역할이 인스턴스 속성이 아니라 **클러스터 멤버십**(`IsClusterWriter`)에 있다 → failover는 새 인스턴스 생성이 아니라 **역할 교체**

우리 사용: `pgvector` 확장으로 임베딩 ANN 검색 (prod `dsd-pgvec` / dev `dsd-pgvector`, 서빙 결과는 `dsd-recsys`).

함정 셋 (전부 실측된 것):

1. **writer에만 쓰기** — reader에 INSERT하면 `cannot execute INSERT in a read-only transaction`
2. **instance endpoint를 DSN에 박으면 HA가 쓰기 경로엔 무효** — prod `pg_write_dsn`이 이 상태
3. **인덱스 빌드는 DB 서버 메모리로 한다** — KPO pod를 키워도 무효. `ivfflat` 요구량 ≈ `(50 × lists) × lists × 4B`이고 Aurora 공급은 `maintenance_work_mem ≈ 인스턴스 메모리 / 64`

3번이 **매니지드의 한계가 드러난 지점**이다. 파라미터가 인스턴스 크기에 공식으로 묶여 있어, 메모리를 늘리려면 인스턴스를 키우는 것 외에 사실상 방법이 없다.

---

## 6. 우리가 안 쓰는 것과 그 이유

| 미사용 | 이유 |
|---|---|
| **SageMaker 전부** | 학습 = KPO/KFP + PyTorch, 실험추적·레지스트리 = **자체 호스팅 MLflow**(`mlflow.data.kurlycorp.kr`), 서빙 = FastAPI/Triton on EKS. 오픈소스로 이미 채워져 들어갈 자리가 없다 |
| Redshift·Athena·Glue | **웨어하우스가 GCP BigQuery** |
| Lambda·Step Functions | 오케스트레이션은 Airflow/KFP |
| MSK·Kinesis | 스트리밍 요구가 아직 없다 (전부 배치) |

---

## 7. AWS를 쓰는 것의 이점 — 우리 맥락에서

1. **컨트롤 플레인을 운영하지 않는다.** EKS 업그레이드·etcd 백업·API 서버 HA가 AWS 몫이다. 팀에 k8s 전담이 없어도 클러스터가 돈다
2. **GPU를 필요할 때만 쓴다.** Karpenter로 배치 시점에만 GPU 노드가 생긴다. 온프렘이면 GPU 서버를 사서 대부분 유휴로 둔다. 주 1회 학습 성격에 특히 유리
3. **권한·시크릿 체계가 이미 서 있다.** IRSA(파드 단위 최소권한) + SM(중앙 시크릿)을 자체 구축하려면 Vault 운영이 새 업무로 추가된다
4. **사내 표준이라 남의 것을 물려받는다.** 플랫폼팀이 같은 AWS 위에서 ArgoCD·self-hosted 러너·모니터링을 운영한다. 우리가 처음부터 짓지 않는다
5. **Aurora가 DBA 없이 HA를 준다.** failover·스토리지 자동확장·백업이 기본
6. **매니지드지만 lock-in이 얕다.** EKS/ECR/S3는 각각 k8s·OCI·S3 API라는 표준 위에 있다. SageMaker를 쓰지 않은 결과로 얻은 성질

## 8. 단점 — 실제로 비용을 치른 지점들

1. **계정 이중화 부담.** dev(`759518045127`)/prod(`368175631214`) 분리로 `AWS_PROFILE`·`KUBECONFIG`·ECR 레지스트리를 매번 명시해야 하고, 크로스어카운트는 IAM 정책 승인 대기가 붙는다 (dev→prod S3 GTE 접근 건)
2. **GCP와의 하이브리드 접착 비용.** 데이터는 BigQuery인데 컴퓨팅은 AWS → GCP SA 키를 SM에 넣고 런타임에 꺼내는 우회가 상시 존재한다. 인증 실패 지점이 하나 늘고, `set()` 시점·ENV 대소문자 같은 함정이 파생된다
3. **권한 가시성 부족.** 파드는 되는데 내 계정은 안 된다. PAT 종류를 확인 못 해 진단이 멈춘 것이 실례
4. **매니지드 기본값을 못 건드린다.** Aurora `maintenance_work_mem`이 인스턴스 크기에 묶여 pgvector 인덱스 빌드가 OOM → **해법이 "인스턴스 상향 요청"밖에 없었다.** 자체 PG면 파라미터 한 줄이다
5. **비용이 코드에 달려 있다.** Karpenter가 자동으로 노드를 띄우므로 잘못된 `requests` 하나로 큰 인스턴스가 조용히 뜬다. GCP↔AWS 왕복 egress도 발생
6. **AWS 고유 개념 학습 비용.** IRSA·Aurora writer/reader·SM 버전 스테이지는 k8s·PostgreSQL 지식만으로는 안 되는 층이다

### 종합

**우리 구성은 "매니지드의 운영 이점은 받으면서 lock-in은 국지화한" 균형에 가깝다.** 지불하는 대가는 AWS 자체가 아니라 대부분 **하이브리드(AWS 컴퓨팅 + GCP 데이터)에서 나온다.** 인증 우회, 크로스 클라우드 전송, 이중 권한 체계가 그것이다.

---

## ❓ 미확인

| 항목 | 확인 방법 |
|---|---|
| Feature Store의 Redis가 ElastiCache인지 EKS 자체 호스팅인지 | 플랫폼팀 문의 / 매니페스트 확인 |
| MLflow(`mlflow.data.kurlycorp.kr`) 호스팅 위치와 백엔드(DB·아티팩트 스토어) | 매니페스트·설정 확인 |
| 모니터링·알람 스택이 CloudWatch인지 Prometheus/Alertmanager인지 (`KubePodNotReady` 출처) | 알람 정의 확인 |
| Karpenter NodePool 정책 (consolidation·`expireAfter`) | NodePool 매니페스트 |

---

## 9. model-hub 기준 실물 배치표 (2026-08-21 레포 실측)

개념은 위 §1~§5, 여기는 **어느 값이 어디에 있는지**만.

### ECR — `airflow/dags/conf/aws/config.py`

```
{sso}.dkr.ecr.ap-northeast-2.amazonaws.com/personalized-recommendation-model-hub/{model}
  sso: dev 759518045127 / prod 368175631214
  model: contentembv1 · contentembv2 · collabembv1 · rankerv1 · rerankerv1 · twotower
       + campaign-personalization(campaign_ranker 재사용) · candidate_retrieval(정의만, 미사용)
```

- **태그 결정 2방식**: 대부분 DAG는 `get_latest_ecr_tag_func`(`describe_images` → `imagePushedAt` 최신 1건 → XCom) / **rankerv1만 `:latest` 고정**
- `image_pull_policy: "Always"` → 노드 캐시도 안 씀. **push = 다음 run의 실행 환경 변경**
- 이미지에 **코드가 없다** → 이미지 하나로 preprocess·train·infer·upload 전부, `arguments`만 다름

### S3 — 4계열, 성격이 다르다

| 계열 | 경로 | 비고 |
|---|---|---|
| ① 코드 배포 | dev `airflow-dags-data-dev` / prod `airflow-mlops-dags` → `dags/{env}/{repo}` | initContainer `amazon/aws-cli:2.8.5`가 `sync --delete`. **브랜치 공유 자원** |
| ② 모델 데이터·캐시 | `dsd-personalized-recommendation-model-hub{,-prod}` | `contentembv2/preprocess_cache/latest/content_embeddings.pkl`(GTE), twotower 시퀀스 캐시, `rankerv1/` 메타 |
| ③ Triton 모델 리포 | `triton-inference-server-repository-k8s{,-prod}` → `model_repository/rankerv1_core` | **dev가 접미사 없는 쪽** — 이름으로 환경 판단 금지 |
| ④ (S3 아님) | MinIO `s3://mlpipeline/artifacts/...` | KFP `file_outputs`·MLflow 아티팩트는 **클러스터 내부 MinIO**. IRSA 무관 |

**모델 간 S3 결합**: twotower `load_gte_cache()`가 contentembv2가 쓴 경로를 읽는다 → S3가 두 모델의 인터페이스. 상류 미실행 시 404 → zero vector fallback(설계된 동작).

### EKS

| 항목 | 값 |
|---|---|
| 네임스페이스 | KPO task는 전부 **`airflow-tasks`** / contentembv1 KFP는 `personalized-recommendation` / 컨트롤 플레인·MinIO는 `kubeflow` |
| ServiceAccount | 전 DAG 공통 **`eks-platform-for-s3`** (S3용 IRSA) → §2① sync의 인증 주체 |
| NodePool | `twotower-gpu` / `collabembv1-gpu·cpu`(collab·rankerv1·candidate_retrieval) / `contentembv1-gpu·cpu`(contentembv1·v2) / `personalized-recommendation-gpu`(Triton 배포) |
| 인스턴스 고정 | rankerv1 학습만 `g4dn.4xlarge` 명시 |
| `karpenter.sh/do-not-disrupt` | **twotower(train·infer), candidate_retrieval에만** |
| 파드 정리 | `is_delete_operator_pod: True` (전 DAG) |

### 파드 하나에서 ECR+S3가 합쳐지는 지점

```
initContainer  s3-sync  →  mount /home/{repo}   ← 여기에 코드를 sync
main container (ECR)    →  mount /root/{repo}   ← 같은 emptyDir를 다른 경로로 재마운트
                           PYTHONPATH=/root/{repo}
                           cd /root/{repo} && python3 src/projects/{model}/airflow/main.py --mode {…}
```

### 실행 경로가 둘이다

| | Airflow+KPO (7 DAG) | KFP (contentembv1만) |
|---|---|---|
| 코드 전달 | **S3 sync** | **런타임 git clone** (PAT 필요) |
| 태스크 간 데이터 | XCom + S3 | `file_outputs` → MinIO |
| 리소스 정의 | `make_resources`·`make_affinity_toleration` | `NODE_CONFIGS` dict |

→ KFP만 git clone인 것이 2026-07~08 배치 6주 장애의 뿌리. `mlops_20260821_kfp-github-pat-secret-injection.md`
