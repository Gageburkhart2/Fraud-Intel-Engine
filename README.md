# PaySim Fraud Intelligence & Rule-Tuning Engine

A DuckDB-powered rule engine that profiles fraud in the PaySim synthetic transaction dataset, tests four detection rules (account drain, balance mismatch, velocity burst, high-recall drain), backtests dollar thresholds to recommend a review-priority cutoff, and ranks a daily review queue using information available before posting. Every number below comes from real runs against the 6,362,620-row dataset; no invented metrics.

## Rule Comparison (sql/00–04)

**Limitation:** PaySim cancels fraudulent transactions, so balance columns can leak the label. These are post-transaction detection rules. Additionally, in the training period every transaction where amount equals the sender's opening balance is fraud (5,654 of 5,654), an artifact of PaySim's fraud generator; results that use this signal should not be read as real-world performance.

Full period. Ground truth: 8,213 fraud transactions, ~$12.06B fraud dollars.

| rule | total_alerts | true_positives | false_positives | precision_pct | recall_pct | FP_rate_pct | fraud_dollars_prevented | pct_fraud_dollars_caught |
|---|---|---|---|---|---|---|---|---|
| 01_account_drain | 1,180,854 | 7,750 | 1,173,104 | 0.6563% | 94.36% | 18.46% | $10,546,856,451.09 | 87.48% |
| 02_balance_mismatch | 2,557,556 | 4,659 | 2,552,897 | 0.1822% | 56.73% | 40.18% | $6,552,783,892.88 | 54.35% |
| 03_velocity_burst | 10,786 | 0 | 10,786 | 0% | 0% | 0.17% | $0 | 0% |
| 04_high_recall_drain | 1,224,646 | 8,152 | 1,216,494 | 0.6657% | 99.26% | 19.14% | $11,866,439,249.26 | 98.42% |

## Threshold Backtest (account-drain rule, src/backtest.py)

Recommended review-priority threshold: **$250,000**: 81.33% of fraud dollars captured at 6.87% FP rate (test period, step > 520).

| threshold | total_alerts | true_positives | false_positives | precision_pct | recall_pct | false_positive_rate_pct | fraud_dollars_prevented | pct_fraud_dollars_caught |
|---|---|---|---|---|---|---|---|---|
| 10000 | 57,226 | 2,286 | 54,940 | 3.9947 | 93.9967 | 19.7497 | 3,040,627,483.46 | 83.8238 |
| 50000 | 52,538 | 2,080 | 50,458 | 3.9590 | 85.5263 | 18.1386 | 3,034,259,026.82 | 83.6482 |
| 100000 | 43,959 | 1,852 | 42,107 | 4.2130 | 76.1513 | 15.1365 | 3,017,782,043.04 | 83.1940 |
| 250000 | 20,543 | 1,446 | 19,097 | 7.0389 | 59.4572 | 6.8650 | 2,950,122,859.76 | 81.3287 |
| 500000 | 6,844 | 1,058 | 5,786 | 15.4588 | 43.5033 | 2.0799 | 2,810,653,827.00 | 77.4839 |

## Pre-Authorization Scoring (src/score.py)

Transactions are ranked daily in the test period (step > 520, 10 days). Score: +4 if amount equals the opening balance, +1 if the destination is new, +1 if amount is $500,000 or more. Ties are ordered by amount. Weights were set from training-period fraud rates.

| queue: top 100 per day | fraud cases | precision | fraud $ captured |
|---|---|---|---|
| with balance ratio | 996 | 99.60% | 74.78% |
| without balance ratio | 548 | 54.80% | 62.50% |
| baseline: amount only | 454 | 45.40% | 70.78% |

**Headline:** without the balance ratio, the score finds 94 more fraud cases than sorting by amount, but captures fewer fraud dollars (62.50% vs. 70.78%).

**Caveats:** the balance-ratio result reflects a PaySim artifact. The test period is far more fraud-heavy than training, so precision would not carry over to a normal mix. Full results for larger queues are in `docs/results/score_output.txt`.

## Repository Structure

```
fraud-intel-engine/
├── data/
│   └── PS_20174392719_1491204439457_log.csv   # PaySim dataset (never modify)
├── sql/
│   ├── 00_baseline.sql                        # fraud profile by transaction type
│   ├── 01_account_drain.sql                   # full-drain rule on TRANSFER/CASH_OUT
│   ├── 02_balance_mismatch.sql                # ledger arithmetic integrity rule
│   ├── 03_velocity_burst.sql                  # chained outflow rule (window counts)
│   ├── 04_high_recall_drain.sql               # threshold-free max-recall drain variant
│   ├── 05_rule04_misses.sql                   # breakdown of rule 04 misses
│   └── features/
│       └── preauth.sql                        # amount-ratio + destination-history features
├── src/
│   ├── backtest.py                            # threshold backtest → docs/backtest_results.csv
│   ├── run_all.py                             # runs all rule SQL, writes docs/results/
│   ├── make_gray_sample.py                    # samples gray cases → docs/gray_cases_sample.csv
│   ├── build_features.py                      # preauth.sql → data/features.parquet
│   ├── profile_features.py                    # buckets features, prints fraud rates
│   └── score.py                               # ranks the daily review queue
├── tests/
│   └── test_preauth.py                        # window-frame regression test
└── docs/
    ├── results/                               # rule and scoring outputs
    ├── rule_comparison.md                     # baseline profile + rule comparison
    ├── backtest_results.csv                   # threshold sweep output
    ├── gray_cases_sample.csv                  # 19 real ambiguous cases
    ├── labeling_rubric.md                     # analyst labeling guide
    └── fraud_intel_brief.md                   # executive brief
```

## Run Locally

Requires Python 3 with the packages in `requirements.txt`, plus the
PaySim dataset in `data/` (gitignored: 471MB, exceeds GitHub's file limit;
download `PS_20174392719_1491204439457_log.csv` from the official
[Kaggle mirror](https://www.kaggle.com/datasets/ealaxi/paysim1)).

```bash
# create venv and install deps
python -m venv .venv
.venv/bin/pip install -r requirements.txt

# run all rule SQL (writes docs/results/)
.venv/bin/python src/run_all.py

# full threshold backtest (writes docs/backtest_results.csv)
.venv/bin/python src/backtest.py

# regenerate the gray-case sample
.venv/bin/python src/make_gray_sample.py

# build the pre-authorization feature table (data/features.parquet)
.venv/bin/python src/build_features.py

# bucket the features and print fraud rates per bucket
.venv/bin/python src/profile_features.py

# rank the daily review queue
.venv/bin/python src/score.py

# run tests
.venv/bin/python -m pytest tests
```