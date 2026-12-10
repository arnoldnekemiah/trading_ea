# Neketrader EA: install guide

For MetaTrader 5 on Windows and on a Mac. You do not need to be a programmer. Allow about 15 minutes.

"Neketrader EA" is a working name. Screenshots are still to be added (marked *[screenshot]*).

> **Before you start.** Trading can lose all the money in your account. The EA does not promise a profit.
> Today none of its trading engines has passed our own validation tests: they are labelled **experimental** and
> are switched off until you switch one on. Read `risk-disclosure.md` first, and start on a demo account.

## What you need

- MetaTrader 5 for Windows or for Mac, logged in to your broker account.
- A **hedging** account (most MT5 accounts, including Exness, are). The EA refuses to start on a netting account.
- The files you received: `NeketraderEA.ex5` and the presets for your broker, for example `exness-standard.set`
  (and `exness-low-balance.set` for a small balance, section 6).
- For a real account: your licence key (it looks like `NK-XXXX-XXXX-XXXX-XXXX`). A demo account needs none.

The EA runs only while MetaTrader 5 is open on a computer. The MetaTrader phone app cannot run it.

## 1. Copy the EA into MetaTrader

1. In MetaTrader 5 choose **File -> Open Data Folder**. A folder window opens. *[screenshot]*
2. Open `MQL5`, then `Experts`. Copy `NeketraderEA.ex5` into it.
3. Go back to `MQL5`, open `Presets` (create it if it is missing) and copy the `.set` file into it.
4. In MetaTrader, find the **Navigator** panel (View -> Navigator), right-click **Expert Advisors** and choose
   **Refresh**. "NeketraderEA" appears in the list. *[screenshot]*

On a Mac the steps are the same: File -> Open Data Folder opens the folder in Finder.

## 2. Allow automated trading

1. **Tools -> Options -> Expert Advisors**: tick **Allow algorithmic trading**. Leave "Allow DLL imports"
   unticked: the EA uses no DLL.
2. Real accounts only: in the same window tick **Allow WebRequest for listed URL** and add the licence server's
   address exactly as written here, with no path and no `/` at the end: `https://trader.ikondesoft.com`. The EA
   contacts this one address to check your licence and nothing else. If you forget this step, the panel shows the
   address to add.
3. In the toolbar, the **Algo Trading** button must be green. It is the master switch: when it is off, no EA can
   trade. *[screenshot]*

## 3. Attach the EA to one chart

1. Open any one chart (the symbol and timeframe do not matter: one EA trades all its symbols from one chart).
2. Drag **NeketraderEA** from the Navigator onto the chart. A window with settings opens.
3. On the **Common** tab tick **Allow Algo Trading**.
4. On the **Inputs** tab click **Load** and choose your preset (`exness-standard.set`; for a small balance
   `exness-low-balance.set`, but read section 6 first). The preset sets your broker's symbol names and the largest
   spread the EA accepts. No preset switches an engine on.
5. Real accounts: type your licence key into **LicenceKey**. Leave **LicenceServerUrl** empty: the address is
   built into the EA.
6. Click **OK**. A panel appears on the chart. *[screenshot]*

Attach it to **one chart only**. A second copy on the same account refuses to start.

If MetaTrader has not reached your broker yet (right after a restart), the chart shows "waiting for the connection
to the trade server". The EA starts by itself once MetaTrader is connected.

## 4. The panel

| Part | What it shows |
|---|---|
| **Off / Watch / Approve / Auto** | The mode. The EA starts in **Off**. Beside the buttons: the account (demo or real) and where the news comes from |
| **Equity**, **Today**, **Drawdown** | Equity, the EA's own result today and its drawdown. Under the two results a bar shows how much of your limit is used: green, amber from half, red from four fifths |
| Mode line | The mode and, in Approve and Auto, why no trade is being taken, or "Waiting for a signal" |
| Forward-test line | Only when you set **ForwardTestSince** (group General): the week of your forward test, its trades, and how many engine-symbol pairs have an average result inside the range their tests give for that many trades |
| The grid | One cell for each engine on each symbol: symbols down, engines across (E1L, E1U, E2, E3, E5, E6, E7, E8, as in the Inputs tab). **Show results** switches the cells to each pair's own result |
| The box beside the grid | The cell you clicked: its engine and symbol, its switch (**Switch off** / **Switch on**), trades today, its last decision in full, its own result, its tested record and what its last trade size risked |
| Trades and Yes / No | A signal waiting for your answer in Approve mode, with a countdown; then each open EA trade with its stop, target and result so far in R |
| Red line | Warnings: why the EA switched itself off, a paused spread, no news data, a licence problem, a symbol whose smallest lot risks more than twice your risk setting |
| Grey line | The answer to your last click, or the open groups of positions |
| **Close all**, **Report**, **Show results** | Close every position the EA opened; write a summary of results; switch the grid between each pair's state and its result |

What a cell says:

| Cell | Meaning |
|---|---|
| **idle** (grey) | Outside the engine's hours. Nothing is wrong |
| **wait** (blue) | In its hours, no signal yet |
| **1 today** (light green) | It opened that many trades today |
| **open** (green) | It has a trade open now |
| **blocked** (red) | Its last signal was not taken, or its order failed. Click the cell to read why |
| **spread** (amber) | Entries paused: the spread is above its cap |
| **off** (dark grey) | You switched this engine off for this symbol |

To switch one engine off on one symbol, click its cell, then **Switch off** in the box; the cell then says
**off** and the mode line counts the pairs that are off. **Switch on** brings it back. Before you click any cell the box
shows the one with the most to say: an open trade first, then a blocked signal, then today's trades.

R is a trade's result divided by the amount it risked. +2R means it made twice what it risked.

**Show results** puts each pair's own result in its cell: the total R of its closed trades on this account (from
**ForwardTestSince** when you set it), green above zero, red below, "-" with none. **Show state** brings the words back.
The box of the pair you clicked shows, under its last decision:

| Line | Example | Meaning |
|---|---|---|
| live | `live: 12 trades, +1.4R, -3.20 USD \| paper 5, -0.8R` | Its closed trades, and its paper trades of Watch mode |
| tested | `tested 324: PF 1.09, failed the gate` | What it did in our tests, and the verdict. "not tested": we have no test of it |
| risk | `risk: set 0.50%, size 9.10% (too high)` | Its last signal: the risk you set, and what the trade size really risked |

**When a trade risks more than you set.** On a small account the smallest lot a broker allows can risk much more
than your **RiskPerTradePct**: 0.01 lots of gold with a usual stop is several percent of 140 USD. When a pair's last
signal needed a size that risks more than twice your setting, its cell is written in red and the red line names the
symbol, the worst first, for example `Risk set 0.5%; smallest lot: XAUUSD 9.4%, BTCUSD 3.4%`. Whether such a trade is
taken at all is your **MinLotMaxRiskPct** (section 6): the warning only shows it.

**A forward test.** Set **ForwardTestSince** to the day you start (for example `2026.12.10`). The panel then counts
results from that day and shows `Forward test, week 2 of 8: 14 trades, 5 of 7 pairs in range`. "In range" means the
pair's average result is where its tests say it should be for that many trades. Eight weeks show whether the EA
trades as it did in the tests. They cannot show that it makes money: that takes years of results.

### The four modes

| Mode | What the EA does with a signal |
|---|---|
| **Off** | Nothing. It only writes the signal to its journal |
| **Watch** | Follows a paper trade: no order is sent, no money is at risk |
| **Approve** | Asks you Yes or No on the panel and on your phone. No answer within 5 minutes means No |
| **Auto** | Sends the order by itself |

- Switching to **Auto** asks for a second click. Switching to Off or Watch never asks.
- In every mode the EA keeps looking after positions it already opened.
- If a loss limit is reached, or the terminal stops allowing trading, the EA switches itself to **Off**, says why
  on the panel and sends a notification. It stays Off until you switch it back.
- The **X** in the panel's corner does not remove the EA. Use the fold button beside it to hide the panel.
- The panel needs a chart tall enough to show it. If part of it is cut off, make the chart window taller.

## 5. First use, step by step

1. Leave the mode on **Off** and check the red lines: there should be none.
2. Open the EA's inputs (right-click the chart -> Expert List -> Properties) and set **Enable** to `true` for
   one engine. Every engine is experimental; none has passed our validation tests yet.
3. Click **Watch**. Let it run for some days. Click the engine's cell on the panel: the box beside the grid tells you
   what the engine saw on its last closed candle and why it did or did not act.
4. Click **Report** to see the paper results.
5. Only if you accept the risk: switch to **Approve** on a demo account first.

## 5a. Engines and symbols

| Engine | What it trades | Symbols in the Exness preset |
|---|---|---|
| E1L London open | The first close beyond the overnight range | XAUUSD, EURUSD, GBPUSD, USDJPY |
| E1U US open | The first close beyond the 13:30-14:00 UTC range | XAUUSD, BTCUSD |
| E2 Order block | The first return to a fresh order block | XAUUSD, EURUSD, GBPUSD, USDJPY |
| E3 Supply/demand | The first return to a fresh supply or demand zone | XAUUSD, EURUSD, GBPUSD, USDJPY |
| E5 Volume profile | Breakouts and reversals around the previous session's value area | USDJPY |
| E6 Scalper | A quick trade after a dip to the 20-bar average in a short trend, on 5-minute candles: target as far as the stop, out within 60 minutes, at most 4 a day a symbol. It lost in our tests, more at every hour than in the London-New York overlap (input **Hours**) | XAUUSD, BTCUSD |
| E7 Noise area | US stock index only. Every half hour from 10:00 to 15:30 New York time: buys when the index is above its usual range for that time of day and above the day's average price, sells below both; out when that is no longer so, at its stop, or at 16:00. A published rule (2024) that our test did not refute on USTEC | USTEC |
| E8 Index dip | US stock index only, on daily closes at 16:00 New York: buys after two down days in an uptrend (2-day RSI under 10, above the 200-day average); out at the first close above the 5-day average, or at its stop. Held overnight and over weekends. A published rule (2008) that passed our test on the Nasdaq 100 | USTEC, US500 |

- Each symbol runs with its own built-in settings (input **PairSettings**: Built-in). Set it to Inputs to use the
  inputs of that engine for every symbol instead.
- All engines are switched off and experimental. Enable one, and remove symbols from its **Symbols** list that you
  do not want it to trade, or switch a pair off on the panel.
- **E7 and E8** need much more money than the others: at the broker's smallest lot a usual stop is about 18 to 37 USD,
  so a trade risks 1% only from about 1,800 to 3,600 USD. On a smaller account every trade risks far more than your
  setting, and the panel says so in red. They do not trade on US market holidays or early closes, and the news
  blackout does not apply to them (as in their tests). An E8 trade is held overnight and over weekends; your broker
  may charge for that (swap). Neither has passed our full validation: both are experimental and off.
- **Crypto:** BTCUSD is the only crypto pair the EA trades. Another crypto symbol in a list stops the EA from starting.
  BTCUSD trades on weekends too, and the EA does not open a BTCUSD trade that would still be open at the daily
  rollover (21:00 UTC by default, input **RolloverUtc**), where swap is charged.

## 6. Your risk settings

Open the inputs, group **Risk**. The defaults are deliberately careful.

| Input | Default | Meaning |
|---|---|---|
| RiskPerTradePct | 0.5 | Each trade risks this % of your equity if its stop is hit |
| RiskPerTradeBySymbol | empty | Another risk % for a symbol, for example `EURUSD=1`. See "Another size for one symbol" below |
| MaxDailyLossPct | 2.0 | The EA's own loss in a day that switches it Off |
| MaxDrawdownPct | 10.0 | The EA's own fall from its best result that switches it Off |
| DrawdownPeakSince | empty | Count that fall from this UTC date, written `YYYY.MM.DD`. Empty: from the EA's first trade on the account |
| MaxOpenTradesTotal | 6 | Open EA trades at once |
| MaxOpenTradesPerSymbol | 6 | Open EA trades on one symbol. A trade is added only while the open ones on that symbol and side are not in loss together |
| MaxTradesPerSymbolPerDay | 6 | New trades on one symbol in a day |
| MaxOpenRiskPct | 2.0 | The most all open trades together may lose at their stops, in % of equity. A new trade that would pass it is refused (0 = no cap) |
| MaxSpreadPoints | from the preset | The widest spread the EA accepts. With no value for a symbol, the EA does not trade it |

**Several trades on one symbol.** Until version 0.9.1 the EA held one trade a symbol and took one a day (4 in
all). From 0.10.0 it may hold up to 6 on a symbol. Each is still one signal of an engine with its own stop and
target, sized by RiskPerTradePct; the EA never adds to trades that are losing together, and never opens a trade
that would put more than MaxOpenRiskPct at risk. More trades mean larger days in both directions: in the tests
the second and later trades of a day did not make money on the most recent year (`selected-check.md`). To go
back to one trade a symbol, set MaxOpenTradesPerSymbol and MaxTradesPerSymbolPerDay to `1`.

### Group exits

When the EA holds two or more trades on one symbol in the same direction, it also looks at them together
(inputs, group **Group exits**). Their result together is counted in R: what they have made, over what they
risked at their first stops. With two trades that each risked 50 USD, +1R is +100 USD together.

| Input | Default | Meaning |
|---|---|---|
| GroupExits | true | Switches the three rules below on or off |
| GroupTakeProfitR | 3.0 | Close them all when together they have made this many R (0 = off) |
| GroupStopLossR | 0 (off) | Close them all when together they have lost this many R. Off by default: in the tests a total stop-loss of 0.6R cost about a third of the result |
| GroupLockAtR / GroupLockR | 1.5 / 0.5 | From a result of GroupLockAtR on, the stops are moved so that the trades, stopped out together, still keep GroupLockR. As the result grows, the stops follow at the same distance (0 = off) |

Every trade keeps its own stop and target at the broker, and the lock only ever moves a stop in the trade's
favour, so it holds while MetaTrader is closed. The total take-profit and stop-loss are done by the EA and need
it running. In the journal such exits are labelled `group_tp` and `group_sl`. These rules decide when trades are
closed, not which trades are taken: they change how results arrive, and the tests do not show that they add
profit (`basket-check.md`). A single trade on a symbol is not affected.

The loss limits count only the EA's own trades. Your manual trades, deposits and withdrawals never trip them, and
the EA never touches a trade you opened by hand.

On a small account the smallest lot the broker allows may risk more than RiskPerTradePct. The EA then refuses the
trade and says so. You can allow it with **MinLotMaxRiskPct** (for example `2` accepts the smallest lot when it
risks at most 2% of equity); the panel and the journal then show the % really at risk.

Be careful below about 1,000 USD. In the Strategy Tester, on a 100 USD account trading gold, the smallest lot
(0.01) risked about 12% per trade. The first trade's ordinary price swing passed the 2% daily loss limit within a
minute and switched the EA Off (it stays Off until you switch it on again), even though that trade later reached
its target. With the default
limits such an account cannot trade; raising the limits to fit the smallest lot means accepting losses of 10% or
more per trade.

### Another size for one symbol

Every symbol is sized by RiskPerTradePct. **RiskPerTradeBySymbol** (from version 0.13.0) gives a symbol a number of
its own: `EURUSD=1` makes EURUSD trades risk 1% and leaves every other symbol at RiskPerTradePct;
`EURUSD=1,XAUUSD=0.25` sets two. Use the names of the Symbols lists (`EURUSD`, not `EURUSDm`), a dot for decimals
and a comma between symbols.

The EA has no fixed-lot setting. The lot follows your balance and each trade's own stop, so the same number gives
a larger lot as the balance grows. With a stop of 14 pips, the usual one on EURUSD:

| Balance | EURUSD=1 | EURUSD=2 |
|---|---|---|
| 100 USD | 0.01 lots (the smallest lot, when MinLotMaxRiskPct allows it) | 0.01 lots |
| 1,000 USD | 0.07 lots | 0.14 lots |
| 3,500 USD | 0.25 lots | 0.50 lots |
| 7,000 USD | 0.50 lots | 1.00 lot |

Before you raise a number, read `eurusd-lots.md`:

- **A larger number is a larger loss on every losing trade, and it does not make the trades better.** None of the
  engines has passed our tests on EURUSD. The EURUSD trades of the tests, taken at 0.5% a trade, fell 20% from
  their best point; the same trades at 2% fell 59%, and at 5% they fell 91%.
- **The limits still apply to the larger size:** MaxOpenRiskPct, the loss limits, and with EntryWithinLossLimits
  the check before the trade. A number above MaxDailyLossPct, MaxDrawdownPct, MaxWeeklyLossPct or MaxOpenRiskPct
  (those that are set) is refused when the EA starts. With the default limits the most you can type is `2`.
- **A smaller number does not go below the smallest lot.** On a small account `XAUUSD=0.25` still trades 0.01 lots
  of gold when MinLotMaxRiskPct allows the smallest lot; it makes gold smaller only once RiskPerTradePct buys more
  than 0.01 lots.
- **The EA does not start with a text it cannot read**, or one that names a symbol no switched-on engine trades.
  The message names what is wrong. A mistyped name would otherwise leave that symbol at the general number
  without telling you.
- **Loading a preset empties it.** Type it again afterwards. The Experts log repeats it at every start:
  `risk per trade: EURUSD 2%; every other symbol 0.5%`.

### The low-balance preset

`exness-low-balance.set` is `exness-standard.set` with the limits raised so that a small balance can trade:

| Setting | exness-standard | exness-low-balance |
|---|---|---|
| MinLotMaxRiskPct | 0 (off) | 10: the smallest lot while it risks at most 10% of equity (20 before 0.12.0) |
| MaxDailyLossPct | 2 | 20 (40 before 0.12.0) |
| MaxDrawdownPct | 10 | 60 |
| EntryWithinLossLimits | off | on: no trade whose stop-out would carry the day, or the drawdown, past its limit |
| MaxTradesPerSymbolPerDay | 6, shared by the engines | 5 for each engine (TradesPerDayScope: engine and pair) |
| MaxOpenTradesPerSymbol / MaxOpenTradesTotal | 6 / 6 | 2 / 8 |
| MaxOpenRiskPct | 2 | 0 (no cap: one smallest lot can be 10% here) |
| News pause | 30 minutes before and after | 15 minutes before and after |

What this means in money: one losing trade can cost up to a tenth of the account, and a day can cost a fifth of
it. With **EntryWithinLossLimits** on, the EA does not open a trade whose stop-out, together with the stop-outs of
the trades already open, would take the day past 20%; a price that jumps over a stop can still lose more. Before
0.12.0 this preset allowed 20% a trade and 40% a day and looked at the limit only after a loss: on a real account
of under 50 USD that cost 17% to 20% on each of three stop-outs, and 40% in one day (1 December 2026).

The smaller cap also means fewer trades on a small balance. Gold's smallest lot risks 4 to 25 USD at its stop,
so the EA refuses most gold trades below about 100 to 250 USD; BTCUSD's risks 1 to 8 USD; a forex pair's 1 to 2
USD, a tenth of a 10 to 20 USD account. Use this preset only with money you can afford to lose entirely. Like
every preset, it switches no engine on.

## 7. Notifications on your phone

1. Install the MetaTrader 5 app on your phone. In the app: Settings -> Messages shows your **MetaQuotes ID**.
2. On the computer: **Tools -> Options -> Notifications**, tick **Enable Push Notifications** and enter the ID.
3. The EA sends: a signal waiting for your answer, a trade opened, a trade closed with its result, a mode change
   with its reason, a limit reached, a licence about to expire.

You answer an Approve request on the panel, on the computer. The phone app only shows the message.

## 8. When the computer or MetaTrader is closed

- Every open position has its stop loss and take profit **at the broker**. They stay in force while your computer
  is off, asleep or offline.
- While MetaTrader is closed the EA sees nothing: it opens no trades, and its time exits and stop moves wait until
  MetaTrader runs again. A trade that should have been closed at a set time is closed when you reopen it.
- After a restart of MetaTrader the EA returns to the mode you last chose (input **ResumeModeAfterRestart**, on by
  default) and picks its open trades up again. Trades closed in the meantime are written to the journal.
- If you **remove** the EA from the chart and attach it again later, it starts in **Off**, as it did the first time.
- Keep your computer's clock set automatically (internet time). The EA's timed exits follow it.
- For round-the-clock running use a Windows VPS, or MetaQuotes' built-in hosting (right-click your account in the
  Navigator -> Register a Virtual Server). Hosting has no screen: use Auto or Watch there, not Approve.

## 9. Where the EA writes

In the data folder (File -> Open Data Folder), under `MQL5/Files/Neke/<your account number>/`:

| File | Content |
|---|---|
| `decisions.csv` | Every candle each engine looked at, and its reason |
| `orders.csv` | Every order attempt with the broker's answer |
| `trades.csv` | One line per closed trade, real or paper |
| `report-<date>.html` | What the **Report** button wrote |

They open in Excel or any spreadsheet. Times are UTC.

## 10. Updating and removing

- **Update:** close MetaTrader, replace `NeketraderEA.ex5` with the new file, start MetaTrader. The new version
  reads the old one's saved state. The version is shown in the panel's title.
- **Remove:** right-click the chart -> Expert List -> Remove. Open positions stay open with their stop and target;
  close them yourself if you want them closed. While the EA is removed nothing closes them at their set time.
- **Switching an engine off in the inputs while it has an open trade:** the trade keeps its stop, target and time
  exit, and the panel says so. Its break-even, trailing and stale rules stop.

## Why is it not trading?

Most of the time the EA is waiting, and that is correct.

**Start with what the EA says itself.** The Experts tab (View -> Toolbox -> Experts) carries one of two lines,
written again whenever the answer changes:

- `ready to trade: mode Auto, waiting for a signal on N engine-symbol pair(s)`: nothing is in the way. The EA is
  waiting for its rules to give a signal (see "The hours" below).
- `not trading: <reason>. What to do: <step>`: follow the step.

The panel's mode line says the same in short. For support, click **Report** on the panel and send the file it
names (`MQL5\Files\Neke\<your account number>\report-<date>.html`): its Diagnostics section holds the mode, the
licence answer, your broker's symbol names and each engine's last decision. It holds no password and only part
of the licence key.

Then check these in order:

1. **The mode.** The EA starts in **Off** the first time it is attached to an account. Click **Auto** on the
   panel, then **Auto** again within 6 seconds (or **Approve**, one click). After MetaTrader restarts the EA
   resumes the mode it had; after it was removed from the chart and attached again it starts in Off. A signal
   that comes while the mode is Off is named in the Experts tab once a day for each engine and symbol, with "not
   traded, the mode is Off".
2. **The hours.** Each engine enters only in its own hours, on weekdays (BTCUSD also at weekends). Outside them
   the panel's cell for that engine says **idle**, the box and the file `decisions.csv` say "outside entry window"
   or "outside session", and nothing is wrong.

   | Engine | Enters (UTC) | In East Africa (UTC+3) |
   |---|---|---|
   | E1L London open | 08:00-09:00 London time (USDJPY 07:00-09:00 UTC) | about 10:00-12:00 |
   | E1U US open | 14:00-16:30 | 17:00-19:30 |
   | E2 Order block | 07:00-12:00 (GBPUSD 12:00-17:00) | 10:00-15:00 (GBPUSD 15:00-20:00) |
   | E3 Supply/demand, E5 Volume profile | 07:00-17:00 | 10:00-20:00 |
   | E6 Scalper, Hours Always (default) | any time the market is open (BTCUSD at weekends too) | any time |
   | E6 Scalper, Hours Overlap | 13:00-15:45 London time, Monday to Friday | about 16:00-18:45 (one hour earlier in summer) |
   | E7 Noise area | 10:00-15:30 New York time, every half hour, Monday to Friday, not on US market holidays | about 18:00-23:30 (one hour earlier in summer) |
   | E8 Index dip | 16:00 New York time, once a day, Monday to Friday | about 00:00 (one hour earlier in summer) |

   An EA attached in the evening has nothing to do until the next morning. Many days pass with no signal at all.
3. **The engines.** Every preset arrives with all engines off. Set **Enable** to `true` for at least one
   (section 5).
4. **The licence (real accounts).** Without a valid licence check the EA allows only Off and Watch. The panel
   and the Experts tab say why, and the EA keeps asking by itself:
   - "add https://... under Tools -> Options -> Expert Advisors -> Allow WebRequest for listed URL": do that
     (section 2). The EA looks again every 30 seconds.
   - "could not be reached": the internet connection. The EA tries again after 30 seconds, then 1, 2, 4 and 8
     minutes, then every 10 minutes.
   - "the licence key is not known": check the key against the one you were sent. Spaces and long dashes from a
     pasted key do not matter; a wrong letter does.
   - "already used on its maximum number of accounts": the key is tied to another account number. The message
     names yours: send it to us and we release the other one. The EA asks again every 10 minutes, so you do not
     need to attach it again after we did.

   If you had chosen Auto or Approve and the licence check then failed, the EA goes to Watch and the panel says
   "Paper only; Auto returns with the licence": it goes back by itself when the licence is valid. Click **Watch**
   if you want it to stay in Watch.
5. **The balance against the smallest lot.** The EA never risks more than your settings allow. When even the
   smallest lot (0.01) would risk more, the signal is refused and the Experts tab says "blocked (risk): size ...
   is below the minimum". Rough figures on Exness Standard in November 2026:

   | Symbol | What 0.01 lot risks at the stop | `exness-standard` (0.5% a trade) needs about | `exness-low-balance` (up to 10%) needs about |
   |---|---|---|---|
   | XAUUSD | 15 to 25 USD | 3,000 to 5,000 USD | 150 to 250 USD |
   | BTCUSD | 4 to 8 USD | 800 to 1,700 USD | 40 to 80 USD |
   | EURUSD, GBPUSD, USDJPY | 1 to 2 USD | 200 to 400 USD | 10 to 20 USD |

   With the low-balance preset a signal is also refused when its risk does not fit in what is left of the day's
   loss limit ("this trade's ... risk does not fit today's loss limit").

6. **Algo Trading** is switched off in the toolbar, or the computer is asleep or MetaTrader is closed
   (section 8).

**Closing trades by hand.** You can close any trade yourself, and the EA records it as "manual". Know that this
changes the results: the tests in `validation.md` let every trade run to its stop, target or time exit.

## If something is wrong

| What you see | What to do |
|---|---|
| "did not start: this is a netting account" | The EA needs a hedging account. Ask your broker for one |
| "symbol XAUUSD ... was not found at this broker" | Set **SymbolMap** to your broker's name, e.g. `XAUUSD=GOLD` |
| "SymbolMap names symbols this broker does not have; using XAUUSD -> ..." | The preset was written for another account type. The EA found your broker's symbol by itself and trades it; check that the name shown is the one you want, then correct **SymbolMap** to remove the message |
| "another Neketrader EA is already running on this account" | Remove the EA from the other chart |
| "server time is UTC+0.0 by the quotes' own times; the terminal's server time says UTC+1.0" (Experts tab) | Nothing to do: MetaTrader's estimate of the broker's clock is off, and the EA uses the times of the broker's own quotes instead. If the first number is not your broker's server time (Exness: UTC+0), check that your computer's clock and time zone are right |
| "XAUUSD has no spread cap" | Load the preset, or set **MaxSpreadPoints**, e.g. `XAUUSD=300` |
| "did not start: input RiskPerTradeBySymbol: ..." | The text could not be read, a number is above one of your loss limits or MaxOpenRiskPct, or a name is not a symbol that a switched-on engine trades. Write it as `EURUSD=1` or `EURUSD=1,XAUUSD=0.25`, with the names of the Symbols lists; or empty it |
| "Cannot trade yet: click "Algo Trading" in the toolbar" (red line on the panel) | Click the Algo Trading button in the toolbar so that it is on |
| "Cannot trade yet: press F7 > Common > tick "Allow Algo Trading"", or Auto answers "Auto refused: ..." | MetaTrader has unticked the EA's own permission. It does that whenever you change to another account (its option "Disable algorithmic trading when the account has been changed", which is worth keeping: it stops an EA set up on a demo account from trading a real one unasked). Click the EA's chart, press **F7**, open the **Common** tab, tick **Allow Algo Trading**, click OK. The small hat beside the EA's name at the top right of the chart turns blue. Then click **Auto** twice. Switching the toolbar button on is not enough |
| "Cannot trade yet: this login cannot trade (investor password?)" | Log in with the account's main password. If it is the main one, ask the broker why trading is disabled |
| "Cannot trade yet: the broker allows no EAs on this account" | Ask the broker to allow Expert Advisors, or use another account type |
| A pair's reason reads "bars not ready in the terminal", sometimes with ": a bar ..." after it | MetaTrader is still loading that symbol's history, or holds a bar that cannot be real (a price of zero, a jump of more than a fifth of the price). It happens right after logging in or changing account. The EA decides nothing on such bars and looks again every second; it usually clears by itself within a minute. If it stays, open a chart of that symbol on the timeframe named in the box, scroll back so MetaTrader reloads its history, or restart MetaTrader |
| "Trading is allowed again: click Auto twice to trade." | The EA had switched itself to Off while MetaTrader did not let it trade. It does not go back to Auto by itself: click **Auto**, then **Auto** again |
| "signal ... blocked (risk): this trade's ... risk does not fit today's loss limit" | **EntryWithinLossLimits** is on (the low-balance preset): the trade's stop-out would have taken the day past **MaxDailyLossPct**. The EA keeps running and takes the next signal that fits |
| "signal ... blocked (risk): this trade's ... risk does not fit the drawdown limit" | The same for **MaxDrawdownPct**: the trade's stop-out would have taken the EA's fall from its best result past the limit. Smaller trades are still taken. The Drawdown tile shows how much of the limit is used |
| "Switched off: drawdown ... >= limit ..." or "Switched off: drawdown ... of ...: no trade fits" | The EA's own result has fallen from its best by as much as **MaxDrawdownPct** allows. "No trade fits" is what you see with **EntryWithinLossLimits** on: less than one trade's risk (**RiskPerTradePct**) is left of the limit, so every signal would be refused. The EA does not start again by itself, and Auto is refused while the drawdown stands. This limit is there to make you stop and look: read the report (the **Report** button) before going on. To go on, open the inputs (**F7**) and either set **DrawdownPeakSince** to today's date, e.g. `2026.12.02` (the fall is then counted from that day), or raise **MaxDrawdownPct**; then click **Auto** twice |
| "Licence: ... Watch mode only" | Check the key, and that the licence address is in the allowed list (section 2). The message names the address and the reason |
| "news calendar unavailable" | MetaTrader has no calendar data yet. The EA keeps working without the news pause |
| No panel | Input **ShowPanel** must be `true`. When the panel cannot be drawn the EA tries again every 5 seconds and says so in the Experts tab; if it stays away, remove the EA and attach it again |
| The panel is too small or too large, or its lines overlap | Set **PanelScalePct** (100 = normal size, 200 = double; 0 lets the EA fit your screen) |
| "No engine is enabled" | This is how the EA arrives. Open its inputs and set **Enable** to `true` for one engine (section 5) |
| "NOT CONNECTED to the trade server" | MetaTrader lost its connection. The EA waits and decides nothing; open positions keep their stop and target at the broker |
| "saved state not used ..." | The EA could not read what it saved before and started clean in Off. Send us the message; the old file was kept |
| "... no longer open, but its closing deal is not in the account history yet" | Look at the History tab. The EA keeps looking and counts the trade as open until the deal appears |

The **Experts** tab at the bottom of MetaTrader (View -> Toolbox) shows every message of the EA with its reason.
Send that text when you ask for support.
