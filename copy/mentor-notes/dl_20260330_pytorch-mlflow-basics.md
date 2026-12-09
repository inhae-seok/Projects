# PyTorch + MLflow 기본 구조

> 작성일: 2026-03-30
> 기반 코드베이스: kurly-dsd-personalized-recommendation-model-hub
> 관련 프로젝트: rankerv1, contentembv1
> 정리본: [PyTorch 학습 기본 — Dataset/DataLoader · 학습 루프 · MLflow 기록](../docs/concepts/dl_20261207_pytorch-training-basics.md)

---

## Part 1: PyTorch 기본 구조

### 1. `nn.Module` — 왜 클래스로 모델을 정의하는지

**핵심 개념**: `nn.Module`을 상속하면 PyTorch가 모델의 모든 학습 가능한 파라미터(가중치)를 자동으로 추적한다.

**왜 이 방법인가**:
- `model.parameters()`로 전체 가중치를 한 번에 꺼낼 수 있음
- 직접 관리하면 레이어 10개만 넘어도 `optimizer = AdamW([w1, w2, ..., w100])` 이렇게 수동 나열 필요

**DS 업무 맥락**:
- Trainer에서 `optimizer = optim.AdamW(self.model.parameters(), ...)` 한 줄로 전체 가중치 전달
- 체크포인트 저장 시 `self.model.state_dict()`로 전체 가중치 딕셔너리 추출

**코드베이스 예시 (rankerv1)**:
```python
class TransAct(nn.Module):
    def __init__(self, config: TransActConfig):
        super().__init__()  # 반드시 호출 (nn.Module 초기화)
        self.action_type_embed = nn.Embedding(...)
        self.input_proj = nn.Linear(...)
        self.encoder = nn.TransformerEncoder(...)
        self.output_proj = nn.Linear(...)
```

---

### 2. `forward()` — 입력이 출력으로 변환되는 경로

**핵심 개념**: `forward()`는 데이터가 모델을 통과하는 순서를 정의한다. `model(x)` 호출 시 자동으로 실행됨.

**contentembv1 실제 흐름**:
```python
def forward(self, x, use_sk=True):
    x_e = self.encoder(x)              # 768차원 → 64차원 압축
    x_q, rq_loss, indices, _ = self.rq(x_e)  # 이산 코드로 양자화
    out = self.decoder(x_q)            # 64차원 → 768차원 복원
    logits = [layer(x_e) for layer in self.classification_layers]  # 카테고리 분류
    return logits, out, rq_loss, indices
```

**흔한 실수**: `model.forward(x)` 직접 호출 — `model(x)`가 관례. `forward`를 직접 호출하면 일부 PyTorch 내부 훅이 실행되지 않을 수 있음.

---

### 3. Dataset → DataLoader → 학습 루프 흐름

**역할 분리**:
```
Dataset   : 전체 데이터를 한 건씩 꺼내는 방법 정의 (__getitem__, __len__)
DataLoader: 배치 단위로 묶고, 셔플하고, 병렬 로딩 (num_workers)
학습 루프  : DataLoader에서 배치를 받아 실제 학습 실행
```

**DS 비유**: Dataset = BigQuery 테이블, DataLoader = 배치 쿼리를 자동으로 날려주는 래퍼

**contentembv1 실제 코드**:
```python
DataLoader(
    self.train_data,
    batch_size=self.train_params.batch_size,
    shuffle=True,        # 매 에폭마다 순서 섞기
    num_workers=...,     # 백그라운드 로딩 — 0이면 학습이 병목됨
    pin_memory=True      # GPU 전송 속도 향상
)
```

**흔한 실수**: `num_workers=0` 기본값 사용 — 대용량 데이터에서 GPU가 데이터 기다리느라 학습 속도 저하.

---

### 4. `zero_grad → backward → step` — 가중치 업데이트의 최소 단위

**왜 세 줄이 항상 같이 나오는지**:
```python
self.optimizer.zero_grad()   # (1) 이전 배치 기울기 잔재 제거
loss.backward()              # (2) 현재 배치 기울기 계산
self.optimizer.step()        # (3) 기울기로 가중치 업데이트
```

**핵심**: PyTorch는 기울기를 기본적으로 **누적**한다. `zero_grad()` 없으면 배치 1 기울기 + 배치 2 기울기 + ... 가 쌓여서 엉뚱한 방향으로 업데이트됨.

**rankerv1 실제 패턴**:
```python
self.optimizer.zero_grad()
outputs, ll_ntp_losses = self.model(ll_inputs=ll_inputs, rt_inputs=rt_inputs)
loss = ll_ntp_loss + ranker_loss + lambda_div * alpha_dcg_loss
loss.backward()
self.optimizer.step()
self.scheduler.step()   # lr 스케줄러는 step() 이후에 호출
```

**흔한 실수**: `zero_grad()` 누락 — loss가 이상하게 발산하거나 수렴이 안 됨.

---

### 5. `torch.no_grad()` — 추론 시 메모리/속도 최적화

**왜 쓰는지**: 학습 시 PyTorch는 `backward()` 계산을 위해 모든 연산을 기록함. 추론 시에는 불필요하므로 이 기록을 끔.

**효과**: 메모리 약 50% 절감, 속도 약 20~30% 향상

**두 가지 사용 패턴**:
```python
# 패턴 1: 컨텍스트 매니저
with torch.no_grad():
    output = model(x)

# 패턴 2: 데코레이터 (추론 전용 메서드)
@torch.no_grad()
def get_embeddings(self, xs):
    return self.encoder(xs)
```

**contentembv1에서 데코레이터 패턴**:
```python
@torch.no_grad()
def get_embeddings(self, xs): ...

@torch.no_grad()
def get_indices(self, xs, use_sk=False): ...
```

**흔한 실수**: 추론 루프에 `torch.no_grad()` 없이 돌리면 메모리가 OOM날 수 있음. 특히 배치 크기 크게 잡을 때.

---

## Part 2: MLflow 기본 구조

### 1. MLflow가 왜 필요한지

**없으면 생기는 문제**:
- 실험 파라미터와 결과 추적 불가 (어딘가 엑셀에 적어뒀다가 유실)
- "지금 프로덕션에 배포된 모델이 어떤 파라미터로 학습된 건지" 알 수 없음
- 모델 파일 이름 관리 지옥 (`model_final_v2_really_final.pth`)
- 재현 불가능 — 같은 결과를 다시 만들어내기 어려움

**MLflow가 해결하는 것**: 실험 파라미터, 메트릭, 모델 파일을 한곳에서 추적 + 모델 스테이지 관리

---

### 2. Experiment → Run → Artifact 계층 구조

```
Experiment (실험 그룹, 프로젝트 단위)
  └─ Run (단일 학습 실행, 타임스탬프로 구분)
       ├─ params    : lr=0.001, batch_size=64, epochs=10
       ├─ metrics   : loss=0.38, collision_rate=0.02
       └─ artifacts : model.pth, meta.pkl (실제 파일들)
```

**contentembv1에서**:
```python
mlf_logger = MLFlowLogger(
    experiment_name=self.model_name,   # Experiment 이름
    run_name="2026-03-30_14-00-00",    # Run 이름 (실행 시각)
)

# 하이퍼파라미터 기록
mlflow.log_params(self.config.as_dict()["model"]["kwargs"], run_id=self.run_id)
mlflow.log_params(self.config.as_dict()["train"], run_id=self.run_id)
```

---

### 3. Model Registry — stage 개념

```
None      → Staging    → Production    → Archived
(저장됨)     (검토중)      (서비스 중)      (이전 버전)
```

**contentembv1 학습 완료 후 자동 승격 로직**:
```python
# 방금 저장된 버전(stage="None")을 Production으로 올림
latest_version = int(
    self.mlf_client.get_latest_versions(name, stages=["None"])[0].version
)
self.mlf_client.transition_model_version_stage(
    name=name,
    version=latest_version,
    stage="Production",
    archive_existing_versions=True  # 기존 Production은 자동으로 Archived
)
```

**핵심 포인트**: `archive_existing_versions=True` 덕분에 항상 Production 모델은 1개만 유지됨.

---

### 4. contentembv1 전체 흐름: KFP 학습 → MLflow → KFP 추론

```
[KFP 학습 파이프라인]
BaseTrainer.train()
  └─ 모델 학습 (PyTorch)

BaseTrainer.save()
  ├─ mlflow.pytorch.log_model() → best_model/ 에 model.pth 저장
  ├─ mlflow.log_params()        → 하이퍼파라미터 기록
  └─ transition_model_version_stage("Production")


[KFP 추론 파이프라인]
BaseInferer.__init__()
  └─ get_latest_versions(stages=["Production"]) → run_id 획득

BaseInferer.load_model()
  └─ mlflow.artifacts.download_artifacts(f"runs:/{run_id}/best_model/data/model.pth")
     → torch.load(model_path)

BaseInferer.infer()
  └─ 임베딩 생성 → BQ/S3 저장
```

**느슨한 결합의 장점**: 추론 코드는 "Production 스테이지 모델"이라고만 물어보면 됨. 어떤 버전인지, 어느 run에서 저장됐는지 알 필요 없음. 학습 코드를 바꾸거나 새 모델을 등록해도 추론 코드는 수정 불필요.

**흔한 실수**: `get_latest_versions(stages=["Production"])` 결과가 없을 때 IndexError 발생 — 처음 배포 시 Production 모델이 없으면 추론 파이프라인이 깨짐. 초기화 시 예외 처리 필요.

---

## 요약

| 개념 | 한 줄 요약 |
|------|-----------|
| `nn.Module` | 가중치 자동 추적 — `model.parameters()`로 전체 수집 |
| `forward()` | 입력 → 출력 변환 경로 정의 |
| Dataset/DataLoader | 데이터 접근과 배치 로딩 분리 |
| `zero_grad/backward/step` | 가중치 업데이트 3단계, 순서 바꾸면 학습 망가짐 |
| `torch.no_grad()` | 추론 시 기울기 기록 끄기 — 메모리/속도 절감 |
| MLflow Experiment/Run | 실험 그룹 → 단일 실행 계층 구조 |
| Model Registry stage | None → Staging → Production 승격으로 배포 버전 관리 |
| KFP + MLflow 연동 | 학습 시 저장, 추론 시 "Production 모델" 로드로 느슨하게 연결 |
