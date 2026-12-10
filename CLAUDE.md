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

## Commands and conventions of this build (section added 2026-11-17; the version is `NK_VERSION` in `Types.mqh`)
- Compile: `scripts/compile.sh` (MetaEditor through the Wine of `MetaTrader 5.app`; builds in `build/MQL5/`, writes
  nothing into the MetaTrader installation, works while MetaTrader is open). Output: `build/ex5/`.
- Tests: `.venv/bin/pytest` and `.venv/bin/ruff check .`; the licence server has its own (`licence-server/README.md`).
- MQL5 cannot be run from here: scripts and the Strategy Tester need a logged-in terminal. Never copy the owner's
  saved accounts into another terminal to get one. The owner runs `Test_All` (see `docs/verification.md`).
- The mirror rule: `tools/mirror/` and `tools/licence/rsa_ref.py` repeat the pure MQL5 code statement for
  statement (clock, indicators, engines E1-E3 and E6-E8, risk, manage, licence signature). A change to one of those
  `.mqh` files is made in its mirror in the same commit; the mirror's tests against the reference must pass. E5
  (volume profile) has no mirror: it is verified in MetaTrader (Test_Parity, DecisionDump + tools.parity.compare).
- Engine E6, the scalper (PRD 7.2 E6, 16 B34-B37): part of the one EA since B36 (there is no owner build), off by
  default, failed the gate. E6 has a mirror (`OverlapScalper`) but no reference: the mirror is checked against the
  research class `tools/research/strategies.py` `OverlapScalp`, in both `Hours` modes (Always, the default; Overlap).
- MQL5 runs in the lab terminal: `scripts/lab_terminal.sh` (a portable copy under build/lab with the owner's saved
  demo login, algorithmic trading off on charts). `script Test_All`, DecisionDump and the Strategy Tester
  (`python -m tools.tester.e2e`) are allowed there; nothing in the lab attaches an EA to a live chart.
- The lab and `scripts/compile.sh` share the Wine server of the owner's own MetaTrader (one `WINEPREFIX`). Never
  kill a lab process (`terminal64.exe`, `metatester64.exe` under `build/lab`) while the owner's MetaTrader is open:
  on 2026-12-02 doing so took the shared server down and froze the owner's terminal with the EA in Auto. Let a
  run finish, or let `lab_terminal.sh` stop it at its own time limit.
- The lab runs on a demo account only: `lab_terminal.sh` refuses `script` and `tester` when the lab's own
  `config/common.ini` names a server that is not a demo one (B43), and `tools.tester.e2e.run_tester` discards a run
  whose terminal did not log "demo account". The owner's own MetaTrader is on a real account.
- The panel: `Panel.mqh` draws an `NkPanelView` (`PanelView.mqh`, pure, suite `panel` in Test_All). Its layout is
  checked on pictures: `scripts/lab_terminal.sh script PanelPreview` -> `build/lab/MQL5/Files/NekePreview/*.png`.
  Clicks cannot be tested from here; the owner checks them on a chart.
- Engines E7 (noise area, USTEC) and E8 (index dip, USTEC and US500), PRD 16 B55: off by default, in no preset
  switched on. Their mirrors (`NoiseArea`, `IndexDip` in `tools/mirror/engines.py`) are checked against the research
  code that judged the rules in B53 (`index_intraday.noise_area`, `daily_rules.dip_trades`;
  `tests/test_index_engines.py`, which needs the research store for the long checks). Their parity fixtures:
  `python -m tools.fixtures index` (needs the store). They close their own trades (`ExitNow`, label `rule`). The US
  market calendar (`NkUsShortSession`, Clock.mqh and its mirror) has no reference: checked against the exchange's
  lists and the broker's own short sessions (`tests/test_us_calendar.py`). Their forward record is a weekly lab run,
  `python -m tools.tester.indexrecord forward`; `... check` holds the EA's tester trades against the research's.
- The panel's tested records (B54): `python -m tools.pairrecord table` (from local results) writes
  `tests/fixtures/pair_record.json` and its R values; `python -m tools.pairrecord mql5` writes `PairRecord.mqh`.
  Never edit `PairRecord.mqh`.
- The live server offset (B56): from a fresh quote's own time (`TimeCurrent() - TimeGMT()`), not from
  `TimeTradeServer()`, which ran an hour ahead on 2026-12-09; live `NowUtc()` is `TimeGMT()`. No reference: hand-worked
  cases in `TestClock.mqh` and `tests/test_clock_live.py`. To look at the terminal's clocks:
  `scripts/lab_terminal.sh script ClockCheck` -> `build/lab/MQL5/Files/NekeClock/result.txt` (read-only).
- Crypto: BTCUSD only (PRD section 16 B28). Per-pair settings: `tools/pairs.py` -> `PairSettings.mqh` (B29).
- Fixtures: `python -m tools.fixtures reference` (needs the old bot) recomputes expected values;
  `python -m tools.fixtures mql5` regenerates `mql5/Scripts/Neke/cases/*.mqh` from them. Never edit a case file.
- Presets: `python -m tools.presets` writes `mql5/Presets/Neke/*.set` from the EA's own input defaults.
- Customer package: `python -m tools.package` -> `dist/NeketraderEA-<version>.zip` (the direct-sale `.ex5`, presets,
  install guide, risk disclosure). Licence server: `https://trader.ikondesoft.com` (`LicenceKey.mqh`).
- The demo forward test (PRD 9.3): `python -m tools.reports.forward --login <demo login> --since <date>` reads the
  EA's own journals in the owner's MetaTrader (read-only) and writes `out/forward/`. The owner's MetaTrader
  unticks the EA's "Allow Algo Trading" box whenever the account is changed; ticking it is the owner's step (B46).
- `EntryWithinLossLimits` (B46, off by default, on in the low-balance preset) has no reference: its cases are
  hand-worked in `TestRisk.mqh` and `tests/test_risk_limits.py`, with the same numbers. So is its second half, the
  drawdown limit that is used up before it is reached (B50, `NkDrawdownUsedUp`).
- `RiskPerTradeBySymbol` (B51, a symbol's own risk %; empty by default and in every preset) has no reference
  either: hand-worked cases in `TestRisk.mqh` and `tests/test_risk_by_symbol.py`, with the same numbers. It is read
  in `Risk.mqh` only (`NkBaseRiskPct`; `NkSmallestRiskPct` for B50, told the traded symbols once at start by
  `NkRiskTradedSymbols`). There is no fixed-lot input and none is to be added
  (PRD principle 2; what a lot does to an account: `python -m tools.tester.lots`, `docs/eurusd-lots.md`).
- A tester run's leverage is 1:100 unless a study passes `leverage=` (`hours.execute`); what the tester really
  used is read from its log (`e2e.leverage_of`), and a run at another leverage than asked for is a problem (B52).
- Rules proposed from 2026-12-09 on (B53): a published rule at its published settings, written into the PRD
  before any run, judged by the bar of PRD 9.3 (t of 3 on all the data, above zero after publication, at costs
  1.5 times higher and with the overnight charge). The eleventh search's tools: `python -m tools.research.public`
  (public daily closes; research only), `python -m tools.research.index_intraday` and
  `python -m tools.research.daily_rules` -> `out/research/eleventh/`; the answer: `docs/profitability-research.md`.
- Bars for research come from the lab: `python -m tools.research.store --sets`, then one symbol a call
  (`LAB_TIMEOUT=3600 scripts/lab_terminal.sh script ExportBars export-us500.set`), then
  `python -m tools.research.store US500m ...` -> `out/research/data/`. An export's times are used only when the
  server's UTC offset was given as an input and is the one in `store.SERVER_OFFSET_S`: on 2026-12-09 the lab read
  the offset wrong as it started and wrote every bar an hour early. The server keeps one-minute index bars from
  July 2021 only.
- What was verified and what was not: `docs/verification.md`. Build decisions: PRD section 16.
