//+------------------------------------------------------------------+
//| PanelPreview.mq5: the panel drawn from views written by hand,    |
//| and a screenshot of each (PRD 16 B43, B54). For checking the     |
//| layout                                                           |
//| without an EA on a chart: it reads no account state and calls no |
//| trading function. Run in the lab terminal:                       |
//|   scripts/lab_terminal.sh script PanelPreview                    |
//| Pictures and result.txt: MQL5/Files/NekePreview/.                |
//| A script cannot create the application dialog, so the panel is   |
//| compiled here on the plain dialog (NK_PANEL_PREVIEW): the same   |
//| layout and drawing code, without the fold button.                |
//+------------------------------------------------------------------+
#property copyright "Neketrader"
#property strict

#define NK_PANEL_PREVIEW
#include <Neke\Panel.mqh>

void Cell(NkPanelView &v, const string code, const string base, const string label, const string reason,
          const bool on = true, const int today = 0, const int open = 0, const bool spread = false)
  {
   int i = v.pair_count++;
   v.cells[i].code = code;
   v.cells[i].base = base;
   v.cells[i].label = label;
   v.cells[i].on = on;
   v.cells[i].spread_paused = spread;
   v.cells[i].today = today;
   v.cells[i].open = open;
   v.cells[i].reason = reason;
   v.cells[i].bar = D'2026.11.30 07:15';
  }

//--- the owner's panel of 2026-11-30: Auto on a real account, 18 pairs, nothing open
void Quiet(NkPanelView &v)
  {
   NkPanelViewClear(v);
   v.mode = NK_MODE_AUTO;
   v.status = "Mode: Auto. Waiting for a signal.";
   v.equity = 48.43;
   v.currency = "USD";
   v.day_pct = 4.41;
   v.day_limit = 40;
   v.drawdown_pct = 1.48;
   v.drawdown_limit = 60;
   string fx[4] = {"XAUUSD", "EURUSD", "GBPUSD", "USDJPY"};
   for(int i = 0; i < 4; i++)
      Cell(v, "E1L", fx[i], "Range breakout (London)", (i == 3 ? "no breakout" : "outside entry window"), true, (i == 3 ? 1 : 0));
   Cell(v, "E1L", "BTCUSD", "Range breakout (London)", "outside entry window");
   Cell(v, "E1U", "XAUUSD", "Range breakout (US)", "outside entry window");
   Cell(v, "E1U", "BTCUSD", "Range breakout (US)", "outside entry window");
   Cell(v, "E2", "XAUUSD", "Order block", "no fresh order block touched");
   Cell(v, "E2", "EURUSD", "Order block", "no fresh order block touched");
   Cell(v, "E2", "GBPUSD", "Order block", "outside session");
   Cell(v, "E2", "USDJPY", "Order block", "no fresh order block touched");
   for(int i = 0; i < 4; i++)
      Cell(v, "E3", fx[i], "Supply and demand", "no fresh supply/demand touched");
   Cell(v, "E5", "USDJPY", "Volume profile", "no volume profile setup");
   Cell(v, "E6", "XAUUSD", "Scalper", "no bounce");
   Cell(v, "E6", "BTCUSD", "Scalper", "no pullback to the EMA", true, 2);
   v.rows[0] = "No open EA trades.";
   v.account = "Real account 12345678 | news: calendar";
  }

//--- everything at once: Approve, a signal waiting, trades open, a pause, a refusal, limits partly used
void Busy(NkPanelView &v)
  {
   Quiet(v);
   v.mode = NK_MODE_APPROVE;
   v.confirm_close = true;
   v.status = "Mode: Approve. Waiting for a signal. 2 of 18 pairs off.";
   v.equity = 9874.20;
   v.day_pct = -1.26;
   v.day_limit = 2;
   v.drawdown_pct = 8.4;
   v.drawdown_limit = 10;
   v.week_pct = -1.26;
   v.week_limit = 5;
   v.cells[0].open = 2;
   v.cells[0].today = 2;
   v.cells[7].reason = "signal blocked: the 2 open XAUUSD buy trade(s) are in loss together (-12.40): no adding to a losing group";
   v.cells[3].spread_paused = true;
   v.cells[8].on = false;
   v.cells[12].on = false;
   v.cells[10].reason = "order failed: not enough money for 0.02 lots of USDJPYm";
   v.cells[15].open = 1;
   v.cells[15].today = 1;
   v.rows[0] = "BUY XAUUSD 0.02 lots, SL 3650.12, TP 3690.55  (212 s left)";
   v.row_approval[0] = 0;
   v.rows[1] = "OPEN BUY 0.02 XAUUSD @ 3661.20 SL 3649.80 TP 3684.00 +0.42R";
   v.rows[2] = "... and 2 more open EA trade(s)";
   v.warn0 = "USDJPY entries paused: spread above its cap | news: no calendar";
   v.warn1 = "Close ALL EA positions? Click Close all again within 6 s.";
   v.account = "Demo account 12345678 | news: off";
  }

//--- the least: three pairs, and the EA switched itself off
void Few(NkPanelView &v)
  {
   NkPanelViewClear(v);
   v.mode = NK_MODE_OFF;
   v.status = "Mode: Off. The EA switched itself off; why is in red below.";
   v.equity = 97.90;
   v.currency = "USD";
   v.day_pct = -2.1;
   v.day_limit = 2;
   v.drawdown_pct = 2.1;
   v.drawdown_limit = 10;
   Cell(v, "E1U", "XAUUSD", "Range breakout (US)", "");
   Cell(v, "E2", "XAUUSD", "Order block", "outside session");
   Cell(v, "E1L", "EURUSD", "Range breakout (London)", "outside entry window", false);
   v.rows[0] = "No open EA trades.";
   v.warn0 = "Switched off: daily loss 2.10% >= limit 2%";
   v.account = "Demo account 12345678 | news: csv";
  }

//--- B46: the owner's panel of 2026-12-02 after changing to the demo account: MetaTrader unticked the EA's box.
//    The red line says what to do; the second view is the answer to a click on Auto, and a long answer wrapped
void Blocked(NkPanelView &v, const bool clicked)
  {
   Quiet(v);
   v.mode = NK_MODE_OFF;
   v.blocked = NK_TRADING_EA_BOX;
   v.status = "Mode: Off. Trading is not allowed yet: see the red line.";
   v.equity = 97.83;
   v.day_pct = 0.0;
   v.day_limit = 20;
   v.drawdown_pct = 36.47;
   v.account = "Demo account 12345678 | news: calendar";
   if(clicked)
      v.warn0_answer = NkWarnLines(NkBlockedLine(v.blocked), NkBlockedAnswer("Auto", v.blocked), v.warn0, v.warn1);
   else
     {
      v.blocked = NK_TRADING_OK;
      v.status = "Mode: Off. No new trades. Click Auto twice to trade.";
      v.warn0_answer = NkWarnLines("", "Cannot switch to Auto: no valid licence: Watch mode only (the licence server could "
                                   "not be reached)", v.warn0, v.warn1);
     }
  }

//--- B54: the engine's name of a code, for its tested record
string EngineNameOf(const string code)
  {
   if(code == "E1L")
      return("range_breakout_london");
   if(code == "E1U")
      return("range_breakout_us");
   if(code == "E2")
      return("order_block");
   if(code == "E3")
      return("supply_demand");
   if(code == "E5")
      return("volume_profile");
   if(code == "E6")
      return("overlap_scalper");
   if(code == "E7")
      return("noise_area");
   if(code == "E8")
      return("index_dip");
   return("");
  }

void Result(NkPanelView &v, const int i, const int trades, const double r, const double net, const double size_pct = 0.0)
  {
   v.cells[i].live_trades = trades;
   v.cells[i].live_r = r;
   v.cells[i].live_net = net;
   if(size_pct > 0)
     {
      v.cells[i].risk_set_pct = 0.5;
      v.cells[i].risk_size_pct = size_pct;
     }
  }

//--- B54: the owner's demo of about 140 USD in the third week of a forward test, every engine on. Gold and BTCUSD
//    trades at the smallest lot carry several times the 0.5% set
void Owner(NkPanelView &v, const bool results)
  {
   Quiet(v);
   v.equity = 131.62;
   v.day_pct = -3.1;
   v.day_limit = 20;
   v.drawdown_pct = 44.5;
   v.status = "Mode: Auto. Waiting for a signal.";
   v.account = "Demo account 12345678 | news: calendar";
   v.forward_since = D'2026.12.10';
   v.now = D'2026.12.24 14:00';
   v.show_results = results;
   for(int i = 0; i < v.pair_count; i++)
     {
      NkPairTested rec;
      v.cells[i].tested = NkPairRecordFor(EngineNameOf(v.cells[i].code), v.cells[i].base, rec);
      v.cells[i].tested_trades = rec.trades;
      v.cells[i].tested_pf = rec.pf;
      v.cells[i].tested_avg_r = rec.avg_r;
      v.cells[i].tested_sd_r = rec.sd_r;
      v.cells[i].tested_verdict = rec.verdict;
     }
   Result(v, 0, 3, 1.2, 4.10, 7.8);       // E1L XAUUSD
   Result(v, 1, 1, -1.0, -0.66);          // E1L EURUSD
   Result(v, 5, 6, -2.3, -9.80, 8.4);     // E1U XAUUSD
   Result(v, 6, 2, 0.7, 1.95, 3.4);       // E1U BTCUSD
   Result(v, 7, 2, 0.5, 1.40, 7.8);       // E2 XAUUSD
   Result(v, 11, 1, 2.0, 1.31);           // E3 XAUUSD
   Result(v, 16, 9, -3.1, -14.20, 7.8);   // E6 XAUUSD
   Result(v, 17, 7, -2.0, -5.10, 3.4);    // E6 BTCUSD
   v.cells[17].paper_trades = 4;
   v.cells[17].paper_r = 0.6;
   v.rows[0] = "No open EA trades.";
   v.warn0 = NkRiskWarning(v);
  }

//--- B55: the same with E7 and E8 on the two indices: 21 pairs, 8 engines. On about 140 USD their smallest lots
//    carry a fifth to a quarter of the account at a usual stop
void Indices(NkPanelView &v, const bool results)
  {
   Owner(v, results);
   Cell(v, "E7", "USTEC", "E7 Noise area", "inside the noise area (25841.2 to 26112.9, VWAP 25990.1)");
   Cell(v, "E8", "USTEC", "E8 Index dip", "no dip: RSI(2) 61.4");
   Cell(v, "E8", "US500", "E8 Index dip", "the rule is in a position", true, 0, 1);
   for(int i = 18; i < v.pair_count; i++)
     {
      NkPairTested rec;
      v.cells[i].tested = NkPairRecordFor(EngineNameOf(v.cells[i].code), v.cells[i].base, rec);
      v.cells[i].tested_trades = rec.trades;
      v.cells[i].tested_pf = rec.pf;
      v.cells[i].tested_avg_r = rec.avg_r;
      v.cells[i].tested_sd_r = rec.sd_r;
      v.cells[i].tested_verdict = rec.verdict;
     }
   Result(v, 18, 2, 1.1, 0.0, 18.4);      // E7 USTEC: the smallest lot carried 18% of 140 USD
   Result(v, 20, 1, 0.9, 0.0, 12.9);      // E8 US500
   v.cells[18].live_net = 3.80;
   v.cells[20].live_net = 2.40;
   v.status = "Mode: Auto. Waiting for a signal.";
   v.warn0 = NkRiskWarning(v);
  }

string Shot(const NkPanelView &v, const string name, const int selected, const int scale)
  {
   CNkPanel *panel = new CNkPanel;
   string result = name + ": the panel could not be created";
   if(panel.BuildPreview(v, selected, 10, 10, scale))
     {
      ChartRedraw(0);
      Sleep(700);
      string file = "NekePreview\\" + name + ".png";
      bool ok = ChartScreenShot(0, file, panel.PixelWidth() + 160, panel.PixelHeight() + 40, ALIGN_LEFT);
      result = StringFormat("%s: %s, %d x %d px, scale %d%s", name, (ok ? "saved" : "NOT saved, error " + IntegerToString(GetLastError())),
                            panel.PixelWidth(), panel.PixelHeight(), scale, (scale == 0 ? " (this screen's DPI)" : ""));
     }
   panel.Teardown(REASON_REMOVE);
   delete panel;
   ChartRedraw(0);
   Sleep(300);
   return(result);
  }

//--- a panel left on the chart (its EA gone without removing it) is found by its caption and deleted whole, and
//    nothing else on the chart is: a line and a label that only look like it stay
string Sweep(const NkPanelView &v)
  {
   CNkPanel *left = new CNkPanel;
   if(!left.BuildPreview(v, -1, 10, 10, 0))
     {
      delete left;
      return("sweep: the panel could not be created");
     }
   ObjectCreate(0, "NekeKeepLine", OBJ_HLINE, 0, 0, SymbolInfoDouble(_Symbol, SYMBOL_BID));
   ObjectCreate(0, "OtherCaption", OBJ_LABEL, 0, 0, 0);
   ObjectSetString(0, "OtherCaption", OBJPROP_TEXT, "Some other tool");
   ChartRedraw(0);
   int before = ObjectsTotal(0, -1, -1);
   int panel = 0;
   for(int i = 0; i < before; i++)
      if(StringFind(ObjectName(0, i, -1, -1), "NekePanel") == 0)
         panel++;
   int removed = NkPanelSweep(0);
   int after = ObjectsTotal(0, -1, -1);
   bool kept = (ObjectFind(0, "NekeKeepLine") >= 0 && ObjectFind(0, "OtherCaption") >= 0);
   int again = NkPanelSweep(0);
   ObjectDelete(0, "NekeKeepLine");
   ObjectDelete(0, "OtherCaption");
   left.Teardown(REASON_REMOVE);
   delete left;
   ChartRedraw(0);
   bool ok = (panel > 20 && removed == panel && after == before - panel && kept && again == 0);
   return(StringFormat("sweep: %s (panel objects %d, removed %d, chart objects %d -> %d, others kept %s, second sweep %d)",
                       (ok ? "ok" : "WRONG"), panel, removed, before, after, (kept ? "yes" : "NO"), again));
  }

void OnStart()
  {
   FolderCreate("NekePreview");
   //--- a plain chart behind the panel: the picture is read for the panel, not for the candles
   ChartSetInteger(0, CHART_SHOW_GRID, false);
   ChartSetInteger(0, CHART_SHOW_ONE_CLICK, false);
   string out = StringFormat("screen DPI %d\r\n", (int)TerminalInfoInteger(TERMINAL_SCREEN_DPI));
   NkPanelView v;
   Quiet(v);
   out += Shot(v, "quiet", -1, 0) + "\r\n";
   out += Shot(v, "quiet-100", -1, 100) + "\r\n";
   out += Shot(v, "quiet-selected", 10, 0) + "\r\n";
   Busy(v);
   out += Shot(v, "busy", 7, 0) + "\r\n";
   out += Shot(v, "busy-auto", -1, 0) + "\r\n";
   Few(v);
   out += Shot(v, "few", -1, 0) + "\r\n";
   Blocked(v, true);
   out += Shot(v, "blocked", -1, 0) + "\r\n";
   Blocked(v, false);
   out += Shot(v, "wrapped", -1, 0) + "\r\n";
   Owner(v, true);
   out += Shot(v, "results", -1, 0) + "\r\n";
   Owner(v, false);
   out += Shot(v, "results-box", 5, 0) + "\r\n";
   Indices(v, false);
   out += Shot(v, "indices", 18, 0) + "\r\n";
   Indices(v, true);
   out += Shot(v, "indices-results", 20, 0) + "\r\n";
   out += Sweep(v) + "\r\n";
   int h = FileOpen("NekePreview\\result.txt", FILE_WRITE | FILE_TXT | FILE_ANSI);
   if(h != INVALID_HANDLE)
     {
      FileWriteString(h, out);
      FileClose(h);
     }
   Print(out);
  }
