# 모델 서빙 역량 백로그

> 목적: rankerv1 인수인계 중 파악한 서빙 기술 스택(SDK, ONNX, TensorRT, Triton) 학습 로드맵  
> 기준 레포: `kurly-dsd-personalized-recommendation-model-hub`  
> 작성일: 2026-04-03  
> 역량 백로그 인덱스: [`backlog.md`](../../mentor-notes/backlog.md) — MLE 섹션

---

## 목차

1. [ONNX — PyTorch 모델을 왜 변환하는가](#1-onnx--pytorch-모델을-왜-변환하는가)
2. [TensorRT INT8 — 양자화와 calibration](#2-tensorrt-int8--양자화와-calibration)
3. [Triton Inference Server — config.pbtxt와 HTTP 추론 인터페이스](#3-triton-inference-server--configpbtxt와-http-추론-인터페이스)
4. [Python SDK 패키징 — pyproject.toml, wheel, private registry](#4-python-sdk-패키징--pyprojecttoml-wheel-private-registry)
5. [tritonclient — InferInput/InferRequestedOutput, numpy 데이터 교환](#5-tritonclient--inferinputinferrequestedoutput-numpy-데이터-교환)
6. [학습 우선순위 및 경로](#6-학습-우선순위-및-경로)

---

## 1. ONNX — PyTorch 모델을 왜 변환하는가

**난이도:** 기초 | **예상 소요 시간:** 1~2시간

### 왜 알아야 하는가

`deploy_to_triton.py`에서 `export_ranker_to_onnx()`를 호출한다. 이 변환이 실패하면 이후 TensorRT 빌드도, Triton 서빙도 불가능하다. "왜 PyTorch 그대로 서빙하지 않는가?"라는 질문에 답할 수 있어야 MLE와 협업할 수 있다.

### 핵심 개념

**PyTorch는 동적 그래프다.** 서빙 환경에서 Python 인터프리터 오버헤드와 프레임워크 종속성이 문제가 된다.

**ONNX는 정적 그래프 표현이다.** 모델의 연산 그래프를 `.onnx` 파일에 직렬화한다. TensorRT, ONNX Runtime 등 다양한 런타임에서 실행 가능.

**`dynamic_axes`가 핵심이다.**

```python
dynamic_axes = {
    "item_emb_sequence": {0: "batch_size", 1: "seq_len"},
    "candidate_item_emb": {0: "batch_size", 1: "cand_len"},
    ...
}
```

지정하지 않으면 export 시점의 배치 크기가 고정된다. `dynamic_axes`는 "이 차원은 실행 시점에 달라도 된다"는 선언.

**`RankerExportWrapper`가 왜 필요한가.** Triton으로는 Realtime Ranker 파트만 서빙하므로 `model.ranker`만 래핑해서 export. `timestamp_sequence`처럼 Triton 인터페이스에서 제외할 입력은 wrapper 안에서 dummy로 처리.

### 학습 리소스

- 공식 문서: [torch.onnx.export](https://pytorch.org/docs/stable/onnx.html)
- 레포 파일: `src/projects/rankerv1/deploy/inference_polytrt.py` — `RankerExportWrapper`, `export_ranker_to_onnx` 함수

### 확인 질문

1. `dynamic_axes`를 지정하지 않고 export하면 Triton에서 어떤 문제가 발생하는가?
2. rankerv1에서 전체 모델 대신 `model.ranker`만 export한 이유는 무엇인가?

---

## 2. TensorRT INT8 — 양자화와 calibration

**난이도:** 기초~중급 | **예상 소요 시간:** 2~3시간

### 왜 알아야 하는가

`deploy_to_triton.py`에서 `DataPreparer`로 실제 유저 200명의 데이터를 준비해 calibration에 사용한다. "왜 실제 데이터여야 하는가, 랜덤으로 채우면 안 되는가?"가 핵심 질문.

### 핵심 개념

**양자화란.** FP32(32비트) → INT8(8비트)로 압축. 메모리 대역폭 4분의 1, GPU INT8 텐서 코어 활용 → rankerv1 목표 레이턴시(~20ms) 달성의 핵심.

**INT8의 문제.** 표현 범위가 -128~127뿐. 레이어마다 활성화값의 스케일 정보가 필요.

**Calibration이 그 스케일을 결정한다.** 실제 데이터를 FP32 모델에 통과시켜 각 레이어의 활성화 분포를 수집. 이 분포로 scaling factor를 계산해 `.cache` 파일로 저장.

**랜덤 데이터로 calibration하면 안 되는 이유.** 실제 서빙 데이터와 활성화 분포가 달라 엉뚱한 스케일로 양자화 → 정확도 크게 저하.

**FP16 fallback.** INT8로 표현하기 어려운 레이어는 자동으로 FP16으로 실행. `CreateConfig(fp16=True, int8=True)`로 활성화.

**GPU 종속성.** TRT 엔진은 빌드한 GPU 아키텍처에 종속. 배포 대상 GPU와 동일한 환경에서 빌드해야 함.

### 학습 리소스

- 레포 파일: `src/projects/rankerv1/deploy/inference_polytrt.py` — `build_polygraphy_engine`, `get_calib_data` 함수
- 공식 문서: [TensorRT Developer Guide — INT8 Calibration](https://docs.nvidia.com/deeplearning/tensorrt/developer-guide/index.html#optimizing-int8)

### 확인 질문

1. calibration 데이터로 랜덤 numpy 배열을 쓰면 무슨 일이 발생하는가?
2. `ranker_polygraphy.cache` 파일을 삭제하면 다음 빌드에서 어떻게 되는가?

---

## 3. Triton Inference Server — config.pbtxt와 HTTP 추론 인터페이스

**난이도:** 기초~중급 | **예상 소요 시간:** 2~3시간

### 왜 알아야 하는가

Triton이 모델을 잘못 로드하거나 추론 요청이 실패할 때 첫 번째 점검 대상이 `config.pbtxt`. SDK `InferInput`에서 선언하는 이름과 config.pbtxt의 이름이 반드시 일치해야 한다.

### 핵심 개념

**Model Repository 구조.**

```
triton_model_repository/
└── rankerv1_core/          ← 모델 이름 (client model_name)
    ├── config.pbtxt        ← 입출력 스펙, 플랫폼, GPU 설정
    └── 1/                  ← 버전 번호 (client model_version)
        └── model.plan      ← TensorRT 엔진
```

**config.pbtxt 핵심 필드.**

```
platform: "tensorrt_plan"
max_batch_size: 0           ← Explicit Batch 모드 (배치 차원을 dims에 직접 포함)

input [
  { name: "item_emb_sequence"    data_type: TYPE_FP32  dims: [-1, -1, 16] }
  { name: "action_type_sequence" data_type: TYPE_INT64 dims: [-1, -1]     }
  { name: "candidate_item_emb"   data_type: TYPE_FP32  dims: [-1, -1, 16] }
  { name: "ll_emb"               data_type: TYPE_FP32  dims: [-1, 128]    }
]
output [
  { name: "scores" data_type: TYPE_FP32 dims: [-1, -1, 3] }
]
```

`-1`은 동적 차원. ONNX의 `dynamic_axes`와 대응.

**`max_batch_size: 0` vs 양수.** 양수이면 Triton이 자동 배치 구성. 0이면 사용자가 배치 차원을 직접 관리(Explicit Batch). rankerv1은 TRT 엔진이 이미 dynamic batch profile을 가지므로 0으로 설정.

**HTTP 추론 흐름.**

```
1. InferInput 선언 + set_data_from_numpy()
2. HTTP POST → Triton :8000
3. response.as_numpy("scores")   → [B, N, 3]
```

### 학습 리소스

- 레포 파일: `src/projects/rankerv1/deploy/deploy_to_triton.py` — `generate_triton_config` 함수
- 레포 파일: `src/projects/rankerv1/deploy/sdk/rankerv1_sdk/client.py` — `_triton_infer` 메서드
- 공식 문서: [Triton Model Configuration](https://docs.nvidia.com/deeplearning/triton-inference-server/user-guide/docs/user_guide/model_configuration.html)

### 확인 질문

1. `max_batch_size: 0`과 `max_batch_size: 32`는 어떻게 다른가? rankerv1은 왜 0을 쓰는가?
2. SDK에서 `InferInput`의 이름을 오타 냈을 때 Triton은 어떻게 반응하는가?

---

## 4. Python SDK 패키징 — pyproject.toml, wheel, private registry

**난이도:** 기초 | **예상 소요 시간:** 1~2시간

### 왜 알아야 하는가

`rankerv1_sdk`를 수정하고 배포하는 것은 모델러의 책임. 버전을 올리지 않고 배포하면 API 서버가 구버전을 계속 사용한다.

### 핵심 개념

**배포 흐름.**

```
코드 수정 → pyproject.toml 버전 업 →
python -m build → dist/*.whl 생성 →
twine upload → GCP Artifact Registry →
API 서버: pip install rankerv1-sdk==x.y.z
```

**pyproject.toml 주요 필드.**

```toml
[project]
name = "rankerv1-sdk"
version = "0.1.0"          ← 배포 전 반드시 올릴 것
dependencies = [
    "tritonclient[http]",  ← HTTP 클라이언트 extras만 설치
    "urllib3<2",            ← tritonclient 버전 충돌 방지
    "psycopg2-binary",     ← Feature Store 통합 후 제거 대상
]
```

**버전 업 없이 배포 시도 시.** Artifact Registry가 거부. API 서버가 새 코드를 받지 못함.

**GCP Artifact Registry.** pip의 private index. 내부 패키지를 팀 내에서만 설치 가능하도록 관리.

### 학습 리소스

- 레포 파일: `src/projects/rankerv1/deploy/sdk/pyproject.toml`
- 레포 파일: `src/projects/rankerv1/bash/publish_sdk.sh`
- 공식 문서: [Python Packaging User Guide](https://packaging.python.org/en/latest/tutorials/packaging-projects/)

### 확인 질문

1. SDK 코드 수정 후 `publish_sdk.sh` 실행 전에 반드시 해야 하는 것은?
2. `psycopg2-binary`가 포함된 이유와 Feature Store 통합 후 제거해야 하는 이유는?

---

## 5. tritonclient — InferInput/InferRequestedOutput, numpy 데이터 교환

**난이도:** 기초 | **예상 소요 시간:** 1시간

### 왜 알아야 하는가

SDK `client.py`에서 반복 등장하는 핵심 API. 추론 결과가 예상과 다를 때 어느 지점에서 문제가 생기는지 빠르게 좁힐 수 있다.

### 핵심 개념

**InferInput — 입력 텐서 선언.**

```python
inp = httpclient.InferInput(
    "item_emb_sequence",   # config.pbtxt의 input name과 일치해야 함
    item_emb_seq.shape,    # 실제 shape: (32, 24, 16)
    "FP32"                 # Triton dtype 문자열
)
inp.set_data_from_numpy(item_emb_seq)
```

**dtype 규칙.**

| numpy dtype | Triton dtype |
|-------------|-------------|
| `np.float32` | `"FP32"` |
| `np.int64` | `"INT64"` |

SDK에서 `.astype(np.float32)`, `.astype(np.int64)` 명시적 변환을 하는 이유. 안 맞으면 400 에러.

**InferRequestedOutput — 받을 출력 선언.**

```python
outputs = [httpclient.InferRequestedOutput("scores")]
response = triton_client.infer(model_name=..., inputs=inputs, outputs=outputs)
scores = response.as_numpy("scores")  # [B, N, 3]
```

**빈 시퀀스 처리가 필요한 이유.**

```python
# seq_len=0이면 TRT dynamic shape min=1 범위 밖 → Triton 거부
if item_emb_seq.shape[1] == 0:
    item_emb_seq = np.zeros((B, 1, D), dtype=np.float32)
    action_type_seq = np.full((B, 1), pad_token_id, dtype=np.int64)
```

### 학습 리소스

- 레포 파일: `src/projects/rankerv1/deploy/sdk/rankerv1_sdk/client.py` — `_triton_infer` 전체
- 공식 문서: [Triton Client Libraries](https://github.com/triton-inference-server/client)

### 확인 질문

1. `item_emb_seq.astype(np.float32)`를 빠뜨리고 `float64`로 보내면 어떻게 되는가?
2. 행동 이력 없는 신규 유저의 `seq_len`이 왜 0이 되고, SDK는 이를 어떻게 처리하는가?

---

## 6. 학습 우선순위 및 경로

```
1주차 (즉시 실습 가능)
  ├─ 주제 1 (ONNX)        ← 변환 실패 원인 이해
  └─ 주제 3 (Triton)      ← config.pbtxt + SDK 연결 이해

2주차
  ├─ 주제 5 (tritonclient) ← SDK 코드 직접 읽기
  └─ 주제 4 (패키징)        ← 배포 절차 숙지

3주차 이후 (GPU 빌드 환경 생기면)
  └─ 주제 2 (TensorRT INT8) ← 실제 빌드 시 적용
```

**즉시 실습 방법.** SDK `_triton_infer()` 메서드를 처음부터 끝까지 따라가면서 각 줄이 `config.pbtxt`의 어느 필드에 대응되는지 매핑하는 것이 가장 효과적.

파일 경로: `src/projects/rankerv1/deploy/sdk/rankerv1_sdk/client.py:278-353`
