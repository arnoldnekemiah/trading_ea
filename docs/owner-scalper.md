# The owner's overlap scalper (engine E6, owner build only)

For the owner's own demo account. It is not part of the product: the customer EA, its presets and the package do
not contain it (PRD 7.2 E6, section 16 B34 and B35). **It failed the validation gate.** On gold expect it to be
about flat or to lose a little; on BTCUSD it lost clearly in every test. On a demo account that costs nothing, and
the demo shows whether real fills match the tests.

## What it does

From New York's open to London's close, it trades gold and BTCUSD on 5-minute bars, in the direction of the
short-term trend, after a dip to the 20-bar average:

- **When:** entries on bars that close after 13:00 and up to 15:45 London time. Every trade is out by 16:00
  London. In Kampala time that is entries 16:05 to 18:45, out by 19:00, from late October to late March, and one
  hour earlier (15:05 to 17:45, out by 18:00) from late March to late October. **Monday to Friday only**: BTCUSD
  trades at weekends, but the overlap does not exist then.
- **Entry (rule Pullback):** EMA(20) above EMA(50) and the price above EMA(50) (sells: the other way round); one
  of the last 3 bars came within 0.2 ATR of EMA(20); the bar closes up, above EMA(20) and above the previous bar's
  high.
- **Stop:** 0.2 ATR beyond the low (high) of those 3 bars, and only when that is 0.5 to 2 ATR from the price.
- **Target:** 1R (as far as the stop). **Time exit:** 60 minutes after the entry, or 16:00 London if sooner.
- **How many:** at most 4 trades a day on each symbol, on its own count, so it never uses up another engine's turn,
  and one open trade a symbol at a time with the standard preset. No trade while the spread is over 25% of the
  stop.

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
4. To judge the scalper on its own, switch the other engines off. E1U also trades gold and BTCUSD (your preset
   has it on both) from 13:30 UTC, and only one trade a symbol may be open. In the tester with E1U and E6 both on
   gold (holdout, standard preset) their daily counts stayed apart, but E6 lost 63 entries and E1U 41 because the
   other held the open slot. With your whole preset and E6 on both symbols the EA runs 17 engine-symbol pairs:
   the owner build allows 18 (the customer EA 16), and in the tester it started with all 17.
5. Switch the mode to Auto on the panel, as usual.

## What the tests say

**The lab** (`docs/strategy-search.md`, fourth search) tested 8 settings of two rules on gold, EURUSD, GBPUSD and
BTCUSD in the overlap. All lose. Gold's pullback loses least, and it is the default on both symbols:

| Symbol | Period | Trades | Win | Profit factor | Total R |
|---|---|---|---|---|---|
| Gold | Walk-forward 2024-01 to 2025-10 (out of sample) | 687 | 46% | 0.90 | -27.9 |
| Gold | Holdout 2025-10-16 to 2026-10-15 (run once) | 396 | 50% | 0.98 | -2.8 |
| BTCUSD | Walk-forward 2024-01 to 2025-10 (out of sample) | 921 | 39% | 0.83 | -87.0 |
| BTCUSD | Holdout 2025-10-16 to 2026-10-15 (run once) | 399 | 47% | 0.83 | -33.9 |

On gold a round trip costs about 0.05R, and the rule itself has no edge. BTCUSD costs more and loses more; a Raw
Spread or Zero account halves its loss but leaves it below zero. Forex in the overlap lost clearly (profit factor
0.61 to 0.68).

**The EA in the Strategy Tester** (`python -m tools.tester.scalper`, `out/scalper/report.md`): the owner build,
Exness demo history. Every run is clean:

- every order carried its SL and TP;
- every entry was in the overlap on a weekday;
- every trade was out by 16:00 London;
- no symbol had more than 4 trades on a day.

The EA trades what the lab traded: on the holdout 387 of 395 gold trades and 152 of 152 BTCUSD trades entered on the
same bar in both.

| Run | E6 on | Trades | Total R | End | Deepest fall | Risk a trade (median) | Switched off |
|---|---|---|---|---|---|---|---|
| Standard preset, 10,000 USD, 2023-01 to 2025-10 | gold | 220 | -20.5 | 9,036.62 | 10.1% | 0.50% | 2023-08-16, by the 10% drawdown limit |
| Standard preset, 10,000 USD, holdout | gold | 415 | +3.5 | 10,132.79 | 7.6% | 0.50% | no |
| Standard preset, 10,000 USD, 2023-01 to 2025-10 | BTCUSD | 81 | -21.1 | 9,003.51 | 10.2% | 0.50% | 2023-04-13, by the 10% drawdown limit |
| Standard preset, 10,000 USD, holdout | BTCUSD | 155 | -21.9 | 8,959.41 | 10.4% | 0.50% | 2026-02-23, by the 10% drawdown limit |
| Standard preset, 10,000 USD, holdout | **both (the default)** | 152 | -22.3 (gold -11.4, BTCUSD -10.9) | 9,008.72 | 9.9% | 0.50% | 2025-12-24, by the 10% drawdown limit |
| Your low-balance preset, 100 USD, 2023-01 to 2025-10 | gold | 111 | -22.9 | 39.89 | 62.3% | 3.5% | 2023-03-27, by the 60% limit |
| Your low-balance preset, 100 USD, holdout | gold | 29 | -6.3 | 61.28 | 59.4% | 11.4% | 2025-11-12, by the 60% limit |
| Your low-balance preset, 100 USD, holdout | both | 62 | -7.8 | 58.87 | 60.2% | 6.4% | 2025-11-12, by the 60% limit |
| Your whole preset (all its engines) and E6 on both, 100 USD, holdout | both | 254 in all, 83 of them E6 | | 98.70 | 69.9% | | 2025-11-21, by the 60% limit |

**With both symbols on, the scalper reached the 10% drawdown limit within ten weeks of the holdout** on the
standard preset. Gold alone was about flat over the same year. If you want the scalper to run for longer than a
few weeks on the demo, run it on gold only (`E6 Symbols` = `XAUUSD`).

**On a 100 USD account it cannot scalp safely.** Gold's smallest lot (0.01) with these stops risks a median of 11%
of 100 USD (up to 18%) a trade; BTCUSD's a median of 5% (up to 9%). With the low-balance preset the scalper reached the 60% drawdown
limit within one month of the holdout. With the standard preset it refuses those trades instead.

**So run it on a demo balance of about 10,000 USD with the standard preset** (a demo account can be opened with
any balance), or on a cent account. There each trade risks 0.5%, and the demo can be compared with the tester.

## Inputs

| Input | Default | What |
|---|---|---|
| E6 Enable | false | trade this engine |
| E6 Symbols | XAUUSD,BTCUSD | gold is the cheapest symbol to scalp in the overlap; BTCUSD on the owner's request. `XAUUSD` alone trades gold only |
| E6 Rule | Pullback | or Burst (it lost more in every test) |
| E6 SessionStart, EntryEnd, ExitTime | 13:00, 15:45, 16:00 | on the clock of E6 Tz (Europe/London) |
| E6 RR | 1.0 | target in multiples of the stop |
| E6 MaxHoldMinutes | 60 | out after this many minutes |
| E6 TradesPerDay | 4 | its own daily count per symbol |
| E6 MinStopAtr, MaxStopAtr | 0.5, 2.0 | no trade with a stop outside this many ATR |
| E6 MaxSpreadStopFrac | 0.25 | no trade while the spread is over this share of the stop |
| E6 Magic | 270106 | the id on its orders |

The other inputs (EMA periods, touch and buffer, the burst's sizes, the optional exits) keep the values that were
tested. The optional exits (break-even, trailing, partial) are off.
