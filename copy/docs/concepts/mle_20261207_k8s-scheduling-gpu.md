# K8s 노드 배치(Taint·Toleration·Affinity)와 GPU 실행 환경 4계층

> 정리일: 2026-12-07
> 원재료: [K8s Taint & Toleration](../../mentor-notes/mle_20260408_k8s-taint-toleration.md) · [GPU 환경 파이프라인 구조](../../mentor-notes/mle_20260507_gpu-environment-pipeline.md)

## 한 줄 요약

전용 노드(GPU·고메모리)에 파드를 올리려면 **taint를 견디는 toleration**과 **그 노드로 끌어당기는 affinity**가 함께 필요하고, GPU를 실제로 쓰려면 그 위에 **GPU 자원 요청 → CUDA 이미지 → 코드의 device 지정**까지 4계층이 모두 맞아야 한다.

## 개념

### 1. Taint와 Toleration

| | 어디에 | 의미 |
|---|---|---|
| **Taint** | 노드 | "특정 파드만 받겠다"는 표식 |
| **Toleration** | 파드 | "이 taint가 있는 노드에 올라가도 된다"는 허용 |

| effect | 동작 |
|---|---|
| `NoSchedule` | toleration 없는 파드는 스케줄 금지(이미 올라간 파드는 유지) |
| `PreferNoSchedule` | 가급적 피하지만 강제 아님 |
| `NoExecute` | 기존 파드까지 퇴출 |

### 2. Toleration + Affinity를 같이 쓰는 이유

| 설정 | 역할 |
|---|---|
| toleration | taint 노드에 **올라갈 수 있게** 허용 (해당 노드로 유도하지는 않음) |
| node affinity (`requiredDuringScheduling...`) | 특정 라벨 노드에**만** 스케줄되도록 강제 |

```python
affinity = k8s.V1Affinity(node_affinity=k8s.V1NodeAffinity(
    required_during_scheduling_ignored_during_execution=k8s.V1NodeSelector(
        node_selector_terms=[k8s.V1NodeSelectorTerm(match_expressions=[
            k8s.V1NodeSelectorRequirement(key="<label>", operator="In", values=["true"])])])))
tolerations = [k8s.V1Toleration(key="<label>", operator="Exists", effect="NoSchedule")]
```

- taint가 있는 노드에 toleration 없이는 **스케줄 자체가 불가**
- 둘 다 있어야 "전용 노드에, 그 파드만" 배치가 성립

> ⚠️ 원본 간 불일치: GPU 노트는 "affinity만 있으면 '선호'일 뿐"이라고 적었으나, Taint 노트의 실제 코드는 `required_during_scheduling_...`(필수 조건)이다. 필수 affinity는 선호가 아니라 강제다(선호는 `preferredDuringScheduling...`). 정확한 정리는 "affinity는 끌어당기고, toleration은 taint를 통과시킨다 — taint 노드에 가려면 둘 다 필요"이다.

### 3. 전용 노드를 쓰는 목적과 비용

| 목적 | 설명 |
|---|---|
| 노드 격리 | 특정 워크로드 전용 노드 |
| GPU 노드 보호 | CPU 작업이 GPU 노드를 차지하지 않게 차단 |
| 고메모리 작업 분리 | 메모리 집약 파드를 전용 노드로 |

**비용**: 전용 노드는 해당 DAG가 돌지 않는 시간에 논다. 실제 사용률이 낮으면 taint 제거 후 공용 노드 공유가 비용상 낫다(제거 시 affinity·toleration도 함께 삭제).

### 4. GPU 실행 환경 4계층

```
① 노드     GPU 탑재 노드 + NVIDIA Device Plugin이 GPU 자원 노출, 라벨·taint로 격리
② 파드     resources에 nvidia.com/gpu 요청 + affinity/toleration
③ 이미지   nvidia/cuda 베이스 (CUDA 런타임·cuDNN 포함)
④ 코드     torch.device("cuda") → .to(device), cuBLAS/cuDNN 호출
```

| 계층 | 빠지면 |
|---|---|
| ① 노드 | GPU 자원이 없어 파드 Pending |
| ② 파드 | GPU 노드에 못 가거나, 가도 GPU 미할당 |
| ③ 이미지 | 일반 Python 이미지 → `torch.cuda.is_available() == False` |
| ④ 코드 | GPU가 있어도 CPU로 연산 |

`cudnn-runtime` 계열 이미지는 학습에 필요한 cuDNN을 포함한다. 코드는 `"cuda" if torch.cuda.is_available() else "cpu"`로 두면 GPU 없는 환경에서 CPU fallback.

### 5. cuBLAS 에러 읽기

| 에러 | 의미 |
|---|---|
| `CUBLAS_STATUS_ALLOC_FAILED` | 진짜 메모리 부족 신호 |
| `CUBLAS_STATUS_EXECUTION_FAILED` | **OOM과 같지 않다** — cuBLAS workspace 부족(파라미터+배치+workspace가 VRAM 경합), 비연속 텐서 등도 원인 |

- 행렬 크기가 배치 크기에 비례하면 배치를 줄여 VRAM 여유를 만든다
- 비연속 텐서는 `.contiguous()`로 메모리 레이아웃 정렬
- 정확한 실패 라인은 `CUDA_LAUNCH_BLOCKING=1`로 동기 실행해 확인

## 언제 쓰나 / 함정

- **GPU·고메모리 작업 DAG 작성** 시 affinity + toleration + GPU resources를 세트로 넣는다
- **taint만 있고 toleration이 없으면** 해당 노드에 못 올라간다 — 필수 affinity까지 걸려 있으면 갈 곳이 없어 Pending
- `NoExecute`는 이미 떠 있는 파드도 내쫓으므로 노드 점검·격리 전환 시에만 신중히
- 전용 노드는 **유휴 비용**을 만든다 — 사용률을 보고 공유 여부 재검토
- `torch.cuda.is_available()`이 False면 ③(이미지)부터 의심
- `EXECUTION_FAILED`를 곧바로 "메모리 증설"로 읽지 않는다

## 우리 사례

- [K8s Taint & Toleration](../../mentor-notes/mle_20260408_k8s-taint-toleration.md) — 카테고리 급상승 상품 DAG가 전용 노드에 격리돼 있던 이유를 MLE 질의로 확인. 사용률이 낮아 taint 제거·노드 공유가 제안됨
- [GPU 환경 파이프라인 구조](../../mentor-notes/mle_20260507_gpu-environment-pipeline.md) — twotower 학습 DAG의 GPU 4계층 구조 정리. 학습 중 `CUBLAS_STATUS_EXECUTION_FAILED`를 배치 축소 + `.contiguous()`로 해결
