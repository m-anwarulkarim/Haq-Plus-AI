import json
import uuid
from decimal import Decimal
from typing import Any

from langchain_core.tools import BaseTool, StructuredTool
from langmem import create_manage_memory_tool, create_search_memory_tool
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select

from app.agents.deps import AgentDeps
from app.agents.tool_views import product_view
from app.agents.tools_orders import build_order_lookup_tools
from app.models import Product
from app.services import catalog_queries, product_service
from app.services.order_service import MAX_QUANTITY

SEARCH_LIMIT = 12
CATEGORY_LIMIT = 50
MAX_FILTER_PRICE = Decimal("9999999999.99")


class SearchProductsInput(BaseModel):
    query: str = Field(default="", max_length=100, description="Product name or keywords to look for")
    category: str | None = Field(default=None, max_length=100, description="Category name from list_categories")
    min_price: Decimal | None = Field(default=None, ge=0, le=MAX_FILTER_PRICE)
    max_price: Decimal | None = Field(default=None, ge=0, le=MAX_FILTER_PRICE)
    in_stock_only: bool = Field(default=False, description="Only products confirmed to be in stock")
    brand: str | None = Field(default=None, max_length=100)

    @model_validator(mode="after")
    def _price_range_is_ordered(self) -> "SearchProductsInput":
        if self.min_price is not None and self.max_price is not None and self.min_price > self.max_price:
            raise ValueError("min_price must not exceed max_price")
        return self


class ProductDetailsInput(BaseModel):
    product_id: str = Field(max_length=64, description="product_id exactly as returned by search_products")


class ListCategoriesInput(BaseModel):
    pass


class OrderLine(BaseModel):
    product_id: str = Field(description="product_id exactly as returned by search_products")
    quantity: int = Field(ge=1, le=MAX_QUANTITY)
    variant_id: str | None = Field(
        default=None,
        max_length=64,
        description="variant_id exactly as returned by the tools, when the product has variants",
    )


class ProposeOrderInput(BaseModel):
    items: list[OrderLine] = Field(min_length=1, max_length=20)
    customer_name: str = Field(max_length=100)
    phone: str = Field(max_length=30)
    address: str = Field(max_length=300)


class ConfirmOrderInput(BaseModel):
    pass


PROPOSE_ORDER = "propose_order"
CONFIRM_ORDER = "confirm_order"


async def _not_executed(**_: Any) -> str:
    raise RuntimeError("Action tools are executed by dedicated graph nodes")


ACTION_TOOLS: list[BaseTool] = [
    StructuredTool.from_function(
        coroutine=_not_executed,
        name=PROPOSE_ORDER,
        description=(
            "Validate and price an order from the collected details. Returns a summary to "
            "show the customer. Does not place the order."
        ),
        args_schema=ProposeOrderInput,
    ),
    StructuredTool.from_function(
        coroutine=_not_executed,
        name=CONFIRM_ORDER,
        description="Place the most recently proposed order. Only after the customer confirmed it.",
        args_schema=ConfirmOrderInput,
    ),
]


async def _describe(session: Any, products: list[Product], *, detailed: bool = False) -> list[dict[str, Any]]:
    ids = [p.id for p in products]
    categories = await catalog_queries.load_categories(session, ids)
    variants = await catalog_queries.load_variants(session, ids, active_only=True)
    return [
        product_view(p, [c.name for c in categories.get(p.id, [])], variants.get(p.id, []), detailed=detailed)
        for p in products
    ]


def _search_products_tool(deps: AgentDeps) -> BaseTool:
    async def search_products(
        query: str = "",
        category: str | None = None,
        min_price: Decimal | None = None,
        max_price: Decimal | None = None,
        in_stock_only: bool = False,
        brand: str | None = None,
    ) -> str:
        async with deps.session_factory() as session:
            products = await product_service.search_products(
                session,
                deps.tenant_id,
                query,
                limit=SEARCH_LIMIT,
                category=category,
                min_price=min_price,
                max_price=max_price,
                in_stock=True if in_stock_only else None,
                brand=brand,
            )
            views = await _describe(session, products)
        if not views:
            return "No matching products." + (
                " Stock data may be unavailable for this store." if in_stock_only else ""
            )
        return json.dumps(views, ensure_ascii=False)

    return StructuredTool.from_function(
        coroutine=search_products,
        name="search_products",
        description=(
            "Search this store's products by name or keywords, optionally filtered by category, "
            "price range, brand or stock. Results include price, availability and variants."
        ),
        args_schema=SearchProductsInput,
    )


def _product_details_tool(deps: AgentDeps) -> BaseTool:
    async def get_product_details(product_id: str) -> str:
        try:
            parsed = uuid.UUID(product_id)
        except ValueError:
            return "Unknown product_id. Use a product_id returned by search_products."
        async with deps.session_factory() as session:
            product = await session.scalar(
                select(Product).where(
                    Product.id == parsed, Product.tenant_id == deps.tenant_id, Product.is_active.is_(True)
                )
            )
            if product is None:
                return "Product not found."
            (view,) = await _describe(session, [product], detailed=True)
        return json.dumps(view, ensure_ascii=False)

    return StructuredTool.from_function(
        coroutine=get_product_details,
        name="get_product_details",
        description=(
            "Full details of one product: description, brand, attributes, stock and every variant "
            "(options, price, availability)."
        ),
        args_schema=ProductDetailsInput,
    )


def _list_categories_tool(deps: AgentDeps) -> BaseTool:
    async def list_categories() -> str:
        async with deps.session_factory() as session:
            categories = await catalog_queries.list_categories(session, deps.tenant_id)
        shown = [c for c in categories if c.product_count > 0][:CATEGORY_LIMIT]
        if not shown:
            return "This store has no product categories."
        names = {c.id: c.name for c in categories}
        return json.dumps(
            [
                {"name": c.name, "product_count": c.product_count}
                | ({"parent": names[c.parent_id]} if c.parent_id in names else {})
                for c in shown
            ],
            ensure_ascii=False,
        )

    return StructuredTool.from_function(
        coroutine=list_categories,
        name="list_categories",
        description="List this store's product categories with how many products each has.",
        args_schema=ListCategoriesInput,
    )


def build_read_tools(deps: AgentDeps, *, with_memory: bool) -> list[BaseTool]:
    tools: list[BaseTool] = [
        _search_products_tool(deps),
        _product_details_tool(deps),
        _list_categories_tool(deps),
        *build_order_lookup_tools(deps),
    ]
    if with_memory:
        namespace = ("memories", str(deps.tenant_id), deps.customer_ref)
        tools += [
            create_manage_memory_tool(namespace=namespace),
            create_search_memory_tool(namespace=namespace),
        ]
    return tools
