"""The key pair tool (python -m app.keys), the signer's key loading and licence key generation."""

from __future__ import annotations

import stat
import subprocess
import sys
from pathlib import Path

import pytest
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa

from app import keys
from app.config import Settings
from app.service import KEY_ALPHABET, generate_licence_key
from app.signing import Signer

ROOT = Path(__file__).resolve().parent.parent


def test_generate_writes_a_matching_rsa_2048_pair(tmp_path: Path) -> None:
    out = tmp_path / "new" / "dir"
    assert keys.main(["generate", "--out", str(out)]) == 0

    private_pem = (out / "private.pem").read_bytes()
    public_pem = (out / "public.pem").read_bytes()
    assert private_pem.startswith(b"-----BEGIN PRIVATE KEY-----")
    assert public_pem.startswith(b"-----BEGIN PUBLIC KEY-----")

    private_key = serialization.load_pem_private_key(private_pem, password=None)
    public_key = serialization.load_pem_public_key(public_pem)
    assert isinstance(private_key, rsa.RSAPrivateKey)
    assert isinstance(public_key, rsa.RSAPublicKey)
    assert private_key.key_size == 2048
    assert public_key.public_numbers().e == 65537
    assert public_key.public_numbers() == private_key.public_key().public_numbers()
    assert stat.S_IMODE((out / "private.pem").stat().st_mode) == 0o600

    # What the server signs with the private file verifies with the public file.
    signature = bytes.fromhex(Signer.from_pem_file(out / "private.pem").sign("v1|ok|test"))
    public_key.verify(signature, b"v1|ok|test", padding.PKCS1v15(), hashes.SHA256())


@pytest.mark.parametrize("existing", ["private.pem", "public.pem"])
def test_generate_refuses_to_overwrite(tmp_path: Path, capsys: pytest.CaptureFixture[str], existing: str) -> None:
    (tmp_path / existing).write_text("keep me")

    assert keys.main(["generate", "--out", str(tmp_path)]) == 1

    assert "Refusing to overwrite" in capsys.readouterr().err
    assert (tmp_path / existing).read_text() == "keep me"
    assert sorted(path.name for path in tmp_path.iterdir()) == [existing]


def test_generate_twice_keeps_the_first_pair(tmp_path: Path) -> None:
    assert keys.main(["generate", "--out", str(tmp_path)]) == 0
    first = (tmp_path / "private.pem").read_bytes()
    assert keys.main(["generate", "--out", str(tmp_path)]) == 1
    assert (tmp_path / "private.pem").read_bytes() == first


def test_module_runs_from_the_command_line(tmp_path: Path) -> None:
    command = [sys.executable, "-m", "app.keys", "generate", "--out", str(tmp_path)]
    first = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
    assert first.returncode == 0, first.stderr
    assert (tmp_path / "private.pem").is_file() and (tmp_path / "public.pem").is_file()

    second = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
    assert second.returncode == 1
    assert "Refusing to overwrite" in second.stderr


def test_signer_reports_a_missing_or_wrong_key_file(tmp_path: Path) -> None:
    with pytest.raises(RuntimeError, match="Cannot read the private key file"):
        Signer.from_pem_file(tmp_path / "absent.pem")

    garbage = tmp_path / "garbage.pem"
    garbage.write_text("not a key")
    with pytest.raises(RuntimeError, match="not an unencrypted PEM private key"):
        Signer.from_pem_file(garbage)


def test_signer_insists_on_rsa_2048() -> None:
    with pytest.raises(ValueError, match="RSA-2048"):
        Signer(rsa.generate_private_key(public_exponent=65537, key_size=1024))


def test_licence_keys_use_the_unambiguous_alphabet() -> None:
    assert not set("01ILO") & set(KEY_ALPHABET)
    generated = {generate_licence_key() for _ in range(200)}
    assert len(generated) == 200
    for key in generated:
        prefix, *groups = key.split("-")
        assert prefix == "NK"
        assert [len(group) for group in groups] == [4, 4, 4, 4]
        assert set("".join(groups)) <= set(KEY_ALPHABET)


def test_settings_come_from_the_environment() -> None:
    settings = Settings.from_env(
        {
            "DATABASE_URL": "postgresql+psycopg://u:p@db/licence",
            "LICENCE_PRIVATE_KEY_FILE": "/run/secrets/licence/private.pem",
            "ADMIN_PASSWORD": "s3cret",
        }
    )
    assert settings.private_key_file == Path("/run/secrets/licence/private.pem")
    assert (settings.admin_username, settings.admin_password, settings.rate_limit_per_minute) == ("admin", "s3cret", 30)
    assert "s3cret" not in repr(settings) and "u:p@" not in repr(settings)

    base = {"DATABASE_URL": "sqlite://", "LICENCE_PRIVATE_KEY_FILE": "k.pem"}
    assert Settings.from_env(base).admin_password == ""
    assert Settings.from_env(base | {"ADMIN_PASSWORD": "   "}).admin_password == ""  # blank counts as not set
    with pytest.raises(RuntimeError, match="LICENCE_PRIVATE_KEY_FILE"):
        Settings.from_env({"DATABASE_URL": "sqlite://"})
    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        Settings.from_env({"LICENCE_PRIVATE_KEY_FILE": "k.pem"})
