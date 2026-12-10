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
- No crypto, stocks or indices in the default presets. (Since B55 the presets name two US indices for the
  experimental engines E7 and E8, which they carry switched off.)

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
  rounded to the nearest 30 minutes (since B56: from the time of a fresh quote, `TimeCurrent() - TimeGMT()`, when
  one has arrived). In the Strategy Tester (where both are equal) the input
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
- **E7 Noise area** (B55; B53 K1B) on USTEC and **E8 Index dip** (B55; B53 K2) on USTEC and US500: published
  rules at their published settings, experimental, off by default. Their rules, their exits and how they are
  checked are in B55.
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
  Capped at the symbol's maximum volume. `RiskPct` is `RiskPerTradePct`, or the symbol's own number when
  `RiskPerTradeBySymbol` names it (B51); there is no fixed-lot input (principle 2).
- **EA-FR-18. Small accounts.** When the size is below the minimum lot the trade is refused, unless
  `MinLotMaxRiskPct` is set and the minimum lot's stop-out costs at most that % of equity. Then the minimum lot is
  traded and the journal and panel say what % is really at risk.
- **EA-FR-19. Checks before every order,** in this order: loss limits (EA-FR-20); `MaxOpenTradesTotal` (6);
  `MaxOpenTradesPerSymbol` (6); no adding to a group in loss (the EA's open positions on the same symbol and
  side must not be in loss together: B40); trades per pair per day (EA-FR-21); the signal's time window has not
  ended;
  spread <= the symbol's `MaxSpreadPoints` (no cap set: refused); weekend rule (EA-FR-22); news blackout
  (EA-FR-23); currency exposure cap (EA-FR-25); adaptive risk (EA-FR-26); size; `MaxOpenRiskPct` (2.0; 0 = off);
  with `EntryWithinLossLimits` on (default off), the loss limits once more, with this trade and the open ones
  at their stops (B46).
- **EA-FR-20. Loss limits.** `MaxDailyLossPct` (2.0), `MaxDrawdownPct` (10.0), optional `MaxWeeklyLossPct`.
  They count the EA's own trades only. Each trade's result is a % of the account equity when it opened; the %s
  compound; floating results of open trades are included. Drawdown is measured from the peak of that compounded
  result, optionally since `DrawdownPeakSince`. A breach blocks entries and switches to Off (EA-FR-8).
  `EntryWithinLossLimits` (off) also refuses a trade whose stop-out would pass a limit (EA-FR-19, B46); that
  refusal blocks the signal only. With it on, the drawdown limit also counts as reached when no EA trade is open
  and less than one trade's own risk is left of it (B50; with `RiskPerTradeBySymbol`, the smallest risk % of the
  symbols that are traded: B51).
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
`MinLotMaxRiskPct off`, `RiskPerTradeBySymbol` empty (the counts were 4, 1 and 1 and the open-risk cap off until
B40).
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
  unavailable, licence; trading not allowed by the terminal, the EA's own box, the account or the broker, with
  what to do, in every mode: B46). Since B54: each pair's own result, a warning when a trade risks more than
  was set, each pair's tested record and verdict, and a forward-test tracker.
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

A rule proposed after 2026-12-09 meets a stricter bar before these rows are looked at (B53): by then 1,184
settings had been tried, and a t of 1.64 is what the best of that many reaches by luck. It needs a t of 3 on all
the data it is tested on, a result above zero on the data from after its publication, and both with the
spread 1.5 times wider and with overnight financing charged.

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
| B46 | EA-FR-5, EA-FR-19, EA-FR-20, EA-FR-44, B33 | **Owner decision 2026-12-02 (0.12.0).** Two changes after two days on a real account of under 50 USD. **(1) The panel says when the EA may not trade, and what to do.** MetaTrader unticks an EA's "Allow Algo Trading" box when the account is changed (its option "Disable algorithmic trading when the account has been changed"); a customer who then switches the toolbar button back on sees Auto refused, and the panel cut the reason after "(its ...". Now: while the terminal, the EA's own box, the account or the broker does not allow the EA to trade, the red line says so in every mode (Off and Watch too) with the one fix for that cause, in a line that fits the panel (63 characters); the status line no longer says "Click Auto twice"; a click on Approve or Auto is answered with the same fix. Any other refusal longer than a line is wrapped over the two lines under the trades when the red line is free. The log's "What to do" is the one for the cause. No rule changes: the four causes and their order are `Entry::TradingRefused`'s. **(2) `EntryWithinLossLimits` (default off): a loss limit is also checked before a trade.** EA-FR-20's limits are read after a loss, so a trade whose stop-out goes far past the limit is still opened: on 2026-12-01 the low-balance preset (40% a day) opened a trade risking 17% with the day at -36%, and the day ended near -53%. With the input on, the last check of EA-FR-19 refuses a trade when the result so far, with every open EA trade at its stop and this trade at its stop, would pass `MaxDailyLossPct`, `MaxWeeklyLossPct` (when set) or `MaxDrawdownPct`. "The result so far" is the limit's own figure without the open trades' floating result, which their stops replace (in Watch the paper trades' risk is added to the real result as it stands). A trade that would land exactly on a limit is allowed. A refusal blocks that signal only; it does not switch the EA off. Deliberate difference from the reference, which has no such check; off by default, so the reference cases are untouched. **The shipped low-balance preset** (B33) changes with it, by the owner's decisions of 2026-12-01 and 2026-12-02: the smallest lot while it risks at most 10% (was 20%), 20% a day (was 40%), `EntryWithinLossLimits` on; drawdown limit 60% as before. `docs/low-balance-check.md` gets the new variant; the earlier checks (hours, selected, scalper, basket) keep the values they were run with. Not built, after that day's research on other EAs: a pause after losing trades, a daily profit target, an equity-curve filter (they remove trades, with no evidence of an edge) |
| B47 | 9.3, 7.2, principle 8 | **Owner decision 2026-12-02** ("make research on existing EAs to find improvements"). A ninth search: two candidates taken from that research, fixed here before any run. What was read: a study of the 70 most popular EAs of the MQL5 Market (two thirds trade gold; the list ranks sales, not results), the opening-range breakout paper and a replication of it on index CFDs (gross +0.05R to +0.13R a trade, net zero after spread), the papers on trend following in futures and cryptocurrencies, on gold's overnight drift and on BTCUSD's time of day. **T, trend on daily bars** (the rule with the longest published record; Donchian was run here on H1 and H4 only, first search). On the broker's daily bars (00:00 to 24:00 UTC; the short Sunday bar of forex and gold is a bar): a close above the highest high of the N bars before it is bought, a close below their lowest low is sold, the first such close only; a signal on the last bar before a weekend is taken at the close of the first bar after it. Stop k ATR(14) of the daily bars from the entry, trailed k ATR behind the price and never loosened (the lab's management, the EA's `TrailAtrMult`); a target of 10R so that the order has one; out after 90 days at the latest; one position a symbol. N 20 or 55, k 2 or 3: 4 settings, on XAUUSD, BTCUSD, EURUSD, GBPUSD and USDJPY. Swaps are counted. Deliberate differences from the searches before it: BTCUSD is held over the 21:00 UTC rollover and pays its swap (the EA's `CryptoNoRolloverHold` would close it; building T would need that changed for this engine, a decision for then); the lab sizes at 0.5% of 1,000,000 instead of 10,000, so that no trade falls below the smallest lot (R is what is measured); and the setting is chosen for the five symbols together, because one symbol has too few trades in 12 months for the lab's own choice: in each 3-month window, the setting with the most R over the 12 months before, all symbols pooled. **A, an "in play" filter on E1L and E1U** (the paper finds the breakout's edge on instruments with unusual volume at the open). The engines' own signals, from the Strategy Tester journals of `docs/hours-check.md` at their current hours; for each, the tick volume of the 60 minutes before its bar closed, divided by the median of the same 60 UTC minutes on the 14 days before that have them (the lab's recorded M1 bars). A signal is kept at a ratio of at least 1.0, 1.25 or 1.5; in each 3-month window, the threshold with the highest t over the 12 months before, among those that keep at least 40 trades there. **Bar:** T passes the walk-forward rows of 9.3 (100 trades, profit factor 1.3, t 1.64, above zero at 1.5x spread, drawdown 15%); A's kept trades pass them and make more a trade than the ones it leaves out (as B44). Reported for T: what its stop costs at 0.01 lots, and the smallest account that can trade it at 2% and at 10% risk. The holdout year once, on one final candidate. **Not candidates, and why:** gold's overnight drift and BTCUSD's time of day (the hours study of the second search asked 140 slots on these symbols and found none); a night scalper on quiet crosses (no recorded bars for crosses, and the spread around the rollover is what a Standard account charges most); grids and averaging (a non-goal); a pause after losses, an equity-curve filter, a daily profit target (they remove trades; no evidence of an edge). Nothing from this search goes into the EA without the owner's go, and nothing ships switched on. **Added after the first run of T, in which the three forex pairs took no trade at all:** the lab's daily bar carried the widest spread of its day, which is the rollover's and above the EA's spread cap on forex, so every forex entry was refused. A daily bar now carries the spread of its last recorded minute, the one an entry at its close pays (`lab.closing_spread`); the rule and its settings are unchanged. What had been read before this change: the trade counts, and one setting's total over the whole choosing period on gold (+12.0R) and BTCUSD (-0.6R) |
| B48 | EA-FR-11, 6.2 step 4 | **Found 2026-12-02 in the owner's decision journal, built in 0.12.0.** On the first bar after MetaTrader changed account (real to demo, the EA attached), E1L signalled on three symbols at once from bars that cannot be real: EURUSD and GBPUSD a "breakout buy" while the quote was inside the range, each with a range of "0.0 ATR"; BTCUSD a "breakout sell" while the quote was above the range, with a stop 6,589 USD away, which is 1.5 times an ATR of one fourteenth of BTCUSD's whole price: a bar with a price near zero in it. The terminal reported those series as synchronised and the newest bar was the expected one, so the EA's own check ("bars not ready in the terminal") let them through. The EA was in Off and nothing was traded; in Auto the GBPUSD signal would have been. It is the one such case in the journals of both accounts (33 breakout signals). Now a pair decides nothing while a bar in its window is impossible: a price of zero or below, a high below its low, or a move of more than 20% of its close, inside the bar or from the close before it; nor while the newest bar's close is more than 20% away from the live quote. The largest real move of an M15 bar in the 3.8 recorded years is 8.4% (BTCUSD; forex under 2%), so no real bar is refused, and a history with a hole in it is. The pair's reason says "bars not ready in the terminal" with what was found, and it looks again every second, as for a history that is still loading. A guard on the terminal's data, not a trading rule: the reference reads its bars through its own bridge and has no such check; the Strategy Tester and the parity runs have no such bar, so none of their decisions changes. What the terminal held at that moment is not recorded (the journal keeps the decision, not the bars), but it was not what the server holds: the demo server's own M15 bars for 08:15 UTC, exported in the lab the same day, are ordinary (EURUSD closed at 1.08620 and GBPUSD at 1.30218, both inside their ranges; BTCUSD at 60,246, above its range's high, where the EA logged a sell). From the logged ATRs each of the three bars moved at least 31% of its price, so the guard refuses all three |
| B49 | 7.2 E6, 9.3 | **Owner decision 2026-12-02** ("collect 1-2 dollars a trade, close it and start another real fast, making losses also be max 2 or 1 dollar, especially in New York London overlap"). A tenth search: the owner's fixed-dollar scalper, as specified, fixed here before any run. Why it is a new test: every scalper so far had its stop in ATR; on gold that was 4 to 9.5 USD at the smallest lot, and the three stop-outs of that size took most of what the real account lost on 30 November and 1 December. **The rule:** at 0.01 lots, a stop of 1 or 2 USD and a target of 1 or 2 USD, both measured from the entry price (so a stop-out loses that amount and a target makes it; the spread is paid by the price having to travel further to the target). In price: gold 1.00 a dollar, BTCUSD 100, EURUSD 0.0010 (10 pips). The four pairs of stop and target: 1/1, 2/2, 1/2, 2/1. **Entries** (four, each as already defined): E6's pullback and E6's burst (PRD 7.2 E6: the signals E6 takes; only their stop and target are replaced), and the two rules of the book that came nearest to zero on gold in B45, #12 (two MACDs) and #1 (EMA 50/100 with the Stochastic). On M1 and on M5. **Hours:** the London-New York overlap as E6 has it: bars closing after 13:00 and up to 15:45 London on weekdays, every trade out by 16:00 London; and out after 30 minutes on M1, 60 on M5. **"Real fast":** up to 20 trades a day a symbol, one open at a time. No spread-to-stop cap (the owner's rule has none); the EA's cap on the spread itself stays. 32 settings a symbol on XAUUSD, BTCUSD and EURUSD: 96 backtests through `tools/research/lab.py`, walk-forward on 2023-01 to 2025-10, costs as before. **Bar:** above zero out of sample after costs and still above zero with the spread 1.5 times wider, on at least 100 trades; switched on in a preset only through the whole gate of 9.3. Reported for every symbol whatever the result: trades a day, the share won, and the result in USD at 0.01 lots a trade and a month, so that the owner sees what the rule as specified would have made or cost. What a break-even needs is known beforehand and is written here so that it cannot be argued afterwards: with gold's spread of about 0.24 USD at 0.01 lots, a 1/1 trade must be won 62% of the time and a 2/2 trade 56%; the rules tested so far win 47% to 50% at an even target. The holdout year once, on one final candidate |
| B50 | EA-FR-20, B46 | **Found 2026-12-02 in the low-balance comparison (`docs/low-balance-check.md`), built in 0.12.1.** With `EntryWithinLossLimits` on, the drawdown stops just short of its limit, so the switch to Off of EA-FR-20 never comes: in both tested periods the preset of B46 ended in Auto with 0.39% and 0.32% left of its 60%, and from then on refused every signal (26,692 of them in the two years that followed in the choosing period) without a trade, a message or a change of mode. A day and a week start again by themselves; the drawdown does not, so nothing would ever have changed. **Now, with the input on:** when no real EA trade is open and less than one trade's own risk is left of `MaxDrawdownPct`, the limit counts as reached. "One trade's own risk" is `RiskPerTradePct` after the drawdown steps of EA-FR-26 (without the volatility multiplier, which belongs to a signal); a trade that would land exactly on the limit still fits (B46), so exactly that much left is not yet used up. The EA then does what it does at the limit itself: it switches itself Off with the reason ("drawdown 59.61% of 60%: no trade fits"), refuses Approve and Auto with the same reason, and the owner decides (a later `DrawdownPeakSince`, or a higher limit). While a real EA trade is open nothing is decided: it can still bring the drawdown back. The daily and weekly limits are unchanged: they start again by themselves, and a refusal for them stays a refusal. **What this does not cover:** an account on which the smallest lot forces every trade above `RiskPerTradePct` can have more than that left and still meet no signal that fits; each such signal is refused with its reason, in the pair's cell on the panel and in the journal, and the EA stays in its mode. No reference (the reference has no `EntryWithinLossLimits`); cases hand-worked in `TestRisk.mqh` and `tests/test_risk_limits.py`, with the same numbers; with the input off nothing changes |
| B51 | EA-FR-17, EA-FR-19, EA-FR-20, EA-FR-48, B50, principle 2 | **Owner decision 2026-12-03 (0.13.0).** The owner traded EURUSD by hand at 0.5 and 1 lot on the demo account and asked for "bigger lot sizes" on EURUSD and small ones on gold and BTCUSD. A fixed lot is not built: principle 2 stays, and at that balance one lot of EURUSD loses 60 to 200 USD at the engines' stops (`docs/eurusd-lots.md`). What is built is **a risk % per symbol**: `RiskPerTradeBySymbol` (text, default empty), for example `EURUSD=2,XAUUSD=0.25`, in our symbol names. For a symbol it names, that number takes the place of `RiskPerTradePct` in EA-FR-17; a symbol it does not name keeps `RiskPerTradePct`. Everything after it is as before and reads the result: the drawdown steps and the volatility multiplier (EA-FR-26), the lot step (never rounded up), the smallest-lot rule (EA-FR-18), `MaxOpenRiskPct`, `EntryWithinLossLimits` and the three loss limits. So a larger number makes a larger lot only as far as the limits leave room. With `EntryWithinLossLimits` off, a trade is checked against a limit only after it has lost, as it is for `RiskPerTradePct`; and a limit is counted at the stop price, so a stop filled worse than its price loses more than was counted. A number below `RiskPerTradePct` makes a symbol smaller only where its size is above the smallest lot: on a small account the smallest-lot rule still trades 0.01 lots. **Checked at start (EA-FR-48), each with its own message:** an item that is not `NAME=number`, a name given twice, more than 8 names, a number not above 0 or above 100, a number above `MaxDailyLossPct` or `MaxDrawdownPct` or (when set) `MaxWeeklyLossPct` or `MaxOpenRiskPct` (such a trade could never be opened, or would pass a limit with one loss), and a name that no switched-on engine trades (a mistyped name would otherwise leave that symbol at the general number without a word). **B50** reads "one trade's own risk" as the smallest risk % of the symbols that the switched-on engines trade (each its own number, or `RiskPerTradePct`), so the EA switches itself Off when a trade of none of them fits and not before: with EURUSD the only traded symbol and `EURUSD=2`, from less than 2% left; with gold beside it at 0.5%, from less than 0.5% left, the EURUSD signals being refused with their reason until then. (The first build of 0.13.0 took the smallest of `RiskPerTradePct` and every listed number, traded or not; the first run of B52's study, EURUSD alone at `EURUSD=2`, then stood in Auto at 58% drawdown and refused 194 signals, the fault B50 was built against. Corrected the same day, before anything was packaged.) A pair switched off on the panel still counts as traded. Computed in `Risk.mqh` and nowhere else (`NkBaseRiskPct`, `NkSmallestRiskPct`, `NkRiskTradedSymbols`, told once at start); `Entry::Decide` is unchanged. A deliberate difference from the reference, which has one risk % for every symbol: no reference cases; hand-worked ones in `TestRisk.mqh` and `tests/test_risk_by_symbol.py`, with the same numbers; with the input empty every recorded case and every tester scenario is unchanged. Shipped presets carry it empty, so loading a preset empties it. The EA's start line in the log also names the account's leverage |
| B52 | 9.3, B51, B46 | **Owner decision 2026-12-03** ("test our strategies with EURUSD pairs and with bigger lot sizes"). Two parts, fixed here before any run. **(1) On paper, from trades already made** (`tools/tester/lots.py`): the EURUSD trades of E1L, E2 and E3 in the hours study's journals (both periods) and of E6's own setting in the research lab (choosing period), at fixed lots of 0.01, 0.05, 0.1, 0.5, 1 and 2 from 100, 1,000 and 10,000 USD, and at 0.5, 2, 5, 10 and 20% a trade. A trade ends the account when its worst open loss reaches the balance; a lot cannot be opened when its margin is above the balance. Reported: what one loss costs, where the account ends or on which trade it is gone, and the smallest balance each lot needs. **(2) In the Strategy Tester** (`tools/tester/eurusd.py`), both periods, from 100 USD on the owner's low-balance preset unless said, at the leverage of the owner's demo account (or the highest the tester takes; the leverage a run really had is read from its log): **S0** EURUSD only with E1L, E2 and E3, as shipped; **S2, S5, S10, S20** the same with `RiskPerTradeBySymbol` EURUSD=2, 5, 10, 20; **Q1, Q2** E6 on EURUSD as built, hours Always and Overlap, from 10,000 USD at 0.5% (in R, as the hours study ran the other engines); **P0** the owner's whole preset as shipped; **P2, P5** with EURUSD=2 and 5; **G5** as P2 with `MinLotMaxRiskPct` 5 (gold and BTCUSD only while the smallest lot risks at most 5%). **Judged** on what the size does to the account: whether it survives, the deepest fall, the worst day, the largest risk on one trade, the day the EA switched itself Off, orders refused for lack of money, positions closed before their stop. **Not judged on profit:** no engine has passed the gate of 9.3 on EURUSD, a larger size multiplies the result it is given, and more profit in one period proves nothing. Nothing is switched on in a preset by this study. **Run 2026-12-03 and 04 at 1:2000 (`docs/eurusd-lots.md`).** On paper: from 100 USD one lot is gone on the first EURUSD trade in both periods; one lot needs about 10,000 USD to come through them and 20,800 USD to do so without falling more than 30%. In the tester, EURUSD alone from 100 USD: the smallest lot ends at 130 and 108 USD; `EURUSD=5` at 52 and 74; `EURUSD=10` and `EURUSD=20` are Off within weeks in both periods, after 11 and 25 and after 4 and 7 trades. In the owner's whole preset EURUSD takes 9 of 177 trades and 1 of 121 as shipped, 8 and 1 with `EURUSD=2`, 6 and none with `EURUSD=5`: its signals do not fit the room gold and BTCUSD leave under the drawdown limit, and the account ends near 50 USD in every variant. E6 on EURUSD: profit factor 0.71 and 0.67 at every hour (2,898 and 1,109 trades), 0.78 and 0.76 in the overlap. No preset changed. Two faults of the tools were found and corrected on the way: the tester ignores a leverage written as a bare number (every earlier run had 1:100; it is written `1:N` now and read back from each run's log), and a run that crosses midnight leaves two log files of which one was kept |
| B53 | 9.3, 7.2, 2 (non-goals), principle 8 | **Owner decision 2026-12-09** ("This EA is not yet profitable, probably built poorly. Research algorithms we can use to make it profitable"). The research and its sources: `docs/profitability-research.md`. It found no rule in the EA with an edge, no published evidence of a profit after retail costs for intraday rules on forex, gold or BTCUSD, and a short list of published rules that do have evidence, on stock indices and Bitcoin. The owner decided that day: (1) to test those rules and build the ones that hold; (2) that the forward test stays on the demo account in the owner's own MetaTrader, about 140 USD; (3) that every engine stays on there as it is, the scalper included; (4) four changes to the panel (B54). **An eleventh search, fixed here before any run.** Every candidate is a published rule at its published settings: no grid, nothing chosen on our data. **The clock:** the New York cash session, 09:30 to 16:00 New York time with US daylight saving (`tools/mirror/clock.py`). A day's open is the open of its 09:30 bar and its close the close of its 15:59 bar; a day with fewer than 300 of its 390 session minutes (a half day, a holiday, a gap in the data) is left out and does not count in an average. **K1A, the last half hour** (Gao, Han, Li, Zhou 2018; Baltussen, Da, Lammers, Martens 2021): at 15:30 the price is compared with the close of the session before; above it buy, below it sell; out at the close. A stop rests 0.5% of the entry price away, and a touch is out at the stop. **K1B, the noise area** (Zarattini, Aziz, Barbon 2024): for each minute t of the session, the day's move is the absolute change of the price from the day's open; sigma(t) is the average of that move at the same minute over the 14 session days before; the upper band is the higher of the day's open and the close before, times (1 + sigma(t)); the lower band the lower of the two, times (1 - sigma(t)). It is looked at only at 10:00, 10:30 and so on to 15:30. With no position: buy when the price is above both the upper band and the VWAP, sell when it is below both the lower band and the VWAP. In a buy: out when the price is no longer above both (the higher of the two is the trailing stop of the paper); in a sell: out when no longer below both; a new position may follow at the same or a later look; out at the close. The VWAP is from the day's open, each bar's (high + low + close) / 3 weighted by its tick volume: a CFD has no traded volume, so this is an approximation of the published rule. A stop rests at the opposite band as it stood at the entry, and a touch is out there. Reported beside it, not judged: the band alone, without the VWAP. **K2, the dip in an uptrend** (Connors and Alvarez 2008), on daily closes: the 2-day RSI (Wilder's smoothing) is under 10 and the close is above its 200-day average: buy at the close; out at the first close above the 5-day average. Judged as published, with no stop; reported beside it with the stop an EA order would carry, 3 times the 20-day average absolute daily change under the entry. **K3, long only above the 200-day average** (Faber 2007), on daily closes: long at a close above the average, flat at a close below it. **K4, the Bitcoin breakout ensemble** (Zarattini, Pagani, Barbon 2025), on daily closes: nine sub-models with N = 5, 10, 20, 30, 60, 90, 150, 250, 360 days; each is long from a close above the highest close of the N days before, with a stop that is the larger of the stop before and the midpoint of the highest and lowest close of the last N days, and is out at a close under its stop; each is sized 25% divided by the 90-day annualised volatility, at most 2; the nine are weighted equally. **Data.** K1: the broker's own M1 bars of US500m and USTECm, every bar the demo server has (`ExportBars`, which now waits for the server's history and writes the symbol's specification); DE30m with its own session (09:00 to 17:30 Frankfurt) as a test of whether it carries over, reported and not judged. K2: public daily closes (FRED: Nasdaq 100 from 1986, Nasdaq Composite from 1971, S&P 500 from 2016) and the broker's index bars for the years they cover. K3: the same public closes, BTCUSDT daily closes (Binance, from 2017), and gold from the broker's H1 bars (the close at 17:00 New York). K4: BTCUSDT daily closes. **Costs.** K1: entry and exit at the bid and the ask of the bar's recorded spread; again with the spread 1.5 and 2 times wider, because what MetaTrader records as a bar's spread is not verified. K2 and K3 on public closes: 0.02% a round trip; on the broker's bars the recorded spread. Holding overnight: at zero (the broker's swap-free terms) and at the broker's own long swap as exported, or 7.5% a year where the export shows none. Bitcoin: 0.10% of each change of position, as the paper has it; financing at zero and at 8% a year. **"After publication"** is from 2018-01-01 for K1A, 2024-05-10 for K1B, 2009-01-01 for K2, 2008-01-01 for K3 and 2025-04-01 for K4. **Verdicts.** K1 and K2 are rules with trades. *Passes*: the t of the average trade is at least 3 on all the data, and the average is above zero after publication, at the spread 1.5 times wider, and with financing charged. *Not refuted*: above zero on all the data and after publication, after costs and at the wider spread, with a t under 3 (the 2.6 years since K1B's publication cannot give a t of 3 at its published Sharpe ratio of 1.3). A rule that is not refuted may be built as an experimental engine, off by default, to collect a record; it may not be switched on in a preset. *Fails*: anything else. K3 and K4 are an asset held with a brake, not an edge: each *holds* when, after costs and with financing charged, it made money after publication and its deepest fall was smaller than that of holding the asset, on all the data and after publication; otherwise it *does not hold*. K4 is a further trial of the family that B47's T tried on daily bars (BTCUSD there: 19 trades, +2.6R) and is counted as one. K2 and K3 are judged for each of the two indices the broker offers, on the public closes of the index itself (the Nasdaq 100 for USTEC, the S&P 500 for US500); the Nasdaq Composite and the broker's own bars are reported beside them. So six results carry a t (K1A, K1B and K2 on two indices each), and K3 (the two indices, Bitcoin, gold) and K4 hold or do not. Reported whatever the verdict: trades a year, the average trade, the deepest fall, and the smallest account that can trade the rule at 1% a trade with the broker's smallest lot. K1 is tested as published, on every session; what the EA's weekend rule (no forex-hours entry after Friday 20:00 UTC, which is before 15:30 New York in winter) would take from it is reported. **Not tested:** diversified trend following on daily bars. It has the longest evidence of all, and on the eight markets this account could hold its Sharpe ratio is about 0.5, which neither this data nor a forward test can tell from luck. K2 and K3 were first replicated on the public closes on 2026-12-09, with these settings, before this row was written (Nasdaq 100: 160 trades, +0.54% a trade); the tool must reproduce that, and nothing was chosen from it. *Correction of 2026-12-09, made when the tool was first run:* this sentence first said "from 2009"; the replication had counted the trades opened from 2008 on, and the tool gives exactly its 160. From 2009-01-01, the date fixed above for "after publication" (the book came out in November 2008), the count is 159 trades, +0.57%: the one trade between, of 2 January 2008, lost 4.7%. The date stands as fixed; no verdict depends on which of the two is used. The non-goal "no indices in the default presets" stays: no preset changes. Research tools read public prices over the network; the EA makes no call but the licence check, as before. **Result (2026-12-09; `docs/strategy-search.md`, eleventh search; `docs/profitability-research.md`).** K1A *fails* on US500 (1,343 trades, -2.91 hundredths of a percent a trade, t -4.76) and on USTEC (-2.65, t -3.70): before any spread it made -0.5 on both. K1B *fails* on US500 (1,214 trades, +0.45, t 0.36; -0.83 at the spread 1.5 times wider; +2.95 before any spread) and is *not refuted* on USTEC (1,150 trades, +3.80, t 2.01; after publication 533 trades, +4.22; +2.67 at 1.5 times the spread; above zero in each full year 2022 to 2026). K2 *passes* on the Nasdaq 100 (331 trades from 1986, +0.55% a trade, t 3.78; after publication 159 trades, +0.55%; +0.44% with the overnight charge; with the stop +0.31%, t 2.27) and is *not refuted* on the S&P 500 (80 trades from 2016, +0.42%, t 2.49). K3 *holds* on the Nasdaq 100, the S&P 500, Bitcoin and gold; on the indices the broker's overnight charge of about 8% a year takes more than half of it (Nasdaq 100 since 2008: 4.0% a year against 14.4% held). K4 *does not hold*: -4.9% after publication with the charge, while Bitcoin fell 43%. DE30 (reported): both K1 rules below zero. The account: at the smallest lot a usual stop is 18 to 37 USD, 13 to 26% of 140 USD; a trade risks 1% on about 1,800 to 3,600 USD. Nothing in the EA changed. K1B on USTEC and K2 on USTEC and US500 may be built as experimental engines on the owner's word, each after its own PRD row (the index symbols and their session clock; holding over nights and weekends; the stop and the target every order carries; room on the panel). **What happened on the way, recorded because the row was fixed before any run.** (1) The first export of US500 wrote every time one hour early: the lab terminal read the server as UTC+1 while it started. The first K1 run on it is void; it was seen in the result itself (every K1A trade of 2021 and 2022 lost exactly the spread). `ExportBars` now takes the server's offset as an input and records the offset it applied, `tools/research/store.py` refuses an export whose offset is not the server's (`SERVER_OFFSET_S`), and the study stops when the bars' daily pause is not at 17:00 New York. (2) The server keeps one-minute bars of the indices from July 2021 only (one bar a day before), so K1 is judged on 1,344 sessions, not on "every bar the server has" since 2018. (3) Made before any result of the kind was looked at, and none a rule or a criterion: K3 and K4 are compared with holding from the first close at which the rule can decide; the overnight charge is the broker's exported long swap (7.6% a year on US500m, 8.0% on USTECm, 4.5% on gold); gold's cost is its recorded spread; an unfinished last day is left out. The report also shows each rule before any spread and the t of the days' sums: reported, not judged. (4) An independent review, by a reviewer not told the results, wrote the five rules again from this row and got identical trades; it found no look-ahead and no error in a cost or a sign, and five small faults in what is reported beside the verdicts (the deepest fall's first day, the Sharpe ratio's days without a trade, 174 bars of 2023 with a recorded spread of zero, the clock check by season, a session without its first bar). They were put right and both tools run again: no verdict changed, and the numbers above are the ones after it. A recorded spread of zero or less is read as missing and the last one above zero stands |
| B54 | EA-FR-44, EA-FR-47, EA-FR-17, EA-FR-48, B43, B53 | **Owner decision 2026-12-09 (0.14.0).** Four changes to the panel, chosen by the owner with B53; no decision changes. **(1) Results per pair.** A button beside Report switches the grid between each pair's state (B43) and its own result: the total R of its closed live trades, in a cell coloured green above zero and red below, "-" with none. The box of the selected pair says the same in a line (trades, total R, money) and its paper trades in R. The trades are the rows of the EA's own ledger for this account, the ones the Report reads, from `ForwardTestSince` when that is set and all of them otherwise; they are totalled by `NkReportRowAdd`, the Report's own arithmetic, so the two cannot disagree. **(2) A warning when a trade risks more than was set.** `NkRiskDecision` (and `NkEntry`, which carries it) gain two outputs and nothing else: the risk % set for the trade (`RiskPerTradePct` or the symbol's own number, after the drawdown steps and the volatility multiplier), and the risk % its size carries, the size times the loss of one lot at the stop over the equity; when the size is under the smallest lot, the smallest lot's (also when `MinLotMaxRiskPct` refuses it). Both are 0 when the check stops before the size. No verdict, volume or reason changes; the mirror returns the same two (`tools/mirror/risk.py` `check_entry_full`). The EA keeps each pair's two numbers from its last signal that reached the size (not saved; a restart forgets them). When the size carries more than twice the set risk, the pair's cell is written in red and the red line names each such symbol once, the worst first: "Risk set 0.5%; smallest lot: XAUUSD 9.1%, BTCUSD 3.4%" (a line too long for the panel is cut, so the worst stay). **(3) Tested or experimental.** A generated `PairRecord.mqh` (`python -m tools.pairrecord mql5`, from the committed table `tests/fixtures/pair_record.json`, which `python -m tools.pairrecord table` writes from the Strategy Tester journals of `docs/hours-check.md`, the research lab's trades of E6 and the eleventh search) holds each pair's tested record: trades, profit factor, total R, the average R and its standard deviation, over the periods tested, and the verdict in the words of its test ("failed the gate", "not refuted", "passes B53"). The box shows it under the live result; a pair with no record says "not tested". The Report's table gains the same column. Every pair of 0.13.0 says "failed the gate" or "not tested". **(4) A forward-test tracker.** A new input, `ForwardTestSince` (YYYY.MM.DD, empty = off; a wrong date stops the start and names the input). A line under the status: "Forward test, week 2 of 8: 14 trades, 5 of 7 pairs in range" (the date itself would not fit the line). A pair is in range when the average R of its live trades since that day lies inside its tested average plus or minus 1.645 times the tested standard deviation over the square root of its trades: the normal form of the 5% to 95% range of `tools.reports.gate.forward_inside_range`, which `tests/test_pair_record.py` checks it against on every recorded pair. Pairs with no record or no trade since that day are not counted. After eight weeks the line counts weeks only. Eight weeks show whether live fills match the tests; they cannot show an edge (B53: a rule with a Sharpe ratio of 1 needs about four years). **Unchanged:** every decision, the order of the panel's lines, the inputs of B43. The panel's pure rules are in `PanelView.mqh` with their cases in the `panel` suite; the pictures come from `PanelPreview`; the tester scenarios must give identical trades. **Built 2026-12-09.** The normal range agrees with the bootstrap of `forward_inside_range` within 12% of the range's width on all 19 recorded pairs at 5 to 40 trades. The first `Test_All` found the red line too long for two symbols (66 characters of 63): it now puts the set risk first and the worst symbol first, and a line that is still too long is cut after the worst. The box's risk line was cut too and was shortened ("risk: set 0.50%, size 18.40% (too high)") |
| B55 | 7.2, 2 (non-goals), EA-FR-10, EA-FR-19, EA-FR-22, EA-FR-56, B39, B53 | **Owner decision 2026-12-09 (0.14.0)**, after B53's result: build the rules that held, as experimental engines. **Two engines, off by default and in no preset switched on.** **E7, the noise area** (B53 K1B), on M1 bars, Symbols `USTEC` by default. **E8, the index dip** (B53 K2), on H1 bars, Symbols `USTEC,US500` by default. Each follows its B53 rule at the published settings, with no input to change them; the reference each is checked against is the research code that judged it (`tools/research/index_intraday.py` `noise_area`, `tools/research/daily_rules.py` `dip_trades`), through a Python mirror (`tools/mirror/engines.py`), as E6 is. **E7 in the EA's words.** The session is 09:30 to 16:00 New York with US daylight saving. A past session counts when its 09:30 bar is there and at least 300 of its 390 minutes are; the 14 counted sessions before today give sigma(t), and the last counted one the close before. Today is traded when its 09:30 bar is there and it is not a US market holiday or early close by the exchange's rules (`NkUsShortSession`, Clock.mqh, with its mirror; the index CFDs trade until 13:00 New York on most holidays). Those are the sessions B53 left out for having fewer than 300 minutes: in the broker's data, 49 from 2021-07 to 2026-12 (8 to 10 a year), every one of them on such a day but a gap in the data on 2021-07-16, and no full session on one (`tests/test_us_calendar.py`). A closure no rule foresees (a national day of mourning) is not in it. *(Correction of 2026-12-09, made before the engine was written: this row first said the EA cannot know a short session in advance and would trade about three a year; the count in the data was 8 to 10, and the exchange's rules name them all.)* The engine decides on the bars that close at 10:00, 10:30, ... 15:30; a missing look bar is a missed look. It replays the day's rule from 10:00 on the closed bars (entries, look exits, stop touches by the bar's low for a buy and its high plus the spread for a sell), and signals only where the rule opens a position: so a second trade is never opened while the rule is in one, and a signal the EA refused leaves the rule in it until the rule's own exit. Entry at the ask for a buy and the bid for a sell; stop at the opposite band at that minute; time exit at 16:00 New York. **E8 in the EA's words.** A day's close is the close of the H1 bar that ends at 16:00 New York, Monday to Friday; a day without that bar (a holiday, an early close) has none. RSI(2) with Wilder's smoothing, the 200- and 5-day averages and the 20-day average absolute change are of those closes. The engine replays the rule over the closes it has (10,000 H1 bars, about 400 days) and signals a buy where the rule opens one. Stop: 3 times the 20-day average absolute change under that close (B53's reported stop, the one the EA can carry; B53 judged the rule without a stop, and with it the result was +0.31% a trade, t 2.27, on the Nasdaq 100). No time exit: held over nights and weekends until its own exit. **Rule exits, new.** An engine may close its own trade on a closed bar of its timeframe: E7 at a look when the price is no longer beyond both the band and the VWAP; E8 at the first close above the 5-day average. The EA asks the engine on each new closed bar it evaluates, before it looks for an entry, for every open trade (real or paper) of that pair, in every mode and with the pair switched off; the trade is closed at the market with the exit label `rule`. An adopted trade (EA-FR-40) has no engine to ask and keeps its stop, target and time exit. The other engines have no rule exit, so nothing changes for them. **The target every order carries.** The published rules have none. Both engines set it at 3 times the stop distance from the entry (about 5.6% of the price for E7 and 8% for E8, at their usual stops); the research tools report how many of the tested trades would have touched it. **Index symbols.** `USTEC` and `US500` are our names; the broker's are found as for every symbol (`USTECm`, `US500m` at Exness). They have no currency legs, so the exposure cap and the news blackout (both read currencies) leave them alone, as in B53's test. The weekend rule (EA-FR-22) is for forex and gold: it does not refuse an entry on a US index CFD (a new `NkSpec.index`, `NkIsIndexBase`), whose week ends at 17:00 New York on Friday. This changes nothing for the reference's cases, which have no index. **Group exits (B39) leave E7 and E8 trades out:** a group could otherwise join an E7 and an E8 trade on USTEC and close them on a total that neither rule knows. **Room.** `NK_MAX_PAIRS` 24 (was 18): the owner's 18 pairs and the three new ones fit; with more than six engines the grid's cells narrow. The shipped presets name the two indices (`USTEC=USTECm,US500=US500m`) and their spread caps (`USTEC=500,US500=160`, about 2.5 times the spread the broker's bars record in the cash session at the engines' decisions: median 192 and 64 points from 2025-06 on, highest 360 and 129), with both engines off. *(Corrected 2026-12-09 after the first tester check: the caps were first 300 and 100, read from the spread over all hours; in the check they paused USTEC entries and refused 26 of the research's trades.)* **Verdicts as shipped:** E7 on USTEC "not refuted"; E8 on USTEC "passes B53" (on the Nasdaq 100, as published, without a stop); E8 on US500 "not refuted". None has passed the gate of 9.3: no forward test. **The forward record.** The demo account of B53 is too small to size these trades (at the smallest lot a usual stop is 13 to 26% of 140 USD, and the low-balance preset's `MinLotMaxRiskPct` of 10 refuses them; B54's warning says so on the panel). So the record that judges them is a Strategy Tester run, once a week, of E7 and E8 alone on the broker's history from 2026-12-10, the first day after the rules were fixed, at 25,000 USD and 0.5% a trade (`python -m tools.tester.indexrecord`; *corrected 2026-12-09, before any forward data: first 10,000 USD, at which the first check refused 7 of 118 signals because USTEC's smallest lot, 0.05, would have risked more than 0.5% at their wide stops*); its trades are compared with the tested range of B54 (4). Before that, the same tool runs them on the last months of B53's data, to show that the EA in MetaTrader takes the research's trades. The other rules of EA-FR-19 apply to them as to every engine, B40's "no adding to a losing group" included: an E7 buy is refused while an E8 buy on the same index is in loss. **Built 2026-12-09.** The mirrors take the research's own trades: E7 every one of B53's 793 entries on USTEC from 2023-02-15 (the same look, the same side) and its 501 exits at the band; E8 43 of 43 (USTEC) and 45 of 45 (US500), entries and exits, stops included (`tests/test_index_engines.py`). E8's closes are the research's on every day but 2021-12-31, when the broker's bars stop at 14:58 New York and the research kept the day; no trade changes. In MetaTrader (`Test_All`, parity) the engines match their mirrors with no difference: E7 on 1,088 looks of USTEC (64 signals) and E8 on 1,343 closes of each index (43 and 45), rule exits included. A target of 3 times the stop distance would have been touched by 2 of E7's 1,150 tested trades and by none of E8's 43 and 45. In the Strategy Tester on B53's last six months (2026-06-01 to 2026-12-08, `python -m tools.tester.indexrecord check`): every trade the EA took is one of the research's (E7 99 of 103, E8 7 of 7 and 10 of 10); the four E7 signals not taken were refused by B40; every E7 trade was out by 16:01; +8.6R in all. That check also found two settings of this row wrong, both corrected above before any forward data: the spread caps and the record's account |
| B56 | EA-FR-1, 6.4, principle 4 | **Found 2026-12-09 in the owner's Experts log, built in 0.15.0.** After the owner restarted MetaTrader with 0.14.0, each of the day's three starts said "server time is UTC+1.0" on the Exness demo, whose server is UTC+0 (every start to 2026-12-04 said UTC+0.0; B53's data shows it). A read-only script in the lab terminal (`ClockCheck`, same Mac, same Wine) found the cause: `TimeTradeServer()`, the terminal's own estimate of the server's time, ran an hour ahead of the server's quote times (`TimeCurrent()` and the last tick both 12:10:13 when UTC was 12:10:13; `TimeTradeServer()` 13:10:13). EA-FR-1 reads the offset from `TimeTradeServer() - TimeGMT()`, so the EA put every bar an hour early and every engine traded an hour off its tested hours, while `NowUtc()` stayed right (the two errors cancel). The lab had read the same +1 hour at a start that morning (B53, item 1). **Built:** the offset is taken from the quotes. A quote's time is the server's own clock: when the newest quote time (`TimeCurrent()`) has moved on since the last call, at most 5 seconds before on the computer's clock, the offset is that quote time minus `TimeGMT()`, rounded to 30 minutes (`NkQuoteFresh`, `NkRoundOffset` in Clock.mqh, with the mirror). Until the first such quote the terminal's estimate stands as before, and the EA makes no entry decision: a bar closes only with a quote, so on an open market this costs a second. Live, `NowUtc()` is `TimeGMT()` and `NowServer()` is that plus the offset: built on `TimeTradeServer()` they would turn an hour wrong once the offset is right (before, the two errors cancelled). When the two readings differ, the Experts log says so, with both numbers, once each time the difference changes; the start line marks an offset not yet confirmed. The Strategy Tester keeps its input (`TesterServerUtcOffsetHours`): nothing changes there. A computer clock that is wrong by more than 15 minutes still gives a wrong offset, as before. New script `ClockCheck` (read-only) prints the terminal's clocks side by side |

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
