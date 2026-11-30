"""Line-by-line Python mirror of the RSA signature check in mql5/Include/Neke/Licence.mqh (NkMontMul,
NkRsaVerify), and the constants a public key needs in LicenceKey.mqh.

The mirror works on 32-bit limbs exactly as the MQL5 code does (every intermediate masked to 64 bits), and is
tested against the `cryptography` library, so the algorithm the EA runs is a checked one.
"""

from __future__ import annotations

import hashlib

LIMBS = 64
BYTES = 256
MASK32 = 0xFFFFFFFF
MASK64 = 0xFFFFFFFFFFFFFFFF
SHA256_PREFIX = bytes(
    [0x30, 0x31, 0x30, 0x0D, 0x06, 0x09, 0x60, 0x86, 0x48, 0x01, 0x65, 0x03, 0x04, 0x02, 0x01, 0x05, 0x00, 0x04, 0x20]
)


def to_limbs(value: int) -> list[int]:
    """Least significant limb first."""
    return [(value >> (32 * i)) & MASK32 for i in range(LIMBS)]


def from_limbs(limbs: list[int]) -> int:
    return sum(v << (32 * i) for i, v in enumerate(limbs))


def key_constants(n: int) -> tuple[list[int], list[int], int]:
    """(n as limbs, R^2 mod n as limbs, -n^-1 mod 2^32) for a 2048-bit modulus, R = 2^2048."""
    if n.bit_length() != 2048 or n % 2 == 0:
        raise ValueError("the licence key must be an RSA-2048 public key")
    r2 = pow(1 << 2048, 2, n)
    n0inv = (-pow(n, -1, 1 << 32)) % (1 << 32)
    return to_limbs(n), to_limbs(r2), n0inv


def bytes_to_limbs(data: bytes) -> list[int]:
    limbs = [0] * LIMBS
    for i in range(LIMBS):
        at = BYTES - 4 * (i + 1)
        limbs[i] = (data[at] << 24) | (data[at + 1] << 16) | (data[at + 2] << 8) | data[at + 3]
    return limbs


def limbs_to_bytes(limbs: list[int]) -> bytes:
    out = bytearray(BYTES)
    for i in range(LIMBS):
        at = BYTES - 4 * (i + 1)
        out[at] = (limbs[i] >> 24) & 0xFF
        out[at + 1] = (limbs[i] >> 16) & 0xFF
        out[at + 2] = (limbs[i] >> 8) & 0xFF
        out[at + 3] = limbs[i] & 0xFF
    return bytes(out)


def mont_mul(a: list[int], b: list[int], n: list[int], n0inv: int) -> list[int]:
    """NkMontMul: a * b * R^-1 mod n (CIOS). Every 64-bit intermediate is checked not to overflow."""
    t = [0] * (LIMBS + 2)
    for i in range(LIMBS):
        carry = 0
        bi = b[i]
        for j in range(LIMBS):
            cs = t[j] + a[j] * bi + carry
            assert cs <= MASK64
            t[j] = cs & MASK32
            carry = cs >> 32
        top = t[LIMBS] + carry
        t[LIMBS] = top & MASK32
        t[LIMBS + 1] = top >> 32
        m = (t[0] * n0inv) & MASK32
        red = t[0] + m * n[0]
        assert red <= MASK64
        carry = red >> 32
        for j in range(1, LIMBS):
            red = t[j] + m * n[j] + carry
            assert red <= MASK64
            t[j - 1] = red & MASK32
            carry = red >> 32
        red = t[LIMBS] + carry
        t[LIMBS - 1] = red & MASK32
        carry = red >> 32
        t[LIMBS] = (t[LIMBS + 1] + carry) & MASK32
    ge = t[LIMBS] != 0
    if not ge:
        ge = True
        for j in range(LIMBS - 1, -1, -1):
            if t[j] == n[j]:
                continue
            ge = t[j] > n[j]
            break
    if not ge:
        return t[:LIMBS]
    out = [0] * LIMBS
    borrow = 0
    for j in range(LIMBS):
        diff = t[j] - n[j] - borrow
        if diff < 0:
            diff += 4294967296
            borrow = 1
        else:
            borrow = 0
        out[j] = diff & MASK32
    return out


def rsa_verify(n: list[int], r2: list[int], n0inv: int, message: str, sig_hex: str) -> bool:
    """NkRsaVerify: RSA-2048, e = 65537, PKCS#1 v1.5 with SHA-256."""
    if len(sig_hex) != BYTES * 2:
        return False
    try:
        sig = bytes.fromhex(sig_hex)
    except ValueError:
        return False
    s = bytes_to_limbs(sig)
    below = False
    for j in range(LIMBS - 1, -1, -1):
        if s[j] == n[j]:
            continue
        below = s[j] < n[j]
        break
    if not below:
        return False
    sm = mont_mul(s, r2, n, n0inv)
    acc = list(sm)
    for _ in range(16):
        acc = mont_mul(acc, acc, n, n0inv)
    tmp = mont_mul(acc, sm, n, n0inv)
    one = [0] * LIMBS
    one[0] = 1
    em = limbs_to_bytes(mont_mul(tmp, one, n, n0inv))
    digest = hashlib.sha256(message.encode("utf-8")).digest()
    pad_end = BYTES - 32 - 19 - 1
    differences = 0
    for i in range(BYTES):
        if i == 0:
            want = 0x00
        elif i == 1:
            want = 0x01
        elif i < pad_end:
            want = 0xFF
        elif i == pad_end:
            want = 0x00
        elif i < pad_end + 1 + 19:
            want = SHA256_PREFIX[i - pad_end - 1]
        else:
            want = digest[i - pad_end - 1 - 19]
        if em[i] != want:
            differences += 1
    return differences == 0


def licence_message(status: str, key: str, login: int, server: str, expires: int, issued: int, nonce: str) -> str:
    """The string the licence server signs (docs/licence-protocol.md)."""
    return f"v1|{status}|{key}|{login}|{server}|{expires}|{issued}|{nonce}"


# --- B38: the two pure helpers of the licence check that are not cryptography, mirrored like the rest

DASHES = {*range(0x2010, 0x2016), 0x2212, 0xFE58, 0xFE63, 0xFF0D}
RETRY_FIRST_S = 30
RETRY_MAX_S = 600


def clean_key(raw: str) -> str:
    """NkCleanLicenceKey: upper case, any Unicode dash is "-", every other character outside A-Z, 0-9 and "-" is
    dropped (a key pasted from a mail can carry an invisible space or a long dash)."""
    out = ""
    for ch in raw.upper():
        if ord(ch) in DASHES:
            ch = "-"
        if "A" <= ch <= "Z" or "0" <= ch <= "9" or ch == "-":
            out += ch
    return out


def retry_delay(failures: int) -> int:
    """NkLicenceRetryDelay: seconds until the next try after `failures` checks in a row got no usable answer."""
    delay = RETRY_FIRST_S
    i = 1
    while i < failures and delay < RETRY_MAX_S:
        delay *= 2
        i += 1
    return min(delay, RETRY_MAX_S)
