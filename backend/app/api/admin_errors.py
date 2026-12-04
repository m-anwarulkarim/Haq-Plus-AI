from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.services.admin.errors import AdminError


async def _handle_admin_error(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, AdminError)  # noqa: S101 - registered for AdminError only
    return JSONResponse({"detail": exc.message}, status_code=exc.status_code)


def register_admin_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AdminError, _handle_admin_error)
