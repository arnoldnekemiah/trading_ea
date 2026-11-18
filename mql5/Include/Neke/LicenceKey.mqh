//+------------------------------------------------------------------+
//| LicenceKey.mqh: the licence server's PUBLIC key and address,     |
//| compiled into the direct-sale build (EA-FR-52,                   |
//| docs/licence-protocol.md).                                       |
//|                                                                  |
//| This file is the placeholder: no key. A build made with it       |
//| cannot verify any licence, so on a real account it runs in       |
//| Watch only. To make a sellable build, generate the file from     |
//| the server's public key and address:                             |
//|                                                                  |
//|   .venv/bin/python -m tools.licence.gen_mqh public.pem \         |
//|       --url https://licence.your-domain.com                      |
//|                                                                  |
//| Only the public key belongs here. The private key never leaves   |
//| the licence server and is never committed.                       |
//+------------------------------------------------------------------+
#ifndef NEKE_LICENCE_KEY_MQH
#define NEKE_LICENCE_KEY_MQH

#define NK_LIC_KEY_PRESENT 0
#define NK_LIC_KEY_ID      "none"
#define NK_LIC_DEFAULT_URL ""

const uint NK_LIC_N0INV = 0;
const uint NK_LIC_N[64] = {0};
const uint NK_LIC_R2[64] = {0};

#endif // NEKE_LICENCE_KEY_MQH
