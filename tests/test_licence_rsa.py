"""EA-FR-52: the signature check the EA runs (Licence.mqh, mirrored in tools/licence/rsa_ref.py) accepts what a
standard RSA library signs and refuses everything else. Licence.mqh itself runs the recorded vector in
Test_Licence.mq5."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa

from tools.licence import gen_mqh, rsa_ref

VECTOR = json.loads((Path(__file__).parent / "fixtures" / "licence_vector.json").read_text())


@pytest.fixture(scope="module")
def key():
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


def test_the_recorded_vector_verifies_and_a_changed_message_does_not():
    n, r2, n0inv = VECTOR["n_limbs"], VECTOR["r2_limbs"], VECTOR["n0inv"]
    for message, sig in zip(VECTOR["messages"], VECTOR["signatures"], strict=True):
        assert rsa_ref.rsa_verify(n, r2, n0inv, message, sig)
        assert not rsa_ref.rsa_verify(n, r2, n0inv, message.replace("|ok|", "|OK|") + "x", sig)
    assert not rsa_ref.rsa_verify(n, r2, n0inv, VECTOR["messages"][0], VECTOR["signatures"][1])


def test_fresh_signatures_from_a_standard_library_verify(key):
    n = key.public_key().public_numbers().n
    limbs, r2, n0inv = rsa_ref.key_constants(n)
    for i in range(6):
        message = rsa_ref.licence_message(
            "ok", f"NK-AAAA-BBBB-CCCC-{i:04d}", 1000 + i, "Broker-Server", 1_790_000_000 + i, 1_763_400_000, f"{i:016x}"
        )
        sig = key.sign(message.encode(), padding.PKCS1v15(), hashes.SHA256()).hex()
        assert rsa_ref.rsa_verify(limbs, r2, n0inv, message, sig)
        tampered = sig[:-2] + ("00" if sig[-2:] != "00" else "01")
        assert not rsa_ref.rsa_verify(limbs, r2, n0inv, message, tampered)
        assert not rsa_ref.rsa_verify(limbs, r2, n0inv, message.replace("|ok|", "|expired|"), sig)


def test_a_signature_from_another_key_or_a_malformed_one_is_refused(key):
    other = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    limbs, r2, n0inv = rsa_ref.key_constants(key.public_key().public_numbers().n)
    message = "v1|ok|K|1|S|2|1|00"
    assert not rsa_ref.rsa_verify(
        limbs, r2, n0inv, message, other.sign(message.encode(), padding.PKCS1v15(), hashes.SHA256()).hex()
    )
    assert not rsa_ref.rsa_verify(limbs, r2, n0inv, message, "")
    assert not rsa_ref.rsa_verify(limbs, r2, n0inv, message, "zz" * 256)
    assert not rsa_ref.rsa_verify(limbs, r2, n0inv, message, "ff" * 256)  # not below the modulus
    assert not rsa_ref.rsa_verify(limbs, r2, n0inv, message, "00" * 256)


def test_montgomery_multiplication_is_modular_multiplication(key):
    n = key.public_key().public_numbers().n
    limbs, r2, n0inv = rsa_ref.key_constants(n)
    r_inv = pow(1 << 2048, -1, n)
    for a, b in ((3, 5), (n - 1, n - 1), (n - 2, 1), (0, 12345), (2**2047 + 12345, 2**2040 + 7)):
        got = rsa_ref.from_limbs(rsa_ref.mont_mul(rsa_ref.to_limbs(a % n), rsa_ref.to_limbs(b % n), limbs, n0inv))
        assert got == (a * b * r_inv) % n


def test_the_key_file_holds_the_public_key_and_the_servers_address(key, tmp_path):
    public_pem = tmp_path / "public.pem"
    public_pem.write_bytes(
        key.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
    )
    n = gen_mqh.modulus_from_pem(public_pem)
    text = gen_mqh.render(n, "https://licence.neketrader.io/")
    assert "#define NK_LIC_KEY_PRESENT 1" in text and text.count("0x") == 1 + 64 + 64
    assert '#define NK_LIC_DEFAULT_URL "https://licence.neketrader.io"' in text  # no trailing slash
    private_pem = tmp_path / "private.pem"
    private_pem.write_bytes(
        key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
    )
    with pytest.raises(SystemExit, match="PRIVATE"):
        gen_mqh.modulus_from_pem(private_pem)
    assert "#define NK_LIC_KEY_PRESENT 0" in gen_mqh.placeholder()
    assert '#define NK_LIC_DEFAULT_URL ""' in gen_mqh.placeholder()


@pytest.mark.parametrize(
    "bad",
    [
        "http://licence.neketrader.io",
        "licence.neketrader.io",
        "https://licence.neketrader.io/v1/licence/check",
        "https://licence.example.com",
        "https://licence.your-domain.com",
        "https://",
        "https://bad host",
    ],
)
def test_the_address_must_be_a_real_https_host(bad):
    """MetaTrader matches its WebRequest allow-list on this text: plain https, a host, no path. A placeholder
    address in a build would leave every customer in Watch mode."""
    with pytest.raises(SystemExit):
        gen_mqh.check_url(bad)


def test_the_address_is_kept_as_customers_will_allow_it():
    assert gen_mqh.check_url(" https://licence.neketrader.io/ ") == "https://licence.neketrader.io"
    assert gen_mqh.check_url("https://lic.neketrader.io:8443") == "https://lic.neketrader.io:8443"


def test_the_committed_key_file_is_the_placeholder_or_a_public_key():
    text = gen_mqh.TARGET.read_text()
    assert "BEGIN" not in text and "NK_LIC_KEY_PRESENT" in text and "NK_LIC_DEFAULT_URL" in text
    if "#define NK_LIC_KEY_PRESENT 0" in text:
        assert text == gen_mqh.placeholder()


# ------------------------------------------------------------------ B38: the key as pasted, the waits between tries

LICENCE_MQH = (Path(__file__).parent.parent / "mql5" / "Include" / "Neke" / "Licence.mqh").read_text()


def test_a_pasted_key_reaches_the_server_as_the_server_knows_it():
    want = "NK-7Q4M-X2PD-9KTA-HC3W"
    assert rsa_ref.clean_key(want) == want
    assert rsa_ref.clean_key("  nk-7q4m-x2pd-9kta-hc3w \t\r\n") == want
    # a no-break space, a zero-width space, an en dash, an em dash and a minus sign, as mail programs paste them
    assert rsa_ref.clean_key("\u00a0NK\u20137Q4M\u2014X2PD\u22129KTA-HC3W\u200b") == want
    assert rsa_ref.clean_key('NK-7Q4M-X2PD-9KTA-HC3W"') == want
    assert rsa_ref.clean_key("") == "" and rsa_ref.clean_key(" \u200b ") == ""


def test_the_waits_between_tries_grow_to_ten_minutes():
    assert [rsa_ref.retry_delay(n) for n in range(1, 9)] == [30, 60, 120, 240, 480, 600, 600, 600]
    assert rsa_ref.retry_delay(0) == 30


def test_the_mirror_and_the_ea_use_the_same_numbers():
    """The mirror's constants are the EA's, and the EA cleans the key before anything else uses it."""
    defines = dict(re.findall(r"#define (NK_LIC_\w+)\s+(\d+)\b", LICENCE_MQH))
    assert int(defines["NK_LIC_RETRY_FIRST_S"]) == rsa_ref.RETRY_FIRST_S
    assert int(defines["NK_LIC_RETRY_S"]) == rsa_ref.RETRY_MAX_S
    assert int(defines["NK_LIC_REFUSED_S"]) == 600
    for code in sorted(rsa_ref.DASHES - set(range(0x2010, 0x2016))):
        assert f"0x{code:04X}" in LICENCE_MQH
    assert "ch >= 0x2010 && ch <= 0x2015" in LICENCE_MQH
    assert "m_key = NkCleanLicenceKey(key);" in LICENCE_MQH


def test_a_refusal_is_asked_again_soon_and_a_lost_connection_twice_at_once():
    check = LICENCE_MQH[LICENCE_MQH.index("bool              Check(const datetime now_utc)") :]
    assert "for(int attempt = 0; attempt < 2 && !answered; attempt++)" in check
    assert check.count("WebRequest(") == 1  # one place sends; the loop repeats it
    # only a valid answer waits 12 hours; a refusal waits NK_LIC_REFUSED_S
    assert check.count("NK_LIC_RECHECK_S") == 1 and "now_utc + NK_LIC_REFUSED_S" in check
