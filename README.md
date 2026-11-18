# Neketrader EA

A standalone Expert Advisor for MetaTrader 5: the trading bot rebuilt to run inside the customer's own terminal.
"Neketrader EA" is a working name. The spec and workplan are `docs/PRD.md`; the rules every coding session
follows are `CLAUDE.md`.

**Status, 2026-11-18 (version 0.9.0):** built, and tested inside MetaTrader in a lab terminal: the MQL5 test
suites (22,332 checks), bar-by-bar parity with the old bot on recorded and broker bars (18 of 18), and 19 Strategy
Tester scenarios (all pass). **Not ready for sale:** no trading engine has passed the validation gate, the licence
server is not deployed, and the demo-chart, live-licence and legal steps are open. `docs/verification.md` says
exactly what was verified, what was not, and the owner steps that remain.

## What is here

| Path | What |
|---|---|
| `mql5/Experts/Neke/NeketraderEA.mq5` | The EA (direct-sale build). `NeketraderEA_Market.mq5` is the MQL5 Market build |
| `mql5/Include/Neke/` | The modules of PRD 6.3, plus `Context`, `Trader`, `Dump`, `EngineInputs`, `LicenceKey` |
| `mql5/Scripts/Neke/` | `Test_All` and the single test suites, `DecisionDump`, `ExportBars` |
| `mql5/Presets/Neke/` | Preset per broker and account type (Exness Standard) |
| `tools/` | Python 3.11 tooling: `mirror/`, `parity/`, `tester/`, `reports/`, `licence/`, `fixtures.py`, `presets.py` |
| `tests/` | `pytest`; `fixtures/` holds recorded bars and the reference's expected values |
| `licence-server/` | FastAPI licence server: the local stand-in for tests. Production: `../neketrader-licence` (Next.js + Firebase) |
| `site/` | Static website: product page, install guide, risk disclosure, purchase |
| `docs/` | PRD, install guide, risk disclosure, licence protocol, validation, verification, changelog |
| `scripts/` | `compile.sh` / `compile.ps1`, `install_to_mt5.sh`, `collect_mt5_output.sh`, `lab_terminal.sh` |

## Build and test

```sh
python3.11 -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/pytest                 # 381 tests, about 4 minutes: the slow ones run the engines over the whole recorded history
.venv/bin/ruff check .
scripts/compile.sh               # MetaEditor from the command line; any warning fails the build
```

`scripts/compile.sh` uses the MetaEditor of the MetaTrader 5 installed on this Mac, through the Wine bundled in
`MetaTrader 5.app`. It mirrors the sources and the standard library into `build/MQL5/` and compiles there, so it
writes nothing into the MetaTrader installation and works while MetaTrader is open. The `.ex5` files land in
`build/ex5/`. On Windows use `scripts/compile.ps1`.

Tests marked `reference` import the old Python bot from `~/Documents/projects/trading_bot` (set
`NEKE_REFERENCE_REPO` to move it) and are skipped where it is absent; CI then relies on the recorded fixtures.

## Testing inside MetaTrader (the lab terminal)

`scripts/lab_terminal.sh` keeps a separate, portable MetaTrader 5 under `build/lab/` that uses your saved demo
login, with algorithmic trading switched off on charts. It runs the MQL5 tests, DecisionDump and the Strategy
Tester without touching your own MetaTrader or its charts:

```sh
scripts/compile.sh && scripts/lab_terminal.sh setup
scripts/lab_terminal.sh script Test_All             # every MQL5 suite, parity on recorded bars included
.venv/bin/python -m tools.tester.e2e                 # the Strategy Tester scenarios (out/e2e/summary.md)
.venv/bin/python -m tools.licence.mt5_e2e            # the licence check over WebRequest (one owner step first)
scripts/lab_terminal.sh remove                       # deletes the lab, including the copied login
```

## How the port is checked

The logic is checked in three layers:

1. **A Python mirror** (`tools/mirror/`, `tools/licence/rsa_ref.py`) repeats the pure MQL5 code statement for
   statement: clocks, indicators, the engines E1 to E3, sizing and the checks before an order, the loss-limit
   arithmetic, stop management, the licence signature check. `pytest` runs the mirror against the reference bot
   and against Python's `zoneinfo` and `cryptography`. A change to one of those `.mqh` files is made in its mirror
   in the same commit. The volume-profile engine (E5) has no mirror.
2. **MQL5 test scripts** (`mql5/Scripts/Neke/Test_*.mq5`) run the same cases, with the same expected values, on
   the real MQL5 code inside a terminal, and compare every engine (E5 included) with the reference bar by bar on
   recorded bars; `DecisionDump` + `tools.parity.compare` do the same on the broker's own bars.
3. **The Strategy Tester** (`tools.tester.e2e`) runs the whole EA, orders, positions, management, loss limits,
   restarts and modes, on the broker's history, and audits every order and trade it produced.

All three have run in the lab terminal; `docs/verification.md` has the results. What none of them covers: the
panel's clicks, a live chart on a broker account, and the licence check against the real server.

## Owner steps to finish verification

Nothing in this list places an order unless it says so. The full list, in order, is in `docs/verification.md`.

1. The licence check over WebRequest: allow `http://127.0.0.1:18765` once in the lab terminal
   (`scripts/lab_terminal.sh open`, Tools > Options > Expert Advisors), close it, then
   `.venv/bin/python -m tools.licence.mt5_e2e`.
2. The demo-chart checks of Phases 4 and 7 (these do place demo orders).
3. The walk-forward and the gate tables (`docs/validation.md`), then the 8-week demo forward test.

## Rules of this repo

`CLAUDE.md` is binding. In short: Claude never attaches the EA to a chart, switches a mode or runs anything that
places an order; every order carries SL and TP; size comes only from `Risk.mqh`; every entry goes through
`Entry::Decide`; the EA touches only positions with its own magic numbers; first attach starts in Off; no DLLs;
no network call except the licence check; no preset ships switched on unless it passed the gate.
`tests/test_repo_rules.py` checks most of these on the sources.

Commits are made only when the owner asks. Cite `EA-FR` numbers in commit messages.
