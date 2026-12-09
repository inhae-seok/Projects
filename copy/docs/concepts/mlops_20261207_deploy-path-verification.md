# 배포 경로와 반영 확인 — "고쳤는데 반영이 안 될 때"

> 정리일: 2026-12-07
> 원재료: [GitHub Actions 러너·matrix·fail-fast](../../mentor-notes/mlops_20261118_github-actions-runner-matrix.md) · [KFP GitHub PAT·시크릿 주입](../../mentor-notes/mlops_20260821_kfp-github-pat-secret-injection.md) · [ReplicaSet과 Deployment revision](../../mentor-notes/mle_20260828_replicaset-revision.md)

## 한 줄 요약

변경이 실제 실행되는 산출물에 닿는 경로는 **CI(누가·어디서 빌드하나) → 산출물이 값을 확정하는 시점(컴파일 vs 런타임) → 런타임 교체(어느 파드가 새 버전인가)** 세 구간이고, 반영이 안 되면 이 중 어디서 끊겼는지 차례로 짚는다.

## 개념

### 0. 체크 습관 — 세 질문

무언가를 고쳤으면:
1. 산출물(이미지·파이프라인 YAML·DAG)은 **언제** 만들어지는가
2. 그 시점에 내가 바꾼 값이 **확정**되는가(값으로 박히나, 참조로 남나)
3. 그 산출물을 다시 만드는 **트리거**가 내 변경을 포함하는가

| 반영 안 된 것 | 원인 유형 |
|---|---|
| 시크릿 갱신 → 파이프라인 | 값이 컴파일 시점에 산출물로 고정 |
| 코드 변경 → 파이프라인 | CI 트리거 `paths`에 그 디렉토리 누락 |
| CI 워크플로 수정 → CI | 트리거 경로에 워크플로 파일 자신 누락. reusable workflow는 **호출자와 같은 커밋**에서 해석되므로 `rerun`으로 우회 불가, 새 커밋 필요 |

### 1. CI 구간 — GitHub Actions의 러너·라벨·matrix

**지도**: `runs-on`·`strategy`·`matrix`·`needs`·`if`는 전부 GitHub Actions 워크플로 문법이다. git(기록)·Docker(포장)·아티팩트 저장소(보관)·K8s(실행)와 칸이 다르다.

**러너** = 잡을 실제로 실행하는 머신. 러너가 라벨을 내걸고 GitHub에 작업을 요청하면 `runs-on` 라벨이 맞는 러너가 잡을 가져간다.

| 종류 | 특징 |
|---|---|
| GitHub-hosted | GitHub가 빌려주는 일회용 머신. 사내 네트워크 정책(IP ACL)에 막힐 수 있다 |
| Self-hosted | 자체 인프라에 띄운 러너(예: K8s 안의 ARC 파드) |

- `runs-on: [a, b]`는 **AND** — 모든 라벨을 가진 러너에만 배정
- `self-hosted` 라벨은 보통 등록 시 자동 부여되지만, **그 라벨 없이 등록된 러너를 배열로 지정하면 조건을 만족하는 러너가 없어 에러 없이 무한 대기**한다 → 단독 표기
- **러너 선택 = 자격증명 선택**: 러너 안의 `aws ...` 호출은 계정 지정이 없으면 **러너가 속한 계정**의 자원을 읽는다. "어느 환경에 배포하나"가 러너 선택으로 정해진다

**matrix와 fail-fast**

| `fail-fast` | 동작 |
|---|---|
| `true`(기본) | matrix 잡 하나가 실패하면 나머지 진행·대기 잡을 **취소** |
| `false` | 각 잡이 독립적으로 끝까지. 워크플로 전체는 여전히 실패 표시 |

업로드·배포처럼 **중간 취소가 반쯤 된 외부 상태**를 남기는 독립 잡이면 `false`. 예: 한 잡이 패키지 일부만 올린 채 취소 → 재시도 시 사전 검사에 걸려 버전 번호를 버려야 한다. 테스트 matrix처럼 하나만 실패해도 결론이 나면 기본값이 시간을 아낀다.

### 2. 값 확정 시점 — 컴파일 시점 주입 vs 런타임 조회

**코드 전달 방식에 따라 필요한 자격증명이 달라진다.**

| 코드 전달 | 필요 자격증명 | 비고 |
|---|---|---|
| 이미지에 `COPY` | 없음 | 코드 변경 시 재빌드 |
| init container로 오브젝트 스토리지 sync | 클라우드 IAM | |
| 런타임 `git clone` | **GitHub 토큰** | 토큰 수명 관리 부담 |

**컴파일 시점 주입의 위험** — 파이프라인 정의에서 `os.getenv(...)`로 토큰을 URL에 넣으면, 평가가 **컴파일하는 머신(CI 러너)** 에서 일어나 토큰이 산출물(YAML)에 리터럴로 박힌다.

| 문제 | 이유 |
|---|---|
| 평문 노출 | 파이프라인 스펙 열람자 = 토큰 열람자 |
| 보안 점검 사각지대 | 커밋엔 없으니 git 이력 스캔에 안 걸림 |
| **갱신 미반영** | 시크릿 저장소를 갱신해도 이미 업로드된 파이프라인 버전은 옛 값을 계속 쓴다 |

**런타임 조회 구조** — 조회 컨테이너와 사용 컨테이너를 분리하고 **공유 볼륨(`emptyDir`)으로 연결**한다.

```
volumes: env-volume(emptyDir), code-volume(emptyDir)
initContainers (정의 순서대로 실행)
  ① 시크릿 조회: secret store → /env/.env  (시크릿 이름은 여기에만)
  ② git clone : /env/.env에서 토큰 읽어 clone → code-volume
containers[0]: code-volume(코드) + env-volume(.env, 앱도 load_dotenv)
```

- 시크릿 백엔드가 바뀌어도 소비자 수정 불필요, 소비자는 저장소를 모른다
- `emptyDir`은 파드 생명주기 동안만 존재 → 디스크에 영속되지 않음
- ①→② **순서가 계약**이고 코드로 강제되지 않는다 → 함수 docstring에 전제 명시, 검증은 컴파일된 YAML의 `initContainers` 순서와 ②의 `volumeMounts`

**GitHub PAT**

| | Classic | Fine-grained |
|---|---|---|
| 범위 | 계정이 접근 가능한 모든 레포 | 지정 저장소만 |
| 권한 | 큰 스코프(`repo` 등) | 저장소별 세부 권한 |
| 만료 | 무기한 가능 | 필수 |
| 조직 승인 | 불필요 | 정책에 따라 승인 대기 |

**둘 다 개인 계정 귀속** — 배치·CI에 쓰면 배치가 특정 개인에 묶인다. 대안: **Deploy key**(레포 단위, 읽기 전용) / **GitHub App installation token**(단기 자동 갱신) / **clone 자체 제거**.

**`git` exit 128은 stderr로 가른다**

| 메시지 | 원인 |
|---|---|
| `Authentication failed` | 토큰 무효·폐기·만료 |
| `repository '...' not found` | 토큰은 유효하나 대상 저장소 미포함·권한 없음·승인 대기 (**권한 부족이 404로 위장**) |
| `could not read Username` | 토큰이 빈 값(env 키 불일치 등) |
| `Remote branch X not found` | 브랜치 문제 |

**값을 못 읽어도 진단은 된다** — 시크릿 저장소의 메타데이터 조회(AWS면 `describe-secret`의 `LastChangedDate`·`LastAccessedDate`, `list-secret-version-ids`)로 "언제 바뀌었나", "런타임 조회가 실제로 일어나나"를 값 노출 없이 확인한다. 값 자체를 출력하지 않는다.

### 3. 런타임 교체 구간 — Deployment·ReplicaSet·revision

```
Deployment   교체 정책·전환 규칙
  └ ReplicaSet  특정 파드 템플릿 한 버전을 N개로 유지 (버전당 1개)
      └ Pod     실행 단위
```

- 파드 템플릿이 바뀔 때마다(이미지 태그·env·resources·volume, `rollout restart`의 `restartedAt` 어노테이션) **새 RS가 생기고 revision +1**
- 옛 RS는 `replicas=0`으로 남는다 = `rollout undo` 재료. 자원 소모 없음, `revisionHistoryLimit`(기본 10) 초과분 자동 삭제 → **수동 삭제할 이유 없음**

**파드 이름으로 판별**: `<deployment>-<pod-template-hash>-<suffix>`

| 관측 | 해석 |
|---|---|
| 해시가 바뀜 | 새 revision = **배포가 일어남** |
| 해시 같고 접미사만 바뀜 | 같은 RS의 **대체 파드**(축출·노드 이동·crash) |

**롤아웃 완료 판정**: 최신 RS만 `DESIRED > 0`이면 완료, 둘 이상이면 진행 중.

```bash
kubectl -n <ns> get rs --sort-by=.metadata.creationTimestamp \
  -o custom-columns=NAME:.metadata.name,DESIRED:.spec.replicas,READY:.status.readyReplicas,REV:'.metadata.annotations.deployment\.kubernetes\.io/revision'
kubectl -n <ns> rollout history deploy/<name>
```

**ArgoCD에서**: `Healthy`/`Progressing`/`Degraded`, 리소스 트리에서 **최신 RS에만 파드**가 달려 있어야 한다. Deployment Health는 `availableReplicas == desired`이고 available은 readinessProbe 통과가 조건 → readiness가 초기화 성공을 검사하도록 짜여 있으면 **Healthy 자체가 초기화 성공의 증거**다. Healthy ↔ Progressing 반복은 축출→재생성 반복(같은 해시, 다른 접미사).

**축출 잔해**(`Evicted`·`ContainerStatusUnknown`): 자원을 안 쓰지만 GC 임계값(기본 12,500)이 커서 사실상 남는다. 원인 조사(`describe` Events) 후 `kubectl delete pod --field-selector=status.phase=Failed`로 지워도 안전.

## 언제 쓰나 / 함정

- **"고쳤는데 그대로"** → 세 질문(언제 만들어지나 / 그때 값이 확정되나 / 트리거가 내 변경을 포함하나)부터
- **"다른 배치는 왜 정상인가"** 를 먼저 묻는다 — 경로가 다른 예외 배치를 빠르게 좁힌다
- 배포 산출물(YAML·이미지)에서 시크릿 문자열이 **값으로 박혔는지** 확인 — 참조로 남아야 갱신이 반영된다
- 고친 범위를 명시한다 — "주입 시점만 바꿨고 개인 계정 의존·광범위 권한은 남았다"처럼. 안 쓰면 "대응 완료"로 오인된다
- 배치·CI 자격증명에 개인 PAT 지양
- 실패 알림 경로(exit handler 등)가 살아 있는지 확인 — 꺼져 있으면 장애가 장기간 방치된다
- `runs-on` 배열 무한 대기는 에러가 안 난다 — 잡이 queued에 머물면 라벨 조합부터
- 업로드 matrix는 `fail-fast: false`
- 파드 이름 해시로 "새 배포인가, 대체 파드인가"를 가른다. 옛 RS는 지우지 않는다

## 우리 사례

- [GitHub Actions 러너·matrix·fail-fast](../../mentor-notes/mlops_20261118_github-actions-runner-matrix.md) — 모델 허브의 SDK 패키지 배포 워크플로 리뷰에서 업로드 잡의 러너 고정과 `fail-fast: false` 제안을 이해. 러너가 속한 계정의 시크릿을 읽는다는 점, 라벨 조합 무한 대기 함정을 정리
- [KFP GitHub PAT·시크릿 주입](../../mentor-notes/mlops_20260821_kfp-github-pat-secret-injection.md) — contentembv1(KFP) 배치가 `git-clone` exit 128로 장기간 실패. PAT가 컴파일 시점에 YAML로 박혀 시크릿을 갱신해도 복구되지 않았고, 런타임 조회로 주입 시점만 바꿔 해결(계정 의존은 잔존). 실패 알림이 꺼져 있어 방치가 길어졌다
- [ReplicaSet과 Deployment revision](../../mentor-notes/mle_20260828_replicaset-revision.md) — rankerv1 서빙 복구 중 ArgoCD에 RS가 여러 개 보여 판별. 파드 해시로 축출 대체 파드임을 구분하고, readiness 기반 Healthy로 랭커 초기화 성공을 판정
