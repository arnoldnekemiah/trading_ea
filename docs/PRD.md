# PRD: Neketrader EA, a standalone Expert Advisor for MetaTrader 5

Version 0.1, 2026-11-17. "Neketrader EA" is a working name.

This document specifies a new, separate project: the trading bot rebuilt as an Expert Advisor (EA) that a customer
attaches to their own MetaTrader 5 on Windows or Mac. It is written for the owner and for whoever builds it,
including a Claude Code session that has never seen the original project.

---

## 0. How to use this document

1. **Create the new project.** Make an empty folder outside the old repo (for example `~/Documents/projects/
   neketrader-ea`), run `git init`, and copy this file into it as `docs/PRD.md`.
2. **Add the rules file.** Copy Appendix C into the new project as `CLAUDE.md`. It holds the safety and
   architecture rules every coding session must follow.
3. **Give the builder the old project to read.** The old Python bot is the reference implementation (Appendix A
   lists which file holds which rule). In Claude Code, start the session in the new folder and add the old repo
   as a second directory: `claude --add-dir ~/Documents/projects/trading_bot`.
4. **Build one phase at a time.** Section 11 is the workplan. Ask for one phase per session, for example:
   "Read docs/PRD.md. Build Phase 1. Stop when its acceptance checks pass and tell me what you verified."
5. **You do the steps only you can do.** Installing MT5, attaching the EA to a demo chart, switching modes and
   anything that places an order are owner steps. Each phase lists them.
6. **Keep this document current.** A decision that changes a requirement is written here first, then built.
   Section 13 lists the decisions still open.

Requirement ids (`EA-FR-12`, `EA-NFR-3`) are cited in commit messages and tests.

---

## 1. Summary

**What it is.** One compiled EA file (`.ex5`) that runs inside the customer's MT5 terminal. It reads the market,
finds setups with rule-based engines, sizes each trade from the account's equity, places the order with a stop
loss and a take profit, manages the open trade, and enforces loss limits. It needs no server of ours to trade.

**Why this shape.** The first product design ran one MT5 terminal per client on our servers. That costs about
0.8 GB of memory per client and requires us to hold clients' MT5 passwords. An EA runs on the customer's own
terminal: our cost per customer is close to zero, we hold no passwords, and it works on Windows and Mac.

**What carries over.** The trading logic, risk rules and exit rules of the Python bot, ported rule for rule and
verified against it (Section 9). The research habit also carries over: nothing is sold or switched on by default
until it passes the validation gate.

**Honest starting point.** In the Python lab (data 2023-01 to 2026-10, Exness), no strategy is rated "holds up".
The best results are below. The product must not be sold on these numbers; Section 9 sets the bar.

| Engine and pair | Walk-forward | Holdout year | Lab verdict |
|---|---|---|---|
| US-open range breakout, XAUUSD M5 | 435 trades, +19.4R | 306 trades, +2.3R | weak evidence |
| London-open range breakout, XAUUSD M15 | 109 trades, +5.8R | 12 trades, +5.9R | not better than chance |
| Order block, XAUUSD M15 | 56 trades, +1.2R | 21 trades, +10.7R | not better than chance |
| Supply/demand, XAUUSD M15 | 28 trades, -7.5R | 19 trades, +1.8R | failed |
| Trend pullback, XAUUSD H1 | 261 trades, -19.2R | 168 trades, +31.2R | failed |
| Band fade (scalp), XAUUSD M5 | 438 trades, -119.3R | 163 trades, +3.5R | failed |

R is the result of a trade as a multiple of the amount risked on it.

## 2. Goals and non-goals

**Goals**
- G1. A customer installs one file, attaches it to one chart, chooses a mode, and the EA trades their account
  within limits they set.
- G2. The same decisions as the reference Python engines on the same bars (parity, Section 9.1).
- G3. Fail safe: every position has a broker-side stop loss and take profit; a crash, a closed laptop or a lost
  connection never leaves a position unprotected.
- G4. Sellable: licensing, a trial, an installer guide, versioned updates.
- G5. Broker-neutral where possible: symbol names, digits, server time and filling rules are read from the
  terminal, not assumed.

**Non-goals for version 1**
- No server-side signal engine, web dashboard or per-user Telegram service. (An optional licence server is the
  only backend.)
- No martingale, grid, averaging down or trading without a stop.
- No AI or machine-learning trade ideas.
- No DLLs (they are refused by the MQL5 Market and distrusted by customers).
- No netting accounts, no MT4, no mobile (the MT5 phone app cannot run EAs).
- No crypto, stocks or indices in the default presets.

## 3. Users

- **Customer (trader):** has an MT5 account at Exness or another broker, on Windows or Mac. Not a programmer.
  Wants to choose a risk level, switch the EA on, and see what it does and why.
- **Owner (vendor):** builds, tests and sells the EA; issues licences; supports customers; decides which engines
  and presets ship.

## 4. Product principles (binding)

1. Every order carries a stop loss and a take profit at the broker.
2. Position size comes only from the risk module (Section 7.4). No fixed-lot shortcut that bypasses it.
3. Every entry goes through one function, `Entry::Decide` (Section 7.3). There is no second copy of that decision.
4. Decisions use closed bars only. A value at bar *t* never uses data after *t*.
5. The EA trades only positions it opened (its own magic numbers). It never touches the customer's manual trades.
6. Loss limits count only the EA's own trades, each as a % of the equity it was sized on. Deposits, withdrawals
   and manual trades never trip them.
7. Defaults are safe: first attach starts in Off; risk per trade 0.5%; all optional exits off. One exception, by
   the owner's decision: the group exits of B39 are on by default once they are built.
8. Nothing ships switched on that has not passed the validation gate (Section 9.3).
9. No promise of profit anywhere in the product, the documentation or the website.

## 5. Tech stack

| Layer | Choice | Notes |
|---|---|---|
| EA language | **MQL5**, compiled to `.ex5` | One EA; logic split into include files |
| IDE and compiler | **MetaEditor** (ships with MT5) | Command-line compile: `metaeditor64.exe /compile:<file> /log`; on the Mac it runs under the Wine that MT5 for Mac ships |
| Standard library | `Trade\Trade.mqh` (`CTrade`), `Trade\PositionInfo.mqh`, `Trade\SymbolInfo.mqh`, `Trade\AccountInfo.mqh`, `Controls\Dialog.mqh` (panel) | No third-party MQL libraries |
| Indicators | **Own implementations** in `Include/Neke/Indicators.mqh` | MT5's `iATR` is a simple average; the reference uses Wilder smoothing. Own code keeps parity |
| Backtesting | **MT5 Strategy Tester**, model "Every tick based on real ticks", with forward testing | Automated with `terminal64.exe /config:<tester.ini>`; reports parsed by Python |
| News | **MT5 built-in economic calendar** (`CalendarValueHistory` and related functions) | Replaces the unofficial web feed of the Python bot. Not available in the tester: see EA-FR-33 |
| Notifications | **MT5 push** (`SendNotification`, to the MT5 phone app) and terminal alerts | Optional Telegram through `WebRequest` in a later version |
| Persistence | Files under `MQL5/Files/Neke/` (CSV and one binary state file) and terminal global variables | No database |
| Tooling | **Python 3.11**, pandas, pytest, ruff | Parity harness, tester automation, report parsing. Never runs in production |
| Licence server (direct-sale channel only) | **FastAPI**, **Postgres**, SQLAlchemy, Alembic, Docker Compose, Caddy (HTTPS) | Small: one 2 GB Linux server. Reuses the old project's stack |
| Website | Static site (any generator) | Product page, install guide, risk disclosure, purchase |
| Version control and CI | Git, GitHub Actions | CI runs the Python tests and the parity checks on recorded data; compiling in CI needs a Windows runner |

## 6. Architecture

### 6.1 Runtime model

One EA instance, attached to **one chart**, trades **all configured symbols**. It does not depend on the chart's
symbol or timeframe.

| MT5 event | What the EA does |
|---|---|
| `OnInit` | Check licence, account type (hedging required), inputs; load state; rebuild open trades (EA-FR-40); build the panel; start a 1-second timer |
| `OnTimer` (1 s) | The main loop: Section 6.2 |
| `OnTick` | Nothing heavy: marks that a tick arrived (the timer does the work, so quiet charts do not stall other symbols) |
| `OnTradeTransaction` | Detect fills and closes of the EA's own positions; write the journal; update counts and limits |
| `OnChartEvent` | Panel buttons: mode, approvals, engine switches |
| `OnDeinit` | Save state; remove the panel. Open positions keep their broker-side SL and TP |

### 6.2 The main loop (each second)

1. Read account equity, the EA's open positions and server time.
2. Check loss limits (EA-FR-20). A breach switches the mode to Off.
3. For each symbol: update the spread watch (EA-FR-24).
4. For each (engine, symbol): if a new bar has **closed** on the engine's timeframe, evaluate it (Section 7.2).
   A signal goes to `Entry::Decide` (Section 7.3).
5. Manage open trades: time exits and partial take-profits every second; stop management after each closed M1
   bar (EA-FR-27).
6. Update paper trades (Watch mode).
7. Expire approvals; refresh the panel; save state when it changed.

### 6.3 Modules (`Include/Neke/`)

| File | Responsibility |
|---|---|
| `Types.mqh` | `Signal`, `Decision`, `TradeState`, enums (mode, side, reasons) |
| `Clock.mqh` | Server time to UTC; London and New York clocks with daylight saving; session windows; trading day and week |
| `Bars.mqh` | Closed-bar access per symbol and timeframe; new-bar detection; gap checks |
| `Indicators.mqh` | Wilder ATR, EMA, ATR percentile rank, confirmed swings, higher-timeframe trend |
| `Symbols.mqh` | Symbol mapping (suffixes such as `XAUUSDm`), specs, currency legs |
| `Engines/RangeBreakout.mqh` (E1), `Engines/Zones.mqh` (E2, E3), `Engines/VolumeProfile.mqh` (E5), `Engines/OverlapScalper.mqh` (E6) | The signal engines (Section 7.2). E4 trend pullback is not built (B10, B29) |
| `Risk.mqh` | Sizing, guards, loss-limit accounting, adaptive risk |
| `Entry.mqh` | The one entry decision |
| `Orders.mqh` | Order check and send, filling modes, retries, modify, close |
| `Manage.mqh` | Break-even, trailing, stale exit, partial take-profit, time exit |
| `Paper.mqh` | Virtual trades for Watch mode |
| `News.mqh` | Calendar blackout |
| `State.mqh` | Save, load and rebuild after a restart |
| `Journal.mqh` | CSV journals and the report |
| `Panel.mqh` | On-chart panel |
| `Notify.mqh` | Push notifications and alerts |
| `Licence.mqh` | Licence and trial |

### 6.4 Time

All rules are written in UTC or on a named local clock (Europe/London, America/New_York). MT5 bar times are
broker **server** time.

- **EA-FR-1.** `Clock` converts server time to UTC with `TimeTradeServer() - TimeGMT()`, re-read every minute and
  rounded to the nearest 30 minutes. In the Strategy Tester (where both are equal) the input
  `TesterServerUtcOffsetHours` is used, with an optional daylight-saving rule (`none`, `EU`, `US`).
- **EA-FR-2.** London and New York daylight saving are computed in code: UK, last Sunday of March to last Sunday
  of October; US, second Sunday of March to first Sunday of November.
- **EA-FR-3.** The trading day for daily limits and counts is the UTC day by default (`TradingDay = UTC | Broker`).

## 7. Functional requirements

### 7.1 Install, accounts and modes

- **EA-FR-4.** Installation is: copy `NeketraderEA.ex5` to `MQL5/Experts/`, attach to any chart, allow Algo
  Trading. An illustrated guide covers Windows and Mac.
- **EA-FR-5.** On start the EA refuses, with a clear message on the chart and in the Experts log, when: the
  account is a netting account; trading is disabled for the account or the terminal; a configured symbol cannot
  be found; the licence is invalid.
- **EA-FR-6. Modes.**

| Mode | New trades | What happens to a signal |
|---|---|---|
| Off | No | Logged only |
| Watch | Paper only | A virtual trade is tracked and journaled; no order |
| Approve | After the customer's Yes | A panel prompt with Yes / No and an expiry (`ApprovalTimeoutSeconds`, 300); a push notification says a signal is waiting |
| Auto | Yes | The order is sent |

  In every mode, the EA keeps managing positions it already opened (time exits, stop management).
- **EA-FR-7.** First attach starts in **Off**. After a terminal restart the EA returns to the last mode the
  customer chose when `ResumeModeAfterRestart = true` (default), else Off. (Open decision D1.)
- **EA-FR-8.** A loss-limit breach or a refused account check switches the mode to Off, says why on the panel,
  and sends a push notification. Only the customer switches it back. A switch to Watch for the licence
  (EA-FR-53) is different: the mode the customer chose returns by itself when the licence is valid again (B38).
- **EA-FR-9.** Switching to Auto, and closing all positions, ask for a second click to confirm. Switching to Off
  or Watch never asks.
- **EA-FR-10.** Each engine-symbol pair has its own on/off switch on the panel (select its cell, then Switch off / Switch on;
  B43). Switches survive a restart.

### 7.2 Signal engines

Common rules for every engine:

- **EA-FR-11.** An engine evaluates only the bar that has just **closed** on its timeframe, once.
- **EA-FR-12.** Minimum history before any decision: `max(3 x AtrPeriod, 30)` bars. Indicators are computed on
  enough bars that warm-up error is negligible (ATR and EMA: at least 10 x the period).
- **EA-FR-13.** Entry price is the current ask for a buy and bid for a sell. SL and TP are rounded to the
  symbol's digits. A signal is dropped when SL/TP are on the wrong side of the entry, or when the SL lies inside
  the spread (buy: SL >= bid; sell: SL <= ask).
- **EA-FR-14.** Every decision produces a reason string, signal or not ("no breakout", "against the EMA trend",
  "spread 31% of the stop (max 25%)"). The last reason per pair is shown on the panel and journaled.
- **Indicator definitions (for parity):**
  - True range: `max(high - low, |high - prevClose|, |low - prevClose|)`.
  - ATR(n): Wilder smoothing, `atr = atr_prev + (tr - atr_prev) / n`, seeded with the first bar's true range
    (its high minus low) and valid after n bars.
  - EMA(n): `alpha = 2 / (n + 1)`, seeded with the first close, valid after n bars.
  - ATR percentile rank: the rank (0-100) of the current ATR among the last `LookbackBars` ATR values including
    itself; unavailable until a quarter of the lookback exists.
  - Higher-timeframe trend (H1 or H4): +1 when the close of the last **closed** higher-timeframe bar is above its
    EMA(50), -1 when below, 0 while warming up. A filter set to it blocks trades against it and all trades at 0.
  - Confirmed swing high with half-width k: bar j whose high is the highest of bars j-k..j+k. It is known only at
    bar j+k; the latest confirmed level is carried forward. Swing lows mirror this.

#### Engine E1: Range breakout (ships in version 1)

Reference: `bot/strategies/session_breakout.py`. Times are read on the clock named by `Tz`.

1. **Range:** the highest high and lowest low of the bars that **open** in `[RangeStart, RangeEnd)` on the local
   day. If fewer than 80% of the expected bars exist, no trade that day ("market gap").
2. **Entry window:** only bars that **close** in `(RangeEnd, EntryEnd]`.
3. **Filters, in this order:** ATR > 0; volatility band, if set (ATR rank inside `[VolMinPct, VolMaxPct]`);
   range not wider than `MaxRangeAtr` x ATR; range not narrower than `MinRangeAtr` x ATR.
4. **Trigger (first close beyond the range):** with `buf = BufferAtr x ATR` of the current bar:
   - buy when `close > rangeHigh + buf` and the previous bar did not qualify by its own buffer
     (`prevClose <= rangeHigh + BufferAtr x prevATR`);
   - for the first bar after the range, "previous" is the range midpoint with no buffer;
   - sell mirrors this on the range low.
   A later first-close after price has returned inside is a new trigger.
5. **Trend filters:** `TrendFilter = EMA`: buys only above EMA(`EmaPeriod`), sells only below. Optional
   higher-timeframe filter.
6. **Stop:** `RangeMid` (the midpoint), `RangeOpposite` (the other side of the range) or `Atr`
   (entry -/+ `SlAtrMult` x ATR).
7. **Target:** entry +/- `RR` x the stop distance. Option `PrevDay`: the previous day's high (buy) or low (sell)
   when it is beyond the entry and at least `MinTargetR` stop distances away.
8. **Spread rule:** when `MaxSpreadStopFrac` is set, no trade while the spread exceeds that fraction of the stop.
9. **Time exit:** `ExitTime` on the local day, or `MaxHoldMinutes` after the bar's close if that is sooner.
   No trade when that moment has already passed.

| Input | London-open preset (XAUUSD, M15) | US-open preset (XAUUSD, M5) |
|---|---|---|
| `Tz` | Europe/London | UTC |
| `RangeStart` - `RangeEnd` | 00:00 - 08:00 | 13:30 - 14:00 |
| `EntryEnd` / `ExitTime` | 09:00 / 16:00 | 16:30 / 19:30 |
| `AtrPeriod` | 14 | 14 |
| `BufferAtr` | 0.2 | 0.0 |
| `MinRangeAtr` / `MaxRangeAtr` | off / 5.0 | 0.5 / off |
| `Stop` | Atr, `SlAtrMult` 1.5 | RangeOpposite |
| `RR` | 2.0 | 2.0 |
| `TrendFilter` | EMA 200 | none |
| `MaxSpreadStopFrac` | off | 0.25 |
| `MaxHoldMinutes` | off | off |
| Magic | 270101 | 270102 |

#### Engine E2: Order block (ships in version 1)

Reference: `bot/strategies/zones.py`, class `OrderBlock`. Timeframe M15.

1. **Impulse bar d:** body `|close - open| >= DisplacementAtr x ATR(d)`. With `RequireBos` (default true) a
   bullish impulse must close above the last confirmed swing high known at bar d-1 (bearish: below the swing low).
2. **Zone:** the most recent opposite-colour candle within the 5 bars before the impulse. Bullish impulse: the last
   down-close candle; distal = its low, proximal = its high; a **buy** zone. Bearish mirrors it (distal = high,
   proximal = low; a **sell** zone).
3. **Candidates:** impulses within the last `MaxZoneAgeBars` bars before the decision bar.
4. **Fresh:** since the impulse, no bar has reached the proximal line (buy: every low stayed above it).
5. **Touch at the decision bar:** buy: `low <= proximal` and `close > distal`. With `Confirm = Rejection` the bar
   must also close back above the proximal line.
6. Zones on both sides touched at once: no trade. Otherwise the zone with the most recent impulse is taken.
7. **Filters:** session window (the bar must close inside `[SessionStart, SessionEnd)`); optional volatility
   band; optional EMA trend; optional higher-timeframe trend.
8. **Stop:** beyond the distal line by `SlBufferAtr x ATR`. Dropped when the stop is under `MinStopAtr` or over
   `MaxStopAtr` ATR.
9. **Target:** `RR` x the stop distance. Option `Structure`: the nearest opposing zone edge or confirmed swing
   beyond the entry, when at least `MinTargetR` stop distances away.
10. **Time exit:** `MaxHoldMinutes` after the bar's close, and 5 minutes before the next rollover when
    `ExitBeforeRollover` is on.

| Input | Gold preset (XAUUSD, M15) |
|---|---|
| `DisplacementAtr` | 1.5 |
| `SwingLen` / `RequireBos` | 3 / true |
| `MaxZoneAgeBars` | 48 |
| `Confirm` | Touch |
| `Session` | 07:00 - 12:00 UTC |
| `TrendFilter` | none |
| `SlBufferAtr` / `MinStopAtr` / `MaxStopAtr` | 0.2 / 1.0 / off |
| `RR` | 3.0 |
| `MaxHoldMinutes` / `ExitBeforeRollover` | 480 / true |
| Magic | 270103 |

#### Engine E6: Scalper (PRD 16 B34-B37)

No reference in trading_bot. The research class `tools/research/strategies.py` `OverlapScalp` and the Python
mirror `tools/mirror/engines.py` `OverlapScalper` are written apart and take the same trades on recorded bars; the
MQL5 engine matches the mirror bar for bar. Since B36 it is part of the one EA, `NeketraderEA.ex5`, for everyone,
off by default like every engine. It **failed** the gate (`docs/strategy-search.md`, fourth search). Timeframe M5; times on the London clock.

1. **Window** (`Hours`, B37): **Always** (the default): every closed bar, every day the symbol trades (BTCUSD
   at weekends too); out after `MaxHoldMinutes` (60). **Overlap**: only bars that **close** in
   `(SessionStart, EntryEnd]` (13:00, 15:45], the London-New York overlap, Monday to Friday on the London clock
   (the overlap exists on weekdays only, B35), out by `ExitTime` (16:00) at the latest. The lab chose the rule and
   its defaults in the overlap.
2. **Rule `Pullback`** (the default): trend up when EMA(`EmaFast` 20) > EMA(`EmaSlow` 50) and the close >
   EMA(50); one of the last `PullbackBars` (3) bars had a low within `TouchAtr` (0.2) x its ATR above its EMA(20);
   the bar is bullish and closes above EMA(20) and above the previous bar's high. Stop level: the lowest low of
   those bars minus `SlBufferAtr` (0.2) x ATR. Sells mirror it.
3. **Rule `Burst`**: the bar's range is at least `BurstRangeAtr` (1.5) x the previous bar's ATR, its body at
   least `BurstBodyFrac` (0.6) of the range, and it closes in the outer `BurstCloseFrac` (0.25) of its range in
   the body's direction. Stop level: the bar's midpoint.
4. **Stop size:** from the bar's close to the stop level, `MinStopAtr` (0.5) to `MaxStopAtr` (2.0) x ATR, else
   no trade.
5. **Entry, stop, target:** entry at the ask (buy) or bid (sell); SL the stop level; TP `RR` (1.0) x the stop
   distance. No trade while the spread exceeds `MaxSpreadStopFrac` (0.25) of the stop.
6. **Time exit:** `MaxHoldMinutes` (60) after the bar's close; with `Hours` Overlap, `ExitTime` (16:00 London) if
   sooner. `Hours` Always needs `MaxHoldMinutes` above 0.
7. **Its own daily count:** `TradesPerDay` (4) per pair, apart from every other engine's count, as the
   reference's scalping strategy had its own (`scalp_trades_per_symbol_per_day`). Its trades never use up the
   other engines' turn. The open-trade caps and the loss limits are shared as for every engine.

| Input | Default |
|---|---|
| `Symbols` / `Timeframe` / `Tz` | XAUUSD,BTCUSD / M5 / Europe/London |
| `Hours` | Always (or Overlap) |
| `SessionStart` / `EntryEnd` / `ExitTime` | 13:00 / 15:45 / 16:00 (`Hours` Overlap only) |
| `Rule` / `RR` / `MaxHoldMinutes` / `TradesPerDay` | Pullback / 1.0 / 60 / 4 |
| Magic | 270106 |

#### The other engines (E3 and E5 were built by B29, switched off like every engine; E4 is not built)

- **E3 Supply/demand** (same framework as E2; `SupplyDemand` in `zones.py`): a base of 1 to `BaseMaxCandles` (3)
  candles, each with range <= `BaseMaxRangeAtr` (0.8) x ATR, directly before a leg-out candle with body >=
  `DisplacementAtr` x ATR. Demand: distal = lowest base low, proximal = highest base body top; valid when the
  leg-out closes above the proximal line. Supply mirrors it.
- **E4 Trend pullback** (H1; `bot/strategies/trend_pullback.py`): uptrend when EMA(50) > EMA(200) and close >
  EMA(50). Buy when, within the last `PullbackBars` (3) bars, a low came within `BufferAtr` (0.2) ATR of EMA(20)
  and the current bar is bullish and closes above EMA(20). Stop below the lowest low of those bars by 0.3 ATR,
  target 2R, hold up to 3 days.
- **E5 Volume profile** (`bot/strategies/volume_profile.py`): built by B29 for USDJPY, as the old bot ran it.
  The **band fade** is not planned: it failed every lab test.

### 7.3 The entry decision (`Entry::Decide`)

- **EA-FR-15.** Every signal, from every engine and every mode, passes through one function that checks, in this
  order, and stops at the first refusal:
  1. the engine-symbol switch is on and the mode allows entries;
  2. the symbol is tradable now (session open, trade mode full);
  3. the spread watch has not paused the symbol (EA-FR-24);
  4. **drift:** if the price has moved more than `MaxEntryDriftR` (0.3) of the stop distance since the signal
     (it can in Approve mode), refuse; otherwise the entry becomes the current price, SL and TP unchanged;
  5. the risk check (Section 7.4);
  6. size > 0.
- **EA-FR-16.** The result is sent (Auto), queued for approval (Approve), or opened as a paper trade (Watch).
  When the customer approves, steps 2 to 6 run again at that moment.

### 7.4 Risk

Reference: `bot/risk.py`.

- **EA-FR-17. Sizing.** `lots = floor_to_step(equity x RiskPct / 100 / lossPerLot)`, where `lossPerLot` is the
  loss of 1.0 lot from entry to stop, from `OrderCalcProfit` (fallback: ticks x tick value). Never rounded up.
  Capped at the symbol's maximum volume.
- **EA-FR-18. Small accounts.** When the size is below the minimum lot the trade is refused, unless
  `MinLotMaxRiskPct` is set and the minimum lot's stop-out costs at most that % of equity. Then the minimum lot is
  traded and the journal and panel say what % is really at risk.
- **EA-FR-19. Checks before every order,** in this order: loss limits (EA-FR-20); `MaxOpenTradesTotal` (6);
  `MaxOpenTradesPerSymbol` (6); no adding to a group in loss (the EA's open positions on the same symbol and
  side must not be in loss together: B40); trades per pair per day (EA-FR-21); the signal's time window has not
  ended;
  spread <= the symbol's `MaxSpreadPoints` (no cap set: refused); weekend rule (EA-FR-22); news blackout
  (EA-FR-23); currency exposure cap (EA-FR-25); adaptive risk (EA-FR-26); size; `MaxOpenRiskPct` (2.0; 0 = off).
- **EA-FR-20. Loss limits.** `MaxDailyLossPct` (2.0), `MaxDrawdownPct` (10.0), optional `MaxWeeklyLossPct`.
  They count the EA's own trades only. Each trade's result is a % of the account equity when it opened; the %s
  compound; floating results of open trades are included. Drawdown is measured from the peak of that compounded
  result, optionally since `DrawdownPeakSince`. A breach blocks entries and switches to Off (EA-FR-8).
  The equity at entry of each trade is stored in the state file and the trades journal, because the broker's
  history does not hold it.
- **EA-FR-21. Trades per day.** `MaxTradesPerSymbolPerDay` (6), counted per pair (`TradesPerDayScope = Pair`,
  all engines share it) or per engine and pair (`EnginePair`).
- **EA-FR-22. Weekend rule.** No new entries from Friday 20:00 UTC to Sunday 22:00 UTC.
- **EA-FR-23. News blackout.** No new entries from `NewsMinutesBefore` (30) before to `NewsMinutesAfter` (30)
  after a high-importance event for either currency of the pair (XAUUSD: USD). Events come from the MT5 economic
  calendar, re-read every 6 hours. If the calendar cannot be read the panel shows a warning and entries continue.
- **EA-FR-24. Spread watch.** A symbol whose spread stays above its cap for `SpreadBreachSeconds` (120) is
  paused for entries until the spread is back under the cap.
- **EA-FR-25. Currency exposure.** Optional `MaxSameCurrencyDirection`: no new trade when that many open EA
  trades already hold one of its currencies in the same direction (EURUSD sell and GBPUSD sell are both long USD).
- **EA-FR-26. Adaptive risk.** Optional: risk % multiplied by a factor at drawdown steps (for example 0.5 from
  5%, 0.25 from 10%), and by `HighVolMultiplier` when the engine's ATR is at least `HighVolAtrRatio` times its
  median.

Default risk inputs: `RiskPerTradePct 0.5`, `MaxDailyLossPct 2.0`, `MaxDrawdownPct 10.0`, `MaxOpenTradesTotal 6`,
`MaxOpenTradesPerSymbol 6`, `MaxTradesPerSymbolPerDay 6`, `MaxOpenRiskPct 2.0`, `MaxEntryDriftR 0.3`,
`MinLotMaxRiskPct off` (the counts were 4, 1 and 1 and the open-risk cap off until B40).
Spread caps have no default: the preset for each broker and account type sets them (Exness Standard gold: 300
points, where 1 point is $0.001).

### 7.5 Orders

Reference: `bot/orders.py`.

- **EA-FR-37.** Market orders through `CTrade`, with the engine's magic number, a comment holding the EA's
  signal id, SL and TP in the same request, and a deviation of half the spread cap by default.
- **EA-FR-28.** The filling mode is chosen from what the symbol allows (FOK, then IOC, then Return); on "invalid
  fill" the next mode is tried.
- **EA-FR-29.** `OrderCheck` runs before `OrderSend`. Requotes, price changes, off quotes and timeouts are
  retried up to 3 attempts with a growing pause, each at the fresh price, and never beyond the drift cap.
  An unknown result is **never** retried (a second send could double the position): it is reported and the next
  loop reconciles against the terminal's positions.
- **EA-FR-30.** SL and TP respect the symbol's stops level and freeze level. A stop that would be closer than the
  stops level drops the signal with that reason.
- **EA-FR-31.** Every attempt is journaled: request, return code, its name, fill price, latency in milliseconds.

### 7.6 Managing open trades

Reference: `bot/fills.py` (`TradeManager`, `managed_sl`). All optional rules are **off** by default, except
the group exits (EA-FR-56), which are on by the owner's decision (B39).

- **EA-FR-27. Stop management runs after each closed M1 bar**, not on every tick, using that bar's closing price
  on the closing side (bid for a buy, bid + spread for a sell). This matches what was tested.
  - **Stale exit:** once, `StaleAfterBars` engine bars after entry: close the trade if it is less than
    `StaleMinR` (0.3) R in profit.
  - **Break-even:** once profit reaches `BreakevenAtR`, move the stop to the entry.
  - **Trailing:** once profit reaches `TrailAfterR` (at once when unset), the stop is `TrailAtrMult` x ATR of the
    engine's timeframe behind the price.
  - A stop only ever moves in the trade's favour. A move smaller than `MinStepR` is skipped. One modify request
    per move.
- **EA-FR-32. Partial take-profit** (checked every second): at `PartialTpR`, close `PartialFraction` (0.5) of the
  position, the rest runs. Needs at least two minimum lots.
- **EA-FR-34. Time exit** (checked every second): at the signal's expiry the position is closed at market.
- **EA-FR-35.** A stop the customer tightens by hand becomes the stop the EA continues from. A closed trade is
  labelled `tp`, `sl`, `be` (stop at entry), `trail`, `time`, `stale`, `manual`, `group_tp` or `group_sl`.
- **EA-FR-56. Group exits** (`GroupExits`, on; B39). A group is the EA's own open positions on one symbol and
  one side, when there are at least two; positions of an engine that is no longer enabled are left out. The
  group's result is in R: the floating profit and swap of its positions together, over what they risked at their
  first stops together. No reference: the old bot held one position a symbol.
  - **Total take-profit** (`GroupTakeProfitR`; 0 = off), checked every second: at that result every position of
    the group is closed at market, labelled `group_tp`.
  - **Total stop-loss** (`GroupStopLossR`; 0 = off), checked every second: at minus that result every position
    is closed, labelled `group_sl`.
  - **Lock** (`GroupLockAtR`, `GroupLockR`; 0 = off), checked once a minute: from a result of `GroupLockAtR` on,
    the stops are moved to the one price at which the group, stopped out together, still makes `GroupLockR`. As
    the result grows the lock follows it at the same distance. A position's stop is moved only when that is an
    improvement for that position (EA-FR-27), and the stop stays at the broker, so the lock holds through a
    restart or a lost connection. A stop-out at a locked stop is labelled as any moved stop (`be`, `trail`).
  - Every position keeps its own SL and TP. Paper trades follow the same rules.

### 7.7 Watch mode (paper trades)

- **EA-FR-36.** A paper trade is opened at the same price an order would have used, tracked with the same exit
  and management rules on M1 bars (stop first when one bar holds both stop and target), and journaled with
  `kind = paper`. Paper trades never count toward loss limits.

### 7.8 News in the Strategy Tester

- **EA-FR-33.** The MT5 calendar does not work in the tester. There the blackout reads `MQL5/Files/Neke/news.csv`
  (time UTC, currency, importance) when present, else it is off and the report says so.

### 7.9 State and recovery

- **EA-FR-40.** On start the EA rebuilds its view from the terminal: every open position with one of its magic
  numbers is matched with its saved state (initial stop, equity at entry, expiry, engine, flags). A position with
  no saved state is adopted with its current stop as the initial stop and no expiry, and the panel says so.
- **EA-FR-41.** Trades that closed while the EA was not running are read from the deal history and journaled.
- **EA-FR-42.** State is saved on every change and at least every 60 seconds, to a file named by account login,
  written to a temporary file then renamed.
- **EA-FR-43.** Attaching a second instance on the same account is refused.

### 7.10 Panel, notifications, journal

- **EA-FR-44. Panel:** mode buttons; why it is Off, when it is; equity, today's result and drawdown in % against
  the limits, each result with a bar of how much of its limit is used; per engine-symbol: a cell with its
  state, and for the selected one its switch, last decision and its whole reason, today's count (B43); open EA
  trades with R so far; pending approvals with Yes / No and a countdown; warnings (spread paused, news
  unavailable, licence).
- **EA-FR-45. Notifications** (push and terminal alert, each switchable): signal waiting for approval; trade
  opened; trade closed with result in money and R; mode changed and why; limit breached; licence expiring.
- **EA-FR-46. Journal files** (CSV, UTC): `decisions.csv` (every evaluated bar and its reason), `orders.csv`
  (every attempt), `trades.csv` (one row per closed trade: engine, symbol, side, times, prices, initial stop,
  volume, profit, commission, swap, R, MFE and MAE in R, exit label, spread at entry, slippage in points,
  equity at entry, kind).
- **EA-FR-47. Report:** a button writes an HTML summary of a chosen period: trades, win rate, profit factor,
  average R, drawdown, results by engine and pair.

### 7.11 Inputs and presets

- **EA-FR-48.** Inputs are grouped (General, Risk, News, one group per engine) with plain-language names and
  tooltips. A wrong combination (for example an entry end before a range end) stops the EA with a message that
  names the input.
- **EA-FR-49.** Presets ship as `.set` files per broker and account type (first: Exness Standard). A preset
  carries the symbol mapping, spread caps and the engine settings that passed validation.
- **EA-FR-50.** Symbol mapping: `XAUUSD` is resolved to the broker's name (`XAUUSDm`, `GOLD`, ...) from an input
  list, else by searching the terminal's symbols for the base name. A name in the list that the broker does not
  have is searched for in the same way, with a warning (B38).

### 7.12 Licensing and trial

Two channels; the owner chooses one or both (open decision D2).

- **EA-FR-51. MQL5 Market:** the Market's own protection and activation are used; no extra licence code. The
  build for this channel has no `WebRequest` dependency. (Check the Market's current rules before submitting.)
- **EA-FR-52. Direct sale:** the customer enters a licence key. The EA calls the licence server over HTTPS
  (`WebRequest`; the customer allows the URL once) with key, account login, broker server and EA version. The
  answer carries the expiry and a signature the EA verifies. One key binds to a set number of account logins.
  The answer is cached: the EA keeps trading for up to 72 hours without reaching the server.
- **EA-FR-53. Trial:** demo accounts run without a key. On a real account without a valid licence the EA runs in
  Watch only, says why and what to do about it, and keeps asking the server (B38); once the licence is valid it
  returns to the mode the customer chose.
- **EA-FR-54.** An expired or revoked licence never closes or abandons open trades: the EA stops taking new
  entries and keeps managing what is open.
- **Licence server** (direct sale only): `POST /v1/licence/check`; an admin page to issue, extend and revoke
  keys; tables `licences`, `activations`, `checks`. It stores no trading data and no credentials.

### 7.13 Updates

- **EA-FR-55.** The EA shows its version on the panel. Each release has a changelog entry. A new version reads
  the state file of the previous one.

## 8. Non-functional requirements

- **EA-NFR-1 Fail safe.** Section 4, rules 1 and 5. With the terminal closed, positions keep broker-side SL/TP;
  time exits and stop management resume when it reopens, and the guide says so plainly.
- **EA-NFR-2 Performance.** The 1-second loop finishes in under 50 ms with 6 engine-symbol pairs. Engines compute
  only on a new closed bar.
- **EA-NFR-3 No look-ahead.** Section 4, rule 4, enforced by the parity tests.
- **EA-NFR-4 Tester-safe.** Everything except push notifications, the live calendar and the licence call works in
  the Strategy Tester, including the panel being skipped in non-visual runs.
- **EA-NFR-5 Brokers.** 2, 3, 4 and 5-digit symbols; any server time zone; hedging accounts.
- **EA-NFR-6 Logging.** Errors and refusals go to the Experts log with the reason; nothing is silently skipped.
- **EA-NFR-7 Privacy.** The EA sends nothing anywhere except the licence check (EA-FR-52).

## 9. Verification and the validation gate

### 9.1 Parity with the reference

For each engine: export bars from MT5 to CSV; run the reference Python engine on them to get the expected
decision per closed bar (signal or reason, entry, SL, TP, expiry); run the EA in `DecisionDump` mode over the same
bars; compare. **Pass:** identical signal/no-signal on every bar, and prices equal within one point. Indicator
values are compared the same way (ATR, EMA, swings within 1e-6 relative after warm-up).

The risk module is checked against the reference with a table of cases (equity, risk %, stop distance, symbol
spec, expected lots; and the loss-limit arithmetic with deposits and manual trades mixed in). Stop management is
checked against the 80 recorded cases in `tests/fixtures/management_pins.json` of the old project.

### 9.2 Strategy Tester runs

Model "Every tick based on real ticks", the broker's own data, commission and swaps on, spread from the ticks.
A run per engine and preset over the full history, and a walk-forward: optimise on 12 months, test the next 3,
rolling, never touching the last 12 months (the holdout), which is run once.

### 9.3 The gate for a preset to ship switched on

| Check | Bar |
|---|---|
| Walk-forward profit factor, after costs | >= 1.3 |
| Walk-forward trades | >= 100 |
| t-statistic of the average R | >= 1.64 |
| Still profitable with the spread 1.5 times wider | yes |
| Maximum drawdown at 0.5% risk | <= 15% |
| Holdout year | profitable |
| Demo forward test | >= 8 weeks, results inside the backtest's range |

A preset that misses the gate may ship **off**, labelled "experimental", with its numbers shown. Today none of
the engines in Section 1 passes.

### 9.4 Tests kept in the repo

- Python: parity harness, tester-report parser, licence server tests (`pytest`, `ruff`).
- MQL5: script-based unit tests for `Clock`, `Indicators`, `Risk`, `Manage` (run in the terminal, output to a
  file the Python tests read).

## 10. Repository layout

```
neketrader-ea/
  CLAUDE.md
  docs/PRD.md  docs/install-guide.md  docs/changelog.md  docs/risk-disclosure.md
  mql5/
    Experts/Neke/NeketraderEA.mq5
    Include/Neke/*.mqh  Include/Neke/Engines/*.mqh
    Scripts/Neke/Test_*.mq5  Scripts/Neke/ExportBars.mq5
    Presets/Neke/exness-standard.set
  tools/            # Python 3.11: parity/, tester/, reports/
  tests/            # pytest; fixtures/ with recorded bars and expected decisions
  licence-server/   # FastAPI app, Alembic migrations, docker-compose.yml (direct sale only)
  site/             # static website
```

The `mql5/` tree is linked into the terminal's data folder (File -> Open Data Folder) for compiling and testing.

## 11. Workplan

Each phase ends with its checks passing and a short written note of what was verified.

| Phase | Deliverable | Acceptance | Owner steps |
|---|---|---|---|
| 0. Setup | Repo, layout, `CLAUDE.md`, compile script, an EA that attaches and prints its version | Compiles from the command line on the owner's machine | Install MT5; open a demo account; link `mql5/` into the data folder |
| 1. Core | `Types`, `Clock`, `Bars`, `Indicators`, `Symbols`; `ExportBars` script; parity harness skeleton | Clock tests across both daylight-saving changes; indicators match the reference | Run `ExportBars` for XAUUSD M1, M5, M15 |
| 2. Engine E1 | `RangeBreakout` with both presets; `DecisionDump` mode | Parity (9.1) on at least 12 months of bars for both presets | none |
| 3. Risk and entry | `Risk`, `Entry`, `News` (tester CSV) | Risk case table passes; loss-limit arithmetic matches the reference | none |
| 4. Orders and state | `Orders`, `State`, `Journal`; Auto mode in the tester | A full tester run opens and closes trades with SL/TP on every order; restart mid-run recovers | Run the tester visually once and watch |
| 5. Management and paper | `Manage`, `Paper`; Watch mode | The 80 management cases pass; paper results equal tester results on the same period | none |
| 6. Engine E2 | `Zones` with the order-block engine | Parity (9.1) | none |
| 7. Panel and notifications | `Panel`, `Notify`, modes, approvals, switches, report | Every mode change and approval path exercised on a demo chart | Attach to a demo chart; try each mode; approve and reject a signal |
| 8. Validation | Tester automation, walk-forward, the gate table per preset | Section 9.3 table filled in for every preset; results written to `docs/validation.md` | Start the 8-week demo forward test |
| 9. Licence and packaging | `Licence`, licence server (if direct sale), install guide, risk disclosure | Trial, valid, expired and offline paths tested; guide followed start to finish on a clean Windows and a clean Mac | Deploy the licence server; choose the sales channel |
| 10. Beta | 3 to 5 demo users | No crash or unprotected position in 4 weeks; support questions fed back into the guide | Recruit testers |
| 11. Sale | Website, payment, version 1.0 | Legal items in Section 12 done; at least one preset through the gate, or the product is sold as a tool with all presets experimental and labelled so | Decide pricing and launch |

Rough size: phases 0 to 7 are the build (several weeks of focused work); phase 8 runs for at least two months
because of the forward test.

## 12. Selling it: what must be true first

- **Evidence.** At least one preset through the gate, or honest "experimental" labelling everywhere.
- **Legal.** Advice on whether selling a trading robot needs a licence where the owner and the customers are
  (Uganda's Capital Markets Authority first). Terms of sale, a refund policy and a risk disclosure.
- **No performance claims** beyond published, dated test reports with their method.
- **Support.** An install guide that a non-programmer can follow, and a stated response time.
- **MQL5 Market** (if used): the product passes the Market's automatic validation and follows its rules.

## 13. Open decisions

| # | Decision | Recommendation |
|---|---|---|
| D1 | After a terminal restart: resume the last mode, or always start in Off? | Resume. The old bot always starts in Off, but on a customer's machine that silently stops trading after every Windows update. The terminal's Algo Trading button remains the master switch |
| D2 | Sales channel: MQL5 Market, direct sale with a licence server, or both? | Direct sale for the beta (full control, no commission); add the Market later for reach |
| D3 | Pricing model: one-off, subscription, or rent per month? | Subscription, so support and updates are funded |
| D4 | Which brokers get presets at launch? | Exness Standard only; others after their own tester runs |
| D5 | Does version 1 include Telegram alerts? | No; MT5 push covers the phone |
| D6 | The product name | To be chosen before the website |

## 14. Risks

| Risk | Effect | Response |
|---|---|---|
| No engine passes the gate | Nothing to sell honestly | Keep researching in the Python lab and the tester; sell nothing until one does, or sell as an experimental tool |
| The customer's laptop sleeps or MT5 closes | Missed trades; time exits late | Stated in the guide; recommend a VPS or MetaQuotes' built-in hosting for 24-hour running |
| Port differs subtly from the reference | Live results unlike the tests | Parity harness on every engine; indicators implemented by hand |
| Brokers differ (spreads, stops level, server time) | Presets tuned on Exness misbehave elsewhere | Presets per broker; refuse to trade a symbol with no spread cap |
| A compiled EA is cracked or shared | Lost sales | Licence binding to account logins; accept that determined copying cannot be fully stopped |
| Regulation | Fines or a forced stop | Section 12 legal advice before selling |

## 15. Improvements over the Python bot (the "or better" list)

Built in from the start:
- Exits and stop moves happen inside the terminal: no bridge, no dropped link between bot and terminal.
- The broker's own economic calendar replaces an unofficial web feed.
- Validation on real ticks in the Strategy Tester, on the customer's broker.
- Push notifications to the phone with no bot token or server.

Candidates, each of which must pass the gate like any preset:
- Pending stop orders at the breakout level instead of a market order after the close.
- A VWAP trailing exit for intraday momentum (the gold study of 2026-11-17 favoured it over an ATR trail).
- Separate presets for the busiest gold hours (13:00 to 15:00 UTC), where a 5-minute bar travels about 10
  spreads against 2 to 7 elsewhere.

## 16. Build decisions (2026-11-17, version 0.9.0)

Decisions taken while building, written here before or with the code (Section 0, step 6). Each one is either a
reading of a requirement that the text left open, or a deliberate difference from the reference. The owner can
overrule any of them; the code then follows.

| # | Requirement | Decision |
|---|---|---|
| B1 | EA-FR-5 "refuses on start" | Two kinds of refusal. A netting account, a symbol that cannot be found, a wrong input or a second instance: the EA does not start, and says why on the chart and in the Experts log. Trading disabled for the account or terminal, or an invalid licence: the EA starts, but stays out of Approve and Auto (Off, or Watch for the licence, EA-FR-53) and says why on the panel, so the customer can fix it without attaching the EA again |
| B2 | EA-FR-7, D1 | Resume is built as recommended. A switch to Off made by the EA itself (a loss limit, a refused account check) is remembered: after a restart the EA is still Off (EA-FR-8: only the customer switches it back) |
| B3 | EA-FR-19 order of the checks | The order of EA-FR-19 is built as written (trades per pair per day before "the signal's time window has not ended"). The reference checks the window first. Only the reason shown differs, and only when both would refuse |
| B4 | EA-FR-26 | The volatility ratio uses the engine's own ATR period, as the text says ("the engine's ATR"). The reference always uses ATR(14); every preset uses 14, so nothing differs today |
| B5 | EA-FR-15, EA-FR-36 | A paper trade passes the same `Entry::Decide` as a real one, size included. Its open-trade caps and daily count read the paper trades; the loss limits always read the real trades. (The reference's Watch mode used lenient guards and no size.) |
| B6 | Principle 1 | Added: if a position of the EA is found without a stop or a target at the broker, the EA puts them back at once; when it cannot, it alerts and switches itself Off |
| B7 | EA-FR-29 | Added: before any retry of an order, the EA looks for a position that already carries the signal's id and does not send again when it finds one. An order whose result is unknown is remembered for ten minutes, so the position, if it turns up, is taken over with its full data (time exit included) instead of being adopted bare |
| B8 | EA-FR-46 | Journals are per account: `MQL5/Files/Neke/<login>/`. In the Strategy Tester they go to the terminals' common Files folder, `Neke/tester/`, where the tools can read them after a run |
| B9 | EA-FR-33 | In the tester, `Neke/news.csv` is looked for in `MQL5/Files` and then in the common Files folder (the tester's agents see only the second) |
| B10 | 6.3 module table | Five files beyond the table: `Context.mqh` (run-time state in one place), `Trader.mqh` (the body of the main loop, so tests can include it), `Dump.mqh` (DecisionDump and bar export), `EngineInputs.mqh` (engine inputs shared by the EA and the DecisionDump script), `LicenceKey.mqh` (the server's public key). `Engines/TrendPullback.mqh` is not built: E4 is for a later version |
| B11 | 9.1 DecisionDump | The quote of a dumped decision is the bar's own: bid = close, ask = close + the bar's spread, as the reference's backtester does. DecisionDump is an EA input and also a script, and can read recorded bars from a CSV file, so parity can be checked on any terminal |
| B12 | 9.3 "spread 1.5 times wider" | Computed from the trades journal: every trade pays half of its entry spread again, in R of its own stop. The Strategy Tester cannot widen recorded ticks. The gate table says that this row is computed |
| B13 | Section 10, "linked into the data folder" | The `mql5/` tree is copied into the data folder by `scripts/install_to_mt5.sh` (an owner step), not linked: MetaTrader then never writes into the repository. Compiling does not need the data folder at all (`scripts/compile.sh` builds in `build/MQL5/`) |
| B14 | EA-FR-55 | `#property version` is left out until release 1.00: the compiler accepts only versions from 1.00 up. The panel shows `NK_VERSION` |
| B15 | EA-FR-52 | The answer's signature is RSA-2048 with SHA-256, verified in plain MQL5 (no DLL). The repository holds a placeholder for the public key: a build without the real key treats every real account as unlicensed (Watch only). `docs/licence-protocol.md` is the wire format |
| B16 | EA-FR-12 | A live decision reads `2 days + 10 x the longest period` of bars for E1 and `300 + 10 x the longest period` for E2 (the reference: 3 x and 5 x) |
| B17 | EA-FR-29 | "Timeouts are retried" and "an unknown result is never retried" cannot both hold for a timeout that comes back after the order left the terminal: the order may have been executed. Built: a refusal of the order check is retried (nothing was sent); after a send, `TIMEOUT` and `CONNECTION` are unknown results and are not retried. Requotes, price changes and off quotes are retried as written |
| B18 | Principle 4, EA-FR-11 | A bar counts as closed when the time of the terminal's last quote has passed its end, not when the computer's clock has: a computer whose clock is fast would otherwise decide on a bar that is still forming. In a market with no quotes at all a bar is therefore evaluated at the next quote |
| B19 | Principle 7, EA-FR-7, EA-FR-9 | Resume is for a terminal restart. When the EA is removed from its chart (or the chart is closed, or a template replaces it) the saved mode becomes Off: attaching it again starts in Off, and Auto again needs its two clicks. A change of inputs or of the chart's timeframe keeps the mode |
| B20 | EA-FR-9, EA-FR-44 | The panel's X does not remove the EA (the standard dialog would, without asking). The panel is folded with its own button; the EA is removed from the chart's Expert List |
| B21 | EA-FR-41 | A trade whose position is gone is journaled only from its deals. While the closing deal is not in the account history the trade stays in the book as open (it blocks a new trade on its symbol), and after five minutes the EA says so once. It is never written off with a zero result: that loss would be missing from the loss limits |
| B22 | EA-FR-10 | Every engine-symbol pair has its row and its switch on the panel. At most 18 pairs (8 until B29 added the forex pairs, 16 until B36), shown in two columns when there are more than 6 |
| B23 | 6.1 OnInit | When MetaTrader starts the EA before it has reached the trade server, the EA waits (the chart says so) and does its start-up checks once connected. While the connection is lost the main loop decides nothing and writes nothing off |
| B24 | EA-FR-40 | An open trade whose engine is no longer enabled (or whose symbol mapping changed) is still looked after: stop, target, time exit and the customer's Close all work from the position's own symbol; break-even, trailing and the stale exit stop, and the panel says so |
| B25 | EA-FR-42 | A state file that exists but cannot be used (damaged, from another account, from a newer version) is renamed and kept, never overwritten; the EA starts clean in Off and the panel says why. The file also names the trade server, so two brokers with the same login number do not share state |
| B26 | EA-FR-23 | When the calendar cannot be read again, the events read before stay in force for up to six days (they reach a week ahead); the panel shows the warning |
| B27 | EA-FR-52 | The licence server's address is compiled into the direct-sale build together with its public key (`tools/licence/gen_mqh.py public.pem --url https://...`). The customer enters only the key; the `LicenceServerUrl` input stays empty unless support gives another address. Presets never carry the licence inputs, so loading a preset cannot wipe a key |
| B28 | 2 (non-goals), 7.2, 7.4 | **Owner decision 2026-11-18.** Crypto: BTCUSD is the only crypto pair the EA trades; any other crypto symbol in a Symbols list refuses the start, and `Entry::Decide` refuses it before any order. As in trading_bot, BTCUSD trades every day (the forex weekend rule does not apply to it) and never enters a trade whose time exit would cross the daily rollover (`RolloverUtc`, 21:00 UTC; `CryptoNoRolloverHold`). Forex: the EA trades what trading_bot traded: EURUSD, GBPUSD and USDJPY next to gold. This replaces the non-goal "no crypto ... in the default presets" for BTCUSD |
| B29 | 7.2 (engines), 6.3 | Each engine-symbol pair runs its own engine instance. For the pairs trading_bot traded, the settings are built in (`PairSettings.mqh`, generated by `tools/pairs.py` from trading_bot's configs and lab results): USDJPY volume profile as trading_bot ran it live; every other pair the settings its lab chose. Gold keeps the PRD presets (the inputs). An input `<engine>_PairSettings` switches a slot to its inputs for every symbol. Two engines are added: **E3 supply/demand** (was "later versions") and **E5 volume profile** (was "not planned"; trading_bot ran it on USDJPY). E4 trend pullback, the quiet range and the band fade are not ported. Every engine and pair ships switched off: trading_bot's lab rated all of them "failed" or "not better than chance" |
| B30 | 9.1 | E1, E2 and E3 are checked against the reference by the Python mirror and in MetaTrader; E5 (volume profile) has no Python mirror and is checked in MetaTrader only (Test_Parity on recorded bars, DecisionDump on the broker's bars). Its profile reproduces NumPy's summation order exactly, so the comparison is to the last bit |
| B31 | 6.2 | In the Strategy Tester the main loop runs when a tick of the chart's symbol arrives and at least every 10 simulated seconds, instead of every simulated second (the tester fires the timer every second whether or not a quote moved, which made long tests 10 times slower). A decision on another symbol's bar can come up to 10 simulated seconds after its close. Live, the loop runs every second as specified |
| B32 | EA-FR-36, 9.1 (Phase 5 acceptance) | "Paper results equal tester results on the same period" is checked on **real ticks**: there the Watch and Auto runs had the same 61 trades, entries and exit labels, stop-outs at -1.016 R (paper) and -1.003 R (tester). On the tester's coarse models ("1 minute OHLC") paper is harsher: a stop seen on a quote is filled at that quote (the reference's rule, `bot/fills.py`), and the next simulated quote can be far past the stop, while the tester fills its own stop at the stop price (-1.117 R against -1.000 R per stop-out over 22 months). A paper trade also leaves the account unchanged, so a Watch run sizes on the starting equity and can refuse a minimum-lot size an Auto run, whose equity grew, accepts. Both follow the reference; no change |
| B33 | EA-FR-49 | Presets ship per broker and account type, and also as a variant of one with other risk settings (owner's choice of 2026-11-19). `exness-low-balance`: Exness Standard for balances from 10 USD; the minimum lot while it risks at most 20% of equity (`MinLotMaxRiskPct`), loss limits 40% a day and 60% drawdown, 5 trades a day for each engine and pair, 2 open per pair and 8 in total, news pause 15 minutes before and after. Every engine stays off, as in every shipped preset (the packager refuses anything else); the install guide states the risk in money terms. Made by `tools/presets.py` (`VARIANTS`) |
| B34 | 7.2, 9.3, principle 8 | **Owner decision 2026-11-21.** An owner-only scalper for the London-New York overlap, engine E6 (7.2), for the owner's own demo account. The owner knows the record (five scalpers lost) and asked for it anyway. It is compiled only into `NeketraderEA_Owner.mq5` (`#define NEKE_OWNER_BUILD`; its inputs live in `EngineInputsOwner.mqh`): the customer EA, its presets and the package never contain it, and the packager refuses an owner build or an `E6_` input. It has no reference in trading_bot; its reference is the research class plus the Python mirror. It failed the gate (walk-forward on gold profit factor 0.90, holdout 0.98) and starts off. Two changes outside the engine, with no effect while E6 is not in the build: `CNkEngine.trades_per_day` (0 = the shared count, as before) and the daily count in `Context.mqh`, where an engine with its own count counts only its own trades and is not counted by the others. Because it was built anyway, the holdout was run once on the chosen setting although it failed the walk-forward (the earlier searches kept it for a passer) |
| B35 | 7.2 E6, EA-FR-10 | **Owner decision 2026-11-21.** E6 trades BTCUSD as well as gold (`Symbols` XAUUSD,BTCUSD), with the same inputs. Because BTCUSD trades every day, E6 enters Monday to Friday only (London clock), as the overlap exists only then; gold's decisions do not change. BTCUSD is tested as gold was (lab grid and walk-forward, the holdout run once on the EA's setting, Strategy Tester, parity on the recorded BTCUSD M5 bars). The owner build allows 18 engine-symbol pairs instead of 16 (`NK_MAX_PAIRS`, only under `NEKE_OWNER_BUILD`): the owner's preset runs 15, and E6 on two symbols makes 17. The panel shows them in two columns of 9 rows. The customer EA keeps 16 |
| B36 | 7.2 E6, EA-FR-10, EA-FR-49, principle 8 | **Owner decision 2026-11-22.** No separate owner build: E6 and the 18-pair limit are part of the one EA (`NeketraderEA.mq5`, also the Market build) for everyone. `NeketraderEA_Owner.mq5` and the `NEKE_OWNER_BUILD` switch are removed; E6's inputs sit in `EngineInputs.mqh` with the other engines'. E6 starts off, as every engine does, and the shipped presets carry it off (no preset ships an engine on unless it passed 9.3; E6 failed it on gold and BTCUSD). The customer documents describe it as experimental. This replaces B34's "never ships" |
| B37 | 7.2 E6 | **Owner decision 2026-11-22.** "When I enable it, scalping works throughout; we use the results to learn." E6 gains `Hours`: Always (the default: every bar, every day the symbol trades, BTCUSD at weekends included, out after `MaxHoldMinutes`) or Overlap (the window of B34 and B35). The rule itself is unchanged. Always was measured in the lab before the build (`docs/strategy-search.md`, fourth search); it fails the gate like the rest of E6 |
| B38 | EA-FR-8, EA-FR-50, EA-FR-52, EA-FR-53 | **Version 0.10.0, built.** A customer's licensed real account took no trades. Five changes, none to a trading rule. (1) A switch to Watch that the EA makes for the licence is no longer the customer's choice: the mode the customer chose is kept, and comes back by itself when the licence is valid again. A loss limit and a refused account check stay as EA-FR-8 says. (2) A licence check that did not reach the server is tried a second time at once, then again after 30 s, 60 s, 120 s and so on up to 600 s (was 600 s flat). A refusal by the server (`login_limit`, `unknown_key`, `revoked`, `expired`) is asked again after 10 minutes (was 12 hours), so a correction on the admin page reaches the customer without attaching the EA again. (3) The key is cleaned before it is sent: upper case, any Unicode dash becomes `-`, every other character outside `A-Z`, `0-9` and `-` is dropped; the server's name is escaped in the request. (4) A name in `SymbolMap` that the broker does not have no longer refuses the start: the EA searches for the base name as it does without a mapping, and says so. A preset written for Exness Standard (`XAUUSDm`) then starts on an account whose symbols carry another suffix. (5) The panel and the Experts log say why no trade is being taken, in one line, and the report carries a diagnostics section the customer can send to the seller |
| B39 | Principle 7, 7.6, EA-FR-27, EA-FR-35, EA-FR-56 | **Owner decision 2026-11-23, built 2026-11-27 (0.10.0).** Group exits (EA-FR-56): a total take-profit, a total stop-loss and a profit lock that moves up, over the EA's open positions on one symbol and one side when there are at least two. **On by default for every customer**: the owner overrules principle 7 ("all optional exits off") and section 7.6 for this exit, knowing the record: the replay of 2026-11-20 (`docs/basket-check.md`, 67 fixed rules) did not improve the results. One change from the decision as first written: the group's result is measured in **R** (what its positions have made together, over what they risked at their first stops), not in % of equity. A threshold in % would fire on ordinary noise on an account that trades the minimum lot at several % a trade; R is the same at every size. The lock is sent as broker-side stops and never loosens a position's stop; the total TP and SL close through the EA with the labels `group_tp` and `group_sl`; every position keeps its own SL and TP. The values of the defaults were chosen in the Strategy Tester; the numbers are in `docs/basket-check.md`, whichever way they fell |
| B40 | EA-FR-19, EA-FR-21, section 2 | **Owner decision 2026-11-23, built 2026-11-27 (0.10.0).** Up to 6 positions on one symbol: `MaxOpenTradesTotal` 6 (was 4), `MaxOpenTradesPerSymbol` 6 (was 1), `MaxTradesPerSymbolPerDay` 6 (was 1). Two guards come with it. The non-goal "no averaging down" stays: a new position on a symbol and side is refused while the EA's open positions on that symbol and side are in loss together (always on; not an input). `MaxOpenRiskPct` defaults to 2.0 (was off), the daily loss limit, so the open stops together cannot lose more than a day may. Every position is still one signal through `Entry::Decide`, sized by `Risk.mqh`, with its own SL and TP. The record the owner decided against: on the holdout year the second and later trades of a day lost (`docs/selected-check.md`). The low-balance preset keeps its own counts (2 open a pair, 8 in all, 5 a day for each engine) and no open-risk cap: its minimum lot may risk up to 20% on one trade, which a 2% cap would refuse every time. The Strategy Tester tools pin the counts and exits their recorded runs used (`tools/tester/e2e.py` `BEFORE_B40`), so those checks keep meaning what their documents say |
| B41 | 7.2 E6, 9.3 | **Owner decision 2026-11-23, after B40.** A sixth search for a better scalper rule. E6 changes only if the walk-forward numbers of 9.3 improve on the rule as shipped (gold: profit factor 0.90, -27.9R, 687 trades) and stay positive with the spread 1.5 times wider, on at least 100 trades. The list of variants is fixed here before any run: session windows chosen on the training folds; agreement with the H1 trend; the volatility band of E1 and E2; RR 1, 1.5 and 2; break-even and ATR trailing through the rules of 7.6; the stop buffer and the minimum stop; gold alone against gold and BTCUSD; BTCUSD without weekends. Added 2026-11-27, before any run: a 120-minute hold next to 60 for the targets above 1R (in 2023 only 2% of the rule's trades reached 1.5R within an hour, so those targets could not be judged at 60 minutes). The exact grid of 216 settings a symbol is in `docs/strategy-search.md` (sixth search). The holdout year is run once, on one final candidate. The number of variants tried is reported with the result. No figure is promised: the search may end with "no better rule", and E6 then stays as it is. E6 stays off by default unless it passes the whole gate. **Result (2026-11-27, `docs/strategy-search.md`, sixth search): the bar is not met and E6 is not changed.** 432 backtests; out of sample gold profit factor 0.95 (-8.1R, 401 trades), BTCUSD 1.02 (+9.2R, 686 trades), both below zero with the spread 1.5 times wider (-15.6R, -20.1R); together +1.1R in 1087 trades (t 0.03). The H1 trend and a busy market take the rule from a clear loser to about break-even, no further. The holdout year was not touched |
| B42 | EA-FR-48, B11 | **Owner decision 2026-11-23, built 2026-11-27 (0.10.0).** Cleanup. Removed: the EA's own DecisionDump mode and its three inputs (`DecisionDump`, `DumpFrom`, `DumpTo`; the script `DecisionDump.mq5` stays and does the same, which replaces "an EA input and also a script" in B11); ten helpers that nothing called (`NkSign`, `NkTfSeconds`, `NkTzName`, `CNkClock::IsFixed` and `IsKnown`, `CNkNews::Count`, `Available` and `NextEvent`, `CNkContext::SpecOf` and `FindTradeBySignal`); the root files `standalone-ea-PRD.md` (the PRD as first handed over; `docs/PRD.md` is the living one) and `settings.dat` (a file MetaTrader wrote, committed by accident). The Strategy Tester inputs stay, in a group named "Strategy Tester only", because customers need them to backtest; shipped presets no longer carry them (`tools/presets.py` `TESTER_ONLY`). **Kept, against the first plan:** `E2_RolloverUtc`, `E3_RolloverUtc` and `E5_RolloverUtc`. They are the reference's own parameter of each engine (`exit.rollover_utc`), each built-in pair setting carries its own, and the DecisionDump script and the hours tool read them: they do not repeat the global `RolloverUtc`, which serves the crypto rule. `CNkLicence::Url` and `Expires` are used now (the report's diagnostics, the licence end-to-end script). All six engines, the mirrors and the Market build stay |
| B43 | EA-FR-44, EA-FR-10, B22 | **Owner decision 2026-11-30 (0.11.0).** A new layout for the panel, chosen by the owner from two drafts. The 18 text rows of B22 become a grid: one row a symbol, one column an engine, one cell a pair. A cell shows the pair's state in a word and a colour (off, idle outside its hours, waiting, blocked, spread, today's count, open). A click on a cell selects the pair: a box beside the grid shows its whole last reason, wrapped and never cut, today's count and its ON / OFF switch. So a pair is switched with two clicks (its cell, then ON / OFF) where B22 took one; every pair still has its switch (EA-FR-10). Equity, today's result and the drawdown are tiles; the two results carry a bar of how much of their limit is used. Approvals and open trades share three rows, approvals first. The state of a cell is read from the pair's switch, spread pause, trades and the first words of its last reason; it is for display only and no decision reads it. Unchanged: the standard dialog and its buttons, the second click for Auto and Close all, B20, the limit of 18 pairs, the four panel inputs. The layout is checked from screenshots a script takes in the lab terminal (`PanelPreview`); clicks are checked by the owner on a chart. The lab terminal now refuses to run a script or a test unless it is logged in to a demo server (`scripts/lab_terminal.sh`): the owner's own MetaTrader is on a real account since 2026-11 |
| B44 | 9.3, principle 8, EA-FR-17 | **Owner decision 2026-11-30.** A seventh search, for trades "predictable" enough to take at a fixed 0.02 lots. Predictable is measured as the gate of 9.3 on the walk-forward, not as a win rate (the scalpers won 46-50% at 1R and lost); the win rate is reported beside it. The candidates are fixed here before any run. **G, a grade over the signals of E1-E5:** the entries, stops and targets stay; a rule on closed bars marks some signals "A". Trades: the Strategy Tester journals of the 14 engine-pairs of `docs/hours-check.md` at their current hours. Conditions, each known at the signal bar's close: the H1 trend agrees; the H4 trend agrees (both as `Indicators.mqh` defines them); the ATR rank over 1920 bars is at least 50, at least 70, or at most 50; the stop in ATR is in the lowest or the highest third of the training window; the spread's share of the stop is at most the training window's median; the previous UTC day moved the signal's way; another engine entered the same side on the symbol in the 4 hours before; the weekday (five conditions). A rule is one condition or two together, chosen on the 12 months before each 3-month test window by the t-statistic of the average R with at least 40 trades, once for all pairs together and once per engine. Bar: the graded trades pass the walk-forward rows of 9.3 and make a higher average R than the rest. **S, sweep and reclaim** (M15, the four pairs and BTCUSD): price trades through the previous UTC day's high or low, or the 00:00-07:00 UTC range, and closes back inside on that bar or within 3 bars, the closing bar moving the trade's way; enter against the sweep on bars closing 07:00-19:00 UTC (the day's levels; out by 20:45) or 07:15-12:00 UTC (the range; out by 16:00), stop 0.1 or 0.3 ATR beyond its extreme (0.5 to 3 ATR from the entry), the spread at most 25% of the stop as in E1U and E6, target 1.5R, 2.5R or the middle of the range when that is at least 1R away: 24 settings a symbol. **W, weekend-gap fade** (M15, gold and the three forex pairs): after a closure of 36 hours or more, a gap of at least 1, 2 or 4 ATR that is still open on a bar closing 22:15-23:45 UTC that day; enter toward the last close before the closure, which is the target; stop 1 or 2 gaps beyond the entry; one trade a gap, the spread at most 25% of the stop; out by 08:00 or 20:00 UTC the next day: 12 settings a symbol. S and W run through `tools/research/lab.py` like the earlier searches. The number of rules and settings tried is reported with the result. **Whatever the result, the best candidate is built** (owner's answer, as B34 for E6): off by default, experimental, in no shipped preset switched on; its holdout year is then run once. With it comes a lot rule, to be written as its own entry before it is built: a signal graded A is sized at `GradeALots` (0.02) when that is more than its normal size and its stop-out costs at most `GradeAMaxRiskPct` (20) of equity, and at its normal size otherwise; computed in `Risk.mqh` and nowhere else. This is a deliberate difference from EA-FR-17 ("never rounded up") and has no reference in trading_bot. The holdout year is not clean for E1-E5 (the six combinations of `docs/selected-check.md` were picked with it); the evidence that counts for G is the demo forward test of 9.3, which the owner runs. **Result (2026-11-30, `docs/strategy-search.md`, seventh search): nothing passes.** S loses on all five symbols (walk-forward profit factor 0.74, -222.7R, 1237 trades). W wins 62% of 65 trades and loses (0.74, -5.8R). G's graded trades meet the walk-forward rows (394 trades, profit factor 1.47, t 3.35, +77.4R at the wider spread, drawdown 5.1%), but only 0.082R a trade above the trades it left out (t 1.04), with a different rule in each of the seven windows; on the holdout year, run once, they made -2.6R in 456 trades (profit factor 0.99). 168 backtests and 106 rules a window. G is the best of the three and is the one built: off, experimental |
| B45 | 7.2 E6, 9.3, EA-FR-18 | **Owner decision 2026-12-01.** An eighth search: a better scalper for **gold only**, that an account of 20 to 50 USD can trade, from the owner's book ("15 Scalping Strategies", Forex Tester; 51 pages of indicator recipes, no results in it). Why the stop matters: at 0.01 lots E6's stop on gold M5 costs 4 to 9.5 USD (2026), 17% to 40% of such an account, so its signals are refused or risk a fifth of it. A stop of 1 to 2 ATR on M1 costs about 2 to 4 USD. The candidates are fixed here before any run. **Eleven of the book's fifteen rules**, each as written, buys and sells mirrored, decided on closed bars: #1 EMA(50) over EMA(100), a touch of EMA(50) in the last 5 bars, Stochastic(5,3,3) crossing up through 20, target 2R; #3 a close outside the Bollinger band(20,2) with RSI(14) under 30 and Stochastic under 20, faded, 2R; #4 a close above the upper band above EMA(200) with Stochastic over 80, followed, 1R; #5 above SMA(200), Stochastic crossing up through 20, 1.5R; #6 an open below the EMA(5) of the lows with RSI(9) under 30, 0.625R; #8 EMA(20) over EMA(50), a close above EMA(20), a Heiken Ashi candle with no lower shadow, the first such bar, 1.2R; #9 a rising Heiken Ashi candle that crosses SMA(144), 1.2R; #10 +DI over -DI, ADX(20) at least 20, RSI(7) crossing up through 70 (sells: down through 30; the book's text repeats 70), 1.5R; #11 the MACD(13,26,9) histogram above zero and turning up, Stochastic under 20 within 3 bars, 1.5R; #12 the MACD(36,75,30) histogram above zero and the MACD(12,26,9) histogram crossing up through zero, 1.67R; #14 a touch of the lower band and a close back inside with RSI(9) under 30, 0.5R. The targets are the book's own take-profit over its stop. Not tested: #2 (support and resistance drawn by hand), #7 (Ichimoku with a slope judged by eye), #13 (an indicator the book does not define), #15 (30-minute bars, not a scalp). **Deliberate differences from the book:** its stops are fixed pips for forex pairs; here the stop is 1 or 2 ATR(14) of the bar's timeframe from the close, the same for every rule; rule #3's exit at the middle band is left out (its 2R target and the time exit stand). Each rule: M1 and M5, stop 1 or 2 ATR, every hour or 07:00-20:00 UTC, so 8 settings; out after 30 minutes on M1 and 60 on M5; at most 4 trades a day; the spread at most 25% of the stop; no entry in the rollover. Beside them, **E6's own pullback rule on M1** (out after 20 or 60 minutes). Through `tools/research/lab.py` as every search: walk-forward on 2023-01 to 2025-10, costs as before. Bar, as B41: E6 changes only for a rule whose walk-forward beats E6 as shipped at every hour (gold: profit factor 0.75, -200.4R, 1874 trades) and is above zero with the spread 1.5 times wider on at least 100 trades; switched on in a preset only through the whole gate of 9.3. Reported beside it for each candidate: what its stop costs at 0.01 lots on the newest three months of bars, as a share of a 25 and a 50 USD account. The holdout year is run once, on one final candidate. The owner also asks that scalping be gold only: `E6_Symbols` in the owner's own preset, set when a rule that such a balance can trade is in the EA (with today's rule and balance, gold alone would mean no scalp trade at all). The shipped default (gold and BTCUSD, B35) stays until the owner says otherwise. **Added the same day, while the gold runs were still computing and before any result was read: the owner asks for the same rules on BTCUSD too.** So the eighth search covers E6's two symbols, each judged on its own (BTCUSD's baseline: E6 as shipped at every hour, profit factor 0.62, -404.6R, 2448 trades), with the same 8 settings a rule; BTCUSD trades at weekends and, as in every search, is never held across the 21:00 UTC rollover. Scalping stays on gold and BTCUSD, as shipped; the gold-only preset change above is dropped |

---

## Appendix A. Where each rule lives in the reference project

Paths are in the old repo (`trading_bot/`).

| Topic | File |
|---|---|
| Range breakout engine | `bot/strategies/session_breakout.py`, `bot/strategies/scalp_breakout.py` |
| Order block and supply/demand | `bot/strategies/zones.py` |
| Trend pullback | `bot/strategies/trend_pullback.py` |
| Indicators and helpers | `bot/indicators.py`, `bot/strategies/structure.py` |
| Parameter models and defaults | `bot/config.py` (`SessionBreakoutParams`, `ScalpBreakoutParams`, `ZoneParams`, `TrendPullbackParams`, `TradeExit`, `Management`, `RiskConfig`) |
| Sizing, guards, loss limits | `bot/risk.py` (`size_position`, `check_entry`, `entry_guards`, `bot_result`, `entry_drift`) |
| The entry decision | `bot/engine.py` (`Engine._entry`) |
| Orders and retries | `bot/orders.py`, `bot/retcodes.py` |
| Exits and stop management | `bot/fills.py` (`TradeManager`, `managed_sl`, `resolve_bar_exit`) |
| Paper trades | `bot/paper.py` |
| Risk defaults | `config/risk.yaml` |
| Lab verdicts and chosen settings | `config/lab/main.json`, `config/lab/scalp_gold.json`, `docs/research-report*.md` |
| Recorded management cases | `tests/fixtures/management_pins.json` |
| Market study behind the gold presets | `docs/gold-intraday-study.md` |

## Appendix B. Glossary

- **EA (Expert Advisor):** a program that runs inside MetaTrader and can place trades.
- **R:** a trade's result divided by the amount risked on it. +2R means it made twice what it risked.
- **ATR:** average true range, a measure of how far price moves per bar.
- **Walk-forward:** choose settings on one period, test them on the next, and repeat, so results are out of sample.
- **Holdout:** the last year of data, looked at once at the end.
- **Magic number:** an id the EA stamps on its orders so it can tell its own trades from others.
- **Hedging account:** an MT5 account type that allows several positions per symbol. Exness MT5 accounts are
  hedging accounts.

## Appendix C. `CLAUDE.md` for the new project

```markdown
# Rules for Claude Code in this repo

Spec and workplan: `docs/PRD.md` (EA-FR-x / EA-NFR-x ids). Reference implementation: the old Python bot,
added as a second directory; Appendix A of the PRD maps rules to files.

## Safety (non-negotiable)
- Claude never attaches the EA to a chart, switches a mode, or runs anything that places, modifies or closes an
  order on a broker account, demo or real. The owner does that. Strategy Tester runs and scripts that only read
  bars are fine.
- Every order carries SL and TP. Size comes only from `Risk.mqh`.
- Every entry goes through `Entry::Decide`. Do not add a second copy of that decision.
- The EA touches only positions with its own magic numbers.
- Loss limits count only the EA's own trades, each in % of the equity it was sized on.
- First attach starts in Off. Optional exits default to off, except the group exits of PRD 16 B39 (owner's
  decision of 2026-11-23). No preset ships an engine switched on unless it passed the gate in PRD 9.3.
- No DLLs. No network calls except the licence check.
- Never commit licence-server secrets.

## Architecture rules
- Decisions read closed bars only. A change to an engine is not done until its parity test passes.
- Indicators come from `Include/Neke/Indicators.mqh`, not from `iATR` / `iMA`.
- All times go through `Clock.mqh`; rules are written in UTC or on a named local clock.
- A port follows the reference rule for rule. A deliberate difference is written into the PRD first.

## Workflow
- One PRD phase per session; finish with its acceptance checks and say what was verified and what was not.
- Run `pytest` and `ruff check .` before declaring a task done; compile the EA with zero warnings.
- Cite EA-FR numbers in commit messages. Commit only when the owner asks.
```
