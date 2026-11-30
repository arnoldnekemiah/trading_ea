# Licence protocol (direct-sale channel, EA-FR-52 to EA-FR-54)

The EA (`mql5/Include/Neke/Licence.mqh`) and the licence server (`licence-server/`) both follow this document.
A change here is made in both places in the same commit.

## Request

`POST {LicenceServerUrl}/v1/licence/check`, `Content-Type: application/json`

```json
{"key": "NK-7Q4M-X2PD-9KTA-HC3W", "login": 12345678, "server": "Exness-MT5Real30",
 "version": "1.0.0", "nonce": "9f2c44d1a07be653", "demo": false}
```

| Field | Meaning |
|---|---|
| `key` | The customer's licence key from the EA input, cleaned by the EA: upper case, any Unicode dash as `-`, every character outside `A-Z`, `0-9` and `-` dropped |
| `login` | MT5 account login (integer) |
| `server` | MT5 trade server name |
| `version` | EA version |
| `nonce` | 16 lower-case hex characters, fresh for every request |
| `demo` | `true` on a demo account (informational; demo accounts do not need a key and normally never call) |

The request carries no password, no balance, no trades (EA-NFR-7).

## Response

HTTP 200 for every well-formed request:

```json
{"status": "ok", "key": "NK-7Q4M-X2PD-9KTA-HC3W", "login": 12345678, "expires": 1790000000,
 "issued": 1763400000, "nonce": "9f2c44d1a07be653", "sig": "<512 hex characters>"}
```

| `status` | Meaning | EA behaviour |
|---|---|---|
| `ok` | Key valid for this login until `expires` | Entries allowed |
| `expired` | Key known, past its expiry | No new entries; open trades still managed (EA-FR-54) |
| `revoked` | Key revoked by the vendor | Same as expired |
| `unknown_key` | No such key | Same as expired |
| `login_limit` | The key is already bound to its maximum number of logins | Same as expired |

`expires` and `issued` are Unix seconds (UTC). For a status other than `ok`, `expires` is the key's expiry when
known, else 0. HTTP 422 is returned for a malformed request and HTTP 429 when rate-limited; the EA treats any
non-200 answer as "server not reached".

## Signature

`sig` is an RSA-2048 PKCS#1 v1.5 signature with SHA-256, lower-case hex, over the UTF-8 bytes of:

```
v1|<status>|<key>|<login>|<server>|<expires>|<issued>|<nonce>
```

`<key>`, `<login>`, `<server>` and `<nonce>` are the values of the **request**; integers are written in decimal
with no padding. The EA rebuilds this string from its own request and the answer's `status`, `expires` and
`issued`, and verifies `sig` with the public key compiled into it (`Include/Neke/LicenceKey.mqh`, produced by
`tools/licence/gen_mqh.py` from the server's public key). The private key exists only on the licence server.

## Binding

A key allows `max_logins` account logins (default 1). The first check from a new login creates an activation
while the key has a free slot; after that a new login gets `login_limit`. The vendor can remove an activation on
the admin page.

## Cache and offline grace

The EA stores the last `ok` answer with its request nonce in `MQL5/Files/Neke/licence-<login>.dat`. When the
server cannot be reached, a stored answer whose signature verifies, whose `expires` is in the future and whose
`issued` is at most 72 hours old keeps entries allowed. The EA asks the server at start and then every 12 hours.

## When the EA asks again (PRD 16 B38)

| Last result | Next request |
|---|---|
| `ok` | after 12 hours |
| Any other status (`expired`, `revoked`, `unknown_key`, `login_limit`) | after 10 minutes |
| No HTTP answer (connection failed or timed out after 15 seconds) | once more at once, unless the stored answer already allows entries; then after 30 s, 60 s, 120 s, 240 s, 480 s, then every 600 s |
| An HTTP status other than 200, or an answer whose signature or nonce does not verify | the same growing waits, without the immediate second request |
| MetaTrader does not allow the address (error 4014; no request leaves the terminal) | every 30 s |
| The stored answer allows entries while the server is not reached | every 600 s |

## Trial (EA-FR-53)

Demo accounts run without a key and without calling the server. A real account without a valid licence runs in
Watch mode only. The mode the customer chose is kept and returns when the licence is valid (PRD 16 B38).
