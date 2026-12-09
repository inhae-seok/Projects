# AWS 위 ML 인프라 구성 — 서비스별 역할과 트레이드오프

> 정리일: 2026-12-07
> 원재료: [우리 ML 인프라의 AWS 사용 구조](../../mentor-notes/mlops_20260821_aws-ml-infra-usage.md)

## 한 줄 요약

AWS에서 ML 인프라를 꾸릴 때 가장 큰 갈림길은 **SageMaker 계열(매니지드 조립)이냐, EKS + 오픈소스(직접 조립)냐**다. 후자를 고르면 클라우드 고유 결합이 권한·시크릿·DB·이미지 레지스트리 정도로 좁혀진다.

## 개념

### 6개 축과 갈림길

| 축 | 대표 서비스 |
|---|---|
| 컴퓨팅 | EKS, ECS/Fargate, EC2, Batch, Lambda |
| 컨테이너·아티팩트 | ECR, S3 |
| 데이터 | S3, Redshift, Athena, Glue, RDS/Aurora, DynamoDB, ElastiCache, MSK |
| ML 매니지드 | SageMaker(학습·튜닝·서빙·파이프라인·피처스토어), Bedrock |
| 권한·시크릿 | IAM, IRSA, Secrets Manager, KMS |
| 운영 | CloudWatch, Step Functions, EventBridge, Karpenter |

- **SageMaker 계열**: 학습·서빙·레지스트리를 AWS가 정한 방식으로 조립한다.
- **EKS + 오픈소스**: 조립은 직접 하지만 구성 요소가 표준(k8s·OCI·PostgreSQL·MLflow)으로 남는다.

### EKS와 Karpenter — 실행 계층

- **EKS**: 컨트롤 플레인(API 서버·etcd·스케줄러)을 AWS가 운영하는 매니지드 k8s. 사용자는 워커 노드와 워크로드만 관리한다.
- **Karpenter**: Pending 파드의 `requests`·`nodeSelector`에 맞는 **인스턴스 타입을 골라** 노드를 띄우고, 비면 정리한다. Cluster Autoscaler는 미리 정한 노드그룹의 **대수**만 조절한다는 점이 다르다.
  - GPU 노드를 상시 켜 두지 않아도 되므로 배치 학습에 잘 맞는다.
  - consolidation이 장기 실행 파드를 축출할 수 있다 → `karpenter.sh/do-not-disrupt` 어노테이션.
  - `requests`를 크게 잡으면 큰 인스턴스가 조용히 뜬다 — 비용이 코드 한 줄에 달려 있다.

### ECR vs S3 — 판단 기준

| | ECR | S3 |
|---|---|---|
| 저장 단위 | 컨테이너 이미지 (레이어 + 매니페스트 + 태그) | 임의 객체 |
| 접근 | OCI Distribution API (docker push/pull) | HTTP·SDK·CLI |
| 누가 꺼내나 | **kubelet** — 파드가 뜨기 *전에* | **컨테이너 안 프로세스** — 뜬 *다음에* |

**컨테이너가 뜨기 전에 필요한 이미지면 ECR, 뜬 다음 프로세스가 읽는 데이터면 S3.**

자주 쓰는 패턴은 **이미지 = 환경(의존성), S3 = 코드·데이터·가중치**다. 코드만 바뀌었을 때 이미지를 다시 빌드하지 않아도 되고, 큰 모델 가중치를 이미지에 넣지 않아 pull 시간을 줄인다. 대가로 S3 경로가 브랜치 간 **공유 자원**이 되면 마지막 sync가 이긴다.

### Secrets Manager vs k8s Secret

| | k8s Secret | AWS Secrets Manager |
|---|---|---|
| 저장 | etcd (기본 base64 — **암호화가 아님**) | KMS 암호화 |
| 범위 | 네임스페이스·클러스터 | 계정 전체 |
| 이력 | 없음 | 버전(AWSCURRENT/AWSPREVIOUS), 변경 시각 |

- `DescribeSecret` 권한만 있어도 값은 못 보지만 **언제 바뀌었는지**는 알 수 있다 — 교체 시점을 추적하는 진단 수단.
- 시크릿을 읽어 환경 변수로 주입하는 코드가 있으면, **import 시점과 주입 이후의 환경 변수가 다를 수 있다.**

### IAM / IRSA — 파드 단위 최소 권한

- **IRSA**: k8s ServiceAccount에 IAM role을 annotation으로 연결하면, 파드 안의 SDK가 OIDC 토큰으로 AssumeRole을 해 **임시 자격증명**을 받는다.
- 대안의 문제: 노드 role 공유는 과다 권한, 액세스 키를 심으면 유출·로테이션 문제.
- 결과적으로 **파드는 읽는데 사람 계정은 못 읽는 상황이 정상**이다. 권한 주체가 다르기 때문이다.

### Aurora PostgreSQL — 스토리지 분리형 DB

- 클러스터가 **공유 볼륨 하나**를 보므로 reader를 데이터 복사 없이 추가할 수 있다.
- 쓰기 가능한 인스턴스(writer)는 1대. 역할은 인스턴스 속성이 아니라 **클러스터 멤버십**이라, failover는 인스턴스 교체가 아니라 **역할 교체**다.
- 함정:
  1. reader에 쓰면 `cannot execute INSERT in a read-only transaction`.
  2. instance endpoint를 쓰기 DSN에 넣으면 failover 후 쓰기 경로에는 HA가 적용되지 않는다. cluster endpoint를 쓴다.
  3. 인덱스 빌드는 **DB 서버 메모리**로 한다. pgvector `ivfflat` 빌드 요구량은 대략 `(50 × lists) × lists × 4B`이고, Aurora의 `maintenance_work_mem` 기본값은 인스턴스 메모리에 비례한다 → 메모리를 늘리려면 사실상 인스턴스를 키워야 한다.

### 매니지드의 이점과 대가

| 이점 | 대가 |
|---|---|
| 컨트롤 플레인 운영 불필요 | 매니지드 기본값을 못 건드림 (예: DB 파라미터가 인스턴스 크기에 묶임) |
| GPU를 필요할 때만 사용 | 오토스케일러 때문에 비용이 `requests` 설정에 달림 |
| IRSA + Secrets Manager로 권한·시크릿 체계가 이미 있음 | 권한 가시성 부족 — 사람 계정으로 진단이 막히는 구간 |
| 관리형 DB의 HA·백업 | 클라우드 고유 개념(IRSA, writer/reader, 시크릿 버전) 학습 비용 |
| EKS·ECR·S3가 표준 API라 lock-in이 얕음 | dev/prod 계정 분리 시 프로필·kubeconfig·레지스트리를 매번 명시 |

**멀티클라우드 하이브리드**(예: 컴퓨팅은 AWS, 웨어하우스는 다른 클라우드)를 쓰면 대가의 상당 부분이 그 접착면에서 나온다. 다른 클라우드의 자격증명을 시크릿 저장소에 넣고 런타임에 꺼내는 우회, 클라우드 간 egress, 이중 권한 체계가 생긴다.

## 언제 쓰나 / 함정

- 새 컴포넌트를 어디에 둘지 정할 때: "뜨기 전이냐 뜬 후냐"(ECR/S3), "권한 주체가 파드냐 사람이냐"(IRSA)를 먼저 따진다.
- `kubectl`·AWS CLI를 dev/prod에서 함께 쓸 때 `AWS_PROFILE`과 `KUBECONFIG`는 항상 짝으로 움직인다.
- 오토스케일러 위에서 장기 배치를 돌리면 축출 방지 어노테이션 여부를 먼저 확인한다.

## 우리 사례

- 배치 장애 진단 중 "어떤 AWS 기능을 어디에 쓰고 있나"를 정리한 노트다. 컴퓨팅은 AWS, 웨어하우스는 다른 클라우드인 하이브리드 구성이다. 실제 리소스 배치표와 미확인 항목은 원본에만 둔다. → [원본](../../mentor-notes/mlops_20260821_aws-ml-infra-usage.md)
