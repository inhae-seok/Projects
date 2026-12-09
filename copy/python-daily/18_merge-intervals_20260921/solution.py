"""No.18 — 노출 구간 합치기 (정렬 + 그리디)

알고리즘 트랙 2/4.

  정렬하지 않으면 전부 비교해야 한다(O(n²)).
  시작점으로 정렬해두면 앞에서부터 한 번만 훑으면 된다.

  1) 시작점 기준 정렬 (원본은 건드리지 않고 — 제약 1)
  2) "지금 만들고 있는 구간"을 cur_start, cur_end 두 변수로
  3) 겹치면 cur_end 를 늘리고, 떨어지면 총합에 더하고 새로 시작
  4) 루프가 끝난 뒤 마지막 구간을 더한다   ← 가장 흔한 버그

실행: uv run python solution.py
다 풀면 "18번 리뷰" 라고 말씀해 주세요.
"""


def total_exposure(intervals: list[tuple[int, int]]) -> int:
    # if not intervals:
    #     return 0
    # sorted_intervals = sorted(intervals, key=lambda x: (x[0], x[1]))
    # start_point, end_point = sorted_intervals[0]
    # totals = 0
    # for start_new, end_new in sorted_intervals:
    #     if start_new <= end_point:
    #         end_point = max(end_point, end_new)
    #         totals = end_point - start_point
    #     else:
    #         start_point = start_new
    #         end_point = end_new
    #         totals += end_point - start_point

    # return totals

    # if not intervals:
    #     return 0
    # sorted_intervals = sorted(intervals)
    # start_point, end_point = sorted_intervals[0]
    # totals = 0
    # for start_new, end_new in sorted_intervals:
    #     if start_new <= end_point:
    #         end_point = max(end_point, end_new)
    #     else:
    #         totals += end_point - start_point
    #         start_point = start_new
    #         end_point = end_new

    # return totals + (end_point - start_point)

    def _merged_intervals(interval):
        merged = []
        for s, e in sorted(intervals):
            if merged and s <= merged[-1][1]:
                merged[-1][1] = max(e, merged[-1][1])
            else:
                merged.append([s, e])
        return merged

    merged = _merged_intervals(intervals)
    # print(f"{merged}")
    return sum(e - s for s, e in merged)


# def _merge_intervals(intervals):
#     merged_intervals = []
#     origin_s, origin_e = intervals[0]
#     for s, e in intervals:
#         if s <= origin_e:
#             origin_e = max(origin_e, e)
#         else:
#             merged_intervals.append([origin_s, origin_e])
#             s, e = origin_s, origin_e
#     return merged_intervals

# def final(intervals):
#     if not intervals:
#         return 0
#     merged_intervals = _merge_intervals(intervals)
#     return sum((e-s) for s,e in merged_intervals)

if __name__ == "__main__":
    cases = [
        ([(0, 3), (2, 5), (7, 9)], 7),
        ([], 0),
        ([(0, 10), (2, 3)], 10),  # ← cur_end 를 줄이면 안 된다
        ([(5, 7), (1, 3)], 4),  # ← 입력 순서가 거꾸로
        ([(0, 1), (1, 2), (2, 3)], 3),
        ([(3, 4)], 1),
        ([(0, 2), (3, 5), (1, 4)], 5),
    ]
    for intervals, expected in cases:
        src = list(intervals)
        got = total_exposure(intervals)
        mark = "OK " if got == expected else "FAIL"
        print(f"{mark} {intervals} -> {got} (기대: {expected})")
        if intervals != src:
            print("     ⚠️ 원본이 변경됨 — 제약 1 위반")
