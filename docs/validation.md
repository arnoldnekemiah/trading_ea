# Validation: the gate of PRD 9.3, per preset

Last updated 2026-11-20 (version 0.9.1). Owner: the vendor. A preset ships switched **on** only when every row of
its table says "pass". Today **no preset passes**: every engine ships switched off and is labelled experimental in
the inputs, the install guide and the website.

## Where the numbers stand

The numbers below are the EA's own, from the lab terminal's Strategy Tester on the Exness demo server's history
(`python -m tools.tester.hours`, 2026-11-20, EA 0.9.0; the trading rules of 0.9.1 are the same). Model "1 minute
OHLC", 10,000 USD, 0.5% risk, the shipped standard preset's caps, one engine and one pair a run.

Two things to know when reading them:

- **They are not a walk-forward.** Each run uses one fixed group of settings over 2023-01-02 to 2025-10-15. The
  old bot's lab chose those settings on the same years, so this period flatters them. A true walk-forward would
  be no better. The row is filled in to show how far each preset is from the bar, and every one misses it even so.
- **The holdout** (2025-10-16 to 2026-11-01) was run once with the same settings. The old bot's lab had already
  looked at this year, so it is a check and not a clean test.

Two searches for something better found nothing (`docs/hours-check.md`, `docs/strategy-search.md`): no extra
hours, no other rule and no time of day passed.

## Gate tables

### E1 US-open range breakout, XAUUSD M5 (Exness Standard)

| Check | Bar | Result | |
|---|---|---|---|
| Profit factor after costs, 2023-01 to 2025-10 (fixed settings) | >= 1.3 | 1.24 | fail |
| Trades | >= 100 | 660 | pass |
| t-statistic of the average R | >= 1.64 | 2.19 | pass |
| Still profitable with the spread 1.5 times wider | yes | +48.6R | pass |
| Maximum drawdown at 0.5% risk | <= 15% | 10.2% | pass |
| Holdout year | profitable | 232 trades, +0.8R, +84 USD, profit factor 1.02: flat | pass, barely |
| Demo forward test | >= 8 weeks, results inside the backtest's range | not started | open |

**Does not pass the gate: ships switched off, labelled experimental.** It is the nearest of all: the old bot's
walk-forward gave it a profit factor of 1.12 (t 1.0), and the second search's 1.13 (t 1.09).

### E1 London-open range breakout, XAUUSD M15 (Exness Standard)

| Check | Bar | Result | |
|---|---|---|---|
| Profit factor after costs, 2023-01 to 2025-10 (fixed settings) | >= 1.3 | 0.98 | fail |
| Trades | >= 100 | 86 | fail |
| t-statistic of the average R | >= 1.64 | 0.08 | fail |
| Still profitable with the spread 1.5 times wider | yes | -1.6R | fail |
| Maximum drawdown at 0.5% risk | <= 15% | 12.3% | pass |
| Holdout year | profitable | 13 trades, +5.0R: too few to mean anything | pass |
| Demo forward test | >= 8 weeks, results inside the backtest's range | not started | open |

**Does not pass the gate: ships switched off, labelled experimental.**

### E2 Order block, XAUUSD M15 (Exness Standard)

| Check | Bar | Result | |
|---|---|---|---|
| Profit factor after costs, 2023-01 to 2025-10 (fixed settings) | >= 1.3 | 1.23 | fail |
| Trades | >= 100 | 105 | pass |
| t-statistic of the average R | >= 1.64 | 0.96 | fail |
| Still profitable with the spread 1.5 times wider | yes | +14.5R | pass |
| Maximum drawdown at 0.5% risk | <= 15% | 5.4% | pass |
| Holdout year | profitable | 19 trades, +4.9R: too few to mean anything | pass |
| Demo forward test | >= 8 weeks, results inside the backtest's range | not started | open |

**Does not pass the gate: ships switched off, labelled experimental.**

### The built-in pair settings (forex, and gold on E3)

The same runs for every other engine-pair the EA carries. None has both a profit factor of 1.3 and a t of 1.64.

| Engine, pair | 2023-01 to 2025-10: trades, profit factor, total R, t | R at 1.5x spread | Drawdown | Holdout: trades, profit factor, total R |
|---|---|---|---|---|
| E1L EURUSD | 241, 1.05, +7.9R, 0.41 | +1.6R | 11.4% | 71, 1.23, +7.5R |
| E1L GBPUSD | 218, 1.04, +5.5R, 0.29 | -0.5R | 6.0% | 76, 0.76, -11.2R |
| E1L USDJPY | 133, 1.20, +14.9R, 1.04 | +10.2R | 5.0% | 64, 1.08, +3.5R |
| E2 EURUSD | 58, 1.26, +10.2R, 0.76 | +7.1R | 8.0% | 25, 0.93, -1.2R |
| E2 GBPUSD | 108, 1.07, +4.4R, 0.30 | +0.9R | 7.6% | 35, 0.66, -7.2R |
| E2 USDJPY | 104, 0.76, -16.8R, -1.06 | -21.3R | 16.9% | 28, 1.12, +2.3R |
| E3 XAUUSD | 80, 1.29, +11.9R, 1.08 | +9.8R | 4.0% | 17, 1.19, +1.8R |
| E3 EURUSD | 72, 0.93, -2.9R, -0.29 | -6.0R | 4.6% | 13, 0.14, -9.4R |
| E3 GBPUSD | 52, 0.81, -5.6R, -0.68 | -7.6R | 5.6% | 14, 0.99, -0.0R |
| E3 USDJPY | 43, 1.66, +17.1R, 1.40 | +14.2R | 2.0% | 25, 0.50, -9.8R |
| E5 USDJPY | 56, 1.27, +6.9R, 0.70 | +5.9R | 2.7% | 15, 1.58, +3.7R |

**None passes the gate: all ship switched off, labelled experimental.** BTCUSD was not in these runs.

## How to replace these with a true walk-forward (owner steps)

Close MetaTrader 5 first: the tester tool starts its own terminal and refuses to run while one is open.

1. **Compile and check the port.** `scripts/compile.sh`, `scripts/install_to_mt5.sh`, then in MetaTrader run the
   script `Test_All` and `scripts/collect_mt5_output.sh`, then `pytest`. Do not validate an engine whose parity
   suite fails.
2. **Windows.** `python -c "from datetime import date; from tools.tester.plan import walk_forward_windows as w;
   print(*w(date(2023,1,2), date(2026,10,19)), sep='\n')"` prints the rolling windows (optimise 12 months, test
   the next 3) and the holdout (the last 12 months). With today's data: 6 test windows from 2024-02 to 2025-08,
   holdout 2025-10 to 2026-10.
3. **Each test window**, with the settings chosen on its optimisation window (the Strategy Tester's optimiser,
   criterion "Custom max": the EA returns its total R):
   `python -m tools.tester.run --symbol XAUUSDm --period M5 --from 2024-02-01 --to 2024-05-01
   --set mql5/Presets/Neke/exness-standard.set --input E1U_Enable=true --out out/tester/e1u-wf1`
   The model is "Every tick based on real ticks" with the broker's own ticks, commission and swaps.
4. **The holdout, once**: the same command over the last 12 months, `--out out/tester/e1u-holdout`.
5. **The table**: `python -m tools.reports.gate --walk-forward out/tester/e1u-wf1 out/tester/e1u-wf2 ...
   --holdout out/tester/e1u-holdout --title "E1 US-open range breakout, XAUUSD M5"` prints it; paste it here with
   the date and the EA version.
6. **The demo forward test**: attach the EA to a demo chart in Auto (or Watch) for at least 8 weeks, then add
   `--forward <the folder with its trades.csv>` (and `--forward-kind paper` for a Watch-mode test).

Two rows are computed from the journal and not from a second tester run; the tool says so in the table:
the wider-spread row charges every trade half of its entry spread again, and the drawdown row compounds each
trade's R at 0.5% risk. PRD 9.3 does not say how the wider spread is to be simulated; this is the cheapest honest
reading, and it cannot find a trade that a wider spread would have stopped out.

`tools/tester/run.py` and the journal-based gate are tested with `pytest`. The tester automation has run a real
terminal since 2026-11-18 (`docs/verification.md`); the manual walk-forward of steps 2 to 5 has not been done.
