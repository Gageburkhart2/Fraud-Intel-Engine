# PaySim Fraud Intelligence & Rule-Tuning Engine

A DuckDB-powered rule engine that profiles fraud in the PaySim synthetic transaction dataset, tests four detection rules (account drain, balance mismatch, velocity burst, high-recall drain), and backtests dollar thresholds to recommend a production alert cutoff. Every number below comes from real runs against the 6.6M-row dataset; no invented metrics.

## Rule Comparison (sql/00–04)

Ground truth: 8,213 fraud transactions, ~$12.06B fraud dollars.

| rule | total_alerts | true_positives | false_positives | precision_pct | recall_pct | FP_rate_pct | fraud_dollars_prevented | pct_fraud_dollars_caught |
|---|---|---|---|---|---|---|---|---|
| 01_account_drain | 1,180,854 | 7,750 | 1,173,104 | 0.6563% | 94.36% | 18.46% | $10,546,856,451.09 | 87.48% |
| 02_balance_mismatch | 2,661,870 | 5,339 | 2,656,531 | 0.2006% | 65.01% | 41.81% | $7,497,066,275.26 | 62.18% |
| 03_velocity_burst | 10,786 | 0 | 10,786 | 0% | 0% | 0.17% | $0 | 0% |
| 04_high_recall_drain | 1,254,964 | 8,152 | 1,246,812 | 0.6496% | 99.26% | 19.62% | $11,866,439,249.26 | 98.42% |

## Threshold Backtest (account-drain rule, src/backtest.py)

Recommended production threshold: **$250,000**: 84.96% of fraud dollars prevented at 7.37% FP rate.

| threshold | total_alerts | true_positives | false_positives | precision_pct | recall_pct | false_positive_rate_pct | fraud_dollars_prevented | pct_fraud_dollars_caught |
|---|---|---|---|---|---|---|---|---|
| 10000 | 1,180,854 | 7,750 | 1,173,104 | 0.6563 | 94.3626 | 18.4613 | 10,546,856,451.09 | 87.4792 |
| 50000 | 1,095,522 | 6,994 | 1,088,528 | 0.6384 | 85.1577 | 17.1303 | 10,524,616,700.65 | 87.2947 |
| 100000 | 935,820 | 6,327 | 929,493 | 0.6761 | 77.0364 | 14.6275 | 10,475,373,705.91 | 86.8863 |
| 250000 | 473,132 | 4,927 | 468,205 | 1.0414 | 59.9903 | 7.3682 | 10,242,680,453.02 | 84.9563 |
| 500000 | 157,970 | 3,702 | 154,268 | 2.3435 | 45.0749 | 2.4277 | 9,798,504,404.24 | 81.2721 |

## Repository Structure

```
fraud-intel-engine/
├── data/
│   └── PS_20174392719_1491204439457_log.csv   # PaySim dataset (never modify)
├── sql/
│   ├── 00_baseline.sql                        # fraud profile by transaction type
│   ├── 01_account_drain.sql                   # full-drain rule on TRANSFER/CASH_OUT
│   ├── 02_balance_mismatch.sql                # ledger arithmetic integrity rule
│   ├── 03_velocity_burst.sql                  # chained outflow rule (LAG + window counts)
│   └── 04_high_recall_drain.sql               # threshold-free max-recall drain variant
├── src/
│   ├── backtest.py                            # threshold backtest → docs/backtest_results.csv
│   └── make_gray_sample.py                    # samples gray cases → docs/gray_cases_sample.csv
└── docs/
    ├── rule_comparison.md                     # baseline profile + rule comparison
    ├── backtest_results.csv                   # threshold sweep output
    ├── gray_cases_sample.csv                  # 19 real ambiguous cases
    ├── labeling_rubric.md                     # analyst labeling guide
    └── fraud_intel_brief.md                   # executive brief
```

## Run Locally

Requires Python 3 with `duckdb` and `pandas` (see `requirements.txt`), plus the
PaySim dataset in `data/` (gitignored: 471MB, exceeds GitHub's file limit;
download `PS_20174392719_1491204439457_log.csv` from the official
[Kaggle mirror](https://www.kaggle.com/datasets/ealaxi/paysim1)).

```bash
# create venv and install deps
python -m venv .venv
.venv/bin/pip install -r requirements.txt

# run any SQL rule (prints the summary table)
.venv/bin/python -c "import duckdb; con = duckdb.connect(); print(con.execute(open('sql/01_account_drain.sql').read()).fetchall())"

# full threshold backtest (writes docs/backtest_results.csv)
.venv/bin/python src/backtest.py

# regenerate the gray-case sample
.venv/bin/python src/make_gray_sample.py
```# Fraud-Intel-Engine
