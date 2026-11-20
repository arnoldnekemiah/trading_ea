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
