//+------------------------------------------------------------------+
//| EngineInputs.mqh: the inputs of the signal engines, one group    |
//| per engine (EA-FR-48), and the code that builds the engines from |
//| them. Shared by the EA and the DecisionDump script, so both      |
//| always run the same settings.                                    |
//|                                                                  |
//| The defaults of E1 and E2 are the gold presets of the PRD (7.2); |
//| other pairs run trading_bot's own settings (PairSettings.mqh).   |
//| Every engine ships switched OFF and is labelled experimental:    |
//| none has passed the validation gate (PRD 9.3, principle 8).      |
//+------------------------------------------------------------------+
#ifndef NEKE_ENGINE_INPUTS_MQH
#define NEKE_ENGINE_INPUTS_MQH

#include "Engines\RangeBreakout.mqh"
#include "Engines\Zones.mqh"
#include "Engines\VolumeProfile.mqh"
#include "Engines\OverlapScalper.mqh"
#include "Engines\NoiseArea.mqh"
#include "Engines\IndexDip.mqh"
#include "PairSettings.mqh"

//--- E1, London-open preset ------------------------------------------------
input group "Engine E1: range breakout, London open (EXPERIMENTAL: has not passed the validation gate)"
input bool            E1L_Enable            = false;            // E1L Enable: trade this engine (off until it passes the gate)
input string          E1L_Symbols           = "XAUUSD";         // E1L Symbols: comma-separated, our names (XAUUSD, EURUSD, ...)
input ENUM_NK_PAIR_SETTINGS E1L_PairSettings = NK_PAIRS_BUILTIN;  // E1L PairSettings: EURUSD, GBPUSD, USDJPY use their own built-in settings
input ENUM_TIMEFRAMES E1L_Timeframe         = PERIOD_M15;       // E1L Timeframe
input ENUM_NK_TZ      E1L_Tz                = NK_TZ_LONDON;     // E1L Tz: the clock the times below are read on
input string          E1L_RangeStart        = "00:00";          // E1L RangeStart: the range begins (HH:MM)
input string          E1L_RangeEnd          = "08:00";          // E1L RangeEnd: the range ends, entries begin
input string          E1L_EntryEnd          = "09:00";          // E1L EntryEnd: no entries after this
input string          E1L_ExitTime          = "16:00";          // E1L ExitTime: open trades are closed at this time
input int             E1L_AtrPeriod         = 14;               // E1L AtrPeriod
input double          E1L_BufferAtr         = 0.2;              // E1L BufferAtr: the close must clear the range by this many ATR
input double          E1L_MinRangeAtr       = 0.0;              // E1L MinRangeAtr: skip narrower ranges (0 = off)
input double          E1L_MaxRangeAtr       = 5.0;              // E1L MaxRangeAtr: skip wider ranges (0 = off)
input ENUM_NK_STOP    E1L_Stop              = NK_STOP_ATR;      // E1L Stop: where the stop loss goes
input double          E1L_SlAtrMult         = 1.5;              // E1L SlAtrMult: stop distance in ATR (Stop = Atr)
input double          E1L_RR                = 2.0;              // E1L RR: target as a multiple of the stop distance
input bool            E1L_TargetPrevDay     = false;            // E1L TargetPrevDay: aim at the previous day's high / low when far enough
input double          E1L_MinTargetR        = 1.0;              // E1L MinTargetR: ... at least this many stop distances away
input ENUM_NK_TREND   E1L_TrendFilter       = NK_TREND_EMA;     // E1L TrendFilter
input int             E1L_EmaPeriod         = 200;              // E1L EmaPeriod
input ENUM_NK_HTF     E1L_HtfTrend          = NK_HTF_NONE;      // E1L HtfTrend: also follow the H1 / H4 trend
input bool            E1L_VolBand           = false;            // E1L VolBand: trade only inside an ATR-rank band
input int             E1L_VolLookbackBars   = 1920;             // E1L VolLookbackBars
input double          E1L_VolMinPct         = 0.0;              // E1L VolMinPct
input double          E1L_VolMaxPct         = 100.0;            // E1L VolMaxPct
input double          E1L_MaxSpreadStopFrac = 0.0;              // E1L MaxSpreadStopFrac: no trade while the spread exceeds this part of the stop (0 = off)
input int             E1L_MaxHoldMinutes    = 0;                // E1L MaxHoldMinutes: close this long after entry (0 = off)
input long            E1L_Magic             = 270101;           // E1L Magic: the id stamped on this engine's orders
input double          E1L_BreakevenAtR      = 0.0;              // E1L BreakevenAtR: move the stop to the entry at this profit in R (0 = off)
input double          E1L_TrailAtrMult      = 0.0;              // E1L TrailAtrMult: trail the stop this many ATR behind (0 = off)
input double          E1L_TrailAfterR       = 0.0;              // E1L TrailAfterR: start trailing at this profit in R (0 = at once)
input double          E1L_PartialTpR        = 0.0;              // E1L PartialTpR: take part of the profit at this many R (0 = off)
input double          E1L_PartialFraction   = 0.5;              // E1L PartialFraction: the part to close
input int             E1L_StaleAfterBars    = 0;                // E1L StaleAfterBars: check a trade this many bars after entry (0 = off)
input double          E1L_StaleMinR         = 0.3;              // E1L StaleMinR: ... and close it under this profit in R
input double          E1L_MinStepR          = 0.0;              // E1L MinStepR: skip stop moves smaller than this many R (0 = any)

//--- E1, US-open preset ----------------------------------------------------
input group "Engine E1: range breakout, US open (EXPERIMENTAL: has not passed the validation gate)"
input bool            E1U_Enable            = false;            // E1U Enable: trade this engine (off until it passes the gate)
input string          E1U_Symbols           = "XAUUSD";         // E1U Symbols (BTCUSD is the one crypto pair allowed)
input ENUM_NK_PAIR_SETTINGS E1U_PairSettings = NK_PAIRS_BUILTIN;  // E1U PairSettings: BTCUSD uses its own built-in settings
input ENUM_TIMEFRAMES E1U_Timeframe         = PERIOD_M5;        // E1U Timeframe
input ENUM_NK_TZ      E1U_Tz                = NK_TZ_UTC;        // E1U Tz
input string          E1U_RangeStart        = "13:30";          // E1U RangeStart
input string          E1U_RangeEnd          = "14:00";          // E1U RangeEnd
input string          E1U_EntryEnd          = "16:30";          // E1U EntryEnd
input string          E1U_ExitTime          = "19:30";          // E1U ExitTime
input int             E1U_AtrPeriod         = 14;               // E1U AtrPeriod
input double          E1U_BufferAtr         = 0.0;              // E1U BufferAtr
input double          E1U_MinRangeAtr       = 0.5;              // E1U MinRangeAtr (0 = off)
input double          E1U_MaxRangeAtr       = 0.0;              // E1U MaxRangeAtr (0 = off)
input ENUM_NK_STOP    E1U_Stop              = NK_STOP_RANGE_OPPOSITE; // E1U Stop
input double          E1U_SlAtrMult         = 1.5;              // E1U SlAtrMult (Stop = Atr)
input double          E1U_RR                = 2.0;              // E1U RR
input bool            E1U_TargetPrevDay     = false;            // E1U TargetPrevDay
input double          E1U_MinTargetR        = 1.0;              // E1U MinTargetR
input ENUM_NK_TREND   E1U_TrendFilter       = NK_TREND_NONE;    // E1U TrendFilter
input int             E1U_EmaPeriod         = 200;              // E1U EmaPeriod
input ENUM_NK_HTF     E1U_HtfTrend          = NK_HTF_NONE;      // E1U HtfTrend
input bool            E1U_VolBand           = false;            // E1U VolBand
input int             E1U_VolLookbackBars   = 1920;             // E1U VolLookbackBars
input double          E1U_VolMinPct         = 0.0;              // E1U VolMinPct
input double          E1U_VolMaxPct         = 100.0;            // E1U VolMaxPct
input double          E1U_MaxSpreadStopFrac = 0.25;             // E1U MaxSpreadStopFrac (0 = off)
input int             E1U_MaxHoldMinutes    = 0;                // E1U MaxHoldMinutes (0 = off)
input long            E1U_Magic             = 270102;           // E1U Magic
input double          E1U_BreakevenAtR      = 0.0;              // E1U BreakevenAtR (0 = off)
input double          E1U_TrailAtrMult      = 0.0;              // E1U TrailAtrMult (0 = off)
input double          E1U_TrailAfterR       = 0.0;              // E1U TrailAfterR (0 = at once)
input double          E1U_PartialTpR        = 0.0;              // E1U PartialTpR (0 = off)
input double          E1U_PartialFraction   = 0.5;              // E1U PartialFraction
input int             E1U_StaleAfterBars    = 0;                // E1U StaleAfterBars (0 = off)
input double          E1U_StaleMinR         = 0.3;              // E1U StaleMinR
input double          E1U_MinStepR          = 0.0;              // E1U MinStepR (0 = any)

//--- E2, order block ---------------------------------------------------------
input group "Engine E2: order block (EXPERIMENTAL: has not passed the validation gate)"
input bool            E2_Enable             = false;            // E2 Enable: trade this engine (off until it passes the gate)
input string          E2_Symbols            = "XAUUSD";         // E2 Symbols
input ENUM_NK_PAIR_SETTINGS E2_PairSettings  = NK_PAIRS_BUILTIN;  // E2 PairSettings: EURUSD, GBPUSD, USDJPY use their own built-in settings
input ENUM_TIMEFRAMES E2_Timeframe          = PERIOD_M15;       // E2 Timeframe
input int             E2_AtrPeriod          = 14;               // E2 AtrPeriod
input double          E2_DisplacementAtr    = 1.5;              // E2 DisplacementAtr: impulse candle body in ATR
input int             E2_SwingLen           = 3;                // E2 SwingLen: half-width of a swing high / low
input bool            E2_RequireBos         = true;             // E2 RequireBos: the impulse must break the last swing
input int             E2_MaxZoneAgeBars     = 48;               // E2 MaxZoneAgeBars: a zone is traded for this many bars
input ENUM_NK_CONFIRM E2_Confirm            = NK_CONFIRM_TOUCH; // E2 Confirm
input ENUM_NK_TZ      E2_SessionTz          = NK_TZ_UTC;        // E2 SessionTz: the clock of the session
input string          E2_SessionStart       = "07:00";          // E2 SessionStart (HH:MM)
input string          E2_SessionEnd         = "12:00";          // E2 SessionEnd
input ENUM_NK_TREND   E2_TrendFilter        = NK_TREND_NONE;    // E2 TrendFilter
input int             E2_EmaPeriod          = 200;              // E2 EmaPeriod
input ENUM_NK_HTF     E2_HtfTrend           = NK_HTF_NONE;      // E2 HtfTrend
input bool            E2_VolBand            = false;            // E2 VolBand
input int             E2_VolLookbackBars    = 1920;             // E2 VolLookbackBars
input double          E2_VolMinPct          = 0.0;              // E2 VolMinPct
input double          E2_VolMaxPct          = 100.0;            // E2 VolMaxPct
input double          E2_SlBufferAtr        = 0.2;              // E2 SlBufferAtr: stop beyond the zone by this many ATR
input double          E2_MinStopAtr         = 1.0;              // E2 MinStopAtr: skip smaller stops (0 = off)
input double          E2_MaxStopAtr         = 0.0;              // E2 MaxStopAtr: skip larger stops (0 = off)
input double          E2_RR                 = 3.0;              // E2 RR
input bool            E2_TargetStructure    = false;            // E2 TargetStructure: aim at the nearest opposing level when far enough
input double          E2_MinTargetR         = 1.0;              // E2 MinTargetR
input int             E2_MaxHoldMinutes     = 480;              // E2 MaxHoldMinutes
input bool            E2_ExitBeforeRollover = true;             // E2 ExitBeforeRollover: close 5 minutes before rollover
input string          E2_RolloverUtc        = "21:00";          // E2 RolloverUtc: the broker's rollover, UTC (HH:MM)
input long            E2_Magic              = 270103;           // E2 Magic
input double          E2_BreakevenAtR       = 0.0;              // E2 BreakevenAtR (0 = off)
input double          E2_TrailAtrMult       = 0.0;              // E2 TrailAtrMult (0 = off)
input double          E2_TrailAfterR        = 0.0;              // E2 TrailAfterR (0 = at once)
input double          E2_PartialTpR         = 0.0;              // E2 PartialTpR (0 = off)
input double          E2_PartialFraction    = 0.5;              // E2 PartialFraction
input int             E2_StaleAfterBars     = 0;                // E2 StaleAfterBars (0 = off)
input double          E2_StaleMinR          = 0.3;              // E2 StaleMinR
input double          E2_MinStepR           = 0.0;              // E2 MinStepR (0 = any)

//--- E3, supply/demand (the inputs are trading_bot's config defaults; XAUUSD, EURUSD, GBPUSD, USDJPY have
//    their own built-in settings) ---------------------------------------------
input group "Engine E3: supply/demand (EXPERIMENTAL: has not passed the validation gate)"
input bool            E3_Enable             = false;            // E3 Enable: trade this engine (off until it passes the gate)
input string          E3_Symbols            = "XAUUSD";         // E3 Symbols
input ENUM_NK_PAIR_SETTINGS E3_PairSettings  = NK_PAIRS_BUILTIN;  // E3 PairSettings: XAUUSD, EURUSD, GBPUSD, USDJPY use their own
input ENUM_TIMEFRAMES E3_Timeframe          = PERIOD_M15;       // E3 Timeframe
input int             E3_AtrPeriod          = 14;               // E3 AtrPeriod
input double          E3_DisplacementAtr    = 1.5;              // E3 DisplacementAtr: leg-out candle body in ATR
input int             E3_BaseMaxCandles     = 3;                // E3 BaseMaxCandles: candles in the base
input double          E3_BaseMaxRangeAtr    = 0.8;              // E3 BaseMaxRangeAtr: each base candle's range in ATR
input int             E3_SwingLen           = 3;                // E3 SwingLen: half-width of a swing (structure target)
input int             E3_MaxZoneAgeBars     = 96;               // E3 MaxZoneAgeBars
input ENUM_NK_CONFIRM E3_Confirm            = NK_CONFIRM_TOUCH; // E3 Confirm
input ENUM_NK_TZ      E3_SessionTz          = NK_TZ_UTC;        // E3 SessionTz
input string          E3_SessionStart       = "07:00";          // E3 SessionStart (HH:MM)
input string          E3_SessionEnd         = "17:00";          // E3 SessionEnd
input ENUM_NK_TREND   E3_TrendFilter        = NK_TREND_EMA;     // E3 TrendFilter
input int             E3_EmaPeriod          = 200;              // E3 EmaPeriod
input ENUM_NK_HTF     E3_HtfTrend           = NK_HTF_NONE;      // E3 HtfTrend
input double          E3_SlBufferAtr        = 0.2;              // E3 SlBufferAtr
input double          E3_MinStopAtr         = 0.0;              // E3 MinStopAtr (0 = off)
input double          E3_MaxStopAtr         = 0.0;              // E3 MaxStopAtr (0 = off)
input double          E3_RR                 = 2.0;              // E3 RR
input bool            E3_TargetStructure    = false;            // E3 TargetStructure
input double          E3_MinTargetR         = 1.0;              // E3 MinTargetR
input int             E3_MaxHoldMinutes     = 480;              // E3 MaxHoldMinutes
input bool            E3_ExitBeforeRollover = true;             // E3 ExitBeforeRollover
input string          E3_RolloverUtc        = "21:00";          // E3 RolloverUtc (HH:MM)
input long            E3_Magic              = 270104;           // E3 Magic
input double          E3_BreakevenAtR       = 0.0;              // E3 BreakevenAtR (0 = off)
input double          E3_TrailAtrMult       = 0.0;              // E3 TrailAtrMult (0 = off)
input double          E3_TrailAfterR        = 0.0;              // E3 TrailAfterR (0 = at once)
input double          E3_PartialTpR         = 0.0;              // E3 PartialTpR (0 = off)
input double          E3_PartialFraction    = 0.5;              // E3 PartialFraction
input int             E3_StaleAfterBars     = 0;                // E3 StaleAfterBars (0 = off)
input double          E3_StaleMinR          = 0.3;              // E3 StaleMinR
input double          E3_MinStepR           = 0.0;              // E3 MinStepR (0 = any)

//--- E5, volume profile (the inputs are trading_bot's config defaults; USDJPY runs the settings it ran live,
//    XAUUSD, EURUSD, GBPUSD the lab's) ----------------------------------------
input group "Engine E5: volume profile (EXPERIMENTAL: has not passed the validation gate)"
input bool            E5_Enable             = false;            // E5 Enable: trade this engine (off until it passes the gate)
input string          E5_Symbols            = "USDJPY";         // E5 Symbols
input ENUM_NK_PAIR_SETTINGS E5_PairSettings  = NK_PAIRS_BUILTIN;  // E5 PairSettings: USDJPY, XAUUSD, EURUSD, GBPUSD use their own
input ENUM_TIMEFRAMES E5_Timeframe          = PERIOD_M15;       // E5 Timeframe
input int             E5_AtrPeriod          = 14;               // E5 AtrPeriod
input ENUM_NK_TZ      E5_Tz                 = NK_TZ_UTC;        // E5 Tz: the clock of the profile window
input string          E5_ProfileStart       = "00:00";          // E5 ProfileStart: the profile window (HH:MM)
input string          E5_ProfileEnd         = "00:00";          // E5 ProfileEnd (equal to the start: the whole day)
input double          E5_MinProfileFill     = 0.6;              // E5 MinProfileFill: skip windows with fewer bars
input int             E5_Rows               = 400;              // E5 Rows: price rows of the profile
input double          E5_ValueAreaPct       = 0.7;              // E5 ValueAreaPct
input double          E5_HvnPct             = 0.5;              // E5 HvnPct: the POC zone's share of the POC row
input string          E5_Setups             = "breakout,va_reversal,poc_bounce"; // E5 Setups: checked in this order
input double          E5_WickFrac           = 0.4;              // E5 WickFrac: POC bounce rejection wick
input double          E5_MinExcursionAtr    = 0.5;              // E5 MinExcursionAtr: value-area reversal
input double          E5_MinTargetR         = 1.0;              // E5 MinTargetR: value-area reversal target
input double          E5_BreakoutVolumeMult = 1.5;              // E5 BreakoutVolumeMult (0 = no volume test)
input int             E5_VolumeLookback     = 20;               // E5 VolumeLookback
input double          E5_RetestAtr          = 0.3;              // E5 RetestAtr
input int             E5_MaxSetupBars       = 32;               // E5 MaxSetupBars
input bool            E5_PocSequence        = false;            // E5 PocSequence: follow the last three POCs
input ENUM_NK_HTF     E5_HtfTrend           = NK_HTF_NONE;      // E5 HtfTrend
input ENUM_NK_TZ      E5_SessionTz          = NK_TZ_UTC;        // E5 SessionTz
input string          E5_SessionStart       = "07:00";          // E5 SessionStart (HH:MM)
input string          E5_SessionEnd         = "17:00";          // E5 SessionEnd
input double          E5_RR                 = 2.0;              // E5 RR
input double          E5_SlBufferAtr        = 0.2;              // E5 SlBufferAtr
input double          E5_MinStopAtr         = 0.0;              // E5 MinStopAtr (0 = off)
input double          E5_MaxStopAtr         = 0.0;              // E5 MaxStopAtr (0 = off)
input int             E5_MaxHoldMinutes     = 480;              // E5 MaxHoldMinutes
input bool            E5_ExitBeforeRollover = true;             // E5 ExitBeforeRollover
input string          E5_RolloverUtc        = "21:00";          // E5 RolloverUtc (HH:MM)
input long            E5_Magic              = 270105;           // E5 Magic
input double          E5_BreakevenAtR       = 0.0;              // E5 BreakevenAtR (0 = off)
input double          E5_TrailAtrMult       = 0.0;              // E5 TrailAtrMult (0 = off)
input double          E5_TrailAfterR        = 0.0;              // E5 TrailAfterR (0 = at once)
input double          E5_PartialTpR         = 0.0;              // E5 PartialTpR (0 = off)
input double          E5_PartialFraction    = 0.5;              // E5 PartialFraction
input int             E5_StaleAfterBars     = 0;                // E5 StaleAfterBars (0 = off)
input double          E5_StaleMinR          = 0.3;              // E5 StaleMinR
input double          E5_MinStepR           = 0.0;              // E5 MinStepR (0 = any)

//--- E6, the scalper (PRD 7.2 E6, 16 B34-B37): the setting the lab chose on gold in the London-New York overlap
//    (pullback, target 1R, out within 60 minutes), on gold and BTCUSD, at every hour by default (Hours). It FAILED
//    the validation gate
input group "Engine E6: scalper (EXPERIMENTAL: failed the validation gate)"
input bool            E6_Enable             = false;            // E6 Enable: trade this engine
input string          E6_Symbols            = "XAUUSD,BTCUSD";  // E6 Symbols (gold and BTCUSD, PRD 16 B35)
input ENUM_TIMEFRAMES E6_Timeframe          = PERIOD_M5;        // E6 Timeframe
input int             E6_AtrPeriod          = 14;               // E6 AtrPeriod
input ENUM_NK_SCALP_RULE E6_Rule            = NK_SCALP_PULLBACK; // E6 Rule
input ENUM_NK_SCALP_HOURS E6_Hours          = NK_SCALP_ALWAYS;   // E6 Hours: Always, or only the London-New York overlap
input ENUM_NK_TZ      E6_Tz                 = NK_TZ_LONDON;     // E6 Tz: the clock of the overlap times below
input string          E6_SessionStart       = "13:00";          // E6 SessionStart (Hours Overlap): entries on bars closing after this
input string          E6_EntryEnd           = "15:45";          // E6 EntryEnd (Hours Overlap): ... up to and including this
input string          E6_ExitTime           = "16:00";          // E6 ExitTime (Hours Overlap): every trade is out by then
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

//--- E7 and E8 (PRD 16 B55): published rules on US index CFDs at their published settings, so they have no setting
//    to change. Experimental, off by default: neither has passed the validation gate (PRD 9.3)
input group "Engine E7: noise area on US indices (EXPERIMENTAL: not refuted, PRD 16 B53)"
input bool            E7_Enable             = false;            // E7 Enable: trade this engine
input string          E7_Symbols            = "USTEC";          // E7 Symbols (tested on USTEC: the Nasdaq 100)
input long            E7_Magic              = 270107;           // E7 Magic

input group "Engine E8: index dip in an uptrend (EXPERIMENTAL: PRD 16 B53)"
input bool            E8_Enable             = false;            // E8 Enable: trade this engine
input string          E8_Symbols            = "USTEC,US500";    // E8 Symbols (held over nights and weekends)
input long            E8_Magic              = 270108;           // E8 Magic

//+------------------------------------------------------------------+
void NkSetManagement(NkManagement &m, const double breakeven_at_r, const double trail_atr_mult,
                     const double trail_after_r, const double partial_tp_r, const double partial_fraction,
                     const int stale_after_bars, const double stale_min_r, const double min_step_r)
  {
   m.breakeven_at_r = MathMax(0.0, breakeven_at_r);
   m.trail_atr_mult = MathMax(0.0, trail_atr_mult);
   m.trail_after_r = MathMax(0.0, trail_after_r);
   m.partial_tp_r = MathMax(0.0, partial_tp_r);
   m.partial_fraction = partial_fraction;
   m.stale_after_bars = MathMax(0, stale_after_bars);
   m.stale_min_r = stale_min_r;
   m.min_step_r = MathMax(0.0, min_step_r);
  }

string NkManagementProblem(const NkManagement &m, const string prefix)
  {
   if(!(m.partial_fraction > 0 && m.partial_fraction < 1))
      return(prefix + " PartialFraction must be between 0 and 1");
   if(m.stale_min_r < 0)
      return(prefix + " StaleMinR must not be negative");
   return("");
  }

CNkRangeBreakout *NkMakeE1L(void)
  {
   CNkRangeBreakout *e = new CNkRangeBreakout();
   e.name = "range_breakout_london";
   e.label = "E1 London";
   e.code = "E1L";
   e.magic = E1L_Magic;
   e.tf = E1L_Timeframe;
   e.atr_period = E1L_AtrPeriod;
   e.p.tz = E1L_Tz;
   e.p.range_start = NkParseHHMM(E1L_RangeStart);
   e.p.range_end = NkParseHHMM(E1L_RangeEnd);
   e.p.entry_end = NkParseHHMM(E1L_EntryEnd);
   e.p.exit_time = NkParseHHMM(E1L_ExitTime);
   e.p.buffer_atr = E1L_BufferAtr;
   e.p.min_range_atr = MathMax(0.0, E1L_MinRangeAtr);
   e.p.max_range_atr = MathMax(0.0, E1L_MaxRangeAtr);
   e.p.stop = E1L_Stop;
   e.p.sl_atr_mult = E1L_SlAtrMult;
   e.p.rr = E1L_RR;
   e.p.target = E1L_TargetPrevDay ? NK_TARGET_PREV_DAY : NK_TARGET_RR;
   e.p.min_target_r = E1L_MinTargetR;
   e.p.trend = E1L_TrendFilter;
   e.p.ema_period = E1L_EmaPeriod;
   e.p.htf = E1L_HtfTrend;
   e.p.vol_band = E1L_VolBand;
   e.p.vol_lookback = E1L_VolLookbackBars;
   e.p.vol_min_pct = E1L_VolMinPct;
   e.p.vol_max_pct = E1L_VolMaxPct;
   e.p.max_spread_stop_frac = MathMax(0.0, E1L_MaxSpreadStopFrac);
   e.p.max_hold_minutes = MathMax(0, E1L_MaxHoldMinutes);
   e.p.range_name = "Asian";
   e.p.reference = "session_breakout";
   NkSetManagement(e.mgmt, E1L_BreakevenAtR, E1L_TrailAtrMult, E1L_TrailAfterR, E1L_PartialTpR, E1L_PartialFraction,
                   E1L_StaleAfterBars, E1L_StaleMinR, E1L_MinStepR);
   return(e);
  }

CNkRangeBreakout *NkMakeE1U(void)
  {
   CNkRangeBreakout *e = new CNkRangeBreakout();
   e.name = "range_breakout_us";
   e.label = "E1 US open";
   e.code = "E1U";
   e.magic = E1U_Magic;
   e.tf = E1U_Timeframe;
   e.atr_period = E1U_AtrPeriod;
   e.p.tz = E1U_Tz;
   e.p.range_start = NkParseHHMM(E1U_RangeStart);
   e.p.range_end = NkParseHHMM(E1U_RangeEnd);
   e.p.entry_end = NkParseHHMM(E1U_EntryEnd);
   e.p.exit_time = NkParseHHMM(E1U_ExitTime);
   e.p.buffer_atr = E1U_BufferAtr;
   e.p.min_range_atr = MathMax(0.0, E1U_MinRangeAtr);
   e.p.max_range_atr = MathMax(0.0, E1U_MaxRangeAtr);
   e.p.stop = E1U_Stop;
   e.p.sl_atr_mult = E1U_SlAtrMult;
   e.p.rr = E1U_RR;
   e.p.target = E1U_TargetPrevDay ? NK_TARGET_PREV_DAY : NK_TARGET_RR;
   e.p.min_target_r = E1U_MinTargetR;
   e.p.trend = E1U_TrendFilter;
   e.p.ema_period = E1U_EmaPeriod;
   e.p.htf = E1U_HtfTrend;
   e.p.vol_band = E1U_VolBand;
   e.p.vol_lookback = E1U_VolLookbackBars;
   e.p.vol_min_pct = E1U_VolMinPct;
   e.p.vol_max_pct = E1U_VolMaxPct;
   e.p.max_spread_stop_frac = MathMax(0.0, E1U_MaxSpreadStopFrac);
   e.p.max_hold_minutes = MathMax(0, E1U_MaxHoldMinutes);
   e.p.range_name = "US-open";
   e.p.reference = "scalp_breakout";
   NkSetManagement(e.mgmt, E1U_BreakevenAtR, E1U_TrailAtrMult, E1U_TrailAfterR, E1U_PartialTpR, E1U_PartialFraction,
                   E1U_StaleAfterBars, E1U_StaleMinR, E1U_MinStepR);
   return(e);
  }

CNkOrderBlock *NkMakeE2(void)
  {
   CNkOrderBlock *e = new CNkOrderBlock();
   e.name = "order_block";
   e.label = "E2 Order block";
   e.code = "E2";
   e.magic = E2_Magic;
   e.tf = E2_Timeframe;
   e.atr_period = E2_AtrPeriod;
   e.p.lookback_bars = 300;
   e.p.max_zone_age_bars = E2_MaxZoneAgeBars;
   e.p.displacement_atr = E2_DisplacementAtr;
   e.p.swing_len = E2_SwingLen;
   e.p.require_bos = E2_RequireBos;
   e.p.confirm = E2_Confirm;
   e.p.trend = E2_TrendFilter;
   e.p.ema_period = E2_EmaPeriod;
   e.p.htf = E2_HtfTrend;
   e.p.session_tz = E2_SessionTz;
   e.p.session_start = NkParseHHMM(E2_SessionStart);
   e.p.session_end = NkParseHHMM(E2_SessionEnd);
   e.p.vol_band = E2_VolBand;
   e.p.vol_lookback = E2_VolLookbackBars;
   e.p.vol_min_pct = E2_VolMinPct;
   e.p.vol_max_pct = E2_VolMaxPct;
   e.p.rr = E2_RR;
   e.p.target = E2_TargetStructure ? NK_TARGET_STRUCTURE : NK_TARGET_RR;
   e.p.min_target_r = E2_MinTargetR;
   e.p.sl_buffer_atr = E2_SlBufferAtr;
   e.p.min_stop_atr = MathMax(0.0, E2_MinStopAtr);
   e.p.max_stop_atr = MathMax(0.0, E2_MaxStopAtr);
   e.p.max_hold_minutes = E2_MaxHoldMinutes;
   e.p.exit_before_rollover = E2_ExitBeforeRollover;
   e.p.rollover_utc = NkParseHHMM(E2_RolloverUtc);
   NkSetManagement(e.mgmt, E2_BreakevenAtR, E2_TrailAtrMult, E2_TrailAfterR, E2_PartialTpR, E2_PartialFraction,
                   E2_StaleAfterBars, E2_StaleMinR, E2_MinStepR);
   return(e);
  }

CNkSupplyDemand *NkMakeE3(void)
  {
   CNkSupplyDemand *e = new CNkSupplyDemand();
   e.name = "supply_demand";
   e.label = "E3 Supply/demand";
   e.code = "E3";
   e.magic = E3_Magic;
   e.tf = E3_Timeframe;
   e.atr_period = E3_AtrPeriod;
   e.p.lookback_bars = 300;
   e.p.max_zone_age_bars = E3_MaxZoneAgeBars;
   e.p.displacement_atr = E3_DisplacementAtr;
   e.p.base_max_candles = E3_BaseMaxCandles;
   e.p.base_max_range_atr = E3_BaseMaxRangeAtr;
   e.p.swing_len = E3_SwingLen;
   e.p.confirm = E3_Confirm;
   e.p.trend = E3_TrendFilter;
   e.p.ema_period = E3_EmaPeriod;
   e.p.htf = E3_HtfTrend;
   e.p.session_tz = E3_SessionTz;
   e.p.session_start = NkParseHHMM(E3_SessionStart);
   e.p.session_end = NkParseHHMM(E3_SessionEnd);
   e.p.vol_band = false;
   e.p.rr = E3_RR;
   e.p.target = E3_TargetStructure ? NK_TARGET_STRUCTURE : NK_TARGET_RR;
   e.p.min_target_r = E3_MinTargetR;
   e.p.sl_buffer_atr = E3_SlBufferAtr;
   e.p.min_stop_atr = MathMax(0.0, E3_MinStopAtr);
   e.p.max_stop_atr = MathMax(0.0, E3_MaxStopAtr);
   e.p.max_hold_minutes = E3_MaxHoldMinutes;
   e.p.exit_before_rollover = E3_ExitBeforeRollover;
   e.p.rollover_utc = NkParseHHMM(E3_RolloverUtc);
   NkSetManagement(e.mgmt, E3_BreakevenAtR, E3_TrailAtrMult, E3_TrailAfterR, E3_PartialTpR, E3_PartialFraction,
                   E3_StaleAfterBars, E3_StaleMinR, E3_MinStepR);
   return(e);
  }

CNkVolumeProfile *NkMakeE5(void)
  {
   CNkVolumeProfile *e = new CNkVolumeProfile();
   e.name = "volume_profile";
   e.label = "E5 Volume profile";
   e.code = "E5";
   e.magic = E5_Magic;
   e.tf = E5_Timeframe;
   e.atr_period = E5_AtrPeriod;
   e.p.tz = E5_Tz;
   e.p.profile_start = NkParseHHMM(E5_ProfileStart);
   e.p.profile_end = NkParseHHMM(E5_ProfileEnd);
   e.p.min_profile_fill = E5_MinProfileFill;
   e.p.rows = E5_Rows;
   e.p.value_area_pct = E5_ValueAreaPct;
   e.p.hvn_pct = E5_HvnPct;
   if(!e.SetSetups(E5_Setups))
      e.p.setup_count = 0;                  // Validate() names the input
   e.p.wick_frac = E5_WickFrac;
   e.p.min_excursion_atr = E5_MinExcursionAtr;
   e.p.min_target_r = E5_MinTargetR;
   e.p.breakout_volume_mult = MathMax(0.0, E5_BreakoutVolumeMult);
   e.p.volume_lookback = E5_VolumeLookback;
   e.p.retest_atr = E5_RetestAtr;
   e.p.max_setup_bars = E5_MaxSetupBars;
   e.p.poc_sequence = E5_PocSequence;
   e.p.htf = E5_HtfTrend;
   e.p.session_tz = E5_SessionTz;
   e.p.session_start = NkParseHHMM(E5_SessionStart);
   e.p.session_end = NkParseHHMM(E5_SessionEnd);
   e.p.rr = E5_RR;
   e.p.sl_buffer_atr = E5_SlBufferAtr;
   e.p.min_stop_atr = MathMax(0.0, E5_MinStopAtr);
   e.p.max_stop_atr = MathMax(0.0, E5_MaxStopAtr);
   e.p.max_hold_minutes = E5_MaxHoldMinutes;
   e.p.exit_before_rollover = E5_ExitBeforeRollover;
   e.p.rollover_utc = NkParseHHMM(E5_RolloverUtc);
   NkSetManagement(e.mgmt, E5_BreakevenAtR, E5_TrailAtrMult, E5_TrailAfterR, E5_PartialTpR, E5_PartialFraction,
                   E5_StaleAfterBars, E5_StaleMinR, E5_MinStepR);
   return(e);
  }

CNkOverlapScalper *NkMakeE6(void)
  {
   CNkOverlapScalper *e = new CNkOverlapScalper();
   e.name = "overlap_scalper";
   e.label = "E6 Scalper";
   e.code = "E6";
   e.magic = E6_Magic;
   e.tf = E6_Timeframe;
   e.atr_period = E6_AtrPeriod;
   e.trades_per_day = MathMax(1, E6_TradesPerDay);
   e.p.rule = E6_Rule;
   e.p.hours = E6_Hours;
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

CNkNoiseArea *NkMakeE7(void)
  {
   CNkNoiseArea *e = new CNkNoiseArea();
   e.name = "noise_area";
   e.label = "E7 Noise area";
   e.code = "E7";
   e.magic = E7_Magic;
   return(e);
  }

CNkIndexDip *NkMakeE8(void)
  {
   CNkIndexDip *e = new CNkIndexDip();
   e.name = "index_dip";
   e.label = "E8 Index dip";
   e.code = "E8";
   e.magic = E8_Magic;
   return(e);
  }

//--- a fresh engine of a slot ("E1L", "E1U", "E2", "E3", "E5", "E6", "E7", "E8") from the inputs; NULL for an
//    unknown slot
CNkEngine *NkMakeSlot(const string code)
  {
   if(code == "E1L")
      return(NkMakeE1L());
   if(code == "E1U")
      return(NkMakeE1U());
   if(code == "E2")
      return(NkMakeE2());
   if(code == "E3")
      return(NkMakeE3());
   if(code == "E5")
      return(NkMakeE5());
   if(code == "E6")
      return(NkMakeE6());
   if(code == "E7")
      return(NkMakeE7());
   if(code == "E8")
      return(NkMakeE8());
   return(NULL);
  }

ENUM_NK_PAIR_SETTINGS NkPairSettingsMode(const string code)
  {
   if(code == "E1L")
      return(E1L_PairSettings);
   if(code == "E1U")
      return(E1U_PairSettings);
   if(code == "E2")
      return(E2_PairSettings);
   if(code == "E3")
      return(E3_PairSettings);
   if(code == "E5")
      return(E5_PairSettings);
   return(NK_PAIRS_INPUTS);                 // an engine with no built-in pair settings (E6, E7, E8)
  }

bool NkPairSettingsE1(CNkRangeBreakout *e, const string code, const string base)
  {
   return(code == "E1L" ? NkPairSettingsE1L(e, base) : NkPairSettingsE1U(e, base));
  }

//--- the engine one engine-symbol pair runs: the slot's inputs, then that pair's built-in settings when it has
//    some and the slot's PairSettings input says Built-in. `builtin` tells which. The caller owns the object.
CNkEngine *NkMakePairEngine(const string code, const string base, bool &builtin)
  {
   builtin = false;
   CNkEngine *e = NkMakeSlot(code);
   if(e == NULL || NkPairSettingsMode(code) != NK_PAIRS_BUILTIN)
      return(e);
   if(code == "E1L" || code == "E1U")
      builtin = NkPairSettingsE1(dynamic_cast<CNkRangeBreakout *>(e), code, base);
   else
      if(code == "E2")
         builtin = NkPairSettingsE2(dynamic_cast<CNkOrderBlock *>(e), base);
      else
         if(code == "E3")
            builtin = NkPairSettingsE3(dynamic_cast<CNkSupplyDemand *>(e), base);
         else
            if(code == "E5")
               builtin = NkPairSettingsE5(dynamic_cast<CNkVolumeProfile *>(e), base);
   return(e);
  }

//--- the engines the inputs describe. `only_enabled` = false gives all of them (DecisionDump of a chosen engine).
//    `symbols[k]` is the Symbols input of engines[k]. The caller owns the objects.
int NkBuildEngines(const bool only_enabled, CNkEngine *&engines[], string &symbols[])
  {
   const int slots = 8;
   string codes[8] = {"E1L", "E1U", "E2", "E3", "E5", "E6", "E7", "E8"};
   bool enabled[8];
   enabled[0] = E1L_Enable;
   enabled[1] = E1U_Enable;
   enabled[2] = E2_Enable;
   enabled[3] = E3_Enable;
   enabled[4] = E5_Enable;
   enabled[5] = E6_Enable;
   enabled[6] = E7_Enable;
   enabled[7] = E8_Enable;
   string lists[8];
   lists[0] = E1L_Symbols;
   lists[1] = E1U_Symbols;
   lists[2] = E2_Symbols;
   lists[3] = E3_Symbols;
   lists[4] = E5_Symbols;
   lists[5] = E6_Symbols;
   lists[6] = E7_Symbols;
   lists[7] = E8_Symbols;
   int n = 0;
   ArrayResize(engines, slots);
   ArrayResize(symbols, slots);
   for(int k = 0; k < slots; k++)
     {
      if(!enabled[k] && only_enabled)
         continue;
      engines[n] = NkMakeSlot(codes[k]);
      symbols[n++] = lists[k];
     }
   ArrayResize(engines, n);
   ArrayResize(symbols, n);
   return(n);
  }

//--- "XAUUSD, eurusd" -> {"XAUUSD", "EURUSD"}
int NkSplitSymbols(const string list, string &out[])
  {
   string parts[];
   int n = StringSplit(list, ',', parts);
   int m = 0;
   ArrayResize(out, 0);
   for(int i = 0; i < n; i++)
     {
      string s = parts[i];
      StringTrimLeft(s);
      StringTrimRight(s);
      StringToUpper(s);
      if(StringLen(s) == 0)
         continue;
      bool seen = false;
      for(int k = 0; k < m; k++)
         if(out[k] == s)
            seen = true;
      if(seen)
         continue;
      ArrayResize(out, m + 1);
      out[m++] = s;
     }
   return(m);
  }

#endif // NEKE_ENGINE_INPUTS_MQH
