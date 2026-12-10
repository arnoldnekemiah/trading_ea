# More forex hours: can the engines trade longer and keep their quality?

Owner's request, 2026-11-20: trade more of the forex day, ideally all of it, without losing quality. Checked in
the Strategy Tester with `python -m tools.tester.hours` (the full tables are in `out/hours/report.md`).

## Answer

**No extra hours pass.** Of 27 blocks of new hours, one passed the choosing period: the order block (E2) on gold
from 12:00 to 17:00 UTC. It then lost on the holdout: its 64 new trades made -15.9R, and with them the engine went
from +4.9R to -11.0R. No preset or engine window was changed.

The current hours are weak too. None of the 14 engine-pairs meets the gate's numbers in the choosing period, and
together they made -9.3R on the holdout.

By block:
- **Asian hours:** fail for all nine engine-pairs tested. Six lose more than 5R, and the two that made money
  (GBPUSD on E2 and E3) are within what luck gives.
- **Late New York:** 4 to 35 trades a pair, losing on eight of nine.
- **London breakout's entries extended to noon:** loses on three of four pairs.

## How it was checked

- **Data:** the Exness demo server's own history, in the lab terminal.
- **Tester settings:** OHLC M1, 10,000 USD at 0.5% risk, and the shipped caps (one trade a day and one open per
  pair). The news blackout comes from the recorded calendar. The loss limits were opened up so that no run stopped
  part-way.
- **Each run:** one engine on one pair, entering only in the hours under test.
- **Periods:**
  - Choosing: 2023-01-02 to 2025-10-15.
  - Holdout: 2025-10-16 to 2026-11-01, run once, and the same holdout the old bot kept aside.
- **Pass bar in the choosing period** (the numbers of the PRD 9.3 gate):
  - at least 50 trades;
  - profit factor after costs of at least 1.3;
  - t of the average R of at least 1.64;
  - still profitable with the spread 1.5 times wider;
  - drawdown of at most 15% at 0.5% risk.
- **Pass bar on the holdout:** the new hours make money, and joined to the current hours they give more R without a
  lower profit factor or a deeper drawdown.
- **Pairs with built-in settings.** These replace the window inputs, so for the runs they were typed in as inputs.
  On 2025-04 to 2025-10, all 11 such pairs gave the same trades and decisions both ways (6 to 38 trades each,
  thousands of decision rows), so these runs measure the EA as it trades today, with only the hours changed.

**Blocks (UTC, Kampala time in brackets):**
- Asia: 22:00-07:00 (01:00-10:00)
- London: 07:00-12:00 (10:00-15:00)
- New York: 12:00-17:00 (15:00-20:00)
- Late New York: 17:00-20:55 (20:00-23:55)

The rollover, 20:55-22:00, stays closed. The range breakouts cannot cross midnight, so for them a later entry end
was tested instead.

## New hours

| Engine, pair | Hours tried | Trades | PF | Total R | t | Choosing period | Holdout |
|---|---|---|---|---|---|---|---|
| E2 XAUUSD | Asia 22:00-07:00 UTC (01:00-10:00 Kampala) | 114 | 0.72 | -21.2 | -1.40 | fails | not reached |
| E2 XAUUSD | New York 12:00-17:00 UTC (15:00-20:00 Kampala) | 219 | 1.31 | +38.6 | 1.78 | passes | fails: the new hours lost -15.9R |
| E2 XAUUSD | Late New York 17:00-20:55 UTC (20:00-23:55 Kampala) | 35 | 0.57 | -3.8 | -1.06 | fails | not reached |
| E2 EURUSD | Asia 22:00-07:00 UTC (01:00-10:00 Kampala) | 45 | 0.82 | -5.8 | -0.53 | fails | not reached |
| E2 EURUSD | New York 12:00-17:00 UTC (15:00-20:00 Kampala) | 67 | 1.00 | +0.5 | 0.04 | fails | not reached |
| E2 EURUSD | Late New York 17:00-20:55 UTC (20:00-23:55 Kampala) | 8 | 0.01 | -4.3 | -3.68 | fails | not reached |
| E2 GBPUSD | Asia 22:00-07:00 UTC (01:00-10:00 Kampala) | 63 | 1.33 | +14.3 | 1.00 | fails | not reached |
| E2 GBPUSD | London 07:00-12:00 UTC (10:00-15:00 Kampala) | 153 | 0.87 | -13.5 | -0.69 | fails | not reached |
| E2 GBPUSD | Late New York 17:00-20:55 UTC (20:00-23:55 Kampala) | 17 | 0.34 | -3.3 | -1.66 | fails | not reached |
| E2 USDJPY | Asia 22:00-07:00 UTC (01:00-10:00 Kampala) | 153 | 0.75 | -26.7 | -1.45 | fails | not reached |
| E2 USDJPY | New York 12:00-17:00 UTC (15:00-20:00 Kampala) | 122 | 0.77 | -16.1 | -1.11 | fails | not reached |
| E2 USDJPY | Late New York 17:00-20:55 UTC (20:00-23:55 Kampala) | 21 | 0.51 | -4.8 | -1.12 | fails | not reached |
| E3 XAUUSD | Asia 22:00-07:00 UTC (01:00-10:00 Kampala) | 43 | 0.72 | -7.6 | -1.00 | fails | not reached |
| E3 XAUUSD | Late New York 17:00-20:55 UTC (20:00-23:55 Kampala) | 9 | 0.15 | -4.6 | -2.48 | fails | not reached |
| E3 EURUSD | Asia 22:00-07:00 UTC (01:00-10:00 Kampala) | 35 | 0.88 | -2.5 | -0.34 | fails | not reached |
| E3 EURUSD | Late New York 17:00-20:55 UTC (20:00-23:55 Kampala) | 8 | 1.20 | +0.5 | 0.22 | fails | not reached |
| E3 GBPUSD | Asia 22:00-07:00 UTC (01:00-10:00 Kampala) | 34 | 1.33 | +6.0 | 0.82 | fails | not reached |
| E3 GBPUSD | Late New York 17:00-20:55 UTC (20:00-23:55 Kampala) | 5 | 0.60 | -0.6 | -0.39 | fails | not reached |
| E3 USDJPY | Asia 22:00-07:00 UTC (01:00-10:00 Kampala) | 65 | 0.83 | -6.0 | -0.46 | fails | not reached |
| E3 USDJPY | Late New York 17:00-20:55 UTC (20:00-23:55 Kampala) | 11 | 0.50 | -3.2 | -0.96 | fails | not reached |
| E5 USDJPY | Asia 22:00-07:00 UTC (01:00-10:00 Kampala) | 74 | 0.57 | -21.5 | -2.00 | fails | not reached |
| E5 USDJPY | Late New York 17:00-20:55 UTC (20:00-23:55 Kampala) | 4 | 0.00 | -1.1 | -1.14 | fails | not reached |
| E1L XAUUSD | E1L entries to 12:00 London | 114 | 0.80 | -16.4 | -1.14 | fails | not reached |
| E1L EURUSD | E1L entries to 12:00 London | 200 | 0.93 | -6.7 | -0.39 | fails | not reached |
| E1L GBPUSD | E1L entries to 12:00 London | 229 | 0.88 | -14.3 | -0.78 | fails | not reached |
| E1L USDJPY | E1L entries to 12:00 UTC | 52 | 1.38 | +10.5 | 1.15 | fails | not reached |
| E1U XAUUSD | entries to 18:30 UTC, exit 20:45 | 18 | 0.62 | -1.7 | -0.91 | fails | not reached |

**Near misses (not passes):**
- E2 GBPUSD Asia, E3 GBPUSD Asia and E1L USDJPY to noon all have a profit factor of 1.3 or more. But their t is
  0.8 to 1.2, which is well inside what luck gives.
- With 27 blocks tested, one or two would pass the choosing bar by chance alone. The holdout exists to catch that,
  and it did.

## The current hours, on the same scale

| Engine, pair | Current hours | Choosing: trades, PF, R, t | Holdout: trades, PF, R |
|---|---|---|---|
| E2 XAUUSD | 07:00-12:00 UTC | 105, 1.23, +17.6R, 0.96 | 19, 1.27, +4.9R |
| E2 EURUSD | 07:00-12:00 UTC | 58, 1.26, +10.2R, 0.76 | 25, 0.93, -1.2R |
| E2 GBPUSD | 12:00-17:00 UTC | 108, 1.07, +4.4R, 0.30 | 35, 0.66, -7.2R |
| E2 USDJPY | 07:00-12:00 UTC | 104, 0.76, -16.8R, -1.06 | 28, 1.12, +2.3R |
| E3 XAUUSD | 07:00-17:00 UTC | 80, 1.29, +11.9R, 1.08 | 17, 1.19, +1.8R |
| E3 EURUSD | 07:00-17:00 UTC | 72, 0.93, -2.9R, -0.29 | 13, 0.14, -9.4R |
| E3 GBPUSD | 07:00-17:00 UTC | 52, 0.81, -5.6R, -0.68 | 14, 0.99, -0.0R |
| E3 USDJPY | 07:00-17:00 UTC | 43, 1.66, +17.1R, 1.40 | 25, 0.50, -9.8R |
| E5 USDJPY | 07:00-17:00 UTC | 56, 1.27, +6.9R, 0.70 | 15, 1.58, +3.7R |
| E1L XAUUSD | entries to 09:00 Europe/London | 86, 0.98, +1.0R, 0.08 | 13, 1.57, +5.0R |
| E1L EURUSD | entries to 09:00 Europe/London | 241, 1.05, +7.9R, 0.41 | 71, 1.23, +7.5R |
| E1L GBPUSD | entries to 09:00 Europe/London | 218, 1.04, +5.5R, 0.29 | 76, 0.76, -11.2R |
| E1L USDJPY | entries to 09:00 UTC | 133, 1.20, +14.9R, 1.04 | 64, 1.08, +3.5R |
| E1U XAUUSD | entries to 16:30 UTC | 660, 1.24, +56.2R, 2.19 | 232, 1.02, +0.8R |

- **The strongest:** E1U on gold has the most evidence: 660 trades and t 2.19 in the choosing period. But its
  profit factor is 1.24, just under the bar, and it was flat on the holdout.
- **The worst on the holdout:** E1L GBPUSD (-11.2R), E3 USDJPY (-9.8R), E3 EURUSD (-9.4R) and E2 GBPUSD (-7.2R).

## The owner's low-balance settings on the holdout

Settings: `build/presets/exness-low-balance.set`, every engine on, 100 USD, starting 2025-10-16.

- **The rise:** the account grew to 478.80 USD in the first month.
- **The fall:** it then fell 65% from that peak.
- **The stop:** on 2025-12-18 the 60% drawdown limit switched the EA off for good, so it traded nothing in the
  remaining 10½ months.
- **The end:** 167.73 USD, after 325 trades and -8.8R.
- **Risk per trade:** 2.6% median, up to 18.5%, because the minimum lot is allowed up to 20% risk.
- **By symbol:** gold +160.70 USD, BTCUSD -59.40, GBPUSD -31.60.

The test was run once and isn't a forecast. It does show how fast this preset can lose most of an account.

## What was not verified

- Spreads: OHLC M1 uses one recorded spread per minute, not every tick. The 1.5x spread stress covers part of that.
- Real-tick runs: none were done, because no new hours passed the holdout.
- Real fills, slippage, and MetaTrader's live news calendar.

## E1U on BTCUSD (owner's request, 2026-12-10)

The panel calls E1U on BTCUSD "not tested": the records above are of gold only. The owner asked for its test after
it made +7.4R in 8 trades on the demo (2026-11-19 to 2026-12-09). Those trades are after every period below.

**What was known before this test.** E1U's BTCUSD settings are the old bot's lab's choice (`tools/pairs.py`,
`lab:scalp_btc`), and that lab marked them "FAILED out of sample" (`../trading_bot/config/lab/scalp_btc.json`,
2026-11-07): walk-forward 777 trades, profit factor 0.85, -60.5R, t -2.13; holdout 2025-10-16 to 2026-10-16 548
trades, profit factor 1.02, +6.5R. That was the old bot's backtester. This test runs the EA's own code.

**How (fixed before the first run).** `python -m tools.tester.pairtest run E1U BTCUSD`: E1U alone, BTCUSD alone,
the built-in pair settings the live EA uses (`PairSettings.mqh`), the broker's history (OHLC M1), 10,000 USD at 0.5%
a trade, loss limits opened up, the choosing period and the holdout of the gold record (2023-01-02 to 2025-10-15,
2025-10-16 to 2026-11-01). Twice: with the counts the panel's other records were made with (one trade a day, one
open), and with the standard preset's own (6 a day, 6 open, open risk up to 2%), as the owner runs it.

**The bar.** The pair is called tested-and-passing only if, with the record's counts, the choosing period meets the
gate's numbers (at least 50 trades, profit factor at least 1.3, t at least 1.64, above zero with the spread 1.5
times wider, drawdown at most 15%) and the holdout makes money. Because this pair was picked after a good live run
and after 1,184 earlier tries (PRD 16 B53), a t under 3 is reported as not enough evidence of an edge either way.
Whatever the result, it is to become the pair's tested record (`tools.pairrecord`).

**Result (2026-12-10): failed the gate.** All four runs finished with no problem (`out/pairtest/e1u-btcusd/`,
`report.md`).

| Counts | Period | Trades | Won | Profit factor | Avg R | Total R | t | R, spread x1.5 | Drawdown |
|---|---|---|---|---|---|---|---|---|---|
| record | 2023-01-02 to 2025-10-15 | 953 | 42% | 1.00 | +0.004 | +4.0 | 0.12 | -34.0 | 20.9% |
| record | 2025-10-16 to 2026-11-01 | 364 | 41% | 0.94 | -0.030 | -10.9 | -0.52 | -17.5 | 11.7% |
| b40 | 2023-01-02 to 2025-10-15 | 1662 | 42% | 0.94 | -0.024 | -39.2 | -0.90 | -105.3 | 32.8% |
| b40 | 2025-10-16 to 2026-11-01 | 703 | 44% | 1.12 | +0.051 | +36.2 | 1.21 | +23.3 | 10.8% |

- **The verdict:** with the record's counts the choosing period misses every number of the bar: profit factor 1.00,
  t 0.12, -34.0R with the spread 1.5 times wider, a 20.9% drawdown. The holdout lost too (-10.9R). With the
  owner's counts it is -3.0R over 2,365 trades: no edge, either way. This agrees with the old bot's lab.
- **By year (record's counts):** +25.4R in 2023, -9.0R in 2024, -24.7R in 2025, +1.4R in 2026 to 1 November.
- **The live run:** in the tested trades (record's counts, 1,317 trades, average R -0.005, standard deviation 1.08),
  8 trades in a row made +7.4R or more in 0.9% of the stretches, and 8 drawn at random in 1.1% of draws. The pair
  was the best of about a dozen the owner runs, so a stretch like that somewhere among them is to be expected.
- **Weekends, seen after the run (not part of the bar):** Monday to Friday +25.4R in 962 trades (t 0.76), Saturday
  and Sunday -32.4R in 355 (t -1.60). Neither is evidence; a weekend rule would need its own test, fixed first.
- **The panel's record:** to be added with the next build (`tools.pairrecord`, source `out/pairtest`); the
  installed 0.15.0 shows "not tested".
