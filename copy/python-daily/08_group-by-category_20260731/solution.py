"""No.08 — 카테고리별 상품 묶기 (복습: 누적 패턴 C)

먼저 concepts/dict-accumulation.md 변형 C를 읽고,
"초기값이 [] 일 때 쓰는 도구"를 떠올리며 채워보세요.
(제약 3: if key not in result 분기 없이 풀기)

다 풀면 "코멘트해줘" 라고 말씀해 주시면 리뷰해 드립니다.
"""


def group_by_category(items: list[tuple[str, str]]) -> dict[str, list[str]]:
    from collections import defaultdict

    result = defaultdict(list)
    for category, item in items:
        result[category].append(item)

    return dict(result)
    # return {k: list(dict.fromkeys(v)) for k, v in result.items()}
    # return {k: v[:1] for k, v in result.items()}


# --- 직접 확인해볼 수 있는 테스트 (실행: uv run python solution.py) ---
if __name__ == "__main__":
    print(group_by_category([("과일", "사과"), ("정육", "삼겹살"), ("과일", "딸기")]))
    # {"과일": ["사과", "딸기"], "정육": ["삼겹살"]}
    print(group_by_category([]))  # {}
    print(group_by_category([("유제품", "우유")]))  # {"유제품": ["우유"]}
    print(group_by_category([("과일", "사과"), ("과일", "사과")]))  # {"과일": ["사과", "사과"]}
