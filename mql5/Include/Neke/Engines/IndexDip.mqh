//+------------------------------------------------------------------+
//| IndexDip.mqh: engine E8, the dip in an uptrend on US index CFDs  |
//| (PRD 16 B55; the rule of B53 K2: Connors and Alvarez 2008).      |
//| H1 bars; a day's close is the close of the H1 bar that ends at   |
//| 16:00 New York, Monday to Friday.                                |
//| It has no reference in trading_bot: its twin is the Python       |
//| mirror (tools/mirror/engines.py IndexDip), checked against the   |
//| research code that judged the rule                               |
//| (tools/research/daily_rules.py dip_trades).                      |
//| EXPERIMENTAL: B53 "passes" on the Nasdaq 100 (without a stop)    |
//| and "not refuted" on the S&P 500; it has not passed the gate.    |
//|                                                                  |
//| Buy at a close whose 2-day RSI (Wilder) is under 10 and which is |
//| above its 200-day average; out at the first close above the      |
//| 5-day average (a rule exit), or at the stop: 3 times the 20-day  |
//| average absolute change under that close. Long only; held over  |
//| nights and weekends.                                             |
//+------------------------------------------------------------------+
#ifndef NEKE_INDEX_DIP_MQH
#define NEKE_INDEX_DIP_MQH

#include "Engine.mqh"

#define NK_DIP_RSI_DAYS    2
#define NK_DIP_RSI_BELOW   10.0
#define NK_DIP_TREND_DAYS  200
#define NK_DIP_EXIT_DAYS   5
#define NK_DIP_STOP_MULT   3.0
#define NK_DIP_STOP_DAYS   20
#define NK_DIP_CLOSE_MIN   960      // 16:00 New York
#define NK_DIP_TARGET_R    3.0      // the target every order carries (B55)

//--- what the rule does at a day's close (CBarCtx.dc_why)
#define NK_DIP_HISTORY     0        // fewer than 200 closes before
#define NK_DIP_NO_DIP      1        // flat: the 2-day RSI is not under 10
#define NK_DIP_BELOW_TREND 2        // flat: a dip, but the close is not above its 200-day average
#define NK_DIP_HOLDING     3        // in a position, which goes on
#define NK_DIP_EXITS       4        // the rule leaves its position at this close (no new one the same day)
#define NK_DIP_OPENS       5

class CNkIndexDip : public CNkEngine
  {
public:
                     CNkIndexDip(void)
     {
      kind = NK_ENGINE_INDEX_DIP;
      tf = PERIOD_H1;
      trades_per_day = 1;
     }

   virtual string    ReferenceName(void) const { return("index_dip"); }
   //--- about 400 trading days: the 200-day average and a long stretch of the rule replayed before today
   virtual int       HistoryBars(void) const { return(10000); }
   virtual bool      HasRuleExits(void) const { return(true); }

   virtual bool      Wants(const datetime bar_open_utc) const
     {
      datetime close = bar_open_utc + PeriodSeconds(tf);
      if(NkClockMinutes(close, NK_TZ_NEWYORK) != NK_DIP_CLOSE_MIN)
         return(false);
      int dow = NkDayOfWeek(NkUtcToLocal(close, NK_TZ_NEWYORK));
      return(dow >= 1 && dow <= 5);
     }

   virtual string    Validate(void) const
     {
      if(tf != PERIOD_H1)
         return(label + ": runs on H1 bars only");
      return("");
     }

   virtual string    ParamsJson(void) const
     {
      return(StringFormat("{\"rsi_days\":%d,\"rsi_below\":%s,\"trend_days\":%d,\"exit_days\":%d,\"stop_mult\":%s,"
                          "\"stop_days\":%d,\"close\":\"16:00 America/New_York\",\"target_r\":%s}", NK_DIP_RSI_DAYS,
                          NkJsonNum(NK_DIP_RSI_BELOW), NK_DIP_TREND_DAYS, NK_DIP_EXIT_DAYS, NkJsonNum(NK_DIP_STOP_MULT),
                          NK_DIP_STOP_DAYS, NkJsonNum(NK_DIP_TARGET_R)));
     }

   //--- the days' closes, their numbers, and the rule replayed over them. What is stored at a close reads no later bar
   virtual void      Prepare(CBarCtx &x) const
     {
      int n = x.n;
      ArrayResize(x.dc_of, n);
      ArrayResize(x.dc_rsi, n);
      ArrayResize(x.dc_trend, n);
      ArrayResize(x.dc_exit, n);
      ArrayResize(x.dc_usual, n);
      ArrayResize(x.dc_opens, n);
      ArrayResize(x.dc_why, n);
      ArrayInitialize(x.dc_of, -1);
      ArrayInitialize(x.dc_rsi, NK_NA);
      ArrayInitialize(x.dc_trend, NK_NA);
      ArrayInitialize(x.dc_exit, NK_NA);
      ArrayInitialize(x.dc_usual, NK_NA);
      ArrayInitialize(x.dc_opens, false);
      ArrayInitialize(x.dc_why, NK_DIP_HISTORY);
      int bar[];
      int days = 0;
      for(int k = 0; k < n; k++)
         if(Wants(x.t[k]))
           {
            ArrayResize(bar, days + 1);
            bar[days] = k;
            x.dc_of[k] = days++;
           }
      double up = 0.0, down = 0.0;
      bool in = false;
      double stop = 0.0;
      for(int j = 0; j < days; j++)
        {
         int k = bar[j];
         double c = x.c[k];
         //--- Wilder's RSI(2): an exponential average with weight 1/2 of the rises and of the falls
         if(j >= 1)
           {
            double change = c - x.c[bar[j - 1]];
            double u = MathMax(change, 0.0);
            double f = MathMax(-change, 0.0);
            if(j == 1)
              {
               up = u;
               down = f;
              }
            else
              {
               up += (u - up) / NK_DIP_RSI_DAYS;
               down += (f - down) / NK_DIP_RSI_DAYS;
              }
            if(down > 0)
               x.dc_rsi[k] = 100.0 - 100.0 / (1.0 + up / down);
            else
               x.dc_rsi[k] = (up > 0) ? 100.0 : NK_NA;
           }
         if(j >= NK_DIP_TREND_DAYS - 1)
            x.dc_trend[k] = Mean(x, bar, j, NK_DIP_TREND_DAYS);
         if(j >= NK_DIP_EXIT_DAYS - 1)
            x.dc_exit[k] = Mean(x, bar, j, NK_DIP_EXIT_DAYS);
         if(j >= NK_DIP_STOP_DAYS)
           {
            double sum = 0.0;
            for(int b = j - NK_DIP_STOP_DAYS + 1; b <= j; b++)
               sum += MathAbs(x.c[bar[b]] - x.c[bar[b - 1]]);
            x.dc_usual[k] = sum / NK_DIP_STOP_DAYS;
           }
         if(j < NK_DIP_TREND_DAYS)
            continue;
         if(!in)
           {
            bool dip = (!NkIsNA(x.dc_rsi[k]) && x.dc_rsi[k] < NK_DIP_RSI_BELOW);
            if(dip && c > x.dc_trend[k])
              {
               in = true;
               stop = c - NK_DIP_STOP_MULT * x.dc_usual[k];
               x.dc_opens[k] = true;
               x.dc_why[k] = NK_DIP_OPENS;
              }
            else
               x.dc_why[k] = dip ? NK_DIP_BELOW_TREND : NK_DIP_NO_DIP;
            continue;
           }
         //--- in a position: the stop, touched by the lowest bid since the close before; then the exit
         double low = x.l[k];
         for(int b = bar[j - 1] + 1; b <= k; b++)
            low = MathMin(low, x.l[b]);
         if(low <= stop || c > x.dc_exit[k])
           {
            in = false;
            x.dc_why[k] = NK_DIP_EXITS;
           }
         else
            x.dc_why[k] = NK_DIP_HOLDING;
        }
     }

   //--- the average of the `count` closes to close j
   double            Mean(const CBarCtx &x, const int &bar[], const int j, const int count) const
     {
      double sum = 0.0;
      for(int b = j - count + 1; b <= j; b++)
         sum += x.c[bar[b]];
      return(sum / count);
     }

   virtual void      Evaluate(const CBarCtx &x, const int i, const NkTick &tick, const NkSpec &spec,
                              NkDecision &d) const
     {
      if(i < 0 || i >= x.n || !Wants(x.t[i]) || x.dc_of[i] < 0)
        {
         NkDecisionNone(d, "outside session: not the 16:00 close");
         return;
        }
      switch(x.dc_why[i])
        {
         case NK_DIP_HISTORY:
            NkDecisionNone(d, "not enough history: fewer than 200 daily closes");
            return;
         case NK_DIP_NO_DIP:
            NkDecisionNone(d, NkIsNA(x.dc_rsi[i]) ? "no dip: RSI(2) not available"
                           : StringFormat("no dip: RSI(2) %.1f", x.dc_rsi[i]));
            return;
         case NK_DIP_BELOW_TREND:
            NkDecisionNone(d, StringFormat("against the trend: close %s not above its 200-day average %s",
                                           NkNum(x.c[i], spec.digits), NkNum(x.dc_trend[i], spec.digits)));
            return;
         case NK_DIP_HOLDING:
            NkDecisionNone(d, "the rule is in a position");
            return;
         case NK_DIP_EXITS:
            NkDecisionNone(d, "the rule leaves its position at this close");
            return;
        }
      double entry = tick.ask;
      double sl = x.c[i] - NK_DIP_STOP_MULT * x.dc_usual[i];
      double risk = entry - sl;
      if(!(risk > 0))
        {
         NkDecisionNone(d, "price beyond the stop");
         return;
        }
      double tp = entry + NK_DIP_TARGET_R * risk;
      NkSignalClear(d.signal);
      d.signal.base = spec.base;
      d.signal.symbol = spec.name;
      d.signal.side = NK_BUY;
      d.signal.entry = NkRound(entry, spec.digits);
      d.signal.sl = NkRound(sl, spec.digits);
      d.signal.tp = NkRound(tp, spec.digits);
      d.signal.bar_time = x.t[i];
      d.signal.created = tick.time;
      d.signal.expires = 0;                  // no time exit: held to the rule's exit, the stop or the target
      d.signal.reason = StringFormat("index dip buy: RSI(2) %.1f, close above its 200-day average %s",
                                     x.dc_rsi[i], NkNum(x.dc_trend[i], spec.digits));
      string bad;
      if(!NkLevelsValid(NK_BUY, d.signal.entry, d.signal.sl, d.signal.tp, bad))
        {
         NkDecisionNone(d, "price beyond levels: " + bad);
         return;
        }
      if(d.signal.sl >= tick.bid)
        {
         NkDecisionNone(d, "SL inside the spread");
         return;
        }
      d.has_signal = true;
      d.reason = d.signal.reason;
     }

   //--- the rule's exit: the first close above the 5-day average
   virtual bool      ExitNow(const CBarCtx &x, const int i, const int side, const datetime open_utc, string &why) const
     {
      why = "";
      if(side != NK_BUY || i < 0 || i >= x.n || x.dc_of[i] < 0 || NkIsNA(x.dc_exit[i]) || !(x.c[i] > x.dc_exit[i]))
         return(false);
      why = StringFormat("index dip: close %s above its 5-day average %s", NkNum(x.c[i], 8), NkNum(x.dc_exit[i], 8));
      return(true);
     }
  };

#endif // NEKE_INDEX_DIP_MQH
