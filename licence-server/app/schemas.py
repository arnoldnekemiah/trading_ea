"""Wire format of POST /v1/licence/check (docs/licence-protocol.md)."""

from __future__ import annotations

import re
from typing import Annotated

from pydantic import BaseModel, Field, StrictBool, field_validator

_NONCE = re.compile(r"[0-9a-f]{16}")
MAX_LOGIN = 2**63 - 1  # an MT5 login is a 64-bit integer


class CheckRequest(BaseModel):
    key: Annotated[str, Field(min_length=1, max_length=64)]
    login: Annotated[int, Field(strict=True, gt=0, le=MAX_LOGIN)]
    server: Annotated[str, Field(min_length=1, max_length=128)]
    version: Annotated[str, Field(min_length=1, max_length=32)]
    nonce: str
    demo: StrictBool = False  # informational only

    @field_validator("key", "server")
    @classmethod
    def _safe_in_signed_string(cls, value: str) -> str:
        # These two go into the '|'-separated signed string, so they must not carry a separator.
        if "|" in value or not value.isprintable():
            raise ValueError("must not contain '|' or control characters")
        return value

    @field_validator("version")
    @classmethod
    def _printable(cls, value: str) -> str:
        if not value.isprintable():
            raise ValueError("must not contain control characters")
        return value

    @field_validator("nonce")
    @classmethod
    def _nonce_format(cls, value: str) -> str:
        if _NONCE.fullmatch(value) is None:
            raise ValueError("must be 16 lower-case hex characters")
        return value


class CheckResponse(BaseModel):
    status: str
    key: str
    login: int
    expires: int
    issued: int
    nonce: str
    sig: str
