# Changelog

Every release has an entry (EA-FR-55). The version is `NK_VERSION` in `mql5/Include/Neke/Types.mqh` and is shown
in the panel's title. The state file format is `NK_STATE_VERSION`; a newer EA reads an older file.

## 0.9.0 (2026-11-17), not released

The first build of the EA from the PRD. Compiled; its logic checked against the old Python bot through a Python
mirror, then (2026-11-18) inside MetaTrader: the MQL5 test suites, bar-by-bar parity on recorded and broker bars,
and the Strategy Tester scenarios (see `docs/verification.md`).

Added 2026-11-20:

- Tools: `python -m tools.tester.hours` checks in the Strategy Tester whether an engine keeps its quality when it
  trades more of the forex day (owner's request): each engine-pair's current hours against blocks of new hours
  (Asia, London, New York, late New York), judged by the numbers of the PRD 9.3 gate on 2023-01 to 2025-10, then
  once on the holdout. A pair's built-in settings are typed in as inputs for these runs, after a check that both
  ways trade the same. Results: `docs/hours-check.md`. No change to the EA or its presets.
- Tools: `python -m tools.tester.basket replay` replays the owner's trades minute by minute with a rule that closes
  every trade at a collective profit or loss (owner's idea). It does not improve the results, so it was not added
  to the EA. Results: `docs/basket-check.md`.
- Tools: `python -m tools.research.lab` tests candidate strategies for the whole forex day on the old bot's
  backtester (walk-forward, the PRD 9.3 numbers, a holdout run once). Four families were tested: trend, trend
  pullback, Asian-hours fade and previous-day breakout. None passed, and none was added to the EA. Results:
  `docs/strategy-search.md`.

Added 2026-11-19:

- A second shipped preset, `exness-low-balance.set` (PRD 16 B33; owner's choice: low balances from $10, as many
  trades as the engines find, scalping included): each engine counts its own trades, 5 a day per pair, 2 open per
  pair, 8 in total; the minimum lot while it risks at most 20%; loss limits 40% a day and 60% drawdown; news pause
  15/15 minutes. Every engine off, as in every shipped preset; the install guide (section 6) states the risk.
  The owner's own copy with every engine on is written to `build/presets/` (never committed, never shipped). The
  package's READ ME FIRST.txt says what each preset is for. No change to the EA or its defaults.

Fixed 2026-11-19:

- Panel lines were cut without a sign: MetaTrader draws at most 63 characters of a chart label, and the panel's
  lines ran to 92 (the equity line lost its drawdown limit; with two columns the reasons were unreadable). Every
  line is now cut to 63 with "..." or made to fit: equity and drawdown in two labels; the engine's code (E1L, E1U,
  E2, E3, E5, as in the Inputs tab) instead of its name; with more than 6 engine-symbol pairs a wider panel (720
  instead of 600 at 96 DPI) and no bar time on the line; the reason the EA switched itself off on the red line;
  shorter confirmation messages.

Added 2026-11-18:

- Forex as the old bot traded it: EURUSD, GBPUSD and USDJPY on the engines and settings its live config and lab
  chose for each pair, from a generated table (`PairSettings.mqh`, `tools/pairs.py`; PRD 16 B29). Each
  engine-symbol pair has its own engine instance; up to 16 pairs.
- Engines E3 supply/demand and E5 volume profile, ported rule for rule; switched off by default like the others.
- Crypto: BTCUSD only (B28). Any other crypto symbol stops the start-up, and `Entry::Decide` refuses it again.
  BTCUSD trades on weekends; an entry whose time exit would cross the broker's daily rollover (swap,
  `RolloverUtc`, 21:00 UTC) is refused (`CryptoNoRolloverHold`, on by default).
- In the Strategy Tester the 1-second loop runs on ticks, not on every simulated second, and the state file is
  not written (B31).
- The licence address is compiled into the EA with the public key (B27).

- Engines: E1 range breakout (London-open and US-open presets) and E2 order block, ported rule for rule from the
  old bot. All switched off by default and labelled experimental: none has passed the gate of PRD 9.3.
- Risk: size from equity and the stop distance, never rounded up; the checks before every order; loss limits that
  count only the EA's own trades in % of the equity each was sized on; adaptive risk.
- One entry decision (`Entry::Decide`) for every engine and mode. Modes Off, Watch (paper), Approve, Auto.
- Orders with SL and TP in the same request, filling-mode fallback, bounded retries, no retry of an unknown result.
- Open-trade management per closed M1 bar: stale exit, break-even, trailing; partial take-profit and time exit
  every second. All optional rules off by default.
- State saved per account and rebuilt from the terminal after a restart; trades closed meanwhile are journaled.
- Panel, push notifications and alerts, CSV journals, HTML report.
- News blackout from MetaTrader's economic calendar (a CSV file in the Strategy Tester).
- Licence check for the direct-sale build (RSA-2048 signature verified in MQL5, no DLL); a Market build without
  any network call; demo accounts need no key.
- Tools: parity harness, test fixtures recorded from the reference, Strategy Tester run and gate report.
- State file format 1.
- Hardened after an independent review of the code that touches the terminal (2026-11-17): separate waiting times
  for a failed close, stop move and SL/TP restore, with the time exit first; a position whose stop is already
  crossed is closed instead of protected; a trade is never written off without its deals; the EA waits for the
  trade server before it starts and decides nothing while disconnected; a bar is closed by the quote clock; a
  re-attached EA starts in Off; an unusable state file is kept aside; the panel's X no longer removes the EA.
  PRD section 16, B17 to B26.
