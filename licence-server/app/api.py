"""Public endpoints: the licence check and the health probe."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import text

from app import service
from app.db import SessionDep
from app.schemas import CheckRequest, CheckResponse
from app.signing import Signer, canonical_string

router = APIRouter()


def client_ip(request: Request) -> str:
    """The caller's address. Behind Caddy, uvicorn's --proxy-headers puts the real one here."""
    return request.client.host if request.client else "unknown"


def check_rate_limit(request: Request) -> None:
    if not request.app.state.check_limiter.hit(client_ip(request)):
        raise HTTPException(status_code=429, detail="Too many requests", headers={"Retry-After": "60"})


@router.post("/v1/licence/check", dependencies=[Depends(check_rate_limit)])
def licence_check(body: CheckRequest, request: Request, session: SessionDep) -> CheckResponse:
    result = service.check_licence(
        session, key=body.key, login=body.login, server=body.server, version=body.version, ip=client_ip(request)
    )
    signer: Signer = request.app.state.signer
    message = canonical_string(
        result.status.value, body.key, body.login, body.server, result.expires, result.issued, body.nonce
    )
    return CheckResponse(
        status=result.status.value,
        key=body.key,
        login=body.login,
        expires=result.expires,
        issued=result.issued,
        nonce=body.nonce,
        sig=signer.sign(message),
    )


@router.get("/healthz")
def healthz(session: SessionDep) -> dict[str, str]:
    try:
        session.execute(text("SELECT 1"))
    except Exception:
        raise HTTPException(status_code=503, detail="database unavailable") from None
    return {"status": "ok"}
