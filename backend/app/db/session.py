from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import get_settings

_settings = get_settings()
_pool_options: dict[str, object] = (
    {"poolclass": NullPool}
    if _settings.environment == "test"
    else {"pool_size": _settings.db_pool_size, "max_overflow": _settings.db_max_overflow}
)
engine = create_async_engine(_settings.database_url, pool_pre_ping=True, **_pool_options)
SessionFactory = async_sessionmaker(engine, expire_on_commit=False)


async def get_session() -> AsyncIterator[AsyncSession]:
    async with SessionFactory() as session:
        yield session
