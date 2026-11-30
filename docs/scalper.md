# Engine E6, the scalper

Part of the one EA, `NeketraderEA.ex5`, for everyone (PRD 7.2 E6, section 16 B34-B37). Like every engine it arrives
switched off. **It failed the validation gate on gold and BTCUSD.** It is there to learn from on a demo account, not
to make money: in every test it lost, and at every hour it lost much more than in the London-New York overlap.

**A search for a better rule (2026-11-27) did not find one.** 216 combinations of hours, an H1 trend filter, a
busy-market filter, larger targets, longer holds, break-even, trailing and wider stops were tested on each symbol
(`docs/strategy-search.md`, sixth search). The best the test could choose, out of sample, was about break-even
(gold -8.1R in 401 trades, BTCUSD +9.2R in 686) and below zero with a slightly wider spread. The rule was not
changed.

## What it does

On 5-minute bars of gold and BTCUSD, in the direction of the short-term trend, after a dip to the 20-bar average:

- **Entry (rule Pullback):** EMA(20) above EMA(50) and the price above EMA(50) (sells: the other way round); one
  of the last 3 bars came within 0.2 ATR of EMA(20); the bar closes up, above EMA(20) and above the previous bar's
  high.
- **Stop:** 0.2 ATR beyond the low (high) of those 3 bars, and only when that is 0.5 to 2 ATR from the price.
- **Target:** 1R (as far as the stop). **Time exit:** 60 minutes after the entry.
- **How many:** at most 4 trades a day on each symbol, on its own count, so it never uses up another engine's
  turn; up to 6 open trades a symbol with the standard preset (one until 0.9.1), never added to losing ones. No trade while the spread is over 25% of the stop.
- **When** (input **Hours**):
  - **Always** (the default): every bar, at any hour, every day the market is open. BTCUSD trades at weekends
    too; gold from Sunday night to Friday night.
  - **Overlap:** only bars closing from 13:05 to 15:45 London time, Monday to Friday, every trade out by 16:00
    London. In Kampala that is 16:05 to 18:45 (out by 19:00) from late October to late March, one hour earlier
    in summer. This is the window the rule was chosen in.

Every order carries its stop and target at the broker. Its size comes from the risk settings, as for every engine.

## Use it

1. Attach `NeketraderEA` to any chart (only one Neketrader per terminal). It starts in Off.
2. In the Inputs tab load your preset, then in the group "Engine E6: scalper" set **E6 Enable** to true. Leave
   **E6 Hours** on Always to scalp whenever the market is open, or choose Overlap.
3. Click OK, then **Auto** on the panel (it asks for a second click).

With your whole preset (15 or 16 engine-symbol pairs) and E6 on two symbols the EA runs up to 18 pairs, the most it
allows; in the tester it started with all 17 of the owner's saved preset.

E1U also trades gold and BTCUSD, and only one trade a symbol may be open: the two engines take turns. To see what
the scalper does on its own, switch the other engines off.

## What to expect

**The lab** (`docs/strategy-search.md`, fourth search), the EA's setting, Exness Standard:

| When | Symbol | Out of sample 2024-01 to 2025-10 | Holdout 2025-10-16 to 2026-10-15 |
|---|---|---|---|
| Overlap | Gold | 687 trades, profit factor 0.90, -27.9R | 396 trades, 0.98, -2.8R |
| Overlap | BTCUSD | 921 trades, 0.83, -87.0R | 399 trades, 0.83, -33.9R |
| Always | Gold | 1874 trades, 0.75, -200.4R | 1021 trades, 0.89, -50.1R |
| Always | BTCUSD | 2448 trades, 0.62, -404.6R | 1454 trades, 0.68, -262.7R |

BTCUSD at weekends alone (holdout): 414 trades, profit factor 0.51, -118.6R.

**The EA in the Strategy Tester** (`python -m tools.tester.scalper`, `out/scalper/report.md`): only E6 on, Exness
demo history. Every run is clean: every order with its SL and TP, every trade out within 60 minutes, never more
than 4 trades a day on a symbol; with Overlap every entry in the window and out by 16:00 London. The EA takes the
lab's trades (Always, BTCUSD: 16 of 16 on the same bar; Overlap, gold: 387 of 395).

| Run | Hours | Trades | Total R | End | Switched off |
|---|---|---|---|---|---|
| Standard preset, 10,000 USD, from 2023-01-02 | Always | 55 | -4.2 | 9,784.52 | 2023-01-13, by the 2% daily loss limit |
| Standard preset, 10,000 USD, from 2025-10-16 | Always | 31 | -14.4 | 9,320.37 | 2025-10-20, by the 2% daily loss limit |
| Your low-balance preset, 100 USD, from 2025-10-16 | Always | 28 | -16.9 | 37.10 | 2025-10-20, by the 60% drawdown limit |
| Your whole preset and E6, 100 USD, from 2025-10-16 | Always | 47 in all, 32 of them E6 | | 44.26 | 2025-10-20, by the 40% daily loss limit |
| Standard preset, 10,000 USD, gold, from 2025-10-16 | Overlap | 415 | +3.5 | 10,132.79 | no |

**So at every hour, expect a loss limit to switch the EA Off within days.** That is the EA protecting the account:
after a limit it stays Off until you switch it on again, and the other engines stop with it (the limits count every
engine's trades). Each time, the journal in `MQL5/Files/Neke/<account>/` keeps every trade and every decision for
the lesson.

**On 100 USD the risk a trade is large:** gold's smallest lot risks a median of about 12% of 100 USD, BTCUSD's about
5%. A demo opened with 10,000 USD and the `exness-standard` preset risks 0.5% a trade.

## Inputs

| Input | Default | What |
|---|---|---|
| E6 Enable | false | trade this engine |
| E6 Symbols | XAUUSD,BTCUSD | the symbols it scalps |
| E6 Hours | Always | Always, or Overlap (13:00-15:45 London, weekdays) |
| E6 Rule | Pullback | or Burst (it lost more in every test) |
| E6 SessionStart, EntryEnd, ExitTime | 13:00, 15:45, 16:00 | Hours Overlap only, on the clock of E6 Tz (Europe/London) |
| E6 RR | 1.0 | target in multiples of the stop |
| E6 MaxHoldMinutes | 60 | out after this many minutes (must be above 0 with Hours Always) |
| E6 TradesPerDay | 4 | its own daily count per symbol |
| E6 MinStopAtr, MaxStopAtr | 0.5, 2.0 | no trade with a stop outside this many ATR |
| E6 MaxSpreadStopFrac | 0.25 | no trade while the spread is over this share of the stop |
| E6 Magic | 270106 | the id on its orders |

The other inputs (EMA periods, touch and buffer, the burst's sizes, the optional exits) keep the values that were
tested. The optional exits (break-even, trailing, partial) are off.
