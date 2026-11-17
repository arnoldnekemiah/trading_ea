//+------------------------------------------------------------------+
//| Orders.mqh: order check and send, filling modes, retries, modify |
//| and close (PRD 7.5, EA-FR-37 and EA-FR-28..31).                  |
//| Reference, rule for rule: bot/orders.py (OrderManager).          |
//|  - a market order always carries SL and TP in the same request;  |
//|  - the filling mode comes from what the symbol allows (FOK, then |
//|    IOC, then Return) and falls back on "invalid fill";           |
//|  - OrderCheck runs before OrderSend;                             |
//|  - requotes, price changes and off quotes are retried, up to 3   |
//|    attempts, each at the fresh price and never beyond the drift  |
//|    cap;                                                          |
//|  - an unknown result is NEVER retried: no answer, or a timeout   |
//|    or lost connection after the order was sent;                  |
//|  - every attempt is journaled.                                   |
//+------------------------------------------------------------------+
#ifndef NEKE_ORDERS_MQH
#define NEKE_ORDERS_MQH

#include <Trade\Trade.mqh>
#include "Types.mqh"
#include "Clock.mqh"
#include "Symbols.mqh"
#include "Journal.mqh"

#define NK_RC_LOCAL_NO_RESULT     (-1)
#define NK_RC_LOCAL_DISCONNECTED  (-2)
#define NK_RC_LOCAL_REFUSED       (-3)
#define NK_RC_LOCAL_UNKNOWN       (-4)
#define NK_ORD_EPS                1e-10

struct NkOrderOutcome
  {
   bool              ok;
   int               retcode;
   string            message;
   int               attempts;
   ulong             ticket;      // position ticket
   ulong             deal;
   double            price;       // fill price
   double            volume;
   double            requested;   // the price of the request that filled
   int               latency_ms;
   bool              unknown;     // the request may have reached the server; the result is lost
   bool              needs_owner; // Algo Trading is off or trading is disabled: retrying cannot help
  };

void NkOutcomeClear(NkOrderOutcome &o)
  {
   o.ok = false;
   o.retcode = NK_RC_LOCAL_NO_RESULT;
   o.message = "not sent";
   o.attempts = 0;
   o.ticket = 0;
   o.deal = 0;
   o.price = 0.0;
   o.volume = 0.0;
   o.requested = 0.0;
   o.latency_ms = 0;
   o.unknown = false;
   o.needs_owner = false;
  }

bool NkRetcodeSuccess(const int rc)
  {
   return(rc == TRADE_RETCODE_DONE || rc == TRADE_RETCODE_PLACED || rc == TRADE_RETCODE_DONE_PARTIAL);
  }

//--- transient: retry with a fresh price
bool NkRetcodeRetryable(const int rc)
  {
   return(rc == TRADE_RETCODE_REQUOTE || rc == TRADE_RETCODE_REJECT || rc == TRADE_RETCODE_PRICE_CHANGED
          || rc == TRADE_RETCODE_PRICE_OFF || rc == TRADE_RETCODE_TIMEOUT || rc == TRADE_RETCODE_CONNECTION
          || rc == TRADE_RETCODE_TOO_MANY_REQUESTS || rc == TRADE_RETCODE_LOCKED);
  }

bool NkRetcodeNeedsOwner(const int rc)
  {
   return(rc == TRADE_RETCODE_CLIENT_DISABLES_AT || rc == TRADE_RETCODE_SERVER_DISABLES_AT
          || rc == TRADE_RETCODE_TRADE_DISABLED);
  }

//--- allowed filling modes in preference order (symbol filling flags: 1 = FOK, 2 = IOC)
int NkFillingOrder(const NkSpec &spec, ENUM_ORDER_TYPE_FILLING &out[])
  {
   int n = 0;
   ArrayResize(out, 3);
   if((spec.filling_flags & 1) != 0)
      out[n++] = ORDER_FILLING_FOK;
   if((spec.filling_flags & 2) != 0)
      out[n++] = ORDER_FILLING_IOC;
   out[n++] = ORDER_FILLING_RETURN;
   ArrayResize(out, n);
   return(n);
  }

string NkFillingName(const ENUM_ORDER_TYPE_FILLING f)
  {
   if(f == ORDER_FILLING_FOK)
      return("fok");
   if(f == ORDER_FILLING_IOC)
      return("ioc");
   return("return");
  }

//--- MT5 checks a buy's SL/TP against bid and a sell's against ask, at least the stops level away
//    (EA-FR-30). "" when the stops are fine.
string NkStopsProblem(const NkSpec &spec, const int side, const double bid, const double ask, const double sl,
                      const double tp)
  {
   double gap = MathMax(spec.stops_level, spec.freeze_level) * spec.point;
   double ref = (side == NK_BUY) ? bid : ask;
   if(side == NK_BUY && !(sl <= ref - gap + NK_ORD_EPS && tp >= ref + gap - NK_ORD_EPS))
      return(StringFormat("buy stops too close/wrong side: sl=%s tp=%s bid=%s min_gap=%s", DoubleToString(sl, spec.digits),
                          DoubleToString(tp, spec.digits), DoubleToString(ref, spec.digits), NkNum(gap, 8)));
   if(side == NK_SELL && !(sl >= ref + gap - NK_ORD_EPS && tp <= ref - gap + NK_ORD_EPS))
      return(StringFormat("sell stops too close/wrong side: sl=%s tp=%s ask=%s min_gap=%s", DoubleToString(sl, spec.digits),
                          DoubleToString(tp, spec.digits), DoubleToString(ref, spec.digits), NkNum(gap, 8)));
   return("");
  }


class CNkOrders
  {
private:
   CTrade            m_trade;
   CNkJournal       *m_journal;
   CNkClock         *m_clock;
   int               m_max_attempts;
   int               m_retry_delay_ms;

   datetime          Now(void) const
     {
      return(m_clock != NULL ? m_clock.NowUtc() : TimeGMT());
     }

   bool              Connected(void) const
     {
      return(MQLInfoInteger(MQL_TESTER) || TerminalInfoInteger(TERMINAL_CONNECTED));
     }

   void              Log(const string signal_id, const string action, const MqlTradeRequest &req, const int side,
                         const int attempt, const int retcode, const string comment, const ulong ticket,
                         const ulong deal, const double fill_price, const int latency_ms, const int digits)
     {
      if(m_journal == NULL)
         return;
      m_journal.Order(Now(), signal_id, action, req.symbol, side, req.volume, req.price, req.sl, req.tp,
                      (long)req.magic, attempt, NkFillingName(req.type_filling), retcode, comment, ticket, deal,
                      fill_price, latency_ms, digits);
     }

   //--- is a position with this signal id in its comment already open (protection against a double send)
   ulong             PositionBySignal(const string signal_id, const long magic) const
     {
      if(StringLen(signal_id) == 0)
         return(0);
      for(int i = PositionsTotal() - 1; i >= 0; i--)
        {
         ulong ticket = PositionGetTicket(i);
         if(ticket == 0)
            continue;
         if(PositionGetInteger(POSITION_MAGIC) != magic)
            continue;
         if(StringFind(PositionGetString(POSITION_COMMENT), signal_id) >= 0)
            return(ticket);
        }
      return(0);
     }

public:
                     CNkOrders(void)
     {
      m_journal = NULL;
      m_clock = NULL;
      m_max_attempts = 3;
      m_retry_delay_ms = 250;
      m_trade.LogLevel(LOG_LEVEL_ERRORS);
     }

   void              Init(CNkJournal *journal, CNkClock *clock)
     {
      m_journal = journal;
      m_clock = clock;
     }

   //--- the open position of ours that carries this signal id in its comment; 0 when there is none
   ulong             FindBySignal(const string signal_id, const long magic) const
     {
      return(PositionBySignal(signal_id, magic));
     }

   static string     CommentFor(const string signal_id)
     {
      return(StringSubstr("NK:" + signal_id, 0, 31));
     }

   static string     SignalIdFromComment(const string comment)
     {
      int at = StringFind(comment, "NK:");
      if(at < 0)
         return("");
      return(StringSubstr(comment, at + 3));
     }

   //--- market order with the signal's SL and TP. `max_drift` (price units, 0 = no cap): refuse an attempt
   //    whose fresh price is further than that from the signal's entry.
   void              Open(const NkSignal &signal, const double volume, const long magic, const NkSpec &spec,
                          const double max_drift, NkOrderOutcome &out)
     {
      NkOutcomeClear(out);
      string bad;
      if(!NkLevelsValid(signal.side, signal.entry, signal.sl, signal.tp, bad))
        {
         out.retcode = NK_RC_LOCAL_REFUSED;
         out.message = "refused: " + bad;
         return;
        }
      double sl = NkRound(signal.sl, spec.digits);
      double tp = NkRound(signal.tp, spec.digits);
      ENUM_ORDER_TYPE_FILLING fillings[];
      int n_fill = NkFillingOrder(spec, fillings);
      int fi = 0;
      int attempt = 0;
      int last_rc = NK_RC_LOCAL_NO_RESULT;
      string last_comment = "not sent";
      while(attempt < m_max_attempts)
        {
         attempt++;
         out.attempts = attempt;
         if(!Connected())
           {
            out.retcode = NK_RC_LOCAL_DISCONNECTED;
            out.message = "not sent: the terminal is not connected to the trade server";
            return;
           }
         //--- a retry never sends a second order for a signal that already has a position
         if(attempt > 1 && PositionBySignal(signal.id, magic) != 0)
           {
            out.retcode = NK_RC_LOCAL_UNKNOWN;
            out.unknown = true;
            out.message = "a position for this signal already exists; not sent again";
            return;
           }
         MqlTick q;
         if(!SymbolInfoTick(spec.name, q) || q.bid <= 0 || q.ask <= 0)
           {
            out.retcode = NK_RC_LOCAL_REFUSED;
            out.message = "refused: no quote for " + spec.name;
            return;
           }
         double price = (signal.side == NK_BUY) ? q.ask : q.bid;
         if(max_drift > 0 && MathAbs(price - signal.entry) > max_drift + 1e-12)
           {
            out.retcode = NK_RC_LOCAL_REFUSED;
            out.message = StringFormat("refused: price moved %.0f pts since the signal (max %.0f)",
                                       MathAbs(price - signal.entry) / spec.point, max_drift / spec.point);
            return;
           }
         string problem = NkStopsProblem(spec, signal.side, q.bid, q.ask, sl, tp);
         if(StringLen(problem) > 0)
           {
            out.retcode = NK_RC_LOCAL_REFUSED;
            out.message = "refused: " + problem;
            return;
           }
         MqlTradeRequest req;
         MqlTradeCheckResult chk;
         MqlTradeResult res;
         ZeroMemory(req);
         ZeroMemory(chk);
         ZeroMemory(res);
         req.action = TRADE_ACTION_DEAL;
         req.symbol = spec.name;
         req.volume = volume;
         req.type = (signal.side == NK_BUY) ? ORDER_TYPE_BUY : ORDER_TYPE_SELL;
         req.price = price;
         req.sl = sl;
         req.tp = tp;
         req.deviation = (ulong)MathMax(0, spec.deviation_points);
         req.magic = (ulong)magic;
         req.comment = CommentFor(signal.id);
         req.type_filling = fillings[fi];
         req.type_time = ORDER_TIME_GTC;
         //--- check first
         ResetLastError();
         bool check_ok = m_trade.OrderCheck(req, chk);
         int check_rc = (int)chk.retcode;
         if(!check_ok || (check_rc != 0 && check_rc != TRADE_RETCODE_DONE))
           {
            if(check_rc == 0)
               check_rc = NK_RC_LOCAL_NO_RESULT;
            last_rc = check_rc;
            last_comment = "check: " + chk.comment;
            Log(signal.id, "check", req, signal.side, attempt, check_rc, chk.comment, 0, 0, 0.0, 0, spec.digits);
            if(check_rc == TRADE_RETCODE_INVALID_FILL && fi + 1 < n_fill)
              {
               fi++;
               continue;
              }
            if(NkRetcodeRetryable(check_rc))
              {
               Sleep(m_retry_delay_ms * attempt);
               continue;
              }
            break;
           }
         //--- send
         ulong t0 = GetMicrosecondCount();
         ResetLastError();
         bool sent = m_trade.OrderSend(req, res);
         int err = GetLastError();
         int latency = (int)((GetMicrosecondCount() - t0) / 1000);
         out.latency_ms = latency;
         int rc = (int)res.retcode;
         if(!sent && rc == 0)
           {
            //--- no answer from the server: the order may still have been executed. Never retried: a second
            //    send could double the position. The next loop reconciles against the terminal's positions.
            out.retcode = NK_RC_LOCAL_UNKNOWN;
            out.unknown = true;
            out.message = StringFormat("result unknown: the terminal gave no answer (error %d)", err);
            Log(signal.id, "open", req, signal.side, attempt, NK_RC_LOCAL_UNKNOWN, out.message, 0, 0, 0.0, latency,
                spec.digits);
            return;
           }
         last_rc = rc;
         last_comment = res.comment;
         Log(signal.id, "open", req, signal.side, attempt, rc, res.comment, res.order, res.deal, res.price, latency,
             spec.digits);
         if(rc == TRADE_RETCODE_TIMEOUT || rc == TRADE_RETCODE_CONNECTION)
           {
            //--- the request left the terminal and no answer came back: the order may have been executed.
            //    Never retried (PRD section 16, B17); the next loops look for its position.
            out.retcode = NK_RC_LOCAL_UNKNOWN;
            out.unknown = true;
            out.message = "result unknown: " + NkRetcodeName(rc) + " after the order was sent";
            return;
           }
         if(NkRetcodeSuccess(rc))
           {
            out.ok = true;
            out.retcode = rc;
            out.message = res.comment;
            out.ticket = res.order;
            out.deal = res.deal;
            out.price = (res.price > 0) ? res.price : req.price;
            out.volume = (res.volume > 0) ? res.volume : req.volume;
            out.requested = req.price;
            return;
           }
         if(rc == TRADE_RETCODE_INVALID_FILL && fi + 1 < n_fill)
           {
            fi++;
            continue;
           }
         if(NkRetcodeRetryable(rc))
           {
            Sleep(m_retry_delay_ms * attempt);
            continue;
           }
         break;
        }
      out.retcode = last_rc;
      out.needs_owner = NkRetcodeNeedsOwner(last_rc);
      out.message = NkRetcodeName(last_rc) + ": " + last_comment;
     }

   //--- close the position, or `volume` lots of it (a partial take-profit; the rest keeps its SL and TP)
   void              Close(const ulong ticket, const NkSpec &spec, const double volume, const string signal_id,
                           NkOrderOutcome &out)
     {
      NkOutcomeClear(out);
      if(!PositionSelectByTicket(ticket))
        {
         out.ok = true;
         out.retcode = TRADE_RETCODE_POSITION_CLOSED;
         out.message = "position already closed";
         out.ticket = ticket;
         return;
        }
      double held = PositionGetDouble(POSITION_VOLUME);
      long type = PositionGetInteger(POSITION_TYPE);
      long magic = PositionGetInteger(POSITION_MAGIC);
      int side = (type == POSITION_TYPE_BUY) ? NK_BUY : NK_SELL;
      double lots = (volume > 0 && volume < held) ? volume : held;
      ENUM_ORDER_TYPE_FILLING fillings[];
      int n_fill = NkFillingOrder(spec, fillings);
      int fi = 0;
      int attempt = 0;
      int last_rc = NK_RC_LOCAL_NO_RESULT;
      string last_comment = "not sent";
      while(attempt < m_max_attempts)
        {
         attempt++;
         out.attempts = attempt;
         if(!Connected())
           {
            out.retcode = NK_RC_LOCAL_DISCONNECTED;
            out.message = "not sent: the terminal is not connected to the trade server";
            return;
           }
         if(!PositionSelectByTicket(ticket))
           {
            out.ok = true;
            out.retcode = TRADE_RETCODE_POSITION_CLOSED;
            out.message = "position already closed";
            out.ticket = ticket;
            return;
           }
         MqlTick q;
         if(!SymbolInfoTick(spec.name, q) || q.bid <= 0 || q.ask <= 0)
           {
            out.retcode = NK_RC_LOCAL_REFUSED;
            out.message = "refused: no quote for " + spec.name;
            return;
           }
         MqlTradeRequest req;
         MqlTradeResult res;
         ZeroMemory(req);
         ZeroMemory(res);
         req.action = TRADE_ACTION_DEAL;
         req.position = ticket;
         req.symbol = spec.name;
         req.volume = lots;
         req.type = (side == NK_BUY) ? ORDER_TYPE_SELL : ORDER_TYPE_BUY;
         req.price = (side == NK_BUY) ? q.bid : q.ask;
         req.deviation = (ulong)MathMax(0, spec.deviation_points);
         req.magic = (ulong)magic;
         req.comment = CommentFor(signal_id);
         req.type_filling = fillings[fi];
         ulong t0 = GetMicrosecondCount();
         ResetLastError();
         bool sent = m_trade.OrderSend(req, res);
         int err = GetLastError();
         int latency = (int)((GetMicrosecondCount() - t0) / 1000);
         out.latency_ms = latency;
         int rc = (int)res.retcode;
         if(!sent && rc == 0)
           {
            out.retcode = NK_RC_LOCAL_UNKNOWN;
            out.unknown = true;
            out.message = StringFormat("result unknown: the terminal gave no answer (error %d)", err);
            Log(signal_id, "close", req, -side, attempt, NK_RC_LOCAL_UNKNOWN, out.message, ticket, 0, 0.0, latency,
                spec.digits);
            return;
           }
         last_rc = rc;
         last_comment = res.comment;
         Log(signal_id, "close", req, -side, attempt, rc, res.comment, ticket, res.deal, res.price, latency, spec.digits);
         if(NkRetcodeSuccess(rc))
           {
            out.ok = true;
            out.retcode = rc;
            out.message = res.comment;
            out.ticket = ticket;
            out.deal = res.deal;
            out.price = (res.price > 0) ? res.price : req.price;
            out.volume = (res.volume > 0) ? res.volume : req.volume;
            out.requested = req.price;
            return;
           }
         if(rc == TRADE_RETCODE_POSITION_CLOSED)
           {
            out.ok = true;
            out.retcode = rc;
            out.message = "position already closed";
            out.ticket = ticket;
            return;
           }
         if(rc == TRADE_RETCODE_INVALID_FILL && fi + 1 < n_fill)
           {
            fi++;
            continue;
           }
         if(NkRetcodeRetryable(rc))
           {
            Sleep(m_retry_delay_ms * attempt);
            continue;
           }
         break;
        }
      out.retcode = last_rc;
      out.needs_owner = NkRetcodeNeedsOwner(last_rc);
      out.message = NkRetcodeName(last_rc) + ": " + last_comment;
     }

   //--- move a position's stop (and keep its target). One request; the caller decides when to try again.
   void              Modify(const ulong ticket, const NkSpec &spec, const double new_sl, const double new_tp,
                            const string signal_id, NkOrderOutcome &out)
     {
      NkOutcomeClear(out);
      if(!PositionSelectByTicket(ticket))
        {
         out.retcode = TRADE_RETCODE_POSITION_CLOSED;
         out.message = "position already closed";
         return;
        }
      long type = PositionGetInteger(POSITION_TYPE);
      long magic = PositionGetInteger(POSITION_MAGIC);
      int side = (type == POSITION_TYPE_BUY) ? NK_BUY : NK_SELL;
      double sl = NkRound(new_sl, spec.digits);
      double tp = NkRound(new_tp, spec.digits);
      out.attempts = 1;
      MqlTick q;
      if(!SymbolInfoTick(spec.name, q) || q.bid <= 0 || q.ask <= 0)
        {
         out.retcode = NK_RC_LOCAL_REFUSED;
         out.message = "refused: no quote for " + spec.name;
         return;
        }
      string problem = NkStopsProblem(spec, side, q.bid, q.ask, sl, tp);
      if(StringLen(problem) > 0)
        {
         out.retcode = NK_RC_LOCAL_REFUSED;
         out.message = "refused: " + problem;
         return;
        }
      MqlTradeRequest req;
      MqlTradeResult res;
      ZeroMemory(req);
      ZeroMemory(res);
      req.action = TRADE_ACTION_SLTP;
      req.position = ticket;
      req.symbol = spec.name;
      req.sl = sl;
      req.tp = tp;
      req.magic = (ulong)magic;
      ulong t0 = GetMicrosecondCount();
      ResetLastError();
      bool sent = m_trade.OrderSend(req, res);
      int err = GetLastError();
      int latency = (int)((GetMicrosecondCount() - t0) / 1000);
      out.latency_ms = latency;
      int rc = (int)res.retcode;
      if(!sent && rc == 0)
        {
         out.retcode = NK_RC_LOCAL_UNKNOWN;
         out.unknown = true;
         out.message = StringFormat("result unknown: the terminal gave no answer (error %d)", err);
        }
      else
        {
         out.retcode = rc;
         out.message = NkRetcodeName(rc) + ": " + res.comment;
         out.ok = (NkRetcodeSuccess(rc) || rc == TRADE_RETCODE_NO_CHANGES);
         out.needs_owner = NkRetcodeNeedsOwner(rc);
        }
      out.ticket = ticket;
      Log(signal_id, "modify", req, side, 1, out.retcode, res.comment, ticket, 0, 0.0, latency, spec.digits);
     }
  };

#endif // NEKE_ORDERS_MQH
