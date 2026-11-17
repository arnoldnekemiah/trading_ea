"""The vendor's admin page: list, issue, extend, revoke keys and remove activations.

HTTP Basic auth; only mounted when ADMIN_PASSWORD is set (see app.main).
"""

from __future__ import annotations

import secrets
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from typing import Annotated
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app import service
from app.api import client_ip
from app.config import Settings
from app.db import SessionDep
from app.models import Activation, Licence

REALM = "Licence admin"
MAX_LOGINS_CEILING = 100

_basic = HTTPBasic(auto_error=False)
_templates = Jinja2Templates(directory=Path(__file__).parent / "templates")
_templates.env.filters["utc"] = lambda value: value.strftime("%Y-%m-%d %H:%M")


def _credentials_match(credentials: HTTPBasicCredentials, settings: Settings) -> bool:
    if not settings.admin_password:
        return False
    # Both comparisons always run, each in constant time.
    user_ok = secrets.compare_digest(credentials.username.encode("utf-8"), settings.admin_username.encode("utf-8"))
    password_ok = secrets.compare_digest(credentials.password.encode("utf-8"), settings.admin_password.encode("utf-8"))
    return user_ok and password_ok


def require_admin(request: Request, credentials: Annotated[HTTPBasicCredentials | None, Depends(_basic)]) -> None:
    limiter = request.app.state.admin_limiter
    ip = client_ip(request)
    if limiter.blocked(ip):
        raise HTTPException(status_code=429, detail="Too many failed sign-ins", headers={"Retry-After": "60"})
    if credentials is not None and _credentials_match(credentials, request.app.state.settings):
        return
    limiter.hit(ip)
    raise HTTPException(
        status_code=401,
        detail="Sign in required",
        headers={"WWW-Authenticate": f'Basic realm="{REALM}", charset="UTF-8"'},
    )


def same_origin_only(request: Request) -> None:
    """Refuse form posts sent from another site (the browser attaches Basic credentials by itself)."""
    if request.method in ("GET", "HEAD"):
        return
    origin = request.headers.get("origin")
    if origin is not None:
        allowed = urlsplit(origin).netloc == request.headers.get("host", "")
    else:
        allowed = request.headers.get("sec-fetch-site", "same-origin") in ("same-origin", "none")
    if not allowed:
        raise HTTPException(status_code=403, detail="Cross-site request refused")


router = APIRouter(prefix="/admin", dependencies=[Depends(require_admin), Depends(same_origin_only)])


def _end_of_day_utc(day: date) -> datetime:
    """A key is good until the end of its expiry date, UTC."""
    return datetime.combine(day, time(23, 59, 59), tzinfo=UTC)


def _licence_or_404(session: Session, licence_id: int) -> Licence:
    licence = session.get(Licence, licence_id)
    if licence is None:
        raise HTTPException(status_code=404, detail="No such licence")
    return licence


def _back() -> RedirectResponse:
    return RedirectResponse("/admin", status_code=303)


def _state(licence: Licence, now: datetime) -> str:
    if licence.revoked_at is not None:
        return "revoked"
    return "expired" if now >= licence.expires_at else "active"


@router.get("", response_class=HTMLResponse)
def admin_page(request: Request, session: SessionDep) -> HTMLResponse:
    now = service.utcnow()
    licences = session.scalars(
        select(Licence).options(selectinload(Licence.activations)).order_by(Licence.id.desc())
    ).all()
    last_checks = service.last_checks(session)
    rows = [
        {"licence": licence, "state": _state(licence, now), "last_check": last_checks.get(licence.id)}
        for licence in licences
    ]
    context = {
        "rows": rows,
        "now": now,
        "default_expiry": (now + timedelta(days=365)).date().isoformat(),
        "max_logins_ceiling": MAX_LOGINS_CEILING,
    }
    headers = {
        "Cache-Control": "no-store",
        "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; "
        "frame-ancestors 'none'; base-uri 'none'",
        "Referrer-Policy": "no-referrer",
        "X-Content-Type-Options": "nosniff",
    }
    return _templates.TemplateResponse(request, "admin.html", context, headers=headers)


@router.post("/licences")
def issue(
    session: SessionDep,
    expires: Annotated[date, Form()],
    max_logins: Annotated[int, Form(ge=1, le=MAX_LOGINS_CEILING)] = 1,
    note: Annotated[str, Form(max_length=255)] = "",
) -> RedirectResponse:
    service.issue_licence(session, expires_at=_end_of_day_utc(expires), max_logins=max_logins, note=note.strip())
    return _back()


@router.post("/licences/{licence_id}/extend")
def extend(session: SessionDep, licence_id: int, expires: Annotated[date, Form()]) -> RedirectResponse:
    licence = _licence_or_404(session, licence_id)
    licence.expires_at = _end_of_day_utc(expires)
    session.commit()
    return _back()


@router.post("/licences/{licence_id}/revoke")
def revoke(session: SessionDep, licence_id: int) -> RedirectResponse:
    licence = _licence_or_404(session, licence_id)
    if licence.revoked_at is None:
        licence.revoked_at = service.utcnow()
        session.commit()
    return _back()


@router.post("/licences/{licence_id}/unrevoke")
def unrevoke(session: SessionDep, licence_id: int) -> RedirectResponse:
    licence = _licence_or_404(session, licence_id)
    licence.revoked_at = None
    session.commit()
    return _back()


@router.post("/activations/{activation_id}/remove")
def remove_activation(session: SessionDep, activation_id: int) -> RedirectResponse:
    activation = session.get(Activation, activation_id)
    if activation is None:
        raise HTTPException(status_code=404, detail="No such activation")
    session.delete(activation)
    session.commit()
    return _back()
