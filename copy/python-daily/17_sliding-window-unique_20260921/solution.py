"""No.17 — 중복 없이 이어 본 최장 구간 (슬라이딩 윈도우)

구하는 것: "구간 안의 상품이 전부 서로 다른" 연속 구간 중 가장 긴 것의 길이.

풀이 2가지를 나란히 둡니다. 결과는 완전히 동일하고 둘 다 O(n) 입니다.
  A안 (set)  : 이해하기 쉬움. 왼쪽을 한 칸씩 당긴다.
  B안 (dict) : 조금 빠름.    이전 위치로 한 번에 점프한다.
"""

from collections import Counter  # noqa: F401  (이전 풀이에서 사용)


# =====================================================================
# A안 — set 으로 "창의 내용물"을 그대로 들고 다닌다
# =====================================================================
def longest_unique_run(views: list[str]) -> int:
    in_window = set()   # 지금 창 안에 들어 있는 상품들
    start = 0           # 창의 왼쪽 끝 인덱스
    best = 0            # 지금까지 본 최대 길이

    for i, item in enumerate(views):
        # 1) 새로 들어올 item 이 이미 창 안에 있으면,
        #    그 중복이 사라질 때까지 왼쪽을 한 칸씩 당긴다.
        while item in in_window:
            in_window.remove(views[start])
            start += 1

        # 2) 이제 안전하니 창에 넣는다. 창 = views[start .. i]
        in_window.add(item)

        # 3) 지금 창의 길이와 최댓값을 비교
        best = max(best, i - start + 1)

    return best


# =====================================================================
# B안 — dict 로 "마지막으로 본 위치"를 기억해 한 번에 점프한다
# =====================================================================
def longest_unique_run_jump(views: list[str]) -> int:
    last = {}     # 상품 -> 마지막으로 본 인덱스 (창 밖의 옛 기록도 남는다)
    start = 0
    best = 0

    for i, item in enumerate(views):
        # 1) last 에 있다 ≠ 창 안에 있다.
        #    그 위치가 start 이상일 때만 '창 안'이다.
        if item in last and last[item] >= start:
            start = last[item] + 1     # 이전 등장 '다음' 칸으로 점프

        # 2) 창 안에 있었든 아니든, 현재 위치를 항상 기록
        last[item] = i

        # 3) 지금 창의 길이와 최댓값을 비교
        best = max(best, i - start + 1)

    return best


# =====================================================================
# 검증용 브루트포스 (O(n²)) — 최적화 결과를 대조하는 기준
# =====================================================================
def brute(views: list[str]) -> int:
    best = 0
    for i in range(len(views)):
        seen = set()
        for j in range(i, len(views)):
            if views[j] in seen:
                break
            seen.add(views[j])
            best = max(best, j - i + 1)
    return best


if __name__ == "__main__":
    cases = [
        (["A", "B", "C", "A", "D", "E", "F"], 6),
        (["A", "A", "A"], 1),
        ([], 0),
        (["A"], 1),
        (["A", "B", "A", "B", "A", "B"], 2),
        (["A", "B", "C", "D"], 4),
        (["A", "B", "B", "C", "D", "E"], 4),
        (["A", "B", "B", "A"], 2),        # 2차 반례
        (["A", "B", "C", "B", "A"], 3),   # 2차 반례
    ]
    for views, expected in cases:
        a, b = longest_unique_run(views), longest_unique_run_jump(views)
        mark = "OK " if a == b == expected else "FAIL"
        print(f"{mark} {views} -> A안 {a} / B안 {b} (기대: {expected})")

    import random

    random.seed(0)
    for _ in range(2000):
        v = [random.choice("ABCD") for _ in range(random.randint(0, 10))]
        assert longest_unique_run(v) == brute(v), v
        assert longest_unique_run_jump(v) == brute(v), v
    print("\n랜덤 대조 2000회 통과 (A안·B안 모두 브루트포스와 일치)")
