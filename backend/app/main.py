import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.agents.runtime import build_runtime
from app.agents.warmup import warm_models_quietly
from app.api.admin_errors import register_admin_error_handlers
from app.api.assistant_errors import register_assistant_error_handlers
from app.api.v1.router import api_router
from app.core.config import get_settings
from app.services.sync_scheduler import start_scheduler, stop_scheduler


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    async with build_runtime() as runtime:
        app.state.chat_runtime = runtime
        scheduler = start_scheduler()
        warmup = None
        if get_settings().environment != "test":
            # Off the request path: the API serves immediately while the models finish downloading.
            warmup = asyncio.create_task(asyncio.to_thread(warm_models_quietly))
        try:
            yield
        finally:
            await stop_scheduler(scheduler)
            if warmup is not None and not warmup.done():
                warmup.cancel()


def create_app() -> FastAPI:
    settings = get_settings()
    docs_off = {"docs_url": None, "redoc_url": None, "openapi_url": None} if settings.is_production else {}
    app = FastAPI(title=settings.app_name, lifespan=lifespan, **docs_off)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Public-Key", "X-Open-Tenant"],
        expose_headers=["Retry-After"],
    )
    register_admin_error_handlers(app)
    register_assistant_error_handlers(app)
    app.include_router(api_router, prefix="/api/v1")
    return app


app = create_app()
