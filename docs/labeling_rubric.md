# Labeling Rubric: Gray-Case Review for Fraud Analysts

Companion to `docs/gray_cases_sample.csv` (19 real cases sampled from the
PaySim account-drain backtest: 8 false positives, 11 false negatives across
three miss causes). Use this when an alert doesn't cleanly fit
"Confirmed Fraud" or "Legitimate".

## 1. Labeling criteria

**Confirmed Fraud**: label when at least one hard signal plus one
corroborating signal is present:
- Funds leave an account with no plausible business purpose (no matching
  incoming flow, no prior relationship with the beneficiary).
- Account is drained in whole or part within seconds/minutes of a
  takeover-pattern transfer in, and the recipient is new or high-risk.

**Legitimate (False Positive)**: label when the drain has a mundane
explanation:
- Known beneficiary / recurring counterparty (payroll, loan repayment,
  self-transfer between own accounts).
- Destination is a merchant, ATM network, or bank internal account.
- Balance math closes cleanly (`oldbalanceOrg - amount = newbalanceOrig`)
  and the account has normal activity history around the event.
- Amount matches the account's typical outflow size.

**Escalate / Needs Info**: the default when neither bucket fits:
- Balance fields are inconsistent or stale (common in this dataset; see
  GC-001: amount 286,751.25 vs. oldbalanceOrg 13,315.0).
- Ledger math is internally impossible (`amount > oldbalanceOrg` yet
  `newbalanceOrig = 0`): a data-quality flag, not fraud evidence by
  itself. The balance snapshots are unreliable here (section 3, item 4),
  so escalate rather than confirm.
- Beneficiary account is new (< 30 days old) or has no history.
- Transaction sits near a threshold boundary ($10k, $100k, $250k).
- Missing context: device/session data, account age, prior beneficiary list.

Rule of thumb: **never force a gray case into Confirmed Fraud or Legitimate
without at least one corroborating signal**; mislabels poison the
precision/recall numbers the rule-tuning engine learns from.

## 2. Patterns in the sample (from `gray_cases_sample.csv`)

**False positives (8 cases, GC-001…GC-008):**
- All are TRANSFER or CASH_OUT that legitimately zero the origin account;
  the drain rule can't tell "emptying on purpose" from "emptying by theft".
- Many have *broken balance math anyway* (GC-001: amount 286,751.25 >
  oldbalanceOrg 13,315.0; GC-004: amount 244,985.51 vs. oldbalanceOrg 651.0). In
  production these would be data-quality issues; here they mean the FP
  population is contaminated with cases the balance-mismatch rule (02)
  would also flag.
- Amounts span $37K–$319K (GC-007: 37,151.33 to GC-003: 318,943.15); none
  exceed $500K in this sample.

**False negatives (11 cases), three distinct miss causes:**
1. **Under-threshold fraud** (GC-009…GC-012): amounts of $2,784.51–$4,791.06
   (GC-010 to GC-009) that still fully drain the account
   (`amount = oldbalanceOrg`, newbalance 0). The $10k threshold structurally
   cannot catch these.
2. **Residual balance** (GC-013…GC-016): fraud drains *most* but not all
   of the account (GC-013: 10.59M balance, 10M sent, 585,396.14 left). The
   `newbalanceOrig = 0` condition misses partial drains; all four cases
   (GC-013…GC-016) show destination balances stuck at 0 (ledger not updated).
3. **Zero displayed balance** (GC-017…GC-019): `oldbalanceOrg = 0` yet
   large amounts move out; the balance field is stale or fabricated.
   The `oldbalanceOrg > 0` condition skips these; GC-017 moves
   $1,933,920.80 from a zero-displayed balance (destination
   1,283,762.85 → 3,217,683.65).

## 3. Signals to request from Data Science / Product

To separate these edge cases cleanly, request (in priority order):

1. **Device fingerprint / session ID per transaction**: would instantly
   separate GC-type takeovers (new device, new geo, new session) from
   legit outflows on the user's usual device. Highest value for both FP
   reduction and under-threshold FN detection.
2. **Account age + tenure at transaction time**: drains from recently
   opened accounts are far more suspicious; also helps the residual-balance
   cases (young account + partial drain = mule staging).
3. **Prior beneficiary history per account** (count, first-seen date,
   cumulative amount): "first time sending to this beneficiary, and it
   empties the account" is the cleanest single discriminator between the
   FP and FN populations above.
4. **Real-time ledger balance (not the snapshot columns)**: `oldbalanceOrg`
   is unreliable here (zero-displayed-balance FNs, broken math in FPs).
   A verified-balance feed would let the drain rule key on actual balance
   deltas instead of display fields.
5. **Beneficiary account risk score / merchant flag**: would auto-resolve
   the merchant-destination FPs and flag drains from zero-displayed
   balances (GC-017…GC-019).
6. **Threshold-free companion rule** (*now implemented as
   `sql/04_high_recall_drain.sql`): a "full drain regardless of amount"
   signal (`newbalanceOrig = 0`, no amount floor) to recover the under-$10k
   fraud cases, plus a "partial drain ≥ 30% of balance + destination-ledger
   mismatch" branch for the residual-balance cases. Together they lift recall
   from 94.36% to 99.26%.
