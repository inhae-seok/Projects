# ReplicaSet과 Deployment revision — 어느 파드가 이번 배포인가

> 작성: 2026-08-28
> 계기: rankerv1 아티팩트 사고 복구 중, 서빙 파드를 재생성하며 ArgoCD에 RS가 4개 보여 판별이 필요했다
> 지형도 위치: `④ 워크로드` — [infra-map.md](./infra-map.md)
> 정리본: [배포 경로와 반영 확인 — "고쳤는데 반영이 안 될 때"](../docs/concepts/mlops_20261207_deploy-path-verification.md)

---

## 1. Deployment는 파드를 직접 만들지 않는다

3단 구조다.

```
Deployment   "이 템플릿의 파드를 1개.  버전 바뀌면 이렇게 교체해라"   ← 정책·전환 규칙
   └─ ReplicaSet   "템플릿 v3짜리 파드를 정확히 1개로 유지"          ← 버전 1개당 1개
        └─ Pod     실제 프로세스가 도는 실행 단위
```

| 객체 | 책임 | 우리 예 |
|------|------|---------|
| Deployment | 몇 개를 어떤 순서로 교체할지 | `personalized-recommendation-pipeline-dev` |
| **ReplicaSet** | **특정 파드 템플릿 한 버전**을 N개로 유지 | `...-dev-5c9b464bcf` |
| Pod | 컨테이너 실행 | `...-dev-5c9b464bcf-sjpqb` |

**ReplicaSet의 유일한 일은 "이 템플릿의 파드 개수를 N개로 맞추는 것"이다.** 파드가 죽거나 축출되면 같은 템플릿으로 새로 만든다. 버전 전환은 RS가 아니라 Deployment의 일이다.

---

## 2. revision = 파드 템플릿이 바뀐 횟수

Deployment의 파드 템플릿이 바뀔 때마다 **새 RS가 생기고 revision이 1 증가**한다.

템플릿이 바뀌는 경우:
- 이미지 태그 변경
- env·resources·volume 변경
- `kubectl rollout restart` — 템플릿에 `kubectl.kubernetes.io/restartedAt` 어노테이션을 심어 **일부러 템플릿을 바꾼다**

옛 RS는 **지우지 않고 `replicas=0`으로 남긴다.** 이게 `kubectl rollout undo`의 재료다.

### rev 1·2·3·4가 4개 있으면?

**그 Deployment가 지금까지 거친 4가지 버전이라는 뜻이다.** 그리고 **4개 모두가 필요하지는 않다.**

| | |
|---|---|
| 실제 서비스하는 것 | **최신 revision 1개뿐** (`replicas` > 0) |
| 나머지 | `replicas=0` 껍데기 — **롤백 이력** |
| 자원 소모 | 파드가 0개라 **CPU·메모리 0**. etcd 객체 하나 값 |
| 보관 개수 | `spec.revisionHistoryLimit` (기본 **10**). 넘으면 오래된 것부터 자동 삭제 |

**수동으로 지울 이유가 없다.** 지우면 그 시점으로 `rollout undo`가 불가능해질 뿐 얻는 게 없다.

```bash
kubectl -n <ns> rollout history deploy/<name>              # revision 목록
kubectl -n <ns> rollout undo deploy/<name> --to-revision=3 # 특정 버전으로 복귀
```

---

## 3. 파드 이름만 보고 RS를 알 수 있다

```
personalized-recommendation-pipeline-dev-5c9b464bcf-sjpqb
└────────── Deployment 이름 ──────────┘ └ 해시 ┘ └파드 접미사┘
                                        │
                                        └─ pod-template-hash = RS 이름의 접미사
```

가운데 해시가 **파드 템플릿의 해시**다. 같은 템플릿이면 같은 해시 → 같은 RS.

### 판별 규칙

| 관측 | 해석 |
|------|------|
| 해시가 **바뀌었다** | 새 revision — **배포가 일어났다** |
| 해시는 같고 **접미사만 바뀌었다** | 같은 RS가 채워 넣은 **대체 파드** (축출·노드 이동·crash) |

이번 사고에서 실제로 쓴 판별이다.

```
7dddcc5666  ← 8/13 이미지 배포 때 생성 (사고 문서에 기록된 RS)
5c9b464bcf  ← 8/28 rollout restart로 생성          ← 이번 것

...-5c9b464bcf-phw5h   1/1 Running → 메모리 축출
...-5c9b464bcf-sjpqb   같은 RS가 만든 대체 파드 → 1/1 (23초)
```

`phw5h`와 `sjpqb`가 **같은 해시**였기 때문에, `sjpqb`는 새 배포가 아니라 **축출된 파드의 대체**임을 로그만 보고 알 수 있었다.

---

## 4. 롤아웃이 끝났는지 확인하는 법

**최신 RS만 `DESIRED > 0`이면 완료**다. 둘 이상이 0이 아니면 진행 중이다.

```bash
kubectl -n <ns> get rs --sort-by=.metadata.creationTimestamp \
  -o custom-columns=NAME:.metadata.name,DESIRED:.spec.replicas,READY:.status.readyReplicas,REV:'.metadata.annotations.deployment\.kubernetes\.io/revision'
```

### ArgoCD에서

| 볼 곳 | 판정 |
|------|------|
| 헤더 `App Health` | `Healthy` = 정상 / `Progressing` = 롤아웃 중 / `Degraded` = 실패 |
| 리소스 트리 | **최신 RS 노드에만 Pod가 달려 있어야 한다** |
| Deployment > Live Manifest | `status.availableReplicas`, `conditions[Available]` |
| Events 탭 | `Evicted`·`Unhealthy` 재발 여부 |

Deployment의 Health는 `availableReplicas == desired`로 판정되고, available은 **readinessProbe 통과**가 조건이다.
→ 이 서빙 API는 `/ready`가 **랭커 초기화 실패 시 503**을 내므로, **ArgoCD가 Healthy면 랭커 초기화 성공이 증명된다.**
로그를 안 봐도 판정할 수 있는 지름길이다.

`Healthy`였다가 `Progressing`으로 되돌아가면 **축출→재생성이 반복**되는 것이다 (같은 RS 해시 + 다른 접미사).

---

## 5. 축출된 파드 잔해(`ContainerStatusUnknown`)

Evicted·Failed 파드는 **컨테이너가 이미 종료돼 CPU·메모리를 쓰지 않는다.** etcd 객체만 남는다.

- 자동으로 잘 지워지지 않는다 — GC 임계값(`--terminated-pod-gc-threshold`)이 기본 12,500이라 사실상 방치된다
- 남겨두면 축출 이력 추적에는 유용하지만, `kubectl logs deploy/...`가 `Found N pods`로 헷갈린다
- **삭제해도 안전하다.** RS가 desired 개수를 이미 채우고 있으면 새 파드를 만들지 않는다

```bash
kubectl -n <ns> delete pod <evicted-pod>
# 한 번에: 
kubectl -n <ns> delete pod --field-selector=status.phase=Failed
```

원인 조사(`describe`로 Events 확인)가 끝난 뒤에 지운다.

---

## 비유와 그 한계

RS는 "설계도 한 버전 전용 생산 라인"이고 Deployment는 라인 전환을 지휘하는 공장장이다.
**비유가 깨지는 지점**: 옛 생산 라인은 철거되지 않고 **가동 정지 상태로 남아** 되돌리기용으로 보관된다.

---

## 관련

- [infra-map.md](./infra-map.md) `④-1 파드 재시작과 Ready 판정` — readinessGate·ALB 등록까지의 2층 구조
- 사고 기록: [20260828_ops-error-rankerv1-artifact-schema-break.md](/Users/inhye.seok/projects/work-log/recommendation/output/20260828_ops-error-rankerv1-artifact-schema-break.md)
