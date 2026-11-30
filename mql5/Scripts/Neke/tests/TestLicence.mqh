//+------------------------------------------------------------------+
//| TestLicence.mqh: the signature check of Licence.mqh on a         |
//| recorded RSA-2048 vector made with a standard library            |
//| (EA-FR-52). The same vector as tests/test_licence_rsa.py.        |
//+------------------------------------------------------------------+
#ifndef NEKE_TEST_LICENCE_MQH
#define NEKE_TEST_LICENCE_MQH

#include <Neke\Licence.mqh>
#include "TestKit.mqh"
#include "..\cases\LicenceCases.mqh"

void NkTestLicence(CNkTestKit &t)
  {
   t.Begin("licence");
   int n = ArraySize(NK_LICT_MESSAGE);
   for(int i = 0; i < n; i++)
     {
      string label = "vector " + IntegerToString(i);
      t.Check(NkRsaVerify(NK_LICT_N, NK_LICT_R2, NK_LICT_N0INV, NK_LICT_MESSAGE[i], NK_LICT_SIGNATURE[i]),
              label + ": a genuine signature verifies");
      t.Check(!NkRsaVerify(NK_LICT_N, NK_LICT_R2, NK_LICT_N0INV, NK_LICT_MESSAGE[i] + "x", NK_LICT_SIGNATURE[i]),
              label + ": a changed message is refused");
      string sig = NK_LICT_SIGNATURE[i];
      string last = StringSubstr(sig, StringLen(sig) - 2);
      string tampered = StringSubstr(sig, 0, StringLen(sig) - 2) + (last == "00" ? "01" : "00");
      t.Check(!NkRsaVerify(NK_LICT_N, NK_LICT_R2, NK_LICT_N0INV, NK_LICT_MESSAGE[i], tampered),
              label + ": a changed signature is refused");
     }
   t.Check(!NkRsaVerify(NK_LICT_N, NK_LICT_R2, NK_LICT_N0INV, NK_LICT_MESSAGE[0], NK_LICT_SIGNATURE[1]),
           "another message's signature is refused");
   t.Check(!NkRsaVerify(NK_LICT_N, NK_LICT_R2, NK_LICT_N0INV, NK_LICT_MESSAGE[0], ""), "an empty signature is refused");
   t.Check(!NkRsaVerify(NK_LICT_N, NK_LICT_R2, NK_LICT_N0INV, NK_LICT_MESSAGE[0], "zz"), "a short signature is refused");
   string all_ff = "";
   string all_00 = "";
   for(int i = 0; i < 256; i++)
     {
      all_ff += "ff";
      all_00 += "00";
     }
   t.Check(!NkRsaVerify(NK_LICT_N, NK_LICT_R2, NK_LICT_N0INV, NK_LICT_MESSAGE[0], all_ff),
           "a signature above the modulus is refused");
   t.Check(!NkRsaVerify(NK_LICT_N, NK_LICT_R2, NK_LICT_N0INV, NK_LICT_MESSAGE[0], all_00), "a zero signature is refused");
   //--- the signed string and the JSON reader
   t.EqualS(NkLicenceMessage("ok", "NK-7Q4M-X2PD-9KTA-HC3W", 12345678, "Exness-MT5Real30", 1790000000, 1763400000,
                             "9f2c44d1a07be653"), NK_LICT_MESSAGE[0], "the signed string of the protocol document");
   string json = "{\"status\": \"ok\", \"key\": \"NK-1\", \"login\": 12345678, \"expires\": 1790000000,\"issued\":1763400000, "
                 "\"nonce\": \"9f2c\", \"sig\": \"ab12\"}";
   t.EqualS(NkJsonValue(json, "status"), "ok", "a JSON string value");
   t.EqualS(NkJsonValue(json, "expires"), "1790000000", "a JSON number");
   t.EqualS(NkJsonValue(json, "issued"), "1763400000", "a JSON number without spaces");
   t.EqualS(NkJsonValue(json, "sig"), "ab12", "the last JSON value");
   t.EqualS(NkJsonValue(json, "missing"), "", "an absent JSON key");
   //--- B38: the key as a customer pastes it, and the waits between tries
   string want_key = "NK-7Q4M-X2PD-9KTA-HC3W";
   t.EqualS(NkCleanLicenceKey(want_key), want_key, "a clean key is left as it is");
   t.EqualS(NkCleanLicenceKey("  nk-7q4m-x2pd-9kta-hc3w \t\r\n"), want_key, "a key is trimmed and upper-cased");
   string pasted = ShortToString(0x00A0) + "NK" + ShortToString(0x2013) + "7Q4M" + ShortToString(0x2014) + "X2PD"
                   + ShortToString(0x2212) + "9KTA-HC3W" + ShortToString(0x200B);
   t.EqualS(NkCleanLicenceKey(pasted), want_key, "long dashes become '-' and invisible characters are dropped");
   t.EqualS(NkCleanLicenceKey(" " + ShortToString(0x200B)), "", "nothing but spaces is no key");
   t.EqualS(NkJsonEscape("Broker \"Real\" \\ 1"), "Broker \\\"Real\\\" \\\\ 1", "a server name is escaped for the request");
   int waits[8] = {30, 60, 120, 240, 480, 600, 600, 600};
   for(int i = 0; i < 8; i++)
      t.EqualL(NkLicenceRetryDelay(i + 1), waits[i], "the wait after " + IntegerToString(i + 1) + " failed tries");
   CNkLicence shown;
   shown.Init("", " nk-7q4m-x2pd-9kta-hc3w ", 1, "S", true, false);
   t.EqualS(shown.KeyShown(), "NK-7Q4M-...-HC3W", "the report shows the key in part only");
   //--- B38: the mode the licence allows; the customer's choice comes back, and Off is never left
   t.EqualL(NkLicenceMode(NK_MODE_AUTO, NK_MODE_AUTO, false), NK_MODE_WATCH, "no licence: Auto falls to Watch");
   t.EqualL(NkLicenceMode(NK_MODE_APPROVE, NK_MODE_APPROVE, false), NK_MODE_WATCH, "no licence: Approve falls to Watch");
   t.EqualL(NkLicenceMode(NK_MODE_WATCH, NK_MODE_AUTO, false), NK_MODE_WATCH, "no licence: Watch stays");
   t.EqualL(NkLicenceMode(NK_MODE_OFF, NK_MODE_AUTO, false), NK_MODE_OFF, "no licence: Off stays");
   t.EqualL(NkLicenceMode(NK_MODE_WATCH, NK_MODE_AUTO, true), NK_MODE_AUTO, "licence valid again: back to Auto");
   t.EqualL(NkLicenceMode(NK_MODE_WATCH, NK_MODE_APPROVE, true), NK_MODE_APPROVE, "licence valid again: back to Approve");
   t.EqualL(NkLicenceMode(NK_MODE_WATCH, NK_MODE_WATCH, true), NK_MODE_WATCH, "a Watch the customer chose stays");
   t.EqualL(NkLicenceMode(NK_MODE_OFF, NK_MODE_AUTO, true), NK_MODE_OFF, "Off is never left by the licence");
   t.EqualL(NkLicenceMode(NK_MODE_AUTO, NK_MODE_AUTO, true), NK_MODE_AUTO, "a valid licence changes nothing in Auto");
   //--- the licence states that need no server
   CNkLicence demo;
   demo.Init("", "", 1, "S", true, false);
   demo.Check(1763400000);
   CNkLicence no_key;
   no_key.Init("https://example.invalid", "", 1, "S", false, false);
   no_key.Check(1763400000);
   CNkLicence tester;
   tester.Init("", "", 1, "S", false, true);
   tester.Check(1763400000);
   t.Check(tester.Licensed(), "the Strategy Tester needs no licence");
#ifndef NEKE_MARKET_BUILD
   t.Check(demo.Licensed(), "a demo account needs no key (EA-FR-53)");
   t.Check(!no_key.Licensed(), "a real account without a key is not licensed: Watch only (EA-FR-53)");
   t.Contains(no_key.Note(), "LicenceKey", "the message names the input to fill");
   t.EqualS(no_key.Status(), "no key", "the diagnostics name the state");
#endif
   t.End();
  }

#endif // NEKE_TEST_LICENCE_MQH
