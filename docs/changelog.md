# Changelog

Every release has an entry (EA-FR-55). The version is `NK_VERSION` in `mql5/Include/Neke/Types.mqh` and is shown
in the panel's title. The state file format is `NK_STATE_VERSION`; a newer EA reads an older file.

## 0.9.1 (2026-11-20), not released

Fixes from the first two days of use on a demo account and one evening on a real account. No trading rule
changed: no engine, no risk rule and no preset is different from 0.9.0.

Fixed:

- The licence check waits 15 seconds for the server (was 5): a licence server that has been idle answers its
  first request slowly, and the first check on a real account failed for that reason. The message then said "the
  licence server answered HTTP 1001"; 1001 is MetaTrader's own code for a connection that failed, so it now says
  "the licence server could not be reached (MetaTrader code 1001)".
- A panel that could not be drawn stayed away until the EA was attached again, and without it the mode cannot
  be changed. The EA now removes what was half-built and tries again every 5 seconds.

Changed papers:

- `docs/validation.md` has the EA's own Strategy Tester numbers for every preset and built-in pair (all fail the
  gate; every engine stays off and experimental).
- Install guide: a new section "Why is it not trading?" (mode, hours, engines, licence, balance against the
  smallest lot, closing by hand).

Tools and checks (no change to the EA):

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
- Tools: a second search on the owner's request (`docs/strategy-search.md`, second section): the US-open
  breakout on EURUSD, GBPUSD and USDJPY, the gold US-open breakout without a target and with one trade a day
  (both through the reference's own class), and `python -m tools.research.hours_study`, which measures every
  hour and block of the day against its cost. None passed, and nothing was added to the EA.
- Tools: `python -m tools.tester.lowbalance` runs the low-balance preset and three safer variants from 100 USD in
  the Strategy Tester. Results: `docs/low-balance-check.md`.
- Tools: a scalping mode tested on the owner's request (`docs/strategy-search.md`, third section): the US-open
  breakout on gold and BTCUSD with a quick exit, priced on Exness Standard, Raw and Zero. It failed on all three
  and was not added to the EA.
- Tools: `python -m tools.tester.cent` runs the standard preset on the equivalent of a 10 USD cent account
  (owner's request: small accounts with sound risk rules). Results: `docs/small-accounts.md`.

One EA for everyone, and E6 at every hour (2026-11-22; PRD 7.2 E6, 16 B36, B37):

- E6, the scalper, is part of `NeketraderEA.ex5` (and the Market build). There is no owner build any more
  (`NeketraderEA_Owner.mq5`, `EngineInputsOwner.mqh` and the `NEKE_OWNER_BUILD` switch are gone). It arrives off;
  the shipped presets carry its inputs, off. The EA allows 18 engine-symbol pairs (was 16).
- E6 has a new input **Hours**: Always (the default: every bar, every day the symbol trades, BTCUSD at weekends
  too, out within 60 minutes) or Overlap (13:00-15:45 London, Monday to Friday, out by 16:00, as before). Its
  label is now "E6 Scalper". At every hour it lost more in the lab than in the overlap
  (`docs/strategy-search.md`, fourth search; `docs/scalper.md`).
- The packager no longer refuses `E6_` inputs; it still refuses a preset with any engine on.

Owner build (2026-11-21; PRD 7.2 E6, 16 B34; replaced by the entry above):

- `NeketraderEA_Owner.mq5` compiles the EA with engine E6, the owner's scalper for the London-New York overlap:
  gold M5, a pullback to EMA(20) in the EMA(20)/EMA(50) trend, target 1R, out within 60 minutes and by 16:00
  London, at most 4 trades a day on its own count. Off by default. It failed the gate (`docs/strategy-search.md`,
  fourth search; `docs/owner-scalper.md`). The customer EA, its presets and the package do not contain it. The
  packager refuses an owner build and any `E6_` input.
- Shared code, no change for the customer EA: an engine may have its own trades-per-day count
  (`CNkEngine.trades_per_day`, 0 = the shared count as before; `Context.mqh` and `Entry.mqh`), and the bar context
  has a second EMA array.
- Tools: the `overlap_scalp` family in `tools.research.lab` (`--owner-build` runs the holdout once for it),
  `python -m tools.tester.scalper`, E6 parity fixtures from the mirror (`python -m tools.fixtures mql5`), and the
  tester tools can run another EA file (`expert`).
- Later the same day (PRD 16 B35): E6 trades BTCUSD as well (`E6_Symbols` XAUUSD,BTCUSD), Monday to Friday only on
  the London clock (no change for gold). The owner build allows 18 engine-symbol pairs (the customer EA 16), so
  the owner's 15 pairs and E6 on two symbols start. BTCUSD failed the gate too. The packager no longer counts the
  owner-only files (`EngineInputsOwner.mqh`, `OverlapScalper.mqh`) when it checks that the customer EA is fresh.

Research only, nothing in the EA (2026-11-21): the owner's dual-mode spec (a regime filter, a trend pullback, a
band-fade scalper, pyramiding) in the lab (`spec_normal`, `spec_scalp`, `python -m tools.research.pyramid`;
`docs/dual-mode-spec.md`, `docs/strategy-search.md` fifth search).

## 0.9.0 (2026-11-17), not released

The first build of the EA from the PRD. Compiled; its logic checked against the old Python bot through a Python
mirror, then (2026-11-18) inside MetaTrader: the MQL5 test suites, bar-by-bar parity on recorded and broker bars,
and the Strategy Tester scenarios (see `docs/verification.md`).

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
