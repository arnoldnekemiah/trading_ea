"""Licence rules: the check decision, the login binding and key issue."""

from __future__ import annotations

import secrets
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Activation, Check, Licence

# No 0/O, 1/I/L: a key read over the phone or copied from a screenshot stays unambiguous.
KEY_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
KEY_PREFIX = "NK"
KEY_GROUPS = 4
KEY_GROUP_LENGTH = 4


class Status(StrEnum):
    OK = "ok"
    EXPIRED = "expired"
    REVOKED = "revoked"
    UNKNOWN_KEY = "unknown_key"
    LOGIN_LIMIT = "login_limit"


@dataclass(frozen=True)
class CheckResult:
    status: Status
    expires: int  # Unix seconds; 0 when the key is unknown
    issued: int  # Unix seconds


def utcnow() -> datetime:
    return datetime.now(UTC)


def generate_licence_key() -> str:
    groups = ("".join(secrets.choice(KEY_ALPHABET) for _ in range(KEY_GROUP_LENGTH)) for _ in range(KEY_GROUPS))
    return "-".join((KEY_PREFIX, *groups))


def normalise_key(key: str) -> str:
    """Keys are matched without regard to case or surrounding spaces; they are typed in by hand."""
    return key.strip().upper()


def issue_licence(session: Session, *, expires_at: datetime, max_logins: int = 1, note: str = "") -> Licence:
    key = generate_licence_key()
    while session.scalar(select(Licence.id).where(Licence.key == key)) is not None:  # practically never
        key = generate_licence_key()
    licence = Licence(key=key, note=note, max_logins=max_logins, expires_at=expires_at, created_at=utcnow())
    session.add(licence)
    session.commit()
    return licence


def check_licence(
    session: Session, *, key: str, login: int, server: str, version: str, ip: str, now: datetime | None = None
) -> CheckResult:
    """Decide the status for one request, bind the login if a slot is free, and log the call."""
    now = now or utcnow()
    # The row lock makes two first checks from different logins take the slots one after the other.
    licence = session.scalar(select(Licence).where(Licence.key == normalise_key(key)).with_for_update())
    status = _decide(licence, login=login, server=server, now=now)
    session.add(
        Check(
            checked_at=now,
            key=key,
            login=login,
            server=server,
            version=version,
            status=status.value,
            ip=ip,
            licence_id=licence.id if licence is not None else None,
        )
    )
    session.commit()
    expires = int(licence.expires_at.timestamp()) if licence is not None else 0
    return CheckResult(status=status, expires=expires, issued=int(now.timestamp()))


def _decide(licence: Licence | None, *, login: int, server: str, now: datetime) -> Status:
    if licence is None:
        return Status.UNKNOWN_KEY
    if licence.revoked_at is not None:
        return Status.REVOKED
    if now >= licence.expires_at:
        return Status.EXPIRED

    activation = next((a for a in licence.activations if a.login == login), None)
    if activation is not None:
        activation.last_seen = now
        activation.server = server
        return Status.OK
    if len(licence.activations) >= licence.max_logins:
        return Status.LOGIN_LIMIT
    licence.activations.append(Activation(login=login, server=server, first_seen=now, last_seen=now))
    return Status.OK


def last_checks(session: Session) -> dict[int, Check]:
    """The most recent check of each licence, by licence id."""
    latest_ids = select(func.max(Check.id)).where(Check.licence_id.is_not(None)).group_by(Check.licence_id)
    checks = session.scalars(select(Check).where(Check.id.in_(latest_ids)))
    return {check.licence_id: check for check in checks if check.licence_id is not None}
