# KFP 스텝 간 아티팩트 전달 — MinIO, file_outputs, MLflow, Airflow XCom 비교

> 정리일: 2026-12-07
> 원재료: [KFP 아티팩트 전달 메커니즘](../../mentor-notes/mlops_20260331_kfp-artifacts.md)

## 한 줄 요약

KFP는 스텝이 선언한 출력 파일을 클러스터 내부 오브젝트 스토리지(MinIO)에 자동으로 올리고, 다음 스텝 컨테이너에는 **로컬 파일 경로**로 내려준다. 그래서 스텝 코드는 저장소가 있다는 것을 몰라도 된다.

## 개념

### MinIO — 클러스터 안의 S3

S3와 같은 API를 쓰는 오브젝트 스토리지를 쿠버네티스 클러스터 내부에 띄운 것이다. KFP와 MLflow 모두 파일 저장 백엔드로 쓸 수 있다.

| 용어 | 누가 올리나 | 조회 |
|---|---|---|
| KFP artifact | KFP가 `file_outputs` 선언을 보고 자동 업로드·다운로드 | 파이프라인 실행 단위 |
| MLflow artifact | 코드가 `mlflow.log_artifact()` 등으로 직접 업로드 | 실험·run 단위 (MLflow UI) |

저장 위치가 같아도 **관리 주체가 다르다.**

### file_outputs → InputArgumentPath 흐름 (KFP v1 SDK)

```python
preprocess = op_preprocess(...)              # file_outputs={"raw_data": "emb.npy"}
train = op_train(
    dsl.InputArgumentPath(preprocess.outputs["raw_data"])
).after(preprocess)
```

1. 이전 스텝 컨테이너가 로컬에 파일을 만든다.
2. 스텝이 끝나면 KFP가 선언된 파일을 MinIO에 업로드한다.
3. `outputs["..."]`는 파일 자체가 아니라 **업로드된 위치에 대한 참조**다.
4. `InputArgumentPath`는 "다음 컨테이너 시작 전에 이 파일을 받아 경로를 CLI 인자로 넣어라"는 지시다.
5. 다음 스텝은 `--raw-data-path /tmp/.../emb.npy`처럼 로컬 경로만 받는다.

`.after()`는 실행 순서를 명시적으로 고정할 때 쓴다.

### 두 전달 방식이 섞이는 지점

- 전처리 → 학습: KFP artifact
- 학습 → 추론: 모델을 MLflow에 기록하고, 추론 스텝이 `run_id`로 직접 내려받기

한 파이프라인 안에서 두 방식이 함께 쓰일 수 있으니 **어느 산출물이 어느 경로로 오가는지** 따로 적어 두는 편이 좋다.

### Airflow XCom과 비교

| | Airflow | KFP |
|---|---|---|
| 설계 목적 | 범용 워크플로 오케스트레이션 | ML 파이프라인 특화 |
| 태스크 간 데이터 | XCom (메타데이터 DB에 저장 → 소용량만 현실적) | 파일 선언 + 오브젝트 스토리지 (대용량 가능) |
| 대용량 전달 | S3 경로를 직접 쓰고 읽는 코드를 작성 | 선언으로 자동 처리 |

Airflow에서는 보통 태그·경로 같은 짧은 값만 XCom으로 넘기고, 실제 데이터는 오브젝트 스토리지를 거친다. KFP의 파일 선언은 이 과정을 추상화한 것이다.

## 언제 쓰나 / 함정

- **MinIO에는 기본 TTL이 없다.** 버킷 lifecycle 정책을 따로 설정하지 않으면 정기 실행마다 아티팩트가 계속 쌓인다.

  ```json
  {"Rules": [{"Expiration": {"Days": 30}, "Filter": {"Prefix": "artifacts/"}, "Status": "Enabled"}]}
  ```

- **`set_ttl_seconds_after_finished`는 파일 TTL이 아니다.** 완료된 Workflow 같은 **K8s 리소스**를 지우는 설정이고, 스토리지에 올라간 파일과는 무관하다.
- 파일을 선언하지 않고 컨테이너 로컬에만 쓰면 다음 스텝에서 보이지 않는다. 스텝마다 컨테이너가 새로 뜨기 때문이다.

## 우리 사례

- 콘텐츠 임베딩 KFP 파이프라인: 전처리 → 학습은 KFP artifact, 학습 → 추론은 MLflow를 거쳐 두 방식이 섞여 있었고, Workflow TTL을 파일 TTL로 오해하기 쉬운 설정이 있었다. → [원본](../../mentor-notes/mlops_20260331_kfp-artifacts.md)
