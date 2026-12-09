"""No.03 — 유저별 클릭 묶기

problem.md 를 읽고 아래 함수 본문을 직접 채워보세요.
다 풀면 "코멘트해줘" 라고 말씀해 주시면 리뷰해 드립니다.
"""


def group_by_user(logs: list[tuple[str, str]]) -> dict[str, list[str]]:
    # res = {}
    # for k, v in logs:
    #     if k not in res:
    #         res[k] = [v]
    #     else:
    #         res[k].append(v)
    # return res

    # solution1
    # res = {}
    # for user, item in logs:
    #     res.setdefault(user, []).append(item)
    # return res

    # solution2
    from collections import defaultdict

    res = defaultdict(list)
    for user, item in logs:
        res[user].append(item)
    return dict(res)


# --- 직접 확인해볼 수 있는 테스트 (실행: uv run python solution.py) ---
if __name__ == "__main__":
    print(group_by_user([("u1", "A"), ("u2", "B"), ("u1", "C"), ("u1", "A")]))
    # {"u1": ["A", "C", "A"], "u2": ["B"]}
    print(group_by_user([]))  # {}
    print(group_by_user([("u5", "X")]))  # {"u5": ["X"]}
