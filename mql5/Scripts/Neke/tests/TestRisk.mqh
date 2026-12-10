//+------------------------------------------------------------------+
//| TestRisk.mqh: Risk.mqh against a table of cases whose expected   |
//| values the reference (bot/risk.py) computed: sizes, the          |
//| loss-limit arithmetic with deposits and unknown entry equities   |
//| mixed in, adaptive risk, and the checks before an order          |
//| (PRD 9.1). The same table as tests/test_risk_cases.py.           |
//+------------------------------------------------------------------+
#ifndef NEKE_TEST_RISK_MQH
#define NEKE_TEST_RISK_MQH

#include <Neke\Risk.mqh>
#include "TestKit.mqh"
#include "..\cases\RiskCases.mqh"

void NkTestRisk(CNkTestKit &t)
  {
   t.Begin("risk");
   //--- sizing ------------------------------------------------------------
   int n = ArrayRange(NK_SIZE_CASES, 0);
   for(int i = 0; i < n; i++)
     {
      NkSpec spec;
      spec.name = "CASE";
      spec.base = "CASE";
      spec.digits = 5;
      spec.point = NK_SIZE_CASES[i][4];
      spec.tick_size = NK_SIZE_CASES[i][4];
      spec.tick_value = NK_SIZE_CASES[i][5];
      spec.vol_min = NK_SIZE_CASES[i][6];
      spec.vol_max = NK_SIZE_CASES[i][7];
      spec.vol_step = NK_SIZE_CASES[i][8];
      NkSize size;
      NkSizePosition(NK_SIZE_CASES[i][0], NK_SIZE_CASES[i][1], NK_SIZE_CASES[i][2], NK_SIZE_CASES[i][3], spec,
                     NK_SIZE_CASES[i][9], NK_SIZE_CASES[i][10], size);
      int kind = (size.volume > 0 && StringLen(size.reason) == 0) ? 0 : (size.volume > 0 ? 1 : 2);
      string label = "size case " + IntegerToString(i);
      t.Near(size.volume, NK_SIZE_CASES[i][11], 1e-9, label + ": volume");
      t.EqualL(kind, (long)NK_SIZE_CASES[i][13], label + ": kind (" + size.reason + ")");
      if(NK_SIZE_CASES[i][13] != 2 || NK_SIZE_CASES[i][12] > 0)
         t.Near(size.risk_amount, NK_SIZE_CASES[i][12], 1e-5, label + ": risk amount");
     }
   t.Near(NkFloorToStep(0.0299999, 0.01), 0.02, 1e-12, "a size is never rounded up");
   t.Near(NkFloorToStep(0.03, 0.01), 0.03, 1e-12, "a size on the step stays");
   t.Near(NkFloorToStep(0.49999999999, 0.1), 0.5, 1e-12, "float noise is not a fraction");
   t.Near(NkFloorToStep(0.4999, 0.1), 0.4, 1e-12, "a real fraction rounds down");
   t.EqualL(NkVolumeDigits(0.01), 2, "volume digits of 0.01");
   t.EqualL(NkVolumeDigits(1.0), 0, "volume digits of 1");
   //--- the EA's own result ----------------------------------------------
   n = ArrayRange(NK_BOT_CASES, 0);
   int n_closed = ArrayRange(NK_BOT_CLOSED, 0);
   int n_open = ArrayRange(NK_BOT_OPEN, 0);
   for(int i = 0; i < n; i++)
     {
      NkClosed closed[];
      double open_net[], open_base[];
      int c = 0, o = 0;
      for(int k = 0; k < n_closed; k++)
        {
         if((int)NK_BOT_CLOSED[k][0] != i)
            continue;
         ArrayResize(closed, c + 1);
         closed[c].paper = false;
         closed[c].open_time = 0;
         closed[c].close_time = (datetime)(long)NK_BOT_CLOSED[k][1];
         closed[c].engine = 0;
         closed[c].base = "CASE";
         closed[c].side = NK_BUY;
         closed[c].net = NK_BOT_CLOSED[k][2];
         closed[c].equity_at_entry = NK_BOT_CLOSED[k][3];
         closed[c].r = 0.0;
         closed[c].label = "";
         c++;
        }
      for(int k = 0; k < n_open; k++)
        {
         if((int)NK_BOT_OPEN[k][0] != i)
            continue;
         ArrayResize(open_net, o + 1);
         ArrayResize(open_base, o + 1);
         open_net[o] = NK_BOT_OPEN[k][1];
         open_base[o] = NK_BOT_OPEN[k][2];
         o++;
        }
      NkBotResult r;
      NkBotResultCalc(closed, c, open_net, open_base, o, NK_BOT_CASES[i][0], (datetime)(long)NK_BOT_CASES[i][1],
                      (datetime)(long)NK_BOT_CASES[i][2], r);
      string label = "result case " + IntegerToString(i);
      t.Near(r.pnl_today, NK_BOT_CASES[i][3], 1e-4, label + ": today in money");
      t.Near(r.drawdown, NK_BOT_CASES[i][4], 1e-4, label + ": drawdown in money");
      t.Near(r.day_pct, NK_BOT_CASES[i][5], 1e-4, label + ": today in %");
      t.Near(r.drawdown_pct, NK_BOT_CASES[i][6], 1e-4, label + ": drawdown in %");
     }
   //--- a paper row never counts, and a deposit changes nothing
   NkClosed two[2];
   for(int k = 0; k < 2; k++)
     {
      two[k].paper = (k == 1);
      two[k].open_time = 0;
      two[k].close_time = 100;
      two[k].engine = 0;
      two[k].base = "CASE";
      two[k].side = NK_BUY;
      two[k].net = -100.0;
      two[k].equity_at_entry = 10000.0;
      two[k].r = -1.0;
      two[k].label = "sl";
     }
   double none_net[], none_base[];
   NkBotResult small, large;
   NkBotResultCalc(two, 2, none_net, none_base, 0, 9900.0, 0, 0, small);
   NkBotResultCalc(two, 2, none_net, none_base, 0, 59900.0, 0, 0, large);
   t.Near(small.day_pct, -1.0, 1e-9, "a paper trade does not count toward the loss limits");
   t.Near(large.day_pct, small.day_pct, 0.0, "a deposit does not change the day's %");
   t.Near(large.drawdown_pct, small.drawdown_pct, 0.0, "a deposit does not change the drawdown %");
   //--- adaptive risk --------------------------------------------------------
   n = ArrayRange(NK_EFF_CASES, 0);
   for(int i = 0; i < n; i++)
     {
      NkRiskConfig c;
      NkRiskDefaults(c);
      c.dd_steps = 0;
      for(int k = 0; k < 3; k++)
         if(NK_EFF_CASES[i][3 + 2 * k] > 0)
           {
            c.dd_step_at[c.dd_steps] = NK_EFF_CASES[i][3 + 2 * k];
            c.dd_step_mult[c.dd_steps] = NK_EFF_CASES[i][4 + 2 * k];
            c.dd_steps++;
           }
      c.high_vol_atr_ratio = NK_EFF_CASES[i][9];
      c.high_vol_multiplier = NK_EFF_CASES[i][10];
      t.Near(NkEffectiveRiskPct(NK_EFF_CASES[i][0], NK_EFF_CASES[i][1], NK_EFF_CASES[i][2], c), NK_EFF_CASES[i][11],
             1e-12, "adaptive risk case " + IntegerToString(i));
     }
   NkRiskConfig parsed;
   NkRiskDefaults(parsed);
   t.Check(NkParseDrawdownSteps("5:0.5, 10:0.25", parsed) && parsed.dd_steps == 2 && parsed.dd_step_at[1] == 10.0
           && parsed.dd_step_mult[1] == 0.25, "drawdown steps are read from text");
   t.Check(!NkParseDrawdownSteps("5:1.5", parsed), "a multiplier above 1 is refused");
   t.Check(NkParseDrawdownSteps("", parsed) && parsed.dd_steps == 0, "no steps");
   //--- the checks before an order -----------------------------------------
   n = ArrayRange(NK_CHECK_CASES, 0);
   int n_pos = ArrayRange(NK_CHECK_OPEN, 0);
   int n_news = ArrayRange(NK_CHECK_NEWS, 0);
   for(int i = 0; i < n; i++)
     {
      NkSignal signal;
      NkSignalClear(signal);
      signal.base = NK_CHECK_BASE[i];
      signal.symbol = NK_CHECK_BASE[i];
      signal.side = (int)NK_CHECK_CASES[i][0];
      signal.entry = NK_CHECK_CASES[i][1];
      signal.sl = NK_CHECK_CASES[i][2];
      signal.tp = signal.entry + (signal.entry - signal.sl) * 2.0;
      signal.expires = (datetime)(long)NK_CHECK_CASES[i][3];
      signal.atr_ratio = NK_CHECK_CASES[i][4];
      NkTick tick;
      tick.bid = NK_CHECK_CASES[i][5];
      tick.ask = NK_CHECK_CASES[i][6];
      datetime now = (datetime)(long)NK_CHECK_CASES[i][7];
      tick.time = now;
      NkSpec spec;
      spec.name = NK_CHECK_BASE[i];
      spec.base = NK_CHECK_BASE[i];
      spec.max_spread_points = NK_CHECK_CASES[i][8];
      spec.digits = (int)NK_CHECK_CASES[i][35];
      spec.point = NK_CHECK_CASES[i][36];
      spec.tick_size = NK_CHECK_CASES[i][37];
      spec.tick_value = NK_CHECK_CASES[i][38];
      spec.vol_min = NK_CHECK_CASES[i][39];
      spec.vol_max = NK_CHECK_CASES[i][40];
      spec.vol_step = NK_CHECK_CASES[i][41];
      spec.crypto = (NK_CHECK_CASES[i][45] != 0);
      spec.index = false;                   // the reference has no index CFD (PRD 16 B55)
      NkAccountState s;
      NkAccountStateClear(s);
      s.equity = NK_CHECK_CASES[i][9];
      s.day_pct = NK_CHECK_CASES[i][11];
      s.drawdown_pct = NK_CHECK_CASES[i][12];
      s.week_pct = NK_CHECK_CASES[i][13];
      s.open_total = (int)NK_CHECK_CASES[i][14];
      s.open_on_symbol = (int)NK_CHECK_CASES[i][15];
      s.trades_today = (int)NK_CHECK_CASES[i][16];
      s.open_risk_pct = NK_CHECK_CASES[i][17];
      for(int k = 0; k < n_pos; k++)
        {
         if((int)NK_CHECK_OPEN[k][0] != i)
            continue;
         int at = ArraySize(s.open_bases);
         ArrayResize(s.open_bases, at + 1);
         ArrayResize(s.open_sides, at + 1);
         s.open_bases[at] = NK_CHECK_OPEN_BASE[k];
         s.open_sides[at] = (int)NK_CHECK_OPEN[k][1];
        }
      NkRiskConfig c;
      NkRiskDefaults(c);
      c.risk_per_trade_pct = NK_CHECK_CASES[i][18];
      c.max_daily_loss_pct = NK_CHECK_CASES[i][19];
      c.max_drawdown_pct = NK_CHECK_CASES[i][20];
      c.max_weekly_loss_pct = NK_CHECK_CASES[i][21];
      c.max_open_total = (int)NK_CHECK_CASES[i][22];
      c.max_open_per_symbol = (int)NK_CHECK_CASES[i][23];
      c.max_trades_per_symbol_per_day = (int)NK_CHECK_CASES[i][24];
      c.min_lot_max_risk_pct = NK_CHECK_CASES[i][25];
      c.max_open_risk_pct = NK_CHECK_CASES[i][26];
      c.max_same_currency_direction = (int)NK_CHECK_CASES[i][27];
      c.news_enabled = (NK_CHECK_CASES[i][28] != 0);
      c.dd_steps = 0;
      for(int k = 0; k < 2; k++)
         if(NK_CHECK_CASES[i][29 + 2 * k] > 0)
           {
            c.dd_step_at[c.dd_steps] = NK_CHECK_CASES[i][29 + 2 * k];
            c.dd_step_mult[c.dd_steps] = NK_CHECK_CASES[i][30 + 2 * k];
            c.dd_steps++;
           }
      c.high_vol_atr_ratio = NK_CHECK_CASES[i][33];
      c.high_vol_multiplier = NK_CHECK_CASES[i][34];
      c.rollover_utc_min = (int)NK_CHECK_CASES[i][46];
      CNkNews news;
      for(int k = 0; k < n_news; k++)
         if((int)NK_CHECK_NEWS[k][0] == i)
            news.AddEvent((datetime)(long)NK_CHECK_NEWS[k][1], NK_CHECK_NEWS_CUR[k], "event");
      NkRiskDecision d;
      NkCheckEntry(signal, spec, tick, c, s, now, GetPointer(news), NK_CHECK_CASES[i][10], d);
      string label = "check case " + IntegerToString(i) + " (" + NK_CHECK_INTENT[i] + ")";
      t.EqualL((long)d.verdict, (long)NK_CHECK_CASES[i][42], label + ": verdict (" + d.reason + ")");
      t.Near(d.volume, NK_CHECK_CASES[i][43], 1e-9, label + ": volume");
      if(d.verdict == NK_ALLOW)
         t.Near(d.risk_pct, NK_CHECK_CASES[i][44], 1e-6, label + ": risk %");
      t.Contains(d.reason, NK_CHECK_KEYWORD[i], label + ": reason");
     }
   t.EqualL(NK_CHECK_WIDTH, 47, "the case table has the columns this test reads");
   t.Check(NkCrossesRollover(D'2026.11.17 20:30', D'2026.11.17 21:30', 21 * 60), "a hold across 21:00 crosses the rollover");
   t.Check(!NkCrossesRollover(D'2026.11.17 21:30', D'2026.11.18 20:59', 21 * 60), "a hold that ends before the next one does not");
   t.Check(NkIsCryptoBase("BTCUSD") && NkIsCryptoBase("ETHUSD") && !NkIsCryptoBase("EURUSD") && !NkIsCryptoBase("XAUUSD"),
           "crypto pairs are told apart by their base");
   t.EqualS(NkCryptoRefused("BTCUSD"), "", "BTCUSD is the one crypto pair the EA trades");
   t.Check(StringLen(NkCryptoRefused("ETHUSD")) > 0 && StringLen(NkCryptoRefused("XRPUSD")) > 0, "other crypto pairs are refused");
   t.EqualS(NkCryptoRefused("EURUSD"), "", "forex is not crypto");
   //--- currency legs, drift, weekend
   t.EqualL(NkCurrencyLeg("EURUSD", NK_SELL, "USD"), 1, "EURUSD sell is long USD");
   t.EqualL(NkCurrencyLeg("EURUSD", NK_SELL, "EUR"), -1, "EURUSD sell is short EUR");
   t.EqualL(NkCurrencyLeg("XAUUSD", NK_BUY, "JPY"), 0, "XAUUSD holds no JPY");
   NkRiskConfig dc;
   NkRiskDefaults(dc);
   NkSignal ds;
   NkSignalClear(ds);
   ds.side = NK_BUY;
   ds.entry = 2650.0;
   ds.sl = 2640.0;
   ds.tp = 2670.0;
   NkSpec gold;
   gold.point = 0.001;
   gold.digits = 3;
   NkTick q;
   q.bid = 2652.8;
   q.ask = 2653.0;
   q.time = 0;
   double moved = 0.0;
   t.EqualS(NkEntryDrift(ds, gold, q, dc, moved), "", "a move of 0.30 of the stop is inside the cap");
   q.ask = 2653.01;
   t.Check(StringLen(NkEntryDrift(ds, gold, q, dc, moved)) > 0, "a move beyond 0.30 of the stop is refused");
   t.Near(NkMaxDriftPrice(ds, dc), 3.0, 1e-9, "the drift cap in price");
   //--- B40: a position is added only to a group that is not in loss (tests/test_groups.py, same numbers)
   NkSignal g_signal;
   g_signal.base = "XAUUSD";
   g_signal.side = NK_BUY;
   g_signal.entry = 2000.0;
   g_signal.sl = 1995.0;
   g_signal.tp = 2010.0;
   g_signal.expires = 0;
   g_signal.atr_ratio = 0.0;
   NkTick g_tick;
   g_tick.bid = 1999.9;
   g_tick.ask = 2000.0;
   g_tick.time = (datetime)1763400000;
   NkSpec g_spec;
   g_spec.name = "XAUUSDm";
   g_spec.base = "XAUUSD";
   g_spec.digits = 3;
   g_spec.point = 0.001;
   g_spec.tick_size = 0.001;
   g_spec.tick_value = 0.1;
   g_spec.vol_min = 0.01;
   g_spec.vol_max = 200.0;
   g_spec.vol_step = 0.01;
   g_spec.max_spread_points = 300.0;
   g_spec.crypto = false;
   g_spec.index = false;
   NkRiskConfig gc;
   NkRiskDefaults(gc);
   t.Check(!gc.no_add_to_losing_group && !gc.group_exits && gc.max_open_per_symbol == 1,
           "the reference's defaults: one position a symbol, no group rules");
   gc.max_open_total = 6;
   gc.max_open_per_symbol = 6;
   gc.max_trades_per_symbol_per_day = 6;
   gc.news_enabled = false;
   NkAccountState gs;
   NkAccountStateClear(gs);
   gs.equity = 10000.0;
   gs.open_total = 2;
   gs.open_on_symbol = 2;
   gs.group_open = 2;
   gs.group_net = -12.5;
   NkRiskDecision gd;
   NkCheckEntry(g_signal, g_spec, g_tick, gc, gs, (datetime)1763400000, NULL, 500.0, gd);
   t.EqualL((long)gd.verdict, (long)NK_ALLOW, "without the guard a losing group does not block (the reference)");
   gc.no_add_to_losing_group = true;
   NkCheckEntry(g_signal, g_spec, g_tick, gc, gs, (datetime)1763400000, NULL, 500.0, gd);
   t.EqualL((long)gd.verdict, (long)NK_BLOCK, "no adding to a group in loss (B40)");
   t.Contains(gd.reason, "losing group", "the reason says so");
   t.Contains(gd.reason, "2 open buy XAUUSD", "and names the group");
   gs.group_net = 0.0;
   NkCheckEntry(g_signal, g_spec, g_tick, gc, gs, (datetime)1763400000, NULL, 500.0, gd);
   t.EqualL((long)gd.verdict, (long)NK_ALLOW, "a flat group may be added to");
   gs.group_net = 8.0;
   NkCheckEntry(g_signal, g_spec, g_tick, gc, gs, (datetime)1763400000, NULL, 500.0, gd);
   t.EqualL((long)gd.verdict, (long)NK_ALLOW, "a group in profit may be added to");
   gs.group_open = 0;
   gs.group_net = -50.0;
   NkCheckEntry(g_signal, g_spec, g_tick, gc, gs, (datetime)1763400000, NULL, 500.0, gd);
   t.EqualL((long)gd.verdict, (long)NK_ALLOW, "the other side's trades are no group of this signal");
   gc.max_open_total = 8;
   gs.open_total = 6;
   gs.open_on_symbol = 6;
   gs.group_open = 6;
   gs.group_net = -1.0;
   NkCheckEntry(g_signal, g_spec, g_tick, gc, gs, (datetime)1763400000, NULL, 500.0, gd);
   t.Contains(gd.reason, "open trades on XAUUSD >= max 6", "the count cap is checked before the group");
   //--- B46: no trade whose stop-out would pass a loss limit (tests/test_risk_limits.py, same numbers). A 100 USD
   //    account: 0.5% is below the smallest lot, which risks 5 USD = 5% here; limits 20% a day, 60% drawdown
   NkRiskConfig lc;
   NkRiskDefaults(lc);
   t.Check(!lc.entry_within_loss_limits, "the reference's default: a limit is read after a loss only");
   lc.max_open_total = 6;
   lc.max_open_per_symbol = 6;
   lc.max_trades_per_symbol_per_day = 6;
   lc.news_enabled = false;
   lc.min_lot_max_risk_pct = 10.0;
   lc.max_daily_loss_pct = 20.0;
   lc.max_drawdown_pct = 60.0;
   lc.entry_within_loss_limits = true;
   NkAccountState ls;
   NkAccountStateClear(ls);
   ls.equity = 100.0;
   NkRiskDecision ld;
   NkCheckEntry(g_signal, g_spec, g_tick, lc, ls, (datetime)1763400000, NULL, 500.0, ld);
   t.EqualL((long)ld.verdict, (long)NK_ALLOW, "a fresh day: the smallest lot's 5% fits in 20%");
   t.Near(ld.risk_pct, 5.0, 1e-9, "... and 5% is what it risks");
   ls.day_pct = -15.0;
   NkCheckEntry(g_signal, g_spec, g_tick, lc, ls, (datetime)1763400000, NULL, 500.0, ld);
   t.EqualL((long)ld.verdict, (long)NK_ALLOW, "a trade that would land exactly on the limit fits");
   ls.day_pct = -15.01;
   NkCheckEntry(g_signal, g_spec, g_tick, lc, ls, (datetime)1763400000, NULL, 500.0, ld);
   t.EqualL((long)ld.verdict, (long)NK_BLOCK, "one that would pass it is refused: blocked, the EA is not switched off");
   t.Contains(ld.reason, "5.00% risk does not fit today's loss limit: 4.99% left of 20%", "the reason gives the room left");
   lc.entry_within_loss_limits = false;
   NkCheckEntry(g_signal, g_spec, g_tick, lc, ls, (datetime)1763400000, NULL, 500.0, ld);
   t.EqualL((long)ld.verdict, (long)NK_ALLOW, "switched off: the old path");
   lc.entry_within_loss_limits = true;
   ls.day_pct = -8.0;
   ls.open_total = 1;
   ls.open_risk_pct = 8.0;
   NkCheckEntry(g_signal, g_spec, g_tick, lc, ls, (datetime)1763400000, NULL, 500.0, ld);
   t.EqualL((long)ld.verdict, (long)NK_BLOCK, "the open trades' risk counts: 8% lost + 8% open leaves 4%");
   t.Contains(ld.reason, "4.00% left of 20%", "... said so");
   ls.floating_pct = -3.0;
   NkCheckEntry(g_signal, g_spec, g_tick, lc, ls, (datetime)1763400000, NULL, 500.0, ld);
   t.EqualL((long)ld.verdict, (long)NK_ALLOW, "a floating loss is part of that trade's risk, not counted twice (7% left)");
   ls.day_pct = -4.0;
   ls.floating_pct = 4.0;
   NkCheckEntry(g_signal, g_spec, g_tick, lc, ls, (datetime)1763400000, NULL, 500.0, ld);
   t.EqualL((long)ld.verdict, (long)NK_BLOCK, "a floating profit buys no room: at its stop that trade loses its 8%");
   t.Contains(ld.reason, "4.00% left of 20%", "... 8% closed loss + 8% leaves 4%");
   NkAccountStateClear(ls);
   ls.equity = 100.0;
   ls.drawdown_pct = 56.0;
   NkCheckEntry(g_signal, g_spec, g_tick, lc, ls, (datetime)1763400000, NULL, 500.0, ld);
   t.EqualL((long)ld.verdict, (long)NK_BLOCK, "the drawdown limit is asked the same way");
   t.Contains(ld.reason, "does not fit the drawdown limit: 4.00% left of 60%", "... and named");
   ls.drawdown_pct = 0.0;
   ls.week_pct = -21.0;
   NkCheckEntry(g_signal, g_spec, g_tick, lc, ls, (datetime)1763400000, NULL, 500.0, ld);
   t.EqualL((long)ld.verdict, (long)NK_ALLOW, "no weekly limit set: the week is not asked");
   lc.max_weekly_loss_pct = 25.0;
   NkCheckEntry(g_signal, g_spec, g_tick, lc, ls, (datetime)1763400000, NULL, 500.0, ld);
   t.EqualL((long)ld.verdict, (long)NK_BLOCK, "the weekly limit, when set");
   t.Contains(ld.reason, "this week's loss limit: 4.00% left of 25%", "... and named");
   ls.week_pct = -25.0;
   NkCheckEntry(g_signal, g_spec, g_tick, lc, ls, (datetime)1763400000, NULL, 500.0, ld);
   t.EqualL((long)ld.verdict, (long)NK_FORCE_OFF, "a limit already reached still switches the EA off (EA-FR-20)");
   //--- B50: the drawdown limit is used up when less than one trade's own risk (0.5% here) is left of it and no
   //    real EA trade is open (tests/test_risk_limits.py, same numbers)
   lc.max_weekly_loss_pct = 0.0;
   NkAccountStateClear(ls);
   ls.equity = 100.0;
   ls.drawdown_pct = 59.61;
   t.EqualS(NkAccountBreach(ls, lc), "drawdown 59.61% of 60%: no trade fits", "0.39% left of 60%: no trade of 0.5% fits");
   NkCheckEntry(g_signal, g_spec, g_tick, lc, ls, (datetime)1763400000, NULL, 500.0, ld);
   t.EqualL((long)ld.verdict, (long)NK_FORCE_OFF, "... and a signal then switches the EA off, as at the limit");
   ls.drawdown_pct = 59.5;
   t.EqualS(NkAccountBreach(ls, lc), "", "exactly one trade's risk left: one more fits");
   ls.drawdown_pct = 59.51;
   t.EqualS(NkAccountBreach(ls, lc), "drawdown 59.51% of 60%: no trade fits", "0.49% left: used up");
   ls.open_real = 1;
   t.EqualS(NkAccountBreach(ls, lc), "", "while a real EA trade is open nothing is decided: it can bring the drawdown back");
   ls.open_real = 0;
   lc.entry_within_loss_limits = false;
   t.EqualS(NkAccountBreach(ls, lc), "", "with the input off the limit is the reference's: reached or not");
   lc.entry_within_loss_limits = true;
   ls.drawdown_pct = 60.0;
   t.EqualS(NkAccountBreach(ls, lc), "drawdown 60.00% >= limit 60%", "at the limit itself the old reason stays");
   //--- one trade's own risk follows the drawdown steps (EA-FR-26): from 50% a trade risks half, 0.25%
   lc.dd_steps = 1;
   lc.dd_step_at[0] = 50.0;
   lc.dd_step_mult[0] = 0.5;
   ls.drawdown_pct = 59.7;
   t.EqualS(NkAccountBreach(ls, lc), "", "0.3% left and a trade risks 0.25%: it fits");
   ls.drawdown_pct = 59.8;
   t.EqualS(NkAccountBreach(ls, lc), "drawdown 59.80% of 60%: no trade fits", "0.2% left: used up");
   lc.dd_steps = 0;
   //--- no drawdown limit, or a day that is nearly used up: nothing of this (a day starts again by itself)
   lc.max_drawdown_pct = 0.0;
   ls.drawdown_pct = 59.9;
   t.EqualS(NkAccountBreach(ls, lc), "", "no drawdown limit: nothing to use up");
   lc.max_drawdown_pct = 60.0;
   ls.drawdown_pct = 0.0;
   ls.day_pct = -19.9;
   t.EqualS(NkAccountBreach(ls, lc), "", "0.1% left of the day: its signals are refused, the EA stays on");
   double l_net[2] = {-3.0, 5.0};
   double l_base[2] = {100.0, 0.0};
   t.Near(NkFloatingPct(l_net, l_base, 2, 200.0), -0.5, 1e-9, "the floating result: each trade on the equity it was sized on");
   t.Near(NkFloatingPct(l_net, l_base, 0, 200.0), 0.0, 1e-12, "no open trade: nothing floats");
   //--- B51: a symbol's own risk % (tests/test_risk_by_symbol.py, same numbers). EURUSD buy 1.10000, stop 1.09900:
   //    10 pips, 100 USD a lot. Gold as above: 500 USD a lot. Equity 10,000 unless said
   NkSignal e_signal;
   NkSignalClear(e_signal);
   e_signal.base = "EURUSD";
   e_signal.side = NK_BUY;
   e_signal.entry = 1.10000;
   e_signal.sl = 1.09900;
   e_signal.tp = 1.10200;
   e_signal.expires = 0;
   e_signal.atr_ratio = 0.0;
   NkTick e_tick;
   e_tick.bid = 1.09992;
   e_tick.ask = 1.10000;
   e_tick.time = (datetime)1763400000;
   NkSpec e_spec;
   e_spec.name = "EURUSDm";
   e_spec.base = "EURUSD";
   e_spec.digits = 5;
   e_spec.point = 0.00001;
   e_spec.tick_size = 0.00001;
   e_spec.tick_value = 1.0;
   e_spec.vol_min = 0.01;
   e_spec.vol_max = 200.0;
   e_spec.vol_step = 0.01;
   e_spec.max_spread_points = 15.0;
   e_spec.crypto = false;
   e_spec.index = false;
   datetime r_now = (datetime)1763400000;
   NkRiskConfig rc;
   NkRiskDefaults(rc);
   t.EqualL(rc.risk_symbols, 0, "the reference's default: one risk % for every symbol");
   rc.max_open_total = 6;
   rc.max_open_per_symbol = 6;
   rc.max_trades_per_symbol_per_day = 6;
   rc.news_enabled = false;
   NkAccountState rs;
   NkAccountStateClear(rs);
   rs.equity = 10000.0;
   NkRiskDecision rd;
   NkCheckEntry(e_signal, e_spec, e_tick, rc, rs, r_now, NULL, 100.0, rd);
   t.EqualL((long)rd.verdict, (long)NK_ALLOW, "no list: EURUSD is sized by RiskPerTradePct");
   t.Near(rd.volume, 0.50, 1e-9, "... 0.5% of 10,000 over 100 USD a lot: 0.50 lots");
   t.Near(rd.risk_pct, 0.5, 1e-9, "... risking 0.5%");
   t.EqualS(NkParseRiskBySymbol("EURUSD=2", rc), "", "EURUSD=2 reads");
   NkCheckEntry(e_signal, e_spec, e_tick, rc, rs, r_now, NULL, 100.0, rd);
   t.EqualL((long)rd.verdict, (long)NK_ALLOW, "EURUSD=2: allowed");
   t.Near(rd.volume, 2.00, 1e-9, "... 2.00 lots");
   t.Near(rd.risk_pct, 2.0, 1e-9, "... risking 2%");
   t.Near(rd.risk_amount, 200.0, 1e-9, "... 200 USD");
   NkCheckEntry(g_signal, g_spec, g_tick, rc, rs, r_now, NULL, 500.0, rd);
   t.Near(rd.volume, 0.10, 1e-9, "a symbol that is not named keeps RiskPerTradePct: gold 0.10 lots");
   t.Near(rd.risk_pct, 0.5, 1e-9, "... risking 0.5%");
   NkRiskConfig r_copy = rc;
   t.Near(NkBaseRiskPct(r_copy, "EURUSD"), 2.0, 1e-12, "a copy of the settings carries the list (Entry::Decide copies them)");
   t.Near(NkBaseRiskPct(r_copy, "GBPUSD"), 0.5, 1e-12, "... and the general number for every other symbol");
   t.EqualS(NkParseRiskBySymbol("XAUUSD=0.25", rc), "", "a smaller number for a symbol reads too");
   NkCheckEntry(g_signal, g_spec, g_tick, rc, rs, r_now, NULL, 500.0, rd);
   t.Near(rd.volume, 0.05, 1e-9, "XAUUSD=0.25: gold 0.05 lots");
   t.Near(rd.risk_pct, 0.25, 1e-9, "... risking 0.25%");
   //--- the drawdown steps act on the symbol's own number (EA-FR-26)
   t.EqualS(NkParseRiskBySymbol("EURUSD=2", rc), "", "the list is replaced, not added to");
   t.Near(NkBaseRiskPct(rc, "XAUUSD"), 0.5, 1e-12, "... gold is back at the general number");
   rc.dd_steps = 1;
   rc.dd_step_at[0] = 5.0;
   rc.dd_step_mult[0] = 0.5;
   rs.drawdown_pct = 6.0;
   NkCheckEntry(e_signal, e_spec, e_tick, rc, rs, r_now, NULL, 100.0, rd);
   t.Near(rd.volume, 1.00, 1e-9, "from 5% drawdown the risk is halved: EURUSD 1.00 lots");
   t.Near(rd.risk_pct, 1.0, 1e-9, "... risking 1%");
   rc.dd_steps = 0;
   rs.drawdown_pct = 0.0;
   //--- the open-risk cap reads the larger size
   rc.max_open_risk_pct = 2.0;
   rs.open_total = 1;
   rs.open_risk_pct = 0.5;
   NkCheckEntry(e_signal, e_spec, e_tick, rc, rs, r_now, NULL, 100.0, rd);
   t.EqualL((long)rd.verdict, (long)NK_BLOCK, "MaxOpenRiskPct still caps it: 0.5% open + 2% is over 2%");
   t.Contains(rd.reason, "open risk would be 2.50% of equity > max 2%", "... said so");
   NkCheckEntry(g_signal, g_spec, g_tick, rc, rs, r_now, NULL, 500.0, rd);
   t.EqualL((long)rd.verdict, (long)NK_ALLOW, "... while gold's 0.5% still fits");
   rc.max_open_risk_pct = 0.0;
   rs.open_total = 0;
   rs.open_risk_pct = 0.0;
   //--- B46 reads the larger size too: 20% a day, 60% drawdown
   rc.entry_within_loss_limits = true;
   rc.max_daily_loss_pct = 20.0;
   rc.max_drawdown_pct = 60.0;
   rs.day_pct = -18.0;
   NkCheckEntry(e_signal, e_spec, e_tick, rc, rs, r_now, NULL, 100.0, rd);
   t.EqualL((long)rd.verdict, (long)NK_ALLOW, "2% left of the day: an EURUSD trade of 2% lands exactly on the limit and fits");
   rs.day_pct = -18.5;
   NkCheckEntry(e_signal, e_spec, e_tick, rc, rs, r_now, NULL, 100.0, rd);
   t.EqualL((long)rd.verdict, (long)NK_BLOCK, "1.5% left: it is refused");
   t.Contains(rd.reason, "2.00% risk does not fit today's loss limit: 1.50% left of 20%", "... with the room left");
   NkCheckEntry(g_signal, g_spec, g_tick, rc, rs, r_now, NULL, 500.0, rd);
   t.EqualL((long)rd.verdict, (long)NK_ALLOW, "... and gold's 0.5% is not");
   rs.day_pct = 0.0;
   //--- a small account: 100 USD, the smallest lot while it risks at most 10%
   rc.min_lot_max_risk_pct = 10.0;
   rs.equity = 100.0;
   NkCheckEntry(e_signal, e_spec, e_tick, rc, rs, r_now, NULL, 100.0, rd);
   t.Near(rd.volume, 0.02, 1e-9, "100 USD, EURUSD=2, a 10-pip stop: 0.02 lots");
   t.Near(rd.risk_pct, 2.0, 1e-9, "... risking 2%");
   t.EqualS(NkParseRiskBySymbol("EURUSD=20", rc), "", "EURUSD=20 reads");
   NkCheckEntry(e_signal, e_spec, e_tick, rc, rs, r_now, NULL, 100.0, rd);
   t.EqualL((long)rd.verdict, (long)NK_ALLOW, "EURUSD=20 on a fresh day of 20%: it fits exactly");
   t.Near(rd.volume, 0.20, 1e-9, "... 0.20 lots");
   t.EqualS(NkParseRiskBySymbol("EURUSD=2", rc), "", "back to EURUSD=2");
   e_signal.sl = 1.09700;
   NkCheckEntry(e_signal, e_spec, e_tick, rc, rs, r_now, NULL, 300.0, rd);
   t.Near(rd.volume, 0.01, 1e-9, "a 30-pip stop: 2% buys less than the smallest lot, which is traded");
   t.Near(rd.risk_pct, 3.0, 1e-9, "... risking 3%, more than the 2% asked");
   t.Contains(rd.reason, "minimum lot: 3.0% of equity at risk (cap 10%)", "... and the reason says so");
   e_signal.sl = 1.09860;
   NkCheckEntry(e_signal, e_spec, e_tick, rc, rs, r_now, NULL, 140.0, rd);
   t.Near(rd.volume, 0.01, 1e-9, "a 14-pip stop, 100 USD: 0.0143 lots is rounded down to 0.01");
   rs.equity = 1000.0;
   NkCheckEntry(e_signal, e_spec, e_tick, rc, rs, r_now, NULL, 140.0, rd);
   t.Near(rd.volume, 0.14, 1e-9, "... 1,000 USD: 0.14 lots");
   rs.equity = 7000.0;
   NkCheckEntry(e_signal, e_spec, e_tick, rc, rs, r_now, NULL, 140.0, rd);
   t.Near(rd.volume, 1.00, 1e-9, "... 7,000 USD: 1.00 lots");
   e_signal.sl = 1.09900;
   //--- B50 with a list: "one trade's own risk" is the smallest risk of the symbols that are traded, so the EA
   //    goes Off when a trade of none of them fits, and not before
   rs.equity = 100.0;
   rs.drawdown_pct = 59.0;
   t.Near(NkSmallestRiskPct(rc), 0.5, 1e-12, "not told which symbols are traded: the general number, as before B51");
   string r_traded[2] = {"XAUUSD", "EURUSD"};
   NkRiskTradedSymbols(rc, r_traded, 2);
   t.Near(NkSmallestRiskPct(rc), 0.5, 1e-12, "gold at the general 0.5% beside EURUSD=2: 0.5% is the smallest");
   t.EqualS(NkAccountBreach(rs, rc), "", "1% left: a gold trade of 0.5% still fits, the EA stays on");
   NkCheckEntry(e_signal, e_spec, e_tick, rc, rs, r_now, NULL, 100.0, rd);
   t.EqualL((long)rd.verdict, (long)NK_BLOCK, "... and the EURUSD signal of 2% is refused, not a switch to Off");
   t.Contains(rd.reason, "2.00% risk does not fit the drawdown limit: 1.00% left of 60%", "... with its reason");
   rs.drawdown_pct = 59.61;
   t.EqualS(NkAccountBreach(rs, rc), "drawdown 59.61% of 60%: no trade fits", "0.39% left: not even gold fits, used up");
   string r_only[1] = {"EURUSD"};
   NkRiskTradedSymbols(rc, r_only, 1);
   t.Near(NkSmallestRiskPct(rc), 2.0, 1e-12, "EURUSD the only traded symbol: its 2% is the smallest");
   rs.drawdown_pct = 59.0;
   t.EqualS(NkAccountBreach(rs, rc), "drawdown 59.00% of 60%: no trade fits", "... 1% left: no trade fits, said so");
   NkCheckEntry(e_signal, e_spec, e_tick, rc, rs, r_now, NULL, 100.0, rd);
   t.EqualL((long)rd.verdict, (long)NK_FORCE_OFF, "... and the EA switches itself Off instead of refusing signals for ever");
   rs.drawdown_pct = 58.0;
   t.EqualS(NkAccountBreach(rs, rc), "", "exactly 2% left: one more EURUSD trade fits");
   NkCheckEntry(e_signal, e_spec, e_tick, rc, rs, r_now, NULL, 100.0, rd);
   t.EqualL((long)rd.verdict, (long)NK_ALLOW, "... and is taken");
   t.EqualS(NkParseRiskBySymbol("BTCUSD=0.25", rc), "", "BTCUSD=0.25 reads");
   t.Near(NkSmallestRiskPct(rc), 0.5, 1e-12, "a new list is not yet told which symbols are traded: the general number");
   string r_crypto[2] = {"XAUUSD", "BTCUSD"};
   NkRiskTradedSymbols(rc, r_crypto, 2);
   t.Near(NkSmallestRiskPct(rc), 0.25, 1e-12, "... told: BTCUSD's 0.25% is the smallest");
   rs.drawdown_pct = 59.7;
   t.EqualS(NkAccountBreach(rs, rc), "", "0.3% left and BTCUSD risks 0.25%: one more fits");
   rs.drawdown_pct = 59.8;
   t.EqualS(NkAccountBreach(rs, rc), "drawdown 59.80% of 60%: no trade fits", "0.2% left: used up");
   NkRiskTradedSymbols(rc, r_crypto, 0);
   t.Near(NkSmallestRiskPct(rc), 0.5, 1e-12, "no engine switched on: the general number");
   //--- the text is read strictly: a number that cannot be read must not leave a symbol at another risk
   t.EqualS(NkParseRiskBySymbol("EURUSD=2, xauusd=0.25", rc), "", "names in any case, blanks allowed");
   t.EqualL(rc.risk_symbols, 2, "... two symbols");
   t.Near(NkBaseRiskPct(rc, "XAUUSD"), 0.25, 1e-12, "... the name is stored in upper case");
   t.EqualS(NkParseRiskBySymbol("", rc), "", "empty: no list");
   t.EqualL(rc.risk_symbols, 0, "... and the old one is gone");
   t.EqualS(NkParseRiskBySymbol(" , ", rc), "", "blank items are passed over");
   t.Contains(NkParseRiskBySymbol("EURUSD", rc), "is not NAME=number", "a name without a number is refused");
   t.Contains(NkParseRiskBySymbol("=2", rc), "is not NAME=number", "a number without a name");
   t.Contains(NkParseRiskBySymbol("EURUSD=2%", rc), "is not NAME=number", "a % sign");
   t.Contains(NkParseRiskBySymbol("EURUSD=1e2", rc), "is not NAME=number", "an exponent");
   t.Contains(NkParseRiskBySymbol("EURUSD=-1", rc), "is not NAME=number", "a minus sign");
   t.Contains(NkParseRiskBySymbol("EURUSD=2=3", rc), "is not NAME=number", "two = signs");
   t.Contains(NkParseRiskBySymbol("EURUSD=2;XAUUSD=1", rc), "is not NAME=number", "a semicolon between two items");
   t.Contains(NkParseRiskBySymbol("EURUSD=0", rc), "must be above 0 and at most 100", "zero");
   t.Contains(NkParseRiskBySymbol("EURUSD=0,5", rc), "must be above 0 and at most 100", "a decimal comma is read as two items; the first is refused");
   t.Contains(NkParseRiskBySymbol("EURUSD=101", rc), "must be above 0 and at most 100", "above 100");
   t.Contains(NkParseRiskBySymbol("EURUSD=2,eurusd=3", rc), "EURUSD is named twice", "a name given twice");
   t.Contains(NkParseRiskBySymbol("A=1,B=1,C=1,D=1,E=1,F=1,G=1,H=1,I=1", rc), "more than 8 symbols", "nine names");
   t.EqualL(rc.risk_symbols, 0, "a refused text leaves no list behind");
   //--- a listed number must fit the limits it will be held to; exactly at a limit fits (as a trade does, B46)
   NkRiskConfig vc;
   NkRiskDefaults(vc);
   NkParseRiskBySymbol("EURUSD=2", vc);
   t.EqualS(NkRiskBySymbolProblem(vc), "", "2% with the default 2% a day and 10% drawdown: fits");
   NkParseRiskBySymbol("EURUSD=2.5", vc);
   t.Contains(NkRiskBySymbolProblem(vc), "EURUSD=2.5 is above MaxDailyLossPct (2)", "above the day's limit: refused");
   vc.max_daily_loss_pct = 20.0;
   NkParseRiskBySymbol("EURUSD=15", vc);
   t.Contains(NkRiskBySymbolProblem(vc), "EURUSD=15 is above MaxDrawdownPct (10)", "above the drawdown limit");
   vc.max_drawdown_pct = 60.0;
   NkParseRiskBySymbol("EURUSD=20", vc);
   t.EqualS(NkRiskBySymbolProblem(vc), "", "exactly the day's limit: fits");
   vc.max_weekly_loss_pct = 5.0;
   NkParseRiskBySymbol("EURUSD=6", vc);
   t.Contains(NkRiskBySymbolProblem(vc), "EURUSD=6 is above MaxWeeklyLossPct (5)", "above the week's limit, when one is set");
   vc.max_weekly_loss_pct = 0.0;
   vc.max_open_risk_pct = 2.0;
   NkParseRiskBySymbol("XAUUSD=0.25,EURUSD=5", vc);
   t.Contains(NkRiskBySymbolProblem(vc), "EURUSD=5 is above MaxOpenRiskPct (2): no such trade could be opened", "above the open-risk cap, when one is set");
   //--- a listed name must be a symbol that is traded
   string r_bases[2] = {"XAUUSD", "EURUSD"};
   NkParseRiskBySymbol("EURUSD=2,XAUSD=0.1", vc);
   t.EqualS(NkRiskSymbolUnknown(vc, r_bases, 2), "XAUSD", "a mistyped name is found");
   NkParseRiskBySymbol("EURUSD=2,XAUUSD=0.1", vc);
   t.EqualS(NkRiskSymbolUnknown(vc, r_bases, 2), "", "traded names pass");
   t.EqualS(NkRiskSymbolUnknown(vc, r_bases, 0), "EURUSD", "with no engine switched on, any name is unknown");
   NkParseRiskBySymbol("", vc);
   t.EqualS(NkRiskSymbolUnknown(vc, r_bases, 0), "", "no list: nothing to check");
   //--- B54 (2): the risk set for a trade and the risk its size carries, for the panel only
   //    (tests/test_risk_warning.py, same numbers). Gold buy 2000, stop 1995: 500 USD a lot, the smallest lot 5 USD
   NkRiskConfig wc;
   NkRiskDefaults(wc);
   wc.max_open_total = 6;
   wc.max_open_per_symbol = 6;
   wc.max_trades_per_symbol_per_day = 6;
   wc.news_enabled = false;
   NkAccountState ws;
   NkAccountStateClear(ws);
   ws.equity = 10000.0;
   NkRiskDecision wd;
   NkCheckEntry(g_signal, g_spec, g_tick, wc, ws, (datetime)1763400000, NULL, 500.0, wd);
   t.Check(wd.verdict == NK_ALLOW && MathAbs(wd.volume - 0.10) < 1e-9, "an ordinary size: 0.10 lots");
   t.Near(wd.set_pct, 0.5, 1e-9, "... set 0.5%");
   t.Near(wd.size_pct, 0.5, 1e-9, "... and the size carries 0.5% (0.10 x 500 = 50 USD of 10,000)");
   ws.equity = 9990.0;
   NkCheckEntry(g_signal, g_spec, g_tick, wc, ws, (datetime)1763400000, NULL, 500.0, wd);
   t.Near(wd.volume, 0.09, 1e-9, "49.95 USD is 0.0999 lots: rounded down to 0.09");
   t.Near(wd.size_pct, 45.0 / 9990.0 * 100.0, 1e-9, "... which carries 45 USD, less than was set");
   ws.equity = 100.0;
   NkCheckEntry(g_signal, g_spec, g_tick, wc, ws, (datetime)1763400000, NULL, 500.0, wd);
   t.EqualL((long)wd.verdict, (long)NK_BLOCK, "100 USD, no smallest-lot rule: refused");
   t.Near(wd.set_pct, 0.5, 1e-9, "... set 0.5%");
   t.Near(wd.size_pct, 5.0, 1e-9, "... and the smallest lot would have carried 5%: refused, and still shown");
   wc.min_lot_max_risk_pct = 10.0;
   NkCheckEntry(g_signal, g_spec, g_tick, wc, ws, (datetime)1763400000, NULL, 500.0, wd);
   t.Check(wd.verdict == NK_ALLOW && MathAbs(wd.volume - 0.01) < 1e-9, "with MinLotMaxRiskPct 10: the smallest lot");
   t.Near(wd.size_pct, 5.0, 1e-9, "... carrying 5%, ten times the 0.5% set");
   ws.equity = 10000.0;
   ws.open_risk_pct = 1.8;
   wc.max_open_risk_pct = 2.0;
   NkCheckEntry(g_signal, g_spec, g_tick, wc, ws, (datetime)1763400000, NULL, 500.0, wd);
   t.EqualL((long)wd.verdict, (long)NK_BLOCK, "refused after the size, by the open-risk cap");
   t.Check(MathAbs(wd.set_pct - 0.5) < 1e-9 && MathAbs(wd.size_pct - 0.5) < 1e-9, "... both numbers are kept");
   ws.open_total = 6;
   NkCheckEntry(g_signal, g_spec, g_tick, wc, ws, (datetime)1763400000, NULL, 500.0, wd);
   t.Check(wd.set_pct == 0.0 && wd.size_pct == 0.0, "refused before the size: both 0");
   t.End();
  }

#endif // NEKE_TEST_RISK_MQH
