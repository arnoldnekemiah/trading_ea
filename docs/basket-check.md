# Closing the book at a collective profit or loss: does it help?

Owner's idea, 2026-11-20: start a cycle at the balance. When the cycle's gain (closed plus open trades) reaches a
target, for example +150%, close every trade and start again from the new balance. When the cycle loses a set
share, for example 60%, close every trade too. A variant closes only the winners at the target. Checked with
`python -m tools.tester.basket replay` (all 67 rules are in `out/basket/report.md`).

## Answer

**No. It does not improve the results, and it was not added to the EA.**

- **Your own numbers (+150% / -60%):** these change almost nothing. The +150% target was reached once in a year,
  and the -60% stop sits where the preset's 60% drawdown limit already switches the EA off.
- **The best rule in one period fails in the other.** Taking +5% and stopping at -20% did best on 2023. On the
  holdout year it ended at 41.36 USD where the preset alone ended at 212.72.
- **Without the 60% drawdown limit:**
  - the preset alone falls from 100 to 4.93 and 20.95 USD;
  - four of the five basket rules tried wipe the account out completely on the holdout;
  - the one that doesn't (+150% / -60%) still ends at 31.25 USD after falling 96.5%.

## How it was checked

1. **The trades.** The owner's low-balance settings (`build/presets/exness-low-balance.set`, every engine on) were
   run in the Strategy Tester from 100 USD on 2023-01-02 to 2025-10-15 and on 2025-10-16 to 2026-10-15. The loss
   limits were opened, so every trade the EA would take is in the list: 410 and 749 trades.
   - In the first period the account had fallen to about 5 USD by the end of 2023, too little for the minimum lot,
     so no more trades came.
2. **The replay.** Each trade was replayed on the broker's M1 bars (recorded by the old bot). At every bar close
   the open trades were valued (sells at the ask) and the rule was applied.
3. **The checks on the replay:**
   - the bars match the tester's entry prices to 0.5-0.7% of the stop distance (median);
   - each trade's best and worst point is within 0.1R of the EA's own record.
4. **The drawdown limit** (60%, no new trade once reached) was applied as the preset does.

## Results, with the preset's 60% drawdown limit (as the owner trades it)

| Rule | 2023: end balance | Lowest | Limit reached | Holdout: end balance | Lowest | Limit reached |
|---|---|---|---|---|---|---|
| The preset as it is | 31.88 | 31.52 | 2023-01-18 | 212.72 | 85.75 | 2025-12-17 |
| +150% close all, -60% (the owner's numbers) | 39.39 | 39.39 | 2023-01-18 | 210.01 | 85.75 | 2025-12-17 |
| +120% close winners, -60% | 39.39 | 39.39 | 2023-01-18 | 178.62 | 85.75 | 2025-12-17 |
| +5% close all, -20% (best in 2023) | 45.62 | 44.49 | 2023-07-16 | 41.36 | 41.36 | 2025-11-07 |
| +50% close all, no stop (best on the holdout) | 31.88 | 31.52 | 2023-01-18 | 221.75 | 85.75 | 2025-12-12 |

- **2023:** the preset reaches its 60% limit after 17 days under every rule tried, so every rule loses most of the
  account.
- **The rules that differ, and why:** those with a stop close the open trades at the moment the account is down
  60%. The preset instead leaves them open, and in 2023 they lost about 7 USD more.
- **Noise:** on the holdout the replay's own plain preset reaches the limit a day earlier than the EA did (the EA:
  2025-12-18) and ends at 212.72 USD against the EA's 167.73. So differences of tens of dollars between rules are
  within the replay's error.

## Why it cannot help

The basket rule decides when trades are closed, not which trades are taken. The engines' targets are 2 to 3 times
the stop, with 30-48% winners. Closing everything at a collective profit cuts the winners before their target, and
the losers are the same trades as before. Over a year the trades made about nothing (profit factor 1.02-1.04).

What loses the account is the size of each trade on a small balance. With the minimum lot allowed up to 20% risk,
the median trade risked 2.6% of the account and the largest 18.5%. With steps that large, a near-zero edge falls to
the drawdown limit within weeks.

## What the replay cannot know

- Trades the EA would have added after a rule freed its caps.
- The different sizes it would have chosen on a different balance: each trade keeps its volume.
- The 40% daily loss limit, which was not modelled.

## Group exits in the EA (2026-11-27, PRD 16 B39 and B40)

The owner decided on 2026-11-23 that the EA gets group exits, switched on by default, with up to 6 positions on
one symbol. They are built (EA-FR-56): a total take-profit, a total stop-loss and a lock over the EA's open
positions on one symbol and side, measured in R of the group (what the positions made together over what they
risked at their first stops), not in % of the account as the replay above. This section chooses the default
values and reports what they do. `python -m tools.tester.groups`; 10 runs, all clean (every order with SL and
TP).

### Answer

- **No group exit improved the results.** The variant chosen for the defaults (total take-profit 3R, no total
  stop-loss, lock 0.5R from 1.5R) ended 2.1R below "no group exits" on both periods: it is the one that does
  least harm, as the rule fixed before the runs asked for.
- **A total stop-loss costs.** At 0.6R it closed 243 trades early on 2023 to 2025 and took the result from
  +119.4R to +74.3R, with a deeper fall (16.0% against 12.6%). On the holdout it made +1.8R more. It ships off.
- **The total take-profit was never reached**, at 2R or at 3R, in 34 months and in the holdout year: groups here
  are two or three positions, and their own targets and time exits close them first.
- **The lock alone** (0.25R from 1R) gave back 7.9R and 2.1R.
- This agrees with the replay of 2026-11-20 above: closing trades together decides when they are closed, not
  which are taken.

### What 6 positions a symbol do (group exits off)

| The six combinations, 10,000 USD, 0.5% a trade | 2023-01 to 2025-10 | Holdout |
|---|---|---|
| One trade a pair a day, one open a symbol (`docs/selected-check.md`, A) | 1085 trades, profit factor 1.19, +95.6R, deepest fall 12.8% | 383 trades, 1.13, +25.5R, 9.3% |
| The new defaults: 6 open a symbol, 6 a day, open risk capped at 2%, no adding to a group in loss (N) | 1706 trades, 1.17, +119.4R, 12.6% | 598 trades, 1.07, +28.2R, 12.3% |

More trades and more R in total, at a lower profit factor and, on the holdout, a deeper fall. At most 4
positions were ever open on one symbol. The six were picked on both periods (`docs/selected-check.md`), so both
rows are flattered alike.

### The runs

The six combinations of `tools/tester/selected.py` on the EA's new counts; only the group exits differ.

#### Choosing period: 2023-01-02 to 2025-10-15

| Variant | Trades | Win | Profit factor | Total R | t | R at 1.5x spread | Drawdown | Most open a symbol | Closed by the group |
|---|---|---|---|---|---|---|---|---|---|
| N: group exits off | 1706 | 45% | 1.17 | +119.4 | 2.56 | +88.6 | 12.6% | 4 | 0 (take-profit 0, stop-loss 0) |
| G1: total take-profit 2R, total stop-loss 0.6R, lock 0.25R from 1R | 1722 | 44% | 1.10 | +74.3 | 1.65 | +43.2 | 16.0% | 4 | 243 (take-profit 0, stop-loss 243) |
| G2: no take-profit, total stop-loss 0.6R, lock 0.25R from 1R | 1722 | 44% | 1.10 | +74.3 | 1.65 | +43.2 | 16.0% | 4 | 243 (take-profit 0, stop-loss 243) |
| G3: total take-profit 3R, no stop-loss, lock 0.5R from 1.5R | 1707 | 45% | 1.17 | +117.3 | 2.53 | +86.4 | 12.6% | 4 | 0 (take-profit 0, stop-loss 0) |
| G4: the lock alone: 0.25R from 1R | 1708 | 46% | 1.17 | +111.5 | 2.45 | +80.6 | 13.2% | 4 | 0 (take-profit 0, stop-loss 0) |

#### Holdout: 2025-10-16 to 2026-11-01

| Variant | Trades | Win | Profit factor | Total R | t | R at 1.5x spread | Drawdown | Most open a symbol | Closed by the group |
|---|---|---|---|---|---|---|---|---|---|
| N: group exits off | 598 | 44% | 1.07 | +28.2 | 1.00 | +20.2 | 12.3% | 4 | 0 (take-profit 0, stop-loss 0) |
| G1: total take-profit 2R, total stop-loss 0.6R, lock 0.25R from 1R | 604 | 43% | 1.09 | +30.0 | 1.10 | +22.0 | 14.0% | 4 | 74 (take-profit 0, stop-loss 74) |
| G2: no take-profit, total stop-loss 0.6R, lock 0.25R from 1R | 604 | 43% | 1.09 | +30.0 | 1.10 | +22.0 | 14.0% | 4 | 74 (take-profit 0, stop-loss 74) |
| G3: total take-profit 3R, no stop-loss, lock 0.5R from 1.5R | 598 | 44% | 1.07 | +26.1 | 0.93 | +18.1 | 12.3% | 4 | 0 (take-profit 0, stop-loss 0) |
| G4: the lock alone: 0.25R from 1R | 598 | 45% | 1.07 | +26.1 | 0.95 | +18.2 | 15.5% | 4 | 0 (take-profit 0, stop-loss 0) |


**Chosen for the defaults: G3.** `GroupTakeProfitR` 3.0, `GroupStopLossR` 0 (off), `GroupLockAtR` 1.5,
`GroupLockR` 0.5.

In the Strategy Tester scenario `e1u-groups` (gold breakouts, up to 3 open, the exits set tight so that each is
reached) all three rules ran: 50 trades closed by the total take-profit, 145 by the total stop-loss, 310 stops
moved by the lock, and 201 entries refused because the open positions on that side were in loss together.
