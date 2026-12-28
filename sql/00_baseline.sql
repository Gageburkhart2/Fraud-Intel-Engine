-- 00_baseline.sql
-- Fraud profile by transaction type. Run from the project root.

SELECT
    type,
    COUNT(*)                                                        AS total_txns,
    SUM(CASE WHEN isFraud = 1 THEN 1 ELSE 0 END)                    AS fraud_txns,
    ROUND(100.0 * SUM(CASE WHEN isFraud = 1 THEN 1 ELSE 0 END)
          / COUNT(*), 4)                                            AS fraud_rate_pct,
    ROUND(SUM(CASE WHEN isFraud = 1 THEN amount ELSE 0 END), 2)     AS fraud_dollars
FROM read_csv('data/PS_20174392719_1491204439457_log.csv',
              header = true,
              auto_detect = true)
GROUP BY type
ORDER BY fraud_dollars DESC;