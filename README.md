# Neketrader EA

A standalone Expert Advisor for MetaTrader 5: the trading bot rebuilt to run inside the customer's own terminal.
"Neketrader EA" is a working name. The spec and workplan are `docs/PRD.md`; the rules every coding session
follows are `CLAUDE.md`.

**Status, 2026-11-17 (version 0.9.0):** everything that can be built and checked without a logged-in MetaTrader
terminal is built and checked. The EA compiles with zero warnings. **It has not yet been run in MetaTrader**, and
no trading engine has passed the validation gate. `docs/verification.md` says exactly what was verified, what was
not, and the owner steps that remain.

## What is here

| Path | What |
|---|---|
| `mql5/Experts/Neke/NeketraderEA.mq5` | The EA (direct-sale build). `NeketraderEA_Market.mq5` is the MQL5 Market build |
| `mql5/Include/Neke/` | The modules of PRD 6.3, plus `Context`, `Trader`, `Dump`, `EngineInputs`, `LicenceKey` |
| `mql5/Scripts/Neke/` | `Test_All` and the single test suites, `DecisionDump`, `ExportBars` |
| `mql5/Presets/Neke/` | Preset per broker and account type (Exness Standard) |
| `tools/` | Python 3.11 tooling: `mirror/`, `parity/`, `tester/`, `reports/`, `licence/`, `fixtures.py`, `presets.py` |
| `tests/` | `pytest`; `fixtures/` holds recorded bars and the reference's expected values |
| `licence-server/` | FastAPI licence server for the direct-sale channel (its own README) |
| `site/` | Static website: product page, install guide, risk disclosure, purchase |
| `docs/` | PRD, install guide, risk disclosure, licence protocol, validation, verification, changelog |
| `scripts/` | `compile.sh` / `compile.ps1`, `install_to_mt5.sh`, `collect_mt5_output.sh` |

## Build and test

```sh
python3.11 -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/pytest                 # 355 tests, about 4 minutes: the slow ones run the engines over the whole recorded history
.venv/bin/ruff check .
scripts/compile.sh               # MetaEditor from the command line; any warning fails the build
```

`scripts/compile.sh` uses the MetaEditor of the MetaTrader 5 installed on this Mac, through the Wine bundled in
`MetaTrader 5.app`. It mirrors the sources and the standard library into `build/MQL5/` and compiles there, so it
writes nothing into the MetaTrader installation and works while MetaTrader is open. The `.ex5` files land in
`build/ex5/`. On Windows use `scripts/compile.ps1`.

Tests marked `reference` import the old Python bot from `~/Documents/projects/trading_bot` (set
`NEKE_REFERENCE_REPO` to move it) and are skipped where it is absent; CI then relies on the recorded fixtures.

## How the port is checked without running MetaTrader

MQL5 can only run inside a MetaTrader terminal with a logged-in account. So the logic is checked in two layers:

1. **A Python mirror** (`tools/mirror/`, `tools/licence/rsa_ref.py`) repeats the pure MQL5 code statement for
   statement: clocks, indicators, both engines, sizing and the checks before an order, the loss-limit arithmetic,
   stop management, the licence signature check. `pytest` runs the mirror against the reference bot and against
   Python's `zoneinfo` and `cryptography`. A change to one of those `.mqh` files is made in its mirror in the same
   commit.
2. **MQL5 test scripts** (`mql5/Scripts/Neke/Test_*.mq5`) run the same cases, with the same expected values, on
   the real MQL5 code inside a terminal, and compare the engines with the reference bar by bar on recorded bars.

Layer 1 has run and passes. Layer 2 is compiled and waits for a terminal (see below). What neither layer covers is
everything that touches the terminal itself: orders, positions, history, files, the panel, the timer.

## Owner steps to finish verification

Nothing in this list places an order unless it says so.

1. `scripts/compile.sh && .venv/bin/python -m tools.fixtures mql5 && scripts/install_to_mt5.sh`
   (the last one copies the compiled files into your MetaTrader data folder).
2. In MetaTrader 5: Navigator -> Scripts -> Neke -> drag **Test_All** onto any chart. It reads no market data and
   calls no trading function. The Experts tab shows each suite's result.
3. `scripts/collect_mt5_output.sh && .venv/bin/pytest tests/test_mql5_results.py`
4. Strategy Tester runs, the walk-forward and the gate tables: `docs/validation.md`.
5. The demo-chart checks of Phases 4 and 7 (these do place demo orders): `docs/verification.md`.

## Rules of this repo

`CLAUDE.md` is binding. In short: Claude never attaches the EA to a chart, switches a mode or runs anything that
places an order; every order carries SL and TP; size comes only from `Risk.mqh`; every entry goes through
`Entry::Decide`; the EA touches only positions with its own magic numbers; first attach starts in Off; no DLLs;
no network call except the licence check; no preset ships switched on unless it passed the gate.
`tests/test_repo_rules.py` checks most of these on the sources.

Commits are made only when the owner asks. Cite `EA-FR` numbers in commit messages.
