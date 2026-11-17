//+------------------------------------------------------------------+
//| TestIndicators.mqh: Indicators.mqh against the reference's       |
//| values on 1,400 recorded M15 gold bars. Pass: within 1e-6        |
//| relative after warm-up, unavailable on exactly the same bars     |
//| (PRD 9.1). The same bars as tests/test_indicators.py.            |
//+------------------------------------------------------------------+
#ifndef NEKE_TEST_INDICATORS_MQH
#define NEKE_TEST_INDICATORS_MQH

#include <Neke\Indicators.mqh>
#include "TestKit.mqh"
#include "..\cases\IndicatorCases.mqh"

void NkIndicatorBars(CBarCtx &x, const int count)
  {
   x.tf_s = NK_IND_TF_SECONDS;
   x.Resize(count);
   for(int i = 0; i < count; i++)
     {
      x.t[i] = (datetime)NK_IND_TIME[i];
      x.o[i] = NK_IND_OPEN[i];
      x.h[i] = NK_IND_HIGH[i];
      x.l[i] = NK_IND_LOW[i];
      x.c[i] = NK_IND_CLOSE[i];
      x.spread[i] = 0;
     }
  }

void NkTestIndicators(CNkTestKit &t)
  {
   t.Begin("indicators");
   int n = ArraySize(NK_IND_TIME);
   CBarCtx x;
   NkIndicatorBars(x, n);
   double atr[], ema20[], ema200[], pct[], sh[], sl[], h1[], h4[];
   NkAtr(x, 14, atr);
   NkEma(x, 20, ema20);
   NkEma(x, 200, ema200);
   NkAtrPercentile(atr, n, 100, pct);
   NkConfirmedSwings(x, 3, sh, sl);
   NkHtfTrend(x, NK_HTF_H1, h1);
   NkHtfTrend(x, NK_HTF_H4, h4);
   for(int i = 0; i < n; i++)
     {
      string at = " at bar " + IntegerToString(i);
      t.NearRel(atr[i], NK_IND_ATR14[i], 1e-6, "ATR(14)" + at);
      t.NearRel(ema20[i], NK_IND_EMA20[i], 1e-6, "EMA(20)" + at);
      t.NearRel(ema200[i], NK_IND_EMA200[i], 1e-6, "EMA(200)" + at);
      t.NearRel(pct[i], NK_IND_PCT100[i], 1e-6, "ATR rank(100)" + at);
      t.Near(sh[i], NK_IND_SH3[i], 1e-9, "swing high(3)" + at);
      t.Near(sl[i], NK_IND_SL3[i], 1e-9, "swing low(3)" + at);
      t.Near(h1[i], NK_IND_HTF_H1[i], 0.0, "H1 trend" + at);
      t.Near(h4[i], NK_IND_HTF_H4[i], 0.0, "H4 trend" + at);
     }
   t.Check(NkIsNA(atr[12]) && !NkIsNA(atr[13]), "ATR(14) is valid after 14 bars");
   //--- no look-ahead (EA-NFR-3): a value at bar i is the same with or without later bars
   int cut = 900;
   CBarCtx y;
   NkIndicatorBars(y, cut);
   double atr2[], sh2[], sl2[], h1b[];
   NkAtr(y, 14, atr2);
   NkConfirmedSwings(y, 3, sh2, sl2);
   NkHtfTrend(y, NK_HTF_H1, h1b);
   for(int i = 0; i < cut; i++)
     {
      string at = " at bar " + IntegerToString(i);
      t.Near(atr2[i], atr[i], 0.0, "ATR without later bars" + at);
      t.Near(sh2[i], sh[i], 0.0, "swing high without later bars" + at);
      t.Near(sl2[i], sl[i], 0.0, "swing low without later bars" + at);
      t.Near(h1b[i], h1[i], 0.0, "H1 trend without later bars" + at);
     }
   //--- the ATR as of a moment is the last closed bar's
   t.Near(NkAtrAsOf(x, atr, x.t[n - 1] + x.tf_s), atr[n - 1], 0.0, "ATR as of the last bar's close");
   t.Near(NkAtrAsOf(x, atr, x.t[n - 1] + x.tf_s - 1), atr[n - 2], 0.0, "ATR one second before the last bar's close");
   t.Check(NkIsNA(NkAtrAsOf(x, atr, x.t[0])), "no ATR before the first bar closed");
   t.Check(NkVolRatio(atr, n) > 0, "volatility ratio");
   t.EqualL(x.LowerBound(x.t[10]), 10, "lower bound of a bar's own time");
   t.EqualL(x.LowerBound(x.t[10] + 1), 11, "lower bound just after a bar's time");
   t.EqualL(x.UpperBound(x.t[10]), 11, "upper bound of a bar's own time");
   t.EqualS(NkHtfBlock(NK_HTF_H1, NK_BUY, 0.0), "H1 trend warming up", "HTF warming up");
   t.EqualS(NkHtfBlock(NK_HTF_H4, NK_BUY, -1.0), "against the H4 trend", "against the HTF trend");
   t.EqualS(NkHtfBlock(NK_HTF_H4, NK_SELL, -1.0), "", "with the HTF trend");
   t.End();
  }

#endif // NEKE_TEST_INDICATORS_MQH
