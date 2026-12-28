-- 02_balance_mismatch.sql
-- Ledger mismatch rule: flag TRANSFER/CASH_OUT rows where the balance
-- math fails to close on either side:
--   oldbalanceOrg - amount   <> newbalanceOrig   (origin lost wrong amount)
--   oldbalanceDest + amount <> newbalanceDest   (destination gained wrong amount)
-- Broken arithmetic suggests fabricated balances or funds drained and
-- refilled out of band (mule-account funneling).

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
         AND (ABS(t.oldbalanceOrg - t.amount - t.newbalanceOrig) > 0.01
              OR ABS(t.oldbalanceDest + t.amount - t.newbalanceDest) > 0.01)) AS rule_fired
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