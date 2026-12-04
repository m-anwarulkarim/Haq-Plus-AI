from typing import Annotated

from fastapi import Depends, Query

from app.schemas.admin.common import DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE
from app.services.admin.pagination import PageParams


def page_params(
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)] = DEFAULT_PAGE_SIZE,
) -> PageParams:
    return PageParams(page=page, page_size=page_size)


PageDep = Annotated[PageParams, Depends(page_params)]
