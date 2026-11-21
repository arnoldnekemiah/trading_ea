# A strategy for all forex hours: the search

Owner's request, 2026-11-20: find a strategy that works and trades through the forex day. Searched with
`python -m tools.research.lab` (research only: the candidates are in `tools/research/strategies.py`; the full
report is in `out/research/report.md`).

## Answer

**None found.** Four families of strategy were tested on gold, EURUSD, GBPUSD and USDJPY. Together they cover every
forex hour except the rollover. All four lost money out of sample.

Before costs they made about nothing (-0.06R to +0.01R a trade). So a cheaper account type would not rescue them
either. The holdout year (2025-10-16 to 2026-10-15) was not touched, and nothing was added to the EA.

## The candidates (fixed before any test)

| Family | Idea | Hours | Settings per pair |
|---|---|---|---|
| donchian | trend following on H1 / H4: a close through the last 20 or 50 bars' high or low; stop 2 or 3 ATR; target 3R or a 3-ATR trailing stop | any hour | 16 |
| pullback | trend pullback on H1: above the 200 EMA, RSI(14) turning back up from below 30 or 35 (mirrored for sells); stop 1.5 or 2.5 ATR; target 2R or 3R | any hour | 8 |
| asian_fade | mean reversion at night on M15: a close outside a Bollinger band (2.0 or 2.5 deviations), faded toward the middle; out by 07:00 UTC | 23:00-06:00 UTC | 8 |
| pdh_break | breakout of the previous day's high or low on M15; stop 1.5 or 3 ATR; target 1.5R or 2.5R; out by 20:45 UTC | 07:00-19:00 UTC | 8 |

Every family skips the rollover (20:55-22:05 UTC) and applies the EA's weekend rule.

## How it was tested

- **The backtester:** the old bot's own, run unchanged. Fills are on the recorded bid and ask; stops and targets
  are resolved on M1 bars; it adds slippage (gold 30 points, EURUSD 2, GBPUSD and USDJPY 3) and swaps with the
  Wednesday triple. Exness Standard has no commission.
- **Account rules:** 0.5% risk on 10,000 USD, the EA's spread caps, two trades a pair a day and one open at a time.
- **The choosing period:** 2023-01-02 to 2025-10-15. The holdout's bars were cut off before anything was loaded.
- **The walk-forward:** in each 3-month window from 2024-01, each pair traded the setting that had made the most R
  after costs in the 12 months before. The stitched test windows (21 months) are the result.
- **The bar** (PRD 9.3): profit factor after costs >= 1.3, at least 100 trades, t >= 1.64, still profitable with
  the spread 1.5 times wider, drawdown <= 15% at 0.5% risk.

## Results, out of sample, the four pairs together

| Family | Trades | Win | Profit factor | Avg R | Total R | t | Drawdown | Avg R before costs |
|---|---|---|---|---|---|---|---|---|
| donchian | 636 | 35% | 0.82 | -0.106 | -67.7 | -1.98 | 34.5% | -0.061 |
| pullback | 265 | 34% | 0.83 | -0.103 | -27.3 | -1.32 | 23.6% | -0.043 |
| asian_fade | 1722 | 43% | 0.78 | -0.127 | -218.2 | -5.08 | 67.7% | +0.006 |
| pdh_break | 1586 | 39% | 0.87 | -0.070 | -111.3 | -2.49 | 53.9% | -0.006 |

By pair, only two came out positive: the pullback on gold (+4.2R in 69 trades) and on USDJPY (+9.3R in 67). Both
are well within luck, at t 0.38 and 0.82.

## What this means

This search, the hours check (`docs/hours-check.md`) and the old bot's lab all say the same thing. On these four
symbols, at Exness Standard costs, simple rules at more hours or in more styles do not give an edge. More trades
without an edge mean losing the spread more often.

The engines the EA has are near zero after costs as well (`docs/hours-check.md`, the current hours).

## What was not done

- No other instruments: indices, other forex pairs, crypto beyond BTCUSD.
- No machine-learned or discretionary signals.
- The news calendar was not applied in the research runs.
- The holdout was kept for a family that passes, and none did.

## Second search (2026-11-20)

The owner asked for another try. Three candidates, fixed before any run and aimed at what had not been tested.
The old bot's lab and the first search had already covered about 12 families.

**None passed.** The holdout year is still untouched, and nothing was added to the EA.

### The candidates

| # | Candidate | Why it was worth a test |
|---|---|---|
| A | The US-open breakout (13:30-14:00 UTC range) on EURUSD, GBPUSD and USDJPY | It is the one rule with evidence on gold, US data at 13:30 UTC moves the dollar pairs too, and it had never been run on them |
| B | The gold US-open breakout with no target (held to the 19:30 UTC exit), and with one trade a day | On the two days of real use the price ran far past the 2R target, and the repeat entry doubled the risk |
| C | A time-of-day study on gold, the three pairs and BTCUSD | The direct test of "trade all hours": does any hour or block drift one way by more than it costs? |

A and B run the reference's own breakout class (`bot/strategies/scalp_breakout.py`), so the rule tested is the
rule the EA's E1U runs. The method is the first search's: same backtester, costs, periods and walk-forward.
A: stop at the other side or the middle of the range, target 1.5R, 2R or 3R (6 settings a pair). B: target 2R or
none, 1 or 2 trades a day (4 settings).

### A and B: walk-forward, out of sample (2024-01 to 2025-10)

| Candidate | Trades | Win | Profit factor | Avg R | Total R | t | Drawdown | Verdict |
|---|---|---|---|---|---|---|---|---|
| A, three pairs together | 1722 | 43% | 0.96 | -0.016 | -27.6 | -0.62 | 29.0% | fails |
| A, EURUSD | 591 | 41% | 0.94 | -0.021 | -12.6 | -0.45 | 18.3% | |
| A, GBPUSD | 562 | 45% | 1.02 | +0.013 | +7.3 | 0.29 | 14.9% | |
| A, USDJPY | 569 | 44% | 0.92 | -0.039 | -22.3 | -0.91 | 15.9% | |
| B, gold | 474 | 47% | 1.13 | +0.051 | +24.2 | 1.09 | 12.3% | fails: profit factor below 1.3, t below 1.64 |

B's four settings on the whole choosing period (in sample, so to read and not to choose from):

| Setting | Trades | Profit factor | Total R | t | Drawdown |
|---|---|---|---|---|---|
| target 2R, 1 a day | 630 | 1.16 | +40.0 | 1.62 | 10.5% |
| target 2R, 2 a day | 750 | 1.12 | +38.2 | 1.43 | 11.7% |
| no target, 1 a day | 630 | 1.16 | +41.9 | 1.55 | 10.7% |
| no target, 2 a day | 749 | 1.14 | +41.6 | 1.41 | 12.3% |

- **A:** the rule does not carry over to the dollar pairs. No pair and no setting is clearly positive.
- **B:** gold's breakout stays where it was: a small positive result that does not reach the bar. Dropping the
  target changes almost nothing (+41.9R against +40.0R).
- **One useful finding in B:** the second trade of a day adds nothing. The 120 repeat entries made -1.8R with the
  2R target and -0.3R without it, and they raise the drawdown. This supports one trade a pair a day, which the
  shipped standard preset already has.

### C: time of day

`python -m tools.research.hours_study` (full tables: `out/research/hours-study.md`). For every UTC hour and for
four blocks of the day (Asia, London, New York, late New York) it measures the move from the slot's open to its
close, against the symbol's average hour so that a rising market does not count as a pattern. Two periods:
2023-01 to 2024-02 and 2024-02 to 2025-10. A slot counts only with the same sign in both, a t of at least 2 in
each, and a move larger than one round trip's cost.

**No slot on any of the five symbols meets the rule.** 140 slots were measured.

The nearest is EURUSD in the hour from 22:00 UTC: it rose in both periods (+1.13 and +1.21 basis points, t 5.2
and 4.5). That is 1.2 pips on average, less than the spread and slippage at that hour (1.29 basis points on the
median spread, and the spread is at its widest right after the rollover). The other patterns change sign from
one period to the next.

### What the two searches say together

- The gold US-open breakout is the only rule with a positive result, and it is too weak to pass.
- Nothing else has an edge on these symbols at these costs, at any hour.
- The remaining route to a rule that passes is other markets (stock indices), kept for the future by the owner.

## Third search: a scalping mode (2026-11-21)

The owner asked for a scalping mode on volatile symbols that enters and exits fast. The volatile symbols in scope
are gold and BTCUSD, the only crypto pair the EA trades (PRD 16 B28).

**It does not pass, on any account type.** The holdout is still untouched, and nothing was added to the EA.

### The candidate (fixed before any run)

The US-open breakout, the one rule with a positive record, with a quick exit: a target of 1R or 1.5R, and out
30 or 60 minutes after the entry at the latest (4 settings per symbol). It runs the reference's own class with
each symbol's own E1U settings. Priced three ways: Exness Standard (the recorded spread), and the old lab's
figures for Raw (0.4 times the spread, 7 USD a lot round trip) and Zero (0.2 times, 11 USD). On each account type
the walk-forward chooses on that account's own costs.

### Walk-forward, out of sample (2024-01 to 2025-10)

| Account | Trades | Win | Profit factor | Total R | t | Drawdown | Verdict |
|---|---|---|---|---|---|---|---|
| Standard | 1538 | 46% | 0.91 | -42.9 | -1.64 | 25.9% | fails |
| Raw | 1538 | 47% | 0.96 | -18.6 | -0.71 | 17.9% | fails |
| Zero | 1538 | 47% | 0.97 | -14.9 | -0.57 | 16.4% | fails |

By symbol on Standard: gold +7.5R in 592 trades (profit factor 1.06, t 0.49), BTCUSD -50.3R in 946 (0.81,
t -2.37).

### What it shows

- **A quick exit makes the breakout worse.** On gold over the whole choosing period the 4 quick-exit settings
  made between -13.7R and +2.7R. The same rule held to its target or the time exit made +38R to +42R (second
  search). The breakout's winners need hours to pay; cutting them at 30 or 60 minutes leaves the costs.
- **The shorter the hold, the worse.** Every 30-minute setting lost more than its 60-minute twin, on both symbols.
- **BTCUSD loses clearly** (t -2.37 on Standard), as the old bot's BTC scalpers did.
- **A cheaper account helps but does not rescue it.** Raw and Zero cut the loss by about half and two thirds;
  the result stays below zero.

### All the scalpers tested on these symbols

| Scalper | Where | Trades | Result |
|---|---|---|---|
| Gold, fade the band | old bot's lab | 438 | -119.3R |
| BTCUSD, fast breakout | old bot's lab | 777 | -60.5R |
| BTCUSD, fade the band | old bot's lab | 191 | -28.7R |
| Night fade, four pairs | first search | 1722 | -218.2R |
| Gold and BTCUSD, breakout with a quick exit | third search | 1538 | -42.9R |
| Gold, EURUSD, GBPUSD, overlap pullback and burst | fourth search | 2111 | -311.8R |

## Fourth search: the owner's overlap scalper (2026-11-21)

The owner asked for a scalper that enters and exits fast, trades only in the London-New York overlap, and runs on
the owner's own demo account only. The owner knows the record above and asked for it anyway. So it is **built**
whatever the result, as engine E6 in an owner-only build (PRD 7.2 E6, section 16 B34), and starts off.

**It fails the gate.** On gold the chosen setting was about flat on the holdout (profit factor 0.98, -2.8R in 396
trades). On EURUSD and GBPUSD it loses clearly.

### Where and when (measured before choosing the rule)

Overlap: 13:00-16:00 London, 2023-01 to 2025-10, Exness Standard. Cost = recorded spread plus slippage both ways,
against the median bar.

| | Gold | EURUSD | GBPUSD | USDJPY | BTCUSD |
|---|---|---|---|---|---|
| Cost / median M5 bar | **9%** | 24% | 23% | 19% | 23% |
| Cost / median M1 bar | 22% | 57% | 55% | 45% | 55% |

So: gold on M5. EURUSD and GBPUSD were run as a comparison.

### The candidates (fixed before any run)

Entries on bars that close from 13:05 to 15:45 London. Out at the target, the stop, after 30 or 60 minutes, or at
16:00 London. At most 4 trades a day, one open at a time. The stop is 0.5 to 2 ATR from the close, and no trade
while the spread is over 25% of the stop.

- **Pullback:** in an EMA(20)/EMA(50) trend, a bounce off EMA(20); the stop beyond the last 3 bars' extreme.
- **Burst:** a bar of at least 1.5 ATR with a strong body, closing at its extreme; the stop at its middle.

Grid: target 1R or 1.5R, out within 30 or 60 minutes (8 settings), priced on Standard, Raw and Zero. The research
class and the EA's mirror were written apart and take the same trades (0 differences on 6 months of gold before
the run, and on 14 months of recorded bars in `tests/test_overlap_scalper.py`).

### Walk-forward, out of sample (2024-01 to 2025-10)

| Account | Symbol | Trades | Win | Profit factor | Total R | t | Drawdown |
|---|---|---|---|---|---|---|---|
| Standard | Gold | 687 | 46% | 0.90 | -27.9 | -1.08 | 20.8% |
| Standard | EURUSD | 686 | 41% | 0.68 | -109.8 | -4.51 | 44.7% |
| Standard | GBPUSD | 738 | 37% | 0.61 | -174.1 | -6.47 | 58.8% |
| Raw | Gold | 687 | 46% | 0.92 | -21.5 | -0.84 | 18.7% |
| Zero | Gold | 687 | 46% | 0.92 | -22.4 | -0.87 | 19.0% |

On the whole choosing period (in sample), gold's best setting was the pullback with a 1R target, out within 60
minutes: 1036 trades, profit factor 0.88, -51.1R. Every burst setting lost more (t -3.7 to -5.8): on gold a burst
in the overlap tends to turn back rather than run on.

### Holdout (2025-10-16 to 2026-10-15, run once)

Only the chosen setting, on gold. It was run although the setting failed, because it is built either way; the
earlier searches kept the holdout for a passer.

| Trades | Win | Profit factor | Total R | t | Drawdown |
|---|---|---|---|---|---|
| 396 | 50% | 0.98 | -2.8 | -0.15 | 9.5% |

### What it shows

- **The rule, not the spread, is the problem.** On gold a round trip costs about 0.05R; Raw and Zero pricing
  barely change the result.
- **Forex in the overlap is worse than gold** for these rules, by more than its higher cost.
- **The best forward estimate is "about flat, a little below zero".** Over the holdout year at 0.5% a trade that
  is about -1.4%, after a deepest fall of 9.5% on the way (about 20R). The demo will show whether real fills match.
