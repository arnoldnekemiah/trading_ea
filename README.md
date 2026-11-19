# Neketrader EA

An Expert Advisor for MetaTrader 5. Licence server: `https://trader.ikondesoft.com` (keys are issued at
`https://trader.ikondesoft.com/admin`).

## 1. Compile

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

**Compile:**

```sh
scripts/compile.sh                                      # the EA and every test script
scripts/compile.sh mql5/Experts/Neke/NeketraderEA.mq5   # the EA only
```

It uses MetaTrader's own compiler (MetaEditor) without touching your MetaTrader installation, and it works while
MetaTrader is open. The result is `build/ex5/NeketraderEA.ex5`. Any compiler warning fails the build. On Windows
use `scripts\compile.ps1`.

The version shown on the EA's panel is `NK_VERSION` in `mql5/Include/Neke/Types.mqh`.

**Package it for customers:**

```sh
.venv/bin/python -m tools.package
```

This compiles the EA and writes `dist/NeketraderEA-<version>.zip`. Send that zip to your customers. It holds:

| File | What |
|---|---|
| `NeketraderEA.ex5` | The EA, with the licence key and address compiled in. No source code is shipped |
| `Presets/exness-standard.set` | Settings for Exness Standard accounts (symbol names, spread limits); every engine off |
| `Presets/exness-low-balance.set` | The same for small balances from $10: the minimum lot up to 20% risk, loss limits 40% a day and 60% drawdown, more trades a day; every engine off |
| `Install guide.html`, `Risk disclosure.html` | For the customer, from `docs/` |
| `READ ME FIRST.txt` | The install steps in short, and the licence address to allow |
| `SHA256SUMS.txt` | Checksums of the files |

The tool refuses to package when the EA has no licence key, when the address is not `https`, when the compiled
EA is older than its sources, or when a preset switches an engine on. It lists any TODO notes or missing
screenshots left in the customer documents; those ship as they are written.

**Issuing a licence.** Sign in at `https://trader.ikondesoft.com/admin`, issue a key (it looks like
`NK-XXXX-XXXX-XXXX-XXXX`) with an expiry date and the number of trading accounts it may run on, and send it to the
customer. The first account that checks in with the key is bound to it. To move a key to another account, remove
that activation in the admin page.

## 2. Use it in MetaTrader 5

The same steps on Windows and on a Mac. Start on a **demo account**: it needs no licence key.

**Install the files**

1. In MetaTrader 5 choose **File > Open Data Folder**.
2. Copy `NeketraderEA.ex5` into `MQL5/Experts` and the `.set` files into `MQL5/Presets`. Copy the files,
   not the package folder. (From this repository on your own Mac, `scripts/install_to_mt5.sh` copies them into
   `MQL5/Experts/Neke` and `MQL5/Presets/Neke`, with the test scripts.)
3. In the **Navigator** (View > Navigator), right-click **Expert Advisors** and choose **Refresh**.
   `NeketraderEA` appears.

**Allow it to trade**

4. **Tools > Options > Expert Advisors**: tick **Allow algorithmic trading**. Leave DLL imports off (the EA uses
   none).
5. Real accounts only, in the same window: tick **Allow WebRequest for listed URL** and add exactly
   `https://trader.ikondesoft.com` (no path, no `/` at the end). This is the only address the EA contacts.
6. The **Algo Trading** button in the toolbar must be green.

**Attach it to one chart**

7. Open any one chart. The symbol and timeframe do not matter: one copy trades all its symbols from one chart.
   A second copy on the same account refuses to start.
8. Drag **NeketraderEA** from the Navigator onto the chart.
   - **Common** tab: tick **Allow Algo Trading**.
   - **Inputs** tab: click **Load** and choose `exness-standard.set` (or `exness-low-balance.set` for a small
     balance; the install guide's section 6 says what it risks). On a real account type the key into
     **LicenceKey**. Leave **LicenceServerUrl** empty.
   - Click **OK**. The panel appears on the chart, in mode **Off**.

**Run it**

9. Every engine arrives switched off. Right-click the chart > **Expert List** > **Properties** > **Inputs**, set one
   engine's **Enable** to `true` (E1L London open, E1U US open, E2 order block, E3 supply/demand, E5 volume
   profile), and adjust its **Symbols** if needed. BTCUSD is the only crypto pair the EA trades.
10. Choose the mode on the panel:

    | Mode | What happens to a signal |
    |---|---|
    | **Off** | Nothing; it is only written to the journal |
    | **Watch** | A paper trade: no order, no money at risk |
    | **Approve** | You answer Yes or No on the panel (your phone gets a notification); no answer in 5 minutes means No |
    | **Auto** | The order is sent by itself. Choosing Auto asks for a second click |

    Start with **Watch** for some days, then **Approve** on demo, and only then decide about Auto.
11. Every order carries a stop loss and a take profit. If a loss limit is reached (2% a day, 10% drawdown by
    default) the EA switches itself to Off and stays Off until you switch it back. In every mode it keeps looking
    after the trades it opened.

**Licence behaviour:** demo accounts need no key. On a real account without a valid key the EA runs in Watch only,
and the panel says why. The EA checks the key at start and every 12 hours; it keeps working for up to 72 hours
when the server cannot be reached. An expired or revoked key stops new trades but never abandons open ones.

**Where to look:** the panel; the **Experts** tab of the Toolbox (View > Toolbox); and the journals in the data
folder under `MQL5/Files/Neke/<account number>/` (`decisions.csv`, `orders.csv`, `trades.csv`, reports).

**Updating:** close MetaTrader, replace `NeketraderEA.ex5` with the new file, start MetaTrader again. The new
version picks up the old one's saved state and open trades.

## 3. Remove it from MetaTrader 5

**Stop it on a chart** (it stays installed):

1. Right-click the chart > **Expert List**, select **NeketraderEA**, click **Remove**. Closing the chart
   removes it too. (The **X** on the panel does not remove the EA.)
2. Open positions stay open at the broker with their stop loss and take profit. While the EA is removed nothing
   closes them at their set time or moves their stops: close them yourself if you want them closed
   (Toolbox > **Trade** tab).
3. If you attach it again later it starts in **Off**, as on the first day.

**Uninstall it completely:**

1. Remove it from every chart as above.
2. **File > Open Data Folder**, then delete:
   - `MQL5/Experts/NeketraderEA.ex5` (or the folder `MQL5/Experts/Neke` if it was installed with
     `scripts/install_to_mt5.sh`, which also used `MQL5/Scripts/Neke`, `MQL5/Presets/Neke`, `MQL5/Files/NekeTest`
     and `MQL5/Profiles/Tester/neke-tester-*.set`);
   - `MQL5/Presets/exness-standard.set` and `MQL5/Presets/exness-low-balance.set`;
   - `MQL5/Files/Neke` only if you no longer need the trade journals: it also holds the saved state and the stored
     licence answer.
3. In the Navigator right-click **Expert Advisors** > **Refresh**.
4. Optional: **Tools > Options > Expert Advisors**, remove `https://trader.ikondesoft.com` from the WebRequest
   list.
5. To free the licence for another account, remove that account's activation in the admin page.
