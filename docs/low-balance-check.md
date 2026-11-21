# The low-balance preset: is there a safer version?

Checked 2026-11-20 with `python -m tools.tester.lowbalance` (EA 0.9.1, the lab terminal's Strategy Tester, model
"1 minute OHLC", Exness demo history). Nothing here changes a preset: that is the owner's decision (PRD section 16
B33).

## Answer

**Lower risk makes the preset slower to lose, not safe.**

- On 2023-01 to 2025-10 all four versions lost 60% of a 100 USD account and were switched off by the drawdown
  limit. As shipped that took 16 days. With the minimum lot capped at 5% it took 7 weeks, and at 3% about 11 to
  12 months.
- On the holdout year the shipped version ran up to 479 USD, then fell 65% and was switched off at 168 USD. The
  5% and 3% versions lost 60% and were switched off. Only version D ended above 100 USD (111 USD, after falling
  to 52).
- **D's holdout result is not evidence.** Its four pairs were dropped because they lost on this same year.

The reason is the one the other checks found: the trades have no edge. A smaller size loses the same share more
slowly. What the safer versions do change is how violent a day can be: the largest risk on one trade falls from
19% of the account to 3%.

## What was compared

The owner's own settings (every engine on), 100 USD, the preset's own loss limits (40% a day, 60% drawdown). The
variants were fixed before any run:

| Variant | Minimum lot allowed while it risks at most | Open trades a pair | Open risk cap | Pairs |
|---|---|---|---|---|
| A (as shipped) | 20% | 2 | none | all |
| B | 5% | 1 | 25% | all |
| C | 3% | 1 | 25% | all |
| D | 3% | 1 | 25% | without E1L GBPUSD, E2 GBPUSD, E3 EURUSD, E3 USDJPY |

Once a loss limit switches the EA off it stays off, so a run's trade count and end balance stop there.

## Choosing period: 2023-01-02 to 2025-10-15, from 100 USD

| Variant | Trades | End | Highest | Lowest | Deepest fall | Risk a trade: median, max | Refused | Switched off by a loss limit |
|---|---|---|---|---|---|---|---|---|
| A: as shipped: minimum lot up to 20% risk, 2 open a pair | 73 | 31.88 | 100.00 | 31.88 | 68% | 3.6%, 19.0% | 8 | 2023.01.18 (drawdown 61.05% >= limit 60%) |
| B: minimum lot up to 5%, 1 open a pair, open risk 25% | 133 | 39.43 | 100.00 | 39.43 | 61% | 2.3%, 5.0% | 155 | 2023.02.22 (drawdown 60.20% >= limit 60%) |
| C: minimum lot up to 3%, 1 open a pair, open risk 25% | 541 | 43.24 | 103.56 | 41.49 | 60% | 1.8%, 3.0% | 1209 | 2023.12.01 (drawdown 60.20% >= limit 60%) |
| D: C without the four losing pairs | 506 | 40.29 | 103.71 | 40.29 | 61% | 1.7%, 3.0% | 1212 | 2023.12.31 (drawdown 60.47% >= limit 60%) |

- A trades by symbol: BTCUSD 27, XAUUSD 24, USDJPY 9, EURUSD 8, GBPUSD 5
- B trades by symbol: BTCUSD 76, EURUSD 20, USDJPY 16, XAUUSD 15, GBPUSD 6
- C trades by symbol: BTCUSD 286, USDJPY 99, EURUSD 91, GBPUSD 50, XAUUSD 15
- D trades by symbol: BTCUSD 305, USDJPY 90, EURUSD 76, XAUUSD 21, GBPUSD 14

## Holdout: 2025-10-16 to 2026-11-01, from 100 USD

| Variant | Trades | End | Highest | Lowest | Deepest fall | Risk a trade: median, max | Refused | Switched off by a loss limit |
|---|---|---|---|---|---|---|---|---|
| A: as shipped: minimum lot up to 20% risk, 2 open a pair | 325 | 167.73 | 478.80 | 97.67 | 65% | 2.6%, 18.5% | 49 | 2025.12.18 (drawdown 60.44% >= limit 60%) |
| B: minimum lot up to 5%, 1 open a pair, open risk 25% | 148 | 39.96 | 100.00 | 39.96 | 60% | 2.5%, 5.0% | 445 | 2026.01.24 (drawdown 60.06% >= limit 60%) |
| C: minimum lot up to 3%, 1 open a pair, open risk 25% | 120 | 39.31 | 100.00 | 39.31 | 61% | 2.0%, 3.0% | 707 | 2026.03.16 (drawdown 60.01% >= limit 60%) |
| D: C without the four losing pairs | 297 | 111.35 | 113.66 | 51.82 | 48% | 1.6%, 3.0% | 1506 | no |

- A trades by symbol: BTCUSD 163, XAUUSD 98, GBPUSD 28, EURUSD 19, USDJPY 17
- B trades by symbol: BTCUSD 58, GBPUSD 34, USDJPY 29, EURUSD 27
- C trades by symbol: USDJPY 39, GBPUSD 31, EURUSD 28, BTCUSD 22
- D trades by symbol: USDJPY 103, BTCUSD 100, EURUSD 81, GBPUSD 13

`Refused` counts signals the risk rules turned down (mostly: the minimum lot would risk more than the cap).
`Deepest fall` is from a high of the balance to a later low, on closed trades.


## Reading the tables

- **Gold drops out of the safer versions.** At 3% or 5% a 100 USD account cannot afford gold's smallest lot
  (15 to 25 USD at its stop), so those signals are refused: 15 to 21 gold trades in three years, none in the
  holdout. The account trades BTCUSD and the three forex pairs.
- **Most signals are refused** in C and D (1,200 to 1,500 of them). The preset then trades far less than "as many
  trades as the engines find".
- **The shipped version's 479 USD peak** came from the same thing that sank it: two trades a pair at up to 19%
  each. Two real days showed both sides (+51 USD, then -47 USD on single gold breakouts).

## Options for the owner

1. **Keep the preset as it is.** It does what was asked for (a small balance trades everything), and the install
   guide states the risk.
2. **Change it to C** (minimum lot up to 3%, one open trade a pair, open risk 25%). The account lasts months
   instead of weeks and no single trade can take a fifth of it. It no longer trades gold on a small balance.
3. **Lower the drawdown limit as well.** Every version ended at the 60% limit, so the limit is what decides how
   much is lost. This was not one of the variants and was not run.

None of the three makes the account grow. That needs an engine that passes the gate (`docs/validation.md`).

## Not verified

- Real ticks: these runs use one-minute bars. Fills and slippage on a small live account will differ.
- The 100 USD starting point: a 10 or 20 USD account refuses even more trades.
