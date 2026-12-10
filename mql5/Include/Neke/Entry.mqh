//+------------------------------------------------------------------+
//| Entry.mqh: the ONE entry decision (PRD 7.3, EA-FR-15, principle  |
//| 3). Every signal, from every engine and in every mode, passes    |
//| through Entry::Decide. There is no second copy of this decision. |
//| Reference: bot/engine.py Engine._entry.                          |
//+------------------------------------------------------------------+
#ifndef NEKE_ENTRY_MQH
#define NEKE_ENTRY_MQH

#include "Context.mqh"

class Entry
  {
public:
   static void       Refuse(NkEntry &e, const string stage, const string reason, const bool force_off = false)
     {
      e.ok = false;
      e.force_off = force_off;
      e.stage = stage;
      e.reason = reason;
      e.volume = 0.0;
     }

   //--- may the terminal and the account send orders for an EA at all: NK_TRADING_OK, or the first cause that
   //    says no (NK_TRADING_*, PanelView.mqh). The panel shows the fix for that cause (PRD 16 B46)
   static int        TradingBlock(void)
     {
      if(!TerminalInfoInteger(TERMINAL_TRADE_ALLOWED))
         return(NK_TRADING_TERMINAL);
      if(!MQLInfoInteger(MQL_TRADE_ALLOWED))
         return(NK_TRADING_EA_BOX);
      if(!AccountInfoInteger(ACCOUNT_TRADE_ALLOWED))
         return(NK_TRADING_ACCOUNT);
      if(!AccountInfoInteger(ACCOUNT_TRADE_EXPERT))
         return(NK_TRADING_BROKER);
      return(NK_TRADING_OK);
     }

   //--- the same in words; "" when they may
   static string     TradingRefused(void)
     {
      return(NkTradingCause(TradingBlock()));
     }

   //--- In this order, stopping at the first refusal:
   //     1. the engine-symbol switch is on and the mode allows entries;
   //     2. the symbol is tradable now (trade mode full, session open);
   //     3. the spread watch has not paused the symbol;
   //     4. drift: the price of now against the signal; the entry becomes the current price, SL and TP stay;
   //     5. the risk check;
   //     6. size > 0.
   //    In Watch the result opens a paper trade: the open-trade caps and today's count then read the paper
   //    trades. `e.live` is the signal to act on.
   static void       Decide(CNkContext &ctx, const NkSignal &signal, NkEntry &e)
     {
      e.ok = false;
      e.force_off = false;
      e.reason = "";
      e.stage = "";
      e.volume = 0.0;
      e.risk_pct = 0.0;
      e.risk_amount = 0.0;
      e.set_pct = 0.0;
      e.size_pct = 0.0;
      e.live = signal;
      e.tick.bid = 0.0;
      e.tick.ask = 0.0;
      e.tick.time = 0;
      //--- 1. switch and mode
      if(signal.pair < 0 || signal.pair >= ctx.pair_count)
        {
         Refuse(e, "switch", "unknown engine-symbol pair");
         return;
        }
      //--- the last stop before any order: crypto other than BTCUSD is never traded (PRD section 16 B28)
      string crypto = NkCryptoRefused(signal.base);
      if(StringLen(crypto) > 0)
        {
         Refuse(e, "switch", crypto);
         return;
        }
      if(!ctx.pairs[signal.pair].switch_on)
        {
         Refuse(e, "switch", ctx.EngineLabel(signal.engine) + " " + signal.base + " is switched off");
         return;
        }
      if(ctx.mode == NK_MODE_OFF)
        {
         Refuse(e, "switch", "mode is Off");
         return;
        }
      bool paper = (ctx.mode == NK_MODE_WATCH);
      if(!paper)
        {
         if(!ctx.licensed)
           {
            Refuse(e, "switch", "no valid licence: Watch mode only (" + ctx.licence_note + ")");
            return;
           }
         if(!ctx.tester)
           {
            string refused = TradingRefused();
            if(StringLen(refused) > 0)
              {
               Refuse(e, "switch", refused, true);
               return;
              }
           }
        }
      NkSpec spec = ctx.pairs[signal.pair].spec;
      datetime now = ctx.clock.NowUtc();
      //--- 2. tradable now
      string why;
      if(!NkTradableNow(spec.name, ctx.clock.NowServer(), why))
        {
         Refuse(e, "market", why);
         return;
        }
      //--- 3. spread watch
      if(ctx.SymbolPaused(signal.base))
        {
         Refuse(e, "spread", signal.base + " entries paused: spread above its cap");
         return;
        }
      //--- 4. drift
      NkTick tick;
      if(!NkGetTick(spec.name, ctx.clock, tick))
        {
         Refuse(e, "market", "no quote for " + spec.name);
         return;
        }
      e.tick = tick;
      double moved_points = 0.0;
      string drift = NkEntryDrift(signal, spec, tick, ctx.risk, moved_points);
      if(StringLen(drift) > 0)
        {
         Refuse(e, "drift", drift);
         return;
        }
      e.live.entry = NkRound((signal.side == NK_BUY) ? tick.ask : tick.bid, spec.digits);
      string bad;
      if(!NkLevelsValid(e.live.side, e.live.entry, e.live.sl, e.live.tp, bad))
        {
         Refuse(e, "drift", "price crossed the stop or target since the signal (" + bad + ")");
         return;
        }
      //--- 5. the risk check
      NkAccountState state;
      ctx.AccountStateFor(e.live, paper, now, state);
      double loss_per_lot = NkLossPerLot(spec.name, e.live.side, e.live.entry, e.live.sl);
      NkRiskDecision risk;
      NkRiskConfig limits = ctx.risk;
      int own_count = ctx.OwnDailyCount(signal.engine);
      if(own_count > 0)
         limits.max_trades_per_symbol_per_day = own_count;   // an engine with its own count (PRD 16 B34)
      NkCheckEntry(e.live, spec, tick, limits, state, now, GetPointer(ctx.news), loss_per_lot, risk);
      if(risk.verdict != NK_ALLOW)
        {
         //--- a loss limit switches real trading off; paper trading has nothing to protect
         Refuse(e, "risk", risk.reason, (risk.verdict == NK_FORCE_OFF && !paper));
         e.risk_pct = risk.risk_pct;
         e.set_pct = risk.set_pct;         // B54: for the panel's warning, also when the size was refused
         e.size_pct = risk.size_pct;
         return;
        }
      //--- 6. size
      if(!(risk.volume > 0))
        {
         Refuse(e, "size", "zero size");
         return;
        }
      e.ok = true;
      e.stage = "risk";
      e.reason = risk.reason;
      e.volume = risk.volume;
      e.risk_pct = risk.risk_pct;
      e.risk_amount = risk.risk_amount;
      e.set_pct = risk.set_pct;
      e.size_pct = risk.size_pct;
     }
  };

#endif // NEKE_ENTRY_MQH
