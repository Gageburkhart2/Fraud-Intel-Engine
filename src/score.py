"""Score features.parquet (test period, step > 520) and rank alerts per day.

score = 4 if |amount_ratio - 1| < 1e-6  (full-drain signal)
      + 1 if dest_prior_count = 0        (destination's first appearance)
      + 1 if amount >= 500000            (high-value)
Nulls score 0. Prints top-100/500/1000 per day, with and without the 4-point ratio signal.
"""

import os
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
os.chdir(ROOT)  # data/... is relative

RATIO_SCORE = "CASE WHEN amount_ratio IS NOT NULL AND abs(amount_ratio - 1) < 0.000001 THEN 4 ELSE 0 END"
OTHER_SCORE = (
    "CASE WHEN dest_prior_count = 0 THEN 1 ELSE 0 END"
    " + CASE WHEN amount >= 500000 THEN 1 ELSE 0 END"
)

con = duckdb.connect()
total_fraud_dollars = con.execute(
    "SELECT sum(amount) FROM read_parquet('data/features.parquet') "
    "WHERE step > 520 AND isFraud = 1"
).fetchone()[0]

def report(label, score_expr):
    sql = f"""
    WITH ranked AS (
        SELECT
            (step - 1) // 24 AS day,
            ({score_expr}) AS score,
            amount,
            isFraud,
            row_number() OVER (
                PARTITION BY (step - 1) // 24
                ORDER BY ({score_expr}) DESC, amount DESC
            ) AS rn
        FROM read_parquet('data/features.parquet')
        WHERE step > 520
    ),
    topk AS (
        SELECT u.k AS k, amount, isFraud
        FROM ranked, unnest([100, 500, 1000]) AS u(k)
        WHERE rn <= u.k
    )
    SELECT
        k,
        count(*) AS alerts,
        sum(isFraud) AS fraud,
        round(100.0 * sum(isFraud) / count(*), 2) AS precision_pct,
        round(100.0 * sum(amount) FILTER (WHERE isFraud = 1) / {total_fraud_dollars}, 2) AS pct_fraud_dollars
    FROM topk
    GROUP BY k
    ORDER BY k
    """
    print(f"=== {label} ===")
    print(con.execute(sql).df().to_string(index=False))
    print()

report("with 4-point ratio signal", f"{RATIO_SCORE} + {OTHER_SCORE}")
report("without ratio signal", OTHER_SCORE)
report("baseline: amount only", "0")
