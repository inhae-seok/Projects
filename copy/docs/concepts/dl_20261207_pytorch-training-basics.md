# PyTorch 학습 기본 — Dataset/DataLoader · 학습 루프 · MLflow 기록

> 정리일: 2026-12-07
> 원재료: [PyTorch DataLoader](../../mentor-notes/dl_20260330_pytorch-dataloader.md) · [PyTorch + MLflow 기본](../../mentor-notes/dl_20260330_pytorch-mlflow-basics.md)

## 한 줄 요약

`Dataset`은 한 건씩 꺼내는 법, `DataLoader`는 배치·셔플·병렬 로딩, 학습 루프는 `zero_grad → backward → step` 3단계, MLflow는 Experiment → Run → Artifact로 실험을 남기고 Model Registry stage로 학습과 추론을 느슨하게 잇는다.

## 개념

### 1. 모델 정의 — `nn.Module`과 `forward()`

| 요소 | 역할 | WHY |
|---|---|---|
| `nn.Module` 상속 | 학습 가능한 파라미터 자동 추적 | `model.parameters()` 한 줄로 optimizer에 전달, `state_dict()`로 체크포인트 |
| `super().__init__()` | Module 초기화 | 빠뜨리면 레이어 등록이 안 된다 |
| `forward()` | 입력 → 출력 경로 정의 | `model(x)`로 호출 — `model.forward(x)` 직접 호출은 일부 훅이 실행되지 않을 수 있다 |

### 2. Dataset vs DataLoader

| 구성요소 | 역할 | 비유 |
|---|---|---|
| `Dataset` | `__getitem__`·`__len__` — 한 건씩 꺼내는 방법 | 도서관 / BQ 테이블 |
| `DataLoader` | 배치로 묶기·셔플·병렬 로딩 | 사서 / 배치 쿼리 래퍼 |
| 학습 루프 | DataLoader에서 배치를 받아 학습 | — |

```python
DataLoader(dataset, batch_size=32, shuffle=True, num_workers=4, pin_memory=True)
```

| 파라미터 | WHY | 주의 |
|---|---|---|
| `batch_size` | GPU 메모리 한도 안에서 활용률 최대화 (보통 32~256) | OOM이면 감소 |
| `shuffle=True` | **매 epoch** 재셔플 → 정렬 순서 편향 방지 | val/test는 `False`(재현성) |
| `num_workers` | CPU 워커가 다음 배치를 미리 준비 → GPU idle 감소 | 0(기본)은 메인 프로세스 로딩이라 병목. 너무 크면 CPU 병목 |
| `pin_memory=True` | 페이지 잠금 메모리 → CPU→GPU 복사 가속 | CPU 메모리 약간 증가 |

### 3. 학습 루프

```python
for epoch in range(num_epochs):
    for x, y in train_dataloader:
        x, y = x.to(device), y.to(device)
        optimizer.zero_grad()   # (1) 이전 배치 기울기 제거
        loss = criterion(model(x), y)
        loss.backward()         # (2) 현재 배치 기울기 계산
        optimizer.step()        # (3) 가중치 업데이트
        scheduler.step()        # lr 스케줄러는 optimizer.step() 이후
```

- PyTorch는 기울기를 **누적**한다 → `zero_grad()` 누락 시 배치 기울기가 쌓여 발산·미수렴
- 여러 loss를 합산해 한 번에 `backward()` 해도 된다(예: 주 loss + 보조 loss 가중합)

### 4. 추론 — `torch.no_grad()`

- 학습 시에는 `backward`를 위해 연산 그래프를 기록 → 추론에서는 불필요하므로 끈다(메모리·속도 절감)
- 패턴: `with torch.no_grad():` 컨텍스트 / `@torch.no_grad()` 데코레이터(추론 전용 메서드)
- 누락 시 큰 배치 추론에서 OOM 위험

### 5. MLflow 기록 구조

```
Experiment (프로젝트 단위)
  └─ Run (단일 학습 실행)
       ├─ params    : lr, batch_size, epochs ...
       ├─ metrics   : loss ...
       └─ artifacts : model.pth 등 파일
```

- 해결하는 문제: 파라미터·결과 유실, "배포된 모델이 어떤 설정으로 학습됐나" 추적 불가, 파일명 버전 관리 지옥, 재현 불가
- **Model Registry stage**: `None → Staging → Production → Archived`
  - `transition_model_version_stage(..., stage="Production", archive_existing_versions=True)` → Production을 항상 1개로 유지
  - (참고) MLflow 최신 버전에서는 stage 대신 alias 방식이 권장된다

### 6. 학습 ↔ 추론 느슨한 결합

```
[학습] train → log_model / log_params → Production으로 승격
[추론] get_latest_versions(stages=["Production"]) → run_id → download_artifacts → torch.load → infer
```

추론 코드는 "Production 모델"만 물으면 된다 → 학습 코드나 버전이 바뀌어도 추론 코드 수정 불필요.

## 언제 쓰나 / 함정

| 증상 | 점검 |
|---|---|
| GPU 사용률이 낮다 | 데이터 로딩 병목 → `num_workers`·`batch_size` 조정 |
| 학습 OOM | `batch_size` 감소, 필요 시 `pin_memory=False` |
| 추론 OOM | `torch.no_grad()` 누락 여부 |
| loss 발산·미수렴 | `zero_grad()` 누락 여부 |
| 첫 배포 시 추론 파이프라인 `IndexError` | Production 모델이 아직 없음 → `get_latest_versions` 빈 결과 예외 처리 |

- val/test에 `shuffle=True`를 두지 않는다
- `forward()`를 직접 호출하지 않는다

## 우리 사례

- [PyTorch DataLoader](../../mentor-notes/dl_20260330_pytorch-dataloader.md) — DataLoader 파라미터별 WHY와 성능 체크포인트를 일반 예제로 정리
- [PyTorch + MLflow 기본](../../mentor-notes/dl_20260330_pytorch-mlflow-basics.md) — model-hub의 랭커(TransAct 기반)·콘텐츠 임베딩 모델 코드로 `nn.Module`·학습 루프·`no_grad` 데코레이터를 읽고, 콘텐츠 임베딩 모델이 학습 후 자동으로 Production 승격 → KFP 추론 파이프라인이 Production 모델을 내려받는 구조를 정리
