"""POST /v1/licence/check against docs/licence-protocol.md."""

from __future__ import annotations

import re
import time
from collections.abc import Callable
from dataclasses import replace
from typing import Any

import pytest
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings
from app.main import create_app
from app.models import Activation, Check, Licence
from app.signing import canonical_string
from tests.helpers import NONCE, SERVER, check_body, post_check, verify_signature

MakeLicence = Callable[..., str]
Db = sessionmaker[Session]


def _expiry(db: Db, key: str) -> int:
    with db() as session:
        licence = session.scalars(select(Licence).where(Licence.key == key)).one()
        return int(licence.expires_at.timestamp())


def _count(db: Db, model: type) -> int:
    with db() as session:
        return session.scalar(select(func.count()).select_from(model)) or 0


# --- statuses ---------------------------------------------------------------------------------------------------


def test_ok_answer_has_the_protocol_fields(client: TestClient, db: Db, make_licence: MakeLicence) -> None:
    key = make_licence(days=30)
    before = int(time.time())
    answer = post_check(client, key, login=12345678)
    after = int(time.time())

    assert set(answer) == {"status", "key", "login", "expires", "issued", "nonce", "sig"}
    assert answer["status"] == "ok"
    assert answer["key"] == key
    assert answer["login"] == 12345678
    assert answer["nonce"] == NONCE
    assert answer["expires"] == _expiry(db, key)
    assert answer["expires"] > after
    assert before <= answer["issued"] <= after
    assert re.fullmatch(r"[0-9a-f]{512}", answer["sig"])


def test_expired_key(client: TestClient, db: Db, make_licence: MakeLicence) -> None:
    key = make_licence(days=-1)
    answer = post_check(client, key)
    assert answer["status"] == "expired"
    assert answer["expires"] == _expiry(db, key)
    assert answer["expires"] < answer["issued"]


def test_revoked_key(client: TestClient, db: Db, make_licence: MakeLicence) -> None:
    key = make_licence(days=30, revoked=True)
    answer = post_check(client, key)
    assert answer["status"] == "revoked"
    assert answer["expires"] == _expiry(db, key)


def test_unknown_key_has_expires_zero(client: TestClient) -> None:
    answer = post_check(client, "NK-AAAA-BBBB-CCCC-DDDD")
    assert answer["status"] == "unknown_key"
    assert answer["expires"] == 0
    assert answer["key"] == "NK-AAAA-BBBB-CCCC-DDDD"


def test_login_limit(client: TestClient, db: Db, make_licence: MakeLicence) -> None:
    key = make_licence(max_logins=1)
    assert post_check(client, key, login=111)["status"] == "ok"
    answer = post_check(client, key, login=222)
    assert answer["status"] == "login_limit"
    assert answer["expires"] == _expiry(db, key)
    assert answer["login"] == 222


def test_expired_and_revoked_keys_do_not_bind_a_login(client: TestClient, db: Db, make_licence: MakeLicence) -> None:
    post_check(client, make_licence(days=-1))
    post_check(client, make_licence(revoked=True))
    post_check(client, "NK-AAAA-BBBB-CCCC-DDDD")
    assert _count(db, Activation) == 0


# --- binding ----------------------------------------------------------------------------------------------------


def test_first_login_takes_the_slot_second_is_refused_first_stays_ok(
    client: TestClient, db: Db, make_licence: MakeLicence
) -> None:
    key = make_licence(max_logins=1)
    assert post_check(client, key, login=111)["status"] == "ok"
    assert post_check(client, key, login=222)["status"] == "login_limit"
    assert post_check(client, key, login=111)["status"] == "ok"

    with db() as session:
        activations = session.scalars(select(Activation)).all()
        assert [(a.login, a.server) for a in activations] == [(111, SERVER)]
        assert activations[0].first_seen.tzinfo is not None
        assert activations[0].last_seen >= activations[0].first_seen


def test_max_logins_two_allows_two_logins_and_refuses_the_third(client: TestClient, make_licence: MakeLicence) -> None:
    key = make_licence(max_logins=2)
    assert post_check(client, key, login=111)["status"] == "ok"
    assert post_check(client, key, login=222)["status"] == "ok"
    assert post_check(client, key, login=333)["status"] == "login_limit"
    assert post_check(client, key, login=222)["status"] == "ok"


def test_a_bound_login_may_change_trade_server(client: TestClient, db: Db, make_licence: MakeLicence) -> None:
    key = make_licence(max_logins=1)
    assert post_check(client, key, login=111)["status"] == "ok"
    assert post_check(client, key, login=111, server="Exness-MT5Real31")["status"] == "ok"
    with db() as session:
        assert [a.server for a in session.scalars(select(Activation))] == ["Exness-MT5Real31"]


def test_demo_flag_does_not_bypass_the_binding(client: TestClient, make_licence: MakeLicence) -> None:
    # The flag is not signed, so it must never change the answer.
    key = make_licence(max_logins=1)
    assert post_check(client, key, login=111)["status"] == "ok"
    assert post_check(client, key, login=222, demo=True)["status"] == "login_limit"


def test_key_is_matched_ignoring_case_and_spaces_but_echoed_and_signed_as_sent(
    client: TestClient, public_key: rsa.RSAPublicKey, make_licence: MakeLicence
) -> None:
    key = make_licence()
    as_typed = f" {key.lower()} "
    request = check_body(as_typed)
    answer = client.post("/v1/licence/check", json=request).json()
    assert answer["status"] == "ok"
    assert answer["key"] == as_typed
    verify_signature(public_key, request, answer)


# --- signature --------------------------------------------------------------------------------------------------


def test_canonical_string_matches_the_protocol_example() -> None:
    assert (
        canonical_string(
            "ok", "NK-7Q4M-X2PD-9KTA-HC3W", 12345678, "Exness-MT5Real30", 1790000000, 1763400000, "9f2c44d1a07be653"
        )
        == "v1|ok|NK-7Q4M-X2PD-9KTA-HC3W|12345678|Exness-MT5Real30|1790000000|1763400000|9f2c44d1a07be653"
    )


@pytest.mark.parametrize("status", ["ok", "expired", "revoked", "unknown_key", "login_limit"])
def test_signature_verifies_with_the_public_key_for_every_status(
    client: TestClient, public_key: rsa.RSAPublicKey, make_licence: MakeLicence, status: str
) -> None:
    key = {
        "ok": lambda: make_licence(),
        "expired": lambda: make_licence(days=-1),
        "revoked": lambda: make_licence(revoked=True),
        "unknown_key": lambda: "NK-AAAA-BBBB-CCCC-DDDD",
        "login_limit": lambda: make_licence(max_logins=1),
    }[status]()
    if status == "login_limit":
        post_check(client, key, login=999)

    request = check_body(key, login=12345678, nonce="00ff00ff00ff00ff")
    answer = client.post("/v1/licence/check", json=request).json()

    assert answer["status"] == status
    assert answer["nonce"] == "00ff00ff00ff00ff"
    assert answer["sig"] == answer["sig"].lower()
    assert len(answer["sig"]) == 512
    verify_signature(public_key, request, answer)


@pytest.mark.parametrize(
    "tamper",
    [
        lambda request, answer: answer.update(status="ok"),
        lambda request, answer: answer.update(expires=answer["expires"] + 86400),
        lambda request, answer: answer.update(issued=answer["issued"] + 3600),
        lambda request, answer: request.update(login=request["login"] + 1),
        lambda request, answer: request.update(server="Other-Server"),
        lambda request, answer: request.update(nonce="0000000000000000"),
    ],
)
def test_signature_fails_when_anything_signed_is_changed(
    client: TestClient,
    public_key: rsa.RSAPublicKey,
    make_licence: MakeLicence,
    tamper: Callable[[dict[str, Any], dict[str, Any]], None],
) -> None:
    request = check_body(make_licence(days=-1))
    answer = client.post("/v1/licence/check", json=request).json()
    verify_signature(public_key, request, answer)  # sound before tampering

    tamper(request, answer)
    with pytest.raises(InvalidSignature):
        verify_signature(public_key, request, answer)


def test_nonce_is_echoed_and_each_nonce_gets_its_own_signature(client: TestClient, make_licence: MakeLicence) -> None:
    key = make_licence()
    first = post_check(client, key, nonce="aaaaaaaaaaaaaaaa")
    second = post_check(client, key, nonce="bbbbbbbbbbbbbbbb")
    assert first["nonce"] == "aaaaaaaaaaaaaaaa"
    assert second["nonce"] == "bbbbbbbbbbbbbbbb"
    assert first["sig"] != second["sig"]


# --- malformed requests -----------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "change",
    [
        {"key": None},
        {"key": ""},
        {"key": "K" * 65},
        {"key": "NK-AAAA|1"},
        {"key": 12345},
        {"login": None},
        {"login": "12345678"},
        {"login": 12345678.5},
        {"login": True},
        {"login": 0},
        {"login": -5},
        {"login": 2**63},
        {"server": None},
        {"server": ""},
        {"server": "Bad|Server"},
        {"server": "Line\nBreak"},
        {"server": "S" * 129},
        {"version": None},
        {"version": ""},
        {"nonce": None},
        {"nonce": "9f2c44d1a07be65"},
        {"nonce": "9f2c44d1a07be6533"},
        {"nonce": "9F2C44D1A07BE653"},
        {"nonce": "9f2c44d1a07be65g"},
        {"nonce": "9f2c44d1a07be653\n"},
        {"demo": "yes"},
    ],
)
def test_malformed_request_is_422_and_leaves_no_trace(
    client: TestClient, db: Db, make_licence: MakeLicence, change: dict[str, Any]
) -> None:
    body = check_body(make_licence())
    for field, value in change.items():
        if value is None:
            del body[field]
        else:
            body[field] = value
    response = client.post("/v1/licence/check", json=body)
    assert response.status_code == 422
    assert _count(db, Check) == 0
    assert _count(db, Activation) == 0


def test_body_that_is_not_json_is_422(client: TestClient) -> None:
    response = client.post("/v1/licence/check", content=b"key=NK-1", headers={"Content-Type": "application/json"})
    assert response.status_code == 422
    assert client.post("/v1/licence/check", json=["not", "an", "object"]).status_code == 422


def test_demo_field_may_be_left_out(client: TestClient, make_licence: MakeLicence) -> None:
    body = check_body(make_licence())
    del body["demo"]
    assert client.post("/v1/licence/check", json=body).json()["status"] == "ok"


# --- the checks log ---------------------------------------------------------------------------------------------


def test_every_call_writes_one_checks_row(client: TestClient, db: Db, make_licence: MakeLicence) -> None:
    key = make_licence(max_logins=1)
    post_check(client, key, login=111, version="1.2.3")
    post_check(client, key, login=222)
    post_check(client, "nk-unknown", login=333)

    with db() as session:
        rows = session.scalars(select(Check).order_by(Check.id)).all()
        licence_id = session.scalars(select(Licence.id)).one()

    assert [(r.key, r.login, r.status) for r in rows] == [
        (key, 111, "ok"),
        (key, 222, "login_limit"),
        ("nk-unknown", 333, "unknown_key"),
    ]
    first = rows[0]
    assert (first.server, first.version, first.ip) == (SERVER, "1.2.3", "testclient")
    assert first.checked_at.tzinfo is not None
    assert abs(first.checked_at.timestamp() - time.time()) < 60
    assert [r.licence_id for r in rows] == [licence_id, licence_id, None]


# --- rate limit and health --------------------------------------------------------------------------------------


def test_rate_limit_returns_429(settings: Settings, engine: Engine, db: Db) -> None:
    limited = TestClient(create_app(replace(settings, rate_limit_per_minute=3), engine=engine))
    body = check_body("NK-AAAA-BBBB-CCCC-DDDD")
    assert [limited.post("/v1/licence/check", json=body).status_code for _ in range(5)] == [200, 200, 200, 429, 429]
    assert limited.post("/v1/licence/check", json={"junk": 1}).status_code == 429  # counted before validation
    assert limited.get("/healthz").status_code == 200  # the probe is not limited
    assert _count(db, Check) == 3


def test_healthz(client: TestClient) -> None:
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
