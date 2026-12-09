# PyTorch DataLoader 역할과 파라미터

> 주제: deeplearning | 날짜: 2026-03-30 | 출처: code-mentor / mle
> 정리본: [PyTorch 학습 기본 — Dataset/DataLoader · 학습 루프 · MLflow 기록](../docs/concepts/dl_20261207_pytorch-training-basics.md)

## Dataset vs DataLoader

Dataset과 DataLoader는 역할이 명확하게 다릅니다.

| 구성요소 | 역할 | 비유 |
|---------|------|------|
| `Dataset` | 전체 데이터를 들고 있음 | 도서관 |
| `DataLoader` | batch 단위로 꺼내서 전달 | 사서 |

DataLoader는 Dataset을 감싸면서 학습 프로세스에 최적화된 배치 생성 및 전처리를 담당합니다.

## DataLoader 기본 사용법

```python
from torch.utils.data import DataLoader

train_dataloader = DataLoader(
    dataset,
    batch_size=32,       # 한 번에 몇 개씩 로딩할지
    shuffle=True,        # 순서 섞기 (epoch마다 재섞임)
    num_workers=4,       # CPU 몇 개로 병렬 로딩
    pin_memory=True      # GPU 전송 속도 최적화
)
```

## 각 파라미터의 WHY

### `batch_size=32`
- GPU 메모리 제약 고려 — 한 번에 올릴 수 있는 데이터 크기 제한
- 메모리 초과 시 감소, 메모리 여유가 있으면 증가해 GPU 활용률 높임
- 일반적으로 32, 64, 128, 256 중 선택

### `shuffle=True`
- **매 epoch마다** 데이터 순서를 무작위로 섞음
- 순서 편향 방지 — 데이터가 특정 순서로 정렬되어 있을 때 학습이 비효율적
- Test/Validation 데이터에서는 `shuffle=False` 사용 (결과 재현성)

### `num_workers=4`
- CPU 프로세스 4개가 **다음 배치를 미리 준비**하는 동안 GPU는 현재 배치 학습
- **병렬 처리**: GPU idle 시간 감소 → 훈련 속도 향상
- 0이면 메인 프로세스에서만 로딩 (느림)
- 너무 크면 CPU 병목 발생

### `pin_memory=True`
- CPU 메모리의 "페이지 잠금" → CPU→GPU 메모리 복사 속도 향상
- GPU 학습이 메인인 경우 거의 필수
- CPU 메모리 사용량 약간 증가

## 학습 루프 패턴

```python
for epoch in range(num_epochs):
    for batch_idx, (images, labels) in enumerate(train_dataloader):
        # images, labels는 이미 batch_size만큼 묶인 텐서

        images = images.to(device)  # GPU로 이동
        labels = labels.to(device)

        # Forward pass
        outputs = model(images)
        loss = criterion(outputs, labels)

        # Backward pass
        optimizer.zero_grad()
        loss.backward()
        optimizer.step()
```

DataLoader가 배치 단위로 자동으로 꺼내주므로, 복잡한 인덱싱 없이 깔끔하게 반복할 수 있습니다.

## 성능 체크포인트

- **num_workers=0**: CPU 로딩이 병목 → num_workers 증가
- **GPU 사용률 < 80%**: 배치 생성이 느림 → num_workers/batch_size 조정
- **메모리 OOM**: batch_size 감소 또는 pin_memory=False
