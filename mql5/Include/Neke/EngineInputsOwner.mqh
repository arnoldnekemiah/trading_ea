//+------------------------------------------------------------------+
//| EngineInputsOwner.mqh: the inputs of engine E6, the overlap      |
//| scalper. OWNER BUILD ONLY (PRD 16 B34): included by              |
//| EngineInputs.mqh when NEKE_OWNER_BUILD is defined, i.e. in       |
//| NeketraderEA_Owner.mq5 and the test scripts. The customer EA,    |
//| its presets (tools/presets.py reads EngineInputs.mqh only) and   |
//| the customer package never contain it.                           |
//|                                                                  |
//| The defaults are the setting the lab chose on gold (pullback,    |
//| target 1R, out within 60 minutes; docs/strategy-search.md,       |
//| fourth search), on gold and BTCUSD (B35). It FAILED the          |
//| validation gate. Off by default.                                 |
//+------------------------------------------------------------------+
#ifndef NEKE_ENGINE_INPUTS_OWNER_MQH
#define NEKE_ENGINE_INPUTS_OWNER_MQH

#include "Engines\OverlapScalper.mqh"

input group "Engine E6: overlap scalper, OWNER BUILD (EXPERIMENTAL: failed the validation gate)"
input bool            E6_Enable             = false;            // E6 Enable: trade this engine (owner's demo only)
input string          E6_Symbols            = "XAUUSD,BTCUSD";  // E6 Symbols (gold and BTCUSD, PRD 16 B35)
input ENUM_TIMEFRAMES E6_Timeframe          = PERIOD_M5;        // E6 Timeframe
input int             E6_AtrPeriod          = 14;               // E6 AtrPeriod
input ENUM_NK_SCALP_RULE E6_Rule            = NK_SCALP_PULLBACK; // E6 Rule
input ENUM_NK_TZ      E6_Tz                 = NK_TZ_LONDON;     // E6 Tz: the clock the times below are read on
input string          E6_SessionStart       = "13:00";          // E6 SessionStart: entries on bars closing after this
input string          E6_EntryEnd           = "15:45";          // E6 EntryEnd: ... up to and including this
input string          E6_ExitTime           = "16:00";          // E6 ExitTime: every trade is out by then
input int             E6_EmaFast            = 20;               // E6 EmaFast (Pullback)
input int             E6_EmaSlow            = 50;               // E6 EmaSlow (Pullback)
input int             E6_PullbackBars       = 3;                // E6 PullbackBars (Pullback)
input double          E6_TouchAtr           = 0.2;              // E6 TouchAtr: how near EMA(fast) counts as a touch
input double          E6_SlBufferAtr        = 0.2;              // E6 SlBufferAtr: stop beyond the pullback's extreme
input double          E6_BurstRangeAtr      = 1.5;              // E6 BurstRangeAtr (Burst)
input double          E6_BurstBodyFrac      = 0.6;              // E6 BurstBodyFrac (Burst)
input double          E6_BurstCloseFrac     = 0.25;             // E6 BurstCloseFrac (Burst)
input double          E6_MinStopAtr         = 0.5;              // E6 MinStopAtr
input double          E6_MaxStopAtr         = 2.0;              // E6 MaxStopAtr (0 = off)
input double          E6_RR                 = 1.0;              // E6 RR
input int             E6_MaxHoldMinutes     = 60;               // E6 MaxHoldMinutes (0 = off)
input double          E6_MaxSpreadStopFrac  = 0.25;             // E6 MaxSpreadStopFrac (0 = off)
input int             E6_TradesPerDay       = 4;                // E6 TradesPerDay: its own count per pair, apart from the other engines
input long            E6_Magic              = 270106;           // E6 Magic
input double          E6_BreakevenAtR       = 0.0;              // E6 BreakevenAtR (0 = off)
input double          E6_TrailAtrMult       = 0.0;              // E6 TrailAtrMult (0 = off)
input double          E6_TrailAfterR        = 0.0;              // E6 TrailAfterR (0 = at once)
input double          E6_PartialTpR         = 0.0;              // E6 PartialTpR (0 = off)
input double          E6_PartialFraction    = 0.5;              // E6 PartialFraction
input int             E6_StaleAfterBars     = 0;                // E6 StaleAfterBars (0 = off)
input double          E6_StaleMinR          = 0.3;              // E6 StaleMinR
input double          E6_MinStepR           = 0.0;              // E6 MinStepR (0 = any)

CNkOverlapScalper *NkMakeE6(void)
  {
   CNkOverlapScalper *e = new CNkOverlapScalper();
   e.name = "overlap_scalper";
   e.label = "E6 Overlap scalper";
   e.code = "E6";
   e.magic = E6_Magic;
   e.tf = E6_Timeframe;
   e.atr_period = E6_AtrPeriod;
   e.trades_per_day = MathMax(1, E6_TradesPerDay);
   e.p.rule = E6_Rule;
   e.p.tz = E6_Tz;
   e.p.session_start = NkParseHHMM(E6_SessionStart);
   e.p.entry_end = NkParseHHMM(E6_EntryEnd);
   e.p.exit_time = NkParseHHMM(E6_ExitTime);
   e.p.ema_fast = E6_EmaFast;
   e.p.ema_slow = E6_EmaSlow;
   e.p.pullback_bars = E6_PullbackBars;
   e.p.touch_atr = E6_TouchAtr;
   e.p.sl_buffer_atr = E6_SlBufferAtr;
   e.p.burst_range_atr = E6_BurstRangeAtr;
   e.p.burst_body_frac = E6_BurstBodyFrac;
   e.p.burst_close_frac = E6_BurstCloseFrac;
   e.p.min_stop_atr = E6_MinStopAtr;
   e.p.max_stop_atr = MathMax(0.0, E6_MaxStopAtr);
   e.p.rr = E6_RR;
   e.p.max_hold_minutes = MathMax(0, E6_MaxHoldMinutes);
   e.p.max_spread_stop_frac = MathMax(0.0, E6_MaxSpreadStopFrac);
   NkSetManagement(e.mgmt, E6_BreakevenAtR, E6_TrailAtrMult, E6_TrailAfterR, E6_PartialTpR, E6_PartialFraction,
                   E6_StaleAfterBars, E6_StaleMinR, E6_MinStepR);
   return(e);
  }

#endif // NEKE_ENGINE_INPUTS_OWNER_MQH
