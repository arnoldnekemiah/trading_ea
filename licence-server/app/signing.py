"""The signature of docs/licence-protocol.md: RSA-2048, PKCS#1 v1.5, SHA-256, lower-case hex."""

from __future__ import annotations

from pathlib import Path

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa

KEY_BITS = 2048
PUBLIC_EXPONENT = 65537


def canonical_string(status: str, key: str, login: int, server: str, expires: int, issued: int, nonce: str) -> str:
    """The exact string that is signed. key, login, server and nonce are the values of the request."""
    return f"v1|{status}|{key}|{login}|{server}|{expires}|{issued}|{nonce}"


class Signer:
    def __init__(self, private_key: rsa.RSAPrivateKey) -> None:
        if private_key.key_size != KEY_BITS:
            raise ValueError(f"The licence key must be RSA-{KEY_BITS}, got RSA-{private_key.key_size}")
        self._private_key = private_key

    @classmethod
    def from_pem_file(cls, path: Path) -> Signer:
        try:
            pem = path.read_bytes()
        except OSError as exc:
            raise RuntimeError(f"Cannot read the private key file {path}: {exc.strerror}") from None
        try:
            private_key = serialization.load_pem_private_key(pem, password=None)
        except (ValueError, TypeError):
            raise RuntimeError(f"{path} is not an unencrypted PEM private key") from None
        if not isinstance(private_key, rsa.RSAPrivateKey):
            raise RuntimeError(f"{path} is not an RSA private key")
        return cls(private_key)

    def sign(self, message: str) -> str:
        signature = self._private_key.sign(message.encode("utf-8"), padding.PKCS1v15(), hashes.SHA256())
        return signature.hex()
