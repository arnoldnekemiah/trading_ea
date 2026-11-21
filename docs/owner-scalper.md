# The owner's overlap scalper (engine E6, owner build only)

For the owner's own demo account. It is not part of the product: the customer EA, its presets and the package do
not contain it (PRD 7.2 E6, section 16 B34). **It failed the validation gate.** Expect it to be about flat or to
lose a little. On a demo account that costs nothing, and the demo shows whether real fills match the tests.

## What it does

From New York's open to London's close, it trades gold on 5-minute bars, in the direction of the short-term trend,
after a dip to the 20-bar average:

- **When:** entries on bars that close after 13:00 and up to 15:45 London time. Every trade is out by 16:00
  London. In Kampala time that is entries 16:05 to 18:45, out by 19:00, from late October to late March, and one
  hour earlier (15:05 to 17:45, out by 18:00) from late March to late October.
- **Entry (rule Pullback):** EMA(20) above EMA(50) and the price above EMA(50) (sells: the other way round); one
  of the last 3 bars came within 0.2 ATR of EMA(20); the bar closes up, above EMA(20) and above the previous bar's
  high.
- **Stop:** 0.2 ATR beyond the low (high) of those 3 bars, and only when that is 0.5 to 2 ATR from the price.
- **Target:** 1R (as far as the stop). **Time exit:** 60 minutes after the entry, or 16:00 London if sooner.
- **How many:** at most 4 trades a day, on its own count, so it never uses up another engine's turn, and one open
  trade at a time with the standard preset. No trade while the spread is over 25% of the stop.

Every order carries its stop and target at the broker. Its size comes from the risk settings, as for every engine.

## Build and install it

```sh
scripts/compile.sh      # also builds build/ex5/NeketraderEA_Owner.ex5
```

1. Copy `build/ex5/NeketraderEA_Owner.ex5` into the demo terminal's `MQL5/Experts/Neke/` (or run
   `scripts/install_to_mt5.sh`, which copies both builds). The package (`python -m tools.package`) never takes it.
2. Remove the customer EA from its chart first: only one Neketrader instance runs on a terminal.
3. Attach `NeketraderEA_Owner` to any chart. In the Inputs tab load `exness-standard`, then set **E6 Enable** to
   true. The group is called "Engine E6: overlap scalper, OWNER BUILD". Use a demo balance of about 10,000 USD
   (below: on 100 USD it risks far too much a trade).
4. To judge the scalper on its own, switch the other engines off. E1U also trades gold from 13:30 UTC. In the
   tester with both on (holdout, standard preset) their daily counts stayed apart, but one open trade on gold was
   allowed: E6 lost 63 entries and E1U 41 because the other held it. Their losses together then reached the 10%
   drawdown limit on 2026-01-14, and the EA switched itself off.
5. Switch the mode to Auto on the panel, as usual.

## What the tests say

**The lab** (`docs/strategy-search.md`, fourth search) tested 8 settings of two rules on gold, EURUSD and GBPUSD
in the overlap. All lose. Gold's pullback loses least, and it is the default:

| Period | Trades | Win | Profit factor | Total R |
|---|---|---|---|---|
| Walk-forward 2024-01 to 2025-10 (out of sample) | 687 | 46% | 0.90 | -27.9 |
| Holdout 2025-10-16 to 2026-10-15 (run once) | 396 | 50% | 0.98 | -2.8 |

A Raw Spread or Zero account barely changes this: on gold a round trip costs about 0.05R, and the rule itself has
no edge. Forex in the overlap lost clearly (profit factor 0.61 to 0.68).

**The EA in the Strategy Tester** (`python -m tools.tester.scalper`, `out/scalper/report.md`): the owner build
with only E6 on, gold, Exness demo history. All four runs are clean:

- every order carried its SL and TP;
- every entry was in the overlap;
- every trade was out by 16:00 London;
- no day had more than 4 trades.

The EA trades what the lab traded: on the holdout 395 trades in both, 387 on the same bar.

| Run | Trades | Total R | End | Deepest fall | Risk a trade (median) | Switched off |
|---|---|---|---|---|---|---|
| Standard preset, 10,000 USD, 2023-01 to 2025-10 | 220 | -20.5 | 9,036.62 | 10.1% | 0.50% | 2023-08-16, by the 10% drawdown limit |
| Standard preset, 10,000 USD, holdout | 415 | +3.5 | 10,132.79 | 7.6% | 0.50% | no |
| Your low-balance preset, 100 USD, 2023-01 to 2025-10 | 111 | -22.9 | 39.89 | 62.3% | 3.5% | 2023-03-27, by the 60% limit |
| Your low-balance preset, 100 USD, holdout | 29 | -6.3 | 61.28 | 59.4% | 11.4% | 2025-11-12, by the 60% limit |

**On a 100 USD account it cannot scalp gold safely.** Gold's smallest lot (0.01) with these stops risks a median
of 11% of 100 USD (up to 18%) a trade, at up to 4 trades a day. With the low-balance preset the scalper reached the
60% drawdown limit within one month of the holdout and within three months of 2023. With the standard preset it
refuses those trades instead.

**So run it on a demo balance of about 10,000 USD with the standard preset** (a demo account can be opened with
any balance), or on a cent account. There each trade risks 0.5%, and the demo can be compared with the tester.

## Inputs

| Input | Default | What |
|---|---|---|
| E6 Enable | false | trade this engine |
| E6 Symbols | XAUUSD | gold is the cheapest symbol to scalp in the overlap |
| E6 Rule | Pullback | or Burst (it lost more in every test) |
| E6 SessionStart, EntryEnd, ExitTime | 13:00, 15:45, 16:00 | on the clock of E6 Tz (Europe/London) |
| E6 RR | 1.0 | target in multiples of the stop |
| E6 MaxHoldMinutes | 60 | out after this many minutes |
| E6 TradesPerDay | 4 | its own daily count per pair |
| E6 MinStopAtr, MaxStopAtr | 0.5, 2.0 | no trade with a stop outside this many ATR |
| E6 MaxSpreadStopFrac | 0.25 | no trade while the spread is over this share of the stop |
| E6 Magic | 270106 | the id on its orders |

The other inputs (EMA periods, touch and buffer, the burst's sizes, the optional exits) keep the values that were
tested. The optional exits (break-even, trailing, partial) are off.
