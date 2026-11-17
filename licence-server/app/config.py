"""Settings, read from the environment. Secrets never live in the repo."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    database_url: str = field(repr=False)
    private_key_file: Path
    admin_username: str = "admin"
    # An empty password switches the admin page off (the routes are not mounted).
    admin_password: str = field(default="", repr=False)
    # Licence checks allowed per IP address per minute; 0 switches the limit off.
    rate_limit_per_minute: int = 30

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> Settings:
        env = os.environ if env is None else env
        return cls(
            database_url=_required(env, "DATABASE_URL"),
            private_key_file=Path(_required(env, "LICENCE_PRIVATE_KEY_FILE")),
            admin_username=env.get("ADMIN_USERNAME", "").strip() or "admin",
            admin_password=_password(env.get("ADMIN_PASSWORD", "")),
            rate_limit_per_minute=_int(env, "RATE_LIMIT_PER_MINUTE", 30),
        )


def _required(env: Mapping[str, str], name: str) -> str:
    value = env.get(name, "").strip()
    if not value:
        raise RuntimeError(f"Environment variable {name} is required")
    return value


def _password(value: str) -> str:
    """Empty or blank means "not set"; anything else is used exactly as given."""
    return value if value.strip() else ""


def _int(env: Mapping[str, str], name: str, default: int) -> int:
    raw = env.get(name, "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        raise RuntimeError(f"Environment variable {name} must be a whole number") from None
