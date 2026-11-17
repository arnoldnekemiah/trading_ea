"""Shared fixtures: a throwaway signing key pair, an in-memory SQLite database and a test client."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app import service
from app.config import Settings
from app.keys import generate_key_pair
from app.main import create_app
from app.models import Base
from tests.helpers import ADMIN


@pytest.fixture(scope="session")
def key_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("keys")
    generate_key_pair(out)
    return out


@pytest.fixture(scope="session")
def public_key(key_dir: Path) -> rsa.RSAPublicKey:
    key = serialization.load_pem_public_key((key_dir / "public.pem").read_bytes())
    assert isinstance(key, rsa.RSAPublicKey)
    return key


@pytest.fixture
def engine() -> Iterator[Engine]:
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def settings(key_dir: Path) -> Settings:
    return Settings(
        database_url="sqlite://",
        private_key_file=key_dir / "private.pem",
        admin_username=ADMIN[0],
        admin_password=ADMIN[1],
        rate_limit_per_minute=1000,
    )


@pytest.fixture
def app(settings: Settings, engine: Engine) -> FastAPI:
    return create_app(settings, engine=engine)


@pytest.fixture
def client(app: FastAPI) -> TestClient:
    return TestClient(app, follow_redirects=False)


@pytest.fixture
def db(app: FastAPI) -> sessionmaker[Session]:
    """Session factory on the app's database; open a short session per look-up."""
    return app.state.session_factory


@pytest.fixture
def make_licence(db: sessionmaker[Session]) -> Callable[..., str]:
    """Create a licence straight in the database and return its key."""

    def _make(*, days: float = 30, max_logins: int = 1, revoked: bool = False, note: str = "") -> str:
        now = datetime.now(UTC)
        with db() as session:
            licence = service.issue_licence(
                session, expires_at=now + timedelta(days=days), max_logins=max_logins, note=note
            )
            if revoked:
                licence.revoked_at = now
                session.commit()
            return licence.key

    return _make
