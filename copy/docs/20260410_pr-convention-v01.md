> 작성일: 2026-04-10
> 참고 레포: promotion-generator, recsys-platform, braze, recommendation-model-hub, demand-forecast, feature-store, search-collection-recommend (최근 9개월 이력)

## 목차

1. [코드 리뷰 하한선](#1-코드-리뷰-하한선)
2. [리뷰 응답 SLA](#2-리뷰-응답-sla)
3. [예외 범위 (리뷰 없이 머지 가능)](#3-예외-범위-리뷰-없이-머지-가능)
4. [컨벤션 v0.1 즉시 합의 항목](#4-컨벤션-v01-즉시-합의-항목)
5. [이력 기반 보완 사항](#5-이력-기반-보완-사항)
6. [전체 이력 분석 추가 발견 사항](#6-전체-이력-분석-추가-발견-사항)
7. [이슈 / 미확인 사항](#이슈--미확인-사항)
8. [개선 백로그](#개선-백로그)

---

## 1. 코드 리뷰 하한선

아래 조건 중 하나라도 미충족 시 머지 차단.

| 구분 | 조건 | 기준 |
|------|------|------|
| 프로세스 | 승인 수 | 최소 1명 |
| 프로세스 | 리뷰어 구성 | 코드 오너(필수) + 프로젝트 관련자 |
| 프로세스 | CI | 모든 파이프라인 통과 필수 |
| 프로세스 | 검증 결과 PR 기입 | 테스트 방법·결과 기입 필수. 테스트 불가 시 사유 명시 |
| 코드 품질 | DSD 코드 리뷰 체크리스트 MUST 항목 전체 통과 | 보안·PII·테스트·버그·API 계약 |
| 코드 품질 | 환경 미분리 없음 | dev BQ 테이블·Redis key를 prod에서 참조하지 않을 것 |

테스트 방법은 작성자가 변경 내용에 맞게 자체 정의.

**테스트 방법 예시 (레포별)**

| 유형 | 로컬 | dev |
|------|------|-----|
| DAG 변경 | DAG 파싱 확인, 로컬 task 실행 | DAG trigger 후 로그 확인 |
| BQ 쿼리 변경 | 샘플 쿼리 결과 확인 | dev 테이블 적재 결과 확인 |
| 피처 스토어 변경 | 로컬 materialize 실행 | dev Redis/BQ 값 검증 |
| 모델 코드 변경 | unit test 실행, 샘플 추론 확인 | dev 서빙 엔드포인트 응답 확인 |
| API 변경 | 로컬 서버 기동 후 curl/postman 확인 | dev API 호출 결과 확인 |

---

### 1-1. 머지 전략 (참고)

- 기본: squash merge
- merge commit: PR 작성자가 본문에 명시한 경우에만 허용
- feature 브랜치 삭제 시점: main 머지 후

> GitHub 설정: `Settings → General → Pull Requests`에서 "Allow squash merging" default 지정. "Allow merge commits" 체크 유지(명시 허용), "Allow rebase merging" 체크 해제 권장.

### 1-2. 리뷰어 행동 원칙 (참고)

- **문제 + 해결책 세트**: 이슈 지적 시 반드시 수정 방향 또는 코드 예시 함께 제시
- **긍정 피드백 포함**: 잘 작성된 부분은 명시적으로 언급
- **왜 문제인지 설명**: "이렇게 바꿔라"가 아니라 "이 패턴이 왜 위험한지"까지 설명
- **건설적 어조**: 코드를 비판하되 작성자를 비판하지 않음
- **리뷰 코멘트 분류**: `[MUST]` / `[SHOULD]` / `[NIT]` prefix로 머지 블로킹 여부 명확화

### 1-3. 리뷰 문화 가이드

#### LGTM 단독 승인

- `LGTM` 코멘트만으로 승인 처리 불가. 최소 조건: **변경 목적 이해 확인** + **MUST 항목 체크** 완료 후 승인
- 허용 예외: `.md`/`.txt` 파일만 변경된 PR, 단순 오타 수정 (코드 변경 없는 경우)
- 체크리스트 항목을 확인했다면 승인 코멘트에 간략히 명시 권장: "로직 확인, 테스트 결과 확인 완료"

#### AI 리뷰 활용

- AI 리뷰(Claude Code, GitHub Copilot 등) **보조 도구로 허용**, 메인 리뷰어 대체 불가
- AI 리뷰 결과를 가공 없이 PR 코멘트로 붙여넣기 금지 (리뷰로 인정 안 됨)
- 권장 활용 방식: 승인 전 자가 점검 보조, 보안·타입 오류 사전 탐지, 코드 스타일 1차 확인

---

### 1-4. 의견 불일치 처리

리뷰어와 리뷰이가 동의하지 않을 경우, 아래 절차를 따른다.

#### 기본 원칙

- `[MUST]` / `[SHOULD]` / `[NIT]` 분류가 우선순위 기준
  - `[NIT]`: 현 PR에서 반영 안 해도 머지 가능. 리뷰이 재량
  - `[SHOULD]`: 반영 여부 리뷰이가 결정. **미반영 시 이유를 코멘트로 답변 필수**
  - `[MUST]`: 반드시 반영 또는 리뷰어와 재논의 후 합의 필요
- 코드 수정 없이 답변만으로도 코멘트 해소 가능. 리뷰어가 답변 확인 후 수용 또는 재논의

#### 불일치 해소 절차

1. **작성자**: 동의하지 않을 경우 코드를 바꾸기 전에 이유를 코멘트로 작성
2. **리뷰어**: 답변 확인 후 수용(`resolved`) 또는 재논의 요청
3. **3회 이상 평행선**: 팀 채널에 스레드 공유 또는 제3 리뷰어 지정해 판단 위임
4. **시간 압박 시**: `[MUST]`만 처리 후 머지, 나머지는 후속 티켓으로 등록 후 비고에 링크

> **원칙**: 리뷰이는 "일단 다 반영"하지 않아도 된다. 리뷰어는 "내 제안이 틀릴 수 있다"는 전제로 논의한다.

---

## 2. 리뷰 응답 SLA

| 항목 | 기한 | 초기 응답 범위 |
|------|------| ------------------ |
| 초기 응답 | 1 영업일 이내 |  승인 또는 코멘트. 확인(👀) 반응만으로는 미충족 |
| 최종 승인 | 3 영업일 이내 | |

**건의**: PR 알림 슬랙 채널 운영 — PR 생성 시 자동 알림 + SLA 초과 미응답 PR 리마인드. GitHub → Slack 연동으로 구현 가능.

---

## 3. 예외 범위 (리뷰 없이 머지 가능)

| 예외 유형 | 조건 | 사후 조치 |
|----------|------|---------|
| `experiment/*` 브랜치 | develop/feature로만 머지 (main 직접 X) | 성공 → `feature/` 전환 후 정식 PR. 실패/보류 → 결과 커밋 후 브랜치 삭제. 수명 최대 30일 |
| 문서만 변경 | `.md`/`.txt` 파일만, `docs/*` 브랜치 | — |
| 긴급 핫픽스 | `hotfix/*` + 온콜 담당자 구두 확인 | develop 역머지 필수. 48h 이내 사후 리뷰 필수 |

---

## 4. 컨벤션 v0.1 즉시 합의 항목

### PR 템플릿

```markdown
## Summary
<!-- 변경 목적 1-3줄. 왜 이 변경이 필요한가 -->

## Changes
<!-- 커밋 단위로 작성. 리뷰어가 변경 흐름을 순서대로 파악할 수 있도록 -->
- feat: ...
- fix: ...

## Test
**검증 환경**: 로컬 / dev  <!-- 해당 항목 선택 -->

**테스트 방법 및 결과**:
<!-- 어떻게 검증했고, 결과가 어땠는지 직접 기술 -->
<!-- 테스트 불가 시: 불가능한 이유 명시 -->

<!-- 관련 이슈: closes DSD-XXX -->
<!-- 스크린샷/로그: 있으면 첨부 -->
```

### 커밋 메시지 형식

```
<type>(<scope>): <description>

[body]
[footer]
```

| 입력값 | 설명 |
|--------|------|
| `type` | 변경 성격. 아래 type 목록에서 선택 |
| `scope` | 변경 영역 또는 Jira 티켓. 선택 사항 |
| `description` | 변경 내용 한 줄 요약. 50자 이내, 소문자 시작, 마침표 없음. 한국어 허용 (팀 합의 필요) |
| `body` | 변경 이유(Why) 중심. 복잡한 변경에만 작성. 72자 줄바꿈 |
| `footer` | `BREAKING CHANGE:` 또는 `Refs: DSD-XXX` |

**type 목록**

| type | 용도 |
|------|------|
| `feat` | 새 기능 |
| `fix` | 버그 수정 |
| `refactor` | 로직 변경 없는 개선 |
| `test` | 테스트 추가/수정 |
| `docs` | 문서 변경 |
| `chore` | 빌드, CI, 패키지 관리 |
| `perf` | 성능 개선 |
| `experiment` | ML 실험 관련 |

비표준 type 사용 시 대체 기준: `update/change/cleanup` → `refactor` 또는 `chore` / `add` → `feat` / `trigger/ci` → `chore(ci)` / `merge` → 불필요 (squash merge 시 자동 생략) / `debug/temp` → PR 전 squash

**scope** (선택 사항. 사용 시 아래 기준으로 통일)

| scope | 용도 |
|-------|------|
| `(DSD-XXX)` | Jira 티켓 연결 |
| `(ci)` | GitHub Actions workflow 변경 |
| `(dag)` | Airflow DAG 변경 |
| `(model)` | ML 모델 코드 변경 |
| `(api)` | API 엔드포인트 변경 |

**규칙**:
- `feat`, `fix` type은 Jira 티켓 연결 필수. `feat(DSD-819): ...` 형식 권장 (`[DSD-XXX]` prefix 방식 지양)
- PR 오픈 전 중간 수정 커밋은 기능 단위로 정리 (머지 시점 squash와 별개 — 리뷰어 코드 이해·이력 관리 목적)
- `temp`, `debug`, `trigger`, 단일 알파벳 등 임시 커밋은 PR 오픈 전 squash 필수. CI 재실행은 `gh workflow run` 사용
- Revert 시 사유 명시. 근본 원인 fix는 별도 PR로 생성

**예시**:
```
feat(DSD-984): add postgres fallback for materialization

Redis 장애 시 postgres로 자동 전환하는 fallback 로직 추가.
기존 Redis-only 구조에서 장애 전파 위험이 있어 이중화 적용.

Refs: DSD-984
```
```
fix: correct null handling in feature pipeline

upstream에서 null이 유입될 경우 pipeline이 중단되는 버그 수정.
```
```
chore(ci): remove deprecated Docker buildx step
```

### 브랜치 네이밍

| 유형 | 패턴 | 예시 |
|------|------|------|
| 기능 개발 | `feature/<ticket-id>-<description>` | `feature/DSD-984-materialize-postgres-fallback` |
| 버그 수정 | `fix/<description>` | `fix/dag-retries` |
| 긴급 핫픽스 | `hotfix/<description>` | `hotfix/modif-content-logic` |
| ML 실험 | `experiment/<name>` | `experiment/r-kmeans-sid-v1` |
| 리팩토링 | `refactor/<description>` | `refactor/feature-store-client` |
| 문서 | `docs/<description>` | `docs/rankerv1-architecture` |

**규칙**: 개인 이름 기반 브랜치 금지 (`ar_haeun`, `devwangsoo` 등). UPPER_CASE·언더스코어 금지, 하이픈으로 구분.

### PR 리뷰 체크리스트

PR 작성자와 리뷰어 모두 머지 전 확인.

**공통**
- [ ] 테스트 커버리지 확인 (핵심 경로 100%, 전체 80% 이상)
- [ ] 문서 업데이트 필요 여부 (README, API 문서, 아키텍처 다이어그램)
- [ ] 마이그레이션 스크립트 확인 (스키마 변경 시)
- [ ] PEP8 / Black 포맷팅 준수
- [ ] 타입 힌트 적절성
- [ ] 에러 핸들링 (외부 API, BQ, Redis 호출)
- [ ] 하드코딩된 값 없음 (매직 넘버, 크레덴셜)

**DS/ML 특화**
- [ ] `random_seed` 고정
- [ ] 데이터 누수 가능성 검토 (피처 기간, train/test 분리)
- [ ] 메모리 효율성 (대용량 데이터 전체 로드 여부)
- [ ] 재현성 확보 (패키지 버전 고정, 환경 명시)
- [ ] 로깅 적절성 (DAG/모델 주요 단계)
- [ ] 모듈화 수준 (함수 50줄, 파일 800줄 이내)

---

## 5. 이력 기반 보완 사항

실제 git 이력(최근 6개월)에서 발견한 패턴과 갭.

### 5-1. 커밋 메시지 불일치 (실제 vs 컨벤션)

| 레포 | 실제 패턴 | 갭 |
|------|---------|------|
| promotion-generator | `[DSD-819] feat:`, `fix:`, `update:` | 티켓 위치 불일치, `update` type 미정의 |
| recsys-platform | `fix:`, `feat:`, `merge:`, `debug:` | `merge:`, `debug:` type 미정의 |
| braze | 한국어 메시지, prefix 없음 | 컨벤션 미적용 상태 |


### 5-2. 브랜치 네이밍 불일치

| 실제 브랜치 | 문제 | 권장 |
|-----------|------|------|
| `LL_emb_batch`, `contentembv1`, `rankerv1` | prefix 없음, UPPER_CASE | `experiment/ll-emb-batch` |
| `ar_haeun`, `devwangsoo`, `dev_dooun` | 개인 이름 기반, prefix 없음 | `feature/<ticket>-<desc>` |
| `cursor/identified-system-issues-761b` | AI 생성 브랜치 | `fix/<desc>` 또는 `experiment/<desc>` |


### 5-3. fix 커밋 반복 (PR 후 연속 push)

recsys-platform에서 1개 feature PR(DSD-984)에 fix: 커밋 20개 이상 연속 발생.

```
fix: add container_resources
fix: increase memory limit to 16Gi
fix: increase memory limit to 64Gi
fix: add dedicated node_selector
fix: add karpenter annotation
```

**원인**: 인프라 파라미터 튜닝을 push-then-verify 방식으로 진행.

### 5-4. 미정의 핫픽스 프로세스

`hotfix/modif-content-logic` 브랜치가 존재하나 컨벤션 미정의 상태.


### 5-5. 리뷰 카테고리 (실제 사용 중)

recsys-platform 이력에서 발견: `refactor: apply PR review feedback (RESILIENCE, OPERATION, STYLE)`

팀이 이미 암묵적으로 사용하는 리뷰 분류:

| 카테고리 | 설명 |
|---------|------|
| `RESILIENCE` | 장애 복구·안정성 관련 |
| `OPERATION` | 운영·모니터링 관련 |
| `STYLE` | 코드 스타일·가독성 |


---

## 6. 전체 이력 분석 추가 발견 사항

7개 레포(9개월) 전수 분석 결과.

### 6-1. WIP·임시 커밋이 main/develop에 직접 올라옴

| 레포 | 커밋 | 문제 |
|------|------|------|
| promotion-generator | `00b6aae p` | 단일 알파벳 — WIP 커밋 그대로 push |
| promotion-generator | `개발계 테스트` | 임시 검증 커밋 |
| demand-forecast | `temp : change train model`, `temp : change train model2` | 실험용 임시 커밋 |
| demand-forecast | `trigger : trigger slack action` × 2 | CI 재실행용 빈 push |
| recommendation-model-hub | `test : trigger for action-slack` × 6 | Slack workflow 연동 테스트 커밋 6개 |
| recsys-platform | `debug: expose DAG parsing errors temporarily` | 임시 디버그 코드 |


### 6-2. 커밋 메시지 언어 — 팀 합의 필요

현재 실태: type은 영어, description은 한국어/영어 혼용.

| 레포 | 실제 패턴 | 예시 |
|------|---------|------|
| recommendation-model-hub | `type: 한국어` | `docs: 프로젝트 전체 백로그 태스크 정리` |
| recsys-platform | `type: 영어 + 한국어 혼용` | `fix: entity_key_serialization_version v3 통일 및 postgres sync 순차 실행` |
| braze | 한국어만, prefix 없음 | `표시 형식 변경`, `잘못된 파라미터 제거` |


### 6-3. 미정의 type 사용 현황 → 표준 매핑

| 비표준 type | 발견 레포 | 권장 대체 |
|------------|---------|---------|
| `update:` | promotion-generator | `refactor:` 또는 `chore:` |
| `add:` | braze, search-collection-recommend | `feat:` |
| `change:` | demand-forecast, search-collection-recommend | `refactor:` |
| `cleanup:` | demand-forecast | `refactor:` |
| `trigger:` | demand-forecast | `chore:` |
| `release:` | feature-store | `chore:` (또는 별도 `release:` type 공식화) |
| `merge:` | recsys-platform | 불필요 (squash merge 시 자동 생략) |
| `debug:` | recsys-platform, recommendation-model-hub | `chore:` (임시) 또는 PR merge 전 squash |
| `temp:` | demand-forecast | merge 전 반드시 squash |
| `ci:` | feature-store | `chore(ci):` |

### 6-4. scope 사용 — 일부 레포만 도입, 합의 필요

demand-forecast와 feature-store 일부에서 scope 사용:
```
fix(ci): Docker API 버전 호환성 문제 해결
chore(ci): deploy_image workflow에서 Docker Buildx 단계 제거
fix(model_temperature_1h): 로컬/신규 환경 호환성 개선
```


### 6-5. Revert 커밋 빈도 — 배포 전 검증 강화 필요

| 레포 | Revert 수 / 전체 | 비율 |
|------|----------------|------|
| search-collection-recommend | 3 / 39 | **7.7%** — 가장 높음 |
| braze | 6 / 265 | 2.3% |
| demand-forecast | 1 / 45 | 2.2% |
| feature-store | 3 / 1161 | 0.3% |
| recommendation-model-hub | 1 / 510 | 0.2% |


### 6-6. 레포별 머지 전략 불일치

| 레포 | 실제 머지 전략 |
|------|-------------|
| feature-store | squash merge (`(#PR번호)` 포함) ✅ |
| recsys-platform | squash merge + merge commit 혼용 |
| braze | merge commit (`Merge pull request #N from ...`) |
| demand-forecast | merge commit (dev → main) |


### 6-7. 실험 브랜치 관리 부재 (recommendation-model-hub)

`LL_emb_batch`, `rankerv1`, `contentembv1` 브랜치가 원격에 장기 잔존.
실험 완료/실패 여부 불명확, main 반영 여부도 미표기.


---

## 이슈 / 미확인 사항

| 항목 | 확인 주체 |
|------|---------|
| 리뷰 응답 SLA 옵션 A/B 결정 | 팀 전체 합의 |
| 커밋 description 언어 (영어/한국어/혼용) | 팀 전체 합의 |
| `release:` type 공식 추가 여부 | 팀 전체 합의 |
| braze, demand-forecast squash merge 전환 시점 | 팀 리드 |
| hotfix 프로세스 공식화 | 팀 전체 합의 |
| 문서 변경 PR 예외 범위 구체화 | 팀 전체 합의 |

## 개선 백로그

| 항목 | 수정 방향 |
|------|---------|
| PR 템플릿을 GitHub `.github/pull_request_template.md`로 공식화 | 각 레포에 파일 추가 |
| 커밋 메시지 lint 자동화 | commitlint + husky 또는 GitHub Actions |
| fix: 연속 커밋 방지 | Draft PR + 로컬 검증 선행 가이드 추가 |
| CI 재실행용 빈 push 방지 | `gh workflow run` 사용 가이드 팀 공유 |
| 실험 브랜치 원격 정리 | recommendation-model-hub `LL_emb_batch`, `contentembv1` 등 삭제 검토 |
| braze 커밋 컨벤션 도입 | 팀 온보딩 문서에 컨벤션 포함 |
