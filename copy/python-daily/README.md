# Python 일일 코딩 학습

> 목표: 매일 한 문제씩 풀고 코멘트를 받으며, 최종적으로 `kurly-dsd-personalized-recommendation-model-hub` 레포 코드를 읽고 직접 짤 수 있는 수준으로 성장한다.

## 진행 방식

1. 문제마다 폴더 `{번호}_{키워드}_{날짜}/`가 생성된다 (예: `01_click-count_20260721/`).
   - **번호**: 날짜와 무관한 전역 일련번호(01, 02, 03…) → 하루에 여러 문제도 가능
   - **키워드**: 문제를 요약하는 단순 키워드
2. 각 폴더에 `problem.md`(문제)와 `solution.py`(풀이 템플릿)가 들어간다.
3. `solution.py`의 함수 본문을 직접 채운다.
4. "풀었어" 또는 "코멘트해줘"라고 하면 → 풀이를 읽고 **정답 여부 + 개선 코멘트 + 더 나은 패턴**을 알려주고, 그 내용을 같은 폴더에 `review.md`로 저장한다.
5. 하루 한 문제가 기본이지만, "다음 문제" / "문제 N개 더" 요청 시 여러 개를 이어서 낼 수 있다.

## 커리큘럼 로드맵 (단계적 블렌드)

기초 문법에서 시작해 추천모델 레포에서 실제로 쓰이는 코드 패턴까지 자연스럽게 연결한다.

| Phase | 범위 | 배우는 것 | 레포 연결점 |
|-------|------|----------|------------|
| **1. 문법 기초** (Day 1~15) | 변수·조건문·반복문·리스트·딕셔너리·문자열·함수 | 직접 코드를 짜는 근육 | 데이터 전처리 로직 이해 |
| **2. 자료구조·알고리즘 기초** (Day 16~30) | 리스트 컴프리헨션·정렬·집계·set·Counter·간단 알고리즘 | 파이썬다운 코드 작성 | 후보 필터링·top-k 로직 |
| **3. pandas·numpy** (Day 31~50) | DataFrame·groupby·merge·벡터 연산 | 데이터 조작 실전 | 피처 생성·데이터셋 구성 |
| **4. 추천 도메인 패턴** (Day 51~) | 유사도·top-k 추천·PyTorch tensor·Two-Tower 구조 | 모델 코드 독해·구현 | model-hub 코드 직접 읽기 |

## 진행 현황

| No. | 날짜 | 키워드 | 주제 | 상태 |
|-----|------|--------|------|------|
| 01 | 2026-07-21 | click-count | 클릭 로그 집계 (dict) | 완료 ✅ (dict.get / Counter) |
| 02 | 2026-07-21 | top-n-items | 인기 상품 Top-N (정렬+슬라이싱) | 완료 ✅ (다중기준 정렬 / most_common 함정) |
| 03 | 2026-07-22 | group-by-user | 유저별 클릭 묶기 (dict of lists) | 완료 ✅ (setdefault / defaultdict) |
| 04 | 2026-07-22 | filter-candidates | 추천 후보 필터링 (리스트 컴프리헨션) | 완료 ✅ (for↔comp 변환 / if 위치 2가지) |
| 05 | 2026-07-24 | zip-score-map | 상품·점수 짝짓기 (zip + dict 컴프리헨션) | 완료 ✅ (dict(zip()) / zip 길이 함정) |
| 06 | 2026-07-24 | enumerate-ranks | 추천 리스트에 순위 매기기 (enumerate) | 완료 ✅ (start=1 / 수동 카운터 회피) |
| 07 | 2026-07-24 | sum-by-category | 카테고리별 매출 합산 (복습: 누적 A) | 완료 ✅ (get(k,0) / defaultdict(int) / 변수명) |
| 08 | 2026-07-31 | group-by-category | 카테고리별 상품 묶기 (복습: 누적 C) | 완료 ✅ (defaultdict(list)+append / dict 순서보장 / groupby 함정) |
| 09 | 2026-08-03 | top-category | 최다 매출 카테고리 (복습: dict 최댓값) | 완료 ✅ (max(d, key=d.get) / 함수를 값으로 / 가드 절) |
| 10 | 2026-08-03 | numpy-normalize | 추천 점수 정규화 (numpy 입문·벡터 연산) | 완료 ✅ (dtype은 입구에서 / 빈 입력도 ndarray / nan 전파) |
| 11 | 2026-08-03 | phase1-capstone | 유저별 추천 카드 (Phase 1 종합 복습) | 완료 ✅ 3차 (안정 정렬 / `.get` vs `in` 필터 / 함수 쪼개는 기준) |
| 12 | 2026-08-03 | numpy-topk | 후보 필터링 + Top-K (불리언 마스크·argsort) | 완료 ✅ (argsort=인덱스 / numpy 정렬 불안정 / argpartition) |
| 13 | 2026-08-04 | numpy-cosine | 유저·아이템 코사인 유사도 (shape·@·axis) | 완료 ✅ (axis=축 제거 / `*`≠`@` / 사전정규화 8배) |
| 14 | 2026-09-02 | batch-topk-recs | 유저 m명 × 상품 n개 배치 Top-K (keepdims·.T·2D argsort) | 완료 ✅ 3차 (루프 없는 2D 인덱싱 / argpartition 9.4배 / (m,n) 372GB) |
| 15 | 2026-09-02 | pandas-merge-groupby | 클릭 로그 × 상품 마스터 집계 (pandas 입문: merge·groupby) | 완료 ✅ 3차 (Series vs DataFrame / `as_index=False` / `drop_duplicates(subset)` 행 부풀림) |
| 16 | 2026-09-08 | num-to-korean | 숫자→한글 변환 (divmod·자릿수 분해) | 완료 ✅ 2차 (0~9999 전수 일치 / `&` vs `and` 단축평가 / 특수케이스를 데이터로 흡수) |
| 17 | 2026-09-21 | sliding-window-unique | 중복 없는 최장 구간 (슬라이딩 윈도우·두 포인터) | 재도전 2차 (루프 상태·길이 계산 수정 완료 / 남은 1건: 상품별→위치별 루프 전환, 랜덤대조 265/500) |
| 18 | 2026-09-21 | merge-intervals | 노출 구간 합치기 (정렬 + 그리디) | 부분정답 △ (설계 정확 / 누적변수에 `=` 대입 1건 — 랜덤 541/2000) |
| 19 | 2026-09-21 | monotonic-stack | 다음에 더 뜨는 상품까지 거리 (단조 스택) | 진행 중 |
| 20 | 2026-09-21 | binary-search-threshold | score_floor 이상 건수 (이분 탐색) | 진행 중 |

> 상태: `진행 중` → `완료 ✅` (코멘트 후 갱신). 리뷰 내용은 각 폴더의 `review.md` 참조.

## 개념 노트 (concepts/)

문제 풀이 중 나온 개념 질문을 문제와 독립적으로 정리한 문서. 나중에 개념만 다시 찾아볼 때 사용.

| 노트 | 내용 |
|------|------|
| [defaultdict.md](concepts/defaultdict.md) | `defaultdict(list)` vs `defaultdict()` — factory 인자의 원리 |
| [dict-accumulation.md](concepts/dict-accumulation.md) | 딕셔너리 누적 패턴 — No.01~03의 공통 뼈대 (세기/합치기/모으기) |
| [dict-fromkeys.md](concepts/dict-fromkeys.md) | `dict.fromkeys` — 순서 유지 중복 제거 원리, `list()`를 씌우는 이유, 가변 기본값 공유 함정 |
| [dedup-patterns.md](concepts/dedup-patterns.md) | 중복 제거 4가지 패턴 (set / fromkeys / 사전확인 / seen 집합)과 선택 기준 |
| [cosine-vs-dot.md](concepts/cosine-vs-dot.md) | 코사인 vs 내적 — 유저 norm은 순위 불변(유저 간 비교용) / 아이템 norm은 인기도 편향 제거. 학습 스코어와 서빙 스코어를 맞추는 원칙 |
| [numpy-array-basics.md](concepts/numpy-array-basics.md) | numpy 배열 기초 — list와 연산자가 다른 이유, dtype 결정 규칙(정수 함정·문자열 고정폭), shape/ndim/size, 경계에서 `.tolist()`, 0 나누기 `nan` |
| [numpy-indexing.md](concepts/numpy-indexing.md) | 조회 4종(슬라이싱·불리언·fancy·2차원) + `[::-1]`은 항상 0번 축 + **슬라이싱만 view**(원본이 바뀐다) |
| [axis-and-keepdims.md](concepts/axis-and-keepdims.md) | `axis=k`는 k번째 축을 없앤다 / `keepdims=True`는 1로 남긴다 / 브로드캐스팅은 뒤에서부터 / `n==d`면 조용히 틀린다 |
| [numpy-sorting.md](concepts/numpy-sorting.md) | `sort`=값 vs `argsort`=인덱스, 내림차순 2방법의 동점 차이, numpy 기본 정렬은 불안정, 2D `axis=1`+`[:, :k]`, `argpartition` 8.6배 |
| [algorithm-patterns.md](concepts/algorithm-patterns.md) | **알고리즘 패턴 지도** — 복잡도 읽는 법, 7가지 패턴과 각각의 '신호', 문제 만났을 때의 5단계, 흔한 함정, DS 업무 대응표 |
| [divmod-digit-split.md](concepts/divmod-digit-split.md) | `divmod`=(몫,나머지) 한 쌍 — **나머지를 다음 루프로 되돌려야** 자릿수 분해가 성립(안 하면 첫 자리만 우연히 맞는다), 손으로 추적표 그리기, 진법 변환은 방향 반대, 배치 분할 |
