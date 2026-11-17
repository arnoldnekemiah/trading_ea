"""The admin page: Basic auth and the issue / extend / revoke / remove-activation flows."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings
from app.main import create_app
from app.models import Activation, Licence
from tests.helpers import ADMIN, post_check

MakeLicence = Callable[..., str]
Db = sessionmaker[Session]

KEY_FORMAT = re.compile(r"NK(-[ABCDEFGHJKMNPQRSTUVWXYZ23456789]{4}){4}")


def _licence(db: Db, key: str | None = None) -> Licence:
    with db() as session:
        query = select(Licence) if key is None else select(Licence).where(Licence.key == key)
        return session.scalars(query).one()


def _in(days: int) -> date:
    return (datetime.now(UTC) + timedelta(days=days)).date()


# --- auth -------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/admin"),
        ("POST", "/admin/licences"),
        ("POST", "/admin/licences/1/extend"),
        ("POST", "/admin/licences/1/revoke"),
        ("POST", "/admin/licences/1/unrevoke"),
        ("POST", "/admin/activations/1/remove"),
    ],
)
def test_admin_routes_require_basic_auth(client: TestClient, method: str, path: str) -> None:
    response = client.request(method, path)
    assert response.status_code == 401
    assert response.headers["www-authenticate"].startswith("Basic")


@pytest.mark.parametrize(
    "credentials",
    [("admin", "wrong"), ("someone", ADMIN[1]), ("admin", ""), ("", ""), ("admin", ADMIN[1] + "x")],
)
def test_wrong_credentials_are_refused(client: TestClient, db: Db, credentials: tuple[str, str]) -> None:
    assert client.get("/admin", auth=credentials).status_code == 401
    response = client.post("/admin/licences", auth=credentials, data={"expires": _in(30).isoformat()})
    assert response.status_code == 401
    with db() as session:
        assert session.scalars(select(Licence)).all() == []


def test_right_credentials_show_the_page(client: TestClient) -> None:
    response = client.get("/admin", auth=ADMIN)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert response.headers["cache-control"] == "no-store"
    assert "Issue a key" in response.text
    assert "No keys yet." in response.text


def test_repeated_failed_sign_ins_are_locked_out(client: TestClient) -> None:
    statuses = [client.get("/admin", auth=("admin", f"guess-{n}")).status_code for n in range(11)]
    assert statuses == [401] * 10 + [429]
    assert client.get("/admin", auth=ADMIN).status_code == 429  # the right password does not get through either


def test_admin_is_switched_off_without_a_password(
    settings: Settings, engine: Engine, make_licence: MakeLicence
) -> None:
    no_admin = TestClient(create_app(replace(settings, admin_password=""), engine=engine))
    assert no_admin.get("/admin").status_code == 404
    assert no_admin.get("/admin", auth=("admin", "")).status_code == 404
    assert no_admin.post("/admin/licences", auth=("admin", ""), data={"expires": "2030-01-01"}).status_code == 404
    assert post_check(no_admin, make_licence())["status"] == "ok"  # the licence check still works


def test_cross_site_form_post_is_refused(client: TestClient, db: Db) -> None:
    data = {"expires": _in(30).isoformat()}
    evil = client.post("/admin/licences", auth=ADMIN, data=data, headers={"Origin": "https://evil.example"})
    assert evil.status_code == 403
    cross = client.post("/admin/licences", auth=ADMIN, data=data, headers={"Sec-Fetch-Site": "cross-site"})
    assert cross.status_code == 403
    with db() as session:
        assert session.scalars(select(Licence)).all() == []

    same = client.post("/admin/licences", auth=ADMIN, data=data, headers={"Origin": "http://testserver"})
    assert same.status_code == 303


# --- issue ------------------------------------------------------------------------------------------------------


def test_issue_a_key(client: TestClient, db: Db) -> None:
    expires = _in(365)
    response = client.post(
        "/admin/licences",
        auth=ADMIN,
        data={"expires": expires.isoformat(), "max_logins": "2", "note": "  jane@example.com, beta  "},
    )
    assert response.status_code == 303
    assert response.headers["location"] == "/admin"

    licence = _licence(db)
    assert KEY_FORMAT.fullmatch(licence.key)
    assert licence.max_logins == 2
    assert licence.note == "jane@example.com, beta"
    assert licence.expires_at == datetime(expires.year, expires.month, expires.day, 23, 59, 59, tzinfo=UTC)
    assert licence.revoked_at is None
    assert licence.created_at.tzinfo is not None

    page = client.get("/admin", auth=ADMIN).text
    assert licence.key in page
    assert "jane@example.com, beta" in page
    assert "never" in page  # no check yet

    assert post_check(client, licence.key, login=111)["status"] == "ok"
    assert post_check(client, licence.key, login=222)["status"] == "ok"
    assert post_check(client, licence.key, login=333)["status"] == "login_limit"


def test_issue_defaults_to_one_login_and_keys_are_distinct(client: TestClient, db: Db) -> None:
    for _ in range(5):
        assert client.post("/admin/licences", auth=ADMIN, data={"expires": _in(30).isoformat()}).status_code == 303
    with db() as session:
        licences = session.scalars(select(Licence)).all()
    assert len({licence.key for licence in licences}) == 5
    assert {licence.max_logins for licence in licences} == {1}
    assert all(KEY_FORMAT.fullmatch(licence.key) for licence in licences)


@pytest.mark.parametrize(
    "data",
    [
        {},
        {"expires": "not-a-date"},
        {"expires": "2030-01-01", "max_logins": "0"},
        {"expires": "2030-01-01", "max_logins": "101"},
        {"expires": "2030-01-01", "note": "n" * 256},
    ],
)
def test_issue_rejects_bad_input(client: TestClient, db: Db, data: dict[str, str]) -> None:
    assert client.post("/admin/licences", auth=ADMIN, data=data).status_code == 422
    with db() as session:
        assert session.scalars(select(Licence)).all() == []


def test_note_is_html_escaped(client: TestClient) -> None:
    client.post(
        "/admin/licences", auth=ADMIN, data={"expires": _in(30).isoformat(), "note": "<script>alert(1)</script>"}
    )
    page = client.get("/admin", auth=ADMIN).text
    assert "<script>alert(1)</script>" not in page
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in page


# --- list -------------------------------------------------------------------------------------------------------


def test_page_lists_activations_and_the_last_check(client: TestClient, make_licence: MakeLicence) -> None:
    key = make_licence(max_logins=1, note="first customer")
    other = make_licence(days=-1, note="second customer")
    post_check(client, key, login=4242001, server="Broker-Live7", version="1.4.0")
    post_check(client, key, login=4242002, server="Broker-Live7", version="1.4.0")  # refused: the last check
    post_check(client, other, login=5151001)

    page = client.get("/admin", auth=ADMIN).text
    assert key in page and other in page
    assert "first customer" in page and "second customer" in page
    assert "4242001" in page and "Broker-Live7" in page
    assert "1 of 1 used" in page and "0 of 1 used" in page
    assert "login_limit" in page and "login 4242002" in page
    assert "v1.4.0" in page and "testclient" in page
    assert "expired" in page


# --- extend -----------------------------------------------------------------------------------------------------


def test_extend_makes_an_expired_key_valid_again(client: TestClient, db: Db, make_licence: MakeLicence) -> None:
    key = make_licence(days=-3)
    assert post_check(client, key)["status"] == "expired"

    new_expiry = _in(90)
    licence_id = _licence(db, key).id
    response = client.post(f"/admin/licences/{licence_id}/extend", auth=ADMIN, data={"expires": new_expiry.isoformat()})
    assert response.status_code == 303

    expected = datetime(new_expiry.year, new_expiry.month, new_expiry.day, 23, 59, 59, tzinfo=UTC)
    assert _licence(db, key).expires_at == expected
    answer = post_check(client, key)
    assert answer["status"] == "ok"
    assert answer["expires"] == int(expected.timestamp())


def test_extend_needs_a_date_and_a_known_licence(client: TestClient, db: Db, make_licence: MakeLicence) -> None:
    licence_id = _licence(db, make_licence()).id
    assert client.post(f"/admin/licences/{licence_id}/extend", auth=ADMIN, data={}).status_code == 422
    assert client.post("/admin/licences/9999/extend", auth=ADMIN, data={"expires": "2030-01-01"}).status_code == 404


# --- revoke -----------------------------------------------------------------------------------------------------


def test_revoke_and_unrevoke(client: TestClient, db: Db, make_licence: MakeLicence) -> None:
    key = make_licence()
    licence_id = _licence(db, key).id
    assert post_check(client, key)["status"] == "ok"

    assert client.post(f"/admin/licences/{licence_id}/revoke", auth=ADMIN).status_code == 303
    revoked_at = _licence(db, key).revoked_at
    assert revoked_at is not None and revoked_at.tzinfo is not None
    assert post_check(client, key)["status"] == "revoked"
    assert "Un-revoke" in client.get("/admin", auth=ADMIN).text

    # Revoking twice keeps the first time.
    client.post(f"/admin/licences/{licence_id}/revoke", auth=ADMIN)
    assert _licence(db, key).revoked_at == revoked_at

    assert client.post(f"/admin/licences/{licence_id}/unrevoke", auth=ADMIN).status_code == 303
    assert _licence(db, key).revoked_at is None
    assert post_check(client, key)["status"] == "ok"  # the bound login is still bound


def test_revoke_unknown_licence_is_404(client: TestClient) -> None:
    assert client.post("/admin/licences/9999/revoke", auth=ADMIN).status_code == 404
    assert client.post("/admin/licences/9999/unrevoke", auth=ADMIN).status_code == 404


# --- remove an activation ---------------------------------------------------------------------------------------


def test_removing_an_activation_frees_the_slot(client: TestClient, db: Db, make_licence: MakeLicence) -> None:
    key = make_licence(max_logins=1)
    assert post_check(client, key, login=111)["status"] == "ok"
    assert post_check(client, key, login=222)["status"] == "login_limit"

    with db() as session:
        activation_id = session.scalars(select(Activation.id)).one()
    assert client.post(f"/admin/activations/{activation_id}/remove", auth=ADMIN).status_code == 303

    with db() as session:
        assert session.scalars(select(Activation)).all() == []
    assert post_check(client, key, login=222)["status"] == "ok"
    assert post_check(client, key, login=111)["status"] == "login_limit"


def test_remove_unknown_activation_is_404(client: TestClient) -> None:
    assert client.post("/admin/activations/9999/remove", auth=ADMIN).status_code == 404
