"""Helpers shared by the tests: request bodies and signature verification as the EA does it."""

from __future__ import annotations

from typing import Any

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from fastapi.testclient import TestClient

ADMIN = ("admin", "correct horse battery staple")
SERVER = "Exness-MT5Real30"
NONCE = "9f2c44d1a07be653"


def check_body(key: str, login: int = 12345678, **overrides: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "key": key,
        "login": login,
        "server": SERVER,
        "version": "1.0.0",
        "nonce": NONCE,
        "demo": False,
    }
    body.update(overrides)
    return body


def post_check(client: TestClient, key: str, login: int = 12345678, **overrides: Any) -> dict[str, Any]:
    response = client.post("/v1/licence/check", json=check_body(key, login, **overrides))
    assert response.status_code == 200, response.text
    return response.json()


def signed_string(request: dict[str, Any], answer: dict[str, Any]) -> bytes:
    """Rebuilt the way the EA does it: its own request plus the answer's status, expires and issued."""
    return (
        f"v1|{answer['status']}|{request['key']}|{request['login']}|{request['server']}"
        f"|{answer['expires']}|{answer['issued']}|{request['nonce']}"
    ).encode()


def verify_signature(public_key: rsa.RSAPublicKey, request: dict[str, Any], answer: dict[str, Any]) -> None:
    """Raises cryptography.exceptions.InvalidSignature if the answer was not signed for this request."""
    public_key.verify(bytes.fromhex(answer["sig"]), signed_string(request, answer), padding.PKCS1v15(), hashes.SHA256())
