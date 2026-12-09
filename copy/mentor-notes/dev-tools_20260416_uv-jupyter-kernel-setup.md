# uv 환경 관리 & Jupyter 커널 등록

> 작성일: 2026-04-16
> 정리본: [실행 환경 구성 — Airflow KPO / 로컬 / Kubeflow 노트북, 그리고 uv·Jupyter 커널](../docs/concepts/mle_20261207_execution-environments.md)

---

## 목차

1. [uv란 무엇인가](#1-uv란-무엇인가)
2. [프로젝트 유형별 환경 관리](#2-프로젝트-유형별-환경-관리)
3. [uv run의 원리](#3-uv-run의-원리)
4. [Jupyter 커널 등록 원리](#4-jupyter-커널-등록-원리)
5. [자주 쓰는 명령어 치트시트](#5-자주-쓰는-명령어-치트시트)

---

## 1. uv란 무엇인가

### 개념

`uv`는 Rust로 만든 Python 패키지 매니저 겸 프로젝트 환경 도구다.  
`pip` + `venv` + `pip-tools`(lock 파일 관리)를 하나로 합쳐놓은 것이라 생각하면 된다.

### WHY — pip 대신 uv를 쓰는 이유

pip에는 두 가지 핵심 문제가 있다.

**문제 1: 재현성이 없다.**

```bash
pip install pandas
# → 설치 시점에 따라 pandas 2.0이 설치될 수도, 2.2가 설치될 수도 있음
# → "내 컴퓨터에서는 됐는데 팀원 컴퓨터에서 안 돼요" 의 원인
```

`uv`는 `uv.lock` 파일에 모든 의존성의 정확한 버전을 고정한다.  
`uv sync`를 실행하면 누가, 언제 실행해도 동일한 환경이 만들어진다.

**문제 2: 느리다.**

pip은 패키지 의존성을 계산할 때 순차적으로 처리한다.  
uv는 Rust 기반으로 병렬 처리하기 때문에 pip보다 10~100배 빠르다.

**DS 맥락에서의 의미:**

pandas, numpy, scikit-learn, torch처럼 의존성이 복잡한 패키지를 다룰 때, 환경 세팅이 실패하거나 버전 충돌이 생기는 경우가 많다. uv는 이 문제를 lock 파일로 원천 차단한다.

---

## 2. 프로젝트 유형별 환경 관리

### 개념

로컬에서 Python 환경은 프로젝트 목적에 따라 두 가지로 나뉜다.

### WHY — 왜 환경을 분리하는가

Python 패키지는 전역으로 설치하면 프로젝트 간에 충돌이 생긴다.  
예를 들어 프로젝트 A는 `pandas==1.5`, 프로젝트 B는 `pandas==2.0`이 필요하면 하나만 선택해야 하는 문제가 생긴다.  
각 프로젝트가 자기 환경을 갖도록 격리하는 것이 핵심 원칙이다.

### 분석/실험용 환경 — personal-dev

```bash
# 위치: ~/projects/personal-dev/
# 역할: EDA, PoC, 논문 실험, 개인 분석

# 패키지 추가
cd ~/projects/personal-dev
uv add pandas scikit-learn

# Python 스크립트 실행
uv run python my_analysis.py

# 노트북 실행
uv run jupyter notebook
```

**이 환경이 기준이 되는 이유:**  
팀 레포는 Docker 컨테이너에서 실행되므로, 로컬 분석 작업은 personal-dev 환경 하나에 모아두면 패키지 관리가 단순해진다.

### 팀 레포 환경 — workspace 프로젝트

팀 레포의 **진짜 환경은 Dockerfile**이다. 로컬 환경은 코드 편집/테스트 용도다.

```bash
# uv.lock이 있는 경우 (환경이 완전히 정의됨)
cd ~/projects/workspace/some-project
uv sync

# requirements.txt만 있는 경우 (Python 버전 먼저 고정)
uv venv --python 3.9
uv pip install -r requirements.txt
```

**팀 레포에서 `uv add` 금지인 이유:**  
`uv add`는 `pyproject.toml`을 수정한다. 팀 레포에서 이 파일을 수정하면 다른 팀원 환경과 달라지고, 실제 배포 환경인 Docker와도 달라진다. 패키지 추가가 필요하면 `Dockerfile`과 `requirements.txt`를 수정해야 한다.

---

## 3. uv run의 원리

### 개념

`uv run python`은 해당 프로젝트의 가상환경 안에서 Python을 실행한다.  
`venv activate`를 매번 하지 않아도 된다.

### WHY — `uv run`을 왜 붙여야 하는가

```bash
# python3 직접 실행 → 시스템 Python 또는 어딘가 전역 Python이 실행됨
python3 my_script.py  # 어떤 Python인지 보장 없음

# uv run → pyproject.toml이 있는 프로젝트 환경의 Python이 실행됨
uv run python my_script.py  # 항상 이 프로젝트 환경
```

**원리:**  
`uv run`은 실행 전에 `.venv/` 폴더(가상환경)가 있는지 확인하고, 없으면 만든 뒤 그 안의 Python을 사용한다. 사용자 입장에서는 `activate`/`deactivate`를 신경 쓸 필요 없다.

```
~/projects/personal-dev/
├── pyproject.toml      ← 패키지 목록, Python 버전 선언
├── uv.lock             ← 정확한 버전 고정 (자동 생성, 직접 수정 금지)
└── .venv/              ← uv가 관리하는 가상환경 (gitignore됨)
    └── bin/python      ← uv run이 여기를 실행함
```

---

## 4. Jupyter 커널 등록 원리

### 개념

Jupyter 노트북은 "커널"이라는 별도 프로세스에서 코드를 실행한다.  
VS Code에서 노트북을 열면 "어떤 Python 환경을 쓸 것인지" 커널을 선택해야 한다.

### WHY — ipykernel이 왜 필요한가

Jupyter와 Python 환경은 기본적으로 연결되어 있지 않다.  
`ipykernel`은 "이 Python 환경을 Jupyter 커널로 쓸 수 있어요"라고 등록해주는 역할을 한다.

등록하지 않으면 VS Code는 이 환경의 존재를 모른다.

### 등록 절차

```bash
cd ~/projects/personal-dev

# 1. ipykernel 패키지 추가 (pyproject.toml에 기록됨)
uv add ipykernel

# 2. 커널 등록
uv run python -m ipykernel install --user --name personal-dev --display-name "personal-dev (Python 3.10)"
```

### WHY — 각 옵션의 의미

**`--user` 플래그를 쓰는 이유:**

커널 등록 파일을 시스템 전체(`/usr/share/`)에 쓸 수도 있고, 현재 사용자 홈(`~/.local/share/jupyter/kernels/`)에 쓸 수도 있다.

```bash
# --user 없이 실행 → 시스템 경로에 쓰려 할 때 권한 오류 발생 가능
# --user 있으면 → ~/에 쓰므로 권한 문제 없음
```

DS 실무에서는 항상 `--user`를 쓴다. 관리자 권한 없이도 동작하고, 내 환경만 영향받는다.

**`--name`과 `--display-name`의 차이:**

```bash
--name personal-dev          # 내부 식별자 (파일 경로에 쓰임)
--display-name "personal-dev (Python 3.10)"  # VS Code 커널 목록에 보이는 이름
```

### 등록 후 무슨 일이 일어나는가

```bash
# 등록 결과 확인
jupyter kernelspec list

# 출력 예시:
# Available kernels:
#   personal-dev    /Users/inhye.seok/Library/Jupyter/kernels/personal-dev
#   python3         /usr/local/share/jupyter/kernels/python3
```

`/Users/inhye.seok/Library/Jupyter/kernels/personal-dev/kernel.json` 파일이 생성된다.  
VS Code는 Jupyter 커널 목록을 이 경로에서 읽어오기 때문에, 등록 후 노트북 커널 선택창에 나타나게 된다.

```json
// kernel.json (자동 생성됨)
{
  "argv": ["/Users/inhye.seok/projects/personal-dev/.venv/bin/python", "-m", "ipykernel_launcher", "-f", "{connection_file}"],
  "display_name": "personal-dev (Python 3.10)",
  "language": "python"
}
```

**핵심:** `argv`의 첫 번째 항목이 `.venv/bin/python`을 직접 가리킨다. VS Code가 이 커널을 선택하면 personal-dev 환경의 Python이 그대로 실행된다.

---

## 5. 자주 쓰는 명령어 치트시트

```bash
# ── personal-dev 환경 (분석/실험용) ──────────────────────────────────

# 패키지 추가
uv add pandas scikit-learn matplotlib

# Python 스크립트 실행
uv run python my_analysis.py

# Jupyter 직접 실행 (IDE 없이)
uv run jupyter notebook
uv run jupyter lab

# Jupyter 커널 등록 (최초 1회)
uv add ipykernel
uv run python -m ipykernel install --user --name personal-dev --display-name "personal-dev (Python 3.10)"

# 등록된 커널 목록 확인
jupyter kernelspec list

# 커널 삭제 (재등록 필요 시)
jupyter kernelspec remove personal-dev


# ── workspace 팀 레포 환경 ────────────────────────────────────────────

# uv.lock 있는 경우
uv sync

# requirements.txt만 있는 경우
uv venv --python 3.9
uv pip install -r requirements.txt

# 환경 확인 (어떤 Python인지)
uv run python --version
uv run python -c "import sys; print(sys.executable)"


# ── 공통 ─────────────────────────────────────────────────────────────

# 설치된 패키지 목록 확인
uv pip list

# 현재 환경 경로 확인
uv run python -c "import sys; print(sys.prefix)"
```

---

**정리하면:**  
`uv`는 환경 격리 + 버전 고정을 동시에 해결한다. `uv run`은 activate 없이 올바른 환경을 자동으로 선택한다. Jupyter 커널 등록은 "이 Python 환경을 IDE에 알려주는" 한 번의 작업이고, 이후에는 커널 선택만으로 환경이 연결된다.
