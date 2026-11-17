# Validation: the gate of PRD 9.3, per preset

Last updated 2026-11-17. Owner: the vendor. A preset ships switched **on** only when every row of its table says
"pass". Today **no preset passes**: all three ship switched off and are labelled experimental in the inputs, the
install guide and the website.

## Where the numbers stand

No Strategy Tester run of the EA has been made yet: the EA was built on a machine where MetaTrader 5 could not be
started for testing (it was in use). The only results that exist are those of the Python lab of the old bot (data
2023-01 to 2026-10, Exness XAUUSD, PRD section 1). They are the starting point, not EA results, and by the lab's
own verdicts none of them is evidence of an edge.

| Preset | Lab walk-forward | Lab holdout year | Lab verdict |
|---|---|---|---|
| E1 US-open range breakout, XAUUSD M5 | 435 trades, +19.4R (profit factor in R 1.12, t 1.0) | 306 trades, +2.3R | weak evidence |
| E1 London-open range breakout, XAUUSD M15 | 109 trades, +5.8R | 12 trades, +5.9R | not better than chance |
| E2 Order block, XAUUSD M15 | 56 trades, +1.2R | 21 trades, +10.7R | not better than chance |

The lab's US-open figures alone already miss two rows of the gate (profit factor >= 1.3, t >= 1.64).

## Gate tables

"open" = not measured yet.

### E1 US-open range breakout, XAUUSD M5 (Exness Standard)

| Check | Bar | Result | |
|---|---|---|---|
| Walk-forward profit factor, after costs | >= 1.3 | not run in the Strategy Tester (lab: 1.12 in R) | open |
| Walk-forward trades | >= 100 | not run (lab: 435) | open |
| t-statistic of the average R | >= 1.64 | not run (lab: 1.0) | open |
| Still profitable with the spread 1.5 times wider | yes | not run | open |
| Maximum drawdown at 0.5% risk | <= 15% | not run | open |
| Holdout year | profitable | not run (lab: +2.3R) | open |
| Demo forward test | >= 8 weeks, results inside the backtest's range | not started | open |

**Does not pass the gate: ships switched off, labelled experimental.**

### E1 London-open range breakout, XAUUSD M15 (Exness Standard)

| Check | Bar | Result | |
|---|---|---|---|
| Walk-forward profit factor, after costs | >= 1.3 | not run | open |
| Walk-forward trades | >= 100 | not run (lab: 109) | open |
| t-statistic of the average R | >= 1.64 | not run | open |
| Still profitable with the spread 1.5 times wider | yes | not run | open |
| Maximum drawdown at 0.5% risk | <= 15% | not run | open |
| Holdout year | profitable | not run (lab: +5.9R on 12 trades) | open |
| Demo forward test | >= 8 weeks, results inside the backtest's range | not started | open |

**Does not pass the gate: ships switched off, labelled experimental.**

### E2 Order block, XAUUSD M15 (Exness Standard)

| Check | Bar | Result | |
|---|---|---|---|
| Walk-forward profit factor, after costs | >= 1.3 | not run | open |
| Walk-forward trades | >= 100 | not run (lab: 56, below the bar) | open |
| t-statistic of the average R | >= 1.64 | not run | open |
| Still profitable with the spread 1.5 times wider | yes | not run | open |
| Maximum drawdown at 0.5% risk | <= 15% | not run | open |
| Holdout year | profitable | not run (lab: +10.7R on 21 trades) | open |
| Demo forward test | >= 8 weeks, results inside the backtest's range | not started | open |

**Does not pass the gate: ships switched off, labelled experimental.**

## How to fill the tables in (owner steps)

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

`tools/tester/run.py` and the journal-based gate are tested with `pytest`, but **the tester tool has never
started a real terminal**: its first real run is itself a test (see `docs/verification.md`).
