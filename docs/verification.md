# Verification record

Version 0.11.0, updated 2026-11-30. What was verified, by what, and what was not. Written for the owner and for
whoever continues the build.

## Since 2026-11-18: tested inside MetaTrader

The owner gave access to the demo account for testing. `scripts/lab_terminal.sh` runs a separate, portable
MetaTrader 5 under `build/lab/` with that saved demo login and algorithmic trading switched off on charts; it ran
the MQL5 tests, DecisionDump and the Strategy Tester. Nothing was attached to a live chart and no order was sent to
the broker (CLAUDE.md): the Strategy Tester trades a simulated account on the broker's own history.

| Check | Result |
|---|---|
| `Test_All` in MetaTrader: clock, indicators, risk, management, licence signature, parity | 22,338 checks, 0 failed (2026-11-21, with the E6 parity of the owner build on gold and BTCUSD; 22,332 before E6) |
| Parity on recorded bars (Test_Parity): 3 gold presets + 15 built-in pair settings, 14.5 months each | 18 of 18 identical to the reference, bar by bar |
| Parity on the broker's own bars (DecisionDump + `tools.parity.compare`), 2025-06 to 2026-11 | 18 of 18 identical |
| Strategy Tester scenarios (`python -m tools.tester.e2e`, out/e2e/summary.md) | 19 of 19 pass, and again on 0.9.1 (2026-11-21) with the same trade counts; see "Strategy Tester" below |
| Licence check over WebRequest inside MetaTrader (`python -m tools.licence.mt5_e2e`) | not run: needs the owner step below |
| The live licence server `https://trader.ikondesoft.com` against the EA's compiled key (`LicenceKey.mqh`) | `/health` ok; a check with an unknown key answered `unknown_key`, and its signature verifies with the key compiled into the EA (EA's verifier mirror); a changed answer is refused |
| More forex hours (`python -m tools.tester.hours`, 2026-11-20; `docs/hours-check.md`) | 11 of 11 built-in pair settings trade the same when typed in as inputs; 41 choosing-period runs and 15 holdout runs, all clean (every order with SL and TP). No block of new hours passed both periods; no window changed |
| Closing the book at a collective profit or loss (`python -m tools.tester.basket`, 2026-11-20; `docs/basket-check.md`) | The owner's low-balance settings from 100 USD in the tester (410 and 749 trades, clean), replayed on M1 bars that match the tester's entries to 0.5-0.7% of the stop; no rule better in both periods; not added to the EA |
| Strategy search for all forex hours (`python -m tools.research.lab`, 2026-11-20; `docs/strategy-search.md`) | 4 families, 160 backtests on 2023-01 to 2025-10, walk-forward out of sample 2024-01 to 2025-10: all four lose (profit factor 0.78-0.87), about zero before costs; holdout untouched |
| Second strategy search (`tools.research.lab` families `us_open_fx`, `us_open_gold`; `tools.research.hours_study`, 2026-11-20) | 22 backtests on 2023-01 to 2025-10: the US-open breakout on the three dollar pairs loses out of sample (profit factor 0.96); gold with no target or one trade a day stays below the bar (1.13, t 1.09); of 140 time-of-day slots none beats its cost in both periods; holdout untouched |
| The low-balance preset against three safer variants (`python -m tools.tester.lowbalance`, 2026-11-20; `docs/low-balance-check.md`) | 8 runs from 100 USD, all clean (every order with SL and TP). On 2023-01 to 2025-10 every variant reached the 60% drawdown limit (as shipped in 16 days, at 3% in 11 to 12 months); no preset changed |
| A scalping mode (`tools.research.lab` family `scalp_quick`, 2026-11-21; `docs/strategy-search.md`, third section) | 8 backtests on gold and BTCUSD, the breakout with a 1R or 1.5R target and a 30- or 60-minute hold: walk-forward profit factor 0.91 on Standard, 0.96 on Raw, 0.97 on Zero; fails on all three; holdout untouched |
| A 10 USD account with sound risk rules (`python -m tools.tester.cent`, 2026-11-21; `docs/small-accounts.md`) | 4 runs of the standard preset from the cent equivalent of 10 USD, all clean: every trade at 0.5% (2.45% at most with gold allowed), stopped by the 10% or 20% drawdown limit. **Not verified on a real cent account** |
| Owner build, engine E6 overlap scalper: the lab (`tools.research.lab` family `overlap_scalp`, 2026-11-21; `docs/strategy-search.md`, fourth search) | 24 backtests (pullback and burst, 8 settings, gold, EURUSD, GBPUSD), priced on Standard, Raw and Zero: all fail. Gold walk-forward profit factor 0.90 (-27.9R, 687 trades); the chosen setting's holdout, run once although it failed, 0.98 (-2.8R, 396 trades) |
| Owner build, E6 on BTCUSD (PRD 16 B35, 2026-11-21): the lab (`--symbol BTCUSD`) | 8 backtests: all fail. Walk-forward profit factor 0.83 (-87.0R, 921 trades) on Standard, 0.91 on Raw, 0.92 on Zero; the EA's setting on the holdout, run once, 0.83 (-33.9R, 399 trades). Gold, EURUSD and GBPUSD results unchanged by the weekday rule |
| Owner build, E6 against its mirror | The research class and the mirror, written apart, take the same trades on 14 months of recorded gold and BTCUSD bars (`tests/test_overlap_scalper.py`). In MetaTrader the MQL5 engine matches the mirror on 86,000 gold bars with 714 signals and on 127,533 BTCUSD bars (weekends included) with 691 signals, 0 differences (`Test_All`, parity) |
| E6 in the Strategy Tester, one EA, both Hours modes (`python -m tools.tester.scalper`, 2026-11-22, `out/scalper/report.md`, `docs/scalper.md`) | 4 runs plus 2, all clean: every order with SL and TP, every trade out within 60 minutes, at most 4 a day a symbol; Overlap also in its window and out by 16:00 London. Overlap on gold identical to before the merge (415 trades, +3.5R). Always: same trades as the lab (BTCUSD 16 of 16 on the same bar); switched off by a loss limit within days (standard preset: the 2% daily limit after 4 days of the holdout) |
| The owner's whole preset and E6 on both symbols, Hours Always (`tools.tester.scalper`, holdout, 100 USD) | clean; the EA started with 17 engine-symbol pairs (the limit is 18); off at the 40% daily loss limit on 2025-10-20 |
| Owner build, E6 next to E1U on gold (`tools.tester.scalper`, holdout, standard preset) | clean; E6 63 trades, E1U 58, both on 40 days; no signal refused because of the other engine's daily count (E6's own count works both ways); 63 E6 and 41 E1U entries refused by the shared one-open-trade cap; off at the 10% drawdown limit on 2026-01-14 |
| The 19 Strategy Tester scenarios on the customer EA rebuilt with the shared changes for E6 (`trades_per_day`, the daily count in `Context.mqh`, `Entry.mqh`) | 19 of 19 pass, with every trade count, order count, stop move, R and money result identical to the run before the change (2026-11-21). Again after B35 (`NK_MAX_PAIRS` behind the owner flag in `Types.mqh`): 19 of 19 pass; every trades.csv identical, every orders.csv identical but for the tester's measured latency |
| The owner's dual-mode spec in the lab (`tools.research.lab` families `spec_normal`, `spec_scalp` and their `_raw` variants, `python -m tools.research.pyramid`, 2026-11-21; `docs/dual-mode-spec.md`) | 64 backtests on 4 symbols: nothing passes. Normal mode out of sample profit factor 1.04-1.09 (about flat), the scalp 0.75-0.87; pyramiding replayed on M1 (matches the lab without layers) amplifies without adding an edge. Nothing built in MQL5; holdout untouched |
| One EA for everyone (PRD 16 B36) | no owner build, no `NEKE_OWNER_BUILD`; E6 compiled into `NeketraderEA.ex5`, off by default; both shipped presets carry `E6_Enable=false` (tests). `Test_All` 22,338 checks, 0 failed, with E6 Always matching its mirror on 7,255 gold and 10,897 BTCUSD signals, 0 differences. The 19 scenarios after the merge: 19 of 19 pass, every trades.csv and orders.csv identical (but for latency) |
| Customer package (`python -m tools.package`, `dist/NeketraderEA-0.9.1.zip`) | built again 2026-11-22 after B36 and B37 (`--no-compile`); checksums verify; the packaged `.ex5` (SHA-256 `ae4f1650...`) is byte for byte the one the 19 Strategy Tester scenarios ran; both presets have every engine off (E6 included) and no licence input |
| The two fixes of 0.9.1 (licence message and 15-second wait; panel built again after a failure) | compile with zero warnings; **not exercised**: the lab cannot make the licence server slow or a panel fail to draw. The owner sees them on a chart |
| **0.10.0, PRD 16 B38: a licensed real account that took no trades** (2026-11-23) | See "0.10.0" below |
| The six combinations that lost in neither period, together, and more trades a day (`python -m tools.tester.selected`, 2026-11-27; `docs/selected-check.md`) | 10 runs, all clean (every order with SL and TP). Standard counts: profit factor 1.19 (+95.6R, 1085 trades) on 2023-01 to 2025-10 and 1.13 (+25.5R, 383 trades) on the holdout; the selection used both periods, so this is not an out-of-sample result. 3 or 5 trades a day for each engine: the second and later trades lost on the holdout (-1.5R, -3.9R) and deepened its fall from 9.5% to 14.3%. On 100 USD, forex only: switched off at the 20% drawdown limit in July 2023 in one period, +30% in the other. No change to the EA or a shipped preset |
| Sixth strategy search: a better scalper rule (`tools.research.lab` family `scalp_six`, 2026-11-27, PRD 16 B41; `docs/strategy-search.md`) | 432 backtests on gold and BTCUSD, 2023-01 to 2025-10; the fourth search's baseline reproduced first (gold 0.90, -27.9R, 687 trades). Walk-forward out of sample: gold profit factor 0.95 (-8.1R), BTCUSD 1.02 (+9.2R), both below zero at 1.5x spread; together +1.1R in 1087 trades. Bar not met: E6 unchanged, nothing built in MQL5, holdout untouched. The two new filters are the EA's own definitions (the H1 trend through the mirror's function; the ATR rank checked equal to the mirror's, `tests/test_research.py`) |

### 0.10.0 (2026-11-23): licence recovery, symbol fallback, "why no trade"

What prompted it: a customer's real account with an approved licence took no trades. The cause on the customer's
terminal is **not known**: no log of it was seen. The owner's own real session of 2026-11-19 (0.9.0, read from
the terminal's Experts log) showed the pattern the code allows: the licence check failed twice (no key, then
MetaTrader code 1001), then succeeded; the EA was in Auto for 9 seconds and in Off for the rest of the evening,
outside every engine's hours. 0.10.0 removes the code-side causes found (PRD 16 B38).

| Check | Result |
|---|---|
| `scripts/compile.sh`: both EA builds and all 9 scripts | 0 errors, 0 warnings |
| `.venv/bin/pytest`, `.venv/bin/ruff check .` | 480 passed, 4 skipped (E5 has no mirror); clean |
| `Test_All` in the lab terminal | 22,363 checks, 0 failed (22,338 before; the 25 new ones are in the licence suite: the key as pasted, the request's escaping, the waits 30 to 600 s, the key shown in part, and the nine cases of `NkLicenceMode`) |
| The 19 Strategy Tester scenarios (`python -m tools.tester.e2e`) | 19 of 19 pass; every `trades.csv` byte for byte the one of 2026-11-22, every `orders.csv` identical but for the measured latency: no trading rule moved |
| Key cleaning and retry waits against their Python mirror (`tools/licence/rsa_ref.py`, `tests/test_licence_rsa.py`) | pass; the mirror's constants are read from `Licence.mqh` |
| The repo rules for the new behaviour (`tests/test_repo_rules.py`): only the licence path keeps the chosen mode; the symbol search runs after a mapped name that does not exist | pass (these read the source text; they do not run it) |
| The relay and the pasted key of `tools/licence/mt5_e2e.py` (`tests/test_licence_e2e_tools.py`) | pass, in Python only |

**Not exercised in a terminal:**

- The licence request itself (`WebRequest`), the second request after an unanswered one, and the 10-minute
  re-check after a refusal: `python -m tools.licence.mt5_e2e` covers them (now with a pasted key and a server
  that leaves the first request unanswered) but needs owner step 1 below, which is still open. The lab terminal's
  `WebRequest` list is empty.
- The return from a licence Watch to the chosen mode, the "not trading: ..." line, the daily "not traded, the mode
  is Off" line, the panel's new texts and the report's Diagnostics section: they run only with the EA on a chart
  (the Strategy Tester needs no licence and writes none of these). The decision behind the return
  (`NkLicenceMode`) is tested in MetaTrader; its wiring in `NeketraderEA.mq5` is not.
- The symbol search after a wrong `SymbolMap`: the lab's broker has the `m` names, so the fallback never ran.
- Anything on a real account, and the live server `https://trader.ikondesoft.com`.

### 0.10.0 (2026-11-27): several positions a symbol, group exits, cleanup (PRD 16 B39, B40, B42)

| Check | Result |
|---|---|
| `scripts/compile.sh`: both EA builds and all 9 scripts | 0 errors, 0 warnings |
| `.venv/bin/pytest`, `.venv/bin/ruff check .` | 497 passed, 4 skipped (E5 has no mirror); clean |
| `Test_All` in the lab terminal | 22,390 checks, 0 failed (22,363 before: 18 new in the management suite for the group arithmetic, 9 in the risk suite for "no adding to a group in loss") |
| The group arithmetic and the entry guard against their Python mirror (`tools/mirror/manage.py`, `tools/mirror/risk.py`, `tests/test_groups.py`) | pass; the same hand-worked cases run in MQL5 with the same numbers. There is no reference for these rules (the old bot held one position a symbol) |
| The 19 earlier Strategy Tester scenarios, with the counts of their recorded runs pinned (`e2e.STANDARD_COUNTS`, group exits off) | 19 of 19 pass, same trade counts as every run before. Seven gold US-open scenarios show slightly other results than on 2026-11-22 (for example +23.89R against +23.99R on 423 trades): **the broker's history changed, not the EA.** The 0.9.1 binary of 2026-11-22, run on 2026-11-27 on the same scenario, gives the same 423 trades as the new build, row for row. The scenarios that do not trade gold on E1U are identical to the record |
| The new scenario `e1u-groups` (gold breakouts, up to 3 open, 6 a day, the exits set tight) | pass: 742 trades, at most 3 open on the symbol; 50 closed by the total take-profit, 145 by the total stop-loss; 310 stop moves by the lock, every one an improvement at the broker; 201 entries refused for adding to a group in loss; every order with SL and TP |
| The default values of the group exits (`python -m tools.tester.groups`, `docs/basket-check.md`) | 10 runs, all clean. No variant beat "no group exits"; the default (total take-profit 3R, no total stop-loss, lock 0.5R from 1.5R) is the one that did least harm (2.1R less on each period). A total stop-loss of 0.6R cost 45R on 2023 to 2025 |
| The repo rules for the new behaviour (`tests/test_repo_rules.py`): the guard is a rule and not an input; group exits close and modify only through `CNkOrders`; a stop is only improved; the reference's defaults stay in `NkRiskDefaults` | pass (these read the source text) |
| Cleanup (B42): ten unused helpers, the EA's DecisionDump mode and its inputs, two root files | compiles with 0 warnings; every check above was run after it |
| The owner's presets (`python -m tools.tester.selected presets`) | three files in `build/presets/`; the small one with gold tested from 100 USD (`docs/selected-check.md`, SG) |

**Seen on a chart, in the owner's own terminal (its Experts log, 2026-11-27, the build of 2026-11-23):** the
licence accepted on the real account at the first request; `not trading: Algo Trading is switched off in the
terminal. What to do: ...`; `not trading: the mode is Off. What to do: click Auto ...`; after Auto, `ready to
trade: mode Auto, waiting for a signal on 3 engine-symbol pair(s)`. These are the first on-chart observations of
B38's log lines.

**Not exercised:**

- Group exits on a live or demo chart: only the Strategy Tester and the paper-trade code path's unit logic. The
  panel's group line was never seen drawn.
- Paper trades in a group (Watch mode with several positions a symbol): the code is there, no tester scenario
  runs it.
- A group exit whose close fails and is asked again (the tester fills every close).
- The lock when the broker refuses a stop as too close (the tester accepts).
- Real ticks: the group runs use "1 minute OHLC".
- Everything listed as not exercised for B38 above, except the three log lines seen on the owner's chart.

### 0.11.0 (2026-11-30): the panel's new layout, the demo-only lab, the seventh search (PRD 16 B43, B44)

| Check | Result |
|---|---|
| `scripts/compile.sh`: both EA builds and all 11 scripts (new: `PanelPreview`, `Test_Panel`) | 0 errors, 0 warnings |
| `.venv/bin/pytest`, `.venv/bin/ruff check .` | 515 passed, 4 skipped (E5 has no mirror); clean |
| `Test_All` in the lab terminal | 22,435 checks, 0 failed (22,390 before: the 45 new ones are the suite `panel`: the state of a cell, the pair the box shows, the wrapping of a reason, the bar of a limit) |
| The panel's layout, on pictures (`scripts/lab_terminal.sh script PanelPreview`, `out/panel-preview/`) | Drawn from three sample views on the lab's screen (192 DPI, the owner's): the owner's panel of 2026-11-30 (18 pairs, nothing open); everything at once (a signal waiting, open trades, a spread pause, a refusal with a 105-character reason, two pairs off, limits 63% and 84% used); three pairs with the EA switched off. Nothing overlaps, no reason is cut, the bars and colours follow the values. Size 1440 x 718 pixels there, against 808 high before |
| The same code on the plain dialog | The preview compiles `Panel.mqh` on `CDialog` (`NK_PANEL_PREVIEW`), because a script cannot create the application dialog. Layout and drawing are the same code; the fold button and every click exist only in the EA and were **not exercised** |
| A panel left on the chart by a killed terminal is removed before a new one is drawn (`NkPanelSweep`; checked by `PanelPreview` on a chart with 2,182 objects) | The 56 objects of a panel left without its EA were found by its caption and deleted; a line and a label that only looked like it, and every other object, stayed; a second pass found nothing. Seen first on the owner's chart, 2026-11-30: 63 objects of a 0.10.0 panel in the chart file with no EA attached; removed from the file by hand with MetaTrader closed. **Not exercised in the EA itself** (it runs in the EA's panel build, on a chart) |
| A fault of the first 0.11.0 build, found on the owner's real account the day it was installed | Six pairs were switched off within minutes of the first start. The decision journal shows them deciding until then, and going quiet in exactly the order the box picks pairs by itself (E1U and E6 on both symbols, then E1L XAUUSD, then E1L USDJPY): each click on the box's switch turned one pair off and the box moved to the next, still reading ON. Fixed: the click pins the box to its pair first (a repo rule holds the order), the button names its action, the mode line counts the pairs that are off. No trade was affected beyond the pairs being off for the time. **The fix was not clicked through by Claude either**: clicks cannot be run from here |
| The lab's demo guard (`scripts/lab_terminal.sh`) | The lab's own config (`Exness-MT5Trial9`) is accepted; a server named `Exness-MT5Real30` is refused with exit code 1 before anything starts; a server listed in `LAB_DEMO_SERVERS` is accepted |
| A tester run is used only when its terminal said "demo account" (`tools/tester/e2e.py`) | Against the lab's logs so far: 660 account lines, all "demo account", accepted. A "real account" line and no line at all are both refused (checked in Python) |
| Strategy Tester scenarios (`python -m tools.tester.e2e`, out/e2e/summary.md) | 20 of 20 pass, every run on the demo login. One (`forex-zones`) stopped early in its first run, while the Python tests were using every core, and passed when run again (121 trades) |
| No trading rule moved: the EA of the last commit (0.10.0) and 0.11.0, run one after the other on the same day | Four scenarios (`e1u-managed`, `e1u-loss-limit`, `e1u-news`, `forex-zones`; 573 trades): every `trades.csv` byte for byte the same; the `orders.csv` differ only in the tester's measured latency (17 of 1,262 rows) |
| The same scenarios against the journals of 2026-11-27 | 9 of 17 `trades.csv` differ, and **not because of the EA**: in the run of 27 November the tester refused every Thursday close with "Market closed" from 19:30 to about 23:01 UTC (40 of `e1u-auto`'s time exits came that late); today it refuses none. The likely cause is the broker's shortened hours for the US holiday of 26 November in the symbol specification that day, which the tester applies to all history. See the known gaps |
| Seventh search, two new families (`tools.research.lab` families `sweep_reclaim`, `gap_fade`; `docs/strategy-search.md`) | 168 backtests on 2023-01 to 2025-10. Walk-forward out of sample: sweep and reclaim profit factor 0.74 (-222.7R, 1237 trades), weekend-gap fade 0.74 (-5.8R, 65 trades, 62% won). Both fail; holdout untouched for them. A look-ahead in the first draft of the previous-day level (a day's own bar count decided its level) was found by the truncation check before any run, and fixed |
| Seventh search, the grade over the engines' signals (`python -m tools.research.grade`, `out/research/grade.md`) | 106 rules a window on the tester journals of 14 engine-pairs. Graded trades out of sample: 394, profit factor 1.47, t 3.35, +77.4R at the wider spread, drawdown 5.1%; 0.082R a trade above the rest (t 1.04). Holdout year, run once: 456 graded trades, profit factor 0.99, -2.6R. **Fails the gate at the holdout row.** Nothing built in MQL5 yet |
| The grade tool's own checks (`tests/test_grade.py`) | A planted edge is found and graded out of sample; eight sets of pure noise give no grade worth having; a rule and its thresholds read only the 12 months before their window; no bar feature reads a later bar |

Not verified in 0.11.0: every click on the new panel (mode buttons, the second click for Auto, a cell, Switch off / on,
Yes / No, Close all, Report, the fold button) and how it looks on a chart shorter than it. These are the owner's
to check on the demo chart (owner step 3 below).

The table "First runs" further down is the owner's own first session; the sections after it describe how the
logic was checked before MetaTrader was available.

### Strategy Tester

`python -m tools.tester.e2e` runs 19 scenarios in the lab terminal's Strategy Tester on the Exness demo server's
own history (XAUUSDm, EURUSDm, GBPUSDm, USDJPYm, BTCUSDm), with the shipped Exness preset plus each scenario's
inputs. The model is "1 minute OHLC" unless the scenario says real ticks; the deposit is 10,000 USD unless it says
100. Each run is audited from the EA's own journals (`orders.csv`, `trades.csv`, `decisions.csv`) and the tester
log:

- every order opened with SL and TP on the correct sides of the price, and every request's result;
- every trade opened inside its own pair's entry window (the reference's rule: breakouts on bars closing in
  (range end, entry end], the zone and volume-profile engines in [session start, session end)), at most one trade
  per pair per day, one open trade per symbol at a time;
- each trade's R and net recomputed from its prices and deals;
- no run-time error in the log; with `DevRestartMinutes` set, the count of simulated restarts and that each one
  rebuilt the same book from the state file and the terminal;
- the scenario's own expectation (below).

| Scenario | What it shows | Trades | Result |
|---|---|---|---|
| e1u-auto | US-open breakout, Auto, 2025-01 to 2026-11, news from the recorded calendar; 4,007 simulated restarts, all matched | 423 | pass |
| e1u-watch | the same in Watch: paper trades only, no order sent | 421 | pass |
| e1l-auto, e2-auto | London-open breakout and order block on gold, 2024-01 to 2026-11 | 61, 83 | pass |
| all-engines | the three gold engines together: one trade per pair per day across engines | 427 | pass |
| e1u-managed | break-even, trailing, partial take-profit and stale exit on: 312 stop moves, 91 partial closes (all at +1.0 R or just above), exits labelled be, trail, stale | 422 | pass |
| e1u-small-refused | 100 USD: the minimum lot would risk ~12%, every entry refused ("below the minimum") | 0 | pass |
| e1u-small-minlot | 100 USD with `MinLotMaxRiskPct` 50 and the loss limits opened up: 0.01 lot every time | 103 | pass |
| e1u-small-limits | 100 USD with the default limits: the first trade's floating loss reached 2.04% within a minute and switched the EA Off for good; that trade stayed protected and later hit its target | 1 | pass |
| e1u-loss-limit | a 0.4% daily limit: reached on day 3 (0.42%), EA Off, the open trade managed to its time exit, nothing after | 3 | pass |
| e1u-approve | Approve with nobody answering: every request expired, no order | 0 | pass |
| e1u-real-ticks, e1u-real-ticks-watch | every real tick, 2026-08 to 2026-11, Auto and Watch; 551 simulated restarts each, all matched | 61, 61 | pass |
| e1u-news | a synthetic USD event at 14:15 UTC every weekday: 36 signals held back, no entry from 13:45 to 14:45 | 27 | pass |
| btc-weekend | BTCUSD with its built-in settings: 32 weekend trades, none held over the 21:00 UTC rollover | 116 | pass |
| forex-london | London-open breakout on EURUSD, GBPUSD, USDJPY with trading_bot's settings for each (USDJPY on UTC) | 102 | pass |
| forex-zones | order block on the three forex pairs, supply/demand on them and gold (GBPUSD order block 12:00-17:00 UTC) | 121 | pass |
| usdjpy-volume-profile | volume profile on USDJPY as trading_bot ran it live | 28 | pass |
| crypto-refused | ETHUSD in a Symbols list: "did not start: ... the EA trades no crypto other than BTCUSD" | 0 | pass |

Across the 19 runs the EA sent 1,978 opening orders, 1,028 closes and 312 stop moves; every one of the 3,318
requests returned DONE and every opening order carried SL and TP. The per-scenario R and money figures are in
`out/e2e/summary.md`. They are what these engines did in a simulation on settings the old bot chose on the same
history, not a forecast: trading_bot's lab rated every engine "failed" or "not better than chance", and none has
passed the gate (`docs/validation.md`).

Paper against the tester (Phase 5 acceptance, PRD 16 B32): on real ticks Watch and Auto had the same 61 trades,
entries and exit labels, with stop-outs at -1.016 R on paper and -1.003 R in the tester. On "1 minute OHLC" paper is
harsher on stops (-1.117 R against -1.000 R), because it fills a crossed stop at the next quote, as the reference
does, and that model's quotes are far apart.

Two faults found in the audit, not the EA, while these ran: it judged the order-block engine by the breakouts'
window rule, and its "partial take-profit sent" check was satisfied by any close. Both fixed; the EA was right in
both cases (its window rule is the reference's, and parity is bar for bar).

What the Strategy Tester cannot show: the panel's clicks (they do nothing in the tester), MetaTrader's live news
calendar, a real broker's fills, requotes and rejections, a lost connection, a real terminal restart (the
simulated restart rebuilds from the same state file and the terminal, but does not restart MetaTrader), and the
licence check against the real server.

## First runs in a real terminal (owner, 2026-11-17, Exness demo)

The owner attached the EA to a demo chart and ran one Strategy Tester test. From the Experts and tester logs:

- It starts: "started: mode Off, 0 engine-symbol pair(s) ... server time is UTC+0.0". First attach is in Off.
- State is saved and read back ("state loaded (written by 0.9.0)"); an EA that was removed and attached again
  starts in Off (B19); the demo account needs no key; the Market build reports its own licence.
- The panel's mode buttons work and every mode change is logged, alerted and journaled.
- In the tester the EA initialises and runs 10.5 months of ticks in 17 seconds without an error.
- Found: on a Retina screen (Wine reports 192 DPI) the panel was drawn at half size, cramped and clipped. Fixed:
  the layout scales with the screen's DPI (input `PanelScalePct` overrides it).

Still not run: any engine (none was enabled in those runs), any order, `Test_All`.

## How the logic was checked

`tools/mirror/` and `tools/licence/rsa_ref.py` repeat the pure MQL5 functions statement for statement in Python.
`pytest` runs that mirror against the reference bot (imported from the old repository), against Python's
`zoneinfo` and against the `cryptography` library. The expected values are recorded in `tests/fixtures/`, and the
same values are compiled into the MQL5 test scripts, which run them on the real MQL5 code once a terminal is
available.

What this proves: the rules, as written down a second time from the MQL5 source, give the reference's answers.
What it does not prove: that the MQL5 text itself has no slip the mirror does not share (a wrong index, a
type conversion, an MQL5 function that behaves differently from its Python counterpart). The MQL5 test scripts
close that gap for the pure code. Nothing closes it yet for orders, positions, files, the timer and the panel.

## Results

| Check | Result |
|---|---|
| `scripts/compile.sh`: both EA builds and all 9 scripts (and the generated `Test_LicenceLive`) | 0 errors, 0 warnings |
| `pytest` (tools, mirror, MQL5 results read back from the lab terminal) | 383 passed, 4 skipped (the 4 volume-profile cases: E5 has no Python mirror and is checked in MetaTrader) |
| `ruff check .` | clean |
| `licence-server/` (the local stand-in): `pytest`, `ruff` | 95 passed; clean |
| `../neketrader-licence` (the Next.js + Firebase licence site): `vitest` with the Firestore and Auth emulators, ESLint, `tsc`, `next build` | 273 passed; clean; clean; builds |

## The independent review of the terminal-facing code

Because that code could not be run, a second reviewer (a separate Claude session that was given the code and the
PRD, not the author's conclusions) read every `.mqh` and the EA for run-time defects, checking MetaTrader's own
standard-library sources where it relied on them. It found real defects; all of these are fixed, and
`tests/test_repo_rules.py` now guards the fixes:

| Severity | Finding | Fix |
|---|---|---|
| Critical | One shared waiting time for failed requests: a failed restore of SL/TP, or a failed stop move, could keep delaying the time exit, leaving a position open and unprotected | A waiting time per purpose; the time exit runs first; a position whose known stop is already crossed is closed at market |
| High | An open trade whose engine was switched off in the inputs was silently unmanaged | Managed from the position's own symbol; the panel says so; the engine's name stays with the trade and its ledger rows |
| High | A trade could be written off with a zero result when its closing deal was slow to appear, hiding a loss from the loss limits | Never written off without its deals; counted as open meanwhile; one alert after five minutes |
| High (suspected) | Start-up before the terminal is connected could misread the account type, treat a real account as demo, or see no positions | The EA waits for the connection before any account-dependent start-up, and decides nothing while disconnected |
| Medium | Removing and re-attaching the EA resumed the last mode, Auto included | A removed EA saves Off |
| Medium | An unreadable state file was overwritten, losing the ledger | Kept aside under another name; the panel says why |
| Medium | The standard dialog's X removed the EA without asking; the panel folded itself on short charts; pairs 9 to 12 had no switch | X is harmless; no auto-fold; every pair has its row (now up to 16, in two columns) |
| Medium | A failed calendar re-read dropped the events already known | Known events stay in force for up to six days |
| Medium (suspected) | "Bar closed" was judged by the computer's clock; a retry after a timeout could double a position; a decision could be made on half-loaded history | Quote clock; timeouts after a send are unknown results; history must be synchronised |
| Low | History looked up by ticket instead of position identifier; inputs not checked for "current" timeframe or a zero EMA period; state file rewritten every simulated minute in the tester; and others | Fixed |

Also found by the author on re-reading: after the first start, changed inputs were ignored (MetaTrader keeps an
EA's globals across an input change). Fixed: every start rebuilds from the inputs and the state file.

Two things the reviewer raised were left for the first sessions in a terminal:
- whether MetaTrader cuts a panel line longer than 63 characters (lines ran to 92). **Answered 2026-11-19: it
  does**, without a sign (the owner's demo, 15 engine-symbol pairs: the equity line stopped at
  "Drawdown 0.00% (", exactly 63 characters). Fixed: every panel line is cut to 63 with "..." or made to fit (the
  equity line in two labels, the engine's code instead of its name, a wider panel with two columns, shorter click
  messages); `test_panel_lines_fit_a_chart_label` keeps the fixed messages within 63. Compiled; the new layout
  has not yet been seen on a chart;
- on a live terminal the conversion of old bars to UTC uses today's server offset, so `DecisionDump` on a broker
  whose server changes its clock is an hour off in the other season (use the script's `ServerDst` input there);
  no effect on a UTC+0 server such as Exness.

The review read the code; it did not run it either. It covered the EA and the include files, not the test
scripts, the tools or the licence server.

## By phase

| Phase | Deliverable | Verified | Not verified |
|---|---|---|---|
| 0 Setup | Repo, layout, `CLAUDE.md`, compile script, EA that prints its version | Compiles from the command line on the owner's Mac | Attaching it (owner step) |
| 1 Core | `Types`, `Clock`, `Bars`, `Indicators`, `Symbols`, `ExportBars`, parity harness | Mirror: London and New York clocks at every daylight-saving change 2023 to 2028 against `zoneinfo` (414 instants, 2,172 wall-clock times, twice-occurring and missing hours included); trading day, week, weekend rule and exit time against the reference; ATR, EMA, ATR rank, swings, H1/H4 trend against the reference on 1,400 recorded bars, within 1e-6; no look-ahead | In MetaTrader: `Test_Clock` and `Test_Indicators` pass (part of `Test_All`); `Bars.mqh` and `Symbols.mqh` ran in every DecisionDump and tester run. `ExportBars` was not run |
| 2 Engine E1 | `RangeBreakout`, both presets, DecisionDump | Mirror against the reference, bar by bar: both presets over the whole recorded history, 2023-01 to 2026-10 (M15: about 90,000 bars; M5: about 269,000 bars), and 7 other settings over 12 months. Identical signal / no-signal on every bar, prices within one point, the same time exit, the same kind of reason. Zero differences | In MetaTrader: `Test_Parity` on 14.5 recorded months and `DecisionDump` on the broker's bars, 2025-06 to 2026-11: identical to the reference |
| 3 Risk and entry | `Risk`, `Entry`, `News` | Mirror against the reference: 73 sizing cases, 34 loss-limit cases with deposits, withdrawals and unknown entry equities, 40 adaptive-risk cases, 44 entry-check cases, one for each check of EA-FR-19 at its boundary | In MetaTrader: `Test_Risk` passes; `Entry::Decide` end to end in the Strategy Tester (sizing, small accounts, loss limits, news blackout from a CSV). MetaTrader's live economic calendar was not read (the tester has none) |
| 4 Orders and state | `Orders`, `State`, `Journal`, Auto in the tester | Compiles. Static checks: one file sends orders, and its open request always sets SL and TP; orders are reached only through `Entry::Decide`. Read by the independent reviewer (above) | In the Strategy Tester: 1,978 orders opened and closed, SL and TP on every one, every request DONE; 9,116 simulated restarts, all rebuilt the same book. Not verified: a visual run, a real terminal restart, a real broker's rejections and requotes (owner, demo chart) |
| 5 Management and paper | `Manage`, `Paper` (in `Trader`), Watch | Mirror: all 80 recorded management cases, exact exit second, price, label and excursions | In MetaTrader: `Test_Manage` passes; the managed tester run moved stops, took partials and stale exits. Paper (Watch) against Auto on the same period: see "Strategy Tester" |
| 6 Engine E2 | `Zones` (order block) | Mirror against the reference: the preset over the whole recorded history and 3 other settings over 12 months. Zero differences | In MetaTrader: `Test_Parity` and `DecisionDump`: identical to the reference. E3 and E5 (added 2026-11-18) likewise, on every built-in pair |
| 7 Panel and notifications | `Panel`, `Notify`, modes, approvals, switches, report | Compiles against the standard Controls library; its use of the dialog classes was checked against their source by the reviewer | **Everything**: layout, clicks, every mode change and approval path on a demo chart (owner step) |
| 8 Validation | Tester automation, walk-forward, gate table | Gate arithmetic, walk-forward windows, `.ini` and `.set` files: tested with `pytest`. `docs/validation.md` has the three tables, all rows open | The tester automation runs a real terminal (`tools.tester.e2e`, 19 scenarios). Not done: the walk-forward and the gate table (its optimisation step is done by hand in MetaTrader); the 8-week forward test has not started |
| 9 Licence and packaging | `Licence`, licence server, install guide, risk disclosure | Server (`../neketrader-licence`): every status, the login binding under concurrent checks, rate limit, admin flows and refusals, deny-all Firestore rules (273 tests with emulators); its signature verifies in the EA's verifier mirror. In MetaTrader: `Test_Licence` (the signature check in MQL5) passes. The key converter refuses a private key | The EA's licence paths over `WebRequest` in a terminal (owner step 1); the server deployed on Firebase and its domain; the guide followed on a clean Windows or Mac; the risk disclosure seen by a lawyer |
| 10 Beta | 3 to 5 demo users | | Not started (owner) |
| 11 Sale | Website, payment, 1.0 | Static site built; no profit claim on any page; every placeholder listed in `site/README.md` | Legal items of PRD 12; pricing; payment; no preset through the gate |

## Owner steps, in order

Steps 1 and 2 place no order. Steps 3 to 5 place **demo** orders and are yours alone (CLAUDE.md). The MQL5 tests,
parity on the broker's bars and the tester runs that the earlier list asked for are done (above); re-run them after
any change with `scripts/lab_terminal.sh script Test_All` and `python -m tools.tester.e2e`.

1. **The licence check inside MetaTrader.** `scripts/lab_terminal.sh open`; in the lab terminal Tools > Options >
   Expert Advisors, tick "Allow WebRequest for listed URL" and add `http://127.0.0.1:18765`; close the terminal;
   then `.venv/bin/python -m tools.licence.mt5_e2e`. It starts a local licence server with a throwaway key pair
   and checks: an address not yet allowed (the EA must name it), a valid, an expired, a revoked and an unknown key,
   a key already used by another account, the valid key as a customer pastes it, a server that leaves the first
   request unanswered (the EA must ask again at once), and the 72-hour offline grace. MetaTrader keeps that list
   only when it is set in its own window, so this one click cannot be scripted.
2. **Watch a visual run once** (Phase 4): any e2e scenario in MetaTrader's tester with "Visual mode" ticked. The
   panel shows; its buttons do not work in the tester.
3. **Demo chart** (Phase 7): attach the EA to a demo chart; try each mode; in Approve, approve one signal and
   reject one; switch an engine off and on; click Close all (two clicks) and Report; restart MetaTrader with a
   trade open and check that the panel shows it again.
   **0.11.0 on a chart** (demo): the grid shows a cell for every enabled engine and symbol; click a cell and
   the box beside it shows that pair; click ON and the cell says "off", click again and it is back; Auto still
   asks for its second click; fold the panel and unfold it; make the chart shorter than the panel and taller
   again (the panel must stay as it is).
   **0.10.0 on a chart** (demo first, then the real account): with the EA in Off, the Experts tab must say
   `not trading: the mode is Off. What to do: ...`; after Auto, `ready to trade: mode Auto, ...`. On the real
   account, attach with a wrong letter in the key: the panel must show the licence line and Watch; correct the
   key in the inputs and the EA must be back in the mode it had within a minute. Click Report and open the file:
   the Diagnostics section must show the licence answer and each engine's last decision.
4. **The licence server live**: deploy `../neketrader-licence`, point the domain at it (its README, "Cloudflare
   DNS"), build the EA with its public key and address, and check one real key from one MT5 account.
5. **Validation** (Phase 8): `docs/validation.md`, then the 8-week demo forward test.

## Known gaps and judgement calls

- The build decisions that read or differ from a requirement are listed in PRD section 16.
- Supply/demand (E3) and volume profile (E5) are built so the forex pairs can run what the old bot ran (PRD
  section 16 B28, B29); they ship switched off, like every engine, because none passed the gate. Trend pullback
  (E4), quiet range and band fade are not ported: they failed the old bot's lab too.
- Crypto: BTCUSD only. Any other crypto symbol is refused at start-up and again in `Entry::Decide`.
- The walk-forward's optimisation step is manual; `tools/tester/walkforward.py` prints the plan and writes the
  optimiser's range files.
- The report's period is an input (`ReportDays`), not a date picker on the panel.
- The panel shows every engine-symbol pair as a cell (at most 18) and one pair's reason at a time, the selected
  one. Approvals and open trades share 3 lines; further ones exist but are not listed.
- A cell's state is read from the first words of the pair's last reason ("outside ", "signal blocked", "order
  failed"; a repo rule holds them). A new engine that words "not my hours" differently would show "wait".
- **Strategy Tester runs of 2026-11-27 carry late Thursday exits.** That day's symbol specification closed gold
  on Thursdays from 19:30 UTC, so trades due out at 19:30 on a Thursday left about 23:01 instead (seen in the e2e
  journals; cause inferred, not confirmed with the broker). The studies run that day were not run again:
  `docs/selected-check.md` (69 of 514 E1U gold trades left late in its main run) and the group exits of
  `docs/basket-check.md` (140 of 1,065). Their E1U gold figures may move a little. The seventh search's grade reads the journals of 2026-11-20, which are not affected.
  A tester study should not be run in a week with holiday hours.
- The lab's demo guard reads the server's name (Trial or Demo in it). A broker whose demo server is named
  otherwise must be listed in `LAB_DEMO_SERVERS`.
- The EA's clock for timed exits is the computer's (through MetaTrader's server-time estimate). A computer clock
  that is minutes wrong moves timed exits by as much. The install guide asks for automatic time.
- `docs/PRD.md` is the PRD (it has section 16). The copy as first handed over, `standalone-ea-PRD.md` in the
  root, was deleted on 2026-11-27 (PRD 16 B42); it is in the git history.
