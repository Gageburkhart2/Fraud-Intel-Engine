# Fraud Intelligence Brief: PaySim Account-Drain Analysis

**Date:** 2026-12-28 · **Dataset:** PaySim (6,603,671 transactions, 8,213 fraud txns)

## Fraud Typology & Exposure

Fraud in PaySim exists **exclusively in TRANSFER and CASH_OUT**. CASH_IN, PAYMENT, and DEBIT show zero fraud dollars. The dominant typology is **account drain**: a fraudster moves nearly the full balance of a compromised account in a single high-value transfer/cash-out, often zeroing `newbalanceOrg`.

| Type | Fraud txns | Fraud dollars |
|---|---|---|
| TRANSFER | 4,097 | $6,067,213,184.01 |
| CASH_OUT | 4,116 | $5,989,202,243.83 |
| **Total** | **8,213** | **$12,056,415,427.84** |

Fraud is ~0.12% of transactions but carries 100% of the fraud-dollar exposure (~$1.47M avg per fraud txn).

## Rule Performance & Recommended Threshold

The account-drain rule (`TRANSFER`/`CASH_OUT`, `oldbalanceOrg > 0`, `newbalanceOrig = 0`) was backtested across five dollar thresholds (`docs/backtest_results.csv`):

| Threshold | Alerts | Precision | Recall | FP rate | Fraud $ prevented | % fraud $ caught |
|---|---|---|---|---|---|---|
| $10,000 | 1,180,854 | 0.66% | 94.36% | 18.46% | $10,546,856,451.09 | 87.48% |
| $50,000 | 1,095,522 | 0.64% | 85.16% | 17.13% | $10,524,616,700.65 | 87.29% |
| $100,000 | 935,820 | 0.68% | 77.04% | 14.63% | $10,475,373,705.91 | 86.89% |
| **$250,000** | **473,132** | **1.04%** | **59.99%** | **7.37%** | **$10,242,680,453.02** | **84.96%** |
| $500,000 | 157,970 | 2.34% | 45.07% | 2.43% | $9,798,504,404.24 | 81.27% |

**Recommendation: $250,000 as the production threshold.** It preserves 84.96% of fraud dollars ($10.24B prevented) while cutting alert volume in half vs. $10k (1.18M → 473k) and dropping the false-positive rate from 18.46% to 7.37%, the best dollar-per-review tradeoff on the curve. Going to $500k doubles precision (2.34%) but loses ~11 recall points and ~$444M in prevented fraud dollars; $10k maximizes recall (94.36%) at the cost of overwhelming the review queue with 1.17M false positives.

## High-Recall Upgrade (sql/04_high_recall_drain.sql)

A threshold-free extension of the drain rule closes two of the three known FN classes: branch A drops the $10k floor (full drain, any amount), and branch B flags partial drains of ≥30% of balance that also break the destination ledger. Measured result: **99.26% recall, 98.42% of fraud dollars prevented ($11,866,439,249.26)**, up from 94.36% / 87.48%, at 1,254,964 alerts (19.62% FP rate). The remaining 94 misses (small partial transfers, zero-displayed-balance frauds) are unrecoverable from snapshot columns alone.

## Next Steps

- **Product:** Stand up `04_high_recall_drain` as the primary detection signal (recall-first); keep the $250k drain threshold as the automated block/hold tier to control review volume, and use the gray-case labeling rubric (`docs/labeling_rubric.md`) to triage escalations.
- **Data Science:** (1) Combine drain ∩ balance-mismatch to trade recall for materially higher precision; (2) integrate real-time ledger balances and device/session signals to recover the residual 94 FN cases; PaySim's snapshot balances are demonstrably unreliable.