"""No.20 — score_floor 이상인 건수 세기 (이분 탐색)

알고리즘 트랙 4/4. 실무 연결이 가장 직접적입니다.

  이분 탐색은 "값 찾기"가 아니라 "경계 찾기"다.
  조건이 F F F T T T 처럼 한 번 참이 되면 계속 참인 모양이면 쓸 수 있다.

  뼈대 (세 군데가 짝이 맞아야 한다):
    lo, hi = 0, len(arr)          # hi 는 len  (마지막 인덱스가 아님)
    while lo < hi:
        mid = (lo + hi) // 2
        if 조건(mid):
            hi = mid              # mid 도 후보로 남긴다 (mid - 1 아님)
        else:
            lo = mid + 1
    # 끝나면 lo == hi == 첫 번째 T 의 위치

  검증용 브루트포스: sum(1 for s in scores if s >= threshold)

실행: uv run python solution.py
다 풀면 "20번 리뷰" 라고 말씀해 주세요.
"""


def count_at_least(sorted_scores: list[float], threshold: float) -> int:
    # 여기부터 작성하세요
    pass


if __name__ == "__main__":
    scores = [0.10, 0.15, 0.15, 0.30, 0.45, 0.80]
    cases = [
        (scores, 0.15, 5),   # ← 같은 값 두 개 모두 포함
        (scores, 0.45, 2),
        (scores, 0.31, 2),   # ← 리스트에 없는 값
        (scores, 0.80, 1),
        (scores, 0.0, 6),
        (scores, 0.9, 0),
        ([], 0.5, 0),
    ]
    for arr, t, expected in cases:
        got = count_at_least(arr, t)
        mark = "OK " if got == expected else "FAIL"
        print(f"{mark} count_at_least({arr}, {t}) -> {got} (기대: {expected})")

    # 랜덤 대조 (브루트포스와 1000회 비교) — 위가 전부 OK 가 되면 주석을 풀어보세요
    # import random
    # for _ in range(1000):
    #     arr = sorted(round(random.random(), 2) for _ in range(random.randint(0, 30)))
    #     t = round(random.random(), 2)
    #     assert count_at_least(arr, t) == sum(1 for s in arr if s >= t), (arr, t)
    # print("랜덤 대조 1000회 통과")
