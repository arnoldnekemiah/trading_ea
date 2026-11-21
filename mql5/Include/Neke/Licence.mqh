//+------------------------------------------------------------------+
//| Licence.mqh: licence and trial (PRD 7.12, EA-FR-51..54).         |
//| Protocol: docs/licence-protocol.md.                              |
//|                                                                  |
//|  - MQL5 Market build (#define NEKE_MARKET_BUILD before the       |
//|    includes): the Market's own protection is used; this file     |
//|    then contains no WebRequest call at all (EA-FR-51).           |
//|  - Direct-sale build: the customer's key is checked with the     |
//|    licence server over HTTPS; the answer is signed (RSA-2048,    |
//|    SHA-256) and verified here with the public key in             |
//|    LicenceKey.mqh. No DLL: the verification is plain MQL5.       |
//|  - Demo accounts need no key. A real account without a valid     |
//|    licence runs in Watch only (EA-FR-53).                        |
//|  - An expired or revoked licence never closes or abandons open   |
//|    trades: it only stops new entries (EA-FR-54).                 |
//+------------------------------------------------------------------+
#ifndef NEKE_LICENCE_MQH
#define NEKE_LICENCE_MQH

#include "Types.mqh"
#include "LicenceKey.mqh"

#define NK_RSA_LIMBS        64          // 2048 bits in 32-bit limbs, least significant first
#define NK_RSA_BYTES        256
#define NK_LIC_GRACE_S      (72 * 3600) // EA-FR-52: up to 72 hours without reaching the server
#define NK_LIC_RECHECK_S    (12 * 3600)
#define NK_LIC_RETRY_S      600
#define NK_LIC_TIMEOUT_MS   15000       // a licence server that was asleep answers its first request slowly
#define NK_LIC_WARN_DAYS    7

//+------------------------------------------------------------------+
//| RSA-2048 PKCS#1 v1.5 / SHA-256 signature check                   |
//+------------------------------------------------------------------+
int NkHexDigit(const ushort ch)
  {
   if(ch >= '0' && ch <= '9')
      return(ch - '0');
   if(ch >= 'a' && ch <= 'f')
      return(ch - 'a' + 10);
   if(ch >= 'A' && ch <= 'F')
      return(ch - 'A' + 10);
   return(-1);
  }

//--- "0a1b..." -> bytes; false when the text is not hex of exactly `expected` bytes
bool NkHexToBytes(const string hex, const int expected, uchar &out[])
  {
   if(StringLen(hex) != expected * 2)
      return(false);
   ArrayResize(out, expected);
   for(int i = 0; i < expected; i++)
     {
      int hi = NkHexDigit(StringGetCharacter(hex, 2 * i));
      int lo = NkHexDigit(StringGetCharacter(hex, 2 * i + 1));
      if(hi < 0 || lo < 0)
         return(false);
      out[i] = (uchar)(hi * 16 + lo);
     }
   return(true);
  }

//--- 256 big-endian bytes -> 64 limbs, least significant first
void NkBytesToLimbs(const uchar &bytes[], uint &limbs[])
  {
   ArrayResize(limbs, NK_RSA_LIMBS);
   for(int i = 0; i < NK_RSA_LIMBS; i++)
     {
      int at = NK_RSA_BYTES - 4 * (i + 1);
      limbs[i] = ((uint)bytes[at] << 24) | ((uint)bytes[at + 1] << 16) | ((uint)bytes[at + 2] << 8) | (uint)bytes[at + 3];
     }
  }

void NkLimbsToBytes(const uint &limbs[], uchar &bytes[])
  {
   ArrayResize(bytes, NK_RSA_BYTES);
   for(int i = 0; i < NK_RSA_LIMBS; i++)
     {
      int at = NK_RSA_BYTES - 4 * (i + 1);
      bytes[at] = (uchar)((limbs[i] >> 24) & 0xFF);
      bytes[at + 1] = (uchar)((limbs[i] >> 16) & 0xFF);
      bytes[at + 2] = (uchar)((limbs[i] >> 8) & 0xFF);
      bytes[at + 3] = (uchar)(limbs[i] & 0xFF);
     }
  }

//--- Montgomery multiplication (CIOS): out = a * b * R^-1 mod n, with R = 2^2048 and n0inv = -n^-1 mod 2^32.
//    The same steps as tools/licence/rsa_ref.py, which is tested against a standard RSA library.
void NkMontMul(const uint &a[], const uint &b[], const uint &n[], const uint n0inv, uint &out[])
  {
   uint t[];
   ArrayResize(t, NK_RSA_LIMBS + 2);
   ArrayInitialize(t, 0);
   ulong mask = 0xFFFFFFFF;
   for(int i = 0; i < NK_RSA_LIMBS; i++)
     {
      ulong carry = 0;
      ulong bi = (ulong)b[i];
      for(int j = 0; j < NK_RSA_LIMBS; j++)
        {
         ulong cs = (ulong)t[j] + (ulong)a[j] * bi + carry;
         t[j] = (uint)(cs & mask);
         carry = cs >> 32;
        }
      ulong top = (ulong)t[NK_RSA_LIMBS] + carry;
      t[NK_RSA_LIMBS] = (uint)(top & mask);
      t[NK_RSA_LIMBS + 1] = (uint)(top >> 32);
      ulong m = ((ulong)t[0] * (ulong)n0inv) & mask;
      ulong red = (ulong)t[0] + m * (ulong)n[0];
      carry = red >> 32;
      for(int j = 1; j < NK_RSA_LIMBS; j++)
        {
         red = (ulong)t[j] + m * (ulong)n[j] + carry;
         t[j - 1] = (uint)(red & mask);
         carry = red >> 32;
        }
      red = (ulong)t[NK_RSA_LIMBS] + carry;
      t[NK_RSA_LIMBS - 1] = (uint)(red & mask);
      carry = red >> 32;
      t[NK_RSA_LIMBS] = (uint)(((ulong)t[NK_RSA_LIMBS + 1] + carry) & mask);
     }
   //--- one conditional subtraction brings the result under n
   bool ge = (t[NK_RSA_LIMBS] != 0);
   if(!ge)
     {
      ge = true;
      for(int j = NK_RSA_LIMBS - 1; j >= 0; j--)
        {
         if(t[j] == n[j])
            continue;
         ge = (t[j] > n[j]);
         break;
        }
     }
   ArrayResize(out, NK_RSA_LIMBS);
   if(!ge)
     {
      for(int j = 0; j < NK_RSA_LIMBS; j++)
         out[j] = t[j];
      return;
     }
   long borrow = 0;
   for(int j = 0; j < NK_RSA_LIMBS; j++)
     {
      long diff = (long)t[j] - (long)n[j] - borrow;
      if(diff < 0)
        {
         diff += 4294967296;
         borrow = 1;
        }
      else
         borrow = 0;
      out[j] = (uint)(diff & 0xFFFFFFFF);
     }
  }

//--- is `sig_hex` (512 hex characters) a valid signature of `message` under the public key (n, e = 65537)?
//    r2 = R^2 mod n and n0inv come with the key (LicenceKey.mqh).
bool NkRsaVerify(const uint &n[], const uint &r2[], const uint n0inv, const string message, const string sig_hex)
  {
   uchar sig_bytes[];
   if(!NkHexToBytes(sig_hex, NK_RSA_BYTES, sig_bytes))
      return(false);
   uint s[];
   NkBytesToLimbs(sig_bytes, s);
   //--- the signature must be below the modulus
   bool below = false;
   for(int j = NK_RSA_LIMBS - 1; j >= 0; j--)
     {
      if(s[j] == n[j])
         continue;
      below = (s[j] < n[j]);
      break;
     }
   if(!below)
      return(false);
   //--- s^65537 mod n: sixteen squarings and one multiplication, in Montgomery form
   uint sm[], acc[], tmp[];
   NkMontMul(s, r2, n, n0inv, sm);
   ArrayCopy(acc, sm);
   for(int k = 0; k < 16; k++)
     {
      NkMontMul(acc, acc, n, n0inv, tmp);
      ArrayCopy(acc, tmp);
     }
   NkMontMul(acc, sm, n, n0inv, tmp);
   uint one[];
   ArrayResize(one, NK_RSA_LIMBS);
   ArrayInitialize(one, 0);
   one[0] = 1;
   uint plain[];
   NkMontMul(tmp, one, n, n0inv, plain);
   uchar em[];
   NkLimbsToBytes(plain, em);
   //--- the expected block: 00 01 FF..FF 00 DigestInfo(SHA-256) hash
   uchar data[];
   int len = StringToCharArray(message, data, 0, WHOLE_ARRAY, CP_UTF8);
   if(len > 0 && data[len - 1] == 0)
      len--;
   ArrayResize(data, len);
   uchar no_key[];
   uchar hash[];
   if(CryptEncode(CRYPT_HASH_SHA256, data, no_key, hash) != 32)
      return(false);
   const uchar prefix[19] = {0x30, 0x31, 0x30, 0x0d, 0x06, 0x09, 0x60, 0x86, 0x48, 0x01, 0x65, 0x03, 0x04, 0x02, 0x01,
                             0x05, 0x00, 0x04, 0x20
                            };
   int pad_end = NK_RSA_BYTES - 32 - 19 - 1;      // index of the 00 after the FF padding
   int differences = 0;
   for(int i = 0; i < NK_RSA_BYTES; i++)
     {
      uchar want;
      if(i == 0)
         want = 0x00;
      else
         if(i == 1)
            want = 0x01;
         else
            if(i < pad_end)
               want = 0xFF;
            else
               if(i == pad_end)
                  want = 0x00;
               else
                  if(i < pad_end + 1 + 19)
                     want = prefix[i - pad_end - 1];
                  else
                     want = hash[i - pad_end - 1 - 19];
      if(em[i] != want)
         differences++;
     }
   return(differences == 0);
  }

//+------------------------------------------------------------------+
//| A flat JSON object: the value of "name" as text ("" when absent) |
//+------------------------------------------------------------------+
string NkJsonValue(const string json, const string name)
  {
   string key = "\"" + name + "\"";
   int at = StringFind(json, key);
   if(at < 0)
      return("");
   int colon = StringFind(json, ":", at + StringLen(key));
   if(colon < 0)
      return("");
   int i = colon + 1;
   int n = StringLen(json);
   while(i < n && (StringGetCharacter(json, i) == ' ' || StringGetCharacter(json, i) == '\t'))
      i++;
   if(i >= n)
      return("");
   if(StringGetCharacter(json, i) == '"')
     {
      int end = StringFind(json, "\"", i + 1);
      if(end < 0)
         return("");
      return(StringSubstr(json, i + 1, end - i - 1));
     }
   int end = i;
   while(end < n)
     {
      ushort ch = StringGetCharacter(json, end);
      if(ch == ',' || ch == '}' || ch == ' ' || ch == '\r' || ch == '\n')
         break;
      end++;
     }
   return(StringSubstr(json, i, end - i));
  }

//--- the string the server signs (docs/licence-protocol.md)
string NkLicenceMessage(const string status, const string key, const long login, const string server,
                        const long expires, const long issued, const string nonce)
  {
   return("v1|" + status + "|" + key + "|" + IntegerToString(login) + "|" + server + "|" + IntegerToString(expires)
          + "|" + IntegerToString(issued) + "|" + nonce);
  }

//+------------------------------------------------------------------+
//| The licence itself                                               |
//+------------------------------------------------------------------+
class CNkLicence
  {
private:
   string            m_url;
   string            m_key;
   long              m_login;
   string            m_server;
   bool              m_demo;
   bool              m_tester;
   bool              m_licensed;
   string            m_note;
   datetime          m_expires;       // UTC; 0 = not known / not needed
   datetime          m_next_check;    // UTC
   bool              m_warned_expiry;

   string            CacheName(void) const
     {
      return(NK_DIR + "licence-" + IntegerToString(m_login) + ".dat");
     }

   string            NewNonce(void) const
     {
      MathSrand((int)(GetTickCount() ^ (uint)TimeLocal() ^ (uint)m_login));
      string s = "";
      for(int i = 0; i < 4; i++)
         s += StringFormat("%04x", MathRand() & 0xFFFF);
      return(s);
     }

   void              SaveCache(const string status, const long expires, const long issued, const string nonce,
                               const string sig) const
     {
      int h = FileOpen(CacheName(), FILE_WRITE | FILE_TXT | FILE_ANSI);
      if(h == INVALID_HANDLE)
         return;
      FileWriteString(h, "{\"status\":\"" + status + "\",\"key\":\"" + m_key + "\",\"expires\":" + IntegerToString(expires)
                      + ",\"issued\":" + IntegerToString(issued) + ",\"nonce\":\"" + nonce + "\",\"sig\":\"" + sig + "\"}");
      FileClose(h);
     }

   //--- the stored answer keeps entries allowed for up to 72 hours when the server cannot be reached
   bool              CacheValid(const datetime now_utc, datetime &expires)
     {
      int h = FileOpen(CacheName(), FILE_READ | FILE_TXT | FILE_ANSI);
      if(h == INVALID_HANDLE)
         return(false);
      string json = FileReadString(h);
      FileClose(h);
      if(NkJsonValue(json, "status") != "ok" || NkJsonValue(json, "key") != m_key)
         return(false);
      long exp = StringToInteger(NkJsonValue(json, "expires"));
      long issued = StringToInteger(NkJsonValue(json, "issued"));
      string nonce = NkJsonValue(json, "nonce");
      string sig = NkJsonValue(json, "sig");
      string message = NkLicenceMessage("ok", m_key, m_login, m_server, exp, issued, nonce);
      if(!NkRsaVerify(NK_LIC_N, NK_LIC_R2, NK_LIC_N0INV, message, sig))
         return(false);
      if((long)now_utc >= exp)
         return(false);
      if((long)now_utc - issued > NK_LIC_GRACE_S)
         return(false);
      expires = (datetime)exp;
      return(true);
     }

   void              Set(const bool licensed, const string note, const datetime expires, const datetime next_check)
     {
      m_licensed = licensed;
      m_note = note;
      m_expires = expires;
      m_next_check = next_check;
     }

public:
                     CNkLicence(void)
     {
      m_url = "";
      m_key = "";
      m_login = 0;
      m_server = "";
      m_demo = false;
      m_tester = false;
      m_licensed = false;
      m_note = "not checked yet";
      m_expires = 0;
      m_next_check = 0;
      m_warned_expiry = false;
     }

   void              Init(const string url, const string key, const long login, const string server,
                          const bool demo, const bool tester)
     {
      m_url = url;
      StringTrimLeft(m_url);
      StringTrimRight(m_url);
      if(StringLen(m_url) == 0)
         m_url = NK_LIC_DEFAULT_URL;      // the address this build was made for (LicenceKey.mqh)
      while(StringLen(m_url) > 0 && StringGetCharacter(m_url, StringLen(m_url) - 1) == '/')
         m_url = StringSubstr(m_url, 0, StringLen(m_url) - 1);
      m_key = key;
      StringTrimLeft(m_key);
      StringTrimRight(m_key);
      m_login = login;
      m_server = server;
      m_demo = demo;
      m_tester = tester;
      m_next_check = 0;
     }

   bool              Licensed(void) const { return(m_licensed); }
   string            Url(void) const { return(m_url); }
   string            Note(void) const { return(m_note); }
   datetime          Expires(void) const { return(m_expires); }
   bool              Due(const datetime now_utc) const { return(m_next_check == 0 || now_utc >= m_next_check); }

   //--- "licence expiring" once, a week before (EA-FR-45); "" otherwise
   string            ExpiryWarning(const datetime now_utc)
     {
      if(!m_licensed || m_expires == 0 || m_warned_expiry)
         return("");
      long left = (long)m_expires - (long)now_utc;
      if(left > NK_LIC_WARN_DAYS * 86400)
         return("");
      m_warned_expiry = true;
      return(StringFormat("the licence expires on %s UTC", TimeToString(m_expires, TIME_DATE | TIME_MINUTES)));
     }

   //--- check now. Returns true when the answer changed whether entries are allowed.
   bool              Check(const datetime now_utc)
     {
      bool before = m_licensed;
      datetime far = now_utc + 365 * 86400;
      if(m_tester)
        {
         Set(true, "Strategy Tester: no licence needed", 0, far);
         return(before != m_licensed);
        }
#ifdef NEKE_MARKET_BUILD
      Set(true, "MQL5 Market licence", 0, far);
      return(before != m_licensed);
#else
      if(m_demo)
        {
         Set(true, "demo account: no licence key needed", 0, far);
         return(before != m_licensed);
        }
      if(StringLen(m_key) == 0)
        {
         Set(false, "no licence key entered", 0, far);
         return(before != m_licensed);
        }
      if(NK_LIC_KEY_PRESENT == 0)
        {
         Set(false, "this build has no licence public key compiled in", 0, far);
         return(before != m_licensed);
        }
      if(StringLen(m_url) == 0)
        {
         Set(false, "no licence server address", 0, far);
         return(before != m_licensed);
        }
      string nonce = NewNonce();
      string body = "{\"key\":\"" + m_key + "\",\"login\":" + IntegerToString(m_login) + ",\"server\":\"" + m_server
                    + "\",\"version\":\"" + NK_VERSION + "\",\"nonce\":\"" + nonce + "\",\"demo\":false}";
      uchar post[];
      int len = StringToCharArray(body, post, 0, WHOLE_ARRAY, CP_UTF8);
      if(len > 0 && post[len - 1] == 0)
         ArrayResize(post, len - 1);
      uchar answer[];
      string answer_headers;
      ResetLastError();
      int code = WebRequest("POST", m_url + "/v1/licence/check", "Content-Type: application/json\r\n",
                            NK_LIC_TIMEOUT_MS, post, answer, answer_headers);
      int err = GetLastError();
      if(code != 200)
        {
         //--- the server was not reached: the stored answer keeps entries allowed for up to 72 hours.
         //    A code outside 100..599 is not an HTTP status: MetaTrader returns its own code (1001 and up) when
         //    the connection failed or timed out
         string why;
         if(code == -1)
            why = (err == 4014) ? "add " + m_url + " under Tools -> Options -> Expert Advisors -> "
                  "Allow WebRequest for listed URL"
                  : StringFormat("the licence server could not be reached (error %d)", err);
         else
            if(code >= 100 && code <= 599)
               why = StringFormat("the licence server answered HTTP %d", code);
            else
               why = StringFormat("the licence server could not be reached (MetaTrader code %d)", code);
         datetime cached_expiry = 0;
         if(CacheValid(now_utc, cached_expiry))
            Set(true, "licence valid (stored answer; " + why + ")", cached_expiry, now_utc + NK_LIC_RETRY_S);
         else
            Set(false, why + " and there is no stored answer from the last 72 hours", 0, now_utc + NK_LIC_RETRY_S);
         return(before != m_licensed);
        }
      string json = CharArrayToString(answer, 0, WHOLE_ARRAY, CP_UTF8);
      string status = NkJsonValue(json, "status");
      long expires = StringToInteger(NkJsonValue(json, "expires"));
      long issued = StringToInteger(NkJsonValue(json, "issued"));
      string sig = NkJsonValue(json, "sig");
      string message = NkLicenceMessage(status, m_key, m_login, m_server, expires, issued, nonce);
      if(NkJsonValue(json, "nonce") != nonce || !NkRsaVerify(NK_LIC_N, NK_LIC_R2, NK_LIC_N0INV, message, sig))
        {
         Set(false, "the licence server's answer could not be verified", 0, now_utc + NK_LIC_RETRY_S);
         return(before != m_licensed);
        }
      if(status == "ok" && (long)now_utc < expires)
        {
         SaveCache(status, expires, issued, nonce, sig);
         Set(true, StringFormat("licence valid until %s UTC", TimeToString((datetime)expires, TIME_DATE)),
             (datetime)expires, now_utc + NK_LIC_RECHECK_S);
         return(before != m_licensed);
        }
      FileDelete(CacheName());
      string why = "licence not valid (" + status + ")";
      if(status == "ok" || status == "expired")
         why = "the licence has expired";
      else
         if(status == "revoked")
            why = "the licence was revoked";
         else
            if(status == "unknown_key")
               why = "the licence key is not known";
            else
               if(status == "login_limit")
                  why = "the licence is already used on its maximum number of accounts";
      Set(false, why, (datetime)expires, now_utc + NK_LIC_RECHECK_S);
      return(before != m_licensed);
#endif
     }
  };

#endif // NEKE_LICENCE_MQH
