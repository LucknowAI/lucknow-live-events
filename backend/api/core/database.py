from __future__ import annotations

import os
import ssl
from collections.abc import AsyncGenerator

from sqlalchemy.engine import URL, make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from api.core.config import settings

_SSL_REQUIRED_MODES = frozenset({"require", "verify-ca", "verify-full"})
_SSL_SUPPORTED_MODES = _SSL_REQUIRED_MODES | {"disable"}


def _prepare_engine_url(raw_url: str) -> tuple[URL, dict]:
    """Strip psycopg2-only TLS query params and map `sslmode` for asyncpg."""
    url = make_url(raw_url)
    connect_args: dict = {}

    if "sslmode" in url.query:
        sslmode = url.query["sslmode"]
        if isinstance(sslmode, tuple):
            sslmode = sslmode[-1]
        if sslmode not in _SSL_SUPPORTED_MODES:
            raise ValueError(f"Unsupported sslmode: {sslmode!r}")
        if sslmode in _SSL_REQUIRED_MODES:
            connect_args["ssl"] = ssl.create_default_context()

    # asyncpg rejects both `sslmode` and `channel_binding` as connection kwargs.
    if "sslmode" in url.query or "channel_binding" in url.query:
        url = url.difference_update_query(["sslmode", "channel_binding"])

    return url, connect_args


def _make_engine():
    # asyncpg does not reliably parse `sslmode` as a URL query param
    # (that's a psycopg2 convention). Strip it and pass an explicit SSLContext so
    # the behaviour is consistent across all SQLAlchemy / asyncpg versions.
    url, connect_args = _prepare_engine_url(settings.DATABASE_URL)

    # Use NullPool on every cloud environment (Render, Vercel, Cloud Run).
    # Local Docker dev sets DOCKER_ENV=1, which enables the default pool
    # for warm connections across requests.
    is_docker = os.getenv("DOCKER_ENV") == "1"
    pool_kwargs: dict = {"pool_pre_ping": True} if is_docker else {"poolclass": NullPool}

    return create_async_engine(url, connect_args=connect_args, **pool_kwargs)


engine = _make_engine()
SessionLocal = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with SessionLocal() as session:
        yield session
