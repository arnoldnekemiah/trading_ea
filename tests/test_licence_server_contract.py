"""docs/licence-protocol.md is followed on both sides: what the licence server signs (licence-server/app/
signing.py) is exactly the string the EA rebuilds, and a signature the server makes verifies with the EA's own
check (Licence.mqh, mirrored in tools/licence/rsa_ref.py)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from tools.licence import rsa_ref

SIGNING = Path(__file__).resolve().parents[1] / "licence-server" / "app" / "signing.py"


@pytest.fixture(scope="module")
def signing():
    if not SIGNING.exists():
        pytest.skip("licence-server is not in this checkout")
    spec = importlib.util.spec_from_file_location("licence_server_signing", SIGNING)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_server_signs_the_string_the_ea_rebuilds(signing):
    args = ("ok", "NK-7Q4M-X2PD-9KTA-HC3W", 12345678, "Exness-MT5Real30", 1790000000, 1763400000, "9f2c44d1a07be653")
    assert signing.canonical_string(*args) == rsa_ref.licence_message(*args)
    assert signing.canonical_string(*args) == (
        "v1|ok|NK-7Q4M-X2PD-9KTA-HC3W|12345678|Exness-MT5Real30|1790000000|1763400000|9f2c44d1a07be653"
    )


def test_a_signature_of_the_server_verifies_in_the_ea(signing):
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    signer = signing.Signer(private_key)
    n, r2, n0inv = rsa_ref.key_constants(private_key.public_key().public_numbers().n)
    for status in ("ok", "expired", "revoked", "unknown_key", "login_limit"):
        args = (status, "NK-AAAA-BBBB-CCCC-DDDD", 555, "Broker-Live", 1790000000, 1763400000, "ab" * 8)
        message = signing.canonical_string(*args)
        sig = signer.sign(message)
        assert len(sig) == 512 and sig == sig.lower()
        assert rsa_ref.rsa_verify(n, r2, n0inv, message, sig)
        # an answer replayed for another login, or with another status, does not verify
        assert not rsa_ref.rsa_verify(n, r2, n0inv, message.replace("|555|", "|556|"), sig)
        assert not rsa_ref.rsa_verify(n, r2, n0inv, message.replace(f"|{status}|", "|ok |"), sig)
