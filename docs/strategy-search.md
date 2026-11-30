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
