from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request, status

from api.core.config import settings
from api.core.limiter import limiter
from api.core.security import create_access_token, verify_password
from api.schemas.admin import LoginRequest, TokenResponse

router = APIRouter()


@router.post("/login", response_model=TokenResponse)
# shared_limit: a plain limit counts each spelling of the path separately.
@limiter.shared_limit("10 per 15 minutes", scope="admin-login")
async def login(request: Request, payload: LoginRequest) -> TokenResponse:
    if not settings.ADMIN_PASSWORD_HASH or not settings.JWT_SECRET.strip():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Admin authentication is not configured.",
        )

    # Check the password even for a wrong email, so response time doesn't reveal the right one.
    password_ok = verify_password(payload.password, settings.ADMIN_PASSWORD_HASH)
    if not password_ok or payload.email != settings.ADMIN_EMAIL:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    token = create_access_token({"sub": payload.email, "role": "admin"})
    return TokenResponse(access_token=token)
