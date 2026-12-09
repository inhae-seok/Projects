# Hugging Face 모델 리비전 고정과 외부 의존 관리

> 계기: contentembv2 배치(2026-11-22)가 HF 저장소 변경 한 번에 로드 실패.
> 같은 문제를 가진 contentembv1도 함께 수정했다 (PR #163).
> 정리본: [외부 모델 의존 관리 — Hugging Face 리비전 고정과 런타임 외부 의존 제거](../docs/concepts/mlops_20261207_external-model-dependency-pinning.md)

---

## 1. 계기 사례 (2026-11-22)

- 환경: Airflow KPO, `transformers==4.46.3`, Python 3.8
- 호출: `AutoModel.from_pretrained('Alibaba-NLP/gte-multilingual-base', trust_remote_code=True)`
- 실패: `ValueError` (model type을 인식하지 못함)

**원인은 모델 저장소 쪽 변경이었다.**

| 항목 | 이전 | 이후 (2026-11-21 커밋 `6dde5e2` "Add native Transformers config") |
|---|---|---|
| `config.json`의 `model_type` | `new` | `gte` |
| `auto_map` | 있음 (원격 코드 `Alibaba-NLP/new-impl` 지정) | 제거 |

- `gte`는 transformers 5.x에 내장된 native 타입이다. 구버전 transformers는 이 타입을 몰라서 실패한다.
- 가중치·토크나이저 파일의 해시는 동일했다. 바뀐 것은 설정 파일의 해석 방식뿐이다.

**조치**
- `revision='9bbca17d9273fd0d03d5725c7a4b0f6b45142062'`(변경 직전 커밋)로 고정
- `EmbedArgs.plm_revision`으로 관리해 **checkpoint와 한 쌍**으로 움직이게 함
- contentembv1도 같은 패턴으로 수정

---

## 2. 개념

**HF Model Hub 저장소는 git 저장소다.** 모델 저장소에는 semver 릴리스 관행이 거의 없고, `main`은 항상 최신 커밋을 가리킨다. 그래서 "특정 시점의 모델"을 고정하는 수단은 **커밋 해시(revision)** 가 된다.

- **Spaces**(데모 앱 호스팅)와 **Model Hub**(모델 저장소)는 다르다. 모델 저장소는 배포 단위가 아니라 **버전이 계속 변하는 데이터**로 보는 편이 맞다.
- transformers 경고문도 특정 revision 고정을 권장한다.

**`trust_remote_code=True`는 두 번째 외부 의존을 만든다.** `auto_map`이 가리키는 원격 코드는 **별도 저장소**(이 사례의 `new-impl`)에 있다. 모델 저장소의 `revision`은 이 코드를 고정하지 않는다. 원격 코드 버전은 `code_revision`으로 따로 고정해야 한다.

---

## 3. 외부 의존을 다루는 방식 비교

| 방식 | 장점 | 한계 | 적합한 단계 |
|---|---|---|---|
| ① revision 해시 고정 | 가볍고 즉시 적용 | 런타임에 HF 접속이 남는다. 저장소 삭제·장애·rate limit에 취약 | 실험 |
| ② 내부 저장소 미러링 (S3·MLflow 레지스트리) | 로컬 경로로 로드 + `HF_HUB_OFFLINE=1`. 외부 의존이 사라진다 | 미러링 파이프라인을 직접 운영해야 한다 | **운영 배치·서빙 (표준)** |
| ③ Docker 이미지에 포함 | 재현성이 높다 | 이미지가 약 600MB 커진다. 모델 교체 시 재빌드가 필요하다 | 운영 (모델이 자주 안 바뀔 때) |
| ④ 사내 프록시 (Nexus/Artifactory HF proxy) | 외부 접속 없이 HF 경로를 그대로 쓸 수 있다 | 프록시 설정·캐시 정책을 따로 관리해야 한다 | 사내 망 제약이 있을 때 |

**정리:** 실험 단계에서는 ①로 충분하다. 운영 배치·서빙에서는 ②나 ③으로 **런타임 외부 의존을 제거**하는 것이 일반적이다. ①만으로는 "버전이 고정됐다"는 것만 보장하고 "외부 접속이 없다"는 것은 보장하지 않는다.

---

## 4. 체크리스트

- [ ] `from_pretrained` 호출마다 `revision`이 있는가
- [ ] `trust_remote_code=True`면 원격 코드 저장소도 `code_revision`으로 고정했는가
- [ ] 운영 런타임이 실행 중에 외부 네트워크(HF Hub)에 의존하는가 → 의존한다면 ②나 ③으로 옮길 대상이다
- [ ] 모델 checkpoint와 revision을 한 쌍으로 기록했는가 (별도 변수로 흩어지면 어긋난다)
- [ ] 라이브러리 버전 고정과 모델 리비전 고정은 **별개**다. `requirements`에 `transformers==4.46.3`을 핀해도 모델 저장소의 변경은 막지 못한다

---

## 미확인

| 항목 | 확인 방법 |
|---|---|
| 원격 코드 저장소 `Alibaba-NLP/new-impl`의 현재 상태 (새 config 전환과 함께 변경됐는지) | 저장소 커밋 이력 조회 |
| `code_revision` 사용 시 지원 버전 (4.46.3 기준 동작) | transformers 소스 확인 |
