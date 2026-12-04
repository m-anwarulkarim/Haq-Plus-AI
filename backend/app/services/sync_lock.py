"""One full sync per tenant and kind at a time, across API replicas and the scheduler.

A session-level Postgres advisory lock is held on a dedicated connection for the whole sync (the
sync itself commits several times, so a transaction-level lock would not survive).
"""

import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy import text

from app.db.session import engine

LOCK_SPACE = {"products": 0x5059, "orders": 0x4F52}  # keeps the two kinds from sharing a key
_INT64_MASK = (1 << 63) - 1


class SyncAlreadyRunningError(Exception):
    """Another sync of the same tenant and kind is in progress."""


def lock_key(tenant_id: uuid.UUID, kind: str) -> int:
    folded = (tenant_id.int >> 64) ^ (tenant_id.int & ((1 << 64) - 1))
    return (folded ^ LOCK_SPACE[kind]) & _INT64_MASK


@asynccontextmanager
async def tenant_sync_lock(tenant_id: uuid.UUID, kind: str = "products") -> AsyncIterator[None]:
    key = lock_key(tenant_id, kind)
    async with engine.connect() as connection:
        acquired = await connection.scalar(text("SELECT pg_try_advisory_lock(:key)"), {"key": key})
        await connection.commit()
        if not acquired:
            raise SyncAlreadyRunningError
        try:
            yield
        finally:
            try:
                await connection.rollback()
                await connection.scalar(text("SELECT pg_advisory_unlock(:key)"), {"key": key})
                await connection.commit()
            except Exception:
                await connection.invalidate()  # closing the connection drops the lock
                raise
