# KPO 로그 스트림 감시 메커니즘과 TLS Idle 단절

> 정리본: [KPO 장기 실행 배치의 단절과 재실행](../docs/concepts/airflow_20261207_kpo-long-running-batch.md)

## 발단 사례

**2026-07-20 twotower daily train 실패**
- 실행 시간: 9시간 (Epoch 8/20 지점에서 중단)
- Airflow 로그: `[base] None` 메시지 5분 간격 반복 출력
- **학습 상태**: Loss 정상 수렴 (5.08 → 5.05 → 5.03)
- **전주 비교**: 동일 코드로 17시간(20 epoch) 완주 → 알고리즘 문제 아님
- **결론**: 인프라 계층 문제로 추정

---

## isatty / tty 개념

### 정의
`sys.stdout.isatty()` = "내 stdout이 대화형 터미널(tty, teletypewriter)에 연결됐는가?"

### 반환값 정의
- **True**: 대화형 터미널에 직접 연결 (예: `python x.py`)
- **False**: 파이프 또는 파일로 리다이렉트 (예: `python x.py > log.txt`, `python x.py | grep`)

### 관용구의 의도
```python
tqdm(..., disable=not sys.stdout.isatty())
```

이 패턴은 tqdm 라이브러리의 프로그레스바 특성에서 비롯됨:
- tqdm은 캐리지 리턴(`\r`)으로 한 줄을 반복 덮어쓰며 진행률 갱신
- 터미널 환경에서는 의도한 동작 (한 줄 갱신)
- 파이프/로그 파일 환경에서는 `\r`이 실제 라인으로 저장되어 수천 줄의 로그 오염 발생
- 따라서 "터미널이 아니면 프로그레스바를 끈다"는 관용구는 합리적

**하지만 함정 존재**: 대체 로그를 함께 출력하지 않으면 non-tty 환경에서 완전히 묵음 → 감시 메커니즘이 무동작 상태로 진입

---

## 근본 원인: tqdm disable과 KPO 감시 메커니즘의 상호작용

### KPO의 로그 감시 구조
```
KPO (get_logs=True)
  ↓
read_namespaced_pod_log(follow=True)  ← 로그 스트리밍을 위한 HTTP 연결
  ↓
kubelet이 pod stdout을 파이프로 캡처
```

**중요**: KPO의 로그 follow와 pod 완료 감시가 **동일한 HTTP 연결**에 묶여 있음.

### twotower train 코드의 동작
1. `tqdm(..., disable=not sys.stdout.isatty())`에서 isatty() = False (KPO 파이프 환경)
2. tqdm 프로그레스바 비활성화
3. **그런데 대체 로그 출력 없음** → pod stdout은 완전 묵음 상태
4. 배치 루프 1회 소요 시간: ~57분 / 배치당 stdout 플러시 없음

### 결과: 로그 스트림의 idle 단절
```
stdin/stdout 파이프: 57분 동안 아무 데이터도 흐르지 않음
  ↓
중간 네트워크 계층(k8s API server ↔ konnectivity ↔ ELB)의 idle timeout 발생
  ↓
HTTP 연결 자동 종료 (예외 발생)
  ↓
KPO가 로그 스트림 EOF/예외로 pod 완료로 오판
  ↓
task failed로 마킹
```

---

## KPO 로그 감시 메커니즘의 핵심 (Deep Dive)

### 로그 스트림과 pod 감시의 관계
KPO는 `get_logs=True`일 때:
- `read_namespaced_pod_log(follow=True)`로 pod 로그를 실시간 스트리밍
- **로그 follow가 정상 종료(EOF)되거나 예외로 끊기면** pod 완료로 판단
- 실제 pod 최종 상태(exit code) 확인 전에 로그 감시가 깨지면 감시 결과는 신뢰할 수 없음

### "5분 로그 없으면 실패" 설정의 오해
**중요**: KPO 자체에는 "N분 로그 없으면 실패"라는 명시적 임계값이 **없다**.

- `[base] None`이 5분 간격으로 나타나는 것은 pod_manager의 **polling 주기일 뿐**
- 실제 실패 트리거는 "로그 스트림 HTTP 연결이 idle timeout으로 단절되었을 때"
- idle timeout 기한은 **KPO가 아니라 중간 네트워크 계층**(k8s API server ↔ konnectivity ↔ ELB)이 결정
- 환경마다 다름 (흔히 60초 ~ 수분)
- "5분=실패"는 우리 클러스터에서의 **관측값일 뿐** 보편 규칙 아님

### Idle 연결이 단절되는 이유 (네트워크 표준 동작)
NAT, LB, 프록시 등 중간 네트워크 장비는:
- conntrack(연결 추적) 리소스 회수를 위해 트래픽이 없는 연결을 자동 회수
- "keep-alive가 없으면 연결을 닫는다"는 표준 동작
- `kubectl logs -f`도 오래 두면 같은 이유로 끊김
- **keep-alive 출력이 정석**

---

## 결정적 관찰: 이번 사건의 핵심 증거

### 현상
`[base] None`이 **5분 간격으로 찍혀 있었는데도** 로그 스트림이 끊김.

### 의미
- `[base] None`은 **pod_manager 자체 로그** (KPO 메타 감시)
- 이것은 **컨테이너 stdout 스트림에는 데이터가 안 흐름**을 의미
- 5분 주기의 pod_manager 활동만으로는 **TLS idle timeout 유지에 불충분**했다는 실측 증거

### 결론
- "5분이니 3~4분이면 충분"이라는 가정은 **이 사건이 이미 반증**
- 중요한 것은 "폴링 주기가 아니라 실제 데이터 흐름"
- 컨테이너 stdout에 30초 단위의 **실제 로그 데이터가 지속적으로 흘러야** idle timeout을 회피

---

## 대응 전략 (3가지 레이어)

| 레이어 | 방법 | 장점 | 단점 |
|--------|------|------|------|
| **애플리케이션** | 배치 루프에 주기적(30초) 로그 출력 | 가장 확실, 저비용, 정석, 구현 간단 | 로그량 미미한 증가 |
| **KPO 설정** | `get_logs=False` 설정 | 문제 원천 소멸 | 실시간 로그를 Airflow UI에서 못 봄 |
| **KPO 라이브러리** | provider 버전 업그레이드 | 신버전은 재연결 시도 로직 추가 (환경 의존) | 버전 호환성 검증 필요 |
| **인프라** | 중간 프록시/LB idle timeout 상향 | 근본 해결 | 공용 인프라라 손대기 어려움, 다른 서비스 영향 |

### 채택 방침
**애플리케이션 30초 로그 출력 + tqdm 유지**
- `get_logs=False`는 디버깅 손실이 커서 부차적 선택지
- 인프라는 팀 소관 밖

---

## 구현 및 재실행 원칙

### 1. 배치 루프 로그 추가
```python
import time

last_log_t = time.time()

for i, batch in enumerate(dataloader):
    # ... 배치 처리
    
    # 30초마다 진도 로그 출력
    if time.time() - last_log_t >= 30:
        logger.info(f"Epoch {epoch}: batch {i}/{total_batches}, loss={loss:.4f}")
        last_log_t = time.time()
```

### 2. 건수 기반 로그 금지
- ❌ `if i % 100 == 0: logger.info(...)` (배치 느리면 30초 초과 묵음)
- ✅ 시간 기반만 사용 (배치 속도 무관)

### 3. 로그량 영향도
- epoch당 로그 줄 수: ~114줄
- 20 epoch × 114줄 = ~2,300줄
- 무시할 양 → 로그량은 목적이 아니라 **연결 keep-alive가 목적**
- 따라서 촘촘한 쪽이 유리

### 4. 재실행 절차
```bash
# 1단계: 실패 원인 분석
# - Airflow 로그에서 로그 스트림 끊김 확인
# - KubePodNotReady 또는 로그 stream closed 에러 확인

# 2단계: task clear 금지 ⚠️
# - task clear는 sinceSeconds 누적으로 더 빨리 재실패
# - 새 DAG run으로 실행 권장

# 3단계: Orphan pod 복구 (필요 시)
# - pod가 아직 Running 상태면 Mark Success로 복구
kubectl get pods -n airflowx | grep {pod_name}
# Running이면:
kubectl logs -n airflowx {pod_name}  # 실제 완료됐나 확인
# 완주했으면: Airflow UI에서 "Mark Success" 선택
```

---

## How to Apply (기술 빚 관리)

### 즉시 적용 (이번 사건 방지)
다른 모델의 train/infer 루프에서 같은 패턴 발견 시:
```python
# 위험한 패턴
from tqdm import tqdm
import sys

for data in tqdm(dataloader, disable=not sys.stdout.isatty()):
    # 로그 출력 없음 → KPO에서 묵음 → TLS 단절
    process(data)
```

### 수정 패턴
```python
import logging
import time
from tqdm import tqdm
import sys

logger = logging.getLogger(__name__)
last_log_t = time.time()

for i, data in enumerate(tqdm(dataloader, disable=not sys.stdout.isatty())):
    process(data)
    
    # 30초마다 keep-alive 로그
    if time.time() - last_log_t >= 30:
        logger.info(f"Processing batch {i}")
        last_log_t = time.time()
```

### 모델별 체크리스트
- [ ] collabembv1 train/infer 루프 검토
- [ ] contentembv1 train/infer 루프 검토
- [ ] rerankerv1 train/infer 루프 검토
- [ ] 신규 모델 추가 시 30초 로그 기본 포함

---

## 관련 PR & 티켓
- **PR**: `fix/twotower-train-log`
- **Jira**: DSD-1317 (twotower 운영 배포)
- **참고**: `reference_kpo_log_stream_alarm.md` (메모리)

---

## Key Takeaways

1. **isatty() 관용구는 로그 오염 방지용이지, 완전 비활성화 지시가 아님**
   - non-tty 환경(KPO 포함)에서도 keep-alive 로그는 필수

2. **KPO 로그 감시와 pod 완료는 동일 HTTP 연결에 묶여 있음**
   - 로그 스트림 끊김 = pod 완료 오판 → "watcher 오판"이라 부름

3. **"5분 로그 없으면 실패"는 KPO 규칙이 아니라 관측값**
   - 실제 실패 트리거는 idle timeout (네트워크 계층 결정, 환경 의존)

4. **해결책은 대응 레이어에 따라 트레이드오프 존재**
   - 애플리케이션 30초 로그: 정석, 저비용, 구현 간단
   - 인프라 조정: 효과적이나 팀 소관 범위 밖

5. **시간 기반 로그만 사용 (건수 기반 금지)**
   - 배치 처리 시간이 가변적이면 건수 기반은 목적 불달성
