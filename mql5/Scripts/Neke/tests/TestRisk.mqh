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
   t.End();
  }

#endif // NEKE_TEST_RISK_MQH
