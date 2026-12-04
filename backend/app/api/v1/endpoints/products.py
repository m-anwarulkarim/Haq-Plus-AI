from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile

from app.api.deps import AdminTenant, SessionDep
from app.api.v1 import import_support
from app.integrations.image_embedder import ImageEmbedder, get_image_embedder
from app.schemas.image_search import IndexResultOut, IndexStatusOut
from app.schemas.integration import SyncResultOut
from app.schemas.product import CategoryOut, ProductOut
from app.services import catalog_queries, image_search_service, product_service

router = APIRouter(tags=["products"])


@router.get("/products", response_model=list[ProductOut])
async def list_products(
    ctx: AdminTenant,
    session: SessionDep,
    query: Annotated[str | None, Query(max_length=100)] = None,
    search: Annotated[str | None, Query(max_length=100, description="Alias of query")] = None,
    category: Annotated[str | None, Query(max_length=300, description="Category id or name")] = None,
    in_stock: bool | None = None,
    min_price: Annotated[Decimal | None, Query(ge=0)] = None,
    max_price: Annotated[Decimal | None, Query(ge=0)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[ProductOut]:
    products = await product_service.search_products(
        session,
        ctx.tenant_id,
        query or search,
        limit=limit,
        offset=offset,
        include_inactive=True,
        category=category,
        in_stock=in_stock,
        min_price=min_price,
        max_price=max_price,
    )
    return await catalog_queries.to_product_outs(session, products)


@router.get("/categories", response_model=list[CategoryOut])
async def list_categories(ctx: AdminTenant, session: SessionDep) -> list[CategoryOut]:
    return await catalog_queries.list_categories(session, ctx.tenant_id)


@router.post("/products/import", response_model=SyncResultOut)
async def import_products(
    ctx: AdminTenant,
    session: SessionDep,
    file: Annotated[UploadFile, File(description="CSV, JSON or XML product file")],
    mapping: Annotated[str | None, Form(description="Optional mapping JSON; default: the saved one")] = None,
    format: Annotated[str | None, Form(description="json | csv | xml (default: from file name)")] = None,  # noqa: A002
    replace: Annotated[bool, Form(description="Deactivate products missing from the file")] = False,
) -> SyncResultOut:
    return await import_support.run_upload(session, ctx.tenant_id, file, mapping, format, replace)


@router.post("/products/index-images", response_model=IndexResultOut)
async def index_images(
    ctx: AdminTenant,
    limit: Annotated[int, Query(ge=1, le=image_search_service.MAX_INDEX_LIMIT)] = (
        image_search_service.DEFAULT_INDEX_LIMIT
    ),
    embedder: ImageEmbedder = Depends(get_image_embedder),
) -> IndexResultOut:
    result = await image_search_service.index_pending_images(ctx.tenant_id, limit, embedder)
    return IndexResultOut(indexed=result.indexed, failed=result.failed, remaining=result.remaining)


@router.get("/products/index-status", response_model=IndexStatusOut)
async def index_status(ctx: AdminTenant, session: SessionDep) -> IndexStatusOut:
    status = await image_search_service.index_status(session, ctx.tenant_id)
    return IndexStatusOut(
        indexed=status.indexed,
        pending=status.pending,
        failed_or_without_image=status.failed_or_without_image,
    )
