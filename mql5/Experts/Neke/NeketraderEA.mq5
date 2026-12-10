//+------------------------------------------------------------------+
//| NeketraderEA.mq5: the Expert Advisor (PRD docs/PRD.md).          |
//|                                                                  |
//| One instance, attached to one chart, trades all configured       |
//| symbols; it does not depend on the chart's symbol or timeframe   |
//| (PRD 6.1). Events:                                               |
//|   OnInit             checks, state, recovery, panel, 1 s timer   |
//|   OnTimer (1 s)      the main loop (PRD 6.2)                     |
//|   OnTick             nothing heavy                               |
//|   OnTradeTransaction fills and closes of the EA's own positions  |
//|   OnChartEvent       the panel                                   |
//|   OnDeinit           save state; positions keep their SL and TP  |
//|                                                                  |
//| Binding rules (PRD 4): every order carries SL and TP; size comes |
//| only from Risk.mqh; every entry goes through Entry::Decide;      |
//| decisions read closed bars only; the EA touches only positions   |
//| with its own magic numbers; first attach starts in Off.          |
//+------------------------------------------------------------------+
#property copyright   "Neketrader"
// "#property version" is added at release 1.00: the compiler accepts only versions from 1.00 up (MQL5 Market rule).
// The version shown on the panel is NK_VERSION (Include/Neke/Types.mqh).
#property description "Rule-based engines with risk-based sizing, broker-side SL and TP on every order, and loss limits."
#property description "Starts in Off. No promise of profit: trading can lose all the money in the account."
#property strict

#include <Neke\Types.mqh>
#include <Neke\Context.mqh>
#include <Neke\EngineInputs.mqh>
#include <Neke\Entry.mqh>
#include <Neke\Orders.mqh>
#include <Neke\Trader.mqh>
#include <Neke\State.mqh>
#include <Neke\Licence.mqh>
#include <Neke\Panel.mqh>

//--- General -----------------------------------------------------------------
input group "General"
input string              InpSymbolMap              = "";            // SymbolMap: broker names, e.g. XAUUSD=XAUUSDm (empty = find by itself)
input string              InpMaxSpreadPoints        = "";            // MaxSpreadPoints: spread cap per symbol, e.g. XAUUSD=300 (no cap = no trades)
input bool                InpResumeModeAfterRestart = true;          // ResumeModeAfterRestart: return to the last mode you chose
input int                 InpApprovalTimeoutSeconds = 300;           // ApprovalTimeoutSeconds: how long a Yes / No request waits
input ENUM_NK_TRADING_DAY InpTradingDay             = NK_DAY_UTC;    // TradingDay: the day the daily limits and counts run on
input bool                InpShowPanel              = true;          // ShowPanel: show the panel on the chart
input int                 InpPanelX                 = 20;            // PanelX: panel position from the left
input int                 InpPanelY                 = 30;            // PanelY: panel position from the top
input int                 InpPanelScalePct          = 0;             // PanelScalePct: panel size in % (0 = fit this screen by itself)
input bool                InpPushNotifications      = true;          // PushNotifications: to the MT5 phone app
input bool                InpTerminalAlerts         = true;          // TerminalAlerts: pop-up alerts in the terminal
input int                 InpReportDays             = 30;            // ReportDays: the period of the Report button (0 = everything)
input string              InpForwardTestSince       = "";            // ForwardTestSince: the forward test's first day, YYYY.MM.DD: the panel counts from it (empty = off)

//--- Risk --------------------------------------------------------------------
input group "Risk"
input double              InpRiskPerTradePct          = 0.5;         // RiskPerTradePct: % of equity risked per trade
input string              InpRiskPerTradeBySymbol     = "";          // RiskPerTradeBySymbol: another risk % for a symbol, e.g. EURUSD=1,XAUUSD=0.25 (empty = RiskPerTradePct for all)
input double              InpMaxDailyLossPct          = 2.0;         // MaxDailyLossPct: the EA's own loss today that switches it Off
input double              InpMaxDrawdownPct           = 10.0;        // MaxDrawdownPct: the EA's own drawdown that switches it Off
input double              InpMaxWeeklyLossPct         = 0.0;         // MaxWeeklyLossPct: the same for the week (0 = off)
input int                 InpMaxOpenTradesTotal       = 6;           // MaxOpenTradesTotal
input int                 InpMaxOpenTradesPerSymbol   = 6;           // MaxOpenTradesPerSymbol: no adding while the open ones on that symbol and side lose together
input int                 InpMaxTradesPerSymbolPerDay = 6;           // MaxTradesPerSymbolPerDay
input ENUM_NK_COUNT_SCOPE InpTradesPerDayScope        = NK_SCOPE_PAIR; // TradesPerDayScope: who shares the daily count
input double              InpMaxEntryDriftR           = 0.3;         // MaxEntryDriftR: refuse when price moved more than this part of the stop
input double              InpMinLotMaxRiskPct         = 0.0;         // MinLotMaxRiskPct: small accounts, trade the minimum lot up to this risk % (0 = off)
input double              InpMaxOpenRiskPct           = 2.0;         // MaxOpenRiskPct: cap on the open trades' total risk (0 = off)
input bool                InpEntryWithinLossLimits    = false;       // EntryWithinLossLimits: no trade whose stop-out would pass a loss limit
input int                 InpMaxSameCurrencyDirection = 0;           // MaxSameCurrencyDirection: trades holding one currency the same way (0 = off)
input int                 InpSpreadBreachSeconds      = 120;         // SpreadBreachSeconds: spread above its cap this long pauses the symbol
input bool                InpWeekendRule              = true;        // WeekendRule: no forex entries from Friday 20:00 to Sunday 22:00 UTC (crypto trades every day)
input string              InpRolloverUtc              = "21:00";     // RolloverUtc: the broker's daily rollover, UTC (HH:MM, or auto = the server's midnight)
input bool                InpCryptoNoRolloverHold     = true;        // CryptoNoRolloverHold: no BTCUSD entry whose time exit crosses the rollover (swap)
input string              InpDrawdownPeakSince        = "";          // DrawdownPeakSince: count drawdown from this UTC date, YYYY.MM.DD (empty = all time)
input string              InpAdaptiveDrawdownSteps    = "";          // AdaptiveDrawdownSteps: e.g. 5:0.5,10:0.25 (empty = off)
input double              InpHighVolAtrRatio          = 0.0;         // HighVolAtrRatio: ATR over its median from which risk is cut (0 = off)
input double              InpHighVolMultiplier        = 1.0;         // HighVolMultiplier: the risk multiplier in high volatility

//--- Group exits (EA-FR-56, PRD 16 B39) ----------------------------------------
input group "Group exits: the EA's open trades on one symbol and side, together (2 or more)"
input bool                InpGroupExits               = true;        // GroupExits: total take-profit, total stop-loss and the lock below
input double              InpGroupTakeProfitR         = 3.0;         // GroupTakeProfitR: close them all when together they made this many R (0 = off)
input double              InpGroupStopLossR           = 0.0;         // GroupStopLossR: close them all when together they lost this many R (0 = off; in the tests it cost results)
input double              InpGroupLockAtR             = 1.5;         // GroupLockAtR: from this result on, move the stops so that the group keeps GroupLockR (0 = off)
input double              InpGroupLockR               = 0.5;         // GroupLockR: what the lock keeps; it follows the result up at the same distance

//--- News --------------------------------------------------------------------
input group "News"
input bool                InpNewsBlackout       = true;              // NewsBlackout: no entries around high-importance news
input int                 InpNewsMinutesBefore  = 30;                // NewsMinutesBefore
input int                 InpNewsMinutesAfter   = 30;                // NewsMinutesAfter

//--- Licence -----------------------------------------------------------------
input group "Licence (real accounts; demo accounts need no key)"
input string              InpLicenceKey         = "";                // LicenceKey: the key you received
input string              InpLicenceServerUrl   = "";                // LicenceServerUrl: leave empty (only change it if support asks you to)

//--- Strategy Tester only -----------------------------------------------------
input group "Strategy Tester only (no effect on a chart)"
input double              InpTesterServerUtcOffsetHours = 0.0;       // TesterServerUtcOffsetHours: server time minus UTC (tester only)
input ENUM_NK_DST         InpTesterServerDst    = NK_DST_NONE;       // TesterServerDst: the server's daylight-saving rule (tester only)
input ENUM_NK_MODE        InpTesterMode         = NK_MODE_AUTO;      // TesterMode: the mode a tester run uses
input bool                InpTesterJournal      = true;              // TesterJournal: write the CSV journals in the tester
input int                 InpDevRestartMinutes  = 0;                 // DevRestartMinutes: simulate a restart this often in the tester (0 = off)

//--- globals -----------------------------------------------------------------
CNkContext g_ctx;
CNkOrders  g_orders;
CNkTrader  g_trader;
CNkLicence g_licence;
CNkPanel   g_panel;
bool       g_ready = false;
bool       g_waiting = false;        // attached before the terminal reached the trade server
bool       g_refused = false;        // the start was refused: its message stays on the chart
int        g_last_deinit = -1;       // why OnDeinit ran last (-1: this is a fresh load of the EA)
bool       g_lock_owned = false;
datetime   g_saved_at = 0;
datetime   g_dev_restart_at = 0;
int        g_dev_restarts = 0;       // simulated restarts done in this tester run, and how many did not match
int        g_dev_mismatches = 0;
datetime   g_minute_seen = 0;
bool       g_tick_seen = false;      // a tick of the chart's symbol arrived since the last loop (Strategy Tester)
datetime   g_last_loop = 0;          // UTC of the last full loop (Strategy Tester)
string     g_start_note = "";
string     g_symbol_note = "";      // B38: symbols found by search although SymbolMap names another
string     g_why_logged = "";       // B38: the last "not trading: ..." line written to the Experts log
int        g_panel_tries = 0;        // panel builds that failed in a row
int        g_offset_said = INT_MAX;  // B56: the server offset the Experts log last named, and the terminal's beside it
int        g_terminal_said = INT_MAX;
uint       g_panel_try_at = 0;       // GetTickCount of the last one

//+------------------------------------------------------------------+
//| A refusal on start: on the chart and in the Experts log (EA-FR-5)|
//+------------------------------------------------------------------+
//--- "UTC+0.0", "UTC-5.0" from an offset in seconds
string OffsetText(const int offset_s)
  {
   return("UTC" + (offset_s >= 0 ? "+" : "") + DoubleToString(offset_s / 3600.0, 1));
  }

//--- PRD 16 B56: the server offset in use is the quotes' own once a quote confirms it. Said in the Experts log then,
//    with the terminal's estimate when the two differ, and again whenever either changes
void SayServerClock(void)
  {
   if(g_ctx.tester || !g_ctx.clock.Confirmed())
      return;
   int use = g_ctx.clock.OffsetNow();
   int terminal = g_ctx.clock.TerminalOffset();
   if(use == g_offset_said && terminal == g_terminal_said)
      return;
   g_offset_said = use;
   g_terminal_said = terminal;
   if(use == terminal)
      Print(NK_PRODUCT, ": server time is ", OffsetText(use), ", confirmed by the quotes");
   else
      Print(NK_PRODUCT, ": server time is ", OffsetText(use), " by the quotes' own times; the terminal's server time "
            "says ", OffsetText(terminal), ". The EA uses the quotes (PRD 16 B56)");
  }

int Refuse(const string message)
  {
   string text = NK_PRODUCT + " did not start: " + message;
   g_refused = true;
   Print(text);
   Comment(text);
   if(!MQLInfoInteger(MQL_TESTER))
      Alert(text);
   return(INIT_FAILED);
  }

string LockName(void)
  {
   return("NekeEA." + IntegerToString(AccountInfoInteger(ACCOUNT_LOGIN)) + ".chart");
  }

string BeatName(void)
  {
   return("NekeEA." + IntegerToString(AccountInfoInteger(ACCOUNT_LOGIN)) + ".beat");
  }

//--- one instance per account (EA-FR-43): a terminal global variable holds the chart, another a heartbeat
bool TakeLock(string &why)
  {
   if(g_ctx.tester)
      return(true);
   string lock = LockName(), beat = BeatName();
   if(GlobalVariableCheck(lock) && GlobalVariableCheck(beat))
     {
      long owner = (long)GlobalVariableGet(lock);
      double age = (double)TimeLocal() - GlobalVariableGet(beat);
      if(owner != (ChartID() % 1000000007) && age >= 0 && age < 10)
        {
         why = "another " + NK_PRODUCT + " is already running on this account (on another chart). One instance trades all symbols.";
         return(false);
        }
     }
   GlobalVariableSet(lock, (double)(ChartID() % 1000000007));
   GlobalVariableSet(beat, (double)TimeLocal());
   g_lock_owned = true;
   return(true);
  }

void ReleaseLock(void)
  {
   if(!g_lock_owned)
      return;
   GlobalVariableDel(LockName());
   GlobalVariableDel(BeatName());
   g_lock_owned = false;
  }

//--- the risk inputs, checked: a wrong value names its input (EA-FR-48)
string ReadRiskInputs(void)
  {
   NkRiskDefaults(g_ctx.risk);
   if(!(InpRiskPerTradePct > 0 && InpRiskPerTradePct <= 100))
      return("RiskPerTradePct must be above 0 and at most 100");
   if(!(InpMaxDailyLossPct > 0 && InpMaxDailyLossPct <= 100))
      return("MaxDailyLossPct must be above 0 and at most 100");
   if(!(InpMaxDrawdownPct > 0 && InpMaxDrawdownPct <= 100))
      return("MaxDrawdownPct must be above 0 and at most 100");
   if(InpMaxWeeklyLossPct < 0 || InpMaxWeeklyLossPct > 100)
      return("MaxWeeklyLossPct must be between 0 (off) and 100");
   if(InpMaxOpenTradesTotal < 1)
      return("MaxOpenTradesTotal must be at least 1");
   if(InpMaxOpenTradesPerSymbol < 1)
      return("MaxOpenTradesPerSymbol must be at least 1");
   if(InpMaxTradesPerSymbolPerDay < 1)
      return("MaxTradesPerSymbolPerDay must be at least 1");
   if(!(InpMaxEntryDriftR > 0))
      return("MaxEntryDriftR must be above 0");
   if(InpMinLotMaxRiskPct < 0 || InpMinLotMaxRiskPct > 100)
      return("MinLotMaxRiskPct must be between 0 (off) and 100");
   if(InpMaxOpenRiskPct < 0 || InpMaxOpenRiskPct > 100)
      return("MaxOpenRiskPct must be between 0 (off) and 100");
   if(InpGroupTakeProfitR < 0 || InpGroupStopLossR < 0 || InpGroupLockAtR < 0)
      return("GroupTakeProfitR, GroupStopLossR and GroupLockAtR must be 0 (off) or above");
   if(InpGroupStopLossR >= 1.0)
      return("GroupStopLossR must be below 1: at 1R every position has reached its own stop already");
   if(InpGroupLockAtR > 0 && !(InpGroupLockR < InpGroupLockAtR))
      return("GroupLockR must be below GroupLockAtR: the lock holds less than the result that starts it");
   if(InpGroupLockAtR > 0 && InpGroupTakeProfitR > 0 && !(InpGroupLockAtR < InpGroupTakeProfitR))
      return("GroupLockAtR must be below GroupTakeProfitR");
   if(InpMaxSameCurrencyDirection < 0)
      return("MaxSameCurrencyDirection must not be negative");
   if(InpSpreadBreachSeconds < 1)
      return("SpreadBreachSeconds must be at least 1");
   if(InpNewsMinutesBefore < 0 || InpNewsMinutesAfter < 0)
      return("NewsMinutesBefore and NewsMinutesAfter must not be negative");
   if(InpApprovalTimeoutSeconds < 5)
      return("ApprovalTimeoutSeconds must be at least 5");
   if(InpHighVolAtrRatio < 0)
      return("HighVolAtrRatio must not be negative");
   if(!(InpHighVolMultiplier > 0 && InpHighVolMultiplier <= 1))
      return("HighVolMultiplier must be above 0 and at most 1");
   g_ctx.risk.risk_per_trade_pct = InpRiskPerTradePct;
   g_ctx.risk.max_daily_loss_pct = InpMaxDailyLossPct;
   g_ctx.risk.max_drawdown_pct = InpMaxDrawdownPct;
   g_ctx.risk.max_weekly_loss_pct = InpMaxWeeklyLossPct;
   g_ctx.risk.max_open_total = InpMaxOpenTradesTotal;
   g_ctx.risk.max_open_per_symbol = InpMaxOpenTradesPerSymbol;
   g_ctx.risk.max_trades_per_symbol_per_day = InpMaxTradesPerSymbolPerDay;
   g_ctx.risk.trades_scope = InpTradesPerDayScope;
   g_ctx.risk.trading_day = InpTradingDay;
   g_ctx.risk.max_entry_drift_r = InpMaxEntryDriftR;
   g_ctx.risk.min_lot_max_risk_pct = InpMinLotMaxRiskPct;
   g_ctx.risk.max_open_risk_pct = InpMaxOpenRiskPct;
   g_ctx.risk.entry_within_loss_limits = InpEntryWithinLossLimits;   // PRD 16 B46
   //--- B40: never an input. B39 / EA-FR-56: the group exits
   g_ctx.risk.no_add_to_losing_group = true;
   g_ctx.risk.group_exits = InpGroupExits;
   g_ctx.risk.group_take_profit_r = InpGroupTakeProfitR;
   g_ctx.risk.group_stop_loss_r = InpGroupStopLossR;
   g_ctx.risk.group_lock_at_r = InpGroupLockAtR;
   g_ctx.risk.group_lock_r = InpGroupLockR;
   g_ctx.risk.max_same_currency_direction = InpMaxSameCurrencyDirection;
   g_ctx.risk.spread_breach_seconds = InpSpreadBreachSeconds;
   g_ctx.risk.weekend_rule = InpWeekendRule;
   g_ctx.risk.crypto_block_over_rollover = InpCryptoNoRolloverHold;
   string roll = InpRolloverUtc;
   StringTrimLeft(roll);
   StringTrimRight(roll);
   StringToLower(roll);
   if(roll == "auto")
      g_ctx.risk.rollover_utc_min = g_ctx.clock.RolloverUtcMinutes(g_ctx.clock.NowUtc());   // refreshed each loop
   else
     {
      g_ctx.risk.rollover_utc_min = NkParseHHMM(roll);
      if(g_ctx.risk.rollover_utc_min < 0)
         return("RolloverUtc must be HH:MM or auto");
     }
   g_ctx.risk.news_enabled = InpNewsBlackout;
   g_ctx.risk.news_minutes_before = InpNewsMinutesBefore;
   g_ctx.risk.news_minutes_after = InpNewsMinutesAfter;
   g_ctx.risk.high_vol_atr_ratio = InpHighVolAtrRatio;
   g_ctx.risk.high_vol_multiplier = InpHighVolMultiplier;
   g_ctx.risk.approval_timeout_seconds = InpApprovalTimeoutSeconds;
   if(!NkParseDrawdownSteps(InpAdaptiveDrawdownSteps, g_ctx.risk))
      return("AdaptiveDrawdownSteps must look like 5:0.5,10:0.25 (drawdown %:multiplier, multiplier at most 1)");
   //--- PRD 16 B51: a symbol's own risk %; read strictly, and held against the limits it must fit in
   string by_symbol = NkParseRiskBySymbol(InpRiskPerTradeBySymbol, g_ctx.risk);
   if(StringLen(by_symbol) == 0)
      by_symbol = NkRiskBySymbolProblem(g_ctx.risk);
   if(StringLen(by_symbol) > 0)
      return("RiskPerTradeBySymbol: " + by_symbol);
   string since = InpDrawdownPeakSince;
   StringTrimLeft(since);
   StringTrimRight(since);
   if(StringLen(since) > 0)
     {
      StringReplace(since, "-", ".");
      datetime t = StringToTime(since);
      if(t <= 0)
         return("DrawdownPeakSince must be a date like 2026.11.17");
      g_ctx.risk.drawdown_peak_since = t;
     }
   //--- PRD 16 B54 (4): for the panel only; no decision reads it
   g_ctx.forward_since = 0;
   string forward = InpForwardTestSince;
   StringTrimLeft(forward);
   StringTrimRight(forward);
   if(StringLen(forward) > 0)
     {
      StringReplace(forward, "-", ".");
      datetime t = StringToTime(forward);
      if(t <= 0)
         return("ForwardTestSince must be a date like 2026.12.10");
      g_ctx.forward_since = t;
     }
   return("");
  }

//--- engines and their symbols from the inputs; a symbol that cannot be found refuses the start (EA-FR-5)
string BuildPairs(void)
  {
   CNkEngine *engines[];
   string symbol_lists[];
   int n = NkBuildEngines(true, engines, symbol_lists);
   string problem = "";
   for(int i = 0; i < n; i++)
     {
      int index = g_ctx.AddEngine(engines[i]);      // the context owns the object from here
      if(StringLen(problem) > 0)
         continue;
      problem = engines[i].Validate();
      if(StringLen(problem) == 0)
         problem = NkManagementProblem(engines[i].mgmt, engines[i].label);
      if(StringLen(problem) > 0)
         continue;
      for(int k = 0; k < index; k++)
         if(g_ctx.engines[k].magic == engines[i].magic)
            problem = engines[i].label + ": its Magic is the same as " + g_ctx.engines[k].label + "'s; each engine needs its own";
      string bases[];
      int m = NkSplitSymbols(symbol_lists[i], bases);
      if(m == 0 && StringLen(problem) == 0)
         problem = engines[i].label + ": Symbols is empty";
      for(int s = 0; s < m && StringLen(problem) == 0; s++)
        {
         //--- crypto: BTCUSD only (PRD section 16 B28)
         problem = NkCryptoRefused(bases[s]);
         if(StringLen(problem) > 0)
           {
            problem = engines[i].label + ": " + problem + "; remove it from Symbols";
            break;
           }
         string name = NkResolveSymbol(bases[s], InpSymbolMap);
         NkSpec spec;
         if(StringLen(name) == 0 || !NkReadSpec(name, bases[s], spec))
           {
            problem = "symbol " + bases[s] + " (" + engines[i].label + ") was not found at this broker. Set SymbolMap, "
                      "for example " + bases[s] + "=" + bases[s] + "m";
            break;
           }
         //--- B38: SymbolMap names a symbol this broker does not have, and the search found the broker's own
         string mapped = NkMappedName(InpSymbolMap, bases[s]);
         if(StringLen(mapped) > 0 && mapped != name && StringFind(g_symbol_note, bases[s] + " ") < 0)
           {
            Print(NK_PRODUCT, ": SymbolMap says ", bases[s], "=", mapped, ", which this broker does not have; using ",
                  name, ". Correct SymbolMap to remove this message");
            g_symbol_note += (StringLen(g_symbol_note) > 0 ? ", " : "") + bases[s] + " -> " + name;
           }
         spec.max_spread_points = NkMappedNumber(InpMaxSpreadPoints, bases[s]);
         spec.deviation_points = NkDefaultDeviation(spec.max_spread_points);
         if(g_ctx.pair_count >= NK_MAX_PAIRS)
           {
            problem = StringFormat("too many engine-symbol pairs (the limit is %d): shorten a Symbols list", NK_MAX_PAIRS);
            break;
           }
         //--- the engine this pair runs: the slot's inputs, or the pair's own built-in settings
         bool builtin = false;
         CNkEngine *impl = NkMakePairEngine(engines[i].code, bases[s], builtin);
         if(impl == NULL)
           {
            problem = engines[i].label + ": cannot be built for " + bases[s];
            break;
           }
         problem = impl.Validate();
         if(StringLen(problem) > 0)
            problem += " (" + bases[s] + (builtin ? ", built-in settings)" : ")");
         g_ctx.AddPair(index, bases[s], spec, impl, builtin);   // owned by the context even when refused
        }
     }
   return(problem);
  }

//--- PRD 16 B51: a symbol named in RiskPerTradeBySymbol must be one a switched-on engine trades (a mistyped
//    name would otherwise leave that symbol at RiskPerTradePct without a word); and the risk settings are told
//    which symbols are traded, for B50's "no trade fits"
string RiskTradedSymbols(void)
  {
   string bases[];
   ArrayResize(bases, g_ctx.pair_count);
   string traded = "";
   for(int i = 0; i < g_ctx.pair_count; i++)
     {
      bases[i] = g_ctx.pairs[i].base;
      if(StringFind(", " + traded + ", ", ", " + bases[i] + ", ") < 0)
         traded += (StringLen(traded) > 0 ? ", " : "") + bases[i];
     }
   string unknown = NkRiskSymbolUnknown(g_ctx.risk, bases, g_ctx.pair_count);
   if(StringLen(unknown) == 0)
     {
      NkRiskTradedSymbols(g_ctx.risk, bases, g_ctx.pair_count);
      return("");
     }
   return("RiskPerTradeBySymbol: " + unknown + " is not a symbol of a switched-on engine ("
          + (StringLen(traded) > 0 ? "they trade " + traded : "none is switched on")
          + "). Use the names of the Symbols lists, for example EURUSD=1");
  }

//--- "EURUSD 2%, XAUUSD 0.25%": the symbols with a risk of their own, for the log
string RiskBySymbolText(void)
  {
   string text = "";
   for(int i = 0; i < g_ctx.risk.risk_symbols; i++)
      text += (i > 0 ? ", " : "") + g_ctx.risk.risk_symbol[i] + " " + NkNum(g_ctx.risk.risk_symbol_pct[i]) + "%";
   return(text);
  }

//--- the panel (not in non-visual tester runs, EA-NFR-4). Without it the customer cannot change the mode, so a
//    build that fails is tried again every 5 seconds from the timer; the Experts log says so once
void EnsurePanel(void)
  {
   if(!InpShowPanel || g_panel.IsCreated() || (g_ctx.tester && !g_ctx.visual))
      return;
   uint ticks = GetTickCount();
   if(g_panel_tries > 0 && ticks - g_panel_try_at < 5000)
      return;
   g_panel_try_at = ticks;
   if(g_panel.Build(GetPointer(g_ctx), GetPointer(g_trader), InpPanelX, InpPanelY, InpPanelScalePct))
     {
      g_panel.Run();
      if(g_panel_tries > 0)
         Print(NK_PRODUCT, ": the panel was created on try ", g_panel_tries + 1);
      g_panel_tries = 0;
      return;
     }
   if(g_panel_tries == 0)
      Print(NK_PRODUCT, ": the panel could not be created; the EA runs and tries again every 5 seconds");
   g_panel_tries++;
  }

//--- warnings the panel shows: no spread cap, news unavailable, nothing enabled
void RefreshWarnings(void)
  {
   string w = "";
   if(g_ctx.pair_count == 0)
      w = "No engine is enabled: open the EA's inputs and enable one (all are experimental).";
   for(int i = 0; i < g_ctx.pair_count; i++)
      if(!(g_ctx.pairs[i].spec.max_spread_points > 0) && StringFind(w, g_ctx.pairs[i].base + " has no spread cap") < 0)
         w += (StringLen(w) > 0 ? " | " : "") + g_ctx.pairs[i].base + " has no spread cap (MaxSpreadPoints): no entries";
   if(g_ctx.risk.news_enabled && StringLen(g_ctx.news.Warning()) > 0)
      w += (StringLen(w) > 0 ? " | " : "") + g_ctx.news.Warning();
   int orphans = g_ctx.OrphanTrades();
   if(orphans > 0)
      w += (StringLen(w) > 0 ? " | " : "") + IntegerToString(orphans) + " open trade(s) of an engine that is not enabled "
           "now: SL, TP and time exit stay, no stop management";
   if(StringLen(g_start_note) > 0)
      w += (StringLen(w) > 0 ? " | " : "") + g_start_note;
   if(StringLen(g_symbol_note) > 0)
      w += (StringLen(w) > 0 ? " | " : "") + "SymbolMap names symbols this broker does not have; using " + g_symbol_note;
   g_ctx.warnings = w;
  }

void LoadNews(const bool force)
  {
   if(!g_ctx.risk.news_enabled)
      return;
   if(g_ctx.tester)
     {
      if(force)
        {
         if(!g_ctx.news.LoadCsv(NK_DIR + "news.csv"))
            Print(NK_PRODUCT, ": ", g_ctx.news.Warning(), " (EA-FR-33: the report of this run is without the news blackout)");
        }
      return;
     }
   if(!force && !g_ctx.news.Due(g_ctx.clock.NowUtc()))
      return;
   string currencies[];
   int n = 0;
   for(int i = 0; i < g_ctx.pair_count; i++)
     {
      string legs[2];
      NkCurrencies(g_ctx.pairs[i].base, legs[0], legs[1]);
      for(int k = 0; k < 2; k++)
        {
         if(StringLen(legs[k]) != 3)
            continue;
         bool seen = false;
         for(int j = 0; j < n; j++)
            if(currencies[j] == legs[k])
               seen = true;
         if(seen)
            continue;
         ArrayResize(currencies, n + 1);
         currencies[n++] = legs[k];
        }
     }
   if(n == 0)
      return;
   if(!g_ctx.news.LoadCalendar(currencies, g_ctx.clock))
      g_ctx.notify.Log(g_ctx.news.Warning());
  }

void CheckLicence(const bool force)
  {
   datetime now = g_ctx.clock.NowUtc();
   if(!force && !g_licence.Due(now))
      return;
   string note_before = g_ctx.licence_note;
   bool changed = g_licence.Check(now);
   g_ctx.licensed = g_licence.Licensed();
   g_ctx.licence_note = g_licence.Note();
   g_ctx.licence_detail = "key " + g_licence.KeyShown() + "; server " + g_licence.Url() + "; last answer: "
                          + g_licence.Status() + " at " + TimeToString(g_licence.LastCheck(), TIME_DATE | TIME_SECONDS)
                          + " UTC; next check " + TimeToString(g_licence.NextCheck(), TIME_DATE | TIME_SECONDS) + " UTC";
   //--- every new answer is in the Experts log, also when it is another reason for the same "not licensed"
   if(changed || force || g_ctx.licence_note != note_before)
     {
      //--- when the server will be asked again by itself; a missing key is not asked about at all
      long wait = (long)g_licence.NextCheck() - (long)now;
      bool soon = (!g_ctx.licensed && wait > 0 && wait <= 3600);
      g_ctx.notify.Log("licence: " + g_ctx.licence_note + (soon ? StringFormat(" (asked again in %d s)", (int)wait) : ""));
     }
   //--- EA-FR-53 / EA-FR-54: without a valid licence no new real entries; open trades are still managed.
   //    B38: this is not the customer's choice of mode, which is kept for RestoreChosenMode()
   if(!g_ctx.licensed && NkLicenceMode(g_ctx.mode, g_ctx.chosen_mode, false) != g_ctx.mode)
      g_trader.SetMode(NK_MODE_WATCH, "no valid licence (" + g_ctx.licence_note + ")", false, true);
   string warning = g_licence.ExpiryWarning(now);
   if(StringLen(warning) > 0)
      g_ctx.notify.Send(warning);
  }

//--- B38: the licence put the EA in Watch and is valid again: back to the mode the customer chose. Only that
//    case leaves `mode` at Watch while `chosen_mode` is Approve or Auto. Nothing else is undone here: a loss
//    limit or a refused account check keeps the EA where EA-FR-8 put it
void RestoreChosenMode(void)
  {
   if(!g_ctx.licensed)
      return;
   ENUM_NK_MODE back = NkLicenceMode(g_ctx.mode, g_ctx.chosen_mode, true);
   if(back == g_ctx.mode)
      return;
   //--- not while a loss limit or the terminal's own switches stand in the way: looked at again next second
   if(StringLen(g_trader.ModeRefused(back)) > 0)
      return;
   g_trader.SetMode(back, "the licence is valid again", false, true);
  }

//--- B38: the Experts log says why no trade is being taken, and what to do, whenever the answer changes
void LogWhyNoTrades(void)
  {
   string todo;
   string why = g_trader.WhyNoTrades(todo);
   string text = (StringLen(why) > 0) ? "not trading: " + why + ". What to do: " + todo
                 : StringFormat("ready to trade: mode %s, waiting for a signal on %d engine-symbol pair(s)",
                                NkModeName(g_ctx.mode), g_ctx.pair_count);
   if(text == g_why_logged)
      return;
   g_why_logged = text;
   g_ctx.notify.Log(text);
  }

void SaveStateIfNeeded(const datetime now, const bool force)
  {
   if(g_ctx.optimization)
      return;
   //--- a tester run needs the file only for the simulated restart, which writes it itself: writing it every
   //    simulated minute made a long test many times slower
   if(g_ctx.tester)
      return;
   if(!force && !g_ctx.dirty && now - g_saved_at < 60)
      return;
   //--- EA-FR-42: on every change and at least every 60 seconds
   if(NkSaveState(g_ctx))
      g_saved_at = now;
  }

//+------------------------------------------------------------------+
//| Everything a start needs. It runs once the terminal is connected |
//| to the trade server: before that the account's type, its login   |
//| and its positions are not to be trusted.                         |
//+------------------------------------------------------------------+
int Start(void)
  {
   //--- where it runs
   g_ctx.login = AccountInfoInteger(ACCOUNT_LOGIN);
   g_ctx.server = AccountInfoString(ACCOUNT_SERVER);
   g_ctx.currency = AccountInfoString(ACCOUNT_CURRENCY);
   g_ctx.demo = (AccountInfoInteger(ACCOUNT_TRADE_MODE) != ACCOUNT_TRADE_MODE_REAL);
   g_ctx.resume_mode = InpResumeModeAfterRestart;
   g_ctx.report_days = InpReportDays;
   //--- EA-FR-5: hedging accounts only
   if((ENUM_ACCOUNT_MARGIN_MODE)AccountInfoInteger(ACCOUNT_MARGIN_MODE) != ACCOUNT_MARGIN_MODE_RETAIL_HEDGING)
      return(Refuse("this is a netting account. The EA needs a hedging account (several positions per symbol)."));
   //--- time (EA-FR-1)
   if(g_ctx.tester)
      g_ctx.clock.SetFixed(InpTesterServerUtcOffsetHours, InpTesterServerDst);
   else
      g_ctx.clock.SetLive();
   //--- inputs (EA-FR-48)
   string problem = ReadRiskInputs();
   if(StringLen(problem) > 0)
      return(Refuse("input " + problem));
   g_symbol_note = "";
   problem = BuildPairs();
   if(StringLen(problem) > 0)
      return(Refuse(problem));
   problem = RiskTradedSymbols();
   if(StringLen(problem) > 0)
      return(Refuse("input " + problem));
   //--- EA-FR-43
   string why;
   if(!TakeLock(why))
      return(Refuse(why));
   //--- helpers
   g_ctx.journal.Init(g_ctx.login, g_ctx.tester, !g_ctx.optimization && (!g_ctx.tester || InpTesterJournal));
   g_ctx.notify.Init(InpPushNotifications, InpTerminalAlerts, g_ctx.tester);
   g_orders.Init(GetPointer(g_ctx.journal), GetPointer(g_ctx.clock));
   g_trader.Init(GetPointer(g_ctx), GetPointer(g_orders));
   datetime now = g_ctx.clock.NowUtc();
   //--- state (EA-FR-7, EA-FR-40)
   g_start_note = "";
   if(g_ctx.tester)
     {
      FileDelete(NkStateName(g_ctx));
      g_ctx.journal.Reset();
      g_ctx.mode = InpTesterMode;
      g_ctx.chosen_mode = InpTesterMode;
     }
   else
     {
      string note;
      int loaded = NkLoadState(g_ctx, note);
      Print(NK_PRODUCT, ": ", note);
      if(loaded == NK_STATE_UNUSABLE)
        {
         //--- a saved state that cannot be used is kept aside, never overwritten: it holds the ledger the
         //    loss limits are counted from
         string aside = NkSetStateAside(g_ctx, now);
         g_start_note = "saved state not used (" + note + "): started clean in Off"
                        + (StringLen(aside) > 0 ? "; the old file is kept as MQL5\\Files\\" + aside : "");
         Print(NK_PRODUCT, ": ", g_start_note);
        }
      //--- a change of inputs or of the chart's timeframe is not a restart: the mode stays as it was
      bool same_session = (g_last_deinit == REASON_PARAMETERS || g_last_deinit == REASON_CHARTCHANGE
                           || g_last_deinit == REASON_RECOMPILE);
      if(loaded != NK_STATE_LOADED)
        {
         g_ctx.mode = NK_MODE_OFF;                    // first attach starts in Off (principle 7)
         g_ctx.chosen_mode = NK_MODE_OFF;
         g_ctx.off_reason = "";
        }
      else
         if(!g_ctx.resume_mode && !same_session && g_ctx.mode != NK_MODE_OFF)
           {
            g_ctx.mode = NK_MODE_OFF;
            g_ctx.off_reason = "started in Off (ResumeModeAfterRestart is off)";
           }
     }
   //--- licence (EA-FR-51..54)
   g_licence.Init(InpLicenceServerUrl, InpLicenceKey, g_ctx.login, g_ctx.server, g_ctx.demo, g_ctx.tester);
   CheckLicence(true);
   if(!g_ctx.tester)
      RestoreChosenMode();
   //--- an account or terminal that does not allow trading cannot be in Approve or Auto (EA-FR-5, EA-FR-8)
   if(!g_ctx.tester && (g_ctx.mode == NK_MODE_APPROVE || g_ctx.mode == NK_MODE_AUTO))
     {
      string refused = Entry::TradingRefused();
      if(StringLen(refused) > 0)
         g_trader.SetMode(NK_MODE_OFF, refused, false);
     }
   //--- news (EA-FR-23, EA-FR-33)
   LoadNews(true);
   //--- rebuild the view of the open trades from the terminal (EA-FR-40, EA-FR-41)
   g_trader.Reconcile(now);
   g_trader.CheckLimits(now);
   RefreshWarnings();
   g_panel_tries = 0;
   EnsurePanel();
   if(!EventSetTimer(1))
      return(Refuse("the 1-second timer could not be started"));
   g_ready = true;
   g_saved_at = 0;
   g_dev_restart_at = now;
   g_dev_restarts = 0;
   g_dev_mismatches = 0;
   Print(NK_PRODUCT, " ", NK_VERSION, " started: mode ", NkModeName(g_ctx.mode), ", ", g_ctx.pair_count,
         " engine-symbol pair(s), account ", g_ctx.login, (g_ctx.demo ? " (demo)" : " (real)"),
         ", server time is ", OffsetText(g_ctx.clock.OffsetNow()),
         (g_ctx.clock.Confirmed() ? "" : " (the terminal's estimate, until a quote confirms it)"),
         ", leverage 1:", AccountInfoInteger(ACCOUNT_LEVERAGE));
   g_offset_said = INT_MAX;
   g_terminal_said = INT_MAX;
   if(g_ctx.risk.risk_symbols > 0)   // PRD 16 B51: the panel has no line for it, so the log says it at every start
      Print(NK_PRODUCT, ": risk per trade: ", RiskBySymbolText(), "; every other symbol ",
            NkNum(g_ctx.risk.risk_per_trade_pct), "%");
   g_why_logged = "";
   if(!g_ctx.tester)
      LogWhyNoTrades();
   SaveStateIfNeeded(now, true);
   return(INIT_SUCCEEDED);
  }

bool Connected(void)
  {
   return(g_ctx.tester || (TerminalInfoInteger(TERMINAL_CONNECTED) && AccountInfoInteger(ACCOUNT_LOGIN) > 0));
  }

//+------------------------------------------------------------------+
int OnInit()
  {
   g_ready = false;
   g_waiting = false;
   g_refused = false;
   Comment("");
   g_ctx.Reset();        // globals survive a change of inputs or timeframe: every start begins empty
   g_ctx.tester = (bool)MQLInfoInteger(MQL_TESTER);
   g_ctx.optimization = (bool)MQLInfoInteger(MQL_OPTIMIZATION);
   g_ctx.visual = (bool)MQLInfoInteger(MQL_VISUAL_MODE);
   if(Connected())
      return(Start());
   //--- MetaTrader starts its EAs before it has reached the trade server (a restart, a VPS reboot): wait
   g_waiting = true;
   Comment(NK_PRODUCT + ": waiting for the connection to the trade server");
   Print(NK_PRODUCT, ": not connected to the trade server yet; the EA starts when the terminal is connected");
   if(!EventSetTimer(1))
      return(Refuse("the 1-second timer could not be started"));
   return(INIT_SUCCEEDED);
  }

//+------------------------------------------------------------------+
void OnDeinit(const int reason)
  {
   EventKillTimer();
   if(g_ready)
     {
      //--- removed from the chart (not a terminal restart): the next attach starts in Off, as a first one
      //    does (principle 7); Auto is never resumed without its second click (EA-FR-9)
      if(reason == REASON_REMOVE || reason == REASON_CHARTCLOSE || reason == REASON_TEMPLATE || reason == REASON_PROGRAM)
        {
         g_ctx.mode = NK_MODE_OFF;
         g_ctx.chosen_mode = NK_MODE_OFF;
         g_ctx.off_reason = "";
         g_ctx.dirty = true;
        }
      SaveStateIfNeeded(g_ctx.clock.NowUtc(), true);
      g_ctx.journal.Close();
      if(g_ctx.tester && InpDevRestartMinutes > 0)
         Print(NK_PRODUCT, ": simulated restarts: ", g_dev_restarts, ", mismatches: ", g_dev_mismatches);
     }
   g_panel.Teardown(reason);
   //--- open positions keep their broker-side SL and TP (principle 1)
   ReleaseLock();
   if(!g_refused)
      Comment("");                      // a refusal on start stays on the chart (EA-FR-5)
   g_last_deinit = reason;
   g_ready = false;
   g_waiting = false;
  }

//+------------------------------------------------------------------+
//| The main loop, once a second (PRD 6.2)                           |
//+------------------------------------------------------------------+
void OnTimer()
  {
   if(g_waiting)
     {
      if(!Connected())
         return;
      g_waiting = false;
      Comment("");
      if(Start() != INIT_SUCCEEDED)
         ExpertRemove();                // the reason is on the chart and in the Experts log
      return;
     }
   if(!g_ready)
      return;
   g_ctx.clock.Refresh();
   SayServerClock();
   datetime now = g_ctx.clock.NowUtc();
   //--- Strategy Tester: the tester fires the timer every simulated second, ticks or not. Nothing can change
   //    between quotes, so the loop runs on a new tick of the chart's symbol, and at least every 10 simulated
   //    seconds for the other symbols (PRD section 16 B31). Live, it runs every second.
   if(g_ctx.tester)
     {
      if(!g_tick_seen && now - g_last_loop < 10)
         return;
      g_tick_seen = false;
      g_last_loop = now;
     }
   if(InpRolloverUtc == "auto" || InpRolloverUtc == "AUTO" || InpRolloverUtc == "Auto")
      g_ctx.risk.rollover_utc_min = g_ctx.clock.RolloverUtcMinutes(now);
   if(g_lock_owned)
     {
      //--- EA-FR-43: if another instance has taken this account over, this one stops opening trades
      if(GlobalVariableCheck(LockName()) && (long)GlobalVariableGet(LockName()) != (ChartID() % 1000000007))
        {
         g_lock_owned = false;
         g_trader.SetMode(NK_MODE_OFF, "another " + NK_PRODUCT + " instance took over this account", false);
        }
      else
         GlobalVariableSet(BeatName(), (double)TimeLocal());
     }
   EnsurePanel();
   if(!Connected())
     {
      //--- without the trade server the terminal's positions, quotes and bars are not to be trusted: nothing is
      //    decided, nothing is written off. Positions keep their broker-side SL and TP.
      if(g_panel.IsCreated())
        {
         RefreshWarnings();
         g_ctx.warnings = "NOT CONNECTED to the trade server: the EA is waiting"
                          + (StringLen(g_ctx.warnings) > 0 ? " | " + g_ctx.warnings : "");
         g_panel.Refresh();
        }
      return;
     }
   //--- 1. the EA's open positions against the terminal's
   g_trader.Reconcile(now);
   //--- 2. loss limits; a breach switches the mode to Off
   g_trader.CheckLimits(now);
   if(!g_ctx.tester)
     {
      CheckLicence(false);
      RestoreChosenMode();
      if(g_ctx.mode == NK_MODE_APPROVE || g_ctx.mode == NK_MODE_AUTO)
        {
         string refused = Entry::TradingRefused();
         if(StringLen(refused) > 0)
            g_trader.SetMode(NK_MODE_OFF, refused, false);
        }
      LoadNews(false);
      LogWhyNoTrades();
     }
   //--- 3. spread watch
   g_trader.SpreadWatch(now);
   //--- 4. engines: a bar closes on a minute boundary, so the first seconds of each minute are enough
   bool retry = false;
   for(int i = 0; i < g_ctx.pair_count; i++)
      if(g_ctx.pairs[i].retry || g_ctx.pairs[i].last_bar == 0)
         retry = true;
   datetime minute = now - (now % 60);
   //--- B56: no bar is read before a quote has confirmed the server's offset (a bar closes only with a quote, so on
   //    an open market that is a second)
   if(g_ctx.clock.Confirmed() && (retry || minute != g_minute_seen || (now % 60) < 5))
     {
      g_minute_seen = minute;
      g_trader.RunEngines(now);
     }
   //--- 5. open trades: time exits and partial take-profits every second, stop management per closed M1 bar
   g_trader.ManageLive(now);
   //--- 6. paper trades
   g_trader.UpdatePaper(now);
   //--- 6b. groups: total take-profit, total stop-loss and the lock (EA-FR-56)
   g_trader.ManageGroups(now);
   //--- 7. approvals, panel, state
   g_trader.ExpireApprovals(now);
   if(g_panel.IsCreated())
     {
      RefreshWarnings();
      g_panel.Refresh();
     }
   //--- a simulated restart in the tester: what is in memory is dropped and rebuilt from the file and the
   //    terminal (Phase 4 acceptance: "restart mid-run recovers")
   if(g_ctx.tester && InpDevRestartMinutes > 0 && now - g_dev_restart_at >= InpDevRestartMinutes * 60)
     {
      g_dev_restart_at = now;
      int open_before = g_ctx.trade_count, closed_before = g_ctx.ledger_count;
      NkSaveState(g_ctx);
      g_ctx.trade_count = 0;
      ArrayResize(g_ctx.trades, 0);
      g_ctx.ledger_count = 0;
      ArrayResize(g_ctx.ledger, 0);
      string note;
      bool ok = (NkLoadState(g_ctx, note) == NK_STATE_LOADED);
      g_trader.Reconcile(now);
      g_dev_restarts++;
      if(!ok || g_ctx.trade_count != open_before || g_ctx.ledger_count != closed_before)
        {
         g_dev_mismatches++;
         Print(NK_PRODUCT, ": SIMULATED RESTART MISMATCH: ", note, " open ", open_before, " -> ", g_ctx.trade_count,
               ", closed ", closed_before, " -> ", g_ctx.ledger_count);
        }
     }
   SaveStateIfNeeded(now, false);
  }

//+------------------------------------------------------------------+
void OnTick()
  {
//--- nothing heavy: the timer does the work, so a quiet chart does not stall the other symbols (PRD 6.1)
   g_tick_seen = true;
  }

//+------------------------------------------------------------------+
//| Fills and closes of the EA's own positions                       |
//+------------------------------------------------------------------+
void OnTradeTransaction(const MqlTradeTransaction &trans, const MqlTradeRequest &request,
                        const MqlTradeResult &result)
  {
   if(!g_ready || trans.type != TRADE_TRANSACTION_DEAL_ADD)
      return;
   datetime now = g_ctx.clock.NowUtc();
   g_trader.Reconcile(now);          // journals a closed trade, adopts a position of ours it did not know
   g_trader.CheckLimits(now);
   SaveStateIfNeeded(now, false);
  }

//+------------------------------------------------------------------+
void OnChartEvent(const int id, const long &lparam, const double &dparam, const string &sparam)
  {
   g_panel.OnChart(id, lparam, dparam, sparam);
  }

//+------------------------------------------------------------------+
//| Strategy Tester: the run's result in R, and the journals flushed |
//+------------------------------------------------------------------+
double OnTester()
  {
   double total_r = 0.0;
   for(int i = 0; i < g_ctx.ledger_count; i++)
      total_r += g_ctx.ledger[i].r;
   g_ctx.journal.Flush();
   return(NormalizeDouble(total_r, 2));
  }
//+------------------------------------------------------------------+
