"""No.19 — 다음에 더 뜨는 상품까지 며칠? (단조 스택)

알고리즘 트랙 3/4. 이번 세트에서 가장 어렵습니다.

  ⚠️ 먼저 O(n²) 브루트포스로 정답을 만드세요. 그다음 스택으로 바꿔 대조합니다.

  핵심 발상:
    답을 아직 못 찾은 '날'들을 스택에 쌓아둔다 (점수가 아니라 인덱스!).
    새 점수가 들어오면 스택 맨 위부터 그보다 낮은 날들을 꺼내며 답을 채운다.
    스택에 끝까지 남은 것 = 답이 없는 날 → 0

  각 인덱스가 스택에 한 번 들어가고 한 번 나오므로 while 이 있어도 O(n).

  파이썬 리스트를 스택으로:
    stack.append(i)   넣기
    stack.pop()       꺼내기
    stack[-1]         맨 위 보기 (꺼내지 않고)
    if stack:         비었는지 확인

실행: uv run python solution.py
다 풀면 "19번 리뷰" 라고 말씀해 주세요.
"""


def days_until_hotter(scores: list[int]) -> list[int]:
    result = []
    print(f"START>> {scores}")
    for i, s in enumerate(scores):
        print(i)
        result[i] = 0
        for order, next_score in enumerate(scores[i:]):
            if next_score > s:
                result[i] = order
                break
    return result


if __name__ == "__main__":
    cases = [
        ([73, 74, 75, 71, 69, 72, 76, 73], [1, 1, 4, 2, 1, 1, 0, 0]),
        ([30, 40, 50, 60], [1, 1, 1, 0]),
        ([60, 50, 40, 30], [0, 0, 0, 0]),
        ([], []),
        ([5], [0]),
        ([2, 2, 2], [0, 0, 0]),  # ← 같은 값은 "더 높은"이 아니다
    ]
    for scores, expected in cases:
        got = days_until_hotter(scores)
        mark = "OK " if got == expected else "FAIL"
        print(f"{mark} {scores} -> {got} (기대: {expected})")
