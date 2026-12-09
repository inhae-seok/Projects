# 인프라 지형도

> `/mlops-explain`이 유지하는 **색인**. 교재가 아니라 "이 용어가 어디에 속하는지" 찾는 지도다.
> 긴 설명은 `mentor-notes/{domain}_{날짜}_{주제}.md`에, 여기엔 한두 줄만.
> 계층은 위 → 아래로 감싸는 관계. 초기 시딩 2026-08-21 (contentembv1 장애 진단에서 실측한 값 기준)

---

## ① 클라우드 계정

| 항목 | 값 |
|------|-----|
| AWS dev | `759518045127` (`AWS_PROFILE=dev`) |
| AWS prod | `368175631214` (`AWS_PROFILE=prod`) |
| GCP | `service-kurlydata` (prod) / `service-kurlydata-dev` |
| 인증 | `saml2aws login --idp-account {dev\|prod}` → 임시 자격증명이 `~/.aws/credentials`에 기록. **만료되면 `UnrecognizedClientException`** |
| **IRSA** | 파드가 AWS 권한을 갖는 방식. 사람 계정 권한과 **별개** — 파드는 SM을 읽는데 내 계정은 못 읽는 상황이 정상적으로 발생한다· 내 계정에 막힌 SM을 파드 IRSA로 꺼내 보는 건 기술적으론 되지만 **접근통제 우회** — 목적·승인 없이 쓰지 않는다 (2026-10-22) |

### ①-1 우리가 쓰는 AWS 서비스 (역할 색인)

| 서비스 | 우리 파이프라인에서의 역할 |
|---|---|
| EKS | 배치·서빙 실행 계층 (컨트롤 플레인은 AWS 운영) |
| Karpenter | 파드 요구량에 맞춰 EC2 즉석 생성·정리 → **GPU 상시 유지 안 함** |
| ECR | **컨테이너 이미지 = 실행 "환경"**(python+의존성). kubelet이 파드 뜨기 전에 pull.
우리 용도 6종: ①배치 모델 이미지(`personalized-recommendation-model-hub/{model}`) ②**실행 버전 결정** — DAG가 런타임에 `describe_images`로 최신 push 태그 선택(`get_latest_ecr_tag_func`) ③서빙 API ④데모 웹 ⑤Triton 서버 이미지 ⑥Helm 차트(OCI). 공개 이미지(aws-cli·alpine/git)는 ECR 경유 안 함 |
| S3 | **코드·모델 가중치·캐시 = "데이터"**. 컨테이너가 뜬 뒤 프로세스가 읽음 |
| Secrets Manager | GCP SA 키·GitHub PAT·pg DSN. 코드 접점은 `src/common/secret.py` 한 곳 |
| IAM / IRSA | 파드 단위 최소권한(키 없이 STS AssumeRole). 사람 계정과 **별 체계** |
| Aurora PG + pgvector | 임베딩 ANN (→ ⑨-1) |
| SAML SSO (`saml2aws`) | 로컬 CLI 임시 자격증명 |

**ECR vs S3 판단 한 줄**: 컨테이너가 **뜨기 전에** 필요하고 이미지 형태면 ECR, **뜬 다음** 프로세스가 읽는 데이터면 S3.
→ 코드를 이미지에 넣지 않고 S3에 두는 이유는 **코드 수정에 이미지 재빌드를 붙이지 않기 위함**(의존성=이미지 / 코드=S3 분리).

**미사용**: SageMaker 전부(오픈소스 MLflow·KFP·FastAPI로 대체), Redshift·Athena·Glue(웨어하우스가 GCP BQ), Lambda·Step Functions, MSK·Kinesis.

**우리 구성의 성격**: 컴퓨팅 AWS + 데이터 GCP **하이브리드**. AWS 고유 결합은 `IRSA / SM / Aurora / ECR` 4곳에 국지화 → lock-in은 얕고, 비용은 대부분 하이브리드 접착면에서 발생.
→ 상세: `mlops_20260821_aws-ml-infra-usage.md`

### ①-3-0 "인스턴스"는 어원이 같고 **층이 다르다** (2026-09-23)

같은 단어가 우리 스택의 세 층에서 쓰인다. 판별은 **"내가 그 안에 들어갈 수 있나"**.

```
① EC2 인스턴스 (c5.2xlarge) = k8s 노드 1대      ← 우리 계정. exec/SSH 가능
     └ ② 파드                                    ← "인스턴스"라 부르지 않는다
          └ ③ gunicorn 워커 프로세스 8개
               └ ④ Python 객체 = RankerV1Ranker "인스턴스"   ← 인프라와 무관

별도 ⑤ Aurora DB 인스턴스 (db.r6g.xlarge)       ← AWS 소유 계정. OS 접근 불가
     └ PostgreSQL 프로세스만 (우리 컨테이너 못 올림)
```

| 판별 질문 | 무엇 | 조회 |
|----------|------|------|
| exec/SSH로 들어갈 수 있나 | **EC2 인스턴스**(= k8s 노드) | `aws ec2 describe-instances` / `kubectl get nodes` |
| 접속만 되고 OS는 못 보나 | **관리형 서비스 인스턴스**(RDS·Aurora·ElastiCache) | `aws rds describe-db-instances` |
| 코드에서 `ClassName()`으로 만들어지나 | **객체 인스턴스** | — |

- **`db.` 접두사 = "AWS가 관리하고 우리는 못 들어간다"는 표시.** RDS 요금이 같은 크기 EC2보다 비싼 이유
- 실물: perf 파드가 뜬 노드 `ip-10-173-29-138.ap-northeast-2.compute.internal`(= EC2 인스턴스, c5.xlarge) 위에 **파드가 얹힌다**.
  파드 자체는 인스턴스가 아니다
- ④ 예: `routes.py`의 "ranker 인스턴스가 캐시에 있는지"(Python 객체) / 커넥션 풀이 **워커 프로세스마다 하나씩** 생기는 것도 이 층

### ①-3 인스턴스 타입 읽는 법과 우리 현황 (2026-09-23)

```
c5.2xlarge  =  [패밀리][세대][부가옵션].[크기]        db.r6g.xlarge  ← RDS는 db. 접두사
```

**패밀리 = 무엇에 최적화됐나** (vCPU:메모리 비율이 곧 성격)

| 문자 | 계열 | vCPU:메모리 |
|------|------|------------|
| t | 버스터블 범용 (CPU 크레딧, 소진 시 baseline 스로틀) | 1:2~4 |
| m | 범용 | 1:4 |
| c | 컴퓨트 최적화 | 1:2 |
| r | 메모리 최적화 | **1:8** |
| g·p·inf·trn | 가속 컴퓨팅(GPU/전용칩) | — |

**크기는 `large` 기준 2배씩** — xlarge=×2, 2xlarge=×4. `c5.2xlarge`=8/16GB, `r6g.xlarge`=4/32GB.
→ **같은 xlarge라도 패밀리에 따라 메모리가 4배 차이난다.**

**부가 옵션 중 둘만 기억하면 된다**
- `g` = **Graviton**(AWS ARM 칩). 20~40% 저렴하나 **이미지가 arm64여야 한다** → 팀 Docker 빌드 규칙(`--platform linux/amd64` 분기)이 이것 때문
- `t` 패밀리 = **버스터블**. `t3.medium` baseline 20% — 지속 부하에 부적합

**우리 현황**

| 용도 | 환경 | 인스턴스 | vCPU/메모리 |
|------|------|---------|------------|
| 서빙 API 노드 | dev / stg / perf / **prod** | `t3.medium` / `c5.xlarge` / `c5.xlarge` / **`c5.2xlarge`** | 2·4 / 4·8 / 4·8 / **8·16GB** |
| pgvector DB | prod `dsd-pgvec` | **`db.r6g.xlarge` ×2** (실측 2026-09-22) | 4 / 32GB |
| | perf | `db.t4g.large` | 2 / 8GB |
| 학습 KPO/KFP | dev | Karpenter 즉석 생성 (GPU 상시 미유지) | 가변 |

- **DB에 `r6g`는 타당** — 벡터 검색은 임베딩·ivfflat이 메모리에 올라와야 하고, 빌드 가능량도
  `maintenance_work_mem ≈ 메모리/64`로 메모리에 직결된다(⑨-1). 같은 xlarge라도 `c6g`(8GB)면 빌드 자체가 불가
- ⚠️ **prod 서빙이 `c`(컴퓨트) 계열인데 실측상 CPU를 거의 안 쓴다** — 서버 지연 60~120ms 중 Triton 추론 3ms,
  나머지는 DB·네트워크 대기(DB AAS ~0.3). 반면 메모리는 파드 request 12Gi vs 노드 16GB로 빠듯해
  **노드당 파드 1개**만 들어간다. `m`/`r` 계열이 더 맞을 가능성 — **추정, 노드 사용률 미실측**
- ⚠️ **dev가 `t3.medium`(버스터블)에 gunicorn 워커 4개** — 지속 부하 시 크레딧 소진 후 스로틀.
  dev 통합테스트가 간헐적으로 느리면 여기를 먼저 본다 — **추정**

#### ①-3-1 GPU 인스턴스 — 우리는 전부 `g4dn`(T4 1장) (2026-09-23)

| 패밀리 | 칩 | 용도 |
|--------|-----|------|
| **g**(g4dn·g5·g6) | NVIDIA T4 / A10G / L4 | 추론·중소 학습. 가성비 |
| p(p3·p4d·p5) | V100 / A100 / H100 | 대규모 학습 |
| inf · trn | AWS Inferentia / Trainium | 추론 / 학습 전용 자체 칩 |

`g4dn.xlarge` = **g**(GPU) **4**(세대) **d**(로컬 NVMe) **n**(네트워크 강화).

⚠️ **`g4dn`은 xlarge~8xlarge가 전부 GPU 1장이다.** 크기를 올리는 건 CPU·RAM을 올리는 것.

| 크기 | vCPU/RAM | GPU |
|------|----------|-----|
| g4dn.xlarge | 4 / 16GB | 1 |
| **g4dn.4xlarge** | **16 / 64GB** | **1** |
| g4dn.12xlarge | 48 / 192GB | 4 |

**우리 GPU 사용처 2곳**

| 용도 | 인스턴스 | GPU | 지정 방식 |
|------|---------|-----|----------|
| **Triton 추론 서버**(서빙, prod) | **`g4dn.xlarge` 고정** | 1 | `nodeSelector`에 instance-type 하드코딩 + toleration `personalized-recommendation-gpu`. **replicas 1** |
| **학습·인퍼런스**(model-hub Airflow KPO, dev) | 대부분 **라벨만** 지정 → Karpenter 즉석 생성 | **전부 1** | `make_affinity_toleration("{model}-gpu")` |

학습 DAG별 리소스: twotower 7cpu/56Gi · rankerv1_train 4/56Gi(**유일하게 `g4dn.4xlarge` 명시**) ·
collabembv1·candidate_retrieval 4/24Gi · contentembv1 4/16Gi · rankerv1 인퍼런스 4/16Gi. **멀티 GPU 학습 없음.**

→ **인스턴스를 키우는 이유가 GPU가 아니라 호스트 메모리다.** twotower는 preprocess save OOM(2026-09-11)으로
48→56Gi 상향하며 g4dn.4xlarge(64GiB)가 필요해졌다. 모델이 커서가 아니라 전처리 데이터가 커서다.

연결: rankerv1 batch 255 상한은 **T4의 CUDA grid 제약** / Karpenter가 GPU 노드를 상시 유지하지 않는 건
**비용** 때문이고 그 부작용이 "학습 종료 직후 후속 파드 축출(exit 137)" / DSD-1770은 이 `g4dn.xlarge` 노드의 drift 교체(②-2).

### ①-2 네트워크 경계 (VPC · 서브넷 · 피어링 · 보안그룹)

파드가 외부 DB에 붙을 때 통과하는 관문. **코드·자격증명이 멀쩡해도 여기서 막히면 `Connection timed out`**이 난다.

| 용어 | 한 줄 |
|---|---|
| VPC | 계정 안의 사설 네트워크. prod = `vpc-0130339cea7b6824f` (`10.176.0.0/16`) |
| 서브넷 | VPC를 AZ별로 쪼갠 IP 구획. EC2 노드는 반드시 어느 서브넷 하나에 뜬다 |
| 라우트 테이블 | "이 대역으로 가려면 어느 문으로" 규칙. 서브넷에 붙는다 |
| VPC 피어링 | 다른 VPC와 사설 통신하는 문. **양쪽 라우트 + 양쪽 SG 4개가 다 열려야** 통한다 |
| 보안그룹(SG) | 인스턴스/DB 단위 방화벽. **거부는 응답 없이 폐기** → refused가 아니라 timeout |

**실패 3종 구분 (진단 핵심)**: `refused`=서버 도달·포트 닫힘(즉시) / `authentication failed`=도달·자격증명 문제 / **`timed out`=도달 실패**(SYN 재전송 소진 ≈130초).

우리 prod 실측(2026-08-23): mlops 서브넷은 구·신(`-sub` 접미) 모두 같은 RT `rtb-06c58b4510d745c72`,
`172.31.0.0/16 → pcx-09eb475dbd48dee28` 경로 보유. 피어링에 우리 대역이 `10.176.0.0/16` 전체 등록.
→ **우리 쪽 라우팅엔 구·신 차이 없음.** 차단이 있다면 상대 VPC(`vpc-ec4a6385`, 계정 `804823275049`) 라우팅 또는 RDS SG.

## ② 클러스터 (EKS)

| 환경 | 클러스터 |
|------|---------|
| dev | `eks-dev-mlops-platform` |
| prod | `eks-dp-mlops-platform` |

`~/.kube/config`는 전역 공유라 **환경별 파일로 분리**한다: `export KUBECONFIG=~/.kube/config-dev`
→ 미설정 시 kubectl이 기본값 `localhost:8080`으로 붙어 `connection refused`가 난다.

### ②-2 Karpenter가 노드를 교체하는 계기 3가지 (2026-09-18 DSD-1770 장애)

Karpenter는 **사람이 시키지 않아도** 노드를 갈아끼운다. 계기가 셋이다.

| 계기 | 트리거 |
|------|--------|
| consolidation | 노드가 비었거나 더 싼 조합으로 합칠 수 있을 때 |
| `expireAfter` | 노드 수명 만료 (보안 패치 목적) |
| **drift** | **NodePool 선언과 실물이 달라졌을 때** — "AMI는 최신" 선언이면 AWS가 새 AMI를 내는 순간 기존 노드 전부가 교체 대상 |

**drift는 AWS의 AMI 갱신 시점이 곧 우리 노드 교체 시점**이라 예고 없이 일어난다.
2026-09-18 Triton 노드가 이걸로 교체되며 `replicas: 1`이라 완전 공백 → 서빙 API 3대까지 연쇄 NotReady.
대응: ① Triton NodePool **AMI 버전 고정**(드리프트 원인 제거) ② `/readyz`에서 Triton 체크 제거(전파 차단, [PR #51](https://github.com/thefarmersfront/kurly-dsd-personalized-recommendation-model/pull/51)).
PDB(PodDisruptionBudget)는 replica=1에서 드리프트 교체를 무기한 막는 트레이드오프가 있어 미채택.

→ 파드를 이 축출로부터 보호하는 어노테이션은 `⑥`의 `karpenter.sh/do-not-disrupt`.

### ②-1 KPO task 한 번의 경로 (twotower train 실측)

**EKS가 담당하는 구간은 3~7이다.** 익숙한 장애 증상이 어느 번호에서 나오는지가 이 순서에 붙는다.

```
1. Airflow 스케줄러 파드(ns airflowx)가 스케줄 감지
2. PythonOperator가 boto3로 ECR describe_images → 최신 태그 XCom       ← ECR 조회
3. KPO가 EKS API에 파드 생성 요청 (ns airflow-tasks, SA, 리소스, 노드제약)
4. k8s 스케줄러가 노드 배치 → 여유 없으면 Karpenter가 EC2 신규 생성    ← Unschedulable
5. kubelet이 ECR에서 이미지 pull                                        ← 태그 문제
6. initContainer `s3-sync`(amazon/aws-cli)가 s3://{bucket}/dags/{env}/{repo} → emptyDir  ← S3 브랜치 덮어쓰기
7. main 컨테이너가 같은 emptyDir 마운트 → python3 …/main.py --mode train ← OOMKilled
8. 코드가 SM→GCP키→BQ, MLflow 기록, BQ·pgvector 적재
9. 파드 종료 → exit code로 task 판정, is_delete_operator_pod=True로 삭제
```

**이미지는 껍데기(환경), 코드는 S3에서 붓는 내용물** — 이 분리가 6·7번에서 합쳐진다.

### ②-3 로그는 클러스터에 깔린 수집기가 가져간다 — Loki vs Datadog (2026-10-02 contentemb infer 실패)

파드는 stdout에 쓸 뿐, 로그를 어디로 보낼지 모른다. 각 **노드에 1개씩 뜬 수집기(DaemonSet)** 가 노드 디스크의 컨테이너 로그 파일을 읽어 저장소로 보낸다. 수집 규칙에서 빠진 파드는 파드가 사라지는 순간 로그도 사라진다.

| | Grafana + Loki (사내 운영) | Datadog (외부 SaaS) |
|---|---|---|
| 구성 | 수집 **Alloy** → 저장 **Loki** → 화면 **Grafana** (세 개가 각각 다른 도구) | 수집 agent·저장·화면이 한 서비스 |
| 위치 | `loki` ns (prod), helm `kurly-dsd-ml-helm/apps/{alloy,loki,grafana}` | `datadog` ns agent, 데이터는 `app.datadoghq.com` org **kurly-data** |
| 수집 범위 prod | ns 허용 목록: `kms` + 개인 ns 6개 / 보존 720h | 이미지 허용 목록: kms·bert4rec |
| 수집 범위 dev | 전 파드 | agent 없음 |
| 비용 | 우리 S3·노드 (용량 부담 작음) | 수집·인덱싱 GB당 과금 → 허용 목록으로 좁힌 이유로 **추정** |
| 조회 | `grafana-ml(.dev).data.kurlycorp.kr` Explore(LogQL) / `kubectl -n loki port-forward svc/loki-gateway` | Logs Explorer, 검색어 `kube_namespace:… pod_name:…` |

도입 이력(`kurly-dsd-ml-helm` git): Datadog 2024-09(devtron 레포에서 이관, 그 전부터 사용) → Grafana+Prometheus 2025-01(메트릭) → Loki+Alloy 2026-02-05(dev 먼저). **함께 고른 게 아니라 시기별로 쌓였다.** 둘 다 쓰는 이유는 기록 없음 — 비용·dev 공백 메우기로 추정. kms 로그는 현재 양쪽에 중복 수집.

→ **prod model-hub 배치 파드 로그는 둘 다 안 받는다.** 살아 있을 때 `kubectl logs`가 유일. Airflow task 로그(`[base]` 중계)는 워커 로컬 디스크라 재실행 후 404.
Datadog은 로그 외에 메트릭·APM(요청 추적)까지 한 곳에서 다루는 게 강점. 우리는 prod에서 로그+노드 메트릭만 쓰고 APM은 꺼져 있다(`recsys-api-serving.md` §12).

## ③ 네임스페이스

클러스터를 논리적으로 쪼갠 구획. 권한·리소스가 이 단위로 갈린다.

| 네임스페이스 | 용도 |
|-------------|------|
| `personalized-recommendation` | 추천 서빙 API + contentembv1 KFP 워크로드 |
| `kubeflow` | KFP 컨트롤 플레인 (`ml-pipeline` 서비스) |
| `airflowx`(dev) / `airflow`(prod) | Airflow 자신(스케줄러·워커). **Airflow도 EKS 위 파드다** |
| `airflow-tasks` | **KPO task 파드가 실제로 뜨는 곳.** SA=`eks-platform-for-s3`(S3용 IRSA) |
| `feature-store` | Feature Server |
| `inhye-seok` | 내 Kubeflow 프로필 네임스페이스 (multi-user 모드에서 experiment·run이 여기 귀속) |

### ③-1 서비스 주소 체계 — 내부 DNS vs 인그레스 (2026-09-03 FS dev URL 변경 검토)

`Service`를 만들면 CoreDNS(클러스터 상주 DNS)가 **`{서비스명}.{네임스페이스}`** 이름을 자동 등록한다.
파드의 `/etc/resolv.conf`가 CoreDNS를 가리키므로 파드 안에서는 그 이름으로 바로 HTTP 호출이 된다.
FQDN은 `{svc}.{ns}.svc.cluster.local`이고, 짧은 형태는 `search` 설정이 뒷부분을 붙여 같은 대상을 가리킨다.

| | 내부 DNS | 인그레스 (외부 URL) |
|---|---|---|
| 주소 예 | `http://feature-server.feature-store` | `https://feature-server-dev.dev.data.kurlycorp.kr` |
| 호출자 | 클러스터 안 파드 | 클러스터 밖 (노트북·타팀) |
| 경로 | 파드 → 파드 직행 (TLS 없음) | 사내망 → ALB → 파드 |
| 이름 관리 | CoreDNS 자동 | Route53 + ALB (인프라팀), `Ingress` 오브젝트의 `spec.rules[].host` |

**인그레스 호스트명이 바뀌어도 내부 DNS 호출자는 영향받지 않는다.** 추천 서빙 API는
`core/urls.py:build_kubernetes_service_url()`로 `http://feature-server.feature-store`를 조립해
ALB를 거치지 않는다(`FEATURE_SERVER_URL` env가 있으면 그게 우선 — 런타임 확인 필요).

⑨-1 Aurora 엔드포인트와 같은 발상이다 — 실제 서버가 아니라 **역할을 따라다니는 DNS 별칭**이라
뒤의 파드가 교체돼도 이름은 그대로다.

## ④ 워크로드

| 종류 | 예 |
|------|-----|
| Deployment | 추천 서빙 API (계속 떠 있음, replicas dev 1 / prod 2) |
| Pod (일회성) | Airflow KPO task, KFP 스텝 |
| Argo Workflow | KFP run 하나 = Argo Workflow 객체 하나 |

### ④-3 replicas를 바꾸는 주체는 여럿이다 — KEDA cron (2026-09-23 PR #54)

`replicas`는 Git 값 하나로 고정되지 않는다. **KEDA**(이벤트·시간표 기반 오토스케일러)가 `ScaledObject`의 cron 트리거로 Deployment의 `spec.replicas`를 직접 바꾼다.
dev Triton은 `triton-inference-server-scaler`가 **08~19시만 1대, 야간 0대**(GPU 절감). 0대가 되면 Karpenter가 빈 GPU 노드를 지운다(①-1).
**정의 위치 = 서빙 레포가 아니라 MLOps 레포** `kurly-dsd-mlops-k8s-nodes/keda/overlay/{develop,main}/` (별도 ArgoCD 앱 `keda`, auto-sync).
develop overlay에만 Triton·서빙 API(common·dev·stg·perf) scaler가 있다(2026-02-24 추가). **main overlay에는 둘 다 없다** → prod는 KEDA 미적용(레포 기준, live 미조회).
→ dev·stg·perf 서빙 API도 **19시 이후 0대** — 야간 성능테스트는 파드가 없다.
목적은 커밋·문서에 기록 없음 — 비운영 야간 비용 절감으로 **추정**(GPU뿐 아니라 CPU 서빙도 대상). 업계 일반 패턴(off-hours scale-down). **파드 0대가 돈이 되는 건 Karpenter가 빈 노드를 지우기 때문** — 고정 노드그룹이면 절감 없음. 주말도 꺼지지 않는다(cron `* * *`).
Git(ArgoCD)과 KEDA가 같은 필드를 쥐면 싸운다 → ⑧-6.

### ④-1 파드 재시작과 Ready 판정 (2026-08-26 stg 503 대응)

**파드 = API 프로세스가 도는 실행 단위 한 벌.** 클러스터 하나 안에 dev·stg·perf 파드가 각각 떠 있어 "stg만 죽는" 상황이 성립한다.
재시작(`kubectl rollout restart` 또는 ArgoCD 리소스 트리 > Deployment > Restart)은 기존 파드를 되살리는 게 아니라 **이름이 다른 새 파드를 띄우고 구 파드를 종료**한다 → 이미지·ConfigMap을 다시 읽고 **startup 과정을 새로 탄다.**

→ 그래서 **startup에서만 일어나는 초기화**(예: 서빙 API의 ranker 초기화)는 ConfigMap dynamic reload로 반영되지 않고 재시작이 필요하다.

**Ready 판정은 두 층이다.** 둘을 구분해야 원인을 오진하지 않는다.

| 조건 | 의미 | 실패 시 |
|------|------|---------|
| `ContainersReady` | 컨테이너의 readiness probe 통과 (앱 자체 정상) | 앱 문제 |
| `Ready` | + `readinessGate` 통과 — AWS LB Controller가 파드를 ALB target group에 등록하고 health check 성공 | 앱은 정상인데 트래픽이 안 옴 |

`ContainersReady=True` / `Ready=False (ReadinessGatesNotReady)`이면 **앱은 정상이고 ALB 등록 대기 중**이다. 수 분 이상 걸릴 수 있으므로 시간을 두고 재확인한 뒤 인프라 문의를 판단한다.
Deployment `AVAILABLE 0`, ArgoCD "진행중", Service endpoints 비어 있음은 모두 이 한 가지 상태의 다른 표현이다.

확인 순서: `kubectl get pods`(READY 컬럼) → `.status.conditions`(어느 층에서 막혔나) → `aws elbv2 describe-target-health`(타깃 등록 여부).
※ `targetgroupbindings`·`nodes`는 cluster-scope라 개인 롤로 조회 불가.

### ④-1-1 NotReady = Service 엔드포인트에서 제외 (트래픽이 도달조차 못 한다)

**Service**는 "이 라벨 파드들에 보내라"는 규칙이고, 실제 대상 IP 목록은 **Endpoints** 객체에 있다.
**Ready인 파드만 등재**되므로 NotReady가 되면 IP가 빠지고 **요청이 그 파드에 도달하지 못한다**(500과 다르다 — 아예 안 간다).

```bash
kubectl get endpoints -n personalized-recommendation
# personalized-recommendation-pipeline-perf   10.173.30.233:8000
```

**prod 서빙 readinessProbe 실측** (`overlay/prod/base/deployment.yaml`, 2026-09-22):
`periodSeconds: 15` · `timeoutSeconds: 10` · `failureThreshold: 3` · `successThreshold: 1`
→ **NotReady까지 최대 45초, 복구 최대 15초.** DSD-1770의 1분19초와 정합.

⚠️ **공유 외부 의존을 `/readyz`에 넣으면 그게 죽는 순간 모든 파드가 동시에 빠진다** — 한 대씩 빠지는
게 아니라 엔드포인트 목록이 통째로 비어 cascading failure가 된다. readiness에는 **그 파드 고유의
준비 상태**만 넣는다.

### ④-2 ReplicaSet · revision — 어느 파드가 이번 배포인가 (2026-08-28 rankerv1 아티팩트 사고)

**Deployment → ReplicaSet → Pod** 3단. RS는 **파드 템플릿 한 버전**을 N개로 유지하는 것만 한다.
템플릿이 바뀔 때마다(이미지·env·`rollout restart`의 `restartedAt` 어노테이션) **새 RS 생성 + revision +1**, 옛 RS는 `replicas=0`으로 남아 `rollout undo`의 재료가 된다.
→ **RS 개수 = 거쳐온 버전 수.** 서비스하는 건 최신 1개뿐이고 나머지는 파드 0개라 자원을 안 쓴다(`revisionHistoryLimit` 기본 10, 초과분 자동 삭제). 수동 삭제 불필요.

**파드 이름 가운데 해시 = pod-template-hash = RS 이름 접미사.**
해시가 바뀌면 **새 배포**, 해시는 같고 접미사만 바뀌면 **같은 RS의 대체 파드**(축출·노드 이동).
실측: `...-dev-5c9b464bcf-phw5h`(축출) → `...-dev-5c9b464bcf-sjpqb`(대체) — 같은 해시라 배포가 아님을 즉시 판별.

**롤아웃 완료 판정**: 최신 RS만 `DESIRED>0`. ArgoCD는 리소스 트리에서 **최신 RS 노드에만 Pod가 달려 있으면** 완료.
`Healthy`↔`Progressing`을 오가면 축출→재생성 반복이다.

Evicted 잔해(`ContainerStatusUnknown`)는 자원을 안 쓰지만 GC가 사실상 안 된다 → 원인 조사 후 `kubectl delete pod --field-selector=status.phase=Failed`로 정리.

→ 상세: [mle_20260828_replicaset-revision.md](./mle_20260828_replicaset-revision.md)

## ⑤ 컨테이너

한 파드 안에 여러 컨테이너가 있고 **역할이 다르다.**

| 종류 | 특징 |
|------|------|
| **initContainer** | main보다 **먼저, 정의 순서대로 순차 실행**. 앞이 끝나야 다음이 시작. 준비 작업용 |
| main container | 실제 일 (`python3 kfp/preprocess.py`) |
| sidecar | main과 **동시에** 계속 실행 (예: 서빙 API prod의 `snapshot-sync`) |

**중요**: 모든 initContainer가 끝나야 파드가 Pending → Running으로 넘어간다.
→ KFP UI에서 스텝이 **파란색(Running)이 됐다는 건 initContainer가 전부 성공했다는 뜻**. 진단에 쓸 수 있는 신호다.

## ⑥ 컨테이너에 붙는 것

| 용어 | 뜻 |
|------|-----|
| **`volumes`** | 파드 수준. "이런 저장 공간을 준비한다" (공간을 **만드는** 선언) |
| **`volumeMounts`** | 컨테이너 수준. "그 공간을 내 `/경로`에 붙인다" (공간을 **연결하는** 선언) |
| `emptyDir` | 파드가 살아있는 동안만 존재하는 빈 디스크. 파드가 죽으면 사라짐 |
| ConfigMap 마운트 | 설정 파일을 파일로 주입 (서빙 API의 project yaml이 이 방식) |
| `env` + `secretKeyRef` | 시크릿을 환경변수로 주입 |
| `resources` requests/limits | 요청량/상한. requests가 노드 여유보다 크면 **Unschedulable** |
| `nodeSelector` / affinity / toleration | 어느 노드에 뜰지 제약 |
| `karpenter.sh/do-not-disrupt` | 노드 자동 정리로부터 파드 보호. **장기 실행 작업에 필요** |

**같은 볼륨을 두 컨테이너가 각자 마운트하면 파일로 데이터를 주고받을 수 있다.**
contentembv1이 시크릿 이름을 모르는 컨테이너에 토큰을 넘기는 방식이 정확히 이것. → `mlops_20260821_kfp-github-pat-secret-injection.md`

**⚠️ 마운트는 그 경로의 이미지 내용을 가린다(덮어쓴다).** contentembv1 Dockerfile에서 코드 `COPY`를 제거한 이유가 이것 —
`git-volume`을 `/app`에 마운트하면 이미지의 `/app`이 안 보이므로, COPY해도 무의미하다.

우리 스택의 마운트 패턴 4종 (모두 실측):

| 볼륨 | 종류 | 용도 | 특징 |
|------|------|------|------|
| `aws-env-volume` | emptyDir | SM 시크릿 `.env` | initContainer가 쓰고 다른 컨테이너가 읽음 |
| `git-volume` | emptyDir | clone한 코드 → `/app` | **이미지의 `/app`을 가린다** |
| `projects-config` | ConfigMap | 서빙 API project yaml | watchdog이 변경 감지 → 재시작 없이 반영 |
| `ranker-artifacts` | emptyDir (`readOnly: true`) | S3에서 받은 모델 아티팩트 | 앱은 읽기만 |
| Kubeflow 노트북 Workspace Volume | PVC (영구 디스크) | `/home/jovyan` | **서버가 꺼져도 남음.** 크기는 서버 생성 시 지정 (prod 30GB·dev 2GB 실측, 2026-12-03) |
| Kubeflow 노트북 `/tmp` | 마운트 아님 — 컨테이너 자체 디스크(overlay) | 패키지·캐시 임시 보관 | **컨테이너 재시작·서버 종료 시 지워짐** (메모리 초과 재시작으로 캐시 13GB 소실, 2026-12-03) |
| Kubeflow Data Volume | PVC (추가) | 서버 생성 화면에서 경로 지정해 붙임 | 홈과 별개로 남는 큰 디스크 — 홈이 작은 서버의 대안 |

## ⑦ 오케스트레이터

| | Airflow + KPO | KFP + Argo |
|---|---|---|
| 쓰는 배치 | contentembv2·twotower·collabembv1·rerankerv1·candidate_retrieval (5개) | **contentembv1만** |
| 코드 전달 | S3 sync (aws-cli initContainer) | **런타임 git clone** (GitHub 토큰 필요) |
| 스케줄 | DAG `schedule_interval` (cron) | recurring run (cron, **6-field·UTC**) |
| 실행 단위 | task = Pod | 스텝 = Argo Workflow 노드 |

KFP 백엔드는 **2.16.0 multi_user**인데 파이프라인은 **v1 SDK(`kfp==1.8.22`)** 로 컴파일 → UI 검색 필터가 깨지는 등 스큐가 있다.
multi-user 모드는 run·experiment에 **namespace와 experiment 지정이 필수**다.

### ⑦-1 KFP run 파드의 AWS 신원 = 프로필 네임스페이스의 `default-editor` IRSA (2026-10-29 실측)

multi-user 모드라 run은 `kubeflow`가 아니라 프로필 네임스페이스(`inhye-seok` 등)에서 뜬다. 거기 `default-editor` SA에 dev는 `AmazonEKSDevKubeFlowProfileRole`이 붙어 있고, 이 역할로 SM(`dsd-personalized-recommendation-model-hub`)·dev 코드 S3(`airflow-dags-data-dev/dags/dev/{repo}/src`) 읽기가 된다. `kubeflow` ns의 `pipeline-runner`에는 IRSA가 없어 자격증명 자체가 없다 — 테스트 파드를 거기 띄우면 오진한다.

## ⑧ CI · 배포

| 요소 | 역할 |
|------|------|
| GitHub Actions (self-hosted `kfp-dev`/`kfp-prod` 러너) | 러너가 어느 계정에서 도는지에 따라 ECR·시크릿이 갈린다 |
| ECR | 컨테이너 이미지 저장소 (계정별로 분리) |
| S3 | Airflow DAG·코드 sync, 서빙 project yaml |
| ArgoCD + Image Updater | 매니페스트 기반 배포. 이미지 태그를 감지해 자동 갱신 |
| Kustomize base/overlay | 환경별 차이(replicas·리소스·ENV)를 패치로 관리 |

**트리거 경로(`paths`)가 내 변경을 포함하지 않으면 CI가 아예 돌지 않는다.** "고쳤는데 반영 안 됨"의 주요 원인.

### ⑧-6 ArgoCD는 "Git → 클러스터" 동기화 도구다 — 상태 화면은 부산물 (2026-09-23 PR #54)

- **Sync**: Git 매니페스트를 클러스터에 적용. **auto-sync**(`automated`)는 Git이 바뀌면 자동 적용, **selfHeal**은 클러스터를 누가 바꿔도 Git 값으로 되돌림
- 우리 설정 실물: 서빙 API prod = 수동 Sync / Triton prod = `automated: {}`(auto-sync만) / Triton dev = `automated.selfHeal: true`
- **`ignoreDifferences`**: 이 필드는 비교하지 마라. KEDA가 쥔 `/spec/replicas`에 건다. `RespectIgnoreDifferences=true`를 같이 켜야 일반 Sync 때도 덮어쓰지 않는다
- **층이 셋이다**: ApplicationSet(CI가 `kubectl apply` — Sync 무관, 즉시) → Application spec(ApplicationSet 컨트롤러가 즉시 갱신 — Sync 무관) → 실제 리소스(여기서만 Sync 정책이 적용). `ignoreDifferences` 같은 ArgoCD 설정 변경은 둘째 층이라 Sync 버튼 없이 반영된다
- 레포 템플릿은 서빙 prod도 `automated: {}`인데 실제는 수동 — `ignoreApplicationDifferences: .spec.syncPolicy`가 UI에서 끈 값을 보존하는 것으로 **추정**(live 미조회)
- **ArgoCD는 앱 단위로 '내 매니페스트 vs live'를 필드 비교만 한다** — 다른 앱(`keda`)의 ScaledObject가 내 Deployment를 바꾼다는 의미 관계는 모른다. 같은 필드에 Git 정답이 둘(차트 `replicas: 1` / KEDA cron)이고, 두 앱 모두 자기 기준으론 Synced
- 사고: 2026-09-21 브랜치 전환 때 dev Triton에서 이 설정이 빠짐 → selfHeal↔KEDA 30초 루프, GPU 노드 1분마다 생성(PR #54로 복원)

### ⑧-3 워크로드는 "이미지 + ConfigMap" 두 조각이고, 갱신 워크플로가 다르다

한 파드가 도는 데 필요한 것이 **코드(이미지)** 와 **설정(ConfigMap)** 로 나뉘어 있고,
둘을 올리는 워크플로의 `paths` 트리거가 서로 다르면 **반쪽만 갱신되어 조합이 깨진다.**

추천 서빙 API 실물:

| 조각 | 갱신 워크플로 | 트리거 |
|---|---|---|
| 이미지 | `build-fastapi-image.yaml` | `fastapi/src/**`, **브랜치 무관**. `:{해시8자}` + **`:latest`** 로 push |
| ConfigMap (project yaml) | `upload-project-config.yaml` | `projects/**.yaml` 만. 비-main 브랜치는 prod 제외 처리 |

반영은 **즉시·자동**이다. `deployment_patch`에 `:latest`가 적혀 있지만 **실효가 없다** —
ArgoCD가 `.argocd-source-*.yaml`의 kustomize `images` 항목으로 덮어쓰기 때문이다.

```
push (fastapi/src/**) → 이미지 :{커밋해시8자} → dev ECR
  → ArgoCD Image Updater (update-strategy: latest, 태그 정규식 [a-z0-9]{8} = 브랜치 무관)
  → dev 브랜치 .argocd-source-*.yaml 에 자동 커밋 write-back
  → syncPolicy: automated → 롤아웃
```

ConfigMap은 그대로 남아 **설정이 요구하는 기능이 코드에 없는 상태**가 된다
(`Unsupported reranker_type` / `Unsupported ranker_type`). 파드 재시작을 기다리는 "지뢰"가 아니라
**push 후 수 분 내 사고**다. 브랜치 계보가 갈린 레포(main 트랙 / dev 트랙)에서 특히 위험.

**`paths`에는 제외 규칙(`!`)도 쓸 수 있어, 같은 디렉토리 안에서도 반영 경로가 갈린다.**
서빙 레포는 `rerankers/modules/**`·`app/projects/**`를 이미지 빌드에서 제외하고
전용 워크플로가 **ConfigMap으로 핫 배포**한다 — 그쪽 파일은 고쳐도 이미지가 새로 안 만들어진다.

→ 회피: push 전 검증은 **로컬 `docker buildx`** 로 한다. CI 사실 하나만 확인해야 하면
`fastapi/src/`를 건드리지 않는 **일회용 브랜치**(워크플로 파일만 추가)로 확인하고 지운다.
**브랜치 이름은 아무 역할도 하지 않는다** — 워크플로에 `branches:` 필터가 없고 `paths`만 본다.

### ⑧-5 조각은 셋이다 — 세 번째(매니페스트)만 브랜치에 묶여 있다 (2026-09-11)

⑧-3이 "이미지 + ConfigMap" 둘로 봤는데 **매니페스트(k8s 오버레이)가 세 번째 조각**이고,
반영 경로가 셋 다 다르다. 이게 헷갈리면 "push했는데 왜 안 바뀌지"가 반복된다.

| 조각 | 반영 경로 | feature 브랜치로 되나 |
|---|---|---|
| 코드 (이미지) | 빌드 → ECR → Image Updater `update-strategy: latest` | **된다** (브랜치 무관, 최신 빌드가 이김) |
| project yaml (ConfigMap) | `upload-project-config` → S3 → ConfigMap | **된다** (비-main이면 dev·stg·perf) |
| **k8s 오버레이** (`deployment_patch.yaml` 등) | **ArgoCD가 git에서 직접 읽음** | **안 된다** |

오버레이가 안 되는 이유는 ApplicationSet이 revision을 고정하기 때문이다.

```yaml
elements: [{name: perf, path: serving/overlay/perf, branch: dev}]
template.source.targetRevision: "{{branch}}"   # = dev 고정 (prod는 main)
```

**그런데 이미지 태그 반영도 결국 dev 브랜치를 거친다** — Image Updater가 `write-back-method: git`으로
`.argocd-source-*.yaml`에 태그를 **자동 커밋**한다(작성자 `argocd-image-updater`). 그래서
사람이 dev에 머지하지 않아도 파드가 재시작된다. 자동으로 써지는 건 **이미지 태그 한 줄뿐**이고,
`env`·`replicas`·`probe`·볼륨은 사람이 해당 트랙 브랜치에 머지해야 한다.

→ dev에 머지할 때는 **항상 `git pull` 먼저** — 봇 커밋이 계속 쌓여 ff-only가 실패한다.

(사례) 2026-09-11 perf 계측용 `LOG_LEVEL=DEBUG`를 PR 브랜치에만 넣어 미반영. 이미지(계측 코드)는
반영됐는데 환경변수가 없어 DEBUG가 안 켜졌다. dev 브랜치에 머지해서 해소.

### ⑧-1 `runs-on` 라벨 — 공용어와 우리 작명이 섞여 있다

`runs-on`에 배열을 주면 **나열한 라벨을 전부 가진 러너**에만 배정된다(AND 매칭).

| 종류 | 예 | 정하는 주체 |
|---|---|---|
| GitHub 예약어(공용) | `ubuntu-latest` | GitHub. 이름이 곧 **환경 스펙**(도구 목록 공개) |
| 예약어지만 러너는 우리 것 | `self-hosted` | 러너 등록 시 자동 부여. "GitHub-hosted가 아니다"만 뜻해 **변별력 없음** |
| 우리 작명 | `kfp-dev`·`kfp-prod`·`eks-etc-runner`·`infra-runner` | 컬리. **고유명일 뿐 스펙을 뜻하지 않는다** |

→ 러너에 뭐가 설치돼 있는지는 이름으로 알 수 없다. 스펙 표는 위키 참조:
`kfp-dev` 2코어/4Gi·dind·python ○ / `eks-etc-runner` 0.25코어/0.5Gi·dind ×·**python ×**

**표기법이 러너마다 다르다** — kfp는 `["self-hosted","kfp-dev"]` 배열, `eks-etc-runner`는 **단독**.
후자는 등록에 `self-hosted` 라벨이 없어 배열로 쓰면 AND 조건을 만족할 러너가 없어 **영원히 큐잉**된다.

라벨은 ARC(Actions Runner Controller) RunnerScaleSet 설치 설정에서 정해진다.
(2026-08-25 GitHub IP ACL 대응으로 `ubuntu-latest` 전면 폐기 — 9/1부터 GitHub-hosted 차단)

### ⑧-2 러너의 실체 — 셋 다 쿠버네티스 파드다

"목적지"(위키 판정표 컬럼) = **이 잡을 어느 러너에게 보낼 것인가**. 그 결정이 곧 `runs-on` 값이다.

| 라벨 | 사는 곳 | 소유 | 내 권한 |
|---|---|---|---|
| `kfp-dev` | 우리 dev EKS `eks-dev-mlops-platform`, ns `actions-runner-system` | DSD | ✅ kubectl 실측 가능 |
| `kfp-prod` | 우리 prod EKS `eks-dp-mlops-platform` | DSD | `saml2aws login --idp-account prod` 후 동일 |
| `eks-etc-runner` | **다른 클러스터·다른 AWS 계정** | 인프라엔지니어링 | ❌ 우리 kubectl에 안 보임 |

**kfp-dev 실측 (2026-08-25)** — ARC는 summerwind 계열(`actions.summerwind.dev/v1alpha1`), RunnerDeployment CRD 조회는 Forbidden이나 파드 env는 읽힌다.

```
파드  kubeflow-pipeline-runner-pgdw9-*  4개 상시
      └ runner  : ECR actions-runner-controller:latest
      └ docker  : ECR docker/dind:24.0.5      ← dind는 사이드카(DOCKERD_IN_RUNNER=false)
RUNNER_LABELS = data-service-runner,kfp-dev    ← self-hosted는 GitHub이 자동 부여라 여기 없음
RUNNER_ORG    = thefarmersfront (RUNNER_REPO 공백)  ← org 레벨 등록, 전 레포 공유
RUNNER_EPHEMERAL = true
resources     requests cpu1/mem2Gi · limits cpu2/mem4Gi   ← 위키 "2코어/4Gi"는 limit 기준
```

**확인 방법 (쉬운 순)**
1. `gh api repos/{r}/actions/jobs/{id} --jq '{runner_name, labels}'` — 권한 불필요. **의도한 러너에 실제로 갔는지 닫는 유일한 방법**
2. `KUBECONFIG=~/.kube/config-dev kubectl get pods -n actions-runner-system` → 파드 env의 `RUNNER_*`
3. GitHub 웹 org Settings → Actions → Runners (org admin 필요, 내 토큰은 403)

**라벨이 안 맞으면 에러가 아니라 무한 큐잉이다** — `runs-on` 수정만으로 검증이 닫히지 않는 이유.

### ⑧-4 Nexus — 사내 패키지 저장소 (pip이 보는 두 번째 PyPI)

Sonatype Nexus. **공개 PyPI 프록시 + 사내 전용 패키지 호스팅**을 하나의 URL(`pypi-group`)로 묶은 group repo.
이미지 빌드 시 `pip`이 여기서 `rankerv1-sdk`·`rerankerv1-sdk` 같은 **공개 PyPI에 없는 사내 패키지**를 받는다.

| | dev | prod |
|---|---|---|
| 호스트 | `nexus3.dev.data.kurlycorp.kr` | `nexus3.data.kurlycorp.kr` |
| 분기 기준 | 그 외 브랜치 | `github.ref_name == 'main'` |

- 자격증명: SM `dsd-mlops-nexus-readonly`(설치) / `dsd-mlops-nexus-admin`(SDK publish). **prod readonly는 2026-09-08 11:32 생성**
- 주입 경로: GHA가 SM에서 꺼내 `/tmp/nexus_cred` → `docker buildx --secret` → Dockerfile이 `--mount=type=secret`로 읽어 `pip.conf`의 `extra-index-url` 생성 → 빌드 후 삭제 (이미지 레이어에 자격이 남지 않는다)
- 값 형식이 `{"username","password"}`가 아니면 `jq`가 `null:null`을 만들어 **인증 오류가 아니라 알 수 없는 빌드 실패**로 나타난다

### ⑧-7 GitHub App — 사람 대신 "조직 소유 봇"이 레포에 접근하는 방식 (2026-10-29 DSD-1397)

PAT는 **사람 계정에 묶인** 토큰이라 퇴사·전배·만료·폐기 때 그 토큰을 쓰던 배치가 같이 죽는다(contentembv1 6주 정지, 2026-08). App은 조직이 만든 봇 계정 — 조직에 **설치**하며 접근 레포를 고르고(설치 범위), 개인키(SM `dsd/argocd/github-app-private-key`)로 **1시간짜리 설치 토큰**을 그때그때 발급받아 쓴다. ArgoCD는 8/11 전환 완료. 배치에서 쓰려면 실행마다 발급 단계가 필요해 git clone 구조를 유지하는 비용이 커진다 → 코드를 S3에서 받는 구조(②-1 KPO)면 GitHub 자격증명 자체가 불필요.

## ⑨ 데이터 · 모델 저장소

| 저장소 | 용도 |
|--------|------|
| BigQuery | 원천·집계·임베딩 히스토리 (`recommendation_model_hub`, `feature_store`) |
| **pgvector** (PostgreSQL 확장) | 임베딩 ANN 검색. `ivfflat` 인덱스, `probes`가 탐색 범위 결정. 우리 클러스터는 **Aurora PostgreSQL** → 아래 ⑨-1 |
| MLflow | 모델 레지스트리. **`Production` 스테이지** 모델만 인퍼런스에 쓰인다 |
| Redis | Feature Store 온라인 서빙. **ElastiCache(Cluster mode, TLS)** — 키 구조는 아래 ⑨-2 |
| AWS Secrets Manager | 자격증명. `DescribeSecret`만 있어도 **언제 바뀌었는지**는 알 수 있다· **값 비교는 불가**(비밀번호 재사용 여부 등은 못 가린다) |

### ⑨-0 층 구분 — `dsd-pgvec`의 무엇이 pgvector인가 (2026-09-23)

클러스터 이름이 `dsd-pgvec`이라 전부 pgvector 특성처럼 보이지만, **세 층이다.**

```
pgvector           ← PG 확장 하나. 벡터 타입 + ivfflat/hnsw 인덱스뿐
PostgreSQL         ← 엔진. 복제(replication) 기능이 여기
Aurora PostgreSQL  ← AWS 관리형. writer/reader 역할 · 엔드포인트 3종 · 자동 failover 전부 이 층
```

| 주제 | 층 |
|------|----|
| 엔드포인트 3종 · failover · `IsClusterWriter` · `PromotionTier` | **Aurora** |
| 커넥션 풀(`min_size`/`max_size`) · `statement_timeout` · `work_mem` | **PG + asyncpg(클라이언트)** |
| `ivfflat.probes` · `lists` · 인덱스 빌드 메모리 | **pgvector** |

- 엔드포인트로 역할을 가리키는 건 **관리형 DB의 편의 기능**이다. EC2에 PG를 직접 깔면 그런 게 없어
  앱이나 pgbouncer·HAProxy가 직접 "지금 writer가 누구인지"를 추적해야 한다
- **역할 교체(failover)는 복제를 쓰는 모든 DB의 일반 개념**이다. 새 기계를 만드는 게 아니라
  **원래 있던 기계의 역할만** 바뀐다. Aurora는 스토리지 공유라 데이터 복사 없이 보통 30초 내

### ⑨-1 Aurora PostgreSQL — writer / reader / endpoint

Aurora는 일반 PG와 달리 **인스턴스와 스토리지가 분리**돼 있다. 클러스터 전체가 **공유 볼륨 1개**를 보고, 그 볼륨에 **쓸 수 있는 인스턴스는 정확히 1대**(writer)뿐이다.

- "인스턴스마다 read/write 속성을 설정한다"가 아니다 — **역할이 클러스터 멤버십에 있다**(`IsClusterWriter`)
- reader는 데이터가 없는 게 아니라 **같은 볼륨을 읽기만** 한다. 쓰기를 보내면 `cannot execute INSERT in a read-only transaction`
- reader를 writer로 쓰려면 **failover(역할 승격)** — 새 인스턴스 생성이 아니라 역할 교체. 대신 옛 writer가 reader로 내려간다
- `PromotionTier`가 같으면 **더 큰 인스턴스**가 승격된다 → 큰 reader + 작은 writer 구성은 장애 시 뒤집힌다

**엔드포인트 3종** — 앞의 둘은 실제 서버 주소가 아니라 *역할을 따라다니는 DNS 별칭*이다.

| 호스트 패턴 | 종류 | failover 시 |
|---|---|---|
| `{cluster}.`**`cluster-`**`{id}...` | writer(= cluster) | ✅ 새 writer로 자동 추종 |
| `{cluster}.`**`cluster-ro-`**`{id}...` | reader | reader 라운드로빈 |
| `{cluster}-`**`instance-N`**`.{id}...` | instance 고정 | ❌ 강등돼도 계속 그 인스턴스 |

**DSN에 instance endpoint를 박으면 Multi-AZ HA가 쓰기 경로엔 무효다.** 우리 prod `dsd-pgvec`의 SM `pg_write_dsn`이 이 상태(2026-08-21 확인).

prod `dsd-pgvec` 실측(2026-09-07): instance-1·2 모두 `db.r6g.xlarge`(32GiB), **writer = instance-2**, `PromotionTier` 양쪽 1(동일) → failover 시 역할 교체. cluster 엔드포인트는 `dsd-pgvec.cluster-chxoc1deoafx...`. `pg_write_dsn`이 instance-1을 가리키면 즉시 쓰기 실패 — ❓ 값 미확인(`GetSecretValue` 권한 없음).
`maintenance_work_mem`은 `default.aurora-postgresql17`(engine-default, **수정 불가**)의 `GREATEST({DBInstanceClassMemory/63963136*1024},65536)` → dev 8GiB=125MB(실측) / prod 32GiB≈499MB(추정). 커스텀 파라미터 그룹이 없으므로 **세션 단위 `SET`이 유일한 상향 경로**다.

PG 접속이 `timed out`으로 실패하면 DB가 아니라 **네트워크 경계(①-2)** 문제다.

**인덱스 빌드는 DB 서버 메모리로 수행된다** — 클라이언트(KPO pod) 메모리와 무관. pod를 키워도 무효.

```
ivfflat 요구  ≈ (50 × lists) × lists × 4B          # 행수 무관, lists가 지배
Aurora 공급   = maintenance_work_mem ≈ 인스턴스 메모리 / 64   (4GB→67MB, 32GB→537MB)
```

→ `references/aurora-writer-reader-check.md`(진단 명령), 메모리 `reference_aurora_maintenance_work_mem`(환산표)

~~우리 prod 실측: instance-1 db.t4g.medium 4GB **writer** / instance-2 db.r6g.xlarge 32GB reader (**역전 구성**)~~
→ **2026-09-22 재실측으로 무효**: instance-1·2 **둘 다 db.r6g.xlarge**, **writer = instance-2** / reader = instance-1, `PromotionTier` 양쪽 1.

**이 두 기록이 이번 사고(2026-09-22, DSD-1781)의 타임라인을 설명한다:**

```
① 과거   instance-1(4GB)=writer, instance-2(32GB)=reader
         → SM pg_ro_dsn 에 instance-2(당시 reader)를 instance endpoint 로 박음. 당시엔 맞는 설정
② 이후   instance-1 을 t4g.medium → r6g.xlarge 로 상향 (재부팅 수반, writer 변경은 보통 failover)
③ 결과   PromotionTier 동일 → 더 큰 instance-2 가 writer 로 승격
         → pg_ro_dsn 이 가리키던 기계가 writer 가 됨. 이름만 "ro", 실제는 writer
```

②③은 **추정**(상향 이력·failover 이벤트 미확인)이나, tier 동일 시 큰 쪽이 승격하는 규칙상 관측과 일치한다.
확인: `aws rds describe-events --source-identifier dsd-pgvec --source-type db-cluster --duration 20160`(14일 한도).

**실측 결과(2026-09-22)**: 서빙 API 파드 3대가 writer(`10.176.244.78:5432`)에 **211개 ESTABLISHED**, reader에는 **0개**.
파드의 `/proc/net/tcp`에서 원격 IP를 세면 DSN 값을 못 읽어도 접속 대상을 특정할 수 있다 —
`cluster`/`cluster-ro` 엔드포인트를 `dig`로 풀면 각각 어느 instance IP인지 나온다.
조치: `pg_ro_dsn` → **cluster-ro endpoint**로 교체(2026-09-22 19:02). **반영은 파드 재시작 필요**(startup 1회 읽기).

환경 간 클러스터 이름이 다르다 — prod `dsd-pgvec` / dev `dsd-pgvector`. **이름이 없다고 DB가 없는 게 아니다.**

---

### ⑨-1-1 CloudWatch — AWS 자원 지표 수집소. **1분 평균이라 짧은 버스트가 묻힌다** (2026-10-13)

RDS·EKS 노드 등이 자동 송출. Aurora에서 보는 것은 `CPUUtilization` · `BufferCacheHitRatio` · `ReadIOPS`.

⚠️ **인스턴스 평균 지표로 개별 쿼리를 판정하면 안 된다.** 1.5초짜리 디스크 읽기는 1분 평균에서 거의 0이 되고,
적중률은 분모를 캐시 히트가 지배해 100%로 보인다. 실제로 이 때문에 "DB는 일을 안 했다"고 오판했다(DSD-1841).
개별 쿼리는 `pg_stat_activity`(대기 이벤트) · `EXPLAIN (ANALYZE, BUFFERS)`(hit/read) · `pg_buffercache`(상주율)로 본다.

관측 층 구분: CloudWatch=AWS 인프라 / Datadog=앱(prod) / Loki=앱 로그(dev·stg·perf) / pg_* = DB 내부.

**pg_* 도구는 pgvector와 무관하다.** `pg_stat_activity`·`pg_stat_user_tables`·`pg_statio_user_tables`는 PostgreSQL **내장 뷰**(설치 불필요),
`pg_buffercache`·`pg_prewarm`은 **표준 contrib 확장**으로 `vector`(=pgvector)와 나란히 놓인 형제다. 대시보드가 아니라 전부 그냥 SQL이며,
DB가 VPC 안이라 `kubectl exec`로 서빙 파드를 경유해 접속한다(파드가 DSN·권한 보유).

⚠️ **`pg_stat_activity`·`pg_buffercache`는 조회 순간의 스냅샷이라 과거를 못 본다.** 1.5초짜리 실패를 잡으려면
그 1.5초 안에 떠 있어야 한다 → 20ms 간격 샘플러를 파드에 띄워놓고 부하를 거는 방식이 필요했다.
**`pg_buffercache`·`pg_prewarm`은 dev에만 설치돼 있고 prod는 미설치** — prod 버퍼 상주 현황을 볼 수단이 없다.

### ⑨-1-2 reader는 swap을 늦게 본다 — prewarm은 "이름"이 아니라 "실체(OID)"를 데운다 (2026-10-14 PR #152 리뷰)

`persist_dsd`는 `_new` 테이블 적재 후 **이름만 rename**(swap)한다 → 이름은 같아도 실체(OID)가 바뀐다. reader는 writer의 swap을 replica lag(Aurora 보통 <100ms, AWS 문서 기준)만큼 늦게 본다.
swap **직후 즉시** reader에서 `pg_prewarm('이름')`을 하면 옛 OID를 데우고, 반영 뒤 새 테이블은 콜드로 남는다(성공 로그만 남고 효과 0).
twotower는 item swap → user 적재(~35분) → prewarm 순서라 해당 없음. **적재 순서가 바뀌면 재검토**(대응: reader·writer OID 일치 확인 후 prewarm).
❓ 미확인: `dsd-pgvec` 실제 replica lag 값 (CloudWatch `AuroraReplicaLag`로 확인 가능)
prewarm 대상은 이름이 아니라 **`pg_index.indrelid`(소속 테이블 OID)로 인덱스를 찾는다** — swap이 테이블 이름만 바꿔 인덱스명에 `_new_idx_{적재시각}`이 남고 매일 달라진다(dev 실물 `..._new_idx_20260916055526` 102MB). 이름 하드코딩 시 ivfflat을 조용히 누락.
인덱스는 테이블과 **별개 페이지**라 따로 올린다. twotower item은 2개 — `_pkey`(B-tree, id→행 위치, 4.3MB) / ivfflat(102MB ≈ 테이블 109MB): 중심점 목록(lists=193) + 그룹별 (**벡터 사본**, 행 위치) 목록. 검색 = 중심점 비교→`probes` 11개 그룹→그 안 벡터로 거리 계산→행 조회. ❓ 미확인: ivfflat 항목이 벡터 원본을 담는지 pgvector 소스로 확인 안 함(크기 비율로 추정)

### ⑨-2 Feast Redis 키 구조와 `entity_key_serialization_version`

Feast 온라인 스토어에서 **한 유저 = 해시 1개**다. 피처뷰마다 키가 따로 생기지 않는다.

```
키(해시)   = f(feast project, entity key)      ← 피처뷰 이름이 들어가지 않는다
해시 필드  = mmh3("{피처뷰}:{피처}")            ← 여기서만 피처뷰가 구분된다
           + "_ts:{피처뷰}"                    ← 피처뷰별 마지막 이벤트 시각
```

- **`entity_key_serialization_version`**: 위 *키* 를 만들 때 `cust_no`를 바이트로 바꾸는 규칙의 버전. 피처가 아니고 registry에도 없다 — 프로세스마다 자기 `feature_store.yaml`(RepoConfig)에서 읽는다. v2↔v3는 바이트가 다르고 **폴백이 없어**, 버전이 다르면 같은 유저인데 다른 해시를 본다
- **`_ts:{피처뷰}` 가드**: 들어오는 `event_ts` ≤ 저장된 값이면 쓰기를 **조용히 건너뛴다**. 배치 materialize와 실시간 push가 같은 피처뷰에 쓸 때 이 비교가 승패를 정한다
- **TTL**은 쓰기 때마다 갱신된다 → 같은 키에 두 주체가 쓰면 **마지막 writer의 TTL**이 남는다

(2026-08-27 실측) recsys-platform은 **3**, kurly-dsd-feature-store(Feature Server·realtime-consumer)는 **2**.

### ⑨-3 Kafka consumer와 `rt:{cust_no}` — RT 피처의 입구 (2026-11-10 RT 통합 계획 검토)

- **Kafka** = 앱 이벤트가 쌓이는 메시지 줄(토픽). **consumer** = 그 줄을 계속 읽어 처리하는 상주 프로그램. 우리 실물은 `kurly-dsd-feature-store/realtime-consumer/` (파드 2종: `filter-stream` 1차 필터 → `realtime-consumer` 시퀀스 계산·쓰기). 읽은 위치(offset)를 커밋해 재시작 시 이어 읽음(at-least-once → 중복 가능)
- **`rt:{cust_no}`** 는 Redis 문법이 아니라 **키 이름 규칙**: `rt:` 접두사 + 고객번호 (예: `rt:12345678`). `:`는 네임스페이스 관례일 뿐 Redis가 해석하지 않는다. 자료형은 **Hash**(키 하나 아래 필드→값 묶음, `HSET`/`HGETALL`)
- ⑨-2의 Feast 해시와 **같은 Redis, 다른 키**다. Feast 키는 직렬화된 바이트라 사람이 못 읽고, `rt:` 키는 사람이 읽는 문자열 → Feature Server가 Feast를 거치지 않고 직접 조회

## ❓ 미확인 (다음 학습·확인 후보)
- ❓ prod KFP 프로필 역할(`default-editor`)이 `airflow-mlops-dags/dags/prod/{repo}/src`를 읽을 수 있는지 — dev는 통과(2026-10-29), prod 역할명·네임스페이스 미확인

- ❓ `personalized-recommendation-retriever` GetSecretValue가 내 계정에서 거부된 이유 — secret 리소스 정책인지, SSO 역할 정책의 이름 패턴(`dsd-*`)인지 (2026-10-21 dev 거부, MLOps 문의)

- ❓ prod Datadog·Loki를 모두 허용 목록으로 좁힌 이유(비용 추정, 기록 없음) / Airflow task 로그 원격 보관 여부 — 인프라 문의 중 (2026-10-02)

| 항목 | 확인 방법 |
|------|----------|
| 서빙 API 노드의 실제 CPU·메모리 사용률 (c 계열이 맞는 선택인지) | `kubectl top nodes` / `top pods` — 스펙만 보고 판단 중(①-3) |
| pgvector `item_embeddings_contentembv1`의 ivfflat 인덱스 존재·`lists` 값 | MLE/DBA 문의 (`probes` 적정치 산정에 필요). 참고: twotower=2408·collab=1500(기본값)은 확인됨 |
| 서빙 API(`kurly-dsd-personalized-recommendation-model`)의 읽기 DSN이 cluster-ro / instance 중 무엇인지 | 레포 config·SM 확인 |
| KFP `personalized-recommendation` 네임스페이스 권한 (내 계정 접근 불가) | 플랫폼팀 권한 요청 |
| IRSA 역할과 네임스페이스 매핑 | ServiceAccount annotation 확인 |
| SM `dsd_github_personal_access_token`의 토큰 종류 (Classic/Fine-grained) | `GetSecretValue` 권한 없음 → GitHub PAT 목록에서 확인 |
| 종료된 Karpenter 노드가 어느 서브넷에 떴는지 | terminated 인스턴스는 `SubnetId` null, CloudTrail `LookupEvents` 권한 없음 → MLE 문의 |
| `commerce-displayvector` RDS(`172.31.140.31`)의 SG 인바운드 허용 대역 | 타 계정(`804823275049`) 소유 → 우리 조회 불가. MLE/플랫폼팀 문의 |
| prod EKS 노드·NodePool 조회 권한 (cluster scope Forbidden) | 플랫폼팀 권한 요청 |
| Karpenter 노드풀 정책 (consolidation·`expireAfter`·**drift**) | 장기 실행 파드 축출 위험 판단에 필요. drift 축은 2026-09-18 DSD-1770으로 드러남(②-2) — Triton NodePool AMI 고정 PR 진행 중, 타 NodePool 정책은 미확인 |
| Helm 차트를 이 레포에서도 ECR OCI로 쓰는지 (팀 표준엔 있음) | 매니페스트·차트 참조 확인 |
| MLflow(`mlflow.data.kurlycorp.kr`) 호스팅 위치·백엔드 DB·아티팩트 스토어 | 매니페스트·설정 확인 |
| 모니터링·알람이 CloudWatch인지 Prometheus/Alertmanager인지 (`KubePodNotReady` 출처) | 알람 정의 확인 |
| `kfp-dev`/`kfp-prod` RunnerScaleSet 정의 위치 (인프라 러너는 `kurly-pulumi/github-runner/Pulumi.infra.yaml`, kfp는 별도라 그 파일에 없음) | 우리 EKS의 ARC 설치 매니페스트 확인 / MLE 문의 |
| `kfp-dev` 러너의 두 번째 라벨 `data-service-runner`의 용도 (이 라벨로도 잡 배정 가능) | MLE 문의 / 이 라벨을 쓰는 워크플로 검색 |
| `kfp-prod` 러너 실물 스펙 (라벨·리소스·ephemeral) | `saml2aws login --idp-account prod` 후 `⑧-2` 방법 2 |
| self-hosted 러너의 외부 도메인 egress 허용 범위 (`download.pytorch.org` 등) | `fastapi/src/`를 건드리지 않는 일회용 브랜치에서 `curl -I` 실행 |
| `eks-etc-runner` 실물 (다른 계정·클러스터라 조회 불가, 스펙은 위키 Pulumi 선언 인용값) | 인프라엔지니어링 문의 |
| Feast Redis 키의 v2/v3 불일치가 실제 read miss로 나타나는지 (배치 피처가 지금 서빙에 실리는가) | dev Redis에서 한 `cust_no`를 v2·v3 두 인코딩으로 조회 |
| prod `dsd-mlops-nexus-readonly` 값 형식(`username`/`password`)과 prod Nexus에서의 유효성 | `get-secret-value`로 키 이름만 확인 → 최종 판정은 main 머지 후 실제 빌드 |
| `kfp-prod` 러너 role이 `dsd-mlops-nexus-readonly`를 `GetSecretValue` 할 수 있는지 | 러너 IRSA 정책 조회 불가 → 첫 main 빌드 로그로 확인 |
| `personalized-recommendation-retriever`의 `pg_write_dsn` 호스트 (cluster인지 instance endpoint인지) | 이 시크릿만 `GetSecretValue` AccessDenied → 인프라 문의 |
| dev `feature-store` ns의 Service 실물명 (`feature-server` vs `feature-server-dev` — 인그레스 backend와 FS 레포 스크립트가 불일치) | `kubectl get svc -n feature-store`. 추천 API 기본값이 `feature-server`라 dev 이름 풀이 실패 가능성 |
