# What could make the EA profitable

Research and the eleventh search, 2026-12-09 (PRD section 16 B53). Written for the owner. Nothing in the EA was
changed: version 0.13.0 stays installed.

Owner's request: "This EA is not yet profitable, probably built poorly. Research algorithms we can use to make it
profitable."

## The answer in short

1. **The EA is not built poorly. It has no rule with an edge, and the account is too small for the rules it has.**
   Its risk control, its execution filters and its testing do what the text you sent asks for. Section 1.
2. **Published research offers nothing for intraday trading of forex, gold or Bitcoin after a retail broker's
   costs.** It does offer a short list of rules on stock indices and on daily bars. Section 2.
3. **Five of those rules were tested**, each at its published settings, fixed in the PRD before any run:

   | Rule | Result |
   |---|---|
   | Buy a dip in an uptrend (daily, stock indices) | **Passes** on the Nasdaq 100: 331 trades in 40 years, +0.55% a trade. **Not refuted** on the S&P 500 (ten years of data) |
   | Intraday momentum, the "noise area" (half-hour looks, flat by the close) | **Not refuted** on USTEC: +0.038% a trade after the spread over 1,150 trades. **Fails** on US500: the spread takes it |
   | Intraday momentum, the last half hour | **Fails** on both indices: nothing there even before the spread |
   | Long only above the 200-day average (indices, Bitcoin, gold) | **Holds** as a brake: it halves the falls. On an index CFD the broker's overnight charge takes more than half of what is left |
   | Bitcoin breakout ensemble (daily) | **Does not hold**: it lost 5% after its publication (Bitcoin itself lost 43%) |

4. **What the two survivors are worth: about 5% a year when a trade risks 1% of the account.** At the broker's
   smallest lot they earn roughly 100 to 200 USD a year together, and they need an account of about 2,500 to
   3,600 USD for one trade to risk 1%. **On 140 USD none of them can be sized:** one trade would risk 13 to 26% of
   the account. Section 6.
5. **So no algorithm found here turns 140 USD into an income.** What can be done is in section 7: it is yours to
   decide.

## 1. Why the EA is not profitable

Measured against the four things your text says long-term profit rests on:

| Pillar | The EA today |
|---|---|
| 1. A real edge after costs | **Missing.** Ten searches, 33 rule families, 1,184 settings backtested: none passes the gate (`docs/strategy-search.md`). The nearest: the six engine-symbol pairs that lost in neither test period, together profit factor 1.19 and 1.13, and they were picked on those same periods |
| 2. Risk control | Built: size from a risk %, a stop and a target on every order at the broker, daily, weekly and drawdown switches. **Your low-balance settings are outside it:** on about 140 USD the smallest lot risks 1.4 to 9% a trade (your text: 0.5 to 1.5%), with 20% a day and 60% drawdown allowed (your text: about 3% a day) |
| 3. Execution filters | Built: spread caps, spread watch, news blackout, session windows, slippage limit. Missing: a machine that stays on. MetaTrader runs on your Mac and was closed from 4 to 9 December |
| 4. Validation | Built: walk-forward, a holdout year, the spread 1.5 times wider, a gate. Two weaknesses: a t of 1.64 is too easy after 1,184 tries, and no forward test has run its eight weeks |

The live record says the same. Demo: 33 trades, -12.43 USD. Real account: 18 trades, -15.18 USD of 46. Counted in
units of what each trade risked, that is -0.9R and -1.1R: about break-even, which is what "no edge" looks like.
The money went because single trades risked 5 to 20% of the account. Gold scalps alone: 17 trades, -67 USD on the
two accounts.

## 2. What published research says

### Intraday rules on forex, gold and Bitcoin: no evidence of a profit after retail costs

- The largest study of intraday momentum (60 futures, 1974 to 2020) finds it in stock indices. In currencies it is
  0.85% a year before costs and not significant after 2000 (Baltussen and others 2021).
- Profits from technical rules in forex had gone by the early 1990s (Olson 2004; Neely, Weller and Ulrich 2009).
- Opening-range breakouts reproduce before costs and are about zero after them on five index CFDs (Krueger 2026).
- That is what the ten searches here found too. The reason is the cost: the spread is 73% of a typical EURUSD
  one-minute bar, 31% of a five-minute bar, 8.5% of an hourly bar and 1.6% of a daily bar.

### Rules that do have evidence

| | Rule | Evidence | Main risk |
|---|---|---|---|
| K1A | **Last half hour** (indices): at 15:30 New York trade the direction of the day so far, out at 16:00 | Peer-reviewed for index futures, with a cause: dealers and leveraged funds hedge into the close (Gao and others 2018; Baltussen and others 2021) | About 0.02% a trade; weaker since 2013 (Rosa 2022) |
| K1B | **Noise area** (indices): every half hour, follow a price that has left the band of a usual day's move and is beyond the day's average price; out at the close | 9.7% a year, Sharpe 1.24 on the S&P 500 fund, 2007 to 2024, after small costs (Zarattini, Aziz and Barbon 2024) | In sample when published. May 2024 on is data its authors never saw |
| K2 | **Dip in an uptrend** (indices, daily): buy when the 2-day RSI is under 10 above the 200-day average; out above the 5-day average | A 2008 book (Connors and Alvarez), tested by its authors on 1995 to 2007 | 8 to 10 trades a year; no stop as published; worst trade -29% in October 1987 |
| K3 | **Long only above the 200-day average** (daily) | Faber 2007; a century of evidence for trend following in general (Hurst, Ooi and Pedersen 2017) | It is the market's own return with a brake, not an edge |
| K4 | **Bitcoin breakout ensemble** (daily, long only) | Sharpe 1.5 reported on 2015 to 2025, in sample (Zarattini, Pagani and Barbon 2025) | One working paper; other studies find no out-of-sample predictability for Bitcoin (Hudson and Urquhart 2021) |
| K5 | Diversified trend following on about 8 markets (daily) | The longest evidence of all: 11% a year after costs on 67 markets, 1880 to 2016 | On 8 markets a Sharpe of about 0.5, which no test can tell from luck in under 16 years. **Not tested** |

### What has decayed and was not tested

The overnight drift in indices (flat 2021 to 2025, New York Fed 2026); the turn of the month (gone after 2001);
the drift before Federal Reserve meetings (gone after 2015); currency carry at a retail broker's swaps;
opening-range breakouts.

### The base rate

74 to 89% of retail CFD accounts in the EU lose money (the EU regulator, 2018). Fewer than 1% of day traders are
reliably profitable after fees (Barber and others 2014, Taiwan; Chague and others 2019 for Brazil: 97% of those
who kept at it lost).

## 3. What a test can and cannot prove

- **An eight-week forward test cannot prove an edge.** It can show that live fills match the backtest. To tell a
  rule from luck takes about (2 / Sharpe ratio)² years: four years for a Sharpe of 1, sixteen for 0.5 (Bailey and
  others 2014).
- **After 1,184 tries the old bar is too low.** The best of 1,184 worthless settings reaches a t of about 3.2 by
  luck alone, and it takes about 3.9 before luck becomes unlikely (one chance in twenty). (t is the average result
  divided by its own uncertainty: above 2 is unusual for one try, and it takes 3 or more after many tries; Harvey,
  Liu and Zhu 2016.)
- **So a rule found from now on is judged on long history and on the data from after its publication.** The bar
  written into PRD 9.3 and B53 before any run:
  - *passes*: t of the average trade at least 3 on all the data; above zero after publication, at costs 1.5 times
    higher, and with the broker's overnight charge;
  - *not refuted*: above zero on all of those, with a t under 3. It may be built as an experimental engine, off
    by default, to collect a record. It may not be switched on in a preset;
  - *fails*: anything else.
  - K3 and K4 are an asset held with a brake, so they *hold* or *do not hold*: money made after publication with
    the overnight charge, and a smaller deepest fall than the asset's.

## 4. What the account allows

Read from the terminal's own specification of each symbol on 2026-12-09 (the Exness demo, Standard symbols):

| Symbol | Smallest lot | Worth | Overnight charge on a buy | Spread recorded now |
|---|---|---|---|---|
| US500m | 0.14 | about 1,010 USD | 151 points a night: 7.6% a year | 40 points (0.40 of the index) |
| USTECm | 0.05 | about 1,330 USD | 583 points a night: 8.0% a year | 90 points (0.90) |
| DE30m | 0.07 | about 1,810 EUR | 42 points a night: 5.9% a year | 7 points (0.7) |
| XAUUSDm | 0.01 (1 ounce) | about 3,750 USD | 468 points a night: 4.5% a year | 200 points (0.20 USD) |

- **The smallest position in an index is about 1,000 to 1,300 USD.** A stop 1.3% away is 13 USD on US500 and
  17 USD on USTEC: 9 to 12% of a 140 USD account.
- **Whether your account pays the overnight charge is not verified.** Exness starts accounts swap-free and
  withdraws that from accounts that mostly hold overnight. The numbers above are what the terminal says is
  charged. Every daily rule is reported both ways.
- A Standard Cent account has lots 100 times smaller. It is a real-money account only (no demo), and Exness's own
  pages disagree on whether it offers the indices. A demo account's balance can be set in the Personal Area.

## 5. The eleventh search: what was tested and what came out

### How

- **Fixed before any run** (PRD 16 B53): the rules, their published settings, the data, the costs, the dates
  "after publication" and the bar of section 3. No grid; nothing was chosen on our data.
- **Intraday rules:** the broker's own one-minute bars of US500m and USTECm, exported from the lab terminal. The
  server keeps one-minute bars from July 2021 only (before that, one bar a day), so the test covers 1,344
  sessions, 2021-07-19 to 2026-12-08. DE30m with Frankfurt's session is reported, not judged.
- **Daily rules:** public daily closes, because a rule that trades eight times a year needs decades: the
  Nasdaq 100 from 1986, the Nasdaq Composite from 1971, the S&P 500 from 2016 (all the public source keeps),
  Bitcoin from 2017; gold from the broker's own bars.
- **Costs:** intraday, the bid and the ask of each bar's recorded spread, and again 1.5 and 2 times wider. Daily,
  0.02% a round trip (Bitcoin 0.10% of each change), and the overnight charge of section 4.
- Tools: `python -m tools.research.index_intraday` and `python -m tools.research.daily_rules`; the full tables are
  in `out/research/eleventh/k1.md` and `daily.md`.

### Intraday momentum (K1)

Average trade in hundredths of a percent of the price (0.01%), after the spread.

| Rule | Index | Trades | Average trade | t | After publication | Spread 1.5 times wider | Before any spread | Verdict |
|---|---|---|---|---|---|---|---|---|
| Last half hour | US500 | 1,343 | -2.91 | -4.76 | the same (published 2018) | -4.16 | -0.49 (t -0.79) | **fails** |
| Last half hour | USTEC | 1,343 | -2.65 | -3.70 | the same | -3.77 | -0.51 (t -0.70) | **fails** |
| Noise area | US500 | 1,214 | +0.45 | 0.36 | +0.14 (567 trades) | -0.83 | +2.95 (t 2.33) | **fails** |
| Noise area | USTEC | 1,150 | +3.80 | 2.01 | +4.22 (533 trades, t 1.39) | +2.67 | +6.07 (t 3.21) | **not refuted** |
| Last half hour | DE30 (reported) | 1,376 | -2.15 | -4.61 | the same | -3.52 | +0.65 (t 1.38) | |
| Noise area | DE30 (reported) | 1,493 | -1.87 | -1.73 | +0.75 (709 trades) | -3.36 | +1.09 (t 1.01) | |

- **The last half hour has nothing left in it.** Before any spread it made -0.5 on both US indices in 2021 to
  2026. The published effect has decayed, as the later papers said.
- **The noise area does find something, and the spread decides whether any is left.** Before the spread it made
  +2.95 on US500 (t 2.3) and +6.07 on USTEC (t 3.2). After it, US500 keeps +0.45 and loses at a wider spread.
- **USTEC is the one result that stands:** 216 trades a year, 40% won, profit factor 1.21, the trades sum to
  +43.7% of the position's value in 5.4 years, the deepest fall 8.7%, a Sharpe ratio of 0.9. Every full year was above zero: +3.95
  (2022), +4.44, +3.62, +4.58, +4.42 (2026). It stays above zero at twice the spread (+1.53) and with the EA's
  Friday-evening rule (+3.66).
- **It is sensitive to how fast the order is filled.** Looked at after the run, and not part of the verdict:
  with every entry and every exit at a look filled one minute late, the average falls from +3.80 to +2.85
  (t 1.54). An EA acts within a second of the bar's close, so the truth should be nearer the first number, but a
  slow fill costs.
- **How far to trust it.** A t of 2.0 on five years is not proof. Six results in this search carry a t, and there
  is about one chance in eight that the best of six worthless rules shows this much. What speaks for it: the
  cause is published, the effect before costs has a t of 3.2, and the 2.6 years after publication were as good as
  the years before.

### The dip in an uptrend (K2)

| Index | Data | Trades | A year | Won | Average trade | t | After publication (2009 on) | With the overnight charge | With a stop | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| Nasdaq 100 | 1986 to 2026 | 331 | 8.4 | 71% | +0.55% | 3.78 | 159 trades, +0.55%, t 4.01 | +0.44% (t 2.94) | +0.31% (t 2.27) | **passes** |
| S&P 500 | 2016 to 2026 | 80 | 8.9 | 72% | +0.42% | 2.49 | all of it | +0.31% (t 1.79) | +0.28% (t 1.49) | **not refuted** |
| Nasdaq Composite (reported) | 1971 to 2026 | 416 | 7.6 | 66% | +0.10% | 0.78 | 150 trades, +0.67%, t 4.87 | -0.03% | +0.09% | |

- **On the Nasdaq 100 the rule made the same +0.55% a trade before its publication and after it.** That is rare:
  most published rules fade.
- **It passes narrowly once the overnight charge is counted.** The bar asks a t of 3 of the rule as published
  (3.78) and a result above zero with the charge (+0.44%). The t with the charge is 2.94.
- On the broker's own bars, July 2021 to December 2026 (reported): USTECm 42 trades, +0.83% a trade; US500m 43
  trades, +0.67%.
- **Three cautions.** (1) On the Nasdaq Composite it lost before 2009 (266 trades, -0.22% a trade), so it has not
  always worked on every index. (2) As published it has no stop: the worst trade was -29% (October 1987), since
  2009 -8.0%. Every EA order carries a stop. With one, 3 times the usual daily move under the entry (2.7% on the
  Nasdaq), the average falls to +0.31% and the t to 2.27: the stop takes 74 trades out near their low.
  (3) It is in the market about one day in eight and earns about 4.6% a year on the money in the trade.

### Long only above the 200-day average (K3)

Growth a year, compounded. "Fall" is the deepest fall from a high.

| Asset | Years | The rule | The rule with the overnight charge | Holding the asset | Fall: rule with the charge / holding | Verdict |
|---|---|---|---|---|---|---|
| Nasdaq 100 | 1986 to 2026 | +11.0% | +4.5% | +14.0% | 68% / 83% | **holds** |
| ... after publication (2008 on) | | +10.8% | +4.0% | +14.4% | 26% / 50% | |
| S&P 500 | 2017 to 2026 | +7.7% | +1.3% | +12.2% | 28% / 34% | **holds** |
| Bitcoin | 2018 to 2026 | +24.2% | +19.1% | +17.6% | 65% / 77% | **holds** |
| Gold (the broker's bars) | 2019 to 2026 | +12.8% | +9.0% | +14.9% | 32% / 35% | **holds** |

- **It does what it says: smaller falls.** Since 2008 the Nasdaq 100's deepest fall was 50% held and 23% with the
  rule (26% with the charge).
- **It is not an edge, and on an index CFD it is a poor deal.** The rule is in the market three days in four, and
  the broker charges about 8% a year for each of them. That takes the Nasdaq result from 10.8% a year to 4.0%,
  against 14.4% for simply owning the index in a fund, which pays no such charge.
- On Bitcoin it beat holding even with an 8% charge (19.1% against 17.6% a year), with a deepest fall of 65%.

### The Bitcoin breakout ensemble (K4)

From August 2018 it made 15.3% a year (13.6% with the charge) with a deepest fall of 19 to 21%, against 27.6% and
77% for Bitcoin itself. **After its publication (April 2025 on) it lost: -4.9% in all with the charge, while
Bitcoin fell 43%.** Under the bar that is "does not hold": it must have made money after publication. As a brake
it worked. It is counted as one more try of the family the ninth search tested.

## 6. What the two survivors would earn, and what they need

At the broker's smallest lot, on the tested record:

| Rule | Position | A year | Usual stop | Worst so far | Account at which a trade risks 1% |
|---|---|---|---|---|---|
| Noise area on USTEC | 0.05 lots, about 1,330 USD | about +8% of it: 110 USD | 1.9% of the price: 25 USD | deepest fall 8.7%: 116 USD | about 2,500 USD |
| Dip rule on the Nasdaq 100 | 0.05 lots, about 1,330 USD | +4.6%: 60 USD (50 with the charge; 36 with the stop) | 2.7%: 37 USD | one trade -8.0% since 2009: 107 USD; -29% in 1987 | about 3,600 USD |
| Dip rule on the S&P 500 | 0.14 lots, about 1,010 USD | +3.7%: 38 USD (28 with the charge) | 1.8%: 18 USD | one trade -4.2%: 43 USD | about 1,800 USD |

- **Through the EA's own sizing (a stop on every trade, 1% of the account risked):** the noise area earns about
  +0.02R a trade, 216 times a year: about 4% a year. The dip rule with its stop earns about +0.11R a trade, nine
  times a year: about 1% a year. Together **about 5% a year**, before anything goes wrong.
- The two dip rules buy the same dips: they are one bet taken twice, not two.
- **On 140 USD:** the smallest USTEC trade of the noise area risks 25 USD, 18% of the account; the dip rule 26%.
  With the low-balance preset's cap (a smallest lot may risk up to 10%), the EA would refuse them.
- For scale: 5% a year on 140 USD is 7 USD. On 3,000 USD it is 150 USD.

## 7. What can be done

These are your decisions. None is taken here.

1. **The largest effect on the money result is to stop what loses.** No engine in the EA has an edge, and the
   losses come from the size of the gold and Bitcoin trades on a small account. You decided on 2026-12-09 to keep
   every engine on; the panel changes of stage B will show the result pair by pair.
2. **Build the two survivors as experimental engines** (stage C of the plan), off by default, in no preset:
   - the noise area on USTEC (not refuted), and
   - the dip rule on USTEC and US500 (passes; not refuted).

   Each needs decisions written into the PRD first: index symbols and their New York session clock; holding over
   nights and weekends for the dip rule; which stop it carries (the one tested here is the only one tried, and it
   costs almost half the edge); a target, since every order must carry one; and room on the panel, which is full
   at 18 pairs.
3. **Give them an account that fits.** Their record is to come from a weekly Strategy Tester run on fresh data
   (10,000 USD, 0.5% a trade), as planned. To trade them at 1% a trade takes about 2,500 to 3,600 USD. The
   options are a demo with its balance set that high, or later a real account of that size. Whether a Cent
   account lists the indices is not verified.
4. **The 200-day rule is not worth building as a CFD engine** on the indices: the overnight charge takes most of
   it. It is a sound rule for money held in a fund, outside this EA.
5. **The panel (stage B, already decided):** results per pair, a real-risk warning, a tested / experimental
   label, a forward-test tracker. Two things this research adds: the label should carry the verdict words used
   here (passes, not refuted), and the tracker should say how long a record must be before it can show anything
   (section 3), so that eight good weeks are not read as proof.

**Built on your word of 2026-12-09 (EA 0.14.0, PRD 16 B54 and B55):** points 2 and 5. The panel has the four
changes; the noise area is engine E7 and the dip rule engine E8, experimental and off. Their stop is the one tested
here, their target three times the stop distance (2 of the noise area's 1,150 tested trades and none of the dip
rule's would have reached it), and they skip US market holidays and early closes as the tests did. Point 3 is still
yours: on your 140 USD demo their smallest lot risks about a fifth of the account, and the panel says so in red.
What was checked: `docs/verification.md`, 0.14.0.

## 8. A fault found on the way, and what was and was not verified

**The fault.** The first export of US500 wrote every bar's time one hour early: the lab terminal read the
broker's server as UTC+1 while it was starting (ten minutes later, for USTEC, it read UTC+0, which is right).
The first run of the intraday study therefore tested 08:30 to 15:00 New York. It showed in the result itself:
every "last half hour" trade of 2021 and 2022 lost exactly the spread, because the price had not moved. Those
numbers are void and are not in this document. Your own MetaTrader is not affected: the EA read UTC+0.0 on each
of its last 14 starts, and it reads the offset again every minute.

What was changed so that it cannot happen unseen again:
- the export takes the server's offset as an input and writes into its specification file which offset it used;
- `tools/research/store.py` refuses an export whose offset is not the server's;
- the study reads the clock off the bars: US index CFDs pause from 17:00 to 18:00 New York every day, and it
  stops if the pause is anywhere else.

No rule, setting, cost or verdict was changed after any result was seen.

**Verified:**
- the tool reproduces the replication made before the PRD row was written (Nasdaq 100: 160 trades from 2008 on,
  +0.54% a trade, t 3.83). The row had called that count "from 2009"; from 2009-01-01, the date the row fixes,
  it is 159 trades. The row now says so;
- 38 tests of the new tools pass: each rule on days worked by hand, nothing read from after a decision, an effect
  that is there is found and plain noise is not, both sides of a daylight-saving change, the costs, the verdicts;
- **an independent review of the two study tools**, by a reviewer who was not told the results. It wrote all
  five rules again from the PRD row and got the same trades, changed every bar after a decision and saw no
  earlier trade move, and found no look-ahead and no error in a cost or a sign. It found five small faults in
  what is reported beside the verdicts: a deepest fall that did not count a loss on the very first day, a Sharpe
  ratio that left out the days without a trade, 174 one-minute bars of 2023 with a recorded spread of zero, a
  clock check that looked at the year and not at each season, and a session without its first bar. All five are
  put right and tested. No verdict changed; the largest change in a number above is a t of -3.70 for -3.69;
- the whole test suite and the linter (`docs/verification.md`).

**Not verified:**
- **what a market order really pays in the cash session.** The spread recorded in the one-minute bars is a single
  number at every hour of the day (40 points on US500 since September 2026), so it is the broker's quoted figure,
  not each order's. The 1.5 and 2 times rows are there for that. A live record would measure it;
- whether this account is charged the overnight swap (section 4);
- fills and slippage: none were simulated beyond the spread;
- one-minute index history before July 2021 does not exist on the server, so the intraday test is 5.4 years;
- the S&P 500's public closes go back ten years only;
- the average price in the noise area is weighted by tick count, because a CFD has no traded volume;
- on public closes the dip rule's stop is judged at the close (no intraday lows are public); on the broker's
  bars a touch is filled at the stop itself, which flatters a gap through it;
- Bitcoin's overnight charge was not exported; 8% a year was assumed.

## 9. Sources

- Baltussen, Da, Lammers, Martens (2021), "Hedging demand and market intraday momentum", Journal of Financial
  Economics: https://www3.nd.edu/~zda/intramom.pdf
- Gao, Han, Li, Zhou (2018), "Market intraday momentum", Journal of Financial Economics:
  https://econpapers.repec.org/RePEc:eee:jfinec:v:129:y:2018:i:2:p:394-414
- Rosa (2022), on the decay after 2013, Journal of Futures Markets:
  https://ideas.repec.org/a/wly/jfutmk/v42y2022i12p2218-2234.html
- Zarattini, Aziz, Barbon (2024), "Beat the Market: An Effective Intraday Momentum Strategy for S&P500 ETF (SPY)":
  https://alexandria.unisg.ch/server/api/core/bitstreams/a99aba00-f967-49b3-aceb-f544dc386e0b/content
- Zarattini, Pagani, Barbon (2025), "Catching Crypto Trends": https://abarbon.com/papers/catching-crypto-trends
- Hudson, Urquhart (2021), technical rules in cryptocurrencies, Annals of Operations Research:
  https://ideas.repec.org/a/spr/annopr/v297y2021i1d10.1007_s10479-019-03357-1.html
- Connors, Alvarez (2008), "Short Term Trading Strategies That Work" (book); an independent test of 2016 to 2026:
  https://backtrex.com/en/backtests/connors-rsi-2-sp-500
- Faber (2007), "A Quantitative Approach to Tactical Asset Allocation", Journal of Wealth Management.
- Hurst, Ooi, Pedersen (2017), "A Century of Evidence on Trend-Following Investing":
  https://fairmodel.econ.yale.edu/ec439/hurst.pdf
- Krueger (2026), opening-range breakouts on index CFDs: https://www.mql5.com/en/blogs/post/776235
- Olson (2004), Journal of Banking and Finance: https://econpapers.repec.org/RePEc:eee:jbfina:v:28:y:2004:i:1:p:85-105
- Neely, Weller, Ulrich (2009), Journal of Financial and Quantitative Analysis:
  https://econpapers.repec.org/RePEc:cup:jfinqa:v:44:y:2009:i:02:p:467-488_09
- New York Fed (2026), "The Disappearing Overnight Drift":
  https://libertystreeteconomics.newyorkfed.org/2026/07/the-disappearing-overnight-drift/
- Han, Han, Tian (2025), the turn of the month: https://ideas.repec.org/a/eee/finlet/v71y2025ics1544612324014909.html
- Kurov, Wolfe, Gilbert (2021), the drift before Fed meetings:
  https://ideas.repec.org/a/eee/finlet/v40y2021ics1544612320315956.html
- Bailey, Borwein, López de Prado, Zhu (2014), "Pseudo-mathematics and financial charlatanism":
  https://carmamaths.org/jon/backtest.pdf
- Harvey, Liu, Zhu (2016), "... and the Cross-Section of Expected Returns": https://www.nber.org/papers/w20592
- ESMA (2018), retail CFD accounts: https://www.esma.europa.eu/node/84933
- Barber, Lee, Liu, Odean (2014), day traders in Taiwan: https://ideas.repec.org/a/eee/finmar/v18y2014icp1-24.html
- Chague, De-Losso, Giovannetti (2019), day traders in Brazil:
  https://econpapers.repec.org/paper/spawpaper/2019wpecon47.htm
- Exness help centre: indices (https://get.exness.help/hc/en-us/articles/17854383867548-Indices), swap-free status
  (https://get.exness.help/hc/en-us/articles/4402341895570-Swap-free-status), the Standard Cent account
  (https://get.exness.help/hc/en-us/articles/17537782786588-Standard-Cent-account).
- Public prices: FRED (NASDAQ100, NASDAQCOM, SP500), Binance (BTCUSDT daily bars).
