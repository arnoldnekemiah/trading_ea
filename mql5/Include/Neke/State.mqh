//+------------------------------------------------------------------+
//| State.mqh: save and load what must survive a restart (PRD 7.9).  |
//| One binary file per account login, written to a temporary file   |
//| and then renamed (EA-FR-42). It holds the mode, the switches,    |
//| the open trades' own data (initial stop, equity at entry,        |
//| expiry, flags) and the ledger of closed trades, because the      |
//| broker's history does not hold the equity at entry (EA-FR-20).   |
//| A newer version reads an older file (EA-FR-55).                  |
//+------------------------------------------------------------------+
#ifndef NEKE_STATE_MQH
#define NEKE_STATE_MQH

#include "Context.mqh"

#define NK_STATE_MAGIC 0x4E4B5354   // "NKST"
#define NK_STATE_END   0x454E4421   // "END!"

class CNkStateFile
  {
private:
   int               m_h;
   bool              m_bad;

public:
                     CNkStateFile(void) { m_h = INVALID_HANDLE; m_bad = false; }

   bool              OpenWrite(const string name, const int flags)
     {
      m_bad = false;
      m_h = FileOpen(name, FILE_WRITE | FILE_BIN | flags);
      return(m_h != INVALID_HANDLE);
     }

   bool              OpenRead(const string name, const int flags)
     {
      m_bad = false;
      m_h = FileOpen(name, FILE_READ | FILE_BIN | FILE_SHARE_READ | flags);
      return(m_h != INVALID_HANDLE);
     }

   void              Close(void)
     {
      if(m_h != INVALID_HANDLE)
         FileClose(m_h);
      m_h = INVALID_HANDLE;
     }

   bool              Bad(void) const { return(m_bad); }

   void              I(const int v)       { if(FileWriteInteger(m_h, v, INT_VALUE) != 4) m_bad = true; }
   void              L(const long v)      { if(FileWriteLong(m_h, v) != 8) m_bad = true; }
   void              D(const double v)    { if(FileWriteDouble(m_h, v) != 8) m_bad = true; }
   void              B(const bool v)      { I(v ? 1 : 0); }
   void              T(const datetime v)  { L((long)v); }
   void              S(const string v)
     {
      uchar bytes[];
      int n = StringToCharArray(v, bytes, 0, WHOLE_ARRAY, CP_UTF8);
      if(n > 0 && bytes[n - 1] == 0)
         n--;                               // without the terminating zero
      I(n);
      if(n > 0 && FileWriteArray(m_h, bytes, 0, n) != (uint)n)
         m_bad = true;
     }

   int               RI(void)
     {
      if(FileIsEnding(m_h))
        {
         m_bad = true;
         return(0);
        }
      return(FileReadInteger(m_h, INT_VALUE));
     }
   long              RL(void)
     {
      if(FileIsEnding(m_h))
        {
         m_bad = true;
         return(0);
        }
      return(FileReadLong(m_h));
     }
   double            RD(void)
     {
      if(FileIsEnding(m_h))
        {
         m_bad = true;
         return(0.0);
        }
      return(FileReadDouble(m_h));
     }
   bool              RB(void)      { return(RI() != 0); }
   datetime          RT(void)      { return((datetime)RL()); }
   string            RS(void)
     {
      int n = RI();
      if(m_bad || n < 0 || n > 65536)
        {
         m_bad = true;
         return("");
        }
      if(n == 0)
         return("");
      uchar bytes[];
      ArrayResize(bytes, n);
      if(FileReadArray(m_h, bytes, 0, n) != (uint)n)
        {
         m_bad = true;
         return("");
        }
      return(CharArrayToString(bytes, 0, n, CP_UTF8));
     }
  };

string NkStateName(const CNkContext &ctx)
  {
   if(ctx.tester)
      return(NK_DIR + "state-tester.bin");
   return(NK_DIR + "state-" + IntegerToString(ctx.login) + ".bin");
  }

void NkWriteTrade(CNkStateFile &f, const NkTrade &t, const string engine_name)
  {
   f.B(t.paper);
   f.L((long)t.ticket);
   f.L((long)t.position_id);
   f.S(t.signal_id);
   f.S(engine_name);
   f.L(t.magic);
   f.S(t.base);
   f.S(t.symbol);
   f.I(t.side);
   f.D(t.entry);
   f.D(t.requested);
   f.D(t.initial_sl);
   f.D(t.sl);
   f.D(t.tp);
   f.D(t.volume);
   f.D(t.equity_at_entry);
   f.D(t.risk_pct);
   f.T(t.open_time);
   f.T(t.expires);
   f.I(t.tf_seconds);
   f.B(t.stale_checked);
   f.B(t.partial_done);
   f.D(t.partial_price);
   f.T(t.last_m1);
   f.D(t.mfe_r);
   f.D(t.mae_r);
   f.D(t.spread_pts);
   f.D(t.slippage_pts);
   f.B(t.adopted);
   f.S(t.pending_close);
  }

void NkReadTrade(CNkStateFile &f, NkTrade &t, string &engine_name)
  {
   NkTradeClear(t);
   t.paper = f.RB();
   t.ticket = (ulong)f.RL();
   t.position_id = (ulong)f.RL();
   t.signal_id = f.RS();
   engine_name = f.RS();
   t.engine_name = engine_name;
   t.magic = f.RL();
   t.base = f.RS();
   t.symbol = f.RS();
   t.side = f.RI();
   t.entry = f.RD();
   t.requested = f.RD();
   t.initial_sl = f.RD();
   t.sl = f.RD();
   t.tp = f.RD();
   t.volume = f.RD();
   t.equity_at_entry = f.RD();
   t.risk_pct = f.RD();
   t.open_time = f.RT();
   t.expires = f.RT();
   t.tf_seconds = f.RI();
   t.stale_checked = f.RB();
   t.partial_done = f.RB();
   t.partial_price = f.RD();
   t.last_m1 = f.RT();
   t.mfe_r = f.RD();
   t.mae_r = f.RD();
   t.spread_pts = f.RD();
   t.slippage_pts = f.RD();
   t.adopted = f.RB();
   t.pending_close = f.RS();
  }

int NkEngineIndexByName(const CNkContext &ctx, const string name)
  {
   for(int i = 0; i < ctx.engine_count; i++)
      if(ctx.engines[i].name == name)
         return(i);
   return(-1);
  }

//--- write the state file; false when it could not be written (the old file is kept)
bool NkSaveState(CNkContext &ctx)
  {
   string final_name = NkStateName(ctx);
   string tmp_name = final_name + ".tmp";
   CNkStateFile f;
   if(!f.OpenWrite(tmp_name, 0))
     {
      Print(NK_PRODUCT, ": cannot write the state file ", tmp_name, " (error ", GetLastError(), ")");
      return(false);
     }
   f.I(NK_STATE_MAGIC);
   f.I(NK_STATE_VERSION);
   f.S(NK_VERSION);
   f.L(ctx.login);
   f.S(ctx.server);
   f.I((int)ctx.mode);
   f.I((int)ctx.chosen_mode);
   f.S(ctx.off_reason);
   f.I((int)ctx.signal_seq);
   f.L((long)ctx.paper_seq);
   //--- switches
   f.I(ctx.pair_count);
   for(int i = 0; i < ctx.pair_count; i++)
     {
      f.S(ctx.EngineName(ctx.pairs[i].engine));
      f.S(ctx.pairs[i].base);
      f.B(ctx.pairs[i].switch_on);
      f.T(ctx.pairs[i].last_bar);
     }
   //--- open trades
   f.I(ctx.trade_count);
   for(int i = 0; i < ctx.trade_count; i++)
      NkWriteTrade(f, ctx.trades[i], ctx.trades[i].engine_name);
   //--- the ledger; every engine name that occurs is written once (also of engines that are switched off now),
   //    rows point at them
   string names[];
   int n_names = 0;
   int name_of[];
   ArrayResize(name_of, ctx.ledger_count);
   for(int i = 0; i < ctx.ledger_count; i++)
     {
      int at = -1;
      for(int k = n_names - 1; k >= 0 && at < 0; k--)
         if(names[k] == ctx.ledger[i].engine_name)
            at = k;
      if(at < 0)
        {
         ArrayResize(names, n_names + 1);
         names[n_names] = ctx.ledger[i].engine_name;
         at = n_names++;
        }
      name_of[i] = at;
     }
   f.I(n_names);
   for(int i = 0; i < n_names; i++)
      f.S(names[i]);
   f.I(ctx.ledger_count);
   for(int i = 0; i < ctx.ledger_count; i++)
     {
      f.B(ctx.ledger[i].paper);
      f.T(ctx.ledger[i].open_time);
      f.T(ctx.ledger[i].close_time);
      f.I(name_of[i]);
      f.S(ctx.ledger[i].base);
      f.I(ctx.ledger[i].side);
      f.D(ctx.ledger[i].net);
      f.D(ctx.ledger[i].equity_at_entry);
      f.D(ctx.ledger[i].r);
      f.S(ctx.ledger[i].label);
     }
   f.I(NK_STATE_END);
   bool bad = f.Bad();
   f.Close();
   if(bad)
     {
      Print(NK_PRODUCT, ": the state file was not written completely; the previous one is kept");
      FileDelete(tmp_name);
      return(false);
     }
   ResetLastError();
   if(!FileMove(tmp_name, 0, final_name, FILE_REWRITE))
     {
      Print(NK_PRODUCT, ": cannot replace the state file (error ", GetLastError(), ")");
      return(false);
     }
   ctx.dirty = false;
   return(true);
  }

#define NK_STATE_LOADED    1
#define NK_STATE_NONE      0
#define NK_STATE_UNUSABLE  (-1)

//--- read the state file into the context. NK_STATE_LOADED; NK_STATE_NONE when there is no file (a first
//    start); NK_STATE_UNUSABLE when a file exists and cannot be used: the caller keeps it aside and never
//    overwrites it. Open positions are matched with their saved state afterwards (EA-FR-40).
int NkLoadState(CNkContext &ctx, string &note)
  {
   note = "";
   string name = NkStateName(ctx);
   if(!FileIsExist(name))
     {
      note = "no saved state: first start on this account";
      return(NK_STATE_NONE);
     }
   CNkStateFile f;
   if(!f.OpenRead(name, 0))
     {
      note = "the state file could not be opened";
      return(NK_STATE_UNUSABLE);
     }
   if(f.RI() != NK_STATE_MAGIC)
     {
      f.Close();
      note = "the state file is not a " + NK_PRODUCT + " state file";
      return(NK_STATE_UNUSABLE);
     }
   int version = f.RI();
   if(version < 1 || version > NK_STATE_VERSION)
     {
      f.Close();
      note = StringFormat("the state file was written by a newer version (format %d)", version);
      return(NK_STATE_UNUSABLE);
     }
   string written_by = f.RS();
   long login = f.RL();
   string server = f.RS();
   if(!ctx.tester && (login != ctx.login || server != ctx.server))
     {
      f.Close();
      note = "the state file belongs to another account (" + IntegerToString(login) + " on " + server + ")";
      return(NK_STATE_UNUSABLE);
     }
   ENUM_NK_MODE mode = (ENUM_NK_MODE)f.RI();
   ENUM_NK_MODE chosen = (ENUM_NK_MODE)f.RI();
   string off_reason = f.RS();
   uint seq = (uint)f.RI();
   ulong paper_seq = (ulong)f.RL();
   //--- switches
   int n_pairs = f.RI();
   if(f.Bad() || n_pairs < 0 || n_pairs > 1000)
     {
      f.Close();
      note = "the state file is damaged (switches)";
      return(NK_STATE_UNUSABLE);
     }
   for(int i = 0; i < n_pairs; i++)
     {
      string engine_name = f.RS();
      string base = f.RS();
      bool on = f.RB();
      datetime last_bar = f.RT();
      int engine = NkEngineIndexByName(ctx, engine_name);
      int pair = (engine >= 0) ? ctx.FindPair(engine, base) : -1;
      if(pair >= 0)
        {
         ctx.pairs[pair].switch_on = on;
         ctx.pairs[pair].last_bar = last_bar;      // a bar already evaluated is not evaluated again
        }
     }
   //--- open trades
   int n_trades = f.RI();
   if(f.Bad() || n_trades < 0 || n_trades > 10000)
     {
      f.Close();
      note = "the state file is damaged (trades)";
      return(NK_STATE_UNUSABLE);
     }
   NkTrade loaded[];
   ArrayResize(loaded, n_trades);
   for(int i = 0; i < n_trades; i++)
     {
      string engine_name;
      NkReadTrade(f, loaded[i], engine_name);
      loaded[i].engine = NkEngineIndexByName(ctx, engine_name);
     }
   //--- ledger
   int n_names = f.RI();
   if(f.Bad() || n_names < 0 || n_names > 1000)
     {
      f.Close();
      note = "the state file is damaged (engines)";
      return(NK_STATE_UNUSABLE);
     }
   int map[];
   string table[];
   ArrayResize(map, n_names);
   ArrayResize(table, n_names);
   for(int i = 0; i < n_names; i++)
     {
      table[i] = f.RS();
      map[i] = NkEngineIndexByName(ctx, table[i]);
     }
   int n_ledger = f.RI();
   if(f.Bad() || n_ledger < 0 || n_ledger > 5000000)
     {
      f.Close();
      note = "the state file is damaged (ledger)";
      return(NK_STATE_UNUSABLE);
     }
   NkClosed ledger[];
   ArrayResize(ledger, n_ledger);
   for(int i = 0; i < n_ledger; i++)
     {
      ledger[i].paper = f.RB();
      ledger[i].open_time = f.RT();
      ledger[i].close_time = f.RT();
      int e = f.RI();
      ledger[i].engine = (e >= 0 && e < n_names) ? map[e] : -1;
      ledger[i].engine_name = (e >= 0 && e < n_names) ? table[e] : "";
      ledger[i].base = f.RS();
      ledger[i].side = f.RI();
      ledger[i].net = f.RD();
      ledger[i].equity_at_entry = f.RD();
      ledger[i].r = f.RD();
      ledger[i].label = f.RS();
     }
   int end_mark = f.RI();
   bool bad = f.Bad() || end_mark != NK_STATE_END;
   f.Close();
   if(bad)
     {
      note = "the state file is damaged (it ends early); starting clean";
      return(NK_STATE_UNUSABLE);
     }
   //--- all read: take it over
   ctx.mode = mode;
   ctx.chosen_mode = chosen;
   ctx.off_reason = off_reason;
   ctx.signal_seq = seq;
   ctx.paper_seq = paper_seq;
   ctx.trade_count = 0;
   ArrayResize(ctx.trades, 0);
   for(int i = 0; i < n_trades; i++)
      ctx.AddTrade(loaded[i]);
   ctx.ledger_count = n_ledger;
   ArrayResize(ctx.ledger, n_ledger, 256);
   for(int i = 0; i < n_ledger; i++)
      ctx.ledger[i] = ledger[i];
   ctx.dirty = false;
   note = StringFormat("state loaded (written by %s): %d open trade(s), %d closed", written_by, n_trades, n_ledger);
   return(NK_STATE_LOADED);
  }

//--- keep an unusable state file aside under another name; returns that name ("" when it could not be moved)
string NkSetStateAside(const CNkContext &ctx, const datetime now_utc)
  {
   string name = NkStateName(ctx);
   string aside = name + ".bad-" + IntegerToString((long)now_utc);
   if(!FileIsExist(name))
      return("");
   if(!FileMove(name, 0, aside, FILE_REWRITE))
      return("");
   return(aside);
  }

#endif // NEKE_STATE_MQH
