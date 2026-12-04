import uuid
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Query, Response, UploadFile, status

from app.api.deps import SessionDep
from app.api.v1 import import_support
from app.api.v1.endpoints.admin.params import PageDep
from app.integrations.image_embedder import ImageEmbedder, get_image_embedder
from app.schemas.admin.catalog import (
    AdminProductOut,
    ProductCreate,
    ProductUpdate,
    VariantCreate,
    VariantUpdate,
)
from app.schemas.admin.common import Page
from app.schemas.image_search import IndexResultOut, IndexStatusOut
from app.schemas.integration import SyncResultOut
from app.schemas.product import CategoryOut, VariantOut
from app.services import catalog_queries, image_search_service
from app.services.admin import catalog, variants
from app.services.admin import integration as integration_admin
from app.services.admin.tenants import get_tenant

router = APIRouter(tags=["admin"])


@router.get("/products", response_model=Page[AdminProductOut])
async def list_products(
    session: SessionDep,
    params: PageDep,
    tenant_id: uuid.UUID | None = None,
    search: Annotated[str | None, Query(max_length=100)] = None,
    active: bool | None = None,
    category: Annotated[str | None, Query(max_length=300, description="Category id or name")] = None,
    in_stock: bool | None = None,
    min_price: Annotated[Decimal | None, Query(ge=0)] = None,
    max_price: Annotated[Decimal | None, Query(ge=0)] = None,
) -> Page[AdminProductOut]:
    items, total = await catalog.list_products(
        session,
        params,
        tenant_id=tenant_id,
        search=search,
        active=active,
        category=category,
        in_stock=in_stock,
        min_price=min_price,
        max_price=max_price,
    )
    return Page(items=items, total=total, page=params.page, page_size=params.page_size)


@router.post(
    "/tenants/{tenant_id}/products",
    response_model=AdminProductOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_product(
    tenant_id: uuid.UUID, body: ProductCreate, session: SessionDep
) -> AdminProductOut:
    return await catalog.create_product(session, tenant_id, body)


@router.post("/tenants/{tenant_id}/products/index-images", response_model=IndexResultOut)
async def index_images(
    tenant_id: uuid.UUID,
    session: SessionDep,
    limit: Annotated[int, Query(ge=1, le=image_search_service.MAX_INDEX_LIMIT)] = (
        image_search_service.DEFAULT_INDEX_LIMIT
    ),
    embedder: ImageEmbedder = Depends(get_image_embedder),
) -> IndexResultOut:
    await get_tenant(session, tenant_id)
    result = await image_search_service.index_pending_images(tenant_id, limit, embedder)
    return IndexResultOut(indexed=result.indexed, failed=result.failed, remaining=result.remaining)


@router.get("/tenants/{tenant_id}/products/index-status", response_model=IndexStatusOut)
async def index_status(tenant_id: uuid.UUID, session: SessionDep) -> IndexStatusOut:
    await get_tenant(session, tenant_id)
    status_ = await image_search_service.index_status(session, tenant_id)
    return IndexStatusOut(
        indexed=status_.indexed,
        pending=status_.pending,
        failed_or_without_image=status_.failed_or_without_image,
    )


@router.get("/products/{product_id}", response_model=AdminProductOut)
async def read_product(product_id: uuid.UUID, session: SessionDep) -> AdminProductOut:
    return await catalog.get_product(session, product_id)


@router.patch("/products/{product_id}", response_model=AdminProductOut)
async def update_product(
    product_id: uuid.UUID, body: ProductUpdate, session: SessionDep
) -> AdminProductOut:
    return await catalog.update_product(session, product_id, body)


@router.delete("/products/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_product(product_id: uuid.UUID, session: SessionDep) -> Response:
    await catalog.delete_product(session, product_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/categories", response_model=list[CategoryOut])
async def list_categories(tenant_id: uuid.UUID, session: SessionDep) -> list[CategoryOut]:
    await get_tenant(session, tenant_id)
    return await catalog_queries.list_categories(session, tenant_id)


@router.post("/tenants/{tenant_id}/products/import", response_model=SyncResultOut)
async def import_products(
    tenant_id: uuid.UUID,
    session: SessionDep,
    file: Annotated[UploadFile, File(description="CSV, JSON or XML product file")],
    mapping: Annotated[str | None, Form()] = None,
    format: Annotated[str | None, Form()] = None,  # noqa: A002
    replace: Annotated[bool, Form()] = False,
) -> SyncResultOut:
    await get_tenant(session, tenant_id)
    result = await import_support.run_upload(session, tenant_id, file, mapping, format, replace)
    await integration_admin.audit_import(session, tenant_id, file.filename, replace, result)
    return result


@router.post(
    "/products/{product_id}/variants",
    response_model=VariantOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_variant(
    product_id: uuid.UUID, body: VariantCreate, session: SessionDep
) -> VariantOut:
    return await variants.create_variant(session, product_id, body)


@router.patch("/products/{product_id}/variants/{variant_id}", response_model=VariantOut)
async def update_variant(
    product_id: uuid.UUID, variant_id: uuid.UUID, body: VariantUpdate, session: SessionDep
) -> VariantOut:
    return await variants.update_variant(session, product_id, variant_id, body)


@router.delete("/products/{product_id}/variants/{variant_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_variant(
    product_id: uuid.UUID, variant_id: uuid.UUID, session: SessionDep
) -> Response:
    await variants.delete_variant(session, product_id, variant_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
