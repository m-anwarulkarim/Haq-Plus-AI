import hmac
from typing import Annotated

from fastapi import Header, HTTPException, status

from app.api.deps import SettingsDep


async def require_admin(
    settings: SettingsDep,
    authorization: Annotated[str | None, Header()] = None,
) -> None:
    """Platform-owner gate: open mode, or Bearer ADMIN_SECRET. Tenant keys never qualify."""
    if settings.open_access:
        return
    if not settings.admin_secret:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Admin access is not configured")
    scheme, _, token = (authorization or "").partition(" ")
    if scheme.lower() != "bearer" or not hmac.compare_digest(
        token.encode(), settings.admin_secret.encode()
    ):
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Invalid or missing admin credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
