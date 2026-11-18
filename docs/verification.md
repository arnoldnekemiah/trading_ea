# Verification record

Version 0.9.0, 2026-11-17. What was verified for each phase of the workplan (PRD section 11), by what, and what
was not. Written for the owner and for whoever continues the build.

## The one limit that shapes this record

MQL5 code runs only inside a MetaTrader 5 terminal that is logged in to an account: scripts and the Strategy
Tester both refuse to start without one ("tester not started because the account is not specified"). On the build
machine the only terminal was the owner's own, open and logged in. Starting a second terminal would have meant
copying the owner's saved account file into it, which was not done without the owner's say-so.

So: **the EA compiles with zero errors and zero warnings, and nothing in it was executed during the build.** Its
decision logic was checked another way (below). The owner's first runs are recorded in the next section; the
engines, the orders and the MQL5 test scripts are still unverified in a terminal.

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
| `scripts/compile.sh`: both EA builds and all 9 scripts | 0 errors, 0 warnings |
| `pytest` (tools and mirror) | 353 passed, 2 skipped (the 2 read MQL5 results that do not exist yet) |
| `ruff check .` | clean |
| `licence-server`: `pytest`, `ruff` | 95 passed; clean |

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
| Medium | The standard dialog's X removed the EA without asking; the panel folded itself on short charts; pairs 9 to 12 had no switch | X is harmless; no auto-fold; at most 8 pairs, each with its row |
| Medium | A failed calendar re-read dropped the events already known | Known events stay in force for up to six days |
| Medium (suspected) | "Bar closed" was judged by the computer's clock; a retry after a timeout could double a position; a decision could be made on half-loaded history | Quote clock; timeouts after a send are unknown results; history must be synchronised |
| Low | History looked up by ticket instead of position identifier; inputs not checked for "current" timeframe or a zero EMA period; state file rewritten every simulated minute in the tester; and others | Fixed |

Also found by the author on re-reading: after the first start, changed inputs were ignored (MetaTrader keeps an
EA's globals across an input change). Fixed: every start rebuilds from the inputs and the state file.

Two things the reviewer raised stay open, for the first sessions in a terminal:
- whether MetaTrader cuts a panel line longer than 63 characters (lines run to 92);
- on a live terminal the conversion of old bars to UTC uses today's server offset, so `DecisionDump` on a broker
  whose server changes its clock is an hour off in the other season (use the script's `ServerDst` input there);
  no effect on a UTC+0 server such as Exness.

The review read the code; it did not run it either. It covered the EA and the include files, not the test
scripts, the tools or the licence server.

## By phase

| Phase | Deliverable | Verified | Not verified |
|---|---|---|---|
| 0 Setup | Repo, layout, `CLAUDE.md`, compile script, EA that prints its version | Compiles from the command line on the owner's Mac | Attaching it (owner step) |
| 1 Core | `Types`, `Clock`, `Bars`, `Indicators`, `Symbols`, `ExportBars`, parity harness | Mirror: London and New York clocks at every daylight-saving change 2023 to 2028 against `zoneinfo` (414 instants, 2,172 wall-clock times, twice-occurring and missing hours included); trading day, week, weekend rule and exit time against the reference; ATR, EMA, ATR rank, swings, H1/H4 trend against the reference on 1,400 recorded bars, within 1e-6; no look-ahead | The MQL5 code itself (`Test_Clock`, `Test_Indicators`); `Bars.mqh` and `Symbols.mqh`, which read the terminal; `ExportBars` |
| 2 Engine E1 | `RangeBreakout`, both presets, DecisionDump | Mirror against the reference, bar by bar: both presets over the whole recorded history, 2023-01 to 2026-10 (M15: about 90,000 bars; M5: about 269,000 bars), and 7 other settings over 12 months. Identical signal / no-signal on every bar, prices within one point, the same time exit, the same kind of reason. Zero differences | The MQL5 engine (`Test_Parity` on 14.6 recorded months; `DecisionDump` + `tools.parity.compare` on the terminal's own history) |
| 3 Risk and entry | `Risk`, `Entry`, `News` | Mirror against the reference: 73 sizing cases, 34 loss-limit cases with deposits, withdrawals and unknown entry equities, 40 adaptive-risk cases, 44 entry-check cases, one for each check of EA-FR-19 at its boundary | The MQL5 code (`Test_Risk`); `Entry::Decide` end to end and the news calendar, which read the terminal |
| 4 Orders and state | `Orders`, `State`, `Journal`, Auto in the tester | Compiles. Static checks: one file sends orders, and its open request always sets SL and TP; orders are reached only through `Entry::Decide`. Read by the independent reviewer (above) | **Everything at run time**: a tester run that opens and closes trades, SL/TP on every order, the simulated restart (`DevRestartMinutes`), the visual run (owner step) |
| 5 Management and paper | `Manage`, `Paper` (in `Trader`), Watch | Mirror: all 80 recorded management cases, exact exit second, price, label and excursions | The MQL5 code (`Test_Manage`); "paper results equal tester results on the same period" (needs two tester runs) |
| 6 Engine E2 | `Zones` (order block) | Mirror against the reference: the preset over the whole recorded history and 3 other settings over 12 months. Zero differences | The MQL5 engine (`Test_Parity`) |
| 7 Panel and notifications | `Panel`, `Notify`, modes, approvals, switches, report | Compiles against the standard Controls library; its use of the dialog classes was checked against their source by the reviewer | **Everything**: layout, clicks, every mode change and approval path on a demo chart (owner step) |
| 8 Validation | Tester automation, walk-forward, gate table | Gate arithmetic, walk-forward windows, `.ini` and `.set` files: tested with `pytest`. `docs/validation.md` has the three tables, all rows open | `tools/tester/run.py` has never started a real terminal. No tester run exists. The optimisation step of the walk-forward is done by hand in MetaTrader. The 8-week forward test has not started |
| 9 Licence and packaging | `Licence`, licence server, install guide, risk disclosure | Server: ok, expired, revoked, unknown key, login limit, binding, admin flows (95 tests). The EA's signature check: mirror against `cryptography`, and a signature made by the server's own code verifies. The key converter refuses a private key | The EA's licence paths in a terminal (trial, valid, expired, offline grace, `WebRequest`); Docker, Caddy and a live Postgres were never started; the guide was not followed on a clean Windows or Mac; the risk disclosure has not been seen by a lawyer |
| 10 Beta | 3 to 5 demo users | | Not started (owner) |
| 11 Sale | Website, payment, 1.0 | Static site built; no profit claim on any page; every placeholder listed in `site/README.md` | Legal items of PRD 12; pricing; payment; no preset through the gate |

## Owner steps, in order

Steps 1 to 4 place no order. Steps 5 and 6 place **demo** orders and are yours alone (CLAUDE.md).

1. **Run the MQL5 tests.** `scripts/compile.sh`, `.venv/bin/python -m tools.fixtures mql5`,
   `scripts/install_to_mt5.sh`; in MetaTrader drag **Scripts -> Neke -> Test_All** onto any chart; then
   `scripts/collect_mt5_output.sh` and `.venv/bin/pytest tests/test_mql5_results.py`. Expected: six suites, all
   PASS. A failure here is a slip in the MQL5 text that the mirror does not share: fix the `.mqh`, not the test.
2. **Parity on your terminal's own bars.** Run the script **DecisionDump** (AllEngines on), collect, then
   `.venv/bin/python -m tools.parity.compare out/mt5/dump`.
3. **A tester run that trades** (Phase 4). Close MetaTrader, then for example
   `.venv/bin/python -m tools.tester.run --symbol XAUUSDm --period M5 --from 2026-06-01 --to 2026-09-01
   --set mql5/Presets/Neke/exness-standard.set --input E1U_Enable=true --input InpDevRestartMinutes=240
   --out out/tester/smoke`. Check in `out/tester/smoke`: `orders.csv` has SL and TP on every open, `trades.csv`
   has closed trades, and the terminal's tester log has no "SIMULATED RESTART MISMATCH".
4. **Watch a visual run once** (Phase 4): the same test in MetaTrader's tester with "Visual mode" ticked. The
   panel shows; its buttons do not work in the tester.
5. **Demo chart** (Phase 7): attach the EA to a demo chart; try each mode; in Approve, approve one signal and
   reject one; switch an engine off and on; click Close all (two clicks) and Report; restart MetaTrader with a
   trade open and check that the panel shows it again.
6. **Validation** (Phase 8): `docs/validation.md`, then the 8-week demo forward test.

## Known gaps and judgement calls

- The build decisions that read or differ from a requirement are listed in PRD section 16.
- `Engines/TrendPullback.mqh` (E4) and supply/demand (E3) are not built: the PRD defers them until they pass the
  gate.
- The walk-forward's optimisation step is manual; `tools/tester/walkforward.py` prints the plan and writes the
  optimiser's range files.
- The report's period is an input (`ReportDays`), not a date picker on the panel.
- The panel shows every engine-symbol pair (at most 8), 3 open trades and 2 pending approvals; further trades
  and approvals exist but are not listed.
- The EA's clock for timed exits is the computer's (through MetaTrader's server-time estimate). A computer clock
  that is minutes wrong moves timed exits by as much. The install guide asks for automatic time.
- There are two copies of the PRD: `docs/PRD.md` is the living one (it has section 16);
  `standalone-ea-PRD.md` in the root is the original as handed over and can be deleted.
