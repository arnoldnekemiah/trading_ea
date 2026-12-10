//+------------------------------------------------------------------+
//| Symbols.mqh: our symbol names -> the broker's (EA-FR-50), symbol |
//| specifications and the per-symbol limits the customer set.       |
//+------------------------------------------------------------------+
#ifndef NEKE_SYMBOLS_MQH
#define NEKE_SYMBOLS_MQH

#include "Types.mqh"

#define NK_DAY_S_SYM 86400

//--- a pair whose base is a crypto coin: BTCUSD, ETHUSD, ... (reference: bot/instruments.py is_crypto)
bool NkIsCryptoBase(const string base)
  {
   string codes[] = {"BTC", "ETH", "LTC", "XRP", "BCH", "SOL", "ADA", "DOGE", "DOT", "BNB"};
   string s = base;
   StringToUpper(s);
   for(int i = 0; i < ArraySize(codes); i++)
      if(StringFind(s, codes[i]) == 0)
         return(true);
   return(false);
  }

//--- PRD 16 B55: a US index CFD, by our name. The forex weekend rule does not apply to it, and it holds no currency
bool NkIsIndexBase(const string base)
  {
   return(base == "USTEC" || base == "US500" || base == "US30");
  }

//--- the one crypto pair the EA trades is BTCUSD (owner decision 2026-11-18, PRD section 16 B28); "" when the
//    symbol may be traded, else why not
string NkCryptoRefused(const string base)
  {
   if(!NkIsCryptoBase(base) || base == "BTCUSD")
      return("");
   return(base + ": the EA trades no crypto other than BTCUSD");
  }

//--- "XAUUSD=XAUUSDm, EURUSD=EURUSD.r" -> the broker name for `base`, "" when the list does not name it
string NkMappedName(const string mapping, const string base)
  {
   string items[];
   int n = StringSplit(mapping, ',', items);
   for(int i = 0; i < n; i++)
     {
      string kv[];
      if(StringSplit(items[i], '=', kv) != 2)
         continue;
      string k = kv[0], v = kv[1];
      StringTrimLeft(k);
      StringTrimRight(k);
      StringTrimLeft(v);
      StringTrimRight(v);
      StringToUpper(k);
      if(k == base && StringLen(v) > 0)
         return(v);
     }
   return("");
  }

//--- "XAUUSD=300, EURUSD=15" -> the number for `base`, 0 when the list does not name it
double NkMappedNumber(const string mapping, const string base)
  {
   string v = NkMappedName(mapping, base);
   if(StringLen(v) == 0)
      return(0.0);
   return(StringToDouble(v));
  }

bool NkSymbolUsable(const string name)
  {
   if(!SymbolInfoInteger(name, SYMBOL_EXIST))
      return(false);
   long mode = SymbolInfoInteger(name, SYMBOL_TRADE_MODE);
   return(mode != SYMBOL_TRADE_MODE_DISABLED);
  }

//--- the broker's symbol for our name: the mapping input, the name itself, then a search of the terminal's
//    symbols for the base name with a prefix or suffix (XAUUSDm, XAUUSD.r, #XAUUSD); gold is also "GOLD".
//    "" when nothing fits.
//    B38: a mapped name the broker does not have is not the end: the search runs as it does without a mapping
//    (a preset written for XAUUSDm must start on an account whose gold is XAUUSD or XAUUSDc). The caller sees
//    that the answer differs from the mapping and says so
string NkResolveSymbol(const string base, const string mapping)
  {
   string mapped = NkMappedName(mapping, base);
   if(StringLen(mapped) > 0 && SymbolInfoInteger(mapped, SYMBOL_EXIST))
      return(mapped);
   if(NkSymbolUsable(base))
      return(base);
   string best = "";
   int best_extra = 1000;
   int total = SymbolsTotal(false);
   for(int i = 0; i < total; i++)
     {
      string name = SymbolName(i, false);
      string upper = name;
      StringToUpper(upper);
      int at = StringFind(upper, base);
      bool gold = (base == "XAUUSD" && StringFind(upper, "GOLD") == 0);
      if(at < 0 && !gold)
         continue;
      if(!NkSymbolUsable(name))
         continue;
      int extra = gold ? 50 + StringLen(name) : StringLen(name) - StringLen(base) + (at > 0 ? 10 : 0);
      if(extra < best_extra)
        {
         best_extra = extra;
         best = name;
        }
     }
   return(best);
  }

//--- read a symbol's specification from the terminal
bool NkReadSpec(const string symbol, const string base, NkSpec &spec)
  {
   spec.name = symbol;
   spec.base = base;
   spec.ok = false;
   spec.crypto = NkIsCryptoBase(base);
   spec.index = NkIsIndexBase(base);
   spec.max_spread_points = 0.0;
   spec.deviation_points = 10;
   if(StringLen(symbol) == 0 || !SymbolInfoInteger(symbol, SYMBOL_EXIST))
      return(false);
   SymbolSelect(symbol, true);
   spec.digits = (int)SymbolInfoInteger(symbol, SYMBOL_DIGITS);
   spec.point = SymbolInfoDouble(symbol, SYMBOL_POINT);
   spec.tick_size = SymbolInfoDouble(symbol, SYMBOL_TRADE_TICK_SIZE);
   spec.tick_value = SymbolInfoDouble(symbol, SYMBOL_TRADE_TICK_VALUE_LOSS);
   if(!(spec.tick_value > 0))
      spec.tick_value = SymbolInfoDouble(symbol, SYMBOL_TRADE_TICK_VALUE);
   spec.vol_min = SymbolInfoDouble(symbol, SYMBOL_VOLUME_MIN);
   spec.vol_max = SymbolInfoDouble(symbol, SYMBOL_VOLUME_MAX);
   spec.vol_step = SymbolInfoDouble(symbol, SYMBOL_VOLUME_STEP);
   spec.stops_level = (int)SymbolInfoInteger(symbol, SYMBOL_TRADE_STOPS_LEVEL);
   spec.freeze_level = (int)SymbolInfoInteger(symbol, SYMBOL_TRADE_FREEZE_LEVEL);
   spec.filling_flags = (int)SymbolInfoInteger(symbol, SYMBOL_FILLING_MODE);
   spec.ok = (spec.point > 0 && spec.tick_size > 0 && spec.vol_step > 0);
   return(spec.ok);
  }

//--- the deviation a market order accepts: half the spread cap, at least 10 points (EA-FR-37)
int NkDefaultDeviation(const double max_spread_points)
  {
   if(max_spread_points > 0)
      return((int)MathMax(10, MathRound(max_spread_points / 2.0)));
   return(10);
  }

//--- spread in points, one decimal (reference: bot/risk.py spread_points)
double NkSpreadPoints(const NkTick &tick, const NkSpec &spec)
  {
   if(!(spec.point > 0))
      return(0.0);
   return(NormalizeDouble((tick.ask - tick.bid) / spec.point, 1));
  }

//--- can a new position be opened on the symbol right now: trade mode full and inside a trade session
//    (Entry::Decide step 2)
bool NkTradableNow(const string symbol, const datetime server_now, string &why)
  {
   long mode = SymbolInfoInteger(symbol, SYMBOL_TRADE_MODE);
   if(mode != SYMBOL_TRADE_MODE_FULL)
     {
      why = symbol + " cannot be traded freely on this account (trade mode " + EnumToString((ENUM_SYMBOL_TRADE_MODE)mode) + ")";
      return(false);
     }
   MqlDateTime d;
   TimeToStruct(server_now, d);
   int secs = d.hour * 3600 + d.min * 60 + d.sec;
   bool any_session = false;
   for(int k = 0; k < 10; k++)
     {
      datetime from, to;
      if(!SymbolInfoSessionTrade(symbol, (ENUM_DAY_OF_WEEK)d.day_of_week, k, from, to))
         break;
      any_session = true;
      int a = (int)(from % NK_DAY_S_SYM);
      int b = (int)(to % NK_DAY_S_SYM);
      if(to >= NK_DAY_S_SYM)
         b = NK_DAY_S_SYM;
      if(secs >= a && secs < b)
        {
         why = "";
         return(true);
        }
     }
   why = any_session ? symbol + " market is closed now" : symbol + " has no trade session today";
   return(false);
  }


#endif // NEKE_SYMBOLS_MQH
