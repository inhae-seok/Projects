"""No.11 — 유저별 추천 카드 만들기 (Phase 1 종합 복습)

No.01~09의 도구가 전부 들어갑니다.
한 번에 다 짜지 말고, 규칙을 하나씩 통과시키며 쌓아 올리세요.

  (1) 유저별로 모으기      → defaultdict(list)
  (2) 순서 유지 중복 제거   → list(dict.fromkeys(...))
  (3) 점수 내림차순 정렬    → sorted(key=...)
  (4) 동점이면 먼저 클릭한 것 앞 → 정렬 도구가 이미 가진 성질로 해결됨
  (5) scores에 없으면 0점   → scores.get(item, 0)
  (6) 상위 n개 + 1부터 순위 → [:n] + enumerate(start=1)
  (7) 빈 logs → {}         → 가드 절

작은 함수로 쪼개도 좋습니다.
다 풀면 "코멘트해줘" 라고 말씀해 주시면 리뷰해 드립니다.
"""

from collections import defaultdict


def build_recommendations(
    logs: list[tuple[str, str]],
    scores: dict[str, int],
    n: int,
) -> dict[str, list[tuple[int, str]]]:

    # user_collections = defaultdict(list)
    # for user, item in logs:
    #     user_collections[user].append(item)

    # user_collections = {k: list(dict.fromkeys(v)) for k, v in user_collections.items()}

    # result = defaultdict(list)
    # for user, items in user_collections.items():
    #     user_collections_score = [(item, scores.get(item, 0)) for item in items]
    #     user_collections_score = sorted(user_collections_score, key=lambda x: -x[1])

    #     result[user] = [(order + 1, item[0]) for order, item in enumerate(user_collections_score)][:n]
    # return dict(result)

    def _get_user_clicks(logs):
        clicks_by_user = defaultdict(list)
        for user, item in logs:
            clicks_by_user[user].append(item)
        return clicks_by_user

    def _get_top_items(items, scores, n):
        unique_items = list(dict.fromkeys(items))
        top_items = sorted(unique_items, key=lambda x: -scores.get(x, 0))[:n]
        return list(enumerate(top_items, start=1))

    clicks_by_user = _get_user_clicks(logs)

    result = defaultdict(list)
    for user, items in clicks_by_user.items():
        result[user] = _get_top_items(items, scores, n)
    return dict(result)


# --- 직접 확인해볼 수 있는 테스트 (실행: uv run python solution.py) ---
if __name__ == "__main__":
    logs = [
        ("u1", "사과"),
        ("u1", "딸기"),
        ("u2", "우유"),
        ("u1", "사과"),  # 중복 클릭
        ("u1", "수박"),
    ]
    scores = {"사과": 10, "딸기": 30, "수박": 30}  # 우유는 없음 → 0점

    print(build_recommendations(logs, scores, 2))
    # {'u1': [(1, '딸기'), (2, '수박')], 'u2': [(1, '우유')]}

    print(build_recommendations(logs, scores, 10))
    # {'u1': [(1, '딸기'), (2, '수박'), (3, '사과')], 'u2': [(1, '우유')]}
    #   ← n보다 상품이 적으면 있는 만큼만

    print(build_recommendations([], {"사과": 10}, 3))
    # {}
