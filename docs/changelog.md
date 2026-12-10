# Changelog

Every release has an entry (EA-FR-55). The version is `NK_VERSION` in `mql5/Include/Neke/Types.mqh` and is shown
in the panel's title. The state file format is `NK_STATE_VERSION`; a newer EA reads an older file.

## 0.15.0 (2026-12-09), not released

One fix (PRD 16 B56). With the clock right, the EA trades exactly as 0.14.0.

- **The server's clock is read from its quotes.** On 2026-12-09 MetaTrader's own estimate of the server's time ran an
  hour ahead of the server's quote times on the Exness demo, and the EA, which read its offset from that estimate,
  said "server time is UTC+1.0" and placed every candle an hour early: every engine traded an hour off its hours.
  The EA now takes the offset from a fresh quote's own time, and decides nothing until a quote has confirmed it (on
  an open market, a second). The Experts tab says which offset it uses and, when MetaTrader's estimate differs,
  both numbers. The start line marks an offset that is not confirmed yet.
- **A script to look at the clocks:** `ClockCheck` (read-only) writes MetaTrader's clocks side by side.

## 0.14.0 (2026-12-09), not released

Four changes to the panel (PRD 16 B54) and two new engines for US stock indices (B55), both experimental and off.
No engine of 0.13.0 changed: with E7 and E8 off the EA trades exactly as 0.13.0.

- **Results per pair.** A **Show results** button puts each engine-symbol pair's own result in its cell (the
  total R of its closed trades, green or red); the box of the pair you click says it in a line, with money and the
  paper trades. The totals are the Report's own arithmetic.
- **A warning when a trade risks more than you set.** On a small account the broker's smallest lot can risk many
  times your `RiskPerTradePct`. The pair's cell turns red and the red line names the symbol: `Risk set 0.5%;
  smallest lot: XAUUSD 9.4%, BTCUSD 3.4%`. It only shows what the risk check already decided; nothing is refused or
  allowed that was not before.
- **Tested or experimental.** The box shows each pair's record in our tests and its verdict (`tested 892: PF 1.16,
  failed the gate`; `not tested`); the Report has the same column. Every pair of 0.13.0 says "failed the gate" or
  "not tested".
- **A forward-test tracker.** New input `ForwardTestSince` (group General). The panel counts from that day and shows
  `Forward test, week 2 of 8: 14 trades, 5 of 7 pairs in range`.
- **E7 Noise area** (USTEC) and **E8 Index dip** (USTEC, US500): two published rules that held up in the eleventh
  search (PRD 16 B53), at their published settings, with no setting to change. E7 trades the New York session every
  half hour and is out by 16:00; E8 buys a two-day dip in an uptrend at the 16:00 close and holds it, overnight and
  over weekends, until the first close above its 5-day average. Every order has a stop and a target (three times the
  stop distance, which almost no tested trade reached). Off by default and in every preset; the presets now name the
  two indices and their spread caps. At the smallest lot they need about 1,800 to 3,600 USD for a trade to risk 1%.
- **New for those two:** an engine may now close its own trade when its rule says so (exit label `rule`); a US market
  holiday calendar; the forex weekend rule no longer applies to US index CFDs; their trades are not joined into group
  exits; the EA allows 24 engine-symbol pairs (was 18).

## 0.13.0 (2026-12-03), not released

One new risk setting (PRD 16 B51). No engine changed, and with the setting empty the EA trades exactly as 0.12.1.

- **A risk % for one symbol: `RiskPerTradeBySymbol`.** Until now one number, `RiskPerTradePct`, sized every trade.
  `EURUSD=1` gives EURUSD trades 1% and leaves every other symbol at `RiskPerTradePct`; `EURUSD=1,XAUUSD=0.25` sets
  two. It is not a fixed lot: the lot follows the balance and each trade's stop, never rounded up, and everything
  after it still applies to the larger size (the smallest-lot rule, `MaxOpenRiskPct`, the loss limits,
  `EntryWithinLossLimits`). The text is read strictly: the EA does not start when it cannot read it, when a
  number is above a loss limit or `MaxOpenRiskPct`, or when it names a symbol that no switched-on engine trades,
  and it says which. Empty by default and in both presets, so loading a preset empties it. The Experts log
  repeats the setting at every start.
- **Why not the fixed lots that were asked for (0.5, 1, 2 on EURUSD).** On the EURUSD trades of the tests one lot
  loses 143 USD at a usual stop and up to 697 USD at the widest. From 100 USD an account at 1 lot is gone on the
  first trade in both tested periods; 1 lot needs about 10,000 USD to come through them, and 20,800 USD to do so
  without falling more than 30%. A risk % reaches those lots by itself as the balance grows
  (`docs/eurusd-lots.md`, install guide "Another size for one symbol").
- **With `EntryWithinLossLimits` on, the EA switches itself Off under the drawdown limit when a trade of none of
  the traded symbols fits** (0.12.1's rule read `RiskPerTradePct`; it now reads the smallest risk % among the
  symbols the switched-on engines trade, each with its own number when it has one).
- **The start line of the Experts log names the account's leverage.**

## 0.12.1 (2026-12-02), not released

One fix to 0.12.0's `EntryWithinLossLimits` (PRD 16 B50). No engine changed, and nothing changes with the input off.

- **The EA no longer goes quiet just under its drawdown limit.** With `EntryWithinLossLimits` on, no trade is
  opened that could pass a limit, so the drawdown stops just short of `MaxDrawdownPct` and the EA never reached
  the point where it switches itself Off and says why. In the tests of the new low-balance preset it ended in Auto
  with 0.39% left of its 60%, and then refused every signal for two years without a message
  (`docs/low-balance-check.md`). A day's limit starts again the next day; a drawdown does not. Now, when no EA
  trade is open and less than one trade's risk (`RiskPerTradePct`) is left of the drawdown limit, the EA switches
  itself Off as it does at the limit, with the reason on the red line: `Switched off: drawdown 59.61% of 60%: no
  trade fits`. Auto is refused with the same reason until you set a later `DrawdownPeakSince` or a higher
  `MaxDrawdownPct` (install guide, "If something is wrong").

## 0.12.0 (2026-12-02), not released

The panel says when MetaTrader does not let the EA trade, and a loss limit can now be held before a trade
instead of after it (PRD 16 B46). No engine changed.

- **"Cannot trade yet" in red, with what to do.** MetaTrader unticks an EA's own "Allow Algo Trading" box when you
  change to another account. Switching the toolbar button back on is not enough, and the panel used to answer a
  click on Auto with a reason cut off after "(its ...". Now a red line says it in every mode, before you click
  anything: `Cannot trade yet: press F7 > Common > tick "Allow Algo Trading"`. The same for the toolbar button,
  a login that cannot trade and a broker that allows no EAs. A click on Auto or Approve is answered with the
  same fix. When trading is allowed again the line says to click Auto twice.
- **Long answers are no longer cut.** An answer to a click that is longer than one line takes the two lines under
  the trades, when no warning needs the first.
- **The Experts log's "What to do"** names the fix for the actual cause, not all of them at once.
- **New input `EntryWithinLossLimits` (off by default).** With it on, the EA does not open a trade whose stop-out
  would take the day's loss, the week's loss or the drawdown past its limit, counting the trades already open at
  their stops. Until now a limit was looked at only after a loss: with a limit of 40% a day, a trade risking 17%
  was opened with the day at -36%, and the day ended near -53% (the owner's real account, 1 December 2026). A
  signal refused this way is only skipped; the EA stays in its mode and takes the next one that fits.
- **The low-balance preset is tighter.** The smallest lot is traded while it risks at most 10% of the account
  (20% before), the day's loss limit is 20% (40% before), and `EntryWithinLossLimits` is on. It trades less on a
  small balance: gold is mostly refused below about 100 to 250 USD. `exness-standard.set` is unchanged apart
  from carrying the new input, switched off.
- **No decision on bars that cannot be real** (PRD 16 B48). On the first bar after the account was changed on
  2 December, MetaTrader served bars with a price near zero for three symbols, and the London breakout signalled
  on all three (EURUSD and GBPUSD "buy" with the price inside the range, BTCUSD "sell" with a stop 6,589 USD
  away). The EA was in Off, so nothing was traded. Now a pair decides nothing while a bar in its window has a
  price of zero or below, a high below its low, or a move of more than 20% of its price, or while the newest
  close is more than 20% away from the live quote. Its reason then reads "bars not ready in the terminal: ..." and
  it looks again every second. No real bar of the traded symbols comes near that (the largest in the recorded
  3.8 years is 8.4%, on BTCUSD).
- This build also contains the fix of 0.11.0's pair switch (the box stays on the pair that was switched).

## 0.11.0 (2026-11-30), not released

A new layout for the panel (PRD 16 B43). No trading rule changed.

- **A grid replaces the 18 lines of text.** One cell for each engine on each symbol, symbols down and engines
  across. A cell says its state in a word and a colour: idle (outside its hours), wait, today's count, open,
  blocked, spread, off.
- **A box beside the grid** shows the pair you clicked: its last decision in full (no more lines cut with
  "..."), today's count and its switch. Until you click one it shows the pair with the most to say.
- **Switching a pair off or on now takes two clicks**: its cell, then **Switch off** (or **Switch on**) in the box. It took one
  before. The mode line says how many pairs are switched off.
- **Equity, today's result and the drawdown are tiles.** Under the two results a bar shows how much of the
  limit is used: green, amber from half, red from four fifths.
- The mode line says "Waiting for a signal" in Approve and Auto when nothing holds the EA back. The account line
  moved to the top, beside the mode buttons, and says Demo or Real first.
- Signals waiting for Yes / No and open trades share three lines; the signals come first.
- The panel is about a tenth shorter than before with 18 pairs (376 against 422 pixels at normal size).
- **The switch stays with its pair.** In the first build of this layout, while no cell had been clicked, the box
  moved on to another pair after each click on its switch, and each further click switched off one more pair
  (six on the owner's account within a minute). Now the box stays on the pair that was switched, the button
  reads **Switch off** or **Switch on** (what a click does), and the mode line counts the pairs that are off.
- **A dead panel is cleared away.** When MetaTrader is killed instead of closed, the EA cannot remove its panel,
  and the chart keeps a frozen picture of it: under the new panel, or alone on the chart once the EA is removed
  (it looked like an old version still running, with trades that were long closed). The EA now deletes any such
  leftover before it draws its panel, and says so in the Experts tab.
- Unchanged: the second click for Auto and Close all, the X that does not remove the EA, the fold button, the
  four panel inputs, the limit of 18 pairs.

For whoever builds the EA:

- The panel draws from a plain view (`PanelView.mqh`), and its rules are unit-tested (`Test_All`, suite
  `panel`). `scripts/lab_terminal.sh script PanelPreview` draws it from sample views and saves pictures to
  `MQL5/Files/NekePreview/` in the lab.
- The lab terminal refuses to run a script or a test unless it is logged in to a demo server, and a Strategy
  Tester run whose terminal did not say "demo account" is discarded.
- A seventh strategy search (PRD 16 B44, `docs/strategy-search.md`) found nothing that passes the gate. Its best
  candidate, a grade over the engines' own signals with a capped 0.02-lot rule, is to be built next: off by
  default, experimental. It is **not** in this version.

## 0.10.0 (2026-11-23), not released

Three parts. (1) A customer's real account with an approved licence took no trades: fixed, with no trading
rule changed. (2) By the owner's decision, several positions on one symbol with group exits, on by default:
**this changes how the EA trades with its default inputs.** (3) A cleanup. The scalper search of PRD 16 B41 found
no better rule, and engine E6 is unchanged.

**Changed defaults and new rules (PRD 16 B39, B40, EA-FR-56): read this before updating.**

- `MaxOpenTradesTotal` 6 (was 4), `MaxOpenTradesPerSymbol` 6 (was 1), `MaxTradesPerSymbolPerDay` 6 (was 1),
  `MaxOpenRiskPct` 2.0 (was off). A preset saved from an older version keeps the values it carries.
- A position is added on a symbol only while the EA's open positions on that symbol and side are not in loss
  together (always on, not an input): no averaging down.
- **Group exits**, on by default (`GroupExits`): when two or more of the EA's positions are open on one symbol
  and side, a total take-profit (`GroupTakeProfitR`), a total stop-loss (`GroupStopLossR`) and a lock that moves
  the stops up (`GroupLockAtR`, `GroupLockR`), all measured in R of the group. Exits by the first two are
  labelled `group_tp` and `group_sl`. Every position keeps its own SL and TP at the broker; the lock only ever
  improves a stop. A single position on a symbol is not affected. Paper trades follow the same rules.
- The panel shows the open groups with their result and lock in its last line.
- The record behind the decision, which the owner took knowing it: fixed total exits did not improve results
  (`docs/basket-check.md`), and the second and later trades of a day lost on the most recent year
  (`docs/selected-check.md`). To trade as before, set the two per-symbol counts to 1.
- The low-balance preset keeps its own counts (2 open a pair, 8 in all, 5 a day for each engine) and has no
  open-risk cap.

**Removed (PRD 16 B42):** the EA's own DecisionDump mode with its inputs `DecisionDump`, `DumpFrom` and `DumpTo`
(the script `DecisionDump` does the same); ten helpers nothing called; the root files `standalone-ea-PRD.md` and
`settings.dat`. The Strategy Tester inputs are now in a group "Strategy Tester only" and are no longer written
into the shipped presets.

Fixed (PRD 16 B38):

- **A failed licence check no longer leaves the EA in Watch for good.** The switch to Watch for the licence used
  to replace the mode the customer had chosen, so Auto never came back, also after a restart. The chosen mode is
  now kept and returns by itself when the licence is valid. A click on Watch makes Watch the choice.
- **The licence is asked again much sooner.** A check that did not reach the server is repeated once at once
  (a server that was asleep misses the first request), then after 30 s, 1, 2, 4 and 8 minutes, then every 10
  minutes (was every 10 minutes from the start). A refusal by the server is asked again after 10 minutes (was 12
  hours), so releasing a key on the admin page reaches the customer without attaching the EA again. A missing
  WebRequest permission is looked at every 30 seconds.
- **A pasted key works.** Spaces, invisible characters and long dashes are removed and the key is upper-cased
  before it is sent; the server answered such a key with "not known" or refused the request.
- **A preset's symbol names no longer refuse the start.** `SymbolMap=XAUUSD=XAUUSDm` on an account whose gold is
  `XAUUSD` or `XAUUSDc` ended with "symbol XAUUSD was not found". The EA now searches for the broker's own name,
  as it does without a mapping, and says which one it took.

Added:

- The Experts tab says why no trade is being taken and what to do (`not trading: ... What to do: ...`), or
  `ready to trade: ...`, whenever the answer changes. A signal that arrives while the mode is Off is named there
  once a day for each engine and symbol.
- The panel's top line: "Click Auto twice to trade" in Off, "Auto returns with the licence" in a licence Watch,
  "Not trading: ..." in Auto or Approve when something else is in the way.
- The report (the panel's Report button) has a Diagnostics section: version, account, mode and the mode changes
  of this run, the licence answer with the key shown in part, the terminal's and the account's trading
  permissions, and for each engine and symbol the broker's symbol, its switch, its spread cap and its last
  decision. The licence messages name the next step (which input, which account number to release).

Changed papers: PRD 16 B38 to B42 and EA-FR-8, 19, 21, 35, 50, 53 and the new EA-FR-56; `CLAUDE.md` (the group
exits are the one exception to "optional exits default to off", by the owner's decision); the install guide's
"Why is it not trading?", its risk settings and a new part "Group exits".

Tools and checks (no change to the EA):

- Tools: a sixth strategy search (2026-11-27, PRD 16 B41), for a better scalper rule: `python -m tools.research.lab
  select --family scalp_six`, 216 settings a symbol (hours, an H1 trend filter, a busy-market filter, targets of
  1R to 2R, 60- and 120-minute holds, break-even, trailing, wider stops) on gold and BTCUSD. Out of sample the
  best the walk-forward could choose is about break-even (profit factor 0.95 on gold, 1.02 on BTCUSD) and below
  zero with the spread 1.5 times wider. It does not meet the bar set before the runs, so E6 is unchanged and the
  holdout year untouched. Results: `docs/strategy-search.md`, `docs/scalper.md`.
- Tools: every Strategy Tester tool that starts from the standard preset pins the counts its recorded runs
  used (one trade a pair a day, one open a symbol, 4 in all, no open-risk cap, no group exits:
  `tools/tester/e2e.py` `STANDARD_COUNTS`), so those checks keep meaning what their documents say. A twentieth
  scenario, `e1u-groups`, runs several positions a symbol with the group exits.
- Tools: `python -m tools.tester.groups` chooses the group exits' default values in the Strategy Tester (five
  variants on the six combinations, both periods). Results: `docs/basket-check.md`.
- Tools: `python -m tools.tester.selected` runs the six engine-pair combinations that lost in neither period of
  `docs/validation.md` together in the Strategy Tester, at four daily-trade counts, and on 100 USD (owner's
  questions of 2026-11-27). Together: profit factor 1.19 and 1.13, flattered by the selection. More trades a day
  did not pay: the second and later trades of a day lost on the holdout. `presets` writes the two tested
  configurations to `build/presets/` for the owner (never shipped). Results: `docs/selected-check.md`.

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
