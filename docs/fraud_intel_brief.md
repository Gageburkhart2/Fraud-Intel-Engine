# Fraud Intelligence Brief: PaySim Account-Drain Analysis

**Date:** 2026-12-28 · **Dataset:** PaySim (6,362,620 transactions, 8,213 fraud txns)

## Fraud Typology & Exposure

Fraud in PaySim exists **exclusively in TRANSFER and CASH_OUT**. CASH_IN, PAYMENT, and DEBIT show zero fraud dollars. The dominant typology is **account drain**: a fraudster moves nearly the full balance of a compromised account in a single high-value transfer/cash-out, often zeroing `newbalanceOrg`.

| Type | Fraud txns | Fraud dollars |
|---|---|---|
| TRANSFER | 4,097 | $6,067,213,184.01 |
| CASH_OUT | 4,116 | $5,989,202,243.83 |
| **Total** | **8,213** | **$12,056,415,427.84** |

Fraud is ~0.13% of transactions but carries 100% of the fraud-dollar exposure (~$1.47M avg per fraud txn).

## Rule Performance & Recommended Threshold

The account-drain rule (`TRANSFER`/`CASH_OUT`, `oldbalanceOrg > 0`, `newbalanceOrig = 0`) was backtested across five dollar thresholds (`docs/backtest_results.csv`):

| Split | Threshold | Alerts | Precision | Recall | FP rate | Fraud $ flagged | % fraud $ caught |
|---|---|---|---|---|---|---|---|
| train | $10,000 | 1,123,628 | 0.4863% | 94.5165% | 18.4023% | $7,506,228,967.63 | 89.0523% |
| train | $50,000 | 1,042,984 | 0.4711% | 85.0026% | 17.0841% | $7,490,357,673.83 | 88.864% |
| train | $100,000 | 891,861 | 0.5018% | 77.4088% | 14.6042% | $7,457,591,662.87 | 88.4753% |
| **train** | **$250,000** | **452,589** | **0.7691%** | **60.2145%** | **7.3912%** | **$7,292,557,593.26** | **86.5174%** |
| train | $500,000 | 151,126 | 1.7495% | 45.736% | 2.4437% | $6,987,850,577.24 | 82.9024% |
| test | $10,000 | 57,226 | 3.9947% | 93.9967% | 19.7497% | $3,040,627,483.46 | 83.8238% |
| test | $50,000 | 52,538 | 3.959% | 85.5263% | 18.1386% | $3,034,259,026.82 | 83.6482% |
| test | $100,000 | 43,959 | 4.213% | 76.1513% | 15.1365% | $3,017,782,043.04 | 83.194% |
| **test** | **$250,000** | **20,543** | **7.0389%** | **59.4572%** | **6.865%** | **$2,950,122,859.76** | **81.3287%** |
| test | $500,000 | 6,844 | 15.4588% | 43.5033% | 2.0799% | $2,810,653,827.00 | 77.4839% |

**Recommendation: $250,000 as the review-priority threshold.** In the test period it captures 81.33% of fraud dollars ($2.95B) while cutting alerts 64% vs. $10k (57,226 → 20,543) and lowering the false positive rate from 19.75% to 6.87%. Going to $500k raises precision from 7.04% to 15.46% but loses about 16 recall points and $139M in captured fraud dollars. $10k has the highest recall (94.00%) but produces 54,940 false positives.

## High-Recall Upgrade (sql/04_high_recall_drain.sql)

A threshold-free extension of the drain rule closes two of the three known FN classes: branch A drops the $10k floor (full drain, any amount), and branch B flags partial drains of ≥30% of balance that also break the destination ledger. Measured result: **99.2573% recall, 98.4243% of fraud dollars flagged ($11,866,439,249.26)**, up from 94.3626% / 87.4792%, at 1,224,646 alerts (19.1441% FP rate). The remaining misses (61 total; 20 `partial_under_30pct`, 41 `zero_old_balance`) are unrecoverable from snapshot columns alone.

## Next Steps

- **Product:** Use `04_high_recall_drain` only for after-the-fact detection, not as a live queue. Test a ranked pre-authorization queue (`src/score.py`) on realistic data before any production use, and keep $250k as a review-priority tier, not an auto-block.
- **Data Science:** (1) Combine drain ∩ balance-mismatch to trade recall for materially higher precision; (2) integrate real-time ledger balances and device/session signals to recover the residual FN cases (61); PaySim's snapshot balances are demonstrably unreliable.

## Limitations

- **Label leakage:** PaySim cancels fraudulent transactions, so the balance
  columns can leak the `isFraud` label. Rules that lean on balance math may
  score higher in this dataset than they would in production.
- **Post-transaction rules:** every rule here fires after the transaction
  completed. They measure detection quality; none can prevent a transaction
  in flight.
- **Simulator artifact:** in the training period, all 5,654 transactions where amount equals the opening balance are fraud. Do not read results that use this signal as real-world performance.
