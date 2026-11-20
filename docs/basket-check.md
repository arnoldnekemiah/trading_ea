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
