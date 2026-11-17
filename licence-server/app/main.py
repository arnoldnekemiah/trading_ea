"""Application factory. Run with: uvicorn --factory app.main:create_app"""

from __future__ import annotations

import logging

from fastapi import FastAPI
from sqlalchemy import Engine

from app import admin, api
from app.config import Settings
from app.db import make_engine, make_session_factory
from app.ratelimit import RateLimiter
from app.signing import Signer

logger = logging.getLogger("licence")

ADMIN_FAILED_SIGN_INS_PER_MINUTE = 10


def create_app(settings: Settings | None = None, engine: Engine | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    # The interactive API docs are switched off: the only public surface is the check and the health probe.
    app = FastAPI(title="Neketrader licence server", docs_url=None, redoc_url=None, openapi_url=None)

    app.state.settings = settings
    app.state.signer = Signer.from_pem_file(settings.private_key_file)  # fails here if the key is missing
    app.state.session_factory = make_session_factory(engine or make_engine(settings.database_url))
    app.state.check_limiter = RateLimiter(settings.rate_limit_per_minute)
    app.state.admin_limiter = RateLimiter(ADMIN_FAILED_SIGN_INS_PER_MINUTE)

    app.include_router(api.router)
    if settings.admin_password:
        app.include_router(admin.router)
    else:
        logger.warning("ADMIN_PASSWORD is not set: the admin page is switched off")
    return app
