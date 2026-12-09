"""No.15 — 클릭 로그 × 상품 마스터 집계 (pandas 입문)

No.07·08에서 dict로 하던 집계를 DataFrame으로. No.12의 불리언 마스크가 그대로 쓰입니다.

  1) items_df 정리   ← 이번 문제의 진짜 함정. content_no가 유일하지 않다
  2) merge           logs_df.merge(items_df, on=..., how=...)
  3) 마스크           df[df["is_display"] == 1]
  4) groupby+size    df.groupby("category").size().reset_index(name="n_clicks")
  5) 정렬+인덱스      sort_values([...], ascending=[...]).reset_index(drop=True)

한 단계마다 print(df) 와 len(df) 를 찍으며 진행하세요.
1단계를 건너뛰면 에러 없이 답이 틀립니다 — 행 수를 비교해보면 보입니다.

실행: uv run python solution.py
다 풀면 "코멘트해줘" 라고 말씀해 주시면 리뷰해 드립니다.
"""

import pandas as pd


def category_click_counts(logs_df: pd.DataFrame, items_df: pd.DataFrame) -> pd.DataFrame:
    # clicks_by_item = logs_df.groupby("content_no").size().reset_index(name="n_clicks")

    # merge_category = items_df[items_df.is_display == 1].merge(clicks_by_item, on="content_no").drop_duplicates()
    # return merge_category.groupby("category").agg(n_clicks=("n_clicks", sum)).sort_values("n_clicks", ascending=False)

    items_unique = items_df.drop_duplicates(subset=["content_no"])
    displayed = items_unique[items_unique.is_display == 1]

    clicks_by_item = logs_df.groupby("content_no").size().reset_index(name="n_clicks")
    return (
        displayed.merge(clicks_by_item, on="content_no", how="inner")
        .groupby("category", as_index=False)["n_clicks"]
        .sum()
        .sort_values(["n_clicks", "category"], ascending=[False, True])
        .reset_index(drop=True)
    )


# --- 직접 확인해볼 수 있는 테스트 (실행: uv run python solution.py) ---
if __name__ == "__main__":
    logs_df = pd.DataFrame(
        {
            "user_id": ["u1", "u1", "u2", "u2", "u3", "u3", "u4", "u4", "u5"],
            "content_no": ["P1", "P2", "P1", "P3", "P4", "P2", "P5", "P5", "P5"],
        }
    )

    items_df = pd.DataFrame(
        {
            "content_no": ["P1", "P1", "P2", "P3", "P3", "P5"],  # ← P1, P3 중복
            "category": ["과일", "과일", "유제품", "과일", "과일", "채소"],
            "is_display": [1, 1, 1, 0, 0, 1],
        }
    )

    print(category_click_counts(logs_df, items_df))
    #   category  n_clicks
    # 0       채소         3
    # 1       과일         2
    # 2      유제품         2

    # 원본이 바뀌지 않았는지 (규칙 4)
    print(len(logs_df), len(items_df))
    # 9 6
