# EURUSD with bigger lots: what the tests say

Asked by the owner on 2026-12-03, after five EURUSD trades made by hand at 0.5 and 1 lot on the demo account:
trade EURUSD bigger than gold and BTCUSD, with lots of 0.5, 1 or 2, and test the EA's strategies on EURUSD at those
sizes (PRD section 16 B51 and B52). Two checks, on EA 0.13.0:

- **On paper**, from trades the engines already made: `python -m tools.tester.lots` (`out/lots/report.md`).
- **In the Strategy Tester** of the lab terminal: `python -m tools.tester.eurusd` (`out/eurusd/report.md`; model
  "1 minute OHLC", Exness demo history, leverage 1:2000, the owner's own preset from 100 USD).

## Answer, 2026-12-04

**A bigger lot does not make these strategies earn more on EURUSD. It makes the same trades win and lose more,
and from 100 USD the sizes that were asked for end the account within the first trades.**

- **Lots of 0.5, 1 and 2 belong to a balance of thousands of dollars.** On the EURUSD trades the engines made in
  the tests, one lot loses 143 USD on a usual stop and up to 697 USD on the widest. From 100 USD an account at 1
  lot is gone on the first trade in both tested periods, at 0.5 lots on the third and the second, and 2 lots cannot
  be opened at all (their margin is about 110 USD at 1:2000). One lot needs about 10,000 USD to come through both
  periods, and 20,800 USD to do it without falling more than 30%.
- **What the EA got instead is a risk % per symbol** (`RiskPerTradeBySymbol`, 0.13.0), inside its loss limits. It
  reaches those lots by itself when the balance can carry them: at 2% a trade and a usual stop, 0.5 lots at 3,500
  USD and 1 lot at 7,000 USD. There is no fixed-lot setting.
- **A larger % made the account stop sooner, not earn more.** EURUSD alone from 100 USD, on the preset's own
  limits: at the smallest lot the account ended at 130 and 108 USD in the two periods; at 5% a trade at 52 and 74;
  at 10% at 51 and 50, after 11 and 25 trades; at 20% at 65 and 50, after 4 and 7 trades. At 10% and 20% no
  trade fitted under the 60% drawdown limit any more within weeks, in both periods, and the EA switched itself
  Off; at 2% and 5% that happened in the first period.
- **At this balance the setting changes little below 5%.** The smallest lot, 0.01, already risks about 1.4% of 100
  USD on a usual EURUSD trade and up to 6% on the widest stop.
- **In the owner's whole preset EURUSD hardly gets to trade, whatever its number.** Gold and BTCUSD took 153 of
  the 177 trades of the first period and 114 of the 121 of the second; the EA was Off within nine and three
  months at about half the starting balance, and EURUSD had traded 9 times and once. With `EURUSD=2` it traded 8
  times and once, with `EURUSD=5` 6 times and not at all: a larger trade fits the room that is left less often.
  A larger number does not put EURUSD in front. What decides the account is the smallest lot of gold and BTCUSD,
  which risked 1.4 to 9% a trade on the demo this week, against 0.9% for the one EURUSD trade.
- **The scalper loses on EURUSD too.** E6 as built, in the tester: 2,898 trades at every hour with a profit factor
  of 0.71, 1,026 in the London-New York overlap with 0.78, and the same in the holdout (0.67 and 0.76).
- **The five trades by hand were five pips from the whole account.** With 2 lots open on about 103 USD a pip was
  20 USD. At that time of day EURUSD moves 5 pips or more against a position within five minutes one time in 25.

The reason is the one every check so far has found: no engine has an edge that is proven after its costs. E1L on
EURUSD is the nearest (it made pips in both periods), and it does not pass the gate of PRD 9.3. A size multiplies
the result it is given.

**What follows from it, for the owner to decide:**

1. Leave `RiskPerTradeBySymbol` empty at the present balance. It is there for a larger one: from about 1,000 USD
   `EURUSD=1` or `EURUSD=2` beside 0.5% for gold and BTCUSD is the difference that was asked for.
2. If EURUSD is to come first on the demo, the tests point at fewer gold and BTCUSD trades, not at a bigger EURUSD
   number: EURUSD alone at the smallest lot is the one variant here that ended above its start in both periods.
   That is two periods of an unproven record, not a promise; the demo forward test is the place to find out.
3. No scalping on EURUSD with E6: it loses there at every hour that was tested.

## The five trades of 3 December

The owner's phone screenshots, matched to the demo account's journal (477453989). Times are UTC.

| Closed | Trade | Pips | Result |
|---|---|---|---|
| 18:16:10 | sell 0.50 lots, 1.08134 to 1.08118 | +1.6 | +8.00 USD |
| 18:16:10 | sell 1.00 lot, 1.08130 to 1.08118 | +1.2 | +12.00 USD |
| 18:23:04 | buy 1.00 lot, 1.08139 to 1.08137 | -0.2 | -2.00 USD |
| 18:24:53 | sell 1.00 lot, 1.08131 to 1.08121 | +1.0 | +10.00 USD |
| 18:24:53 | sell 1.00 lot, 1.08131 to 1.08121 | +1.0 | +10.00 USD |

Together +38.00 USD. (The 37.19 on the phone includes the EA's own EURUSD trade of that morning, -0.81 USD.)

- The balance before them was 84.91 USD. With 1.5 lots open at 18:16 a pip was 15 USD: 5.7 pips the wrong way
  was the whole account. With 2.0 lots open at 18:24, on about 103 USD, it was 5.1 pips.
- EURUSD moves that far often. In the last year of one-minute bars, between 17:00 and 20:00 UTC, the price went 5
  pips or more against a position within 5 minutes 4.0% of the time (1 time in 25), within 10 minutes 8.8% and
  within 30 minutes 23.8%. Between 13:00 and 17:00 UTC, when London and New York are both open, 10.7%, 22.1% and
  45.0%.
- The wins were 1.0 to 1.6 pips with the spread at 0.6: for each of them the price had to move its pips and the
  spread on top. Four wins out of five in nine minutes do not measure anything.
- The EA cannot trade this way. Each of its orders carries a stop, and it does not open a trade whose stop would
  lose more than the day's limit: at 2 lots a stop of 5 pips is 100 USD.

## Part 1: the trades we have, at each size

`python -m tools.tester.lots` (`out/lots/report.md`). No backtest is run again: the EURUSD trades of E1L, E2 and
E3 are the hours study's Strategy Tester journals (10,000 USD, 0.5% a trade, one engine a run, "1 minute OHLC",
both periods), and E6's are the research lab's of the fourth search (choosing period). Each trade is brought to
one lot, and an account is walked through them. One pip of EURUSD is 10 USD on 1 lot and 0.10 USD on 0.01 lots.

### The trades

| Trades of | Period | Trades | Won | Profit factor at one fixed lot | Net pips | Net pips, stops filled 1 pip worse | Stop in pips: median (smallest to largest) | Longest losing run |
|---|---|---|---|---|---|---|---|---|
| E1L | choosing, 2023-01 to 2025-10 | 241 | 42% | 1.12 | +302 | +176 | 17.6 (5.7 to 69.7) | 11 |
| E1L | holdout, 2025-10 to 2026-11 | 71 | 48% | 1.36 | +189 | +159 | 16.2 (6.1 to 51.9) | 7 |
| E2 | choosing | 58 | 33% | 0.99 | -5 | -44 | 9.4 (3.2 to 32.3) | 9 |
| E2 | holdout | 25 | 28% | 0.83 | -22 | -40 | 6.4 (2.0 to 17.7) | 5 |
| E3 | choosing | 72 | 39% | 0.90 | -50 | -89 | 11.4 (4.0 to 37.3) | 7 |
| E3 | holdout | 13 | 15% | 0.20 | -80 | -91 | 8.6 (4.9 to 21.8) | 5 |
| E1L + E2 + E3 | choosing | 371 | 40% | 1.07 | +247 | +43 | 14.6 (3.2 to 69.7) | 15 |
| E1L + E2 + E3 | holdout | 109 | 39% | 1.11 | +87 | +28 | 13.6 (2.0 to 51.9) | 9 |
| E6, the scalper (research lab) | choosing | 1018 | 43% | 0.74 | -1,262 | -1,748 | 8.5 (3.5 to 47.7) | 8 |

The profit factor is money won over money lost; below 1 loses. Here it is at one fixed lot for every trade, so it
differs from the hours study's (1.05 and 1.23 for E1L), which sized each trade at 0.5% of the balance.

- Only E1L makes pips on EURUSD in both periods, and it does not pass the gate of PRD 9.3 (a profit factor of at
  least 1.3 and a result that is not luck, on at least 100 trades).
- The three engines together make 247 and 87 pips in 371 and 109 trades: under 1 pip a trade. **With every stop
  filled one pip worse than its price, 43 and 28 pips are left.** The tester fills a stop exactly; a broker does
  not always, and less so on a large order in a fast market.
- E6 loses 1.24 pips a trade on EURUSD, about the spread and the slippage of a round trip.

### What one loss costs

| Lots | A usual loss of E1L, E2, E3 (the median stop, 14.3 pips) | Their largest stop (69.7 pips) | A usual loss of E6 (8.5 pips) |
|---|---|---|---|
| 0.01 | 1.43 USD | 6.97 USD | 0.85 USD |
| 0.05 | 7.15 USD | 34.85 USD | 4.25 USD |
| 0.1 | 14.30 USD | 69.70 USD | 8.50 USD |
| 0.5 | 71.50 USD | 348 USD | 42.50 USD |
| 1 | 143 USD | 697 USD | 85 USD |
| 2 | 286 USD | 1,394 USD | 170 USD |

### A fixed lot, trade by trade (E1L + E2 + E3)

Where the account ends and its deepest fall from a high, or the trade on which it is gone. First the choosing
period, then the holdout. Margin at 1:2000 (1 lot: about 54 USD).

| Lots | From 100 USD | From 1,000 USD | From 10,000 USD |
|---|---|---|---|
| 0.01 | 125, fall 60%; 109, fall 12% | 1,025, fall 6%; 1,009, fall 1% | 10,025, fall 1%; 10,009, fall 0% |
| 0.05 | 1 USD left at trade 93; 143, fall 54% | 1,123, fall 31%; 1,043, fall 6% | 10,123, fall 3%; 10,043, fall 1% |
| 0.1 | gone on trade 10; 6 USD left at trade 29 | 1,247, fall 60%; 1,087, fall 12% | 10,247, fall 6%; 10,087, fall 1% |
| 0.5 | gone on trade 3; nothing left at trade 2 | 9 USD left at trade 93; 1,434, fall 54% | 11,234, fall 31%; 10,434, fall 6% |
| 1 | **gone on trade 1; gone on trade 1** | gone on trade 10; 58 USD left at trade 29 | 12,469, fall 60%; 10,868, fall 12% |
| 2 | cannot be opened (margin about 110 USD) | 12 USD left at trade 7; 34 USD left at trade 17 | gone on trade 161; 11,736, fall 23% |

"Gone": that trade's worst open loss reached the balance. "Left": too little remained to open the lot again.

E6's own trades, the same way (choosing period): from 100 USD the account is gone on trade 819 at 0.01 lots, on
trade 23 at 0.5 lots and on trade 2 at 1 lot; from 10,000 USD it ends at 9,874 at 0.01 lots, at 3,688 at 0.5 lots,
and is gone on trade 819 at 1 lot. A rule that loses 1.24 pips a trade loses 12.40 USD a trade at 1 lot.

### The balance a lot needs

The smallest balance at which the account comes through both periods without being gone and without falling more
than the given share from a high.

| Lots | E1L + E2 + E3: fall at most 60% | at most 30% | E1L alone: fall at most 60% | at most 30% |
|---|---|---|---|---|
| 0.01 | 100 USD | 208 USD | 63 USD | 139 USD |
| 0.05 | 502 USD | 1,041 USD | 316 USD | 695 USD |
| 0.1 | 1,004 USD | 2,081 USD | 633 USD | 1,391 USD |
| 0.5 | 5,018 USD | 10,406 USD | 3,163 USD | 6,954 USD |
| 1 | 10,037 USD | 20,812 USD | 6,325 USD | 13,909 USD |
| 2 | 20,074 USD | 41,624 USD | 12,651 USD | 27,817 USD |

These are the balances for two periods that are already known. The next one can be worse.

### A risk % a trade (E1L + E2 + E3)

What `RiskPerTradeBySymbol` does: the lot follows the balance and each trade's stop, rounded down to 0.01; under
0.01 lots the smallest lot is traded while it risks at most 10%. The loss limits are not applied here (part 2
has them). Where the account ends and its deepest fall; first the choosing period, then the holdout.

| Risk a trade | From 100 USD | From 1,000 USD | From 10,000 USD |
|---|---|---|---|
| 0.5% | 125, fall 60%; 109, fall 12% | 1,066, fall 17%; 971, fall 5% | 10,694, fall 20%; 9,810, fall 6% |
| 2% | 146, fall 63%; 102, fall 14% | 1,168, fall 58%; 903, fall 21% | 11,932, fall 59%; 9,080, fall 21% |
| 5% | 165, fall 86%; 73, fall 38% | 946, fall 90%; 683, fall 47% | 9,682, fall 91%; 6,922, fall 47% |
| 10% | 37, fall 97%; 30, fall 79% | 38, fall 99%; 316, fall 76% | 2,181, fall 99%; 3,225, fall 76% |
| 20% | 2, fall 98%; 3, fall 98% | 2, fall 100%; 21, fall 99% | 2, fall 100%; 229, fall 98% |

- From 10,000 USD the percentages are what they say: at 0.5% the account falls 20% from a high in the choosing
  period, at 2% it falls 59%, at 5% it falls 91%.
- From 100 USD, 0.5% and 2% are nearly the same account: the smallest lot already risks about 1.4% on a usual
  EURUSD trade and up to 6.8% on the widest stop, whatever the number says.
- The 2% row reaches lots of 0.63 to 0.89 from 1,000 USD and 6.5 to 9 from 10,000 USD on the narrowest stops: a
  risk % gets to the lots that were asked for, at the balance that can carry them.

## Part 2: the EA in the Strategy Tester

`python -m tools.tester.eurusd run --leverage 2000` in the lab terminal, then `report`. The variants were fixed in
PRD 16 B52 before any run. S, P and G start from 100 USD on the owner's low-balance preset: the smallest lot while
it risks at most 10%, 20% a day, 60% drawdown, no trade whose stop-out would pass a limit.

### EURUSD alone (E1L + E2 + E3)

| Variant | Period | Trades | End | Highest | Deepest fall | Worst day | Lots: median, largest | Largest risk on one trade | Last trade closed | The EA switched itself Off |
|---|---|---|---|---|---|---|---|---|---|---|
| S0: as shipped (the smallest lot) | 2023-01 to 2025-10 | 368 | 130.48 | 140.94 | 54% | -6.4% | 0.01, 0.01 | 6.2% | 2025-10-14 | no |
| S2: EURUSD=2 | 2023-01 to 2025-10 | 179 | 45.68 | 109.01 | 58% | -5.6% | 0.01, 0.04 | 6.6% | 2024-05-02 | 2024-05-02 (drawdown 58.02% of 60%: no trade fits) |
| S5: EURUSD=5 | 2023-01 to 2025-10 | 94 | 51.58 | 118.94 | 57% | -9.1% | 0.02, 0.10 | 7.2% | 2023-07-27 | 2023-07-27 (drawdown 56.52% of 60%: no trade fits) |
| S10: EURUSD=10 | 2023-01 to 2025-10 | 11 | 51.02 | 103.16 | 51% | -16.9% | 0.02, 0.11 | 9.9% | 2023-01-24 | 2023-01-24 (drawdown 50.54% of 60%: no trade fits) |
| S20: EURUSD=20 | 2023-01 to 2025-10 | 4 | 64.63 | 109.48 | 41% | -19.8% | 0.10, 0.22 | 19.8% | 2023-01-09 | 2023-01-09 (drawdown 40.97% of 60%: no trade fits) |
| S0: as shipped (the smallest lot) | 2025-10 to 2026-11 | 109 | 107.87 | 111.41 | 12% | -4.8% | 0.01, 0.02 | 5.3% | 2026-10-23 | no |
| S2: EURUSD=2 | 2025-10 to 2026-11 | 109 | 102.79 | 110.77 | 15% | -4.9% | 0.01, 0.09 | 5.3% | 2026-10-23 | no |
| S5: EURUSD=5 | 2025-10 to 2026-11 | 109 | 74.03 | 102.21 | 41% | -9.2% | 0.03, 0.18 | 7.5% | 2026-10-23 | no |
| S10: EURUSD=10 | 2025-10 to 2026-11 | 25 | 49.90 | 100.00 | 50% | -17.8% | 0.05, 0.10 | 10.0% | 2026-01-13 | 2026-01-13 (drawdown 50.06% of 60%: no trade fits) |
| S20: EURUSD=20 | 2025-10 to 2026-11 | 7 | 50.38 | 100.00 | 50% | -19.9% | 0.10, 0.13 | 19.9% | 2025-11-21 | 2025-11-21 (drawdown 49.62% of 60%: no trade fits) |

- **At the smallest lot the account came through both periods**, 100 to 130 and 100 to 108 USD, but through a
  fall of 54% in the first. E1L made that result (+37 and +18 USD); E2 was flat and E3 lost (-10 and -7 USD).
- **Every larger size met the 60% drawdown limit in the first period**, the sooner the larger: in May 2024 at 2%,
  in July 2023 at 5%, after three weeks at 10% and after one week and four trades at 20%. Two things work
  together. A larger size loses more in the same losing run (15 losses in a row in this period). And a trade must
  fit in what is left under the limit, so at 20% a trade the EA is Off as soon as less than 20% is left: at a
  drawdown of 41%. The smallest lot fell 54% in money, stayed under the limit by the EA's count, and recovered;
  the larger sizes were stopped before the recovery. That is what the limit is for, and it is why a size that is
  only a little bigger can end a long way apart.
- **In the second, kinder period** 2% ends within 5 USD of the smallest lot's account (0.01 lots on the usual
  stop either way), 5% falls 41%, and 10% and 20% are Off after 25 and 7 trades.
- A day never lost more than its 20%: the worst are -19.8% and -19.9%, at `EURUSD=20`, where one trade is the day.
- No order was refused for lack of margin and no position was closed by the broker before its stop, at 1:2000.

### The owner's whole preset

| Variant | Period | Trades | End | Highest | Deepest fall | Worst day | EURUSD: trades, result | Gold and BTCUSD trades | Last trade closed | The EA switched itself Off |
|---|---|---|---|---|---|---|---|---|---|---|
| P0: as shipped | 2023-01 to 2025-10 | 177 | 47.83 | 121.24 | 61% | -18.2% | 9, -9.38 USD | 153 | 2023-10-09 | 2023-10-09 (drawdown 59.61% of 60%: no trade fits) |
| P2: EURUSD=2 | 2023-01 to 2025-10 | 170 | 47.57 | 120.34 | 60% | -18.4% | 8, -10.05 USD | 148 | 2023-02-26 | 2023-02-26 (drawdown 59.55% of 60%: no trade fits) |
| P5: EURUSD=5 | 2023-01 to 2025-10 | 189 | 46.36 | 117.64 | 61% | -17.3% | 6, -12.45 USD | 167 | 2023-10-05 | 2023-10-05 (drawdown 59.61% of 60%: no trade fits) |
| G5: EURUSD=2, smallest lot up to 5% | 2023-01 to 2025-10 | 204 | 46.63 | 115.88 | 60% | -14.7% | 8, -14.58 USD | 182 | 2023-10-05 | 2023-10-05 (drawdown 59.60% of 60%: no trade fits) |
| P0: as shipped | 2025-10 to 2026-11 | 121 | 50.88 | 128.57 | 60% | -18.4% | 1, -1.99 USD | 114 | 2026-01-12 | 2026-01-12 (drawdown 59.59% of 60%: no trade fits) |
| P2: EURUSD=2 | 2025-10 to 2026-11 | 121 | 50.88 | 128.57 | 60% | -18.4% | 1, -1.99 USD | 114 | 2026-01-12 | 2026-01-12 (drawdown 59.59% of 60%: no trade fits) |
| P5: EURUSD=5 | 2025-10 to 2026-11 | 125 | 50.83 | 128.57 | 60% | -18.1% | 0, +0.00 USD | 116 | 2026-05-29 | 2026-05-29 (drawdown 59.56% of 60%: no trade fits) |
| G5: EURUSD=2, smallest lot up to 5% | 2025-10 to 2026-11 | 96 | 40.20 | 100.00 | 60% | -18.1% | 1, -1.99 USD | 81 | 2026-10-04 | no |

- **P0 is the preset as it runs on the demo.** In both periods the EA is Off at about half the start, after nine
  months and after three. The trades that decide it are BTCUSD's and gold's: in the first period E1U on BTCUSD
  lost 17 USD in 25 trades, E3 on gold 14 USD in 4 and E6 on BTCUSD 10 USD in 52; in the second E1U on BTCUSD
  lost 42 USD in 13 trades and E6 on BTCUSD 18 USD in 67, while E6 on gold made 15 USD in 34.
- **EURUSD's number changes almost nothing here**, because EURUSD hardly trades: its signals are refused for the
  room that is left under the drawdown limit (116 times in P0's first period, 27 in the second). `EURUSD=2` is P0
  to the cent in the second period, and in the first it reached the point where no trade fits seven months
  sooner, with nearly the same trades (170 against 177) and the same end.
- **G5 (the smallest lot only while it risks at most 5%) ends no better:** 47 and 40 USD. In the second period
  it takes 4 gold trades instead of 34, and BTCUSD's scalps lose in their place (73 trades, -33 USD).

### E6, the scalper, on EURUSD

From 10,000 USD at 0.5% a trade with the loss limits opened, as the hours study ran the other engines, so that the
result reads in R (one R is what a trade risks).

| Hours | Period | Trades | Won | Profit factor | Total R | t | R with the spread 1.5 times wider | Deepest fall at 0.5% a trade |
|---|---|---|---|---|---|---|---|---|
| Every hour | 2023-01-02 to 2025-10-15 | 2,898 | 41% | 0.71 | -483.8 | -10.00 | -728.3 | 91.5% |
| Every hour | 2025-10-16 to 2026-11-01 | 1,109 | 41% | 0.67 | -185.6 | -6.20 | -281.6 | 62.6% |
| London-New York overlap | 2023-01-02 to 2025-10-15 | 1,026 | 44% | 0.78 | -111.2 | -3.72 | -168.3 | 45.4% |
| London-New York overlap | 2025-10-16 to 2026-11-01 | 400 | 42% | 0.76 | -50.6 | -2.71 | -74.9 | 24.2% |

It was never run on EURUSD in the tester before. It agrees with the research lab's record of the same rule (686
walk-forward trades in the overlap, profit factor 0.68, -109.8R). E6 stays off EURUSD.

### A check of the setting itself

On EURUSD alone, `RiskPerTradePct` 2 and `RiskPerTradeBySymbol` EURUSD=2 took the same 109 trades with the same
results in the holdout, and the EA trades as 0.12.1 with the setting empty (`docs/verification.md`).

## What this cannot say

- **Whether any of it has an edge.** Two periods that are already known, 480 trades on EURUSD from three engines.
  The balances in "what a lot needs" are for those two periods; the next can be worse.
- **What a real stop costs at a large lot.** The tester fills a stop at its price. With every stop one pip worse,
  the three engines' 247 and 87 pips become 43 and 28.
- **The demo account's exact leverage.** It held 2 lots on about 103 USD, so it is 1:2000 or more; the tester ran
  at 1:2000. From 0.13.0 the first line the EA writes in the Experts log says the account's leverage.
- **Overlapping trades in part 1.** There the trades are taken one after another; part 2 has them as they fell.

## Found on the way

- **The tester ignored the leverage the tools asked for.** Written as `Leverage=2000` it is not read and the run
  has 1:100; written as `Leverage=1:2000` it is. Every earlier run of every study was therefore at 1:100, which is
  what was meant then; this study is the first to ask for another, and each run's own log is now checked for the
  leverage it really had. At 1:100 the low-balance preset's holdout had two gold orders refused for lack of
  margin; at 1:2000 they are opened and the account ends at 50.88 USD instead of 53.76.
- **A run that crosses midnight leaves two log files**, and the tools kept one: the run read as "did not finish".
  They are joined now; that variant was run again.
- **The first build of the setting could stand in Auto refusing every signal** when EURUSD was the only traded
  symbol: the rule that switches the EA Off under its drawdown limit asked whether a trade of any symbol's size
  still fits, gold's 0.5% included, though no gold was traded. It asks about the traded symbols now (PRD 16 B51).
  The first run of this study showed it (194 signals refused from May 2024); the runs in the table above are on
  the corrected build.
