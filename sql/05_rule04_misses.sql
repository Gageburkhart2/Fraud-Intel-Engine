-- 05_rule04_misses.sql
-- Fraud transactions (isFraud = 1) that rule 04 (high-recall drain) does
-- NOT fire on, grouped by the reason they slip past:
--   zero_old_balance     oldbalanceOrg = 0 (both drain branches need > 0)
--   partial_under_30pct  amount < 30% of oldbalanceOrg (branch B floor)
--   other                ledger closes within tolerance, wrong type, etc.

WITH transactions AS (
    SELECT *
    FROM read_csv('data/PS_20174392719_1491204439457_log.csv',
                  header = true,
                  auto_detect = true)
),
misses AS (
    SELECT
        CASE
            WHEN oldbalanceOrg = 0                THEN 'zero_old_balance'
            WHEN amount < 0.3 * oldbalanceOrg     THEN 'partial_under_30pct'
            ELSE 'other'
        END AS miss_group,
        amount
    FROM transactions
    WHERE isFraud = 1
      AND NOT (
          (type IN ('TRANSFER', 'CASH_OUT')
           AND oldbalanceOrg > 0
           AND newbalanceOrig = 0)
          OR
          (type IN ('TRANSFER', 'CASH_OUT')
           AND oldbalanceOrg > 0
           AND newbalanceOrig > 0
           AND amount >= 0.3 * oldbalanceOrg
           AND ABS(oldbalanceDest + amount - newbalanceDest) > 0.01)
      )
)
SELECT
    miss_group,
    COUNT(*)                AS fraud_txns,
    ROUND(SUM(amount), 2)   AS fraud_dollars
FROM misses
GROUP BY miss_group
ORDER BY fraud_dollars DESC;