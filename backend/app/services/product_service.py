import uuid
from decimal import Decimal

from sqlalchemy import Select, exists, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Category, Product, ProductCategory

MAX_SEARCH_TERMS = 6


def escape_like(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


async def category_scope(
    session: AsyncSession, tenant_id: uuid.UUID, reference: str
) -> list[uuid.UUID]:
    """Ids of the category matching `reference` (id or case-insensitive name) and its descendants."""
    rows = (
        await session.execute(
            select(Category.id, Category.external_id, Category.name, Category.parent_external_id).where(
                Category.tenant_id == tenant_id
            )
        )
    ).all()
    needle = reference.strip().casefold()
    roots = [r for r in rows if str(r.id) == needle or r.name.casefold() == needle]
    selected = {r.external_id for r in roots}
    grew = True
    while grew:  # categories are few; walk down the tree in memory
        children = {r.external_id for r in rows if r.parent_external_id in selected} - selected
        selected |= children
        grew = bool(children)
    return [r.id for r in rows if r.external_id in selected]


def apply_filters(
    stmt: Select,
    *,
    category_ids: list[uuid.UUID] | None = None,
    in_stock: bool | None = None,
    min_price: Decimal | None = None,
    max_price: Decimal | None = None,
    brand: str | None = None,
    search: str | None = None,
    search_match_any: bool = False,
    extra_search_columns: tuple = (),
) -> Select:
    """Shared product filters (tenant scoping stays with the caller)."""
    if category_ids is not None:
        stmt = stmt.where(
            exists().where(
                ProductCategory.product_id == Product.id, ProductCategory.category_id.in_(category_ids)
            )
        )
    if in_stock is True:
        stmt = stmt.where(
            Product.in_stock.is_not(False),
            or_(Product.in_stock.is_(True), Product.stock_quantity > 0),
        )
    elif in_stock is False:
        stmt = stmt.where(or_(Product.in_stock.is_(False), Product.stock_quantity == 0))
    if min_price is not None:
        stmt = stmt.where(Product.price >= min_price)
    if max_price is not None:
        stmt = stmt.where(Product.price <= max_price)
    if brand:
        stmt = stmt.where(Product.brand.ilike(f"%{escape_like(brand.strip())}%", escape="\\"))

    columns = (Product.name, Product.description, Product.sku, Product.brand, *extra_search_columns)
    terms = [term for term in (search or "").split() if term][:MAX_SEARCH_TERMS]
    conditions = [[column.ilike(f"%{escape_like(t)}%", escape="\\") for column in columns] for t in terms]
    if conditions and search_match_any:
        stmt = stmt.where(or_(*(c for group in conditions for c in group)))
    else:
        for group in conditions:  # every term must match somewhere
            stmt = stmt.where(or_(*group))
    return stmt


async def search_products(
    session: AsyncSession,
    tenant_id: uuid.UUID,
    query: str | None = None,
    *,
    limit: int = 10,
    offset: int = 0,
    include_inactive: bool = False,
    category: str | None = None,
    in_stock: bool | None = None,
    min_price: Decimal | None = None,
    max_price: Decimal | None = None,
    brand: str | None = None,
) -> list[Product]:
    stmt = select(Product).where(Product.tenant_id == tenant_id)
    if not include_inactive:
        stmt = stmt.where(Product.is_active.is_(True))
    category_ids = await category_scope(session, tenant_id, category) if category else None
    stmt = apply_filters(
        stmt,
        category_ids=category_ids,
        in_stock=in_stock,
        min_price=min_price,
        max_price=max_price,
        brand=brand,
        search=query,
        search_match_any=True,
    )
    order_by = (Product.price.desc(), Product.name) if (max_price is not None and not (query or "").strip()) else (Product.name,)
    result = await session.scalars(stmt.order_by(*order_by).limit(limit).offset(offset))
    return list(result)
