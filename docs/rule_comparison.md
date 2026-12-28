# Rule Comparison: PaySim Baseline Run

Generated 2026-12-28 by running `sql/00_baseline.sql` through `sql/04_high_recall_drain.sql`
with DuckDB (`.venv/bin/python`). Ground truth: 8,213 fraud transactions,
~$12.06B fraud dollars across 6,603,671 transactions.

## Baseline profile (00_baseline.sql)

Fraud exists only in TRANSFER and CASH_OUT:

| type | total_txns | fraud_txns | fraud_rate_pct | fraud_dollars |
|---|---|---|---|---|
| TRANSFER | 532,909 | 4,097 | 0.7688% | $6,067,213,184.01 |
| CASH_OUT | 2,237,500 | 4,116 | 0.184% | $5,989,202,243.83 |
| CASH_IN | 1,399,284 | 0 | 0% | $0 |
| PAYMENT | 2,151,495 | 0 | 0% | $0 |
| DEBIT | 41,432 | 0 | 0% | $0 |

## Rule comparison (01–04)

| rule | total_alerts | true_positives | false_positives | precision_pct | recall_pct | FP_rate_pct | fraud_dollars_prevented | pct_fraud_dollars_caught |
|---|---|---|---|---|---|---|---|---|
| 01_account_drain | 1,180,854 | 7,750 | 1,173,104 | 0.6563% | 94.36% | 18.46% | $10,546,856,451.09 | 87.48% |
| 02_balance_mismatch | 2,661,870 | 5,339 | 2,656,531 | 0.2006% | 65.01% | 41.81% | $7,497,066,275.26 | 62.18% |
| 03_velocity_burst | 10,786 | 0 | 10,786 | 0% | 0% | 0.17% | $0 | 0% |
| 04_high_recall_drain | 1,254,964 | 8,152 | 1,246,812 | 0.6496% | 99.26% | 19.62% | $11,866,439,249.26 | 98.42% |

## Findings

1. **Account drain** is the strongest standalone signal: 94% recall, 87% of fraud
   dollars, but precision is only 0.66%; CASH_OUT legitimately zeroes accounts.
2. **Balance mismatch** catches 65% of fraud on its own; noise comes mostly from
   PaySim not updating destination balances consistently for merchant accounts.
3. **Velocity/chaining scores 0 recall by data construction, not rule design**:
   verified that no fraud CASH_OUT account ever appears as the `nameDest` of any
   TRANSFER in PaySim: fraud labels are assigned to independent transactions,
   not simulated fund-flow chains. The rule remains a realistic production-style
   signal and is kept as such.
4. **04_high_recall_drain** closes two of the three known FN classes of rule 01:
   dropping the $10k floor (branch A) plus a partial-drain branch requiring
   ≥30% of balance and a destination-ledger mismatch (branch B) lifts recall
   from 94.36% to **99.26%** and fraud-dollar capture from 87.48% to **98.42%**
   ($11.87B prevented), at the cost of +73,708 false positives over rule 01.
   Rejected variants: 50% ratio branch (same recall minus 33 TP, ~$327M fewer
   dollars); zero-displayed-balance dest branch (~600k extra alerts, 21 fewer
   TP). The remaining 94 FNs (52 small partial transfers, 41 zero-balance,
   1 large partial cash-out) are unrecoverable from snapshot columns alone.
5. Next iteration candidate: combine drain ∩ mismatch to trade a little recall
   for materially higher precision.
