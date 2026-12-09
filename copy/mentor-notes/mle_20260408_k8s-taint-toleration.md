# Kubernetes Taint & Toleration

> 등록일: 2026-04-08
> 분류: mle-기초
> 실무 맥락: kurly-dsd-category-top-products DAG가 전용 노드에 격리되어 있던 이유를 MLE로부터 질의받아 확인
> 정리본: [K8s 노드 배치(Taint·Toleration·Affinity)와 GPU 실행 환경 4계층](../docs/concepts/mle_20261207_k8s-scheduling-gpu.md)

---

## 핵심 개념

**Taint**: 노드에 설정하는 "이 노드는 특정 Pod만 받겠다"는 표식
**Toleration**: Pod에 설정하는 "나는 이 Taint가 있는 노드에 올라갈 수 있다"는 허용

→ Taint + Toleration이 **둘 다** 매칭되어야 Pod가 해당 노드에 스케줄링됨

---

## 동작 구조

```
Node (taint 설정)              Pod (toleration 설정)
┌─────────────────────┐        ┌──────────────────────────┐
│ taint:              │ ←매칭→ │ tolerations:             │
│   key: category     │        │   key: category          │
│   -top-products     │        │     -top-products        │
│   effect: NoSchedule│        │   effect: NoSchedule     │
└─────────────────────┘        └──────────────────────────┘
  이 taint가 없는 Pod는
  이 노드에 스케줄링 불가
```

**effect 종류:**
| effect | 동작 |
|--------|------|
| `NoSchedule` | toleration 없는 Pod는 스케줄링 금지 (기존 Pod는 유지) |
| `PreferNoSchedule` | 가급적 스케줄링 안 하지만 강제는 아님 |
| `NoExecute` | 기존에 올라와 있던 Pod까지 퇴출 |

---

## 실무 코드 (kurly-dsd-category-top-products)

```python
# airflow/dags/utils/dag_config.py

# affinity: category-top-products 라벨이 true인 노드에만 스케줄링
affinity = k8s.V1Affinity(
    node_affinity=k8s.V1NodeAffinity(
        required_during_scheduling_ignored_during_execution=k8s.V1NodeSelector(
            node_selector_terms=[k8s.V1NodeSelectorTerm(
                match_expressions=[
                    k8s.V1NodeSelectorRequirement(
                        key="category-top-products",
                        operator="In",
                        values=["true"]),
                ]
            )]
        )
    )
)

# toleration: NoSchedule taint가 있는 노드에 올라갈 수 있도록 허용
tolerations = [
    k8s.V1Toleration(
        key="category-top-products",
        operator="Exists",
        effect="NoSchedule"
    )
]
```

---

## 실무에서 왜 쓰는가

| 목적 | 설명 |
|------|------|
| **노드 격리** | 특정 워크로드만 전용 노드에 올리고 싶을 때 |
| **GPU 노드 보호** | GPU 노드에 CPU 작업이 올라오지 않도록 차단 |
| **고메모리 작업 분리** | 메모리 집약적 Pod(60Gi 등)를 전용 노드에 격리 |

---

## 리소스 낭비 문제

Taint로 전용 노드를 격리하면 **DAG 미실행 시간에 노드가 놀게 됨**.

category-top-products 사례:
- 최대 CPU 사용률: **18.79%**
- 최대 메모리 사용률: **4.06%**

→ MLE가 taint 제거 후 노드 공유를 제안 (비용 절감 목적)
→ 제거 시 `dag_config.py`의 `affinity` + `tolerations` 삭제 필요

---

## 확인 질문

1. Taint만 설정하고 Toleration이 없으면 어떻게 되는가?
2. `NoSchedule`과 `NoExecute`의 차이는 무엇이고, 언제 `NoExecute`를 써야 하는가?
