# 실행 환경 구성 — Airflow KPO / 로컬 / Kubeflow 노트북, 그리고 uv·Jupyter 커널

> 정리일: 2026-12-07
> 원재료: [MLOps 환경 구성](../../mentor-notes/mle_20260604_mlops-env-setup.md) · [uv 환경 관리 & Jupyter 커널 등록](../../mentor-notes/dev-tools_20260416_uv-jupyter-kernel-setup.md)

## 한 줄 요약

같은 코드가 KPO·로컬·노트북에서 돌려면 **인증·환경변수·코드 위치·패키지** 네 축이 환경마다 어떻게 채워지는지 알아야 하고, 로컬에서는 uv로 프로젝트별 환경을 격리하고 `uv run`·커널 등록으로 "어떤 Python이 도는지"를 고정한다.

## 개념

### 1. 배포·실행 흐름 (KPO 기준)

```
로컬 개발 → git push
  → GitHub Actions ─┬ DAG·코드 → S3 sync → Airflow가 DAG 감지
                    └ Docker build → ECR push
  → KPO 파드 ─┬ init container: S3에서 실행 코드 pull
              ├ main container: 이미지(라이브러리) + 코드 실행
              └ 외부 접근: 파드 SA(IAM) → Secrets Manager → GCP SA → BigQuery 등
```

### 2. 핵심 설계 패턴

| 패턴 | 내용 | 효과 |
|---|---|---|
| **인증 계층화** | AWS 인증(파드 SA의 IAM Role 또는 로컬 프로파일) → SM 조회 → GCP SA JSON → Credentials | GCP credential을 코드·이미지에 넣지 않고 런타임에 수령 |
| **이미지와 코드 분리** | 이미지 = 라이브러리 레이어, 실행 코드 = init container가 매 실행 pull | 코드 핫픽스에 이미지 재빌드 불필요 |
| **`ENV` 하나로 분기** | dev/prod 리소스 주소(BQ 프로젝트·버킷·추적 서버)를 `ENV`로 자동 선택 | 환경별 코드 분기 최소화 |
| **설정 인스턴스화 타이밍** | 설정 객체가 `Field(default_factory=lambda: os.environ.get(...))`면 **인스턴스화 시점**에 env를 읽는다 | `os.environ` 세팅 → `Configs()` 순서가 중요 |

### 3. 환경별 비교

| 축 | Airflow KPO | 로컬 | Kubeflow 노트북 |
|---|---|---|---|
| AWS 인증 | 파드 SA IAM Role(자동) | `AWS_PROFILE` 프로파일 | 노트북 파드 SA IAM Role(자동) |
| GCP 인증 | SM → SA JSON | 동일, 또는 ADC(`gcloud auth application-default login`) | SM → SA JSON |
| 환경변수 | DAG `env_vars`(conf 템플릿 포함) | shell `export` | `os.environ` 직접 세팅 |
| 코드 위치 | init container가 S3에서 sync | 로컬 레포 | 서버 홈의 레포 clone |
| 패키지 | 이미지에 포함 | uv로 설치 | 서버 이미지에 대부분 포함, 누락분만 pip |
| GPU | 노드풀 스케줄 | 로컬 GPU, 없으면 CPU fallback | 서버 스펙 |

### 4. 노트북 환경 패턴

| 상황 | 패턴 |
|---|---|
| 노트북이 레포 하위 폴더에 있음 | 레포 루트를 `sys.path.insert(0, ...)` |
| 누락 패키지 | `importlib.metadata.version`으로 미설치만 골라 `sys.executable -m pip install` → **커널 재시작** 후 재실행 |
| 코드 수정 반영 | `importlib.reload(mod)` 후 **`from ... import ...` 재실행** — reload 전에 import한 심볼은 옛 버전 그대로 |
| Python 버전 차이 | 서버 Python이 로컬·이미지와 다를 수 있다. 타입 힌트는 구버전 호환(`Optional[str]` 또는 `from __future__ import annotations`), `backports.zoneinfo` ↔ 표준 `zoneinfo` shim 등 |

> ⚠️ 원본 간 불일치(원본 내부): 환경 구성 노트는 "노트북이 3.8이라 `backports.zoneinfo`가 필요"라고 쓰면서, 제시한 코드는 `backports`가 없을 때 **표준 `zoneinfo`(3.9+)로 대체**하는 shim이다. 이 shim은 3.9+ 환경에서만 동작한다 — "3.8용 코드를 3.9+에서 돌릴 때의 호환 처리"로 읽어야 맞다.

### 5. uv — 프로젝트별 격리 + 버전 고정

| pip의 문제 | uv의 해법 |
|---|---|
| 재현성 없음(설치 시점마다 버전 다름) | `uv.lock`에 전 의존성 버전 고정, `uv sync`로 동일 환경 |
| 느린 의존성 해석 | Rust 기반 병렬 처리 |
| 전역 설치 시 프로젝트 간 충돌 | 프로젝트마다 `.venv/` |

| 프로젝트 유형 | 명령 | 비고 |
|---|---|---|
| 개인 분석·실험 | `uv add <pkg>`, `uv run python ...` | `pyproject.toml`·`uv.lock` 갱신 |
| 팀 레포(`uv.lock` 있음) | `uv sync` | |
| 팀 레포(`requirements.txt`만) | `uv venv --python X.Y` → `uv pip install -r requirements.txt` | **`uv add` 금지** — `pyproject.toml`을 바꿔 팀·Docker 환경과 어긋난다. 팀 레포의 진짜 환경은 Dockerfile |

**`uv run`의 원리**: 실행 전 프로젝트의 `.venv/`를 확인(없으면 생성)하고 그 안의 `bin/python`을 쓴다. `python3` 직접 실행은 어떤 Python인지 보장이 없다. 확인: `uv run python -c "import sys; print(sys.executable)"`.

> ⚠️ 원본 간 불일치: 환경 구성 노트의 로컬 설치 예시는 `uv pip install ... --system`(시스템 Python에 설치)인데, uv 노트는 프로젝트별 `.venv` 격리를 원칙으로 한다. `--system`은 격리 원칙과 충돌하므로, 원칙상 `uv venv` 후 설치가 맞다.

### 6. Jupyter 커널 등록

Jupyter(IDE)는 Python 환경을 자동으로 모른다. `ipykernel`로 "이 환경을 커널로 쓸 수 있다"고 등록해야 한다.

```bash
uv add ipykernel
uv run python -m ipykernel install --user --name <id> --display-name "<보이는 이름>"
jupyter kernelspec list        # 확인
jupyter kernelspec remove <id> # 삭제
```

| 옵션 | 의미 |
|---|---|
| `--user` | 사용자 홈의 커널 경로에 기록 → 관리자 권한 불필요, 내 환경만 영향 |
| `--name` | 내부 식별자(경로에 쓰임) |
| `--display-name` | 커널 선택창 표시 이름 |

등록 결과 `kernel.json`의 `argv[0]`이 **해당 `.venv/bin/python`을 직접 가리킨다** — 커널 선택이 곧 환경 선택이다.

## 언제 쓰나 / 함정

- **노트북·로컬에서 KPO 코드를 재현**할 때: 인증 선행(로컬은 `AWS_PROFILE`) → env 세팅 → 설정 객체 생성 순서
- 노트북에서 pip 설치 후 **커널 재시작 없이** import하면 안 잡힌다
- `importlib.reload` 후 `from ... import` 재실행 누락 → 옛 코드로 실행되는 조용한 버그
- 팀 레포에서 `uv add`로 의존성을 바꾸지 않는다 — Dockerfile·requirements 쪽이 기준
- `python3` 대신 `uv run python` — 어떤 인터프리터인지 고정
- `ENV` 미설정 시 기본값이 무엇인지(대개 dev) 확인하고 실행

> 참고: 환경 구성 노트의 "배포 워크플로가 SM 값을 Actions env로 읽는다"와 "env_vars는 DAG에 템플릿으로 정의, 시크릿은 실행 시점 조회" 서술은 원본에서 주입 시점이 명확히 정리되지 않았다. 주입 시점(컴파일·배포 vs 런타임) 판별은 [배포 경로와 반영 확인](./mlops_20261207_deploy-path-verification.md) 참조.

## 우리 사례

- [MLOps 환경 구성](../../mentor-notes/mle_20260604_mlops-env-setup.md) — 추천 모델 허브 레포(twotower·contentembv2)를 KPO·로컬·Kubeflow 노트북 세 환경에서 돌리기 위한 인증 경로·환경변수 주입·코드 sync·dev/prod 분기를 정리
- [uv 환경 관리 & Jupyter 커널 등록](../../mentor-notes/dev-tools_20260416_uv-jupyter-kernel-setup.md) — 개인 분석 환경(personal-dev)을 uv로 구성하고 VS Code 커널로 등록, 팀 레포와의 환경 관리 기준을 구분
