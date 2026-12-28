"""Backtest: Account Drain rule across dollar thresholds.

Reads the PaySim CSV directly with DuckDB, evaluates the Account Drain
rule (TRANSFER/CASH_OUT, oldbalanceOrg > 0, newbalanceOrig = 0) at five
dollar thresholds, scores each against the isFraud ground truth with
pandas, split by time (step <= 520 train, step > 520 test), saves
docs/backtest_results.csv, and prints a Markdown table.
"""

import duckdb
import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSV_PATH = ROOT / "data" / "PS_20174392719_1491204439457_log.csv"
OUT_PATH = ROOT / "docs" / "backtest_results.csv"
THRESHOLDS = [10_000, 50_000, 100_000, 250_000, 500_000]

# All thresholds scored in one DuckDB pass.
SQL = f"""
WITH tx AS (
    SELECT *,
           CASE WHEN step <= 520 THEN 'train' ELSE 'test' END AS split
    FROM read_csv('{CSV_PATH.as_posix()}', header = true, auto_detect = true)
),
gt AS (
    SELECT
        split,
        COUNT(*) FILTER (isFraud = 1)  AS fraud_txns,
        COUNT(*) FILTER (isFraud = 0)  AS legit_txns,
        SUM(amount) FILTER (isFraud = 1) AS fraud_dollars
    FROM tx
    GROUP BY split
),
flagged AS (
    SELECT v.threshold, tx.split, tx.amount, tx.isFraud
    FROM tx
    CROSS JOIN (VALUES {", ".join(f"({t})" for t in THRESHOLDS)}) AS v(threshold)
    WHERE tx.type IN ('TRANSFER', 'CASH_OUT')
      AND tx.oldbalanceOrg > 0
      AND tx.newbalanceOrig = 0
      AND tx.amount >= v.threshold
),
counts AS (
    SELECT
        split,
        threshold,
        COUNT(*)                                AS total_alerts,
        COUNT(*) FILTER (isFraud = 1)           AS true_positives,
        COUNT(*) FILTER (isFraud = 0)           AS false_positives,
        SUM(amount) FILTER (isFraud = 1)        AS fraud_dollars_prevented
    FROM flagged
    GROUP BY split, threshold
)
SELECT c.split, c.threshold, c.total_alerts, c.true_positives, c.false_positives,
       c.fraud_dollars_prevented,
       g.fraud_txns, g.legit_txns, g.fraud_dollars
FROM counts c JOIN gt g ON c.split = g.split
ORDER BY CASE c.split WHEN 'train' THEN 0 ELSE 1 END, c.threshold;
"""


def md_table(df: pd.DataFrame) -> str:
    """Format a DataFrame as a Markdown table (no tabulate dependency)."""
    headers = list(df.columns)
    lines = ["| " + " | ".join(headers) + " |",
             "|" + "---|" * len(headers)]
    for _, row in df.iterrows():
        lines.append("| " + " | ".join(str(v) for v in row) + " |")
    return "\n".join(lines)


def main() -> None:
    con = duckdb.connect()
    raw = con.execute(SQL).df()

    df = pd.DataFrame({
        "split": raw["split"],
        "threshold": raw["threshold"].astype(int),
        "total_alerts": raw["total_alerts"].astype(int),
        "true_positives": raw["true_positives"].astype(int),
        "false_positives": raw["false_positives"].astype(int),
        "precision_pct": (100 * raw["true_positives"]
                          / raw["total_alerts"].replace(0, pd.NA)).round(4),
        "recall_pct": (100 * raw["true_positives"]
                       / raw["fraud_txns"]).round(4),
        "false_positive_rate_pct": (100 * raw["false_positives"]
                                    / raw["legit_txns"]).round(4),
        "fraud_dollars_prevented": raw["fraud_dollars_prevented"].round(2),
        "pct_fraud_dollars_caught": (100 * raw["fraud_dollars_prevented"]
                                     / raw["fraud_dollars"]).round(4),
    })

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT_PATH, index=False)

    display = df.copy()
    display["threshold"] = display["threshold"].map(lambda x: f"${x:,}")
    display["fraud_dollars_prevented"] = display["fraud_dollars_prevented"].map(
        lambda x: f"${x:,.2f}")
    print(md_table(display))
    print(f"\nSaved raw results to {OUT_PATH.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
