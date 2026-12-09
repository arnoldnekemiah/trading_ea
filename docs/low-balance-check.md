# The low-balance preset: is there a safer version?

Checked with `python -m tools.tester.lowbalance` in the lab terminal's Strategy Tester (model "1 minute OHLC",
Exness demo history, the owner's own settings from 100 USD), twice:

- **2026-12-02, EA 0.12.0 and 0.12.1:** the preset as it shipped until 0.11.0 (A) against the preset the owner
  decided on that day (E; PRD section 16 B46). First part of this page.
- **2026-11-20, EA 0.9.1:** four variants, A to D, before any preset was changed. Second part, kept as it was
  written.

The two parts are not one table. Between them the EA changed: the scalper E6 joined it and is on in the owner's
settings (gold and BTCUSD), and several trades on a symbol came with their group rules (0.10.0). So variant A of
the first part is not the same test as variant A of the second.

**Every run on this page had the tester's leverage of 1:100** (found 2026-12-04: the tools wrote the leverage in a
form the tester ignores, so it kept its own). The owner's demo account has 1:2000 or more. At 1:2000 the new
preset's first period is the same to the cent; its holdout ends at 50.88 USD instead of 53.76 and the EA switches
itself Off on 2026-01-12 instead of 2026-05-29, because two gold orders that 1:100 refused for lack of margin
(21 and 23 October 2025) are opened. The reading below does not change (`docs/eurusd-lots.md`, variant P0).

## Answer, 2026-12-02

**The new preset holds a day inside its limit. It does not make the account last.**

- **The day's limit now holds.** With the old preset the worst days were -34.5% and -38.9%, and five days in the
  two periods lost more than 20%. With the new one no day lost more than 18.2%, against a limit of 20%.
- **The account still falls to the drawdown limit, only later.** Both presets lost 60% from a high in both
  periods. The old one took 16 days and 4 days; the new one 9 months and 7 months.
- **The largest risk on one trade fell from 17% to 19% of the account to under 10%**, as set.
- **The comparison found a fault in 0.12.0, fixed in 0.12.1** (PRD 16 B50). The new preset never opens a trade
  that could pass a limit, so its drawdown stopped at 59.61% and 59.68% of the 60%, where the EA does not yet
  switch itself Off. It stayed in Auto and refused every signal from then on: 26,692 of them in the two years left
  of the first period, without a trade or a message. From 0.12.1 the EA switches itself Off at that point and says
  why ("drawdown 59.61% of 60%: no trade fits").

The reason for the losses is the one every check so far has found: no engine has an edge that survives its costs.
A tighter preset loses the same share more slowly and in smaller steps.

## The old preset against the new one (EA 0.12.0; E again on 0.12.1)

| | A: as shipped until 0.11.0 | E: as shipped from 0.12.0 |
|---|---|---|
| The smallest lot is traded while it risks at most | 20% | 10% |
| Loss limit a day | 40% | 20% |
| A trade whose stop-out would pass a limit (`EntryWithinLossLimits`) | opened | refused |
| Drawdown limit | 60% | 60% |
| Open trades a pair, open risk cap, pairs | 2, none, all | 2, none, all |

Every engine is on, as in the owner's own settings; once a loss limit switches the EA off it stays off, so a run's
trade count and end balance stop there.

### Choosing period: 2023-01-02 to 2025-10-15, from 100 USD

| Variant | Trades | End | Highest | Deepest fall | Risk a trade: median, max | Worst day | Days worse than -20% | Traded until | How it ended |
|---|---|---|---|---|---|---|---|---|---|
| A | 158 | 35.51 | 110.05 | 68% | 1.6%, 17.2% | -34.5% | 2 | 2023-01-18 (16 days) | switched off: drawdown 61.64% >= limit 60% |
| E | 177 | 47.83 | 121.24 | 61% | 1.4%, 8.6% | -18.2% | 0 | 2023-10-09 (9 months) | 0.12.0: in Auto with 0.39% left of the drawdown limit, 26,692 signals refused after the last trade. 0.12.1: switched off as that trade closed: drawdown 59.61% of 60%: no trade fits |

- A trades by symbol: XAUUSD 73, BTCUSD 64, USDJPY 9, EURUSD 7, GBPUSD 5
- E trades by symbol: BTCUSD 77, XAUUSD 76, USDJPY 10, EURUSD 9, GBPUSD 5

### Holdout: 2025-10-16 to 2026-11-01, from 100 USD

| Variant | Trades | End | Highest | Deepest fall | Risk a trade: median, max | Worst day | Days worse than -20% | Traded until | How it ended |
|---|---|---|---|---|---|---|---|---|---|
| A | 36 | 37.36 | 106.58 | 65% | 3.9%, 18.6% | -38.9% | 3 | 2025-10-20 (4 days) | switched off: drawdown 60.83% >= limit 60% |
| E | 121 | 53.76 | 135.49 | 60% | 3.6%, 9.9% | -18.1% | 0 | 2026-05-29 (7 months) | 0.12.0: in Auto with 0.32% left of the drawdown limit, 4,441 signals refused after the last trade. 0.12.1: switched off as that trade closed: drawdown 59.68% of 60%: no trade fits |

- A trades by symbol: BTCUSD 25, XAUUSD 10, GBPUSD 1
- E trades by symbol: BTCUSD 79, XAUUSD 32, USDJPY 5, GBPUSD 3, EURUSD 2

`Deepest fall` is from a high of the balance to a later low, on closed trades. `Worst day` is the day's result as
the EA counts it (EA-FR-20): each trade a % of the equity it was sized on, compounded over the UTC day it closed
on. The EA's own drawdown figure counts the same way, which is why it reads 59.61% where the balance fell 60.6%.

### Reading the tables

- **What the new check refuses.** In the first period E refused 34,068 signals because their stop-out would have
  passed the drawdown limit (7,376 of them while it was still trading, the rest after its last trade), and 4,916
  because the smallest lot would have risked more than 10%. A refused 269 signals in its 16 days, none for either
  reason.
- **A trade still fits long after the first refusal.** E's first refusal for the drawdown limit came on
  2023-01-18, the day A was switched off. It then traded for nine more months, taking the trades whose risk
  still fitted (forex and small BTCUSD stops), until 0.39% was left and none did.
- **The old preset with the scalper on lasted four days of the holdout.** It lost 63 USD there in all: E6 lost 80
  USD in 28 trades (gold alone 56 USD in 10 trades, at up to 17.5% of the account a trade) and the US-open
  breakout on BTCUSD made 20. In the check of 2026-11-20, before the scalper existed, the same preset first ran
  up to 479 USD on this period. One start date is not evidence about the scalper; its own checks are in
  `docs/scalper.md` and `docs/strategy-search.md`.
- **Neither result says the new preset earns more.** It ended higher in both periods (47.83 against 35.51, and
  53.76 against 37.36) for two reasons that are not an edge: it stopped at 60% below its highest balance, where
  the old one's last losses carried it to 68% and 65% below; and its highest balance happened to be higher.

### What the fault of 0.12.0 means on a chart, and what 0.12.1 does

`EntryWithinLossLimits` refuses a signal and leaves the EA in its mode. For the day's limit that is what was
wanted: the next day starts with the whole limit again. The drawdown has no next day. Once less is left of it
than any trade risks, 0.12.0 refuses every signal for good, in Auto, with only each pair's cell and the journal
saying why. From 0.12.1: when no EA trade is open and less than one trade's own risk (`RiskPerTradePct`, 0.5% in
this preset) is left of `MaxDrawdownPct`, the limit counts as reached. The EA switches itself Off, the red line
reads `Switched off: drawdown 59.61% of 60%: no trade fits`, and Auto is refused with the same words until the
owner sets a later `DrawdownPeakSince` or a higher limit. What it does not cover: an account where the smallest
lot forces every trade well above `RiskPerTradePct` can have more than that left and still meet no signal that
fits; those signals are refused one by one, with their reason, and the EA stays on.

**Run again on 0.12.1, the same day.** Both periods took the same trades as on 0.12.0 (the trade journals are
byte for byte the same; the order journals differ only in the milliseconds a request took). In the second the
last trade closed, the EA switched itself Off: on 2023-10-09 at 07:00:20 with "drawdown 59.61% of 60%: no trade
fits", and on 2026-05-29 at 10:03:40 with "drawdown 59.68% of 60%: no trade fits". No signal was refused after
that, in either period.

## The check of 2026-11-20 (EA 0.9.1): variants A to D

Nothing in this part changed a preset: that was the owner's decision (PRD section 16 B33), taken on 2026-12-02
as variant E above. The run folder of B's choosing period was overwritten on 2026-12-02 by a run that was
started and not finished; B's figures below are the ones recorded on 2026-11-20.

### Answer then

**Lower risk makes the preset slower to lose, not safe.**

- On 2023-01 to 2025-10 all four versions lost 60% of a 100 USD account and were switched off by the drawdown
  limit. As shipped that took 16 days. With the minimum lot capped at 5% it took 7 weeks, and at 3% about 11 to
  12 months.
- On the holdout year the shipped version ran up to 479 USD, then fell 65% and was switched off at 168 USD. The
  5% and 3% versions lost 60% and were switched off. Only version D ended above 100 USD (111 USD, after falling
  to 52).
- **D's holdout result is not evidence.** Its four pairs were dropped because they lost on this same year.

The reason is the one the other checks found: the trades have no edge. A smaller size loses the same share more
slowly. What the safer versions do change is how violent a day can be: the largest risk on one trade falls from
19% of the account to 3%.

### What was compared

The owner's own settings (every engine on), 100 USD, the preset's own loss limits (40% a day, 60% drawdown). The
variants were fixed before any run:

| Variant | Minimum lot allowed while it risks at most | Open trades a pair | Open risk cap | Pairs |
|---|---|---|---|---|
| A (as shipped) | 20% | 2 | none | all |
| B | 5% | 1 | 25% | all |
| C | 3% | 1 | 25% | all |
| D | 3% | 1 | 25% | without E1L GBPUSD, E2 GBPUSD, E3 EURUSD, E3 USDJPY |

Once a loss limit switches the EA off it stays off, so a run's trade count and end balance stop there.

### Choosing period: 2023-01-02 to 2025-10-15, from 100 USD

| Variant | Trades | End | Highest | Lowest | Deepest fall | Risk a trade: median, max | Refused | Switched off by a loss limit |
|---|---|---|---|---|---|---|---|---|
| A: as shipped: minimum lot up to 20% risk, 2 open a pair | 73 | 31.88 | 100.00 | 31.88 | 68% | 3.6%, 19.0% | 8 | 2023.01.18 (drawdown 61.05% >= limit 60%) |
| B: minimum lot up to 5%, 1 open a pair, open risk 25% | 133 | 39.43 | 100.00 | 39.43 | 61% | 2.3%, 5.0% | 155 | 2023.02.22 (drawdown 60.20% >= limit 60%) |
| C: minimum lot up to 3%, 1 open a pair, open risk 25% | 541 | 43.24 | 103.56 | 41.49 | 60% | 1.8%, 3.0% | 1209 | 2023.12.01 (drawdown 60.20% >= limit 60%) |
| D: C without the four losing pairs | 506 | 40.29 | 103.71 | 40.29 | 61% | 1.7%, 3.0% | 1212 | 2023.12.31 (drawdown 60.47% >= limit 60%) |

- A trades by symbol: BTCUSD 27, XAUUSD 24, USDJPY 9, EURUSD 8, GBPUSD 5
- B trades by symbol: BTCUSD 76, EURUSD 20, USDJPY 16, XAUUSD 15, GBPUSD 6
- C trades by symbol: BTCUSD 286, USDJPY 99, EURUSD 91, GBPUSD 50, XAUUSD 15
- D trades by symbol: BTCUSD 305, USDJPY 90, EURUSD 76, XAUUSD 21, GBPUSD 14

### Holdout: 2025-10-16 to 2026-11-01, from 100 USD

| Variant | Trades | End | Highest | Lowest | Deepest fall | Risk a trade: median, max | Refused | Switched off by a loss limit |
|---|---|---|---|---|---|---|---|---|
| A: as shipped: minimum lot up to 20% risk, 2 open a pair | 325 | 167.73 | 478.80 | 97.67 | 65% | 2.6%, 18.5% | 49 | 2025.12.18 (drawdown 60.44% >= limit 60%) |
| B: minimum lot up to 5%, 1 open a pair, open risk 25% | 148 | 39.96 | 100.00 | 39.96 | 60% | 2.5%, 5.0% | 445 | 2026.01.24 (drawdown 60.06% >= limit 60%) |
| C: minimum lot up to 3%, 1 open a pair, open risk 25% | 120 | 39.31 | 100.00 | 39.31 | 61% | 2.0%, 3.0% | 707 | 2026.03.16 (drawdown 60.01% >= limit 60%) |
| D: C without the four losing pairs | 297 | 111.35 | 113.66 | 51.82 | 48% | 1.6%, 3.0% | 1506 | no |

- A trades by symbol: BTCUSD 163, XAUUSD 98, GBPUSD 28, EURUSD 19, USDJPY 17
- B trades by symbol: BTCUSD 58, GBPUSD 34, USDJPY 29, EURUSD 27
- C trades by symbol: USDJPY 39, GBPUSD 31, EURUSD 28, BTCUSD 22
- D trades by symbol: USDJPY 103, BTCUSD 100, EURUSD 81, GBPUSD 13

`Refused` counts signals the risk rules turned down (mostly: the minimum lot would risk more than the cap).
`Deepest fall` is from a high of the balance to a later low, on closed trades.


### Reading the tables

- **Gold drops out of the safer versions.** At 3% or 5% a 100 USD account cannot afford gold's smallest lot
  (15 to 25 USD at its stop), so those signals are refused: 15 to 21 gold trades in three years, none in the
  holdout. The account trades BTCUSD and the three forex pairs.
- **Most signals are refused** in C and D (1,200 to 1,500 of them). The preset then trades far less than "as many
  trades as the engines find".
- **The shipped version's 479 USD peak** came from the same thing that sank it: two trades a pair at up to 19%
  each. Two real days showed both sides (+51 USD, then -47 USD on single gold breakouts).

### Options for the owner, as they stood then

1. **Keep the preset as it is.** It does what was asked for (a small balance trades everything), and the install
   guide states the risk.
2. **Change it to C** (minimum lot up to 3%, one open trade a pair, open risk 25%). The account lasts months
   instead of weeks and no single trade can take a fifth of it. It no longer trades gold on a small balance.
3. **Lower the drawdown limit as well.** Every version ended at the 60% limit, so the limit is what decides how
   much is lost. This was not one of the variants and was not run.

None of the three makes the account grow. That needs an engine that passes the gate (`docs/validation.md`).

## Not verified

- Real ticks: these runs use one-minute bars. Fills and slippage on a small live account will differ.
- The 100 USD starting point: a 10 or 20 USD account refuses even more trades.
