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
#endif
   t.End();
  }

#endif // NEKE_TEST_LICENCE_MQH
