from __future__ import annotations

from functools import lru_cache

import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

from api.core.config import settings
from api.core.limiter import limiter
from api.routers import router as api_v1_router


@lru_cache(maxsize=8)
def _proxy_headers(app, trusted_hosts: str) -> ProxyHeadersMiddleware:
    return ProxyHeadersMiddleware(app, trusted_hosts=trusted_hosts)


class _TrustedProxyMiddleware:
    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        if trusted := settings.FORWARDED_ALLOW_IPS.strip():
            return await _proxy_headers(self.app, trusted)(scope, receive, send)
        return await self.app(scope, receive, send)


def configure_logging() -> None:
    structlog.configure(
        processors=[
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.add_log_level,
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer(),
        ]
    )


configure_logging()
log = structlog.get_logger(__name__)


app = FastAPI(title="Lucknow Tech Events API", debug=settings.DEBUG)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.CORS_ORIGINS.split(",") if o.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
# Outermost: resolves request.client from X-Forwarded-For before SlowAPIMiddleware runs.
app.add_middleware(_TrustedProxyMiddleware)

app.include_router(api_v1_router, prefix="/api/v1")


@app.get("/health")
async def health():
    return {"ok": True}
