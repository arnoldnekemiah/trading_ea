# Neketrader EA

An Expert Advisor for MetaTrader 5. Licence server: `https://trader.ikondesoft.com` (keys are issued at
`https://trader.ikondesoft.com/admin`).

Installing, using and removing the EA: `docs/install-guide.md`. What was tested and what was not:
`docs/verification.md`.

## 1. Compile it for distribution

You need MetaTrader 5 installed on this computer (on a Mac, the `MetaTrader 5.app` from metatrader5.com) and
Python 3.11 for the packaging tool.

**Once, after cloning:**

```sh
python3.11 -m venv .venv && .venv/bin/pip install -e ".[dev]"
```

**The licence key and address.** The EA trusts only answers signed by the licence server, so the server's public
key and address are compiled into it. `mql5/Include/Neke/LicenceKey.mqh` already holds them for
`https://trader.ikondesoft.com`. Make it again only if the server gets a new key pair:

```sh
.venv/bin/python -m tools.licence.gen_mqh public.pem --url https://trader.ikondesoft.com
```

`public.pem` is the server's public key (`secrets/public.pem` in the licence server project). Never put the
private key here: the tool refuses it.

**The version** shown on the EA's panel is `NK_VERSION` in `mql5/Include/Neke/Types.mqh`. Raise it and add an
entry to `docs/changelog.md` before a release.

**Compile and check:**

```sh
scripts/compile.sh          # the EA and every test script; any compiler warning fails the build
.venv/bin/pytest            # the Python tests
.venv/bin/ruff check .
```

`scripts/compile.sh` uses MetaTrader's own compiler (MetaEditor) without touching your MetaTrader installation,
and it works while MetaTrader is open. The result is `build/ex5/NeketraderEA.ex5`. On Windows use
`scripts\compile.ps1`.

It also builds `build/ex5/NeketraderEA_Owner.ex5`, the owner's own build with the overlap scalper (engine E6,
`docs/owner-scalper.md`). **Never send it to a customer.** The packaging tool below refuses it.

**Package it for customers:**

```sh
.venv/bin/python -m tools.package                # compiles the EA again, then packages it
.venv/bin/python -m tools.package --no-compile   # packages build/ex5/NeketraderEA.ex5 as it is
```

Use `--no-compile` to ship the exact file you tested. The result is `dist/NeketraderEA-<version>.zip`. Send that
zip to your customers. It holds:

| File | What |
|---|---|
| `NeketraderEA.ex5` | The EA, with the licence key and address compiled in. No source code is shipped |
| `Presets/exness-standard.set` | The normal settings: 0.5% risk a trade, loss limits 2% a day and 10% drawdown; every engine off |
| `Presets/exness-low-balance.set` | High risk: the smallest lot while it risks up to 20%, loss limits 40% a day and 60% drawdown; every engine off |
| `Install guide.html`, `Risk disclosure.html` | For the customer, from `docs/` |
| `READ ME FIRST.txt` | The install steps in short, and the licence address to allow |
| `SHA256SUMS.txt` | Checksums of the files |

The tool refuses to package when the EA has no licence key, when the address is not `https`, when the compiled
EA is older than its sources, or when a preset switches an engine on or carries a licence key. It lists any TODO
notes or missing screenshots left in the customer documents; those ship as they are written.

## 2. Which preset for which balance

Every preset arrives with all engines off, and no engine has passed our validation tests yet
(`docs/validation.md`). The table says how to size trades safely for a balance. It does not promise a profit.

| Balance | Account type | Preset | Risk a trade (0.5%) | What it can trade |
|---|---|---|---|---|
| $10 | Cent | `exness-standard` | $0.05 | Forex; about half of the BTCUSD signals; no gold |
| $20 | Cent | `exness-standard` | $0.10 | Forex and BTCUSD; almost no gold |
| $30 | Cent | `exness-standard` | $0.15 | Forex and BTCUSD; a few gold signals |
| $50 | Cent | `exness-standard` | $0.25 | Forex and BTCUSD; about half of the gold signals |
| $100 | Cent | `exness-standard` | $0.50 | Everything |
| $150 | Cent | `exness-standard` | $0.75 | Everything |
| $200 | Cent | `exness-standard` | $1.00 | Everything |
| $300 | Cent | `exness-standard` | $1.50 | Everything |
| $500 | Cent | `exness-standard` | $2.50 | Everything. On a Standard account: forex only |
| $1,000+ | Standard, or Cent if you want gold | `exness-standard` | $5.00 | Standard: forex and about half of the BTCUSD signals; gold from about $5,000 |
| $10,000 | Standard | `exness-standard` | $50.00 | Everything |

"Forex" is EURUSD, GBPUSD and USDJPY. A signal the balance cannot afford is refused, and the Experts tab says
"blocked (risk)". The figures come from what the smallest lot risked in the EA's tester runs from 2025-10 to
2026-11; they move with the market.

**`exness-low-balance`** is for one case only: a balance under about $500 on a **Standard** account, when a cent
account is not available. It trades by letting one trade risk up to 20% of the account. In the tests it lost 60%
from $100 (`docs/low-balance-check.md`). Use it only with money you can afford to lose entirely.

## 3. Cent account or Standard account

The EA never risks more than the preset allows. Whether it can trade at all depends on how small the broker's
smallest lot (0.01) is next to the balance.

| | Standard account | Cent account |
|---|---|---|
| Smallest lot risks, forex | $0.90 to $2.60 a trade | 1 to 3 cents |
| Smallest lot risks, BTCUSD | $4 to $10 | 4 to 10 cents |
| Smallest lot risks, gold | $22 to $50 | 22 to 50 cents |
| Balance for 0.5% a trade, forex | from about $500 | from about $5 |
| Balance for 0.5% a trade, BTCUSD | from about $2,000 | from about $20 |
| Balance for 0.5% a trade, gold | from about $10,000 | from about $100 |

- **Use a Cent account** for balances under about $500, and up to a few thousand dollars if gold should trade.
  Its lot is 100 times smaller and its balance is shown in cents ($10 shows as 1,000). Symbol names end in `c`
  (for example `XAUUSDc`). If the EA does not find one, set the input **SymbolMap**, for example
  `XAUUSD=XAUUSDc`.
- **Use a Standard account** from about $500 for forex, about $2,000 with BTCUSD, and about $10,000 with gold.
- **Not tested yet on a real cent account.** The figures for it come from a Strategy Tester run of the same
  numbers on a Standard account (`docs/small-accounts.md`). Exness lists its Standard Cent account for MT5 in
  certain regions only. Check that it is offered to you, and try it on a small amount first.
