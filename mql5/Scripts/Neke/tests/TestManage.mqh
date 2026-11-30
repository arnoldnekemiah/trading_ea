//+------------------------------------------------------------------+
//| TestManage.mqh: Manage.mqh against the 80 recorded management    |
//| cases of the old project (5 price paths x 8 settings x 2 sides): |
//| the exit second, price, label and excursions the lab's exit      |
//| simulation returned (PRD 9.1, Phase 5). The same replay as       |
//| tools/mirror/manage.py simulate_pin / tests/test_management_pins.|
//+------------------------------------------------------------------+
#ifndef NEKE_TEST_MANAGE_MQH
#define NEKE_TEST_MANAGE_MQH

#include <Neke\Manage.mqh>
#include "TestKit.mqh"
#include "..\cases\ManagementCases.mqh"

void NkPinManagement(const int config, NkManagement &m)
  {
   m.breakeven_at_r = NK_PIN_CONFIG[config][0];
   m.trail_atr_mult = NK_PIN_CONFIG[config][1];
   m.trail_after_r = NK_PIN_CONFIG[config][2];
   m.partial_tp_r = NK_PIN_CONFIG[config][3];
   m.partial_fraction = NK_PIN_CONFIG[config][4];
   m.stale_after_bars = (int)NK_PIN_CONFIG[config][5];
   m.stale_min_r = NK_PIN_CONFIG[config][6];
   m.min_step_r = NK_PIN_CONFIG[config][7];
  }

void NkTestManage(CNkTestKit &t)
  {
   t.Begin("manage");
   int n = ArrayRange(NK_PIN_CASES, 0);
   t.EqualL(n, 80, "the 80 recorded cases are all here");
   for(int i = 0; i < n; i++)
     {
      int path = (int)NK_PIN_CASES[i][0];
      int config = (int)NK_PIN_CASES[i][1];
      int side = (int)NK_PIN_CASES[i][2];
      NkManagement m;
      NkPinManagement(config, m);
      NkTrade tr;
      NkTradeClear(tr);
      tr.side = side;
      tr.entry = 1.1000;
      tr.initial_sl = (side == NK_BUY) ? 1.0990 : 1.1010;
      tr.sl = tr.initial_sl;
      tr.tp = (side == NK_BUY) ? 1.1050 : 1.0950;
      tr.open_time = 0;
      tr.tf_seconds = 300;
      double prev = 1.1000;
      double atr_now = (m.trail_atr_mult > 0) ? 0.0004 : NK_NA;
      bool closed = false;
      string label = "";
      double price = 0.0;
      datetime when = 0;
      int first = NK_PIN_PATH_AT[path][0];
      int count = NK_PIN_PATH_AT[path][1];
      for(int k = 0; k < count && !closed; k++)
        {
         double c = NK_PIN_PATH[first + k];
         double high = MathMax(prev, c) + 0.00005;
         double low = MathMin(prev, c) - 0.00005;
         closed = NkPaperBar(tr, m, (datetime)(k * 60), prev, high, low, c, 0.0, atr_now, 5, label, price, when);
         prev = c;
        }
      if(!closed)
        {
         //--- the time exit of the recorded cases: two hours after the entry, at 1.1000
         label = "time";
         price = 1.1000;
         when = 7200;
        }
      double final_price = NkRound(NkBlendedExit(tr.partial_done, tr.partial_price, m.partial_fraction, price), 5);
      string name = NK_PIN_PATH_NAME[path] + "|" + NK_PIN_CONFIG_NAME[config] + "|" + NkSideName(side);
      t.EqualL((long)when, (long)NK_PIN_CASES[i][3], name + ": exit second");
      t.Near(final_price, NK_PIN_CASES[i][4], 1e-9, name + ": exit price");
      t.EqualS(label, NK_PIN_LABEL[(int)NK_PIN_CASES[i][5]], name + ": label");
      t.Near(tr.mfe_r, NK_PIN_CASES[i][6], 1e-6, name + ": MFE");
      t.Near(tr.mae_r, NK_PIN_CASES[i][7], 1e-6, name + ": MAE");
     }
   //--- the manager itself (reference: tests/test_management_parity.py)
   NkManagement m;
   NkManagementOff(m);
   m.breakeven_at_r = 1.0;
   m.trail_atr_mult = 1.0;
   m.trail_after_r = 1.5;
   NkTrade b;
   NkTradeClear(b);
   b.side = NK_BUY;
   b.entry = 1.1000;
   b.initial_sl = 1.0990;
   b.sl = 1.0990;
   b.tp = 1.1050;
   b.tf_seconds = 300;
   NkManagerAfterBar(b, m, 60, 1.1008, 0.0004, 5);
   t.Near(b.sl, 1.0990, 1e-9, "+0.8R: the stop stays");
   NkManagerAfterBar(b, m, 60, 1.1011, 0.0004, 5);
   t.Near(b.sl, 1.1000, 1e-9, "+1R: break-even");
   NkManagerAfterBar(b, m, 60, 1.1020, 0.0004, 5);
   t.Near(b.sl, 1.1016, 1e-9, "+2R: trailed one ATR behind");
   NkManagerAfterBar(b, m, 60, 1.1012, 0.0004, 5);
   t.Near(b.sl, 1.1016, 1e-9, "a stop is never loosened");
   NkManagerAfterBar(b, m, 60, 1.1030, NK_NA, 5);
   t.Near(b.sl, 1.1016, 1e-9, "no ATR known: no trailing");
   //--- the stale check is made once, at its time
   NkManagement st;
   NkManagementOff(st);
   st.stale_after_bars = 2;
   st.stale_min_r = 0.3;
   NkTrade s1;
   NkTradeClear(s1);
   s1.side = NK_BUY;
   s1.entry = 1.1000;
   s1.initial_sl = 1.0990;
   s1.sl = 1.0990;
   s1.tf_seconds = 300;
   t.Check(NkManagerAfterBar(s1, st, 540, 1.1001, NK_NA, 5) == "" && !s1.stale_checked, "too early for the stale check");
   t.Check(NkManagerAfterBar(s1, st, 600, 1.1005, NK_NA, 5) == "" && s1.stale_checked, "in profit at the check: it runs on");
   t.Check(NkManagerAfterBar(s1, st, 660, 1.0995, NK_NA, 5) == "", "never checked again");
   NkTrade s2;
   NkTradeClear(s2);
   s2.side = NK_BUY;
   s2.entry = 1.1000;
   s2.initial_sl = 1.0990;
   s2.sl = 1.0990;
   s2.tf_seconds = 300;
   t.EqualS(NkManagerAfterBar(s2, st, 600, 1.1001, NK_NA, 5), "stale", "+0.1R at the check: stale");
   //--- a minimum step holds back small stop moves
   NkManagement step;
   NkManagementOff(step);
   step.trail_atr_mult = 1.0;
   step.min_step_r = 0.5;
   NkTrade h;
   NkTradeClear(h);
   h.side = NK_BUY;
   h.entry = 1.1000;
   h.initial_sl = 1.0990;
   h.sl = 1.0990;
   h.tf_seconds = 300;
   double prices[4] = {1.1010, 1.1011, 1.1012, 1.1013};
   for(int k = 0; k < 4; k++)
     {
      NkManagerAfterBar(h, step, 60, prices[k], 0.0004, 5);
      t.Near(h.sl, 1.1006, 1e-9, "small improvements are not sent, step " + IntegerToString(k));
     }
   NkManagerAfterBar(h, step, 60, 1.1016, 0.0004, 5);
   t.Near(h.sl, 1.1012, 1e-9, "a move of at least the step is made");
   //--- labels and the exits inside one bar
   t.EqualS(NkStopLabel(NK_BUY, 1.1000, 1.0990, 1.0990, "sl"), "sl", "the original stop");
   t.EqualS(NkStopLabel(NK_BUY, 1.1000, 1.0990, 1.1000, "sl"), "be", "a stop at the entry");
   t.EqualS(NkStopLabel(NK_BUY, 1.1000, 1.0990, 1.1008, "sl"), "trail", "a trailed stop");
   t.EqualS(NkStopLabel(NK_BUY, 1.1000, 1.0990, 1.0980, "sl"), "sl", "a stop widened by hand is still a stop-out");
   t.EqualS(NkStopLabel(NK_BUY, 1.1000, 1.0990, 1.1008, "tp"), "tp", "a target stays a target");
   t.EqualS(NkStopLabel(NK_SELL, 1.1000, 1.1010, 1.1000, "sl"), "be", "break-even on a sell");
   t.EqualS(NkStopLabel(NK_SELL, 1.1000, 1.1010, 1.0992, "sl"), "trail", "a trailed stop on a sell");
   t.EqualS(NkStopLabel(NK_SELL, 1.1000, 1.1010, 1.1020, "sl"), "sl", "a sell's stop widened by hand");
   string reason;
   double px;
   t.Check(NkResolveBarExit(NK_BUY, 1.0990, 1.1010, 1.1020, 1.0980, 0.0, 1.1000, reason, px) && reason == "sl"
           && NkSamePrice(px, 1.0990), "a bar holding stop and target takes the stop first");
   t.Check(NkResolveBarExit(NK_BUY, 1.0990, 1.1010, 1.1005, 1.0970, 0.0, 1.0980, reason, px) && reason == "sl"
           && NkSamePrice(px, 1.0980), "a gap past the stop fills at the open");
   t.Check(NkResolveBarExit(NK_SELL, 1.1010, 1.0990, 1.1000, 1.0985, 0.0002, 1.1000, reason, px) && reason == "tp"
           && NkSamePrice(px, 1.0990), "a sell's target is reached on the ask");
   t.Check(!NkResolveBarExit(NK_SELL, 1.1010, 1.0990, 1.1000, 1.0989, 0.0002, 1.1000, reason, px),
           "a bid low under the target is not enough for a sell");
   t.Check(NkResolveTickExit(NK_BUY, 1.0990, 1.1010, 1.0989, 1.0991, reason, px) && reason == "sl", "a quote at the stop");
   t.Near(NkBlendedExit(true, 1.1010, 0.5, 1.0990), 1.1000, 1e-12, "a partial exit blends into one price");
   t.Near(NkRMultiple(NK_SELL, 1.1000, 1.0980, 1.1010), 2.0, 1e-9, "R of a sell");
   //--- group exits (EA-FR-56, B39): the cases of tests/test_groups.py, same numbers. Gold: 100 USD for 1.000 of
   //    price on one lot. Two buys of 0.05 from 2000 (risk 25) and 2004 (risk 20, swap -1), price now 2006
   NkGroupLeg legs[2];
   legs[0].open_price = 2000.0;
   legs[0].volume = 0.05;
   legs[0].risk_money = 25.0;
   legs[0].net = 30.0;
   legs[0].swap = 0.0;
   legs[1].open_price = 2004.0;
   legs[1].volume = 0.05;
   legs[1].risk_money = 20.0;
   legs[1].net = 9.0;
   legs[1].swap = -1.0;
   double group_r = NkGroupR(legs, 2);
   t.Near(group_r, 39.0 / 45.0, 1e-12, "a group's result is what it made over what it risked");
   NkGroupLeg none[];
   t.Near(NkGroupR(none, 0), 0.0, 1e-12, "no positions, no result");
   t.EqualS(NkGroupExit(2.0, 2.0, 0.6), "group_tp", "the total take-profit at its level");
   t.EqualS(NkGroupExit(1.99, 2.0, 0.6), "", "not before it");
   t.EqualS(NkGroupExit(-0.6, 2.0, 0.6), "group_sl", "the total stop-loss at its level");
   t.EqualS(NkGroupExit(-0.59, 2.0, 0.6), "", "not before it");
   t.EqualS(NkGroupExit(5.0, 0.0, 0.6) + NkGroupExit(-0.9, 2.0, 0.0), "", "0 switches each of them off");
   t.Check(NkIsNA(NkGroupLockR(0.99, 1.0, 0.25)) && NkIsNA(NkGroupLockR(3.0, 0.0, 0.25)), "no lock below its level, or when off");
   t.Near(NkGroupLockR(1.0, 1.0, 0.25), 0.25, 1e-12, "the lock starts at GroupLockR");
   t.Near(NkGroupLockR(1.6, 1.0, 0.25), 0.85, 1e-12, "and follows the result up at the same distance");
   double lock = NkGroupLockR(group_r, 0.5, 0.1);
   double lock_price = NkGroupLockPrice(NK_BUY, legs, 2, lock, 0.001, 0.1);
   t.Near(lock_price, 2004.2, 1e-9, "the lock price: stopped out there together the group keeps the locked gain");
   t.Near(((lock_price - 2000.0) * 100.0 * 0.05 + (lock_price - 2004.0) * 100.0 * 0.05 - 1.0) / 45.0, lock, 1e-9,
          "closed at the lock price the group makes the locked R, swap included");
   NkGroupLeg sells[2];
   sells[0].open_price = 2006.0;
   sells[0].volume = 0.02;
   sells[0].risk_money = 10.0;
   sells[0].net = 12.0;
   sells[0].swap = 0.0;
   sells[1].open_price = 2002.0;
   sells[1].volume = 0.03;
   sells[1].risk_money = 9.0;
   sells[1].net = 6.0;
   sells[1].swap = 0.0;
   double sell_lock = NkGroupLockR(NkGroupR(sells, 2), 0.5, 0.25);
   double sell_stop = NkGroupLockPrice(NK_SELL, sells, 2, sell_lock, 0.001, 0.1);
   t.Check(sell_stop > 2000.0, "a sell group's lock is above the price");
   t.Near(((2006.0 - sell_stop) * 100.0 * 0.02 + (2002.0 - sell_stop) * 100.0 * 0.03) / 19.0, sell_lock, 1e-9,
          "a sell group stopped out at its lock price keeps the locked gain");
   t.Check(NkIsNA(NkGroupLockPrice(NK_BUY, none, 0, 0.5, 0.001, 0.1)) && NkIsNA(NkGroupLockPrice(NK_BUY, legs, 2, 0.5, 0.0, 0.1)),
           "no lock price without positions or without the symbol's tick size");
   t.Check(NkStopImproves(NK_BUY, 1995.0, 2004.2) && !NkStopImproves(NK_BUY, 2005.0, 2004.2), "a buy's stop only moves up");
   t.Check(NkStopImproves(NK_SELL, 2010.0, 2003.0) && !NkStopImproves(NK_SELL, 2001.0, 2003.0), "a sell's stop only moves down");
   t.Check(!NkStopImproves(NK_BUY, 2004.2, 2004.2) && NkStopImproves(NK_BUY, 0.0, 2004.2), "the same price is no move; no stop yet is");
   t.End();
  }

#endif // NEKE_TEST_MANAGE_MQH
