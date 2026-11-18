//+------------------------------------------------------------------+
//| VolumeProfile.mqh: engine E5, the previous session's volume      |
//| profile traded on the next session (PRD section 16 B29: ported   |
//| because trading_bot ran it on USDJPY). Reference, rule for rule: |
//| bot/strategies/volume_profile.py.                                |
//|                                                                  |
//| Profile of a window (ProfileStart..ProfileEnd of each day, the   |
//| whole day when equal): each candle's tick volume spread evenly   |
//| over the price rows its range covers. POC = the busiest row;     |
//| value area = rows around the POC, the larger neighbour first,    |
//| until ValueAreaPct of the volume; POC zone = neighbours with at  |
//| least HvnPct of the POC row's volume. Setups (breakout,          |
//| value-area reversal, POC bounce) are checked in the order given. |
//| Spot FX and CFDs have no exchange volume: this is the broker's   |
//| tick volume, a proxy for activity.                               |
//+------------------------------------------------------------------+
#ifndef NEKE_VOLUME_PROFILE_MQH
#define NEKE_VOLUME_PROFILE_MQH

#include "Engine.mqh"

#define NK_VP_BREAKOUT    1
#define NK_VP_VA_REVERSAL 2
#define NK_VP_POC_BOUNCE  3

struct NkVpParams
  {
   ENUM_NK_TZ        tz;                  // the clock of the profile window
   int               profile_start;       // minutes of the day
   int               profile_end;         // equal to the start = the whole day
   double            min_profile_fill;    // a window with fewer bars than this share is skipped
   int               rows;
   double            value_area_pct;
   double            hvn_pct;
   int               setups[3];           // NK_VP_*, checked in this order
   int               setup_count;
   double            wick_frac;
   double            min_excursion_atr;
   double            min_target_r;        // value-area reversal: skip when the other edge is closer than this
   double            breakout_volume_mult;
   int               volume_lookback;
   double            retest_atr;
   int               max_setup_bars;
   bool              poc_sequence;        // rising POCs: longs only; falling: shorts only; mixed: reversals only
   ENUM_NK_HTF       htf;
   ENUM_NK_TZ        session_tz;
   int               session_start;
   int               session_end;
   double            rr;
   double            sl_buffer_atr;
   double            min_stop_atr;        // 0 = off
   double            max_stop_atr;        // 0 = off
   int               max_hold_minutes;
   bool              exit_before_rollover;
   int               rollover_utc;
  };

struct NkVpHit
  {
   int               setup;
   int               side;
   double            sl;                  // before the buffer
   bool              has_tp;
   double            tp;
  };

//--- NumPy's pairwise summation (numpy/core/src/umath/loops_utils.h pairwise_sum), so that a sum here is the
//    sum the reference computed to the last bit
double NkPairwiseSum(const double &a[], const int from, const int n)
  {
   if(n < 8)
     {
      double res = 0.0;
      for(int i = 0; i < n; i++)
         res += a[from + i];
      return(res);
     }
   if(n <= 128)
     {
      double r[8];
      for(int j = 0; j < 8; j++)
         r[j] = a[from + j];
      int i = 8;
      for(; i < n - (n % 8); i += 8)
         for(int j = 0; j < 8; j++)
            r[j] += a[from + i + j];
      double res = ((r[0] + r[1]) + (r[2] + r[3])) + ((r[4] + r[5]) + (r[6] + r[7]));
      for(; i < n; i++)
         res += a[from + i];
      return(res);
     }
   int n2 = n / 2;
   n2 -= n2 % 8;
   return(NkPairwiseSum(a, from, n2) + NkPairwiseSum(a, from + n2, n - n2));
  }

class CNkVolumeProfile : public CNkEngine
  {
private:
   string            SetupName(const int setup) const
     {
      if(setup == NK_VP_BREAKOUT)
         return("breakout");
      if(setup == NK_VP_VA_REVERSAL)
         return("va_reversal");
      return("poc_bounce");
     }

   //--- the profile of bars [a, b): false when it has no range or no volume
   bool              Profile(const CBarCtx &x, const int a, const int b, double &poc, double &vah, double &val,
                             double &zlo, double &zhi) const
     {
      double top = -DBL_MAX, bottom = DBL_MAX, vol_total = 0.0;
      for(int k = a; k < b; k++)
        {
         top = MathMax(top, x.h[k]);
         bottom = MathMin(bottom, x.l[k]);
         vol_total += x.v[k];
        }
      if(!(top > bottom) || !(vol_total > 0))
         return(false);
      int rows = p.rows;
      double step = (top - bottom) / rows;
      double diff[];
      ArrayResize(diff, rows + 1);
      ArrayInitialize(diff, 0.0);
      //--- the reference adds every candle's share at its first row, THEN takes them off after its last row
      //    (two np.add.at calls): the same order here, so the sums agree to the last bit
      int count = b - a;
      int lo_i[], hi_i[];
      double per_row[];
      ArrayResize(lo_i, count);
      ArrayResize(hi_i, count);
      ArrayResize(per_row, count);
      for(int k = 0; k < count; k++)
        {
         lo_i[k] = MathMax(0, MathMin(rows - 1, (int)((x.l[a + k] - bottom) / step)));
         hi_i[k] = MathMax(0, MathMin(rows - 1, (int)((x.h[a + k] - bottom) / step)));
         per_row[k] = x.v[a + k] / (hi_i[k] - lo_i[k] + 1);
        }
      for(int k = 0; k < count; k++)
         diff[lo_i[k]] += per_row[k];
      for(int k = 0; k < count; k++)
         diff[hi_i[k] + 1] += -per_row[k];
      double prof[];
      ArrayResize(prof, rows);
      double run = 0.0;
      for(int r = 0; r < rows; r++)
        {
         run += diff[r];
         prof[r] = run;
        }
      int poc_i = 0;
      for(int r = 1; r < rows; r++)
         if(prof[r] > prof[poc_i])
            poc_i = r;
      double target = p.value_area_pct * NkPairwiseSum(prof, 0, rows);
      int lo = poc_i, hi = poc_i;
      double acc = prof[poc_i];
      while(acc < target && (lo > 0 || hi < rows - 1))
        {
         double up = (hi < rows - 1) ? prof[hi + 1] : -1.0;
         double down = (lo > 0) ? prof[lo - 1] : -1.0;
         if(up >= down)
           {
            hi++;
            acc += up;
           }
         else
           {
            lo--;
            acc += down;
           }
        }
      int zl = poc_i, zh = poc_i;
      double floor_v = p.hvn_pct * prof[poc_i];
      while(zl > lo && prof[zl - 1] >= floor_v)
         zl--;
      while(zh < hi && prof[zh + 1] >= floor_v)
         zh++;
      poc = bottom + (poc_i + 0.5) * step;
      val = bottom + lo * step;
      vah = bottom + (hi + 1) * step;
      zlo = bottom + zl * step;
      zhi = bottom + (zh + 1) * step;
      return(true);
     }

   bool              Breakout(const CBarCtx &x, const int i, const int s0, const double a, NkVpHit &hit) const
     {
      for(int pass = 0; pass < 2; pass++)
        {
         int side = (pass == 0) ? NK_BUY : NK_SELL;
         double edge = (side == NK_BUY) ? x.vp_vah[i] : x.vp_val[i];
         int b = -1;
         for(int j = s0; j < i && b < 0; j++)
           {
            double prev = (j == s0) ? (s0 > 0 ? x.c[s0 - 1] : edge) : x.c[j - 1];
            bool out = (side == NK_BUY) ? (x.c[j] > edge) : (x.c[j] < edge);
            bool was_in = (side == NK_BUY) ? (prev <= edge) : (prev >= edge);
            if(out && was_in)
               b = j;
           }
         if(b < 0 || i - b > p.max_setup_bars)
            continue;
         bool held = true;
         for(int j = b; j <= i && held; j++)
            held = (side == NK_BUY) ? (x.c[j] > edge) : (x.c[j] < edge);
         if(!held)
            continue;
         if(p.breakout_volume_mult > 0)
           {
            int from = MathMax(0, b - p.volume_lookback);
            int count = b - from;
            if(count == 0 || !(x.v[b] >= p.breakout_volume_mult * (NkPairwiseSum(x.v, from, count) / count)))
               continue;
           }
         int r = -1;
         for(int j = b + 1; j < i && r < 0; j++)
           {
            bool near = (side == NK_BUY) ? (x.l[j] <= edge + p.retest_atr * a) : (x.h[j] >= edge - p.retest_atr * a);
            if(near)
               r = j;
           }
         if(r < 0)
            continue;
         double level, stop;
         bool fresh;
         if(side == NK_BUY)
           {
            level = x.MaxHigh(b, r + 1);
            fresh = (x.c[i] > level);
            for(int j = r + 1; j < i && fresh; j++)
               fresh = (x.c[j] <= level);
            stop = x.MinLow(r, i + 1);
           }
         else
           {
            level = x.MinLow(b, r + 1);
            fresh = (x.c[i] < level);
            for(int j = r + 1; j < i && fresh; j++)
               fresh = (x.c[j] >= level);
            stop = x.MaxHigh(r, i + 1);
           }
         if(i > r && fresh)
           {
            hit.setup = NK_VP_BREAKOUT;
            hit.side = side;
            hit.sl = stop;
            hit.has_tp = false;
            hit.tp = 0.0;
            return(true);
           }
        }
      return(false);
     }

   bool              VaReversal(const CBarCtx &x, const int i, const int s0, const double a, NkVpHit &hit) const
     {
      double val = x.vp_val[i], vah = x.vp_vah[i], pclose = x.vp_pclose[i];
      if(!(val <= pclose && pclose <= vah))
         return(false);
      for(int pass = 0; pass < 2; pass++)
        {
         int side = (pass == 0) ? NK_BUY : NK_SELL;     // BUY: back up through VAL; SELL: back down through VAH
         double edge = (side == NK_BUY) ? val : vah;
         double target = (side == NK_BUY) ? vah : val;
         int f = -1;
         for(int j = s0; j < i && f < 0; j++)
            if((side == NK_BUY) ? (x.c[j] < edge) : (x.c[j] > edge))
               f = j;
         if(f < 0)
            continue;
         bool stayed = true;
         for(int j = f; j < i && stayed; j++)
            stayed = (side == NK_BUY) ? (x.c[j] < edge) : (x.c[j] > edge);
         bool back = (side == NK_BUY) ? (x.c[i] > edge) : (x.c[i] < edge);
         double extreme = (side == NK_BUY) ? x.MinLow(f, i + 1) : x.MaxHigh(f, i + 1);
         bool far = (side == NK_BUY) ? (edge - extreme >= p.min_excursion_atr * a)
                                     : (extreme - edge >= p.min_excursion_atr * a);
         if(stayed && back && far)
           {
            hit.setup = NK_VP_VA_REVERSAL;
            hit.side = side;
            hit.sl = extreme;
            hit.has_tp = true;
            hit.tp = target;
            return(true);
           }
        }
      return(false);
     }

   bool              PocBounce(const CBarCtx &x, const int i, const int s0, NkVpHit &hit) const
     {
      double rng = x.h[i] - x.l[i];
      if(!(rng > 0))
         return(false);
      double zlo = x.vp_zlo[i], zhi = x.vp_zhi[i];
      if(x.vp_pclose[i] > x.vp_vah[i])
        {
         //--- from above: the POC zone as support
         bool untouched = true;
         for(int j = s0; j < i && untouched; j++)
            untouched = (x.l[j] > zhi);
         untouched = untouched && (i > s0 || x.c[i - 1] > zhi);
         double wick = MathMin(x.o[i], x.c[i]) - x.l[i];
         if(untouched && x.l[i] <= zhi && x.c[i] > zhi && wick >= p.wick_frac * rng)
           {
            hit.setup = NK_VP_POC_BOUNCE;
            hit.side = NK_BUY;
            hit.sl = MathMin(zlo, x.l[i]);
            hit.has_tp = false;
            hit.tp = 0.0;
            return(true);
           }
        }
      else
         if(x.vp_pclose[i] < x.vp_val[i])
           {
            //--- from below: the POC zone as resistance
            bool untouched = true;
            for(int j = s0; j < i && untouched; j++)
               untouched = (x.h[j] < zlo);
            untouched = untouched && (i > s0 || x.c[i - 1] < zlo);
            double wick = x.h[i] - MathMax(x.o[i], x.c[i]);
            if(untouched && x.h[i] >= zlo && x.c[i] < zlo && wick >= p.wick_frac * rng)
              {
               hit.setup = NK_VP_POC_BOUNCE;
               hit.side = NK_SELL;
               hit.sl = MathMax(zhi, x.h[i]);
               hit.has_tp = false;
               hit.tp = 0.0;
               return(true);
              }
           }
      return(false);
     }

public:
   NkVpParams        p;

                     CNkVolumeProfile(void)
     {
      kind = NK_ENGINE_VOLUME_PROFILE;
      tf = PERIOD_M15;
      p.tz = NK_TZ_UTC;
      p.profile_start = 0;
      p.profile_end = 0;
      p.min_profile_fill = 0.6;
      p.rows = 400;
      p.value_area_pct = 0.7;
      p.hvn_pct = 0.5;
      SetSetups("breakout,va_reversal,poc_bounce");
      p.wick_frac = 0.4;
      p.min_excursion_atr = 0.5;
      p.min_target_r = 1.0;
      p.breakout_volume_mult = 1.5;
      p.volume_lookback = 20;
      p.retest_atr = 0.3;
      p.max_setup_bars = 32;
      p.poc_sequence = false;
      p.htf = NK_HTF_NONE;
      p.session_tz = NK_TZ_UTC;
      p.session_start = 7 * 60;
      p.session_end = 17 * 60;
      p.rr = 2.0;
      p.sl_buffer_atr = 0.2;
      p.min_stop_atr = 0.0;
      p.max_stop_atr = 0.0;
      p.max_hold_minutes = 480;
      p.exit_before_rollover = true;
      p.rollover_utc = 21 * 60;
     }

   //--- "breakout,va_reversal,poc_bounce" (any order, any subset); false when a name is unknown
   bool              SetSetups(const string text)
     {
      string parts[];
      int n = StringSplit(text, ',', parts);
      p.setup_count = 0;
      for(int k = 0; k < n && p.setup_count < 3; k++)
        {
         string s = parts[k];
         StringTrimLeft(s);
         StringTrimRight(s);
         StringToLower(s);
         int setup_code = (s == "breakout") ? NK_VP_BREAKOUT : (s == "va_reversal" ? NK_VP_VA_REVERSAL
                          : (s == "poc_bounce" ? NK_VP_POC_BOUNCE : 0));
         if(setup_code == 0)
            return(false);
         p.setups[p.setup_count++] = setup_code;
        }
      return(p.setup_count > 0);
     }

   virtual string    ReferenceName(void) const { return("volume_profile"); }

   //--- four profile days (the current profile and two before it, after a weekend) + the indicator warm-up
   virtual int       HistoryBars(void) const
     {
      int tf_s = PeriodSeconds(tf);
      int per_day = NK_DAY_S / tf_s;
      return(6 * per_day + MathMax(10 * atr_period, NkHtfBars(p.htf, tf_s)));
     }

   virtual bool      Wants(const datetime bar_open_utc) const
     {
      datetime close_t = bar_open_utc + PeriodSeconds(tf);
      return(NkInWindow(NkClockMinutes(close_t, p.session_tz), p.session_start, p.session_end));
     }

   virtual void      Prepare(CBarCtx &x) const
     {
      NkAtr(x, atr_period, x.atr);
      NkHtfTrend(x, p.htf, x.htf);
      ArrayResize(x.ema, x.n);
      ArrayInitialize(x.ema, NK_NA);
      ArrayResize(x.pct, x.n);
      ArrayInitialize(x.pct, NK_NA);
      ArrayResize(x.vp_poc, x.n);
      ArrayResize(x.vp_vah, x.n);
      ArrayResize(x.vp_val, x.n);
      ArrayResize(x.vp_zlo, x.n);
      ArrayResize(x.vp_zhi, x.n);
      ArrayResize(x.vp_pclose, x.n);
      ArrayResize(x.vp_poc1, x.n);
      ArrayResize(x.vp_poc2, x.n);
      ArrayResize(x.vp_pid, x.n);
      ArrayResize(x.vp_seg, x.n);
      if(x.n == 0)
         return;
      //--- every complete profile window: wall-clock days on the clock of p.tz, from the day before the first
      //    bar to the day of the last
      double poc[], vah[], val[], zlo[], zhi[], pclose[];
      datetime ends[];
      int m = 0;
      int s = p.profile_start, e = p.profile_end;
      int span = (e > s) ? e : e + 1440;
      datetime day = NkLocalMidnight(x.t[0], p.tz) - NK_DAY_S;
      datetime last_local = NkUtcToLocal(x.t[x.n - 1], p.tz);
      while(day <= last_local)
        {
         datetime start = NkLocalToUtc(day + s * 60, p.tz);
         datetime end = NkLocalToUtc(day + span * 60, p.tz);
         day += NK_DAY_S;
         int a = x.LowerBound(start), b = x.LowerBound(end);
         double need = p.min_profile_fill * ((double)(end - start) / (double)x.tf_s);
         if((double)(b - a) < MathMax(2.0, need))
            continue;
         double q_poc, q_vah, q_val, q_zlo, q_zhi;
         if(!Profile(x, a, b, q_poc, q_vah, q_val, q_zlo, q_zhi))
            continue;
         ArrayResize(poc, m + 1, 64);
         ArrayResize(vah, m + 1, 64);
         ArrayResize(val, m + 1, 64);
         ArrayResize(zlo, m + 1, 64);
         ArrayResize(zhi, m + 1, 64);
         ArrayResize(pclose, m + 1, 64);
         ArrayResize(ends, m + 1, 64);
         poc[m] = q_poc;
         vah[m] = q_vah;
         val[m] = q_val;
         zlo[m] = q_zlo;
         zhi[m] = q_zhi;
         pclose[m] = x.c[b - 1];
         ends[m] = end;
         m++;
        }
      //--- per bar: the latest profile whose window ended by the bar's open, and the first bar that used it
      int k = -1;
      int seg = 0;
      for(int i = 0; i < x.n; i++)
        {
         int before = k;
         while(k + 1 < m && ends[k + 1] <= x.t[i])
            k++;
         if(i == 0 || k != before)
            seg = i;
         x.vp_pid[i] = k;
         x.vp_seg[i] = seg;
         x.vp_poc[i] = (k >= 0) ? poc[k] : NK_NA;
         x.vp_vah[i] = (k >= 0) ? vah[k] : NK_NA;
         x.vp_val[i] = (k >= 0) ? val[k] : NK_NA;
         x.vp_zlo[i] = (k >= 0) ? zlo[k] : NK_NA;
         x.vp_zhi[i] = (k >= 0) ? zhi[k] : NK_NA;
         x.vp_pclose[i] = (k >= 0) ? pclose[k] : NK_NA;
         x.vp_poc1[i] = (k >= 1) ? poc[k - 1] : NK_NA;
         x.vp_poc2[i] = (k >= 2) ? poc[k - 2] : NK_NA;
        }
     }

   virtual string    Validate(void) const
     {
      if(p.profile_start < 0 || p.profile_end < 0 || p.session_start < 0 || p.session_end < 0)
         return(label + ": ProfileStart, ProfileEnd, SessionStart and SessionEnd must be HH:MM");
      if(p.session_start == p.session_end)
         return(label + ": SessionStart and SessionEnd must differ");
      if(atr_period < 2)
         return(label + ": AtrPeriod must be at least 2");
      if(tf != PERIOD_M1 && tf != PERIOD_M5 && tf != PERIOD_M15 && tf != PERIOD_M30 && tf != PERIOD_H1)
         return(label + ": Timeframe must be M1, M5, M15, M30 or H1");
      if(p.rows < 20)
         return(label + ": Rows must be at least 20");
      if(!(p.value_area_pct > 0.3 && p.value_area_pct < 1.0) || !(p.hvn_pct > 0 && p.hvn_pct < 1.0))
         return(label + ": ValueAreaPct must be between 0.3 and 1, HvnPct between 0 and 1");
      if(!(p.min_profile_fill > 0 && p.min_profile_fill <= 1.0))
         return(label + ": MinProfileFill must be above 0 and at most 1");
      if(p.setup_count < 1)
         return(label + ": Setups must name at least one of breakout, va_reversal, poc_bounce");
      if(p.volume_lookback < 2 || p.max_setup_bars < 3)
         return(label + ": VolumeLookback must be at least 2 and MaxSetupBars at least 3");
      if(!(p.rr > 0) || p.sl_buffer_atr < 0 || p.max_hold_minutes < 15)
         return(label + ": RR must be above 0, SlBufferAtr not negative, MaxHoldMinutes at least 15");
      if(p.max_stop_atr > 0 && p.min_stop_atr > p.max_stop_atr)
         return(label + ": MinStopAtr must not be above MaxStopAtr");
      return("");
     }

   virtual string    ParamsJson(void) const
     {
      string setups = "";
      for(int k = 0; k < p.setup_count; k++)
         setups += (k > 0 ? "," : "") + "\"" + SetupName(p.setups[k]) + "\"";
      string s = "{";
      s += StringFormat("\"atr_period\":%d,\"tz\":%s,\"profile_start_utc\":\"%s\",\"profile_end_utc\":\"%s\",", atr_period,
                        NkJsonTz(p.tz), NkHHMM(p.profile_start), NkHHMM(p.profile_end));
      s += StringFormat("\"min_profile_fill\":%s,\"rows\":%d,\"value_area_pct\":%s,\"hvn_pct\":%s,\"setups\":[%s],",
                        NkJsonNum(p.min_profile_fill), p.rows, NkJsonNum(p.value_area_pct), NkJsonNum(p.hvn_pct), setups);
      s += StringFormat("\"wick_frac\":%s,\"min_excursion_atr\":%s,\"min_target_r\":%s,\"breakout_volume_mult\":%s,",
                        NkJsonNum(p.wick_frac), NkJsonNum(p.min_excursion_atr), NkJsonNum(p.min_target_r),
                        NkJsonNum(p.breakout_volume_mult));
      s += StringFormat("\"volume_lookback\":%d,\"retest_atr\":%s,\"max_setup_bars\":%d,\"poc_trend\":\"%s\",\"htf_trend\":%s,",
                        p.volume_lookback, NkJsonNum(p.retest_atr), p.max_setup_bars,
                        (p.poc_sequence ? "sequence" : "none"), NkJsonHtf(p.htf));
      s += StringFormat("\"session\":{\"start_utc\":\"%s\",\"end_utc\":\"%s\",\"tz\":%s},", NkHHMM(p.session_start),
                        NkHHMM(p.session_end), NkJsonTz(p.session_tz));
      s += StringFormat("\"exit\":{\"rr\":%s,\"sl_buffer_atr\":%s,\"min_stop_atr\":%s,\"max_stop_atr\":%s,"
                        "\"max_hold_minutes\":%d,\"exit_before_rollover\":%s,\"rollover_utc\":\"%s\"},",
                        NkJsonNum(p.rr), NkJsonNum(p.sl_buffer_atr), NkJsonNum(p.min_stop_atr),
                        NkJsonNum(p.max_stop_atr, true), p.max_hold_minutes, NkJsonBool(p.exit_before_rollover),
                        NkHHMM(p.rollover_utc));
      s += "\"management\":" + NkJsonManagement(mgmt);
      s += "}";
      return(s);
     }

   virtual void      Evaluate(const CBarCtx &x, const int i, const NkTick &tick, const NkSpec &spec,
                              NkDecision &d) const
     {
      if(i < 0 || i >= x.n || i + 1 < MinHistory())
        {
         NkDecisionNone(d, "not enough history");
         return;
        }
      datetime bar_open = x.t[i];
      datetime close_t = bar_open + x.tf_s;
      if(!NkInWindow(NkClockMinutes(close_t, p.session_tz), p.session_start, p.session_end))
        {
         NkDecisionNone(d, "outside session");
         return;
        }
      if(x.vp_pid[i] < 0 || NkIsNA(x.vp_poc[i]))
        {
         NkDecisionNone(d, "no previous profile");
         return;
        }
      double a = x.atr[i];
      if(NkIsNA(a) || !(a > 0))
        {
         NkDecisionNone(d, "ATR unavailable");
         return;
        }
      int s0 = x.vp_seg[i];
      //--- the POC sequence: "" (off or not enough profiles), "up", "down" or "range"
      string trend = "";
      if(p.poc_sequence && !NkIsNA(x.vp_poc1[i]) && !NkIsNA(x.vp_poc2[i]))
        {
         double p0 = x.vp_poc[i], p1 = x.vp_poc1[i], p2 = x.vp_poc2[i];
         trend = (p0 > p1 && p1 > p2) ? "up" : ((p0 < p1 && p1 < p2) ? "down" : "range");
        }
      string blocked = "";
      for(int k = 0; k < p.setup_count; k++)
        {
         int setup = p.setups[k];
         NkVpHit hit;
         bool got = false;
         if(setup == NK_VP_BREAKOUT)
            got = Breakout(x, i, s0, a, hit);
         else
            if(setup == NK_VP_VA_REVERSAL)
               got = VaReversal(x, i, s0, a, hit);
            else
               got = PocBounce(x, i, s0, hit);
         if(!got)
            continue;
         string setup_name = SetupName(setup);
         if((trend == "up" && hit.side == NK_SELL) || (trend == "down" && hit.side == NK_BUY))
           {
            blocked = setup_name + " " + NkSideName(hit.side) + " against the POC sequence (" + trend + ")";
            continue;
           }
         if(trend == "range" && setup != NK_VP_VA_REVERSAL)
           {
            blocked = setup_name + " skipped: POCs mixed (ranging)";
            continue;
           }
         string why = NkHtfBlock(p.htf, hit.side, x.htf[i]);
         if(StringLen(why) > 0)
           {
            blocked = setup_name + " " + NkSideName(hit.side) + " " + why;
            continue;
           }
         Signal(hit, x, i, a, tick, spec, close_t, d);
         return;
        }
      NkDecisionNone(d, StringLen(blocked) > 0 ? blocked : "no volume profile setup");
     }

   void              Signal(const NkVpHit &hit, const CBarCtx &x, const int i, const double a, const NkTick &tick,
                            const NkSpec &spec, const datetime close_t, NkDecision &d) const
     {
      double buf = p.sl_buffer_atr * a;
      double entry, sl, tp;
      if(hit.side == NK_BUY)
        {
         entry = tick.ask;
         sl = hit.sl - buf;
         tp = hit.has_tp ? hit.tp : entry + p.rr * (entry - sl);
        }
      else
        {
         entry = tick.bid;
         sl = hit.sl + buf;
         tp = hit.has_tp ? hit.tp : entry - p.rr * (sl - entry);
        }
      double risk = MathAbs(entry - sl);
      if(!(risk > 0))
        {
         NkDecisionNone(d, "zero risk");
         return;
        }
      double stop_atr = risk / a;
      if(stop_atr < p.min_stop_atr)
        {
         NkDecisionNone(d, StringFormat("stop too tight (%.2f ATR < %s)", stop_atr, NkNum(p.min_stop_atr)));
         return;
        }
      if(p.max_stop_atr > 0 && stop_atr > p.max_stop_atr)
        {
         NkDecisionNone(d, StringFormat("stop too wide (%.2f ATR > %s)", stop_atr, NkNum(p.max_stop_atr)));
         return;
        }
      double reward_r = MathAbs(tp - entry) / risk;
      if(hit.has_tp && reward_r < p.min_target_r)
        {
         NkDecisionNone(d, StringFormat("target too close (%.2fR < %sR)", reward_r, NkNum(p.min_target_r)));
         return;
        }
      NkSignalClear(d.signal);
      d.signal.base = spec.base;
      d.signal.symbol = spec.name;
      d.signal.side = hit.side;
      d.signal.entry = NkRound(entry, spec.digits);
      d.signal.sl = NkRound(sl, spec.digits);
      d.signal.tp = NkRound(tp, spec.digits);
      d.signal.bar_time = x.t[i];
      d.signal.created = tick.time;
      d.signal.expires = NkExitTime(close_t, p.max_hold_minutes, p.exit_before_rollover, p.rollover_utc);
      string target = hit.has_tp ? StringFormat("target %s (%.1fR)", (hit.side == NK_BUY ? "VAH" : "VAL"), reward_r)
                                 : NkNum(p.rr, 2) + "R";
      d.signal.reason = StringFormat("volume profile %s %s: POC %s (zone %s-%s), VA %s-%s, prev close %s; %s",
                                     SetupName(hit.setup), NkSideName(hit.side),
                                     DoubleToString(x.vp_poc[i], spec.digits), DoubleToString(x.vp_zlo[i], spec.digits),
                                     DoubleToString(x.vp_zhi[i], spec.digits), DoubleToString(x.vp_val[i], spec.digits),
                                     DoubleToString(x.vp_vah[i], spec.digits), DoubleToString(x.vp_pclose[i], spec.digits),
                                     target);
      string bad;
      if(!NkLevelsValid(hit.side, d.signal.entry, d.signal.sl, d.signal.tp, bad))
        {
         NkDecisionNone(d, "price beyond levels: " + bad);
         return;
        }
      if((hit.side == NK_SELL && d.signal.sl <= tick.ask) || (hit.side == NK_BUY && d.signal.sl >= tick.bid))
        {
         NkDecisionNone(d, "SL inside the spread");
         return;
        }
      d.has_signal = true;
      d.reason = d.signal.reason;
     }
  };

#endif // NEKE_VOLUME_PROFILE_MQH
