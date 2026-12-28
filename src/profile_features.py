"""Bucket each feature in data/features.parquet (step <= 520) and print fraud rates."""

import os
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
os.chdir(ROOT)  # data/... is relative

# Bucket edges per feature; NULLs get their own bucket.
# EXACT edges also get an equality bucket (checked right after "< edge"),
# e.g. amount_ratio == 1.0 (full drain) is the key finding.
EDGES = {
    "amount_ratio": [0.0, 0.5, 1.0, 2.0, 5.0],
    "dest_prior_count": [1, 3, 10],
    "dest_age_steps": [1, 50, 200],
    "amount": [10_000, 50_000, 100_000, 250_000, 500_000],
}
EXACT = {
    "amount_ratio": {1.0},
}

def bucket_expr(col, edges):
    whens = []
    for e in edges:
        whens.append(f"WHEN {col} < {e} THEN '{col} < {e:g}'")
        if e in EXACT.get(col, ()):
            whens.append(f"WHEN {col} = {e} THEN '{col} = {e:g}'")
    whens = "\n            ".join(whens)
    return (
        f"CASE WHEN {col} IS NULL THEN 'NULL' {whens} "
        f"ELSE '{col} >= {edges[-1]:g}' END AS bucket"
    )

con = duckdb.connect()
for col, edges in EDGES.items():
    sql = f"""
    SELECT {bucket_expr(col, edges)},
           count(*) AS rows,
           sum(isFraud) AS fraud,
           round(100.0 * sum(isFraud) / count(*), 2) AS fraud_pct
    FROM read_parquet('data/features.parquet')
    WHERE step <= 520
    GROUP BY 1
    ORDER BY min({col}) NULLS LAST
    """
    print(f"=== {col} ===")
    print(con.execute(sql).df().to_string(index=False))
    print()