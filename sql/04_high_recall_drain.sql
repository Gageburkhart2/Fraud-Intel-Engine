-- 04_high_recall_drain.sql
-- High-recall variant of the account drain rule (01). Fires when either
-- branch matches:
--   A) full drain, any amount: TRANSFER/CASH_OUT, oldbalanceOrg > 0,
--      newbalanceOrig = 0
--   B) partial drain with a broken destination ledger: amount >= 30% of
--      oldbalanceOrg, newbalanceOrig > 0, and oldbalanceDest + amount
--      <> newbalanceDest (the mismatch filters out legitimate spends)
-- Branch B at 50% was tested and rejected: 33 fewer true positives and
-- about $327M less fraud dollars prevented. A zero-displayed-balance
-- branch was also rejected (about 600k extra alerts, 21 fewer true
-- positives). See docs/rule_comparison.md.

WITH transactions AS (
    SELECT *
    FROM read_csv('data/PS_20174392719_1491204439457_log.csv',
                  header = true,
                  auto_detect = true)
),
alerts AS (
    SELECT
        t.*,
        (t.type IN ('TRANSFER', 'CASH_OUT')
         AND t.oldbalanceOrg > 0
         AND t.newbalanceOrig = 0)
        OR
        (t.type IN ('TRANSFER', 'CASH_OUT')
         AND t.oldbalanceOrg > 0
         AND t.newbalanceOrig > 0
         AND t.amount >= 0.3 * t.oldbalanceOrg
         AND ABS(t.oldbalanceDest + t.amount - t.newbalanceDest) > 0.01)
        AS rule_fired
    FROM transactions t
),
flagged AS (
    SELECT * FROM alerts WHERE rule_fired
),
summary AS (
    SELECT
        COUNT(*)                                              AS total_alerts,
        SUM(CASE WHEN isFraud = 1 THEN 1 ELSE 0 END)          AS true_positives,
        SUM(CASE WHEN isFraud = 0 THEN 1 ELSE 0 END)          AS false_positives,
        ROUND(100.0 * SUM(CASE WHEN isFraud = 1 THEN 1 ELSE 0 END)
              / NULLIF(COUNT(*), 0), 4)                       AS precision_pct,
        ROUND(100.0 * SUM(CASE WHEN isFraud = 1 THEN 1 ELSE 0 END)
              / NULLIF((SELECT COUNT(*) FROM transactions
                        WHERE isFraud = 1), 0), 4)            AS recall_pct,
        ROUND(100.0 * SUM(CASE WHEN isFraud = 0 THEN 1 ELSE 0 END)
              / NULLIF((SELECT COUNT(*) FROM transactions
                        WHERE isFraud = 0), 0), 4)            AS false_positive_rate_pct,
        ROUND(SUM(CASE WHEN isFraud = 1 THEN amount ELSE 0 END), 2) AS fraud_dollars_prevented,
        ROUND(100.0 * SUM(CASE WHEN isFraud = 1 THEN amount ELSE 0 END)
              / NULLIF((SELECT SUM(amount) FROM transactions
                        WHERE isFraud = 1), 0), 4)            AS pct_fraud_dollars_caught
    FROM flagged
)
SELECT * FROM summary;