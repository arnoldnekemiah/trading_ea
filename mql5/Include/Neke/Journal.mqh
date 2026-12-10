//+------------------------------------------------------------------+
//| Journal.mqh: the CSV journals (EA-FR-46, EA-FR-31) and the HTML  |
//| report (EA-FR-47). All times are UTC.                            |
//|   decisions.csv  every evaluated bar and its reason              |
//|   orders.csv     every order attempt                             |
//|   trades.csv     one row per closed trade                        |
//| Files live under MQL5/Files/Neke/<login>/; in the Strategy       |
//| Tester under the terminals' common Files folder, Neke/tester/,   |
//| so the tools can read them after a run.                          |
//+------------------------------------------------------------------+
#ifndef NEKE_JOURNAL_MQH
#define NEKE_JOURNAL_MQH

#include "Types.mqh"
#include "PairRecord.mqh"

#define NK_DECISIONS_HEADER "time_utc,engine,symbol,bar_utc,signal,reason,side,entry,sl,tp,expires_utc"
#define NK_ORDERS_HEADER    "time_utc,signal_id,action,symbol,side,volume,price,sl,tp,magic,attempt,filling,retcode,retcode_name,comment,ticket,deal,fill_price,latency_ms"
#define NK_TRADES_HEADER    "kind,ticket,signal_id,engine,symbol,base,side,open_time_utc,close_time_utc,open_price,requested_price,close_price,initial_sl,sl,tp,volume,profit,commission,swap,net,r,mfe_r,mae_r,exit,spread_at_entry_pts,slippage_pts,equity_at_entry,risk_pct"

//--- the name of a trade server return code (reference: bot/retcodes.py)
string NkRetcodeName(const int code)
  {
   switch(code)
     {
      case 0:     return("CHECK_OK");
      case 10004: return("REQUOTE");
      case 10006: return("REJECT");
      case 10007: return("CANCEL");
      case 10008: return("PLACED");
      case 10009: return("DONE");
      case 10010: return("DONE_PARTIAL");
      case 10011: return("ERROR");
      case 10012: return("TIMEOUT");
      case 10013: return("INVALID");
      case 10014: return("INVALID_VOLUME");
      case 10015: return("INVALID_PRICE");
      case 10016: return("INVALID_STOPS");
      case 10017: return("TRADE_DISABLED");
      case 10018: return("MARKET_CLOSED");
      case 10019: return("NO_MONEY");
      case 10020: return("PRICE_CHANGED");
      case 10021: return("PRICE_OFF");
      case 10022: return("INVALID_EXPIRATION");
      case 10023: return("ORDER_CHANGED");
      case 10024: return("TOO_MANY_REQUESTS");
      case 10025: return("NO_CHANGES");
      case 10026: return("SERVER_DISABLES_AT");
      case 10027: return("CLIENT_DISABLES_AT");
      case 10028: return("LOCKED");
      case 10029: return("FROZEN");
      case 10030: return("INVALID_FILL");
      case 10031: return("CONNECTION");
      case 10032: return("ONLY_REAL");
      case 10033: return("LIMIT_ORDERS");
      case 10034: return("LIMIT_VOLUME");
      case 10035: return("INVALID_ORDER");
      case 10036: return("POSITION_CLOSED");
      case 10038: return("INVALID_CLOSE_VOLUME");
      case 10039: return("CLOSE_ORDER_EXIST");
      case 10040: return("LIMIT_POSITIONS");
      case 10041: return("REJECT_CANCEL");
      case 10042: return("LONG_ONLY");
      case 10043: return("SHORT_ONLY");
      case 10044: return("CLOSE_ONLY");
      case 10045: return("FIFO_CLOSE");
      case -1:    return("LOCAL_NO_RESULT");
      case -2:    return("LOCAL_DISCONNECTED");
      case -3:    return("LOCAL_REFUSED");
      case -4:    return("LOCAL_UNKNOWN");
     }
   return("UNKNOWN_" + IntegerToString(code));
  }

class CNkJournal
  {
private:
   string            m_dir;
   int               m_flags;
   bool              m_enabled;
   bool              m_flush;
   int               m_decisions;
   int               m_orders;
   int               m_trades;

   int               Open(const string name, const string header)
     {
      ResetLastError();
      int h = FileOpen(m_dir + name, FILE_READ | FILE_WRITE | FILE_TXT | FILE_ANSI | FILE_SHARE_READ | m_flags);
      if(h == INVALID_HANDLE)
        {
         Print(NK_PRODUCT, ": cannot open journal ", m_dir, name, " (error ", GetLastError(), ")");
         return(INVALID_HANDLE);
        }
      if(FileSize(h) == 0)
         FileWriteString(h, header + "\r\n");
      FileSeek(h, 0, SEEK_END);
      return(h);
     }

   void              Line(int &handle, const string name, const string header, const string line)
     {
      if(!m_enabled)
         return;
      if(handle == INVALID_HANDLE)
         handle = Open(name, header);
      if(handle == INVALID_HANDLE)
         return;
      FileWriteString(handle, line + "\r\n");
      if(m_flush)
         FileFlush(handle);
     }

public:
                     CNkJournal(void)
     {
      m_dir = NK_DIR;
      m_flags = 0;
      m_enabled = true;
      m_flush = true;
      m_decisions = INVALID_HANDLE;
      m_orders = INVALID_HANDLE;
      m_trades = INVALID_HANDLE;
     }
                    ~CNkJournal(void) { Close(); }

   void              Init(const long login, const bool tester, const bool enabled)
     {
      Close();
      m_enabled = enabled;
      if(tester)
        {
         m_dir = NK_DIR + "tester\\";
         m_flags = FILE_COMMON;
         m_flush = false;
        }
      else
        {
         m_dir = NK_DIR + IntegerToString(login) + "\\";
         m_flags = 0;
         m_flush = true;
        }
     }

   string            Dir(void) const { return(m_dir); }
   int               Flags(void) const { return(m_flags); }

   //--- a fresh set of files (a new Strategy Tester run)
   void              Reset(void)
     {
      Close();
      FileDelete(m_dir + "decisions.csv", m_flags);
      FileDelete(m_dir + "orders.csv", m_flags);
      FileDelete(m_dir + "trades.csv", m_flags);
     }

   void              Close(void)
     {
      if(m_decisions != INVALID_HANDLE)
         FileClose(m_decisions);
      if(m_orders != INVALID_HANDLE)
         FileClose(m_orders);
      if(m_trades != INVALID_HANDLE)
         FileClose(m_trades);
      m_decisions = INVALID_HANDLE;
      m_orders = INVALID_HANDLE;
      m_trades = INVALID_HANDLE;
     }

   void              Flush(void)
     {
      if(m_decisions != INVALID_HANDLE)
         FileFlush(m_decisions);
      if(m_orders != INVALID_HANDLE)
         FileFlush(m_orders);
      if(m_trades != INVALID_HANDLE)
         FileFlush(m_trades);
     }

   //--- one evaluated bar (EA-FR-14)
   void              Decision(const datetime now_utc, const string engine, const string symbol,
                              const datetime bar_utc, const NkDecision &d, const int digits)
     {
      string line = NkTimeText(now_utc) + "," + engine + "," + symbol + "," + NkTimeText(bar_utc) + ","
                    + (d.has_signal ? "1" : "0") + "," + NkCsv(d.reason);
      if(d.has_signal)
         line += "," + NkSideName(d.signal.side) + "," + DoubleToString(d.signal.entry, digits) + ","
                 + DoubleToString(d.signal.sl, digits) + "," + DoubleToString(d.signal.tp, digits) + ","
                 + NkTimeText(d.signal.expires);
      else
         line += ",,,,,";
      Line(m_decisions, "decisions.csv", NK_DECISIONS_HEADER, line);
     }

   //--- a note in the decisions journal that is not an engine's answer (a refused signal, a mode change)
   void              Note(const datetime now_utc, const string engine, const string symbol, const string text)
     {
      string line = NkTimeText(now_utc) + "," + engine + "," + symbol + ",,0," + NkCsv(text) + ",,,,,";
      Line(m_decisions, "decisions.csv", NK_DECISIONS_HEADER, line);
     }

   //--- one order attempt (EA-FR-31)
   void              Order(const datetime now_utc, const string signal_id, const string action, const string symbol,
                           const int side, const double volume, const double price, const double sl,
                           const double tp, const long magic, const int attempt, const string filling,
                           const int retcode, const string comment, const ulong ticket, const ulong deal,
                           const double fill_price, const int latency_ms, const int digits)
     {
      string line = NkTimeText(now_utc) + "," + signal_id + "," + action + "," + symbol + "," + NkSideName(side) + ","
                    + NkNum(volume, 8) + "," + DoubleToString(price, digits) + "," + DoubleToString(sl, digits) + ","
                    + DoubleToString(tp, digits) + "," + IntegerToString(magic) + "," + IntegerToString(attempt) + ","
                    + filling + "," + IntegerToString(retcode) + "," + NkRetcodeName(retcode) + "," + NkCsv(comment) + ","
                    + IntegerToString((long)ticket) + "," + IntegerToString((long)deal) + ","
                    + (fill_price > 0 ? DoubleToString(fill_price, digits) : "") + "," + IntegerToString(latency_ms);
      Line(m_orders, "orders.csv", NK_ORDERS_HEADER, line);
     }

   //--- one closed trade
   void              Trade(const NkTrade &t, const string engine, const datetime close_utc, const double close_price,
                           const double profit, const double commission, const double swap, const double r,
                           const string label, const int digits)
     {
      string money = t.paper ? ",,,," : StringFormat("%.2f,%.2f,%.2f,%.2f,", profit, commission, swap,
                                                      profit + commission + swap);
      string line = (t.paper ? "paper" : "live");
      line += "," + IntegerToString((long)t.ticket) + "," + t.signal_id + "," + engine + "," + t.symbol + "," + t.base;
      line += "," + NkSideName(t.side) + "," + NkTimeText(t.open_time) + "," + NkTimeText(close_utc);
      line += "," + DoubleToString(t.entry, digits) + "," + DoubleToString(t.requested, digits);
      line += "," + DoubleToString(close_price, digits) + "," + DoubleToString(t.initial_sl, digits);
      line += "," + DoubleToString(t.sl, digits) + "," + DoubleToString(t.tp, digits) + "," + NkNum(t.volume, 8) + ",";
      line += money;
      line += StringFormat("%.3f,%.3f,%.3f,", r, t.mfe_r, t.mae_r) + label;
      line += "," + NkNum(t.spread_pts, 1) + "," + NkNum(t.slippage_pts, 1);
      line += "," + StringFormat("%.2f", t.equity_at_entry) + "," + NkNum(t.risk_pct, 4);
      Line(m_trades, "trades.csv", NK_TRADES_HEADER, line);
     }
  };

//+------------------------------------------------------------------+
//| The report (EA-FR-47)                                            |
//+------------------------------------------------------------------+
struct NkReportRow
  {
   string            name;
   int               trades;
   int               wins;
   double            net;
   double            gross_win;
   double            gross_loss;
   double            sum_r;
   double            win_r;
   double            loss_r;
  };

void NkReportRowClear(NkReportRow &r, const string name)
  {
   r.name = name;
   r.trades = 0;
   r.wins = 0;
   r.net = 0.0;
   r.gross_win = 0.0;
   r.gross_loss = 0.0;
   r.sum_r = 0.0;
   r.win_r = 0.0;
   r.loss_r = 0.0;
  }

void NkReportRowAdd(NkReportRow &r, const NkClosed &c)
  {
   r.trades++;
   r.net += c.net;
   r.sum_r += c.r;
   bool win = c.paper ? (c.r > 0) : (c.net > 0);
   if(win)
      r.wins++;
   if(c.net > 0)
      r.gross_win += c.net;
   else
      r.gross_loss += -c.net;
   if(c.r > 0)
      r.win_r += c.r;
   else
      r.loss_r += -c.r;
  }

//--- B54 (3): a pair's tested record in the Report's words
string NkTestedText(const string engine, const string base)
  {
   NkPairTested rec;
   if(!NkPairRecordFor(engine, base, rec))
      return("not tested");
   return(StringFormat("%d trades, %+.2fR a trade, PF %.2f: %s", rec.trades, rec.avg_r, rec.pf, rec.verdict));
  }

string NkReportRowHtml(const NkReportRow &r, const bool paper, const string tested = "")
  {
   string pf = "n/a";
   if(paper)
     {
      if(r.loss_r > 0)
         pf = StringFormat("%.2f", r.win_r / r.loss_r);
     }
   else
      if(r.gross_loss > 0)
         pf = StringFormat("%.2f", r.gross_win / r.gross_loss);
   string win_rate = (r.trades > 0) ? StringFormat("%.0f%%", 100.0 * r.wins / r.trades) : "n/a";
   string avg_r = (r.trades > 0) ? StringFormat("%+.2f", r.sum_r / r.trades) : "n/a";
   return("<tr><td>" + r.name + "</td><td>" + IntegerToString(r.trades) + "</td><td>" + win_rate + "</td><td>" + pf
          + "</td><td>" + avg_r + "</td><td>" + StringFormat("%+.1f", r.sum_r) + "</td><td>"
          + (paper ? "" : StringFormat("%+.2f", r.net)) + "</td><td>" + tested + "</td></tr>\r\n");
  }

//--- the HTML section of one kind of trade (live or paper) for the ledger rows closed at or after `from_utc`
string NkReportSection(const NkClosed &ledger[], const int count, const bool paper, const datetime from_utc)
  {
   NkReportRow all;
   NkReportRowClear(all, "All");
   NkReportRow rows[];
   string tested[];
   int n_rows = 0;
   double idx = 1.0, peak = 1.0, max_dd = 0.0;       // live: compounded % of the equity each trade was sized on
   double cum_r = 0.0, peak_r = 0.0, max_dd_r = 0.0; // paper: cumulative R
   for(int i = 0; i < count; i++)
     {
      if(ledger[i].paper != paper || ledger[i].close_time < from_utc)
         continue;
      NkReportRowAdd(all, ledger[i]);
      string engine = (StringLen(ledger[i].engine_name) > 0) ? ledger[i].engine_name : "adopted";
      string key = engine + " / " + ledger[i].base;
      int at = -1;
      for(int k = 0; k < n_rows; k++)
         if(rows[k].name == key)
            at = k;
      if(at < 0)
        {
         ArrayResize(rows, n_rows + 1);
         ArrayResize(tested, n_rows + 1);
         NkReportRowClear(rows[n_rows], key);
         tested[n_rows] = NkTestedText(engine, ledger[i].base);
         at = n_rows++;
        }
      NkReportRowAdd(rows[at], ledger[i]);
      if(ledger[i].equity_at_entry > 0)
         idx = MathMax(0.0, idx * (1.0 + ledger[i].net / ledger[i].equity_at_entry));
      peak = MathMax(peak, idx);
      if(peak > 0)
         max_dd = MathMax(max_dd, (peak - idx) / peak * 100.0);
      cum_r += ledger[i].r;
      peak_r = MathMax(peak_r, cum_r);
      max_dd_r = MathMax(max_dd_r, peak_r - cum_r);
     }
   string s = "<h2>" + (paper ? "Paper trades (Watch mode)" : "Live trades") + "</h2>\r\n";
   if(all.trades == 0)
      return(s + "<p>No closed trades in this period.</p>\r\n");
   s += "<p>Maximum drawdown: " + (paper ? StringFormat("%.1f R", max_dd_r) : StringFormat("%.2f%%", max_dd)) + "</p>\r\n";
   s += "<table><tr><th>Engine / pair</th><th>Trades</th><th>Win rate</th><th>Profit factor</th><th>Average R</th>"
        "<th>Total R</th><th>Net</th><th>Tested (PRD 16 B54)</th></tr>\r\n";
   s += NkReportRowHtml(all, paper);
   for(int k = 0; k < n_rows; k++)
      s += NkReportRowHtml(rows[k], paper, tested[k]);
   s += "</table>\r\n";
   return(s);
  }

//--- write the report; returns the file name, "" when it could not be written.
//    `diagnostics` (B38): an HTML section the caller built, put after the results
string NkWriteReport(const NkClosed &ledger[], const int count, const datetime now_utc, const int days,
                     const string dir, const int flags, const long login, const string currency,
                     const string diagnostics = "")
  {
   datetime from_utc = (days > 0) ? now_utc - (datetime)days * 86400 : 0;
   string stamp = TimeToString(now_utc, TIME_DATE);
   StringReplace(stamp, ".", "");
   string name = dir + "report-" + stamp + ".html";
   int h = FileOpen(name, FILE_WRITE | FILE_TXT | FILE_ANSI | flags);
   if(h == INVALID_HANDLE)
      return("");
   string html = "<!doctype html><html><head><meta charset=\"utf-8\"><title>" + NK_PRODUCT + " report</title>"
                 "<style>body{font-family:sans-serif;margin:24px;color:#222}table{border-collapse:collapse}"
                 "td,th{border:1px solid #bbb;padding:4px 10px;text-align:right}td:first-child,th:first-child{text-align:left}"
                 "p.note{color:#555;max-width:60em}</style></head><body>\r\n";
   html += "<h1>" + NK_PRODUCT + " " + NK_VERSION + ": report</h1>\r\n";
   html += "<p>Account " + IntegerToString(login) + " (" + currency + "). Period: "
           + (days > 0 ? "the last " + IntegerToString(days) + " days" : "all recorded trades") + ", to "
           + TimeToString(now_utc, TIME_DATE | TIME_MINUTES) + " UTC.</p>\r\n";
   html += NkReportSection(ledger, count, false, from_utc);
   html += NkReportSection(ledger, count, true, from_utc);
   html += "<p class=\"note\">R is a trade's result divided by the amount risked on it. Paper trades have no size: "
           "their results are in R only. Tested: the pair's record in the Strategy Tester or the research, with its verdict; "
           "no engine has passed the validation gate. Past results, live, paper or tested, do not predict future "
           "results.</p>\r\n";
   if(StringLen(diagnostics) > 0)
      html += diagnostics + "<p class=\"note\">When the EA takes no trades, send this file to the seller: the "
              "diagnostics say what it is waiting for. The file holds no password and only part of the licence key."
              "</p>\r\n";
   html += "</body></html>\r\n";
   FileWriteString(h, html);
   FileClose(h);
   return(name);
  }

#endif // NEKE_JOURNAL_MQH
