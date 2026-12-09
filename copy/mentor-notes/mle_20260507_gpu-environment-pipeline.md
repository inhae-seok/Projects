---
작성일: 2026-05-07
주제: GPU 환경이 파이프라인에서 만들어지는 구조
관련 레포: kurly-dsd-personalized-recommendation-model-hub (twotower)
도메인: MLE / MLOps 인프라
---

# GPU 환경 파이프라인 구조

> 정리본: [K8s 노드 배치(Taint·Toleration·Affinity)와 GPU 실행 환경 4계층](../docs/concepts/mle_20261207_k8s-scheduling-gpu.md)

## 전체 흐름

```
EC2 GPU 노드 (nvidia GPU 물리적 탑재)
  ↓  K8s NVIDIA Device Plugin이 GPU 자원 노출
DAG: request_gpu=1 + affinity/toleration
  ↓  Pod가 GPU 노드에 스케줄, GPU 1개 전용 할당
컨테이너: nvidia/cuda 이미지
  ↓  CUDA 런타임이 GPU 드라이버와 통신
PyTorch: .to("cuda")
  ↓  cuBLAS/cuDNN 통해 GPU 연산
```

---

## 레이어 1 — 하드웨어 + K8s 노드

EKS 클러스터에 GPU가 탑재된 EC2 인스턴스(예: g4dn.xlarge)가 노드 풀로 존재.
Karpenter가 이 노드에 라벨과 taint를 붙여 GPU 전용 노드로 격리.

```
노드 라벨: contentembv1-gpu=true
노드 taint: contentembv1-gpu:NoSchedule
```

→ "이 노드는 GPU 전용이니, 명시적으로 요청한 Pod만 여기 올려라"

---

## 레이어 2 — DAG: Pod에 GPU 할당 요청

```python
# airflow/dags/airflow_dag_twotower.py
container_resources_gpu = make_resources(cpu=4, memory=32, gpu=1)
affinity_gpu, tolerations_gpu = make_affinity_toleration("contentembv1-gpu")
```

`make_resources(gpu=1)` → K8s에 `nvidia.com/gpu: 1` 요청
`make_affinity_toleration("contentembv1-gpu")`
- affinity: GPU 노드 라벨이 있는 노드에만 스케줄
- toleration: GPU 노드의 NoSchedule taint를 허용

둘 다 있어야 실제로 GPU 노드에 배치됨.
- affinity만 있으면 "선호"일 뿐
- taint가 있으면 toleration 없이는 스케줄 자체가 불가

---

## 레이어 3 — Dockerfile: 컨테이너 CUDA 환경

```dockerfile
FROM nvidia/cuda:12.1.1-cudnn8-runtime-ubuntu20.04
```

- `nvidia/cuda` 베이스: CUDA 런타임과 cuDNN이 사전 설치된 이미지
- `cudnn8-runtime`: 학습에 필요한 cuDNN 포함 (inference-only라면 runtime만으로 충분)
- 이 이미지 없이 일반 Python 이미지 사용 시 → `torch.cuda.is_available() == False`

---

## 레이어 4 — PyTorch 코드: GPU 사용

```python
# trainer.py
self.device = torch.device(
    getattr(config, "device", "cuda" if torch.cuda.is_available() else "cpu")
)

# config.yaml
device: cuda
```

- 텐서를 `.to(self.device)`로 GPU 메모리(VRAM)로 이동
- 연산 시 cuBLAS (행렬 곱), cuDNN (Attention 등) 라이브러리 호출

---

## 실전 트러블슈팅 경험 (twotower, 2026-05-06)

**CUBLAS_STATUS_EXECUTION_FAILED 발생 상황**
- MultiheadAttention out_proj에서 `m=128, n=8960, k=128` 행렬 연산 실패
- n=8960 = batch_size(256) × (seq_len+1)(35) → 배치가 클수록 cuBLAS workspace 필요량 증가
- GPU VRAM 내 모델 파라미터 + batch + cuBLAS workspace가 경합

**조치**
1. `config.yaml`: `batch_size: 256 → 128` (VRAM 여유 확보)
2. `user_tower.py`: transformer 입력에 `.contiguous()` 추가 (메모리 레이아웃 정렬)

**교훈**
- `CUBLAS_STATUS_EXECUTION_FAILED` ≠ 반드시 OOM. workspace 부족 또는 비연속 텐서도 원인
- `CUBLAS_STATUS_ALLOC_FAILED`가 진짜 메모리 부족 시그널
- 정확한 라인 파악 필요 시 `CUDA_LAUNCH_BLOCKING=1` env var 추가
