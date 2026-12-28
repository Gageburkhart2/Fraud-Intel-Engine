-- Pre-authorization feature: amount-to-opening-balance ratio plus destination-history
-- aggregates (prior count, prior amount, age in steps) for transfer/cash-out rows.
-- Excludes newbalanceOrig, oldbalanceDest, newbalanceDest to avoid label leakage
-- (PaySim cancels fraud rows); oldbalanceOrg still carries some leakage risk.
SELECT
    step,
    type,
    amount,
    nameOrig,
    nameDest,
    oldbalanceOrg,
    isFraud,
    amount / NULLIF(oldbalanceOrg, 0) AS amount_ratio,
    COUNT(*) OVER (
        PARTITION BY nameDest ORDER BY step
        RANGE BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
    ) AS dest_prior_count,
    COALESCE(SUM(amount) OVER (
        PARTITION BY nameDest ORDER BY step
        RANGE BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
    ), 0) AS dest_prior_amount,
    step - MIN(step) OVER (
        PARTITION BY nameDest ORDER BY step
        RANGE BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
    ) AS dest_age_steps
FROM read_csv('data/PS_20174392719_1491204439457_log.csv')
WHERE type IN ('TRANSFER', 'CASH_OUT')