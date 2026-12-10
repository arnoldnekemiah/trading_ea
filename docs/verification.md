# Verification record

Version 0.15.0, updated 2026-12-09. What was verified, by what, and what was not. Written for the owner and for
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

### 0.12.0 (2026-12-02): "Cannot trade yet" on the panel, a loss limit held before the trade, two searches (PRD 16 B45 to B47)

| Check | Result |
|---|---|
| `scripts/compile.sh`: both EA builds and all 11 scripts | 0 errors, 0 warnings |
| `.venv/bin/pytest`, `.venv/bin/ruff check .` | 554 passed, 4 skipped (E5 has no mirror); clean |
| `Test_All` in the lab terminal | 22,502 checks, 0 failed (22,435 before: 20 new in `risk` for B46's check, 36 new in `panel` for the four causes, their fixes and the two lines under the trades, 11 new in `indicators` for B48's guard). The first attempt to run it after the last compile did not start (four scripts were launched one after the other and the lab ran only one); it was run again by itself and the result file's time checked |
| Why Auto was refused on the owner's demo account (read from the owner's terminal journal and Experts log, 2026-12-02) | MetaTrader's journal: "automated trading is disabled because the account has been changed" at 11:21:20, the toolbar button switched back on at 11:22:20; the EA then still reports that its own "Allow Algo Trading" box is unticked. The EA's check was right; its panel line was cut after "(its ..." |
| The panel's new lines, on pictures (`scripts/lab_terminal.sh script PanelPreview`, `out/panel-preview/blocked.png`, `wrapped.png`) | The red line `Cannot trade yet: press F7 > Common > tick "Allow Algo Trading"` (63 characters, the longest of the four) is drawn whole at the lab's 192 DPI; the answer to a click on Auto is the same fix; a 97-character answer is wrapped over the two lines, not red. **Not exercised:** the EA reading the terminal's real switches on a chart (a script cannot be an EA), and every click |
| B46's check against hand-worked cases, in MQL5 (`TestRisk.mqh`) and in the mirror (`tests/test_risk_limits.py`), same numbers | fits in a fresh day; lands exactly on the limit (allowed); 0.01% over (blocked, not switched off); the open trades' risk counted; a floating loss not counted twice; a floating profit buys no room; the drawdown and the weekly limit; switched off = the old path; a limit already reached still switches the EA off |
| Three signals from bars that cannot be real, on the first bar after the account was changed (owner's decision journal, 2026-12-02 08:30 UTC; B48) | E1L "bought" EURUSD and GBPUSD with the quote inside the range and "sold" BTCUSD with the quote above it; the logged ATRs are 30 to 100 times the usual. The demo server's own bars for that quarter-hour, exported in the lab the same day (`ExportBars`), are ordinary and give no signal on EURUSD and GBPUSD and a buy on BTCUSD. Nothing was traded (mode Off). It is the only such case among the 33 breakout signals in the journals of both accounts. **What the terminal held is not recorded; the cause in MetaTrader is not known** |
| A slowdown found in B48's guard, and removed | Its first version built a time label for every bar of the window on every decision. On a chart that costs nothing that matters; in the Strategy Tester a run of every engine took about seven times as long (seen when the low-balance check ran 28 minutes for 40% of a period that had taken 8.5 minutes). The loop now reads numbers only and builds the label once, for the bar it refuses. Compiled, `Test_All` and the 21 scenarios run again on that build |
| B48's guard (`NkBarsFault`, suite `indicators`) | The recorded bars pass (their largest move is under a quarter of the bound); a low of zero, a negative price, a high below its low, a bar half its price tall, a 30% jump between two bars (a hole in the history) and a quote 25% from the newest close are each refused; a quote 10% away is not. The largest real M15 move in the recorded 3.8 years: 8.4% (BTCUSD), forex under 2%. **Not exercised in a terminal that serves such a bar**: there is no way to make one do so on request |
| No trading rule moved: the 20 Strategy Tester scenarios on 0.12.0 with the new input off, against 0.11.0's journals (`python -m tools.tester.e2e`, `out/e2e/summary.md`, `out/e2e-0.11.0/`) | Run three times (before B48's guard, with it, and with its loop corrected): each time 20 of 20 pass and the 17 that trade have every `trades.csv` byte for byte the same as 0.11.0's (3,202 trades); the other three open no trade, as before. So the guard refused no bar of the broker's history in these runs |
| A new scenario with the input on (`e1u-small-within`: 100 USD, the smallest lot up to 15% risk, 20% a day) | pass, in all three runs the same: 23 trades, every order with SL and TP; 7 signals refused with "does not fit today's loss limit"; the worst day lost 18.4%; the EA never switched itself off. Its first audit failed on the audit's own setting (it expected one trade a day; the scenario allows six), which was corrected |
| The customer package (`python -m tools.package --no-compile`, `dist/NeketraderEA-0.12.0.zip`) | built again after B48 and after its correction; the packaged `.ex5` (SHA-256 `2ab427be...`) is byte for byte the one the last scenario run and `Test_All` ran; both presets have every engine off and no licence input; the low-balance preset holds 10% / 20% / `EntryWithinLossLimits=true` |
| Installed in the owner's MetaTrader (2026-12-02, at 14:00 and again at 15:56; each time the EA in Off on the demo account, 0 positions) | `Experts/NeketraderEA.ex5` replaced (old file and preset kept in `build/backup-mt5/0.11.0-2026-12-02/`); the owner's preset keeps its licence key, address and `E1L_Symbols`, with `InpMaxDailyLossPct` 20 and `InpEntryWithinLossLimits` true added. The owner re-attached the EA at 16:19 and switched to Auto at 16:20: "0.12.0 started ... account 477453989 (demo)", "ready to trade: mode Auto". It ran the 15:56 build (`8d530c43...`, the guard with its slow loop) until the terminal froze at about 16:24 (see below); the corrected build (`2ab427be...`) was copied in at 17:11 and is what a restart loads. The two take the same trades; they differ in how long a Strategy Tester run takes. Whether the owner loaded the preset when re-attaching is not visible in the log (the TODAY tile shows the limit in force) |
| The forward-test report (`python -m tools.reports.forward`, `tests/test_forward.py`) | Run on the owner's demo journals, read-only (the test checks the journal files are untouched): 16 trades of 2026-11-19 to 11-23. Its range check is `gate.forward_inside_range` on the pair's own tester journal |
| Eighth search, the book's rules on gold and BTCUSD (`tools.research.lab` families `book_*`, `scalp_m1`; `docs/strategy-search.md`) | 180 backtests on 2023-01 to 2025-10. Walk-forward out of sample, gold: all eleven rules lose less than E6 (profit factor 0.77 to 1.00 against 0.75) and none is above zero at 1.5x spread; E6's rule on M1 0.67. BTCUSD: every rule loses (0.51 to 0.78 against E6's 0.62), eight of them less than E6. All 176 settings lose over the whole period, more a trade with a smaller stop. Holdout not run. Two earlier runs were lost (a cache key clash in the lab, then a session that ended, then a shutdown): the lab now saves each family when it finishes and can resume (`--resume`, tested); the BTCUSD run was finished that way |
| Ninth search, T: trend on daily bars (`tools.research.lab` family `trend_d1`, `lab.trend_results`) | 20 backtests on five symbols. Walk-forward out of sample, the setting chosen for all five together: 82 trades, profit factor 1.21, +5.7R, t 0.58: fails. One correction after the first run (a daily bar is priced with its last minute's spread; before it the forex pairs took no trade), written into the PRD with what had been read by then |
| Ninth search, A: the "in play" filter on E1L and E1U (`python -m tools.research.inplay`, `out/research/inplay.md`) | 1,338 tester trades of five pairs. Kept trades out of sample: 279, profit factor 1.46, t 2.71, +47.5R at the wider spread, drawdown 4.8%; 0.075R a trade above the rest (t 0.88). Holdout year, run once: 203 kept trades, profit factor 1.11, +9.9R (t 0.59), the rest -4.3R. Meets the lab's rows by the letter; the filter's own effect is within luck and has opposite signs on E1L and E1U. Not built |
| Tenth search, the owner's fixed-dollar scalper (`tools.research.lab` families `usd_*`, `lab.dollar_results`; `docs/strategy-search.md`) | 96 backtests on gold, BTCUSD and EURUSD, 2023-01 to 2025-10: a stop and a target of 1 or 2 USD at 0.01 lots, four entry rules, M1 and M5, the London-New York overlap, up to 20 trades a day. Walk-forward out of sample: all twelve rule-symbol rows lose (profit factor 0.67 to 0.79), 0.11 to 0.31 USD a trade; over the whole period 0 of 96 settings make money; the settings that trade most lose most. Holdout not run. What a break-even needs was written into the PRD before the run |
| The search tools' own checks (`tests/test_research.py`, `tests/test_inplay.py`) | No signal of the trend rule reads a later bar, with and without weekend gaps; a Friday signal is taken at the first bar after the weekend; the volume ratio reads only minutes before the bar's close; a threshold is chosen from the 12 months before its window only; a planted edge is found and six sets of noise are not made into one |

**A fault of this session, not of the EA (2026-12-02, about 16:24).** The owner's MetaTrader stopped responding four minutes after the owner switched 0.12.0 to Auto on the demo account. At that minute a Strategy Tester run in the lab was stopped by killing its `terminal64.exe` and `metatester64.exe`. The lab shares the owner's Wine prefix, and the Wine server the owner's terminal was started with was gone afterwards; the terminal wrote nothing after 16:23 and used no CPU. No crash report was found, so the link is the timing, not a proof. No position was open and no order was sent in those four minutes; no decision was made after them. The same kill had been done twice earlier that day without this effect. The owner has to restart MetaTrader. The rule is now in CLAUDE.md: no lab process is killed while the owner's MetaTrader is open. The corrected build was put in place while the terminal was frozen, so the restart loads the packaged file (`2ab427be...`).

Not verified in 0.12.0: the red line on a real chart (it needs MetaTrader to refuse the EA, which only the owner's
terminal does), "Trading is allowed again" after the box is ticked, and every click. The owner sees the first the
moment the new build runs on the demo chart with the box still unticked.

### 0.12.1 (2026-12-02): the drawdown limit that is used up before it is reached (PRD 16 B50)

Found by the last check of 0.12.0, the low-balance comparison; fixed the same day.

| Check | Result |
|---|---|
| The old low-balance preset against the new one on 0.12.0 (`python -m tools.tester.lowbalance run --only A --only E`, `docs/low-balance-check.md`, journals kept in `out/lowbalance-0.12.0/`) | Four runs, each clean. The day's limit holds: the worst day of the new preset is -18.2% and -18.1% against its 20% (the old one: -34.5% and -38.9%, five days worse than -20%). The account still falls 60% from a high in both periods, after 9 and 7 months instead of 16 and 4 days. **And the fault:** the new preset ended in Auto with 0.39% and 0.32% left of the drawdown limit and refused every signal from then on (26,692 and 4,441 refusals for that limit after its last trade), with no switch to Off and no message |
| B50's rule against hand-worked cases, in MQL5 (`TestRisk.mqh`) and in the mirror (`tests/test_risk_limits.py`), same numbers | 0.39% left with a trade's risk at 0.5%: used up, and a signal then switches the EA off; exactly 0.5% left: one more trade fits; 0.49% left: used up; a real EA trade open: nothing decided; the input off: the reference's limit only; at 60% itself the old reason; with a drawdown step that halves the risk, 0.3% left fits and 0.2% does not; no drawdown limit, or a day that is nearly used up: no switch |
| Every reader of the limits passes the count of open real trades (`tests/test_repo_rules.py`) | the count is taken in the same pass as the result (`RefreshResult`); the entry check, the timer's check and a change of mode all pass it on; the rule is asked in one place |
| `scripts/compile.sh`: both EA builds and all 11 scripts | 0 errors, 0 warnings |
| `.venv/bin/pytest`, `.venv/bin/ruff check .` | 558 passed, 4 skipped (E5 has no mirror); clean |
| `Test_All` in the lab terminal, run alone | 22,513 checks, 0 failed, "EA 0.12.1" in its result (22,502 before: the 11 new ones are B50's in `risk`) |
| The new preset again on 0.12.1 (`python -m tools.tester.lowbalance run --only E`) | Both periods take the same trades as on 0.12.0 (`trades.csv` byte for byte; `orders.csv` differs only in the milliseconds a request took). In the second the last trade closed the EA switched itself Off: 2023-10-09 07:00:20 "drawdown 59.61% of 60%: no trade fits", 2026-05-29 10:03:40 "drawdown 59.68% of 60%: no trade fits". No signal refused after that. The 7,376 and 6,123 refusals for the drawdown limit before it are the ones the check is there for: larger trades refused while smaller ones still fitted |
| No trading rule moved (`python -m tools.tester.e2e`, `out/e2e/summary.md`; 0.12.0's journals kept in `out/e2e-0.12.0/`, 0.11.0's in `out/e2e-0.11.0/`) | 21 of 21 scenarios pass. `trades.csv` is byte for byte 0.11.0's in the 17 scenarios that trade and existed then (3,202 trades), and 0.12.0's in all 18 that trade (3,225 trades, with `e1u-small-within`: the input on, 23 trades, nothing switched off, since its drawdown limit is never near) |
| The customer package (`python -m tools.package --no-compile`, `dist/NeketraderEA-0.12.1.zip`) | the packaged `.ex5` (SHA-256 `0171923a...`) is byte for byte the one `Test_All` and the tester runs above ran |
| Installed in the owner's MetaTrader (2026-12-02, 19:32) | `Experts/NeketraderEA.ex5` replaced by that file; the 0.12.0 file and the preset kept in `build/backup-mt5/0.12.0-2026-12-02/`. The preset was not touched: it already holds 10% / 20% a day / `EntryWithinLossLimits` on / 60% drawdown. The terminal was still the frozen one of 16:24 (last Experts line 16:20:25 "ready to trade: mode Auto" on the demo account, no order sent that day, no position open), so nothing could reload under a trade; the build starts when the owner restarts MetaTrader |
| Where the EA's own drawdown already stands on each account (the EA's arithmetic, `tools.mirror.risk.bot_result`, on its `trades.csv`; read-only) | demo 477453989: 36.47% after its 16 trades of 19 to 23 November; real 224118055: 52.39% after its 18 trades of 30 November and 1 December. With the 60% limit the EA has 23.5% and 7.6% left there, unless the owner sets `DrawdownPeakSince` |

Not verified in 0.12.1: the red line "Switched off: drawdown ... no trade fits" on a real chart (the words and the
switch are checked in the tester's journals and in `Test_All`; the line itself uses the path every other
"Switched off: ..." uses). An account whose every trade is forced to the smallest lot can still meet no signal
that fits while more than one trade's risk is left: the EA then refuses each signal with its reason and stays on
(PRD 16 B50 says so).

### 0.13.0 (2026-12-04): a risk % per symbol, and EURUSD at bigger sizes (PRD 16 B51, B52)

Asked by the owner on 2026-12-03 ("bigger lot sizes" on EURUSD; "test our strategies with EURUSD pairs and with
bigger lot sizes"). The answer and its tables: `docs/eurusd-lots.md`.

| Check | Result |
|---|---|
| B51's rule against hand-worked cases, in MQL5 (`TestRisk.mqh`) and in the mirror (`tests/test_risk_by_symbol.py`), same numbers | list empty: EURUSD 0.50 lots at 0.5% of 10,000 USD, as before; `EURUSD=2`: 2.00 lots, gold beside it still 0.10 lots at 0.5%; `XAUUSD=0.25`: 0.05 lots; the drawdown steps halve it; `MaxOpenRiskPct` refuses it (2.50% over 2%) while gold fits; with `EntryWithinLossLimits` a 2% trade fits exactly 2% of the day and is refused at 1.5% left; on 100 USD 0.02 lots at 2%, 0.20 at 20%, the smallest lot at 3% on a 30-pip stop; a 14-pip stop gives 0.01, 0.14 and 1.00 lots on 100, 1,000 and 7,000 USD. B50 with a list: gold traded beside `EURUSD=2`, the EA stays on at 1% left and refuses the EURUSD signal; EURUSD the only traded symbol, it switches itself Off there ("drawdown 59.00% of 60%: no trade fits") and one more trade fits at exactly 2% left. The text: 12 kinds of mistake refused, each leaving no list behind; a number above a loss limit or `MaxOpenRiskPct` refused, exactly at a limit accepted; a name that is not traded found |
| The rule is in one place (`tests/test_repo_rules.py`) | the risk % is read only in `Risk.mqh` (`NkBaseRiskPct` for a trade's size, `NkSmallestRiskPct` for B50); `Entry.mqh`, `Trader.mqh`, `Context.mqh` and `Orders.mqh` do not name it; the EA reads the text strictly, holds it against the limits, checks the names after the pairs are built and tells the risk settings which symbols are traded; no fixed-lot input exists; the list is empty by default and in both presets (`tests/test_presets.py`) |
| `scripts/compile.sh`: both EA builds and all 11 scripts | 0 errors, 0 warnings |
| `.venv/bin/pytest`, `.venv/bin/ruff check .` | 582 passed, 4 skipped (E5 has no mirror); clean. 24 new: 8 for B51, 8 for the lots study, 5 for the tester study, 1 repository rule, 1 for the tester's leverage, 1 for a run's two log files |
| `Test_All` in the lab terminal, run alone, on the final build | 22,598 checks, 0 failed, "EA 0.13.0" in its result (22,513 before: the 85 new ones are B51's in `risk`) |
| No trading rule moved with the setting empty (`python -m tools.tester.e2e`, `out/e2e/summary.md`; 0.12.1's journals kept in `out/e2e-0.12.1/`) | 23 of 23 scenarios pass on the final build. `trades.csv` is byte for byte 0.12.1's in all 18 scenarios that trade (3,225 trades), `orders.csv` but for the milliseconds a request took; the other three open no trade in either |
| The low-balance preset on 0.13.0 (`python -m tools.tester.lowbalance run --only E`; 0.12.1's journals in `out/lowbalance-0.12.1/`) | both periods byte for byte the trades of 0.12.1, and the EA switches itself Off at the same two moments with the same words (2023-10-09 07:00:20 "drawdown 59.61% of 60%: no trade fits", 2026-05-29 10:03:40 "drawdown 59.68% of 60%: no trade fits"): B50 reads as it did when no symbol has a number of its own |
| The setting in the tester (two new scenarios) | `risk-by-symbol`: 86 trades of the London-open breakout, every EURUSD trade journalled at 1.0% and every GBPUSD and USDJPY trade at 0.5%; the log says "risk per trade: EURUSD 1%; every other symbol 0.5%". `risk-by-symbol-refused`: `EURUSDm=1` and the EA does not start: "input RiskPerTradeBySymbol: EURUSDM is not a symbol of a switched-on engine (they trade EURUSD)" |
| The setting against the general number (`tools/tester/eurusd.py`, run I2) | on EURUSD alone `RiskPerTradePct` 2 and `EURUSD=2` take the same 109 trades with the same results in the holdout |
| What a lot does to the EURUSD trades already made (`python -m tools.tester.lots`, `out/lots/report.md`) | 480 tester trades of E1L, E2 and E3 and 1,018 lab trades of E6. From 100 USD: 1 lot gone on the first trade in both periods, 0.5 lots on the third and second, 0.1 lots by the tenth and by the 29th, 2 lots not openable. The balance one lot needs: 10,037 USD to come through both periods, 20,812 USD without a fall over 30%. At a risk % from 10,000 USD: a fall of 20% at 0.5%, 59% at 2%, 91% at 5% |
| EURUSD at a bigger size in the tester (`python -m tools.tester.eurusd run --leverage 2000`, 11 variants on two periods and one check, `out/eurusd/report.md`) | 23 runs, each clean, each log saying "leverage 1:2000"; no order refused for lack of margin, no position closed before its stop. EURUSD alone from 100 USD: smallest lot 130.48 and 107.87; `EURUSD=2` 45.68 (Off 2024-05-02) and 102.79; `EURUSD=5` 51.58 (Off 2023-07-27) and 74.03; `EURUSD=10` 51.02 and 49.90 (Off after 11 and 25 trades); `EURUSD=20` 64.63 and 50.38 (Off after 4 and 7 trades). The whole preset: 47.83 and 50.88 as shipped, 47.57 and 50.88 with `EURUSD=2`, 46.36 and 50.83 with `EURUSD=5`, 46.63 and 40.20 with the smallest lot up to 5%; EURUSD takes 9, 8, 6 and 8 trades in the first period and 1, 1, 0 and 1 in the second. E6 on EURUSD: profit factor 0.71 and 0.67 at every hour, 0.78 and 0.76 in the overlap. No day lost more than its 20% (worst -19.9%) |
| A fault of the first build of B51, found by the study's second run and corrected | With EURUSD the only traded symbol and `EURUSD=2`, the EA stood in Auto at 58% drawdown and refused 194 signals: B50 asked whether a trade of any symbol's size fits, the general 0.5% included, though only EURUSD was traded. It asks about the traded symbols now. S2, S5, S10, S20, G5 and I2 were run again on the final build: every `trades.csv` byte for byte the first build's, and the EA now switches itself Off with its reason (2024-05-02 "drawdown 58.02% of 60%: no trade fits", and so on down the table of `docs/eurusd-lots.md`); 23 refused signals in that run instead of 218 |
| Which build ran what | The final build (`.ex5` SHA-256 `9c67fec1...`): `Test_All`, the 23 scenarios, the low-balance preset, and S2, S5, S10, S20, G5, I2 of the study. The first build of 0.13.0: S0, Q1, Q2, P0, P2 and P5 of the study. The two differ only in B50's rule for a list; none of those six has a list whose symbols are all above the general number (S0, Q1, Q2, P0: no list; P2, P5: gold, BTCUSD and the others traded at 0.5% beside EURUSD), so the rule reads the same 0.5% in both |
| The tester's leverage | Found: the tester ignores `Leverage=2000` and runs at 1:100; `Leverage=1:2000` is read (one month of S0 each way, the tester's own log line "initial deposit 100.00 USD, leverage 1:N"). `tools/tester/plan.py` writes the ratio now; `hours.execute` reads the leverage back from every run's log and reports a run that had another. Every earlier study ran at 1:100. At 1:2000 the low-balance preset's first period is the same to the cent and its holdout ends at 50.88 USD instead of 53.76 (two gold orders refused for margin at 1:100 are opened) |
| A run across midnight | Found: the tester's agent starts a new log file at midnight and the tools kept one of the two, so the run of G5 that began before midnight and ended after it read as "did not finish". `e2e.joined_logs` joins them; G5 was run again and is clean |
| The customer package (`python -m tools.package --no-compile`, `dist/NeketraderEA-0.13.0.zip`) | the packaged `.ex5` (SHA-256 `9c67fec1...`) is byte for byte the one the checks of the final build ran |
| Installed in the owner's MetaTrader (2026-12-04, 01:25) | `Experts/NeketraderEA.ex5` replaced by that file; the 0.12.1 file and the preset kept in `build/backup-mt5/0.12.1-2026-12-04/`. The preset was not touched and has no line for the new setting, so it stays empty. Before the swap: the Experts log's last mode line was "mode Auto -> Off" of 2026-12-03 21:37:44 (the owner's click), the terminal's journal "0 positions, 0 orders". The running EA keeps 0.12.1 until MetaTrader is restarted or the EA re-attached |
| What the demo account did on 2 and 3 December (the EA's own `trades.csv`, read-only) | 17 EA trades, -12.92 USD: E6 on gold 8 trades -25.06, E6 on BTCUSD 6 trades +8.16, E1U BTCUSD +5.74, E3 EURUSD -0.81, E3 GBPUSD -0.95. The EA's own drawdown stands at 44.50% after its 33 demo trades. The chart was not on the 0.12.x preset: every trade's line says "cap 20%", and the EA stayed in Auto at -20.8% on the day (the old 40% a day). The five EURUSD trades made by hand that evening are the owner's, not the EA's |

Not verified in 0.13.0: the new setting typed into the inputs window of a live chart, and its two messages there
(the refusal at start and the "risk per trade" line are checked in the tester's logs); the leverage in the start
line on a live account (the tester's is checked). Whether any EURUSD strategy has an edge is not something a size
can show: the study says what each size did to the account in two known periods.

### Research, 2026-12-09: the eleventh search (PRD 16 B53). The EA is unchanged

Asked by the owner on 2026-12-09 ("research algorithms we can use to make it profitable"). The answer:
`docs/profitability-research.md`; the search and its tables: `docs/strategy-search.md`, eleventh search. No EA
source changed: the script `ExportBars.mq5`, research tools and documents only. The installed EA stays 0.13.0.

| Check | Result |
|---|---|
| Fixed before any run | PRD row B53 (the rules at their published settings, the data, the costs, the dates "after publication", the verdicts) and its two amendments were written before the first run of either tool |
| Each rule on days worked by hand (`tests/test_index_intraday.py`, 13 tests; `tests/test_daily_rules.py`, 18) | the last half hour (entry at the ask, exit at the bid, a stop touched by the bid's low or by the ask's high); the noise area (the band, the VWAP, the exit at a look, the stop at the opposite band, a second trade the same day); Wilder's RSI; the dip rule with and without its stop, with a cost for each day and with financing by the night; the 200-day rule; the breakout ensemble and its stop that is never lowered; an account curve |
| Nothing after a decision is read | the same trades when the bars are cut short, for every rule; K1B reads the 14 sessions before and no other (a wild first session changes the 15th day's trade and not the 16th's) |
| An effect that is there is found, and noise is not | on made-up sessions and closes: t above 3 with the effect planted, under 3 without |
| The session clock | 09:30 New York is 14:30 UTC on 7 March 2025 and 13:30 UTC on 10 March; Frankfurt 08:00 and 07:00 UTC around 30 March; a half day is left out |
| The replication made before the row was written | reproduced by the tool exactly: Nasdaq 100, trades opened from 2008 on: 160, +0.54% a trade, 70% won, t 3.83, worst -7.9%; before 2008: 171 trades, +0.60%, t 2.40, worst -29.3%. Found: the row had called the 160 "from 2009"; from 2009-01-01, the date it fixes, there are 159 (+0.57%). The row now says so; no verdict depends on it |
| The lab's exports (`scripts/lab_terminal.sh script ExportBars <set>`, one symbol a call) | US500m 1,849,090 one-minute bars, USTECm 1,860,889, DE30m 1,812,262, XAUUSDm 32,875 hourly bars; each specification file says the times were written with an offset of 0 given as an input. The server keeps one-minute index bars from July 2021 (one bar a day before): 1,344 New York sessions |
| Found: an export an hour early | the first export of US500 read the server's offset from the terminal as it started and got +1 hour (the next start, ten minutes later, read 0). The first K1 run on it is void. Seen in the result: every K1A trade of 2021 and 2022 lost exactly the spread. Now: the offset is an input in the lab's sets (`python -m tools.research.store --sets`), `ExportBars` records the offset it applied, `store` refuses another offset than the server's or an export that does not say (`tests/test_store.py`, 7 tests), and the study stops unless the bars' daily pause begins at 17:00 New York (it begins there in 2024, 2025 and 2026; at 15:59 in 2021 and 2022) |
| The owner's own MetaTrader and that fault | not affected: the EA's start line says "server time is UTC+0.0" on each of its last 14 starts (27 November to 4 December), and the EA reads the offset again every minute |
| Found: times in microseconds | this pandas keeps a time index in microseconds, and both tools divided as if it were nanoseconds; caught by the first test, before any run. `store.seconds` reads any resolution |
| The official run | `python -m tools.research.index_intraday`, `python -m tools.research.daily_rules` on the stored exports: the numbers of `docs/strategy-search.md`. The US500 and USTEC numbers are the same as a dry run made on the files before the re-export (US500's times put right in memory) |
| `scripts/compile.sh`: both EA builds and all 11 scripts | 0 errors, 0 warnings (`ExportBars` changed; nothing else did) |
| `.venv/bin/pytest`, `.venv/bin/ruff check .` | 620 passed, 4 skipped (E5 has no mirror); clean. 38 new |
| An independent review of `index_intraday.py`, `daily_rules.py` and `store.py`, by a reviewer who was not told the results | all five rules written again from PRD B53: identical trades and returns (K1A; K1B with and without the VWAP, with missing bars, at 1 and 1.5 times the spread; K2 plain, with the stop on closes and on lows, financed; K3; K4). 60 trials that altered every bar after a chosen look: no earlier entry moved. No look-ahead, no cost on the wrong side, no wrong sign. Found and fixed, each with a test: the deepest fall started from the first result instead of from 1 (a first day of -10% read as no fall); K1's Sharpe ratio and days' t left out sessions without a trade (K1B on USTEC 1.19 -> 0.91); 174 session bars of 2023 with a recorded spread of 0 (now the last spread above zero stands; one K1A trade on each US index changed); the clock check read the year's median pause, so an offset wrong in one season would have passed (now each season of the newest year); a session without its first bar (none in this data) is now left out. Both studies run again: every verdict the same; the largest change in a published number is K1A on USTEC, t -3.69 -> -3.70 |

Not verified: what a market order really pays in the cash session (the spread recorded in the one-minute bars is
one number at every hour of the day, the broker's quoted figure; the 1.5 and 2 times rows are read for that);
whether this account is charged the overnight swap the terminal names; fills and slippage beyond the spread;
anything before July 2021 on one-minute bars; the S&P 500's closes before December 2016; the VWAP on real traded
volume (a CFD has tick counts only); the dip rule's stop inside a day on public closes (judged at the close
there; on the broker's bars a touch is filled at the stop, which flatters a gap through it); Bitcoin's overnight
charge (8% a year assumed, not exported). `Test_All` and the tester scenarios were not run again: no EA source
changed.

### 0.15.0 (2026-12-09): the server's clock from its quotes (PRD 16 B56)

Asked by the owner on 2026-12-09 ("make the version 0.15.0 and have them in the MT5 replace what is there"). Found
on the way, in the owner's Experts log: 0.14.0's three starts that day said "server time is UTC+1.0".

| Check | Result |
|---|---|
| What the terminal's clocks said (`scripts/lab_terminal.sh script ClockCheck`, the lab terminal, same Mac and Wine, 12:10 UTC) | `TimeGMT()` 12:10:13 and the last quote of XAUUSDm 12:10:13 (server time): the server is UTC+0, as always. `TimeTradeServer()`, MetaTrader's own estimate of the server's time, 13:10:13. The Mac's clock was 0.15 s from a time server; its zone and Wine's are UTC+3. So the EA's offset (estimate minus `TimeGMT()`) was +1 hour, and every bar was placed an hour early |
| The two new rules against hand-worked cases, same numbers in both (`TestClock.mqh`, `tests/test_clock_live.py`) | rounding to 30 minutes (3 s, -899 s, +901 s, +1 h 7 s, -5 h, +5:30); a quote is fresh only when its time moved on since a call at most 5 s before; that morning's numbers give UTC+0 from the quote and UTC+1 from the estimate |
| What does not change | the Strategy Tester's clock is its input, so a tester run does not reach the new code; `NowUtc()` was already `TimeGMT()` whenever the estimate was right |
| `scripts/compile.sh`: both EA builds and all 12 scripts | 0 errors, 0 warnings |
| `Test_All` in the lab terminal | 22,672 checks, 0 failed, "EA 0.15.0" (12 new, in `clock`) |
| No trading rule moved (`python -m tools.tester.e2e`; 0.14.0's journals in `out/e2e-0.14.0/`) | 23 of 23 scenarios pass; in the 19 that trade, every `trades.csv` byte for byte 0.14.0's (3,311 rows) and every `orders.csv` but for the milliseconds a request took |
| `.venv/bin/pytest`, `.venv/bin/ruff check .` | 660 passed, 4 skipped (E5 has no mirror); clean. 9 new (the live clock); the first run found the new `ClockCheck` outside the files allowed to read the terminal's clocks (`tests/test_repo_rules.py`), which now names it, a read-only script |
| Installed in the owner's MetaTrader | on the owner's word, with MetaTrader open and 0.14.0 running in Auto on the demo (0 positions; no order since 2026-12-03): `Experts/NeketraderEA.ex5` replaced by the packaged 0.15.0 (`dist/NeketraderEA-0.15.0.zip`, SHA-256 `5a98de30...`, byte for byte the build the checks above ran) and `Presets/exness-low-balance.set` by a merge: 0.15.0's low-balance preset with every engine the owner runs switched on (`tools.presets.personal_inputs`), and from the installed file the licence key and address and the owner's E1L list with BTCUSD. Against the installed file only `SymbolMap` and `MaxSpreadPoints` changed (the two indices) and eight inputs were added (E7, E8, `ForwardTestSince`, `RiskPerTradeBySymbol`, all off or empty); the key is the same. 0.14.0 and the old preset kept in `build/backup-mt5/0.14.0-2026-12-09/`. The running EA is not touched by the swap: 0.15.0 loads when the owner attaches it again or restarts MetaTrader. In that log, at 12:05 UTC, an E6 BTCUSD signal of 0.14.0 was refused "window already closed": its one-hour window had been placed an hour early |
| The owner's presets in MetaTrader, updated on the owner's word ("all presets are messed up ... I want all engines true by default up to E8") | All six files in `MQL5/Presets` rewritten for 0.15.0 with all eight engines on, after a copy of each in `build/backup-mt5/presets-2026-12-09-1710/`. The installed `exness-low-balance.set` had been saved over from an inputs window at 17:02 (the EA's bare defaults, only E7 and E8 on, no key, no symbol map or spread caps); it is 0.15.0's low-balance preset again with the owner's key, address and E1L list. `exness-standard` is 0.15.0's standard with the owner's E1L list; the three `exness-selected` files are `tools.tester.selected`'s, rebuilt on 0.15.0; `new.set`, the owner's own save, keeps its values (40% a day, the smallest lot up to 20%) with the two indices added to its map and caps. Each file read back: eight engines on, the indices mapped and capped. The shipped presets and the EA's defaults keep every engine off (PRD 9.3, CLAUDE.md); `tools/presets.py` now turns E7 and E8 on in the owner's own preset too |

| On the owner's demo chart, 2026-12-09 (the owner's Experts log; times are the Mac's, UTC+3) | The new reading, seen at each start (16:37, 17:05, 17:19): "server time is UTC+0.0 by the quotes' own times; the terminal's server time says UTC+1.0", two seconds after the start line. At 17:19 the owner loaded the rebuilt `exness-low-balance.set`: "21 engine-symbol pair(s)"; Auto at 17:31. Then: the gold buy of 16:40 closed at its target (+8.62 USD, +1.00R); E1U bought BTCUSD at 17:40, 0.01 lots, "minimum lot: 2.7% of equity at risk (cap 10%)", and closed at its target at 17:55 (+7.72 USD, +1.94R); at 18:00 (10:00 New York, E7's first check of the day) E7 signalled a USTEC buy and the risk check blocked it: "size 0.0021 lots is below the minimum 0.05 and the minimum lot would risk 12.1% (cap 10%)". The panel (the owner's picture, about 18:55) shows the eight engine columns and seven symbols, the E7 USTEC cell marked red, and the red line "Risk set 0.5%; smallest lot: USTEC 12.1%, BTCUSD 2.7%" |

Not verified in 0.15.0: E8 on a live chart (it decides once a day on the bar ending 16:00 New York and had not yet
done so); the panel's clicks other than the mode buttons. Why MetaTrader's estimate of the server time went wrong
that day is not known.

### 2026-12-10: E1U on BTCUSD tested; the owner's standard preset for a 5,000 USD demo. The EA is unchanged

| Check | Result |
|---|---|
| The demo day of 2026-12-09 (the owner's Experts log and the EA's `trades.csv`, `decisions.csv`, read-only) | 7 trades, -1.26 USD, -0.31R: E6 5 trades -1.67R, E1U 2 trades +1.36R; each trade risked 1.7 to 8.1% (the smallest lot) against the 0.5% set. Every trade matches its engine's signal and the sizing rule; no fault. E1U's gold buy at 16:25 UTC was its range's second break (the first, 14:30, came while the EA was Off after a preset load). The owner kept E6 on and two positions a symbol after seeing the evidence |
| E1U on BTCUSD in the Strategy Tester (`python -m tools.tester.pairtest run E1U BTCUSD`; method and bar written into `docs/hours-check.md` before the first run) | 4 runs, no problem; **failed the gate**: 953 trades, profit factor 1.00, t 0.12 (2023-01 to 2025-10), -10.9R on the holdout; with the owner's counts -3.0R in 2,365 trades. The old bot's lab had marked the same settings "FAILED out of sample". The demo's +7.4R in 8 trades: 1 to 2% of 8-trade stretches in the tested trades do as well |
| `tests/test_pairtest.py`, `.venv/bin/ruff check .` | 5 passed; clean |
| The owner's `Presets/exness-standard.set` in MetaTrader, on the owner's question after setting the demo's balance to 5,000 USD | `InpDrawdownPeakSince` and `InpForwardTestSince` set to 2026.12.10 (both were empty), so the drawdown of the small-balance trades (about 38%) does not switch the EA off under the 10% limit, and the panel's forward line counts from that day; nothing else changed. Read back: 8 engines on, 0.5% a trade, 2% a day, 10% drawdown. The file before is in `build/backup-mt5/presets-2026-12-10/`. The EA was in Auto with the low-balance preset and one open BTCUSD sell (0.16 lots, 0.5%) from 06:35 UTC; loading the preset is the owner's step |

Not verified: the standard preset loaded on the chart (the owner's step), and whether the EA's drawdown count
starts again at 0 there (it should, by `DrawdownPeakSince`; the panel's DRAWDOWN tile will show it).

### 0.14.0 (2026-12-09): the panel's four changes, and engines E7 and E8 (PRD 16 B54, B55)

Asked by the owner on 2026-12-09 ("proceed with stage B and C"), after the eleventh search. Both rows were written
before any code; what the checks found was put right and dated in the rows. Nothing was installed in the owner's
MetaTrader, attached to a chart or committed.

| Check | Result |
|---|---|
| The panel's pure rules (`PanelView.mqh`, suite `panel`) | 111 checks, 0 failed: the results text and colours, the box's three lines, the risk warning (each symbol once, the worst first, the set risk first when it is one; every line fits), the forward range by hand (0.1R, sd 1.2, 16 trades: -0.3935 to +0.5935), the forward line before, during and after eight weeks |
| The two risk outputs (`Risk.mqh`, mirror `check_entry_full`) against hand-worked cases, same numbers in both (`TestRisk.mqh`, `tests/test_risk_warning.py`) | 0.10 lots set 0.5% and carrying 0.5%; 0.09 lots on 9,990 USD carrying 0.45%; on 100 USD the smallest lot carrying 5%, whether refused (no smallest-lot rule) or taken (`MinLotMaxRiskPct` 10); refused after the size: both kept; before the size: both 0. Every reference case unchanged (risk suite 728 checks, 0 failed) |
| The tested records (`tools/pairrecord.py`, `tests/test_pair_record.py`) | 19 pairs: 14 from the hours study's journals, E6 on two symbols from the lab, E7 and E8 from the eleventh search's code; `PairRecord.mqh` is the committed table; every summary is its R values'; the verdicts are their tests'. The panel's normal range agrees with the bootstrap of `forward_inside_range` within 12% of the range's width on every pair at 5, 10, 20 and 40 trades |
| The panel's pictures (`scripts/lab_terminal.sh script PanelPreview`, 12 pictures) | read one by one: the results view (green and red cells, "-" with no trade), the red cells and red line of a risk too high, the box's live, tested and risk lines, the forward line, eight engines and seven symbols in the grid, and the earlier pictures unchanged. Found and fixed: the red line too long for two symbols (66 of 63 characters) and the box's risk line cut; both shorter now |
| The US market calendar (`NkUsShortSession`; `tests/test_us_calendar.py`, 7 tests; `TestClock.mqh`) | the exchange's published closures and 13:00 closes of 2024 to 2027 exactly; Easter; New Year's Day on a Saturday. On the broker's USTEC bars since July 2021: 49 sessions with their first bar and under 300 minutes, every one on a calendar day but a data gap on 2021-07-16, and no full session on one. Found: B55 first said E7 would trade about three short sessions a year it could not foresee; there are 8 to 10, and the exchange's rules name them all |
| E7 and E8's mirrors against the research code that judged them (`tests/test_index_engines.py`, 11 tests) | E7: every one of B53's 793 entries on USTEC from 2023-02-15 at the same look with the same side, and its 501 exits at the band where the mirror's rule exit says out. E8: 43 of 43 (USTEC) and 45 of 45 (US500) entries and exits, stops included, on the research's closes and on E8's own; a seeded random walk of 1,500 days the same. E8's closes are the research's on every day but 2021-12-31 (the broker's bars stop at 14:58 New York) |
| E7 and E8 in MetaTrader against their mirrors (`Test_All`, parity; fixtures `python -m tools.fixtures index`) | no difference: E7 on 1,088 looks of USTEC with 64 signals and its rule exits on every look (913 buy, 927 sell); E8 on 1,343 closes of each index with 43 and 45 signals and 756 and 777 exits |
| The target every order carries | three times the stop distance: touched by 2 of E7's 1,150 tested trades and by none of E8's 43 and 45 (the research tools report it; every other number of both studies is unchanged) |
| E7 and E8 in the Strategy Tester against the research's own trades (`python -m tools.tester.indexrecord check`, 2026-06-01 to 2026-12-08, `out/indexrecord/report.md`) | 116 trades, every one also a trade of the research (E7 99 of 103, E8 7 of 7 on USTEC and 10 of 10 on US500); the four E7 signals not taken were refused by B40 (an E7 buy while an E8 buy on USTEC was in loss); every E7 trade out by 16:01 New York (60 by its rule, 39 at 16:00); E8 out by its rule or its stop as in the research; every order with SL and TP; +8.6R. Each pair's average R is inside its tested range. Found by the first two runs, both corrected in B55 before any forward data: the spread caps (first 300 and 100 points, read from all hours, paused USTEC and refused 26 of the research's trades; now 500 and 160 from the cash session) and the record's account (at 10,000 USD seven signals with wide stops were refused because USTEC's smallest lot would risk more than 0.5%; the record runs at 25,000 USD) |
| No trading rule of 0.13.0 moved (`python -m tools.tester.e2e`; 0.13.0's journals kept in `out/e2e-0.13.0/`) | 23 of 23 scenarios pass; in the 19 that trade, every `trades.csv` byte for byte 0.13.0's (3,311 rows) and every `orders.csv` but for the milliseconds a request took |
| `scripts/compile.sh`: both EA builds and all 11 scripts | 0 errors, 0 warnings |
| `Test_All` in the lab terminal, on the final build (`.ex5` SHA-256 `ff57dd4a...`) | 22,660 checks, 0 failed, "EA 0.14.0" (22,598 at 0.13.0: panel, risk, clock and the parity of E7 and E8 are the new ones) |
| `.venv/bin/pytest`, `.venv/bin/ruff check .` | 651 passed, 4 skipped (E5 has no mirror); clean. 31 new since the eleventh search: the tested records, the risk outputs, the calendar, the two engines against their research code and their fixtures |
| The customer package (`python -m tools.package --no-compile`, `dist/NeketraderEA-0.14.0.zip`) | the packaged `.ex5` (SHA-256 `ff57dd4a...`) is byte for byte the one every check above ran |
| Installed in the owner's MetaTrader (2026-12-09, on the owner's word) | `Experts/NeketraderEA.ex5` replaced by that file while MetaTrader was closed (no `terminal64.exe` running); 0.13.0 (`9c67fec1...`) and the preset kept in `build/backup-mt5/0.13.0-2026-12-09/`. The preset was not touched: it has no line for the new inputs, so `ForwardTestSince` stays empty and E7 and E8 off. Before the swap: MetaTrader had stopped on 2026-12-04 at 16:56 ("terminal stopped due to system shutdown"), its last connection said "0 positions, 0 orders", every EA order since has its closed trade, and the EA's last mode line was "mode Off -> Auto" of 16:55:05 that day (the owner's click). So the saved mode is Auto, and 0.14.0 resumes it when MetaTrader is next opened, as 0.13.0 would have |

Not verified in 0.14.0: the panel's new button and the box on a live chart (clicks are checked by the owner); the
forward-test line and the warning with the EA's own state on a chart (they are drawn from hand-written views in the
pictures); a rule exit of a real position at the broker, and E7 or E8 on any account, demo or real (the Strategy
Tester only); what the owner's account is charged for holding an index overnight (the record uses the tester's
swap); fills at 16:00 New York for E8 beyond the tester's one-minute bars; the server's own H1 bars against the ones
the fixtures build from one-minute bars (the tester check, which used the server's, took the research's trades).
The forward record has not started: its first week ends on 2026-12-19.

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
   **0.14.0 on a chart** (demo): click **Show results** and back (**Show state**); click a pair and read its three
   new lines (live, tested, risk); set **ForwardTestSince** to the day you start and check the forward line under
   the mode line. On about 140 USD, after the first gold or BTCUSD signal the red line should name it with what its
   smallest lot risks. E7 and E8 need USTEC and US500 in Market Watch (the preset names them); they are off.
   **0.13.0 on a chart** (demo): after a restart of MetaTrader the Experts tab's start line must say `0.13.0`
   and end with the account's `leverage 1:...` (tell Claude the number: the tester study assumed 1:2000). Only
   if a number is wanted: type `EURUSD=1` into RiskPerTradeBySymbol, and the Experts tab must say `risk per
   trade: EURUSD 1%; every other symbol 0.5%`; type `EURUSDm=1`, and the EA must refuse to start and say why;
   then empty it again.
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
