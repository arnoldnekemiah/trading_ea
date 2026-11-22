# The dual-mode spec: what the EA has, and what the lab says

The owner's question (2026-11-21): can the "Multi-Asset Dual-Mode MT5 Expert Advisor Architecture
Specification" be applied? The owner chose to test its strategies and its pyramiding in the lab first, and to keep
the EA's way at the loss limits (switch Off, open trades keep their SL and TP).

## 1. What the EA already has

Most of the spec's safety layer is in the EA now. To run with the spec's numbers, set these inputs:

| Spec | In the EA | Input to set |
|---|---|---|
| Daily loss lock 3% | Switches the EA Off at the limit; open trades keep their SL and TP (owner's choice). The EA counts only its own trades | `MaxDailyLossPct` 3.0 |
| Hard drawdown stop 10% | The same, from the EA's own peak | `MaxDrawdownPct` 10.0 (default) |
| USD portfolio heat 2% | A cap on the total risk of the open trades. All four symbols are USD pairs, so this is the spec's USD cap | `MaxOpenRiskPct` 2.0 |
| Correlation | Trades holding one currency in the same direction | `MaxSameCurrencyDirection` (for example 2) |
| News: high-impact, MT5 calendar | `News.mqh` reads MT5's calendar for the symbols' currencies | `NewsBlackout` true, `NewsMinutesBefore` and `NewsMinutesAfter` 15 |
| Server-side stop on every order; no martingale, grid or averaging down | Enforced: every entry goes through one decision, which refuses an order without SL and TP | - |
| Lot size from equity, risk % and tick value | `Risk.mqh`, from the symbol's tick value and the stop distance | `RiskPerTradePct` |
| Spread filter | A cap per symbol in points, a pause after a long breach; the scalper E6 also refuses a spread over 25% of its stop | `MaxSpreadPoints`, `SpreadBreachSeconds` |
| Weekend protection for BTCUSD | No BTCUSD entry whose time exit crosses the rollover; forex weekend rule | `CryptoNoRolloverHold`, `WeekendRule` |
| Extreme volatility (regime C) | Cuts the risk when ATR is far above its median. It cannot block entries (the multiplier must be above 0) | `HighVolAtrRatio` 2.5, `HighVolMultiplier` 0.25 |
| Break-even at 1R, ATR trailing, time exit | Per engine, off by default | `<engine>_BreakevenAtR` 1.0, `<engine>_TrailAtrMult` 2.0 |
| A magic number per engine | Yes, one per engine | - |

**Not in the EA:**
- the spread check against the M5 ATR (the EA's cap is in points);
- ADX and the regime engine;
- the spec's two strategies;
- pyramiding;
- trailing from the highest high since the entry (the EA trails behind the price).

Section 2 says what the lab found for the spec's strategies and pyramiding.

## 2. What the lab says about the rest (2026-11-21)

Tested as every strategy here is tested (`docs/strategy-search.md`, fifth search):
- gold, EURUSD, GBPUSD and BTCUSD, 2023-01 to 2025-10;
- the old bot's backtester with recorded spreads and slippage, fills on M1;
- a walk-forward that picks each quarter's setting from the year before;
- the gate: profit factor 1.3, t 1.64, drawdown 15%.

**Nothing passes**, so nothing was built in MQL5 and the holdout year was not touched.

| Part of the spec | Out of sample | Verdict |
|---|---|---|
| Normal mode (EMA 20-50 pullback in regime A, M15 / H1) | Profit factor 1.04 to 1.09, +1.8R to +5.5R in 154 to 363 trades | About flat: no edge shown |
| Scalping mode (Bollinger / RSI sweep fade in regime B, M5) | Profit factor 0.75 to 0.87, -16R to -47R | Loses |
| The regime filter | Cuts the scalp's losses by about three quarters | Helps, but not enough |
| The spread rule (10% of M5 ATR) | Refuses 94-97% of forex and BTCUSD setups at Exness Standard spreads | Needs a Raw or Zero account |
| Pyramiding (0.5x and 0.25x layers, stops locked at break-even first) | Normal mode +2.6R -> +7.6R; scalp -16.1R -> -19.2R; no layered basket closed below zero | Amplifies, adds no edge |

**What this means for applying the spec:**
- **Its safety layer:** you can apply that today with the inputs in section 1.
- **Its strategies:** they would add rules that do not make money here. Normal mode is the only part near
  break-even, and the walk-forward did not keep the good in-sample look it had on gold.
- **Pyramiding:** its "zero net risk" lock held in the replay. But adding to trades that have no edge only makes
  their results bigger, in either direction.

If you still want any of it on the demo (like E6), the candidate is Normal mode, with or without pyramiding, as an
engine that arrives switched off. That is a decision for you: it would be built knowing it failed.
