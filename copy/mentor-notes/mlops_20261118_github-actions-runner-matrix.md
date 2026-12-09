# GitHub Actions — 러너·라벨·matrix·fail-fast, 그리고 CI/CD의 위치

> 계기: model-hub PR #162(SDK 배포를 운영 Nexus로 단일화) 리뷰 반영 중.
> 리뷰어가 "업로드 잡을 `runs-on: [self-hosted, kfp-prod]`로 고정하고 `fail-fast: false`를 넣자"고 했는데,
> 각 키가 무엇을 뜻하는지, 어느 도구의 기능인지부터 몰랐다.
> 지형도 위치 → [infra-map ⑧ CI · 배포](./infra-map.md) (러너 실체는 ⑧-1·⑧-2)
> 정리본: [배포 경로와 반영 확인 — "고쳤는데 반영이 안 될 때"](../docs/concepts/mlops_20261207_deploy-path-verification.md)

---

## 1. 지도 — 이건 Docker가 아니라 CI/CD 영역이다

| 영역 | 답하는 질문 | 예 |
|---|---|---|
| git | 코드 변경을 어떻게 기록·합치나 | 브랜치, merge, squash |
| GitHub | 코드를 어디 두고 어떻게 리뷰하나 | PR, 리뷰, approve |
| **CI/CD (GitHub Actions)** | **push하면 무엇이 자동으로 돌아가나** | **워크플로, 잡, 러너, matrix, fail-fast** |
| 컨테이너 (Docker) | 실행 환경을 어떻게 포장하나 | 서빙 API 이미지 빌드 |
| 아티팩트 저장소 (Nexus·ECR) | 결과물을 어디에 올려 두나 | SDK 패키지, 이미지 |
| 오케스트레이션 (K8s) | 어디서 어떻게 띄우나 | 파드, 노드 |

`runs-on`·`strategy`·`matrix`·`needs`·`if`는 전부 **GitHub Actions 워크플로 문법**이다.
git·docker·Nexus는 이 키들과 무관하다 — Nexus는 무엇이 올라오는지만 받는다.

**DS에게 필요한 깊이:** 우리 레포 워크플로 yaml을 읽고 "push하면 무엇이 어디로 배포되는지" 말할 수 있는 정도.
세부 문법은 그때그때 문서를 본다. 중요한 건 **어느 칸의 문제인지 아는 지도**다.

---

## 2. 러너 — 잡을 실제로 실행하는 머신

GitHub는 워크플로를 해석해 "이 잡을 돌려야 한다"고 판단만 한다. step을 실제로 실행하는 쪽이 **러너**다.

```
① 러너 프로그램이 GitHub에 "나는 self-hosted, kfp-prod 라벨이야, 일 있으면 줘"라고 계속 물음
② dev/main push → GitHub가 워크플로를 해석해 잡 생성
③ runs-on 라벨이 맞는 러너가 잡을 가져감
④ 러너가 자기 머신에서 step 실행 (checkout → 버전 검사 → 빌드 → 업로드)
⑤ 로그·결과를 GitHub에 보고 → Actions 탭·PR에 표시
```

- **GitHub-hosted**(`ubuntu-latest` 등): GitHub가 빌려주는 일회용 머신. 사내는 IP ACL로 2026-09-01부터 차단
- **Self-hosted**: 우리 인프라에 띄운 러너. `kfp-dev`/`kfp-prod`는 dev/prod EKS 안의 **ARC 파드**다(infra-map ⑧-2, kfp-dev는 2026-08-25 실측)

## 3. `runs-on: [self-hosted, kfp-prod]`

배열의 각 값은 **러너 라벨**이고 **전부 가진 러너에만** 배정된다(AND).

| 라벨 | 의미 |
|---|---|
| `self-hosted` | GitHub-hosted가 아니라는 뜻. 등록 시 자동 부여라 변별력은 없다 |
| `kfp-prod` | 우리 작명. prod EKS(`eks-dp-mlops-platform`)의 러너 |

**러너 선택 = AWS 계정 선택.** `aws secretsmanager get-secret-value --secret-id dsd-mlops-nexus-admin`에는 계정 지정이 없어,
**러너가 속한 계정의 시크릿**을 읽는다. 그래서 "운영 Nexus에 올린다"면 브랜치와 무관하게 `kfp-prod`가 맞다 —
dev 러너에서 올리면 운영 비밀번호 교체 시 dev 쪽 사본이 안 맞아 401로 조용히 깨진다.

**함정:** `eks-etc-runner`는 `self-hosted` 라벨 없이 등록돼 있어 배열로 쓰면 AND를 만족할 러너가 없다 →
에러가 아니라 **무한 대기**. 단독 표기(`runs-on: eks-etc-runner`)로 쓴다.

## 4. `strategy.matrix`와 `fail-fast`

`matrix: { sdk: [rankerv1, rerankerv1] }`이면 같은 잡이 값마다 하나씩, **동시에** 뜬다.

| `fail-fast` | 동작 |
|---|---|
| `true` (기본값) | matrix 잡 하나가 실패하면 **돌고 있거나 대기 중인 나머지를 GitHub Actions가 취소** |
| `false` | 각 잡이 독립적으로 끝까지 돈다. 워크플로 전체는 여전히 "실패"로 표시된다 |

기본값이 문제가 되는 경우 — 업로드가 반쯤 된 채 취소된다:

```
rankerv1 잡:   wheel 업로드 완료 → sdist 업로드 중...
rerankerv1 잡: 버전 검사에서 "이미 있음"으로 몇 초 만에 실패
→ fail-fast가 rankerv1을 취소 → Nexus에 wheel만 남음
→ 재시도하면 사전 검사가 wheel을 찾아 막음 → rc 번호를 하나 버려야 함
```

**언제 `false`로 두나:** matrix 잡들이 서로 독립적이고, 중간 취소가 **반쯤 된 외부 상태**(업로드·배포)를 남길 때.
테스트 matrix처럼 하나만 실패해도 결론이 나는 경우엔 기본값(true)이 시간을 아낀다.

---

## 더 보려면

- GitHub Docs "Understanding GitHub Actions" — workflow / event / job / step / runner / action 6개 개념
- 연습: 개인 계정 레포에서 `ubuntu-latest`로 `fail-fast` true/false를 바꿔 가며 취소 동작 관찰
  (개인 레포는 사내 조직 IP ACL과 별개일 것으로 보이나 미확인)
- 실물 교재: model-hub `.github/workflows/publish_sdk.yaml`을 키 하나씩 "Actions의 어떤 개념인가"로 짚기
