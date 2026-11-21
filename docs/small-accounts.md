# Small accounts: can 10 USD trade with sound risk rules?

Owner's request, 2026-11-21: a strategy that can trade an account as small as 10 USD with good balance
management. Checked with `python -m tools.tester.cent` (EA 0.9.1, the lab terminal's Strategy Tester, model
"1 minute OHLC").

## Answer

- **On a Standard account, no.** The smallest lot (0.01) is too big for 10 USD, and no strategy changes that.
- **On a cent account, yes for the balance management.** Every trade can be sized at 0.5% and the loss limits
  hold: in the test a 10 USD account stopped at about 9 USD instead of losing most of it.
- **It still does not make money.** No engine has an edge yet (`docs/validation.md`, `docs/strategy-search.md`).
  A cent account makes a small balance lose slowly and within limits; it does not make it grow.

## Why a Standard account cannot do it

What the smallest lot risks at the stop, from the EA's own tester trades of 2026:

| Symbol | 0.01 lot risks | Share of a 10 USD account |
|---|---|---|
| EURUSD, GBPUSD, USDJPY | 0.60 to 1.70 USD | 6% to 17% |
| XAUUSD | 12 to 25 USD | more than the whole account |

Sound risk on 10 USD is 5 to 20 cents a trade (0.5% to 2%). The smallest lot risks 5 to 100 times that. The
low-balance preset trades anyway by allowing up to 20% a trade, which is why it swings so hard
(`docs/low-balance-check.md`).

## Why a cent account can

A cent account's lot is 1/100 of a standard lot, and its balance is counted in US cents: 10 USD shows as 1,000.
So the smallest lot risks 0.6 to 1.7 cents on forex and 12 to 25 cents on gold, and the EA can size a trade to
0.5% of 10 USD.

Exness's help centre lists its Standard Cent account for MT4 and MT5, with BTCUSD on MT5 only, and says it is
available in certain regions only. The EA needs no change for it: it reads the lot size and the value of a price
step from the broker, and finds the symbol by name whatever its ending. If it picks the wrong name, set
**SymbolMap** (for example `XAUUSD=XAUUSDc`).

## The test

The lab has no cent account. A 10 USD cent account has the same numbers as a 1,000 USD Standard account (a lot
100 times smaller, a balance counted 100 times larger), so that equivalent was run: the shipped standard preset,
every engine on, both periods. Two variants, fixed before any run:

- **E:** the standard preset as shipped: 0.5% a trade, 1 trade a pair a day, loss limits 2% a day and 10% drawdown.
- **F:** E, with the smallest lot allowed while it risks at most 2.5% (gold needs that on 10 USD), and the limits
  widened to fit such a trade: 6% a day, 20% drawdown.

Money below is in USD of a 10 USD cent account (the run's figures divided by 100).

## Choosing period: 2023-01-02 to 2025-10-15

| Variant | Trades | End | Highest | Lowest | Deepest fall | Risk a trade: median, max | Refused | Switched off by a loss limit |
|---|---|---|---|---|---|---|---|---|
| E: standard preset: 0.5% a trade, limits 2% a day and 10% drawdown | 115 | 9.11 | 10.05 | 9.02 | 10.2% | 0.50%, 0.50% | 179 | 2023.02.22 (drawdown 10.08% >= limit 10%) |
| F: E, smallest lot allowed up to 2.5% risk, limits 6% a day and 20% drawdown | 1057 | 7.93 | 10.00 | 7.93 | 20.7% | 0.50%, 2.45% | 1204 | 2024.02.29 (drawdown 20.07% >= limit 20%) |

- E trades by symbol: BTCUSD 47, EURUSD 21, XAUUSD 19, USDJPY 17, GBPUSD 11
- F trades by symbol: BTCUSD 382, XAUUSD 274, EURUSD 142, GBPUSD 137, USDJPY 122

## Holdout: 2025-10-16 to 2026-11-01

| Variant | Trades | End | Highest | Lowest | Deepest fall | Risk a trade: median, max | Refused | Switched off by a loss limit |
|---|---|---|---|---|---|---|---|---|
| E: standard preset: 0.5% a trade, limits 2% a day and 10% drawdown | 113 | 8.98 | 10.00 | 8.98 | 10.2% | 0.50%, 0.50% | 405 | 2026.01.13 (drawdown 10.01% >= limit 10%) |
| F: E, smallest lot allowed up to 2.5% risk, limits 6% a day and 20% drawdown | 136 | 9.56 | 11.96 | 9.56 | 20.1% | 0.55%, 2.43% | 174 | 2025.12.09 (drawdown 20.08% >= limit 20%) |

- E trades by symbol: BTCUSD 41, GBPUSD 29, EURUSD 23, USDJPY 20
- F trades by symbol: BTCUSD 52, XAUUSD 36, GBPUSD 22, USDJPY 14, EURUSD 12


## Reading the tables

- **The risk rules did their job.** Every trade in E risked 0.50%; the largest in F was 2.45%. The deepest fall
  was 10% in E and 20% in F, which is the drawdown limit: the EA switched itself off there and stayed off.
- **With every engine on, the limit was reached within two months** in E in both periods. That is the missing
  edge again, not the sizing.
- **E trades no gold on 10 USD:** gold's smallest lot risks more than 0.5% there, so those signals are refused.
  F trades it at up to 2.45%.
- Compare the low-balance preset on a Standard account: the same engines lost 60% from 100 USD.

## What this means for the owner

1. For 10 to 50 USD customers, the honest product is the **standard preset on a cent account**, not the
   low-balance preset on a Standard account.
2. That would need its own line in the install guide and a test on a real cent account before anything is
   promised (PRD D4 has Exness Standard as the only broker preset today).
3. Growing a small account still needs an engine that passes the gate.

## Not verified

- A real cent account: its symbol names, spreads, largest lot and the contract size Exness publishes. Exness's
  help pages could not be opened from here; the facts above are from a search of its help centre.
- Whether the Standard Cent account is offered in Uganda.
- Real ticks: these runs use one-minute bars.
