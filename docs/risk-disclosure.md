# Risk disclosure

Draft 0.1, 2026-11-17. **To be reviewed by a lawyer before anything is sold** (PRD section 12). Where the owner
or the lawyer still has to fill something in, the text says TODO.

Please read all of this before you use the Neketrader EA ("the software"; a working name).

## 1. You can lose all the money in your account

The software places trades in leveraged products (for example gold or currency pairs traded as CFDs). Leverage
makes gains and losses larger. You can lose all the money you deposited with your broker, and quickly. Only use
money you can afford to lose.

## 2. No promise of profit

The software does not promise, predict or imply any profit. Nobody can.

- Results from the past, from a backtest or from paper trading do not predict future results.
- Our own tests are published with their dates and method. **Today none of the software's trading engines has
  passed our validation tests.** Every engine is labelled experimental and is switched off until you switch it on.
- A test that looks good can still be the result of chance, of the tested period, or of costs that will be
  different for you.

## 3. What the software does and does not do

It follows fixed rules. It reads prices, decides by those rules, sizes each trade from your equity, places the
order with a stop loss and a take profit, and stops opening trades when a loss limit you set is reached.

It does not think about the news, about your finances or about anything outside its rules. It does not give
advice. A stop loss limits a loss only when the market trades at that price: after a gap or in a fast market the
loss can be larger than planned.

## 4. Things that can go wrong

- **Your computer or MetaTrader is off.** The software then does nothing. Open positions keep the stop loss and
  take profit held at your broker, but new trades, timed exits and stop moves wait until it runs again.
- **Connection loss, platform or broker faults.** Orders can be delayed, refused or filled at another price.
- **Slippage and spread.** Prices move between the decision and the fill. Spreads widen around news, at the daily
  rollover and in quiet hours. Both cost money and are different at every broker.
- **Broker differences.** Symbol names, trading hours, the server's clock, minimum sizes and costs differ. Settings
  tested at one broker can behave differently at another.
- **Software faults.** Software has faults. We test it, and it can still fail.
- **Your own settings.** A larger risk per trade or looser limits mean larger losses.

## 5. You decide, and you are responsible

You choose whether to use the software, on which account, in which mode, with which engines and with what risk.
You are responsible for those choices, for watching your account, and for the results. Start in Watch mode, then
on a demo account.

## 6. Not investment advice

Nothing in the software, its documents or its website is investment, financial, tax or legal advice, or a
recommendation to trade any instrument. If you need advice, ask a qualified adviser who knows your situation.

## 7. What we hold

We hold none of your money and none of your passwords. The software runs on your own computer and trades through
your own broker account. For a real account it sends your licence key, account number, broker server name and
the software's version to our licence server, and nothing else. It sends no balances and no trades.

## 8. Regulation

TODO for the owner's lawyer: whether selling this software needs a licence or registration where the vendor is
(Uganda: Capital Markets Authority) and where customers are, and what must be stated here. Until that advice is
written down, this document makes no statement about the vendor's regulatory status.

You are responsible for checking that using automated trading software is allowed where you live and by your
broker's terms.

## 9. Your acceptance

By using the software you confirm that you have read and understood this disclosure and accept these risks.

TODO: vendor's legal name and address; version and date after legal review; terms of sale and refund policy.
