from dataclasses import dataclass
from typing import Any

from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.admin.common import DEFAULT_PAGE_SIZE


@dataclass(frozen=True)
class PageParams:
    page: int = 1
    page_size: int = DEFAULT_PAGE_SIZE

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


async def paginate(
    session: AsyncSession, stmt: Select[Any], params: PageParams, count_stmt: Select[Any] | None = None
) -> tuple[list[Any], int]:
    """Runs `stmt` for one page and returns (rows, total). Pass `count_stmt` for expensive selects."""
    count = count_stmt if count_stmt is not None else select(func.count()).select_from(
        stmt.order_by(None).subquery()
    )
    total = await session.scalar(count) or 0
    rows = (await session.execute(stmt.limit(params.page_size).offset(params.offset))).all()
    return list(rows), total
