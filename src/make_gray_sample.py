"""One-off: build docs/gray_cases_sample.csv from real PaySim gray cases.

Samples false positives (account-drain rule fires, isFraud=0) and false
negatives (isFraud=1, rule misses) across the three known miss causes.
"""
import duckdb
import pandas as pd

con = duckdb.connect()
BASE = ("WITH t AS (SELECT * FROM read_csv("
        "'data/PS_20174392719_1491204439457_log.csv', header=true, auto_detect=true))")

QUERIES = [
    BASE + """,
fp AS (
    SELECT *, 'false_positive' AS category,
        CASE WHEN type = 'CASH_OUT'
             THEN 'legit_cashout_drains_account'
             ELSE 'legit_transfer_empties_account' END AS pattern_note
    FROM t
    WHERE type IN ('TRANSFER', 'CASH_OUT')
      AND oldbalanceOrg > 0
      AND newbalanceOrig = 0
      AND amount >= 10000
      AND isFraud = 0
    ORDER BY hash(nameOrig || step::VARCHAR) LIMIT 8
)
SELECT * FROM fp""",
    BASE + """,
fn AS (
    SELECT *, 'false_negative' AS category,
        'fraud_under_10k_threshold' AS pattern_note
    FROM t
    WHERE isFraud = 1 AND amount < 10000
    ORDER BY hash(nameOrig || step::VARCHAR) LIMIT 4
)
SELECT * FROM fn""",
    BASE + """,
fn AS (
    SELECT *, 'false_negative' AS category,
        'fraud_leaves_residual_balance' AS pattern_note
    FROM t
    WHERE isFraud = 1
      AND type IN ('TRANSFER', 'CASH_OUT')
      AND oldbalanceOrg > 0
      AND newbalanceOrig <> 0
      AND amount >= 10000
    ORDER BY hash(nameOrig || step::VARCHAR) LIMIT 4
)
SELECT * FROM fn""",
    BASE + """,
fn AS (
    SELECT *, 'false_negative' AS category,
        'fraud_from_zero_displayed_balance' AS pattern_note
    FROM t
    WHERE isFraud = 1 AND oldbalanceOrg = 0
    ORDER BY hash(nameOrig || step::VARCHAR) LIMIT 3
)
SELECT * FROM fn""",
]

df = pd.concat([con.execute(q).df() for q in QUERIES], ignore_index=True)
df.insert(0, "case_id", ["GC-%03d" % (i + 1) for i in range(len(df))])
cols = ["case_id", "category", "pattern_note", "step", "type", "amount",
        "nameOrig", "nameDest", "oldbalanceOrg", "newbalanceOrig",
        "oldbalanceDest", "newbalanceDest", "isFraud"]
df[cols].to_csv("docs/gray_cases_sample.csv", index=False)
print(df[["case_id", "category", "pattern_note", "type", "amount", "isFraud"]].to_string())
