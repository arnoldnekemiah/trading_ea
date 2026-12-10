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
| Gold, EURUSD, GBPUSD, BTCUSD, overlap pullback and burst | fourth search | 3032 | -398.8R |
| Gold and BTCUSD, the same pullback at every hour | fourth search (B37) | 4322 | -605.0R |
| The spec's band-fade scalp in quiet regimes, four symbols | fifth search | 308 | -16.2R |
| Gold and BTCUSD, the overlap pullback with filters, hours and exits chosen walk-forward | sixth search | 1087 | +1.1R (-35.7R at 1.5x spread) |

## Fourth search: the owner's overlap scalper (2026-11-21)

The owner asked for a scalper that enters and exits fast, trades only in the London-New York overlap, and runs on
the owner's own demo account only. The owner knows the record above and asked for it anyway. So it is **built**
whatever the result, as engine E6 in an owner-only build (PRD 7.2 E6, section 16 B34), and starts off.

**It fails the gate.** On gold the chosen setting was about flat on the holdout (profit factor 0.98, -2.8R in 396
trades). On EURUSD and GBPUSD it loses clearly. On the owner's request it also trades BTCUSD (PRD 16 B35, added the
same day, tested the same way): BTCUSD loses clearly too (holdout profit factor 0.83, -33.9R in 399 trades).

### Where and when (measured before choosing the rule)

Overlap: 13:00-16:00 London, 2023-01 to 2025-10, Exness Standard. Cost = recorded spread plus slippage both ways,
against the median bar.

| | Gold | EURUSD | GBPUSD | USDJPY | BTCUSD |
|---|---|---|---|---|---|
| Cost / median M5 bar | **9%** | 24% | 23% | 19% | 23% |
| Cost / median M1 bar | 22% | 57% | 55% | 45% | 55% |

So: gold on M5. EURUSD and GBPUSD were run as a comparison. BTCUSD was added afterwards on the owner's request,
with one change for it: entries Monday to Friday only (London clock), as the overlap exists only then; gold and
forex have no weekend bars in the window, so their results did not change.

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
| Standard | BTCUSD | 921 | 39% | 0.83 | -87.0 | -2.54 | 38.7% |
| Raw | BTCUSD | 921 | 39% | 0.91 | -43.1 | -1.26 | 24.7% |
| Zero | BTCUSD | 921 | 39% | 0.92 | -36.2 | -1.06 | 22.3% |

On the whole choosing period (in sample), gold's best setting was the pullback with a 1R target, out within 60
minutes: 1036 trades, profit factor 0.88, -51.1R. Every burst setting lost more (t -3.7 to -5.8): on gold a burst
in the overlap tends to turn back rather than run on. On BTCUSD the EA's setting (the same, chosen on gold) made
991 trades, profit factor 0.75, -121.5R; every BTCUSD setting lost (t -2.7 to -5.4).

### Holdout (2025-10-16 to 2026-10-15, run once)

Only the setting the EA trades (pullback, 1R, out within 60 minutes), on gold and BTCUSD. It was run although
the setting failed, because it is built either way; the earlier searches kept the holdout for a passer.

| Symbol | Trades | Win | Profit factor | Total R | t | Drawdown |
|---|---|---|---|---|---|---|
| Gold | 396 | 50% | 0.98 | -2.8 | -0.15 | 9.5% |
| BTCUSD | 399 | 47% | 0.83 | -33.9 | -1.78 | 16.5% |

### What it shows

- **The rule, not the spread, is the problem.** On gold a round trip costs about 0.05R; Raw and Zero pricing
  barely change the result.
- **Forex in the overlap is worse than gold** for these rules, by more than its higher cost.
- **BTCUSD costs more and loses more.** Raw or Zero pricing halves its loss, but it stays below zero. With both
  symbols on, the forward estimate is a loss of about 0.05R a trade, most of it from BTCUSD.
- **The best forward estimate is "about flat, a little below zero".** Over the holdout year at 0.5% a trade that
  is about -1.4%, after a deepest fall of 9.5% on the way (about 20R). The demo will show whether real fills match.

### At every hour (2026-11-22, PRD 16 B37)

The owner asked for the scalper to work whenever it is switched on ("we will use the results to learn"). The EA's
setting (pullback, 1R, out within 60 minutes) was run at every hour and every day the symbol trades, before the
build (`tools.research.lab` family `scalp_always`; the holdout run once). The overlap was the least bad part of the
day; outside it the rule loses much more:

| Symbol | Period | Trades | Win | Profit factor | Total R | t | Drawdown |
|---|---|---|---|---|---|---|---|
| Gold | Walk-forward 2024-01 to 2025-10 | 1874 | 46% | 0.75 | -200.4 | -4.99 | 65.3% |
| BTCUSD | Walk-forward 2024-01 to 2025-10 | 2448 | 42% | 0.62 | -404.6 | -9.15 | 87.2% |
| Gold | Holdout 2025-10-16 to 2026-10-15 | 1021 | 48% | 0.89 | -50.1 | -1.68 | 28.9% |
| BTCUSD | Holdout 2025-10-16 to 2026-10-15 | 1454 | 41% | 0.68 | -262.7 | -7.57 | 74.1% |

BTCUSD at weekends alone, on the holdout: 414 trades, profit factor 0.51, -118.6R. At 0.5% a trade the 10% drawdown
limit stops the EA after about 20R lost: within days to weeks at this rate.

## Fifth search: the owner's dual-mode spec (2026-11-21)

The owner asked whether the "Multi-Asset Dual-Mode MT5 Expert Advisor Architecture Specification" can be applied.
The owner chose: test its strategies and its pyramiding in the lab first, then decide; build nothing in MQL5
before that. What the EA already has of the spec: `docs/dual-mode-spec.md`.

### The candidates (fixed before any run)

Gold, EURUSD, GBPUSD and BTCUSD; the method of the earlier searches (choosing period, walk-forward 12/3, the gate,
Standard, Raw and Zero pricing; the holdout only for a passer). Closed bars only; the H1 and H4 values are those of
the last H1 / H4 bar closed when the strategy's bar closes.

**The regime** (the spec's section 3), on H1:
- **A (trend):** ADX(14) > 25, the close on the same side of EMA(200) on H1 and H4, and H1 EMA(200) higher (lower)
  than 5 bars before. It gives the direction.
- **B (quiet range):** ADX(14) < 20 and the volatility ratio ATR(14) / SMA(100) of ATR(14) from 0.8 to 1.5.
- **C (chaos):** volatility ratio > 2.5. No entry in either mode.

**Normal mode** (`spec_normal`), in regime A, in its direction:
- the bar or the one before reached into the zone between EMA(20) and EMA(50), and the bar closes on the trend side
  of the zone's far edge;
- trigger: a bullish (bearish) engulfing bar, a pin bar (the wick against the trend at least 60% of the range, the
  body at most 30%), or RSI(14) crossing 50; and tick volume above its 20-bar average;
- stop 1.5 ATR beyond the lowest low (highest high) of the last 10 bars; break-even at 1R; trailing 2 ATR behind the
  price from the entry (the backtester trails behind each M1 close: the nearest it has to the spec's Chandelier
  exit from the highest high);
- the spread at most 10% of the M5 ATR (BTCUSD 8%), the M5 ATR taken as the bar's ATR x sqrt(5 min / bar length);
- entries 07:00-18:00 UTC for gold and forex, any hour for BTCUSD; out after 48 hours at the latest; 2 trades a
  pair a day.
- Grid: M15 or H1, x a 2.5R target or none (the trailing stop exits): 4 settings.

**Scalping mode** (`spec_scalp`), M5:
- the sweep: a bar whose low (high) went below (above) the Bollinger band (20, 2.2) with RSI(7) under 20 (over 80);
- the trigger: the next bar closes back inside the band; the spread at most 10% of the M5 ATR (BTCUSD 8%);
- stop 1 ATR beyond the sweep bar's wick; target the nearer of the middle band and 1.3R; out after 6 bars (30
  minutes); 4 trades a pair a day.
- Grid: the regime filter on (regime B only) or off, x the hours: the spec's (07:00-18:00 UTC for gold and forex,
  any hour for BTCUSD) or the London-New York overlap (13:00-15:45 London, Monday to Friday): 4 settings. The
  filter on / off pair measures what the regime adds.

The spec's other sweep (of a session's high or low) is not tested: the band sweep is the one it defines exactly.

**Pyramiding** (the spec's section 5; `tools/research/pyramid.py`), on the out-of-sample trades of both modes,
replayed on M1 bars with the recorded spread and the lab's slippage, with and without layers:
- a layer is added when a bar of the strategy's timeframe closes in the trade's favour with tick volume above its
  20-bar average, at least 1.0 ATR (normal) or 0.6 ATR (scalp) beyond the last layer's entry, with RSI(7) not over
  85 (under 15 for sells);
- before it is added, the stop of every layer moves to the basket's break-even with the new layer included, plus
  the spread and the slippage: "locked profit >= the new layer's loss" (no add when that stop would be within the
  spread of the price);
- lots 1.0, 0.5, 0.25 of the first (normal: up to 3 layers; scalp: 2); one stop and one target for all layers; the
  scalp basket closes when its profit reaches the first layer's target profit.
- It reports R per base trade with and without layers, and how many "zero-risk" baskets closed below zero.

**Added after the first run** (it showed trade counts, not yet results):
- **The spread rule.** At Exness Standard spreads it refused 94-97% of the forex and BTCUSD setups, and about half
  of gold's: the median spread is 17-24% of the M5 ATR on forex and BTCUSD, against the rule's 10% (8%). So each
  mode is also run with the rule reading Raw spreads (0.4 x the recorded Standard spread, the lab's Raw figure):
  `spec_normal_raw` and `spec_scalp_raw`. These are read on Raw pricing; the spec's rule assumes an account with
  tight spreads.
- **BTCUSD in Normal mode.** The 48-hour hold crossed the daily rollover on every trade, and the EA's crypto rule
  (no BTCUSD trade held over the rollover, for its swap) refused all of them. BTCUSD exits before the next rollover
  (20:55 UTC) instead.

### Walk-forward, out of sample (2024-01 to 2025-10)

**Nothing passes.** Normal mode is about flat; the scalp loses. The holdout was not touched.

| Mode | Spread rule at | Priced on | Trades | Win | Profit factor | Total R | t | Drawdown |
|---|---|---|---|---|---|---|---|---|
| Normal | Standard | Standard | 154 | 38% | 1.09 | +1.8 | 0.22 | 3.7% |
| Normal | Raw | Raw | 363 | 42% | 1.04 | +5.5 | 0.44 | 3.9% |
| Scalp | Standard | Standard | 308 | 49% | 0.87 | -16.2 | -1.13 | 13.8% |
| Scalp | Raw | Raw | 471 | 46% | 0.75 | -46.6 | -2.70 | 21.9% |

By symbol (Normal, Raw rule, Raw pricing): gold 127 trades, profit factor 0.90; EURUSD 44, 1.04; GBPUSD 52, 1.40;
BTCUSD 140, 1.04. With the Standard rule forex took no out-of-sample trade at all, and BTCUSD 20.

On the whole choosing period (in sample), gold's Normal mode looked better at Standard spreads (M15: 198 trades,
profit factor 1.41, +14.0R, t 1.36; H1: 67 trades, 1.50, +7.4R). The walk-forward, which picks each window's
setting from the year before, did not keep it (gold out of sample: profit factor 1.03).

### What the regime filter adds (the scalp, in sample)

| Symbol | Hours | Filter on | Filter off |
|---|---|---|---|
| Gold | 07:00-18:00 UTC | 301 trades, -15.7R | 1093 trades, -74.3R |
| Gold | overlap | 133 trades, +0.3R | 510 trades, -42.4R |
| EURUSD | 07:00-18:00 UTC | 17 trades, -3.4R | 122 trades, -8.7R |
| GBPUSD | 07:00-18:00 UTC | 51 trades, -9.0R | 186 trades, -16.0R |
| BTCUSD | 07:00-18:00 UTC (any hour) | 42 trades, -3.3R | 245 trades, -27.2R |

The filter removes most of the band fade's losing trades, which is real, but what remains is still below zero.

### Pyramiding (replayed on the out-of-sample trades)

| Mode | Spread rule at | Base trades | Baskets that added layers | R without | R with | Profit factor without / with | Layered baskets closed below zero |
|---|---|---|---|---|---|---|---|
| Normal | Standard | 154 | 69 | +2.6 | +7.6 | 1.07 / 1.22 | 0 |
| Normal | Raw | 363 | 144 | +6.2 | +6.6 | 1.07 / 1.08 | 0 |
| Scalp | Standard | 308 | 94 | -16.1 | -19.2 | 0.86 / 0.82 | 0 |
| Scalp | Raw | 415 | 124 | -35.9 | -33.7 | 0.78 / 0.78 | 0 |

(Before swaps, priced on Standard. The replay without layers reproduces the lab: the scalp to 0.1R, Normal mode
within 2R, the swaps it leaves out.)

### What it shows

- **The spec's spread rule is written for a tight-spread account.** At Exness Standard spreads it switches off
  forex and BTCUSD almost entirely.
- **Normal mode is the spec's best part, and it is about flat:** profit factor 1.04 to 1.09 out of sample, far
  from 1.3 and well within luck (t 0.2 to 0.4). It is the same finding as the earlier trend pullbacks.
- **The scalp loses**, like every band fade tested here. The regime filter cuts its losses by three quarters but
  does not turn it round.
- **Pyramiding amplifies; it does not create an edge.** It added +5R to Normal mode at Standard spreads (not
  significant on 154 trades), nothing at Raw, and made the Standard scalp worse. The free-roll lock held: no
  layered basket closed below zero in the replay, at the lab's slippage. A fast market that gaps past several
  stops at once can still break it.

## Sixth search: a better scalper rule? (2026-11-27, PRD 16 B41)

The owner asked for the scalper (E6) to be improved. The bar, fixed in B41 before any run: E6 changes only if the
walk-forward numbers improve on the rule as shipped (gold: profit factor 0.90, -27.9R, 687 trades) and stay
positive with the spread 1.5 times wider, on at least 100 trades. No figure was promised.

### A look at 2023 first (in sample for every fold)

2023 is never a test window of the walk-forward, so it can be looked at freely. The pullback rule at every hour,
up to 20 trades a day, 1R target, out within 60 minutes:

| 2023, after costs | Gold: trades | Win | Profit factor | BTCUSD: trades | Win | Profit factor |
|---|---|---|---|---|---|---|
| Every hour | 2785 | 42% | 0.65 | 2301 | 37% | 0.56 |
| London 00:00-07:00, weekdays | 817 | 39% | 0.57 | 496 | 34% | 0.49 |
| London 08:00-12:00 | 566 | 46% | 0.74 | 250 | 40% | 0.58 |
| London 13:00-16:00 (the overlap) | 324 | 48% | 0.86 | 295 | 45% | 0.79 |
| London 16:00-20:00 | 525 | 42% | 0.67 | 423 | 43% | 0.69 |
| Weekends | 12 | | | 410 | 27% | 0.36 |
| Only with the H1 trend | 1855 | 42% | 0.67 | 1602 | 38% | 0.58 |
| ATR rank 70-100 (busy market) | 833 | 45% | 0.77 | 1030 | 42% | 0.67 |
| ATR rank 0-30 (quiet market) | 837 | 40% | 0.59 | 345 | 32% | 0.43 |
| Stop buffer 0.5 ATR, stop at least 1 ATR | 2185 | 41% | 0.66 | 2171 | 37% | 0.54 |

- The median spread is 12.5% of the stop on gold and 18% on BTCUSD. A coin flip with a 1R target and that cost
  wins about 44% of the time. The rule wins 42% on gold: **its entry is no better than chance, and the spread
  does the rest.**
- Only 25% of gold trades were ever 1R in profit within the hour, and 2% reached 1.5R.
- No block of hours and no filter is above 1.0. The overlap and a busy market lose least.

### The candidates (fixed before any run)

The pullback rule on M5, 4 trades a day, London weekdays, every combination of:

| What | Values |
|---|---|
| Entry window (London time) | 13:00-15:45, out by 16:00 (as shipped) / 13:00-19:45, out by 20:00 / 08:00-15:45, out by 16:00 |
| H1 trend | off / only with the last closed H1 bar's side of its EMA(50) (as E2's HtfTrend) |
| Volatility band | off / ATR rank 50-100 / ATR rank 70-100 over the last 1920 bars (as E1's VolBand) |
| Target and hold | 1R in 60 min (as shipped) / 1.5R in 60 / 1.5R in 120 / 2R in 120 / 2R in 120 with break-even at 1R / 2R in 120 with a 2 ATR trail after 1R |
| Stop | buffer 0.2 ATR, at least 0.5 ATR (as shipped) / buffer 0.5 ATR, at least 1 ATR |

3 x 2 x 3 x 6 x 2 = **216 settings a symbol**, on gold and on BTCUSD (weekdays only, which is B41's "BTCUSD without
weekends"; "gold alone" is gold's own row). Lab family `scalp_six`. In each 3-month test window a symbol trades
the setting that made the most R in the 12 months before it, as in every search here.

### Walk-forward, out of sample (2024-01 to 2025-10)

432 backtests on 2023-01 to 2025-10 (`python -m tools.research.lab select --family scalp_six`); the holdout year
was not touched.

| Exness Standard | Trades | Win | Profit factor | Total R | t | R at 1.5x spread | Drawdown |
|---|---|---|---|---|---|---|---|
| Gold, E6 as shipped (fourth search) | 687 | 46% | 0.90 | -27.9 | -1.08 | -43.6 | 20.8% |
| **Gold, sixth search** | 401 | 41% | 0.95 | -8.1 | -0.36 | -15.6 | 15.2% |
| BTCUSD, E6 as shipped | 921 | 39% | 0.83 | -87.0 | -2.54 | -150.7 | 38.7% |
| **BTCUSD, sixth search** | 686 | 44% | 1.02 | +9.2 | 0.32 | -20.1 | 12.0% |
| **Both, sixth search** | 1087 | 43% | 0.99 | +1.1 | 0.03 | -35.7 | 20.1% |

On Raw and Zero pricing, chosen on each account's own costs: gold 0.95 and 0.95, BTCUSD 0.99 and 1.00. All fail.

What each test window traded (the setting chosen on the 12 months before it) and what it made:

| Window from | Gold: chosen setting | Gold | BTCUSD: chosen setting | BTCUSD |
|---|---|---|---|---|
| 2024-01 | 2R in 120 min, H1 trend, ATR rank 70-100, wide stop, break-even at 1R | 44 trades, -8.5R | 2R in 120, H1 trend, ATR rank 70-100 | 46, -14.2R |
| 2024-04 | 1R in 60, H1 trend, ATR rank 70-100 | 54, -3.7R | 1.5R in 60, H1 trend, ATR rank 70-100 | 41, -6.0R |
| 2024-07 | 2R in 120, H1 trend, ATR rank 70-100, wide stop | 40, -10.3R | 1.5R in 60, 13:00-19:45, H1 trend, ATR rank 70-100 | 124, +10.8R |
| 2024-10 | 2R in 120, 08:00-15:45, H1 trend, ATR rank 70-100, trail | 50, +2.6R | 1.5R in 120, 13:00-19:45, H1 trend, ATR rank 70-100 | 115, +27.2R |
| 2025-01 | the same | 82, -4.3R | the same | 129, -11.0R |
| 2025-04 | 2R in 120, ATR rank 50-100 | 68, -0.1R | the same | 107, +0.9R |
| 2025-07 | 2R in 120, H1 trend, ATR rank 50-100 | 63, +16.1R | the same | 124, +1.4R |

In sample, over the whole choosing period, 4 of gold's 216 settings and 1 of BTCUSD's 216 ended above zero; the
best made +9.0R in 602 trades (gold) and +14.0R in 1153 trades (BTCUSD). The rule as shipped made -51.1R and
-121.5R there.

### What it shows

- **It does not meet the bar of B41, so E6 is not changed.** The bar was: better than the rule as shipped *and*
  still positive with the spread 1.5 times wider. Gold stays below zero; BTCUSD's +9.2R becomes -20.1R at the
  wider spread; both together make +1.1R in 1087 trades (t 0.03), which is nothing.
- **The filters take a clear loser to about break-even.** Every window chose a busy market (ATR rank from 50 or
  70 up) and all but one the H1 trend. They remove the worst trades: gold's loss falls from -27.9R to -8.1R and
  BTCUSD's from -87.0R to +9.2R, on fewer trades. What is left has no edge: the entry is still a coin flip, now
  roughly paying its costs.
- **The result rests on two windows.** BTCUSD's +9.2R is +38.0R in the second half of 2024 and -28.8R in the
  other five windows; gold's best window (+16.1R) is the last.
- **Longer holds and larger targets were chosen, but did not pay:** on the whole period no 2R setting made more
  than +9R on gold.
- **More hours do not help.** London's morning added to the overlap gave the three worst settings on both
  symbols (-284R to -342R).
- **The holdout year stays untouched**, kept for a rule that passes the walk-forward.

If the owner wants E6 to lose less while it runs for learning (as B34 to B37 built it knowing it failed), the
least bad measured setting is: overlap hours and the hours after them (13:00-19:45 London), only with the H1
trend, only in a busy market (ATR rank 70-100). The H1 trend and the ATR rank are not inputs of E6 today: that
would be an engine change (MQL5, mirror, fixtures, parity) and a decision for the owner, taken knowing the
measured result is break-even at best.

## Seventh search: trades "predictable" enough for a fixed lot (2026-11-30, PRD 16 B44)

Owner's request, 2026-11-30: find trades predictable enough for the EA to take at a fixed 0.02 lots. Three
candidates, fixed in the PRD before any run. "Predictable" was measured as the gate of PRD 9.3, with the win rate
beside it: a high win rate alone says little (see W below).

**Answer: none passes.** The two new families lose. A grade over the engines' own signals meets the gate's
walk-forward numbers, then makes nothing on the holdout year. By the owner's decision the best of the three, the
grade, is built anyway: off by default and experimental, as E6 was.

### The candidates (fixed before any run)

| | Candidate | Rule | Settings |
|---|---|---|---|
| G | A grade over the signals of E1-E5 | The engines' entries, stops and targets as they are. A rule on closed bars marks some signals "A". 15 conditions (H1 trend agrees; H4 trend agrees; ATR rank at least 50, at least 70, at most 50; stop in the lowest or highest third in ATR; spread's share of the stop at most the median; the previous day moved the same way; another engine entered the same side in the 4 hours before; each weekday), alone or in twos | 106 rules, chosen again for each window |
| S | Sweep and reclaim, M15 | Price trades through the previous UTC day's high or low, or the 00:00-07:00 UTC range, and closes back inside on that bar or within 3 bars. Enter against the sweep; stop 0.1 or 0.3 ATR beyond its extreme; target 1.5R, 2.5R or the middle of the range | 24 a symbol, 5 symbols |
| W | Weekend-gap fade, M15 | After a closure of 36 hours or more, a gap of 1, 2 or 4 ATR that is still open on a bar closing 22:15-23:45 UTC. Enter toward the last close before the closure (the target); stop 1 or 2 gaps away; out by 08:00 or 20:00 UTC | 12 a symbol, 4 symbols |

S and W ran through the lab as the earlier searches did: 168 backtests on 2023-01 to 2025-10
(`python -m tools.research.lab select --family sweep_reclaim --family gap_fade`). G reads the Strategy Tester
journals of the 14 engine-pairs of `docs/hours-check.md` at their current hours
(`python -m tools.research.grade select`, `out/research/grade.md`). In each 3-month window it uses the rule with
the highest t-statistic in the 12 months before, among rules with at least 40 trades there.

### Walk-forward, out of sample (2024-01 to 2025-10)

| | Trades | Win | Profit factor | Total R | t | R at 1.5x spread | Drawdown | Verdict |
|---|---|---|---|---|---|---|---|---|
| S, all five symbols | 1237 | 29% | 0.74 | -222.7 | -4.71 | -275.6 | 69.6% | fails |
| W, all four symbols | 65 | 62% | 0.74 | -5.8 | -0.93 | -6.5 | 4.4% | fails |
| G, trades graded A (one rule for all pairs) | 394 | 48% | 1.47 | +85.7 | 3.35 | +77.4 | 5.1% | meets the walk-forward rows |
| G, the trades it left out | 854 | 44% | 1.27 | +115.6 | 2.99 | +92.4 | 11.4% | |
| G, one rule for each engine, graded A | 386 | 47% | 1.49 | +81.7 | 3.30 | +73.8 | 5.0% | meets the walk-forward rows |

By symbol, S lost on every one (profit factor 0.65 to 0.80). W made 36 trades on gold, 12 each on EURUSD and
GBPUSD and 5 on USDJPY.

### Holdout (2025-10-16 to 2026-11-01), G only, run once

The rule chosen on the 12 months before the holdout was "the H1 trend agrees". It marked 456 of the year's 647
trades.

| | Trades | Win | Profit factor | Total R | t | R at 1.5x spread |
|---|---|---|---|---|---|---|
| Graded A | 456 | 39% | 0.99 | -2.6 | -0.10 | -15.2 |
| The rest | 191 | 37% | 0.90 | -6.7 | -0.40 | -10.2 |
| All trades | 647 | 38% | 0.96 | -9.3 | -0.29 | -25.3 |

The holdout was not run for S and W: they failed the walk-forward and are not built.

### What it shows

- **The grade's walk-forward result is the engines' result, not the grade's.** In that window the trades it left
  out also met four of the five rows (profit factor 1.27 against the bar of 1.3). The graded trades made 0.082R a
  trade more than the rest, with a t of 1.04: within luck. The engines' settings were themselves chosen with this
  period's data, so the window flatters every trade in it.
- **The rule is not stable.** Seven windows chose seven different rules: a Tuesday three times, the H4 trend
  three times, a Wednesday, the H1 trend. A real effect would be chosen again and again.
- **On the holdout year the graded trades made nothing** (-2.6R in 456 trades), and less than nothing with the
  spread 1.5 times wider. That year is not clean for these engines (the six combinations of
  `docs/selected-check.md` were picked with it), which flatters it if anything.
- **One condition is worth a note.** Over the whole choosing period, trades whose spread was a small share of
  their stop made +107.3R (t 3.07), and the other half +21.0R, below zero at the wider spread. That is in sample
  and partly says which symbols are cheap. It is the condition to watch in the demo forward test.
- **A high win rate is not an edge.** The gap fade won 62% of its trades and lost money: its wins are smaller
  than its losses. S won 29%.
- **The sweep's breakout lost in the first search, and so does its reversal.** Costs take both sides.

### What is built, and what it is not

The grade (G) and the lot rule of B44 go into the EA in the next build step: off by default, experimental, in no
shipped preset switched on. It did not pass the gate. A signal graded A would be sized at 0.02 lots only when
that is more than its normal size and its stop-out costs at most 20% of equity. The evidence that would count is
the 8-week demo forward test of PRD 9.3, on the owner's demo account.

## Eighth search: the book's scalping rules, for a small account (2026-12-01, PRD 16 B45)

Owner's request, 2026-12-01: improve the scalper with the ideas of the book "15 Scalping Strategies" (Forex
Tester), so that an account of 20 to 50 USD can trade more; on gold and BTCUSD. The book gives indicator recipes
and no results. Eleven of its fifteen rules can be tested as written; they were fixed in the PRD before any run,
with E6's own rule on M1 beside them.

**Answer: no rule meets the bar, on either symbol; E6 is not changed.** On gold every rule of the book loses
less than E6 does, and the best two break even, but none stays above zero when the spread is 1.5 times wider. And
the smaller the stop, the more a rule loses: what a small account needs is what costs most.

### The candidates (fixed before any run)

Each rule as the book writes it, buys and sells mirrored, decided on closed bars; the target is the book's own
take-profit over its stop. Not testable: #2 (levels drawn by hand), #7 (a slope judged by eye), #13 (an
indicator the book does not define), #15 (30-minute bars). The book's stops are fixed pips for forex pairs; here
the stop is 1 or 2 ATR(14) from the close.

Each rule in 8 settings: M1 or M5 bars, stop 1 or 2 ATR, every hour or 07:00-20:00 UTC. Out after 30 minutes on
M1 and 60 on M5, at most 4 trades a day, the spread at most 25% of the stop, no entry in the rollover. 90
backtests a symbol (`python -m tools.research.lab select --family book_... --symbol ...`).

The bar (as B41): a rule replaces E6's only if its walk-forward beats E6 as shipped at every hour and is above
zero with the spread 1.5 times wider, on at least 100 trades.

### Gold: walk-forward, out of sample (2024-01 to 2025-10)

| Rule (the book's number) | Trades | Win | Profit factor | Total R | t | R at 1.5x spread | Against the bar |
|---|---|---|---|---|---|---|---|
| E6 as shipped, M5, every hour (the baseline) | 1874 | | 0.75 | -200.4 | | | |
| #12 two MACDs | 1595 | 47% | 1.00 | +11.3 | 0.29 | -24.5 | better than E6, below zero at 1.5x |
| #1 EMA 50/100 touch + Stochastic | 1109 | 47% | 0.99 | -1.2 | -0.04 | -26.2 | better than E6, below zero at 1.5x |
| #4 Bollinger breakout above EMA 200 | 1755 | 49% | 0.96 | -11.7 | -0.31 | -51.3 | better than E6, below zero at 1.5x |
| #5 SMA 200 + Stochastic | 1726 | 45% | 0.92 | -55.5 | -1.46 | -93.7 | better than E6, below zero at 1.5x |
| #11 MACD + Stochastic | 521 | 40% | 0.78 | -56.2 | -2.48 | -74.7 | better than E6, below zero at 1.5x |
| #9 Heiken Ashi through SMA 144 | 1149 | 44% | 0.88 | -67.8 | -2.14 | -95.4 | better than E6, below zero at 1.5x |
| #14 Bollinger touch + RSI 9 | 1387 | 60% | 0.82 | -81.5 | -3.19 | -112.5 | better than E6, below zero at 1.5x |
| #10 ADX + RSI 7 | 1458 | 42% | 0.86 | -86.6 | -2.34 | -117.4 | better than E6, below zero at 1.5x |
| #8 Heiken Ashi + EMA 20/50 | 1835 | 45% | 0.86 | -108.2 | -2.81 | -154.9 | better than E6, below zero at 1.5x |
| #6 EMA 5 of the lows + RSI 9 | 1714 | 56% | 0.82 | -115.3 | -3.66 | -154.3 | better than E6, below zero at 1.5x |
| #3 Bollinger + RSI + Stochastic, faded | 1188 | 40% | 0.77 | -136.4 | -3.74 | -166.3 | better than E6, below zero at 1.5x |
| E6's own rule on M1 | 2053 | 42% | 0.67 | -381.3 | -8.67 | -531.7 | worse than E6 |

Of the 77 choices the walk-forward made (eleven rules, seven windows), all were M5 bars and 71 a stop of 2 ATR;
M1 was never chosen. The eleven rules together, each setting over the whole choosing period (in sample):

| Setting | Trades | Total R | Rules above zero |
|---|---|---|---|
| M1, stop 1 ATR, every hour | 29331 | -6550 | 0 of 11 |
| M1, stop 1 ATR, 07:00-20:00 UTC | 27285 | -5995 | 0 of 11 |
| M1, stop 2 ATR, every hour | 32834 | -5749 | 0 of 11 |
| M1, stop 2 ATR, 07:00-20:00 UTC | 30212 | -4726 | 0 of 11 |
| M5, stop 1 ATR, every hour | 27914 | -4179 | 0 of 11 |
| M5, stop 1 ATR, 07:00-20:00 UTC | 23411 | -3179 | 0 of 11 |
| M5, stop 2 ATR, every hour | 28371 | -2366 | 0 of 11 |
| M5, stop 2 ATR, 07:00-20:00 UTC | 22835 | -1506 | 0 of 11 |

### BTCUSD: walk-forward, out of sample (2024-01 to 2025-10)

| Rule (the book's number) | Trades | Win | Profit factor | Total R | t | R at 1.5x spread | Against the bar |
|---|---|---|---|---|---|---|---|
| E6 as shipped, M5, every hour (the baseline) | 2448 | | 0.62 | -404.6 | | | |
| #11 MACD + Stochastic | 675 | 38% | 0.76 | -90.4 | -3.09 | -147.3 | better than E6, below zero at 1.5x |
| #9 Heiken Ashi through SMA 144 | 1137 | 42% | 0.74 | -151.0 | -4.31 | -249.5 | better than E6, below zero at 1.5x |
| #1 EMA 50/100 touch + Stochastic | 1254 | 35% | 0.70 | -202.8 | -5.06 | -291.3 | better than E6, below zero at 1.5x |
| #12 two MACDs | 1401 | 35% | 0.78 | -210.8 | -4.96 | -315.7 | better than E6, below zero at 1.5x |
| #10 ADX + RSI 7 | 1566 | 38% | 0.71 | -222.2 | -5.21 | -339.7 | better than E6, below zero at 1.5x |
| #8 Heiken Ashi + EMA 20/50 | 1745 | 41% | 0.74 | -232.8 | -5.64 | -372.9 | better than E6, below zero at 1.5x |
| #3 Bollinger + RSI + Stochastic, faded | 1335 | 33% | 0.66 | -255.1 | -6.06 | -346.3 | better than E6, below zero at 1.5x |
| #14 Bollinger touch + RSI 9 | 1662 | 55% | 0.53 | -267.9 | -9.20 | -378.3 | no better than E6 |
| #4 Bollinger breakout above EMA 200 | 1696 | 42% | 0.56 | -316.8 | -8.38 | -431.9 | no better than E6 |
| #5 SMA 200 + Stochastic | 1948 | 38% | 0.67 | -324.4 | -7.29 | -458.7 | better than E6, below zero at 1.5x |
| #6 EMA 5 of the lows + RSI 9 | 1792 | 49% | 0.51 | -352.4 | -10.71 | -479.3 | no better than E6 |
| E6's own rule on M1 | 2261 | 40% | 0.63 | -515.1 | -11.42 | -734.5 | no better than E6 |

Every rule loses, each with a t below -3. The eleven rules together, each setting over the whole choosing
period (in sample):

| Setting | Trades | Total R | Rules above zero |
|---|---|---|---|
| M1, stop 1 ATR, every hour | 19781 | -4650 | 0 of 11 |
| M1, stop 1 ATR, 07:00-20:00 UTC | 17594 | -4019 | 0 of 11 |
| M1, stop 2 ATR, every hour | 35599 | -8154 | 0 of 11 |
| M1, stop 2 ATR, 07:00-20:00 UTC | 33247 | -7328 | 0 of 11 |
| M5, stop 1 ATR, every hour | 26793 | -5325 | 0 of 11 |
| M5, stop 1 ATR, 07:00-20:00 UTC | 22409 | -4392 | 0 of 11 |
| M5, stop 2 ATR, every hour | 35454 | -5167 | 0 of 11 |
| M5, stop 2 ATR, 07:00-20:00 UTC | 29548 | -4204 | 0 of 11 |

A trade loses 0.14R to 0.24R on average in every setting, most on M1. (The M1 settings with a 1-ATR stop take
fewer trades because the spread is then often more than a quarter of the stop, and such an entry is refused.)

### What a stop costs at 0.01 lots

On the newest three months of recorded bars (2026-07 to 2026-10), the median stop:

| Symbol | Bars | Stop | Cost | Of a 25 USD account | Of a 50 USD account |
|---|---|---|---|---|---|
| Gold | M1 | 1 ATR | 1.88 USD | 8% | 4% |
| Gold | M1 | 2 ATR | 3.76 USD | 15% | 8% |
| Gold | M5 | 1 ATR | 4.35 USD | 17% | 9% |
| Gold | M5 | 2 ATR | 8.70 USD | 35% | 17% |
| BTCUSD | M1 | 1 ATR | 0.37 USD | 1% | 1% |
| BTCUSD | M1 | 2 ATR | 0.73 USD | 3% | 1% |
| BTCUSD | M5 | 1 ATR | 0.92 USD | 4% | 2% |
| BTCUSD | M5 | 2 ATR | 1.83 USD | 7% | 4% |

### What it shows

- **The rules of the book are better than E6's on gold, and still not profitable.** The two best made +11.3R and
  -1.2R in more than a thousand trades each: nothing. With the spread 1.5 times wider all of them lose.
- **A smaller stop loses more, in all eleven rules.** Gold's spread is about 0.24 USD: an eighth of a 1-ATR stop
  on M1, a thirty-fifth of a 2-ATR stop on M5. The setting that least loses is the one a 25 USD account cannot
  afford (8.70 USD a stop-out, 35% of it); the one it can afford (1.88 USD) loses most.
- **E6's own rule on M1 is worse than on M5** on gold (profit factor 0.67 against 0.75), for the same reason,
  and no better on BTCUSD (0.63 against 0.62, with a larger total loss).
- **BTCUSD is worse than gold for every rule.** Its stop is cheap at the smallest lot (0.37 to 1.83 USD), which is
  why a small account can trade it, but its spread is a larger share of that stop: the best rule there made -90R
  in 675 trades.
- **A high win rate is not an edge.** The two rules that won 56% and 60% of their trades lost: their targets are
  smaller than their stops (0.625R and 0.5R).
- The holdout year was not run: no rule met the bar.

### What is built, and what it is not

Nothing changes in E6. What does change for a small account is in PRD 16 B46 (0.12.0): the low-balance preset
risks at most 10% on a trade and 20% a day, and no trade is opened that would take the day past its limit.

## Ninth search: what the research on other EAs suggested (2026-12-02, PRD 16 B47)

Owner's request, 2026-12-02: research existing EAs for ways to improve this one. What was read is listed in the
PRD entry. Two ideas from it had not been tested here, and both were fixed in the PRD before any run.

**Answer: the trend rule fails. The volume filter is the first candidate here that meets the walk-forward rows and
stays above zero on the holdout year, but its own contribution is within what luck gives.** Nothing is built from
either without the owner's go, and nothing is switched on.

### The candidates (fixed before any run)

| | Candidate | Rule | Settings |
|---|---|---|---|
| T | Trend on daily bars | A close above the highest high of the 20 or 55 daily bars before it is bought, below their lowest low sold; stop 2 or 3 ATR(14), trailed that far behind the price; target 10R; out after 90 days. Swaps counted; BTCUSD held over the rollover | 4, chosen for the five symbols together |
| A | "In play" filter on E1L and E1U | The engines' own signals. Keep those whose 60 minutes before the bar's close traded at least 1.0, 1.25 or 1.5 times the median tick volume of the same 60 minutes on the 14 days before | 3 thresholds |

T ran through the lab: 20 backtests (`python -m tools.research.lab select --family trend_d1`, scored by
`lab.trend_results`). A reads the Strategy Tester journals of the five E1 pairs of `docs/hours-check.md`
(`python -m tools.research.inplay`, `out/research/inplay.md`).

One correction was made after T's first run, in which the three forex pairs took no trade: the lab priced an
entry at a daily bar's close with the widest spread of that day (the rollover's), above the EA's spread cap. A
daily bar now carries the spread of its last minute. The rule and its settings did not change (PRD 16 B47).

### T: walk-forward, out of sample (2024-01 to 2025-10)

| | Trades | Win | Profit factor | Total R | t | R at 1.5x spread | Drawdown | Verdict |
|---|---|---|---|---|---|---|---|---|
| T, five symbols | 82 | 41% | 1.21 | +5.7 | 0.58 | +5.5 | 4.3% | fails: 82 trades, profit factor, t |
| XAUUSD | 13 | 69% | 6.25 | +12.2 | 2.23 | +12.2 | 1.0% | |
| BTCUSD | 19 | 37% | 1.38 | +2.6 | 0.47 | +2.5 | 1.5% | |
| USDJPY | 12 | 42% | 1.50 | +1.9 | 0.49 | +1.8 | 1.3% | |
| GBPUSD | 19 | 42% | 0.28 | -4.4 | -2.05 | -4.5 | 2.4% | |
| EURUSD | 19 | 26% | 0.32 | -6.5 | -2.29 | -6.6 | 3.4% | |

Each setting over the whole choosing period (in sample): profit factor 1.05, 1.07, 1.10 and 1.32, +2.9R to +8.1R
on 80 to 190 trades, none with a t above 0.8. A trade was held 14 days at the median; swaps took 3.0R.

What its stop costs at 0.01 lots (2 ATR of the newest three months of daily bars), and the smallest account that
can trade it:

| Symbol | Stop at 0.01 lots | Account at 2% risk | Account at 10% risk |
|---|---|---|---|
| XAUUSD | 167 USD | 8,300 USD | 1,700 USD |
| BTCUSD | 44 USD | 2,200 USD | 440 USD |
| USDJPY | 13 USD | 670 USD | 130 USD |
| GBPUSD | 11 USD | 570 USD | 110 USD |
| EURUSD | 9 USD | 450 USD | 90 USD |

### A: walk-forward, out of sample (2024-01 to 2025-10)

1,338 E1 trades in the choosing period; the ratio is known for 1,328 (median 0.99). The windows chose 1.25 four
times, then 1.0 three times.

| | Trades | Win | Profit factor | Avg R | Total R | t | R at 1.5x spread | Drawdown |
|---|---|---|---|---|---|---|---|---|
| Kept by the filter | 279 | 50% | 1.46 | +0.185 | +51.5 | 2.71 | +47.5 | 4.8% |
| Left out | 565 | 46% | 1.23 | +0.110 | +62.4 | 2.22 | +49.7 | 7.1% |
| All E1 trades | 844 | 48% | 1.30 | +0.135 | +113.9 | 3.36 | +97.2 | 8.2% |

The kept trades meet every walk-forward row of PRD 9.3. Kept against left out: +0.075R a trade, t 0.88.

### A: holdout (2025-10-16 to 2026-10-15), run once

The threshold chosen on the 12 months before it: 1.0.

| | Trades | Win | Profit factor | Avg R | Total R | t | R at 1.5x spread | Drawdown |
|---|---|---|---|---|---|---|---|---|
| Kept by the filter | 203 | 41% | 1.11 | +0.049 | +9.9 | 0.59 | +6.3 | 10.4% |
| Left out | 253 | 40% | 0.96 | -0.017 | -4.3 | -0.23 | -9.2 | 9.5% |
| All E1 trades | 456 | 41% | 1.02 | +0.012 | +5.6 | 0.22 | -2.9 | 12.8% |

Kept against left out: t 0.59. By pair, total R of the kept trades against the ones left out:

| Pair | Walk-forward: kept | left out | Holdout: kept | left out |
|---|---|---|---|---|
| E1L EURUSD | 54 trades, +22.2R | 89, -1.8R | 44, +5.0R | 27, +2.5R |
| E1L GBPUSD | 42, +10.4R | 96, +6.8R | 35, +1.9R | 41, -13.0R |
| E1L USDJPY | 33, +10.5R | 55, +10.0R | 30, -2.5R | 34, +6.0R |
| E1L XAUUSD | 17, +7.0R | 31, +14.0R | 7, +8.0R | 6, -3.0R |
| E1U XAUUSD | 133, +1.4R | 294, +33.4R | 87, -2.5R | 145, +3.3R |

### What it shows

- **The trend rule is not an edge here, and not for a small account.** Out of sample it made +5.7R in 82 trades,
  with a t of 0.58. All of it is gold (13 trades), in a period in which gold rose; EURUSD and GBPUSD lost in
  every setting. On gold its stop is 167 USD at the smallest lot.
- **The filter's kept trades pass the lab's rows; the filter itself is not shown to work.** The kept trades have
  the walk-forward numbers (profit factor 1.46, t 2.71) and a holdout year above zero (+9.9R, also at the wider
  spread). But in the walk-forward window the trades it left out nearly pass too (profit factor 1.23), because
  the engines' hours and pairs were chosen with that period: the window flatters every E1 trade. What the filter
  adds is +0.075R a trade with a t of 0.88, and on the holdout +0.066R with a t of 0.59. Both are within luck.
- **On the holdout the kept trades did not make a significant profit:** profit factor 1.11, t 0.59. "Profitable"
  in the gate's words, but not distinguishable from zero. And that year is not clean for these engines (the six
  combinations of `docs/selected-check.md` were picked with it).
- **It points one way on the London breakout and the other way on the US one.** On E1L the kept trades did
  better in both periods taken together (+50.1R against +29.1R, then +12.4R against -7.5R), though not on every
  pair in every period. On E1U, gold at the US open, the kept trades did worse both times (+1.4R against +33.4R,
  then -2.5R against +3.3R): the opposite of what the paper reports for the US open. "E1L only" is a reading
  made after the results were seen; it is a new guess, not a result.
- **The threshold is not stable:** 1.25 in the first four windows, 1.0 in the last three and for the holdout.
- **What would count** is the row of the gate that is left: 8 weeks on the demo account, with the filter's
  trades marked, compared with these numbers.

### What is built, and what it is not

Nothing yet. If the owner wants the filter tried on the demo, it becomes an input of E1L and E1U (the smallest
ratio a signal needs; 0 = off, the default), with its mirror and parity test, and the forward report
(`python -m tools.reports.forward`) tells its trades apart. No preset would switch it on.

## Tenth search: the owner's fixed-dollar scalper (2026-12-02, PRD 16 B49)

Owner's request, 2026-12-02: "collect 1-2 dollars a trade, close it and start another real fast, making losses
also be max 2 or 1 dollar, especially in New York London overlap". Tested as specified, fixed in the PRD before
any run. It differs from every scalper before it in one thing: the stop and the target are dollars at the
smallest lot, not multiples of the ATR.

**Answer: it loses, in all 96 settings, on all three symbols.** Out of sample it costs 0.11 to 0.31 USD a trade
at 0.01 lots. Smaller and faster is worse: the walk-forward never chose the 1 USD stop or the M1 bars.

### The rule (fixed before any run)

At 0.01 lots: a stop of 1 or 2 USD and a target of 1 or 2 USD, both from the entry price (gold 1.00 a dollar,
BTCUSD 100, EURUSD 10 pips); the four pairs 1/1, 2/2, 1/2 and 2/1. Entries from four rules already defined: E6's
pullback and burst, and the book's #12 (two MACDs) and #1 (EMA 50/100 with the Stochastic). On M1 and M5. Only in
the London-New York overlap as E6 has it (bars closing after 13:00 and up to 15:45 London, out by 16:00), out
after 30 minutes on M1 or 60 on M5, up to 20 trades a day, one open at a time. 32 settings a symbol, 96 backtests
(`python -m tools.research.lab select --family usd_...`, scored by `lab.dollar_results`).

The bar: above zero out of sample after costs, and still above zero with the spread 1.5 times wider, on at least
100 trades.

### Walk-forward, out of sample (2024-01 to 2025-10), in USD at 0.01 lots

| Symbol | Entry rule | Trades | A day | Won | Profit factor | Total R | t | USD in all | USD a trade | USD a month |
|---|---|---|---|---|---|---|---|---|---|---|
| Gold | E6 pullback | 950 | 2.4 | 58% | 0.79 | -81.9 | -3.35 | -166 | -0.18 | -7.9 |
| Gold | E6 burst | 1344 | 3.1 | 56% | 0.79 | -122.1 | -3.96 | -248 | -0.18 | -11.8 |
| Gold | #12 two MACDs | 494 | 1.6 | 55% | 0.68 | -69.3 | -3.89 | -141 | -0.29 | -6.7 |
| Gold | #1 EMA + Stochastic | 257 | 1.2 | 46% | 0.71 | -39.5 | -2.58 | -80 | -0.31 | -3.8 |
| BTCUSD | E6 pullback | 718 | 2.1 | 43% | 0.73 | -107.4 | -4.16 | -218 | -0.30 | -12.2 |
| BTCUSD | E6 burst | 1182 | 3.2 | 47% | 0.77 | -148.9 | -4.55 | -302 | -0.26 | -16.9 |
| BTCUSD | #12 two MACDs | 504 | 1.5 | 46% | 0.73 | -70.4 | -3.32 | -143 | -0.28 | -6.8 |
| BTCUSD | #1 EMA + Stochastic | 290 | 1.3 | 47% | 0.79 | -32.1 | -1.97 | -65 | -0.22 | -3.1 |
| EURUSD | E6 pullback | 598 | 1.6 | 45% | 0.79 | -33.8 | -2.27 | -68 | -0.11 | -3.3 |
| EURUSD | E6 burst | 788 | 1.9 | 49% | 0.67 | -72.5 | -4.60 | -147 | -0.19 | -7.0 |
| EURUSD | #12 two MACDs | 388 | 1.3 | 44% | 0.74 | -28.8 | -2.34 | -58 | -0.15 | -2.8 |
| EURUSD | #1 EMA + Stochastic | 267 | 1.2 | 42% | 0.79 | -15.4 | -1.53 | -31 | -0.12 | -1.5 |

Every row is below zero at the recorded spread, so none can be above it at 1.5 times the spread. Of the 82
choices the walk-forward made (twelve rows, up to seven windows each), every one was M5 bars and 81 a stop of
2 USD.

Over the whole choosing period (in sample) no setting made money: 0 of 32 on each symbol. The least bad and the
worst:

| Symbol | Setting | Trades | Won | Profit factor | USD in all | USD a trade |
|---|---|---|---|---|---|---|
| Gold | #1, M5, stop 1 USD, target 2 USD | 394 | 28% | 0.69 | -89 | -0.23 |
| Gold | E6 burst, M1, stop 2 USD, target 1 USD | 5631 | 59% | 0.67 | -1502 | -0.27 |
| BTCUSD | #1, M5, stop 2 USD, target 2 USD | 438 | 45% | 0.81 | -77 | -0.18 |
| BTCUSD | E6 burst, M1, stop 2 USD, target 1 USD | 4455 | 52% | 0.56 | -1501 | -0.34 |
| EURUSD | #1, M5, stop 2 USD, target 2 USD | 393 | 45% | 0.88 | -28 | -0.07 |
| EURUSD | E6 burst, M1, stop 1 USD, target 1 USD | 3554 | 42% | 0.70 | -525 | -0.15 |

### What it shows

- **A small fixed stop does what was written down before the run.** With gold's spread of about 0.24 USD at
  0.01 lots a 1/1 trade must be won 62% of the time; the pullback won 42% of such trades on M1. Taking 1 USD
  against a 2 USD stop wins more often (58% to 59%) and needs 67% or more.
- **Faster loses faster.** The settings that trade most (M1, 5 to 10 trades a day) lost the most: about 1,500 USD
  at the smallest lot in 2.8 years on gold and on BTCUSD. The ones that lost least trade once a day.
- **The overlap is the most active time and not a better one for this.** E6 in the overlap with its own stops
  made -27.9R on gold (fourth search); with dollar stops it makes -81.9R.
- **The loss is about what a round trip costs.** A trade loses 0.11 to 0.31 USD on average; spread and slippage
  together are about 0.25 to 0.30 USD on gold, 0.12 to 0.16 on BTCUSD and 0.10 on EURUSD at 0.01 lots. Before
  costs the entries are worth about nothing, as in every search before.
- **A cheaper account type does not rescue it.** Re-priced on Exness Raw and Zero (a commission instead of most
  of the spread; fills not simulated again), the twelve rows together still lose 0.17 USD a trade, against 0.21
  on Standard, and every row stays below a profit factor of 0.9.
- The holdout year was not run: nothing met the bar.

### What is built, and what it is not

Nothing. The rule as specified would have turned the three 5 to 9.5 USD stop-outs of 30 November and 1 December
into many 1 to 2 USD ones that add up to more.

## Eleventh search: published rules on stock indices and daily bars (2026-12-09, PRD 16 B53)

Owner's request, 2026-12-09: "This EA is not yet profitable, probably built poorly. Research algorithms we can use
to make it profitable." The research, its sources and what the results mean for the account are in
`docs/profitability-research.md`. This is the search itself.

**Answer: two of five published rules stand, both on stock indices, and neither fits a 140 USD account.** The dip
rule passes on the Nasdaq 100 and is not refuted on the S&P 500. The noise-area rule is not refuted on USTEC and
fails on US500. The last half hour fails. The 200-day rule holds as a brake. The Bitcoin ensemble does not hold.

It differs from the ten searches before it in three things: every candidate is a published rule at its published
settings (no grid, nothing chosen on our data); the markets are stock indices and daily bars, where the research
found evidence; and the bar is stricter, because by now 1,184 settings had been tried.

### The candidates and the bar (fixed before any run)

| | Rule | Published | Data |
|---|---|---|---|
| K1A | The last half hour: at 15:30 New York the price against the close before; out at 16:00; stop 0.5% | 2018 | The broker's M1 bars of US500m and USTECm, 1,344 sessions from 2021-07-19 (the server has no one-minute bars before); DE30m reported |
| K1B | The noise area: looked at every half hour; beyond the band of the 14-day usual move and beyond the VWAP; out at the close; stop at the opposite band | May 2024 | The same |
| K2 | The dip in an uptrend: 2-day RSI under 10 above the 200-day average; out above the 5-day average | 2008 | Public daily closes: Nasdaq 100 from 1986, S&P 500 from 2016; Nasdaq Composite and the broker's bars reported |
| K3 | Long only above the 200-day average | 2007 | The same closes, BTCUSDT from 2017, gold from the broker's H1 bars |
| K4 | The Bitcoin breakout ensemble: nine lookbacks of 5 to 360 days, sized to 25% volatility | April 2025 | BTCUSDT daily closes |

- *Passes*: t of the average trade at least 3 on all the data; above zero after publication, at costs 1.5 times
  higher and with the broker's overnight charge. *Not refuted*: above zero on all of those, t under 3. *Fails*:
  anything else. K3 and K4 *hold* when, with the charge, they made money after publication and fell less than
  the asset, on all the data and after publication.
- Costs: K1 at the bid and ask of each bar's recorded spread, and 1.5 and 2 times wider. K2 and K3 0.02% a round
  trip on public closes; Bitcoin 0.10% of each change. The overnight charge is the broker's own long swap as the
  terminal gives it: 7.6% a year on US500m, 8.0% on USTECm, 4.5% on gold; 8% assumed for Bitcoin.
- `python -m tools.research.index_intraday` and `python -m tools.research.daily_rules`, each doing its own
  arithmetic on bars (not the old bot's backtester); `out/research/eleventh/k1.md` and `daily.md`.

### K1, intraday momentum (average trade in 0.01% of the price, after the spread)

| Rule | Index | Trades | Average trade | t | After publication | Spread 1.5 times wider | Before any spread | Verdict |
|---|---|---|---|---|---|---|---|---|
| K1A | US500 | 1,343 | -2.91 | -4.76 | the same | -4.16 | -0.49 (t -0.79) | fails |
| K1A | USTEC | 1,343 | -2.65 | -3.70 | the same | -3.77 | -0.51 (t -0.70) | fails |
| K1B | US500 | 1,214 | +0.45 | 0.36 | +0.14 (567 trades) | -0.83 | +2.95 (t 2.33) | fails |
| K1B | USTEC | 1,150 | +3.80 | 2.01 | +4.22 (533 trades, t 1.39) | +2.67 | +6.07 (t 3.21) | **not refuted** |
| K1A | DE30 (reported) | 1,376 | -2.15 | -4.61 | the same | -3.52 | +0.65 (t 1.38) | |
| K1B | DE30 (reported) | 1,493 | -1.87 | -1.73 | +0.75 (709 trades) | -3.36 | +1.09 (t 1.01) | |

K1B on USTEC: 216 trades a year, 40% won, profit factor 1.21, the trades sum to +43.7% of the position's value in
5.4 years, deepest fall 8.7%, Sharpe ratio 0.91 (0.94 after publication); +3.95, +4.44, +3.62, +4.58 and +4.42 in 2022 to 2026 (-1.03 in the five months of
2021); +1.53 at twice the spread; +3.66 with the EA's Friday 20:00 UTC rule; the band alone, without the VWAP,
+3.76. A usual stop is 1.88% of the price away. Looked at after the run, and not part of the verdict: with every
entry and every exit at a look filled one minute late, +2.85 (t 1.54); the same on US500, +0.04.

### K2, the dip in an uptrend

| Index | Data | Trades | A year | Won | Average trade | t | After publication (2009 on) | With the overnight charge | With a stop | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| Nasdaq 100 | 1986 to 2026 | 331 | 8.4 | 71% | +0.55% | 3.78 | 159 trades, +0.55%, t 4.01 | +0.44% (t 2.94) | 348 trades, +0.31% (t 2.27) | **passes** |
| S&P 500 | 2016 to 2026 | 80 | 8.9 | 72% | +0.42% | 2.49 | all of it | +0.31% (t 1.79) | 86 trades, +0.28% (t 1.49) | **not refuted** |
| Nasdaq Composite (reported) | 1971 to 2026 | 416 | 7.6 | 66% | +0.10% | 0.78 | 150 trades, +0.67%, t 4.87 | -0.03% | +0.09% | |
| USTECm, the broker's bars (reported) | 2021-07 to 2026-12 | 42 | 11.3 | 71% | +0.83% | 3.75 | all of it | +0.72% | 43 trades, +0.46% (t 1.69) | |
| US500m, the broker's bars (reported) | 2021-07 to 2026-12 | 43 | 11.5 | 77% | +0.67% | 3.66 | all of it | +0.57% | 45 trades, +0.50% (t 2.34) | |

Worst trade: -29.3% (October 1987), -8.0% since 2009. The stop (3 times the 20-day average absolute daily change
under the entry, 2.7% on the Nasdaq 100 on average) was hit 74 times in 348 trades. Before 2009 the rule lost on
the Nasdaq Composite: 266 trades, -0.22% a trade.

### K3 and K4, an asset held with a brake (growth a year; deepest fall)

| Rule | Asset | From | The rule | With the overnight charge | Holding | After publication, with the charge / holding | Verdict |
|---|---|---|---|---|---|---|---|
| K3 | Nasdaq 100 | 1986-10 | +11.0%; 61% | +4.5%; 68% | +14.0%; 83% | +4.0%, fall 26% / +14.4%, fall 50% | holds |
| K3 | S&P 500 | 2017-09 | +7.7%; 20% | +1.3%; 28% | +12.2%; 34% | the same | holds |
| K3 | Nasdaq Composite (reported) | 1971-11 | +11.0%; 48% | +4.8%; 56% | +10.4%; 78% | +4.0%, fall 26% / +12.3%, fall 52% | holds |
| K3 | Bitcoin | 2018-03 | +24.2%; 64% | +19.1%; 65% | +17.6%; 77% | the same | holds |
| K3 | Gold, the broker's bars | 2019-04 | +12.8%; 28% | +9.0%; 32% | +14.9%; 35% | the same | holds |
| K4 | Bitcoin | 2018-08 | +15.3%; 19% | +13.6%; 21% | +27.6%; 77% | -2.9% a year, fall 16% / -28.1% a year, fall 65% | does not hold |

### What it shows

- **The last half hour has decayed.** Before any spread it made -0.5 on both US indices in 2021 to 2026.
- **The noise area finds something before costs on both US indices** (t 2.3 and 3.2), and the spread decides what
  is left: nothing on US500, +3.8 on USTEC. A t of 2.0 is not proof: with six results carrying a t there is about
  one chance in eight that the best of six worthless rules shows as much.
- **The dip rule made the same +0.55% a trade on the Nasdaq 100 before its publication and after it.** With the
  stop an EA order must carry it keeps +0.31% (t 2.27).
- **The 200-day rule halves the falls and is not an edge.** On an index CFD the overnight charge takes more than
  half of what it makes; on Bitcoin and gold it keeps most.
- **K4 lost 5% in the 20 months after its publication while Bitcoin lost 43%.** The bar asks for money made after
  publication, so it does not hold. It is one more try of the family that the ninth search's T tried.
- **The account.** At the smallest lot a usual stop is 25 USD (K1B on USTEC), 37 USD (K2 on USTEC) and 18 USD
  (K2 on US500): 13 to 26% of 140 USD. A trade risks 1% on about 2,500, 3,600 and 1,800 USD. With a stop on every
  trade and 1% risked, the two rules together earn about 5% a year on the tested record.
- **What MetaTrader records as a bar's spread is one number at every hour of the day** (40 points on US500 since
  September 2026): the broker's quoted figure, not what each order paid. That is why the wider rows are read.

### A fault found on the way

The first export of US500 wrote every time an hour early: the lab terminal read the server as UTC+1 while it was
starting (UTC+0 ten minutes later, for USTEC). The first K1 run therefore tested 08:30 to 15:00 New York, and it
showed: every K1A trade of 2021 and 2022 lost exactly the spread. Those numbers are void. The export now takes the
offset as an input and records it, `tools/research/store.py` refuses a file with another offset than the
server's, and the study stops when the bars' daily pause is not at 17:00 New York. No rule, setting, cost or
verdict was changed after any result was seen. The owner's own MetaTrader read UTC+0.0 on each of its last 14
starts.

### The independent review

A reviewer who was not told the results wrote the five rules again from the PRD row and got identical trades,
altered every bar after a decision without moving an earlier trade, and found no look-ahead and no error in a
cost or a sign. Five small faults in what is reported beside the verdicts were found and put right before the
numbers above were written: the deepest fall did not count a loss on the first day; the Sharpe ratio and the
days' t left out the sessions without a trade (K1B on USTEC: 0.91, not 1.19); 174 session bars of 2023 carry a
recorded spread of zero, now read as missing (it touched one K1A trade on each US index); the clock check read
the year's pause and not each season's; a session without its first bar would have counted in no average (there
is none in this data). No verdict changed. What stays as it was, by the PRD row: a stop is filled at its own
price also when the price gaps through it, which flatters the "with a stop" rows of K2 on the broker's bars.

### What is built, and what it is not

Nothing in the EA: 0.13.0 stays. Built: the two study tools, the store for the lab's exports and the public
closes, and their 38 tests. K1B on USTEC and K2 on USTEC and US500 may be built as experimental engines, off by
default and in no preset (PRD B53): that is stage C, on the owner's word, after PRD decisions on the index
symbols and their session clock, on holding over nights and weekends, on the stop and the target each order
carries, and on room on the panel.

**Built the same day on the owner's word (0.14.0, PRD 16 B55):** K1B as engine E7 on USTEC and K2 as engine E8 on
USTEC and US500, experimental and off. Their Python mirrors take the trades of this search's own code (E7 all 793
entries from 2023-02-15, E8 all 43 and 45); in the Strategy Tester on 2026-06-01 to 2026-12-08 every EA trade is one
of this search's, and the four E7 signals it did not take were refused by the EA's rule against adding to a losing
position. Their target, three times the stop distance, would have been reached by 2 of K1B's 1,150 trades and by none
of K2's. Their record from now on: `python -m tools.tester.indexrecord forward`, once a week.
