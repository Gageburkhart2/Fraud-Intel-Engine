-- 03_velocity_burst.sql
-- Velocity burst rule over a unified account-event stream (OUT = sends,
-- IN = receives; PaySim step is about 1 hour). Fires when:
--   1. a CASH_OUT follows a TRANSFER into the same account within 2 steps
--   2. the account has 3+ events within a 3-step window
--
-- Note: PaySim labels fraud on independent transactions, and no fraud
-- CASH_OUT account ever appears as nameDest of a fraud TRANSFER, so this
-- rule scores 0 recall by data construction, not rule design. Kept as a
-- realistic production-style velocity signal.

WITH transactions AS (
    SELECT *
    FROM read_csv('data/PS_20174392719_1491204439457_log.csv',
                  header = true,
                  auto_detect = true)
),
account_events AS (
    SELECT nameOrig AS account, step, 'OUT' AS direction,
           type, amount, isFraud
    FROM transactions
    WHERE type IN ('TRANSFER', 'CASH_OUT')
    UNION ALL
    SELECT nameDest AS account, step, 'IN' AS direction,
           type, amount, isFraud
    FROM transactions
    WHERE type = 'TRANSFER'
),
windowed AS (
    SELECT
        e.*,
        LAG(direction) OVER (
            PARTITION BY e.account
            ORDER BY e.step
        )                                         AS prev_direction,
        LAG(step) OVER (
            PARTITION BY e.account
            ORDER BY e.step
        )                                         AS prev_step,
        COUNT(*) OVER (
            PARTITION BY e.account
            ORDER BY e.step
            RANGE BETWEEN 2 PRECEDING AND CURRENT ROW
        )                                         AS events_in_window,
        MAX(CASE WHEN direction = 'IN' THEN 1 ELSE 0 END) OVER (
            PARTITION BY e.account
            ORDER BY e.step
            RANGE BETWEEN 2 PRECEDING AND CURRENT ROW
        )                                         AS inflow_in_window
    FROM account_events e
),
alerts AS (
    SELECT
        w.*,
        (w.direction = 'OUT'
         AND w.type = 'CASH_OUT'
         AND w.inflow_in_window = 1)               OR
        (w.events_in_window >= 3)                  AS rule_fired
    FROM windowed w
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