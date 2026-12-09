# KFP 파이프라인의 GitHub PAT와 시크릿 주입 구조

> 계기: contentembv1 배치 6주 장애(2026-07-14~08-21) 진단.
> `git-clone: Error (exit code 128)` 하나에서 출발해 PAT 개념·시크릿 주입 방식·컴파일 시점 하드코딩까지 얽혀 있었다.
> 장애 기록 → `work-log/recommendation/output/20260821_ops-error-contentembv1-git-clone.md`
> 정리본: [배포 경로와 반영 확인 — "고쳤는데 반영이 안 될 때"](../docs/concepts/mlops_20261207_deploy-path-verification.md)

---

## 1. KFP 파이프라인이 GitHub 토큰을 왜 필요로 했나

**이미지에 코드가 없어서다.** contentembv1의 Dockerfile은 의존성만 설치하고 코드 `COPY`를 명시적으로 뺐다.

```dockerfile
# Do NOT copy the application code
# Git clone init container가 코드를 가져오기 때문에 COPY 제거
```

→ 파드가 뜰 때 **런타임에 private repo를 clone**해서 코드를 채운다. private repo이므로 자격증명이 필요하고, 그게 PAT였다.

**이건 이 레포의 표준이 아니다.** 같은 레포의 다른 배치 5개(contentembv2·twotower·collabembv1·rerankerv1·candidate_retrieval)는 Airflow+KPO이고, 코드를 **S3에서 aws-cli init container로 sync**한다. GitHub 토큰이 아예 필요 없다. LTR(`kurly-dsd-ltr`)도 clone을 하지 않는다.

→ **런타임 clone은 contentembv1(KFP)만 쓰는 예외 경로**였다. 코드를 컨테이너에 넣는 방법이 여럿이라는 것, 그리고 방법마다 필요한 자격증명이 달라진다는 것이 첫 번째 배움.

| 코드 전달 방법 | 필요 자격증명 | 비고 |
|---|---|---|
| 이미지에 `COPY` | 없음 | 코드 변경 시 이미지 재빌드 필요 |
| S3 sync (init container) | AWS(IRSA) | 이 레포 5개 배치의 방식 |
| 런타임 git clone | **GitHub 토큰** | contentembv1만. 토큰 수명 관리 부담이 생긴다 |

---

## 2. GitHub PAT 개념 — Classic vs Fine-grained

| | Classic PAT (`ghp_`) | Fine-grained PAT (`github_pat_`) |
|---|---|---|
| 접근 범위 | **계정이 접근 가능한 모든 레포** | 발급 시 **지정한 저장소만** |
| 권한 지정 | `repo`, `workflow` 같은 큰 스코프 | 저장소별 세부 권한(Contents, Metadata, Actions…) |
| 소유자 | 개인 | 개인 또는 **조직**(Resource owner 선택) |
| 만료 | 없음 설정 가능 | **만료일 필수** |
| 조직 승인 | 불필요 | 정책에 따라 **승인 대기** 상태 가능 |

**둘 다 개인 계정에 귀속된다.** GitHub에는 "조직 소유 PAT"가 없다. 즉 PAT로 배치를 돌리면 **배치가 특정 개인의 계정에 묶인다** — 그 사람이 토큰을 폐기·만료시키거나 계정 권한이 바뀌면 배치가 죽는다.

이번 장애가 정확히 그 사례다. 2026-07-09 보안 공지("Classic PAT 전수 점검 및 폐기, Fine-grained로 재발급")에 따라 토큰이 교체되면서 배치가 멈췄다.

### 계정 비의존 대안

| 방법 | 특징 |
|---|---|
| **Deploy key** | 레포 단위 SSH 키. 읽기 전용 지정 가능. 개인 계정과 무관 |
| **GitHub App installation token** | 단기 토큰 자동 갱신. 만료 관리 불필요 |
| **clone 자체를 없애기** | 코드를 이미지나 S3로 전달. 토큰 문제가 사라진다 |

배치·CI 용도라면 PAT보다 **Deploy key 또는 GitHub App이 정석**이다. PAT는 사람이 쓰는 것.

### exit 128 진단 — 에러 문구로 원인이 갈린다

`git`의 exit 128은 일반 fatal 코드라 **stderr 한 줄이 없으면 구분이 안 된다.**

| 메시지 | 원인 |
|---|---|
| `fatal: Authentication failed` | 토큰 무효·폐기·만료 |
| `fatal: repository '...' not found` | 토큰은 유효하나 **대상 저장소 미포함**, `Contents` 권한 없음, 또는 조직 **승인 대기** |
| `fatal: could not read Username` | 토큰이 빈 값 (env 키 이름 불일치 등) |
| `fatal: Remote branch X not found` | 브랜치 문제 |

GitHub은 권한 없는 레포를 "없다"고 응답하므로 **권한 부족이 404로 위장**한다. "저장소가 없다"는 메시지를 곧이곧대로 읽으면 안 된다.

---

## 3. ★ 시크릿이 어떻게 주입되는가 — 코드에 SM 이름이 안 보이는 이유

PR을 읽을 때 가장 헷갈렸던 지점. `add_git_clone_init_container` 어디에도 시크릿 이름이 없다.

**답: 시크릿을 조회하는 컨테이너와 사용하는 컨테이너가 분리되어 있고, 둘은 이름이 아니라 공유 볼륨으로 연결된다.**

```
파드 스펙 (컴파일된 Argo Workflow template)
│
├─ volumes
│   ├─ aws-env-volume  (emptyDir)   ← 시크릿을 담을 빈 디스크
│   └─ git-volume      (emptyDir)   ← 클론한 코드를 담을 빈 디스크
│
├─ initContainers   ※ 정의 순서대로 실행. 하나가 끝나야 다음이 시작된다
│   │
│   ├─ ① setup-envvar-from-aws-sm            ← add_aws_secret_init_container()
│   │     image: mikesir87/aws-cli
│   │     cmd  : aws secretsmanager get-secret-value
│   │              --secret-id dsd_github_personal_access_token ...   ← 시크릿 이름은 '여기에만' 있다
│   │            | jq -r 'to_entries|map("\(.key)=\(.value)")|.[]' > /aws_env/.env
│   │     mount: aws-env-volume → /aws_env    ← .env 파일을 쓴다
│   │
│   ├─ ② git-clone                            ← add_git_clone_init_container()
│   │     image: alpine/git
│   │     cmd  : GIT_TOKEN=$(grep -m1 "^github_pat=" /aws_env/.env | cut -d= -f2-)
│   │            && git clone "https://${GIT_TOKEN}@github.com/..." /app/repo
│   │     mount: aws-env-volume → /aws_env    ← ①이 쓴 파일을 '읽는다' ★
│   │            git-volume     → /app
│   │
│   └─ ③ move-files   (/app/repo/* → /app/)
│
└─ containers[0]  (preprocess / train / infer / persist)
      mount: git-volume     → /app        ← 코드
             aws-env-volume → /app/env    ← 앱 코드도 같은 .env를 쓴다 (load_dotenv)
```

### 왜 이렇게 나누는가

- **시크릿 조회 책임이 한 곳에 모인다.** 시크릿 백엔드가 SM → Vault로 바뀌어도 소비자(git-clone, 앱)는 수정이 없다
- **소비자는 저장소를 몰라도 된다.** git-clone은 "`/aws_env/.env`에 `github_pat=` 줄이 있다"만 안다
- `emptyDir`은 **파드 생명주기 동안만** 존재한다. 파드가 죽으면 사라져 시크릿이 디스크에 영속되지 않는다

### 그래서 PR을 읽을 때는 두 함수를 같이 봐야 한다

`configure_container_op`이 ①→②를 **순서대로 호출하는 것 자체가 계약**이다. 코드로 강제되지 않으므로 docstring에 전제를 명시해 두었다:

> PAT는 컴파일 시점에 URL로 박지 않고, 앞선 AWS Secrets Manager init container가
> 내려놓은 .env에서 런타임에 읽는다. 따라서 이 함수는
> `add_aws_secret_init_container()`가 먼저 호출된 op에만 사용해야 한다.

**검증 방법**: 컴파일된 YAML에서 `initContainers` 배열의 **순서**와 각 컨테이너의 `volumeMounts`를 본다. ②에 `/aws_env` 마운트가 있으면 연결된 것이다.

---

## 4. 왜 "컴파일 시점 주입"이 위험한가

문제의 코드는 이랬다.

```python
git_repo_url = f"https://{os.getenv('github_pat')}@{os.getenv('GITHUB_URL').split('https://')[1]}"
```

`os.getenv`가 **컴파일하는 머신(CI 러너)에서** 평가되어, 토큰 문자열이 산출물(파이프라인 YAML)에 리터럴로 박힌다.

| 문제 | 왜 나쁜가 |
|---|---|
| 평문 노출 | KFP에서 파이프라인 스펙을 열람할 수 있는 사람 = 토큰 열람자 |
| **보안 점검 사각지대** | 커밋에는 없으니 git 히스토리 스캔에 걸리지 않는다. "하드코딩 전수 점검"에서 누락된다 |
| **갱신이 반영되지 않음** | SM을 갱신해도 이미 업로드된 파이프라인 버전은 옛 토큰을 계속 쓴다 |

세 번째가 이번 6주 장애의 직접 원인이다. 실측으로 확인된 사실:

```
SM LastChanged : 2026-07-10 (보안 공지 다음날), 2026-08-10  ← 두 번 갱신
배치 실패      : 2026-07-14 ~ 08-21                          ← 그런데 복구되지 않았다
```

**시크릿을 두 번 갱신했는데도 복구되지 않았다.** 이것이 컴파일 시점 주입의 대가다.

### 고친 방식과 고치지 않은 것

바꾼 것은 **주입 시점뿐**이다 (컴파일 → 런타임). Deploy key로 바꾸거나 clone을 없애지는 않았다.

| 문제 | 해소 여부 |
|---|---|
| YAML 평문 노출 | ✅ |
| SM 갱신 미반영 | ✅ |
| 개인 계정 의존 | ❌ 그대로 |
| PAT의 광범위 권한 | ❌ 그대로 |
| clone 의존 | ❌ 그대로 |

교체 예정 모델이라 최소 개입으로 끝낸 판단이다. **"무엇을 고쳤고 무엇은 남겼는지"를 명시하는 게 중요하다** — 안 그러면 "보안 공지 대응 완료"로 잘못 보고된다.

---

## 5. 진단 도구 — 값을 못 읽어도 진단은 된다

`GetSecretValue` 권한이 없어도 **`DescribeSecret`만으로 "언제 바뀌었는지"를 알 수 있다.** 이번 진단에 필요한 건 그것뿐이었다.

```bash
# 언제 교체됐나 (값 노출 없음, 권한 요구 낮음)
AWS_PROFILE=prod aws secretsmanager describe-secret \
  --secret-id dsd_github_personal_access_token --region ap-northeast-2 \
  --query '{LastChanged:LastChangedDate, LastAccessed:LastAccessedDate}'

# 교체 이력
AWS_PROFILE=prod aws secretsmanager list-secret-version-ids \
  --secret-id dsd_github_personal_access_token --region ap-northeast-2 --include-deprecated \
  --query 'Versions[].{Stages:VersionStages, Created:CreatedDate}' --output table

# 토큰 종류만 (GetSecretValue 권한 필요). 전체 값을 출력하지 말 것
... get-secret-value --query SecretString --output text | jq -r '.github_pat' | cut -c1-12
```

`LastAccessed`가 갱신되는지 보면 **런타임 조회가 실제로 동작하는지**도 확인된다.

---

## 6. 일반화 — "고쳤는데 반영되지 않는" 함정

이번 건에서 같은 부류를 세 번 만났다. 전부 "변경했는데 배포 산출물에 도달하지 않는" 문제다.

| # | 반영되지 않은 것 | 원인 |
|---|---|---|
| 1 | 시크릿 갱신 → 파이프라인 | 값이 컴파일 시점에 산출물로 고정 |
| 2 | 코드 변경 → 파이프라인 | CI 트리거 경로에 그 디렉토리가 빠져 있음 |
| 3 | CI 워크플로우 수정 → CI | 트리거 경로에 워크플로우 자신이 빠져 있음 |

3번은 재실행(`gh run rerun`)으로도 우회 불가하다 — reusable workflow는 **호출자와 같은 커밋**에서 해석되므로 새 커밋이 필요하다.

**체크 습관**: 무언가를 고쳤을 때 "이 변경이 실제로 실행되는 산출물에 도달하는 경로가 무엇인가"를 한 번 되짚는다.
① 산출물이 언제 만들어지는가(빌드/컴파일 시점) ② 그 시점에 이 값이 확정되는가 ③ 그 산출물을 다시 만드는 트리거가 내 변경을 포함하는가.

---

## 7. 다음에 같은 상황을 만나면

1. **에러 코드만 보지 말고 stderr 한 줄을 확보한다** — exit 128은 4가지 원인을 구분하지 못한다
2. **"다른 배치는 왜 정상인가"를 먼저 묻는다** — 이번엔 그 질문이 "contentembv1만 GitHub을 접근한다"로 범위를 단번에 좁혔다
3. **시크릿이 값으로 박히는지, 참조로 남는지 확인한다** — 배포 산출물(YAML/이미지)에서 시크릿 문자열을 grep해 보는 게 가장 빠르다
4. **배치·CI 자격증명에 개인 PAT를 쓰지 않는다** — Deploy key / GitHub App / 토큰 불필요 구조 순으로 검토
5. **실패 알림이 살아 있는지 확인한다** — 이번 6주 방치의 직접 원인은 `dsl.ExitHandler(notify_fail_slack)`이 주석 처리된 것이었다. 자동화의 가치는 실패를 빨리 아는 데 있다
