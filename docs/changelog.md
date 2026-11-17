# Changelog

Every release has an entry (EA-FR-55). The version is `NK_VERSION` in `mql5/Include/Neke/Types.mqh` and is shown
in the panel's title. The state file format is `NK_STATE_VERSION`; a newer EA reads an older file.

## 0.9.0 (2026-11-17), not released

The first build of the EA from the PRD. Compiled; its logic checked against the old Python bot through a Python
mirror; **not yet run in MetaTrader** (see `docs/verification.md`).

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
