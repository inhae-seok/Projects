"""No.16 — 숫자를 한글로 읽기 (0~9999)

아래는 2026-09-08 제출한 원본 풀이 (그대로 보존).
문법 오류가 있어 실행되지 않는다. 리뷰는 review.md 참조.
"""

# int_dict = {0:'영', 1:'일', 2:'이', ...}
#
# def _convert_int(n, a):
#     res = ''
#     elif n//a == 1:                        # ← SyntaxError: if 없이 elif
#         res = a_dict[a]
#     elif n//a > 1:
#         res = int_dict[n//a] + a_dict[a]
#     return res
#
# def convert_int(n):
#     res = []
#     for a in a_dict.keys():                # [1000, 100, 10]
#         if a == 0:
#             res.append(int_dict[n])
#         elif:                              # ← SyntaxError: 조건 없는 elif
#             res.append(_convert_int(n, a))
#     n = n % a                              # ← 루프 밖 (들여쓰기), a는 마지막 값
#     if n % a == 1:
#         return ''.join(res)
#     return ''.join(res)                    # ← 두 분기가 동일 (데드코드)

# --- 재도전용 스텁: 여기부터 다시 작성해 보세요 ---
DIGITS = {0: "영", 1: "일", 2: "이", 3: "삼", 4: "사", 5: "오", 6: "육", 7: "칠", 8: "팔", 9: "구"}
UNITS = {1000: "천", 100: "백", 10: "십", 1: ""}


def _place(div, unit_kor):
    if (div == 1) & (unit_kor != ""):
        return unit_kor
    return DIGITS[div] + unit_kor


def convert_int(n: int) -> str:

    if n == 0:
        return "영"
    res = []
    for unit, unit_kor in UNITS.items():
        div, n = divmod(n, unit)
        # print(f"unit: {unit} >> div: {div}, n:{n}")
        if div > 0:
            res.append(_place(div, unit_kor))
    return "".join(res)


if __name__ == "__main__":
    for x in [0, 5, 10, 11, 100, 110, 1004, 1234, 9999]:
        print(x, "->", convert_int(x))
    # 기대: 영 / 오 / 십 / 십일 / 백 / 백십 / 천사 / 천이백삼십사 / 구천구백구십구
