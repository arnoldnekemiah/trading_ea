# The six combinations that lost in neither period, together; and more trades a day

Owner's questions, 2026-11-27: what remains when the losing combinations are removed, what does it do together,
and can the EA take more trades a day that are profitable? Checked with `python -m tools.tester.selected` (EA
0.10.0, the lab terminal's Strategy Tester, model "1 minute OHLC", Exness demo history; 10 runs, all clean: every
order with SL and TP). Nothing here changes the EA or a shipped preset.

## Answer

- **What remains:** E1U, E2 and E3 on gold, E1L on USDJPY and EURUSD, E5 on USDJPY. Out: the scalper, every other
  forex pair of E1L, E2 and E3, E1L on gold, and BTCUSD (never validated).
- **Together they made money in both periods, at a level that is not proof.** With the standard counts: profit
  factor 1.19 on 2023-01 to 2025-10 (+95.6R, 1085 trades) and 1.13 on the holdout (+25.5R, 383 trades, t 1.10).
  The gate asks for 1.3 and a t of 1.64. **And the six were picked because they did not lose on these same two
  periods**, so this sum is flattered: it shows what the selection looks like, not what it will do next.
- **More trades a day: no.** Allowing 3 or 5 a day for each engine adds about one trade a weekday, nearly all of
  them second and later gold breakouts of E1U. Those extra trades made +34R on 2023 to 2025 and **lost on the
  holdout** (-1.5R with 3 a day, -3.9R with 5), while the deepest fall of the holdout grew from 9.5% to 12.9% and
  14.3%. The first trade of the day carries the result; the later ones add risk without adding profit.
- **Letting each engine count its own one trade a day (B) is harmless and adds little:** 8 to 18% more trades,
  the same quality.
- **On 100 USD (S, forex only, the smallest lot up to 2.5% risk):** in 2023 it fell 20% by July and the drawdown
  limit switched it off at 86 USD; on the holdout it ended at 129.70 after falling to 87. One period up, one
  down: on an account this small each trade is 1 to 2.5% of the balance, so the same trades swing it four times
  as hard as at 0.5%.
- **About 1.4 to 1.5 trades a weekday** is what these six give. On the holdout 6 of 13 months ended above zero,
  with losing runs of up to 8 trades (15 on the longer period).

## What was run

`docs/validation.md` runs every engine and pair alone. Six of them lost in neither period: E1U, E2 and E3 on gold,
E1L on USDJPY and EURUSD, E5 on USDJPY. The owner asked what those six do together, and whether the EA can take
more trades a day that are profitable. Four variants, fixed before any run; only the counts differ:

  A  the standard preset's counts: one trade a pair a day (the engines share it), one open a pair, 4 in all
  B  each engine its own count of one a day; 2 open a pair, 6 in all
  C  B with 3 a day for each engine and pair
  D  B with 5 a day for each engine and pair (the low-balance preset's count); 8 open in all

10,000 USD, 0.5% a trade, the loss limits opened so that no run stops part-way, model "1 minute OHLC", on the
choosing period (2023-01-02 to 2025-10-15) and the holdout (2025-10-16 to 2026-11-01).

A fifth run, added after the four and fixed before it was run, for an account of 100 USD on Exness Standard:

  S  the three forex combinations only (gold's smallest lot risks 12 to 25 USD: more than a tenth of the account);
     the smallest lot while it risks at most 2.5%; loss limits 6% a day and 20% drawdown, in force (the settings
     of variant F in docs/small-accounts.md); standard counts

How to read it. The six were picked BECAUSE they did not lose on these two periods, so their sum on the same
periods is flattered: it says what the selection looks like, not what it will do. What the runs can answer is the
second question, because the extra trades were not selected: within a run, the first trade an engine takes on a
pair on a day against the later ones that day.


## Choosing period: 2023-01-02 to 2025-10-15

| Variant | Trades | Win | Profit factor | Total R | t | R at 1.5x spread | Drawdown | Trades a weekday |
|---|---|---|---|---|---|---|---|---|
| A: standard counts: 1 trade a pair a day (shared), 1 open a pair, 4 in all | 1085 | 44% | 1.19 | +95.6 | 2.41 | +73.6 | 12.8% | 1.49 (most in a day: 3) |
| B: each engine its own 1 a day; 2 open a pair, 6 in all | 1275 | 45% | 1.21 | +115.8 | 2.73 | +91.1 | 13.8% | 1.76 (most in a day: 6) |
| C: each engine its own 3 a day; 2 open a pair, 6 in all | 1828 | 46% | 1.20 | +151.6 | 3.15 | +118.7 | 14.1% | 2.52 (most in a day: 8) |
| D: each engine its own 5 a day; 2 open a pair, 8 in all | 1850 | 45% | 1.20 | +145.9 | 3.02 | +112.6 | 14.1% | 2.55 (most in a day: 8) |

The first trade an engine takes on a pair on a day, against its later ones that day:

| Variant | Which trades | Trades | Win | Profit factor | Total R | t | R at 1.5x spread | Drawdown |
|---|---|---|---|---|---|---|---|---|
| A | first of the day | 1085 | 44% | 1.19 | +95.6 | 2.41 | +73.6 | 12.8% |
| B | first of the day | 1275 | 45% | 1.21 | +115.8 | 2.73 | +91.1 | 13.8% |
| C | first of the day | 1272 | 45% | 1.22 | +117.4 | 2.77 | +92.7 | 13.8% |
| C | second and later | 556 | 47% | 1.16 | +34.2 | 1.49 | +26.1 | 6.1% |
| D | first of the day | 1272 | 45% | 1.22 | +117.4 | 2.77 | +92.7 | 13.8% |
| D | second and later | 578 | 46% | 1.13 | +28.5 | 1.22 | +19.9 | 7.3% |

Variant A by engine and pair:

| Engine, pair | Trades | Win | Profit factor | Total R | t | R at 1.5x spread | Drawdown |
|---|---|---|---|---|---|---|---|
| order_block XAUUSD | 103 | 30% | 1.23 | +15.6 | 0.86 | +12.6 | 5.9% |
| range_breakout_london EURUSD | 241 | 42% | 1.08 | +7.9 | 0.41 | +1.6 | 11.4% |
| range_breakout_london USDJPY | 132 | 45% | 1.20 | +13.4 | 0.94 | +8.7 | 5.3% |
| range_breakout_us XAUUSD | 514 | 48% | 1.21 | +42.7 | 1.87 | +36.8 | 6.9% |
| supply_demand XAUUSD | 53 | 45% | 1.28 | +5.9 | 0.65 | +4.4 | 4.0% |
| volume_profile USDJPY | 42 | 50% | 1.54 | +10.2 | 1.16 | +9.4 | 1.8% |

## Holdout: 2025-10-16 to 2026-11-01

| Variant | Trades | Win | Profit factor | Total R | t | R at 1.5x spread | Drawdown | Trades a weekday |
|---|---|---|---|---|---|---|---|---|
| A: standard counts: 1 trade a pair a day (shared), 1 open a pair, 4 in all | 383 | 43% | 1.13 | +25.5 | 1.10 | +19.2 | 9.3% | 1.41 (most in a day: 3) |
| B: each engine its own 1 a day; 2 open a pair, 6 in all | 418 | 43% | 1.12 | +23.2 | 0.96 | +16.6 | 9.5% | 1.54 (most in a day: 4) |
| C: each engine its own 3 a day; 2 open a pair, 6 in all | 623 | 43% | 1.06 | +21.7 | 0.76 | +13.4 | 12.9% | 2.29 (most in a day: 6) |
| D: each engine its own 5 a day; 2 open a pair, 8 in all | 644 | 43% | 1.05 | +19.3 | 0.67 | +10.9 | 14.3% | 2.37 (most in a day: 7) |

The first trade an engine takes on a pair on a day, against its later ones that day:

| Variant | Which trades | Trades | Win | Profit factor | Total R | t | R at 1.5x spread | Drawdown |
|---|---|---|---|---|---|---|---|---|
| A | first of the day | 383 | 43% | 1.13 | +25.5 | 1.10 | +19.2 | 9.3% |
| B | first of the day | 418 | 43% | 1.12 | +23.2 | 0.96 | +16.6 | 9.5% |
| C | first of the day | 418 | 43% | 1.11 | +23.2 | 0.96 | +16.6 | 9.5% |
| C | second and later | 205 | 42% | 0.92 | -1.5 | -0.10 | -3.2 | 10.7% |
| D | first of the day | 418 | 43% | 1.11 | +23.2 | 0.96 | +16.6 | 9.5% |
| D | second and later | 226 | 43% | 0.91 | -3.9 | -0.25 | -5.7 | 12.3% |

Variant A by engine and pair:

| Engine, pair | Trades | Win | Profit factor | Total R | t | R at 1.5x spread | Drawdown |
|---|---|---|---|---|---|---|---|
| order_block XAUUSD | 18 | 39% | 1.34 | +5.9 | 0.81 | +5.7 | 3.3% |
| range_breakout_london EURUSD | 71 | 48% | 1.24 | +7.5 | 0.76 | +5.6 | 3.5% |
| range_breakout_london USDJPY | 64 | 42% | 1.09 | +3.5 | 0.35 | +0.8 | 6.8% |
| range_breakout_us XAUUSD | 206 | 42% | 1.03 | +4.6 | 0.29 | +3.4 | 7.3% |
| supply_demand XAUUSD | 12 | 42% | 1.21 | +0.5 | 0.11 | +0.4 | 3.0% |
| volume_profile USDJPY | 12 | 50% | 1.65 | +3.6 | 0.68 | +3.3 | 1.3% |

## S: 100 USD: the three forex combinations, smallest lot up to 2.5% risk, limits 6% a day and 20% drawdown

| Period | Trades | End | Highest | Lowest | Deepest fall | Risk a trade: median, max | Refused | Switched off by a loss limit |
|---|---|---|---|---|---|---|---|---|
| 2023-01-02 to 2025-10-15 | 69 | 86.16 | 108.98 | 86.16 | 21% | 1.6%, 2.4% | 32 | 2023.07.17 (drawdown 20.01% >= limit 20%) |
| 2025-10-16 to 2026-11-01 | 133 | 129.70 | 130.41 | 87.15 | 19% | 1.1%, 2.5% | 36 | no |


## Where the extra trades come from (variant C, exploratory)

| Second and later trades of the day | 2023-01 to 2025-10 | Holdout |
|---|---|---|
| E1U gold | 503 trades, profit factor 1.18, +31.5R | 186 trades, 1.01, +5.5R |
| E1L USDJPY | 19 trades, 0.57, -6.5R | 11 trades, 0.19, -7.1R |
| E1L EURUSD | 20 trades, 2.01, +6.9R | 8 trades, 1.08, +0.2R |
| E2, E3, E5 | 14 trades in all | none |

## The presets

`python -m tools.tester.selected presets` writes three files for the owner to load (never shipped: engines are on
in them, and none passed the gate). They carry no licence input, so loading one keeps the key already typed in.

| File | What | For |
|---|---|---|
| `build/presets/exness-selected.set` | The six, the standard preset's risk: 0.5% a trade, 1 trade a pair a day, limits 2% a day and 10% drawdown (variant A, with the limits in force) | An account that can size 0.5%: a cent account, or about 3,000 USD and more on Standard (gold's smallest lot risks 12 to 25 USD) |
| `build/presets/exness-selected-small.set` | E1L on USDJPY and EURUSD and E5 on USDJPY; the smallest lot while it risks at most 2.5%; limits 6% a day and 20% drawdown (variant S) | About 100 USD on Standard |
| `build/presets/exness-selected-small-gold.set` | All six with gold; the smallest lot while it risks at most 20%; limits 40% a day and 60% drawdown (SG) | About 100 USD on Standard, for an owner who accepts a gold trade of up to a fifth of the account |

## Gold on 100 USD (SG, added 2026-11-27 on the owner's request)

The owner runs the small preset and needs gold in it. Gold's smallest lot risks 12 to 25 USD at its stop, so on
about 100 USD it trades only with the low-balance preset's risk settings: the smallest lot while it risks at most
20%, loss limits 40% a day and 60% drawdown. All six combinations, standard counts; fixed before the run.
`build/presets/exness-selected-small-gold.set`.

| Period | Trades | End | Highest | Lowest | Deepest fall | Risk a trade: median, max | Refused | Switched off by a loss limit |
|---|---|---|---|---|---|---|---|---|
| 2023-01-02 to 2025-10-15 | 1083 | 743.63 | 746.85 | 79.66 | 32% | 1.6%, 15.7% | 1064 | no |
| 2025-10-16 to 2026-11-01 | 35 | 52.95 | 134.56 | 51.32 | 62% | 2.9%, 19.7% | 70 | 2025.12.04 (drawdown 60.33% >= limit 60%) |

The same settings multiplied the account by seven in one period and lost 62% from its high in seven weeks of the
other, where the drawdown limit switched the EA off at about half the starting balance. The forex-only preset (S)
ended that year at 129.70 after a fall of 19%. This is what a trade of up to a fifth of the account does; it says
nothing about which of the two the next year will be.

## What this does not show

- A clean out-of-sample result: both periods were used to pick the six.
- Real ticks: the model is "1 minute OHLC".
- Variant A with its loss limits in force over the whole period: the runs opened them to see every trade. With
  the standard 10% drawdown limit a run stops at the first 10% fall (the deepest was 12.8%).
