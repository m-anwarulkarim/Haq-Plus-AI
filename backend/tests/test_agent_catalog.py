import json
import uuid
from typing import Any

import httpx
import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.agents.deps import AgentDeps
from app.agents.tools import build_read_tools
from app.db.session import SessionFactory
from app.models import OrderItem, Product, ProductVariant
from app.services import order_service
from app.services.availability import availability, shortage
from tests.fake_llm import ScriptedChat, call, say
from tests.helpers import bearer, make_tenant, storefront
from tests.helpers_catalog import SHOP_MAPPING, authed, seeded_shop, shop_item, shop_payload
from tests.test_chat_flow import DETAILS, send

CALLER = {"customer_ref": "cust-0001-abcdefgh"}


def deps_for(tenant_id: uuid.UUID) -> AgentDeps:
    return AgentDeps(
        tenant_id=tenant_id,
        tenant_name="Acme",
        customer_ref="c1",
        conversation_id=uuid.uuid4(),
        session_factory=SessionFactory,
        llm=ScriptedChat(script=[]),
    )


async def run_tool(tenant_id: uuid.UUID, name: str, **args: Any) -> str:
    tools = {t.name: t for t in build_read_tools(deps_for(tenant_id), with_memory=False)}
    return await tools[name].ainvoke(args)


async def test_search_returns_price_stock_categories_and_variants(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    await seeded_shop(client, store, issued)

    raw = await run_tool(issued.tenant.id, "search_products", query="shirt")

    (shirt,) = json.loads(raw)
    assert shirt["sku"] == "SKU-1" and shirt["price"] == "2500.00" and shirt["brand"] == "Aarong"
    assert sorted(shirt["categories"]) == ["Men", "Shirts"]
    assert shirt["availability"] == "in_stock" and "stock_quantity" not in shirt
    by_label = {v["label"]: v for v in shirt["variants"]}
    medium, large = by_label["size: M, color: Red"], by_label["size: L, color: Red"]
    assert medium["price"] == "2600.00" and medium["availability"] == "in_stock" and medium["stock_quantity"] == 3
    assert large["price"] == "2500.00" and large["availability"] == "out_of_stock"  # inherits the product price
    uuid.UUID(medium["variant_id"])


async def test_unknown_stock_is_reported_as_unknown_never_invented(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    store(authed({"data": {"items": [{"id": 1, "name": "Mystery Box", "price_cents": 1000}]}}))
    await client.put("/api/v1/integrations", json={"products_url": "https://store.test/products", "orders_url": "https://store.test/orders",
                     "auth_token": "Bearer store-token", "products_mapping": SHOP_MAPPING}, headers=bearer(issued))
    await client.post("/api/v1/integrations/sync", headers=bearer(issued))

    (box,) = json.loads(await run_tool(issued.tenant.id, "search_products", query="mystery"))

    assert box["availability"] == "unknown" and "stock_quantity" not in box
    assert "categories" not in box and "variants" not in box


async def test_search_filters(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    await seeded_shop(client, store, issued)
    tid = issued.tenant.id

    async def found(**args: Any) -> list[str]:
        raw = await run_tool(tid, "search_products", **args)
        return [] if raw.startswith("No matching") else sorted(p["name"] for p in json.loads(raw))

    assert await found(category="Shirts") == ["Linen Shirt"]
    assert await found(category="Men") == ["Linen Shirt"]
    assert await found(min_price="2000") == ["Linen Shirt"]
    assert await found(max_price="1000") == ["Silk Scarf"]
    assert await found(in_stock_only=True) == ["Linen Shirt"]
    assert await found(brand="aarong", query="scarf") == ["Silk Scarf"]
    assert await found(query="SKU-2") == ["Silk Scarf"]
    assert await found(category="Missing") == []
    assert await found() == ["Linen Shirt", "Silk Scarf"]
    assert "Stock data may be unavailable" in await run_tool(tid, "search_products", in_stock_only=True, category="Accessories")


async def test_search_inputs_are_validated_and_errors_reach_the_model(client: AsyncClient, store: Any, use_script: Any) -> None:
    issued = await make_tenant("acme")
    await seeded_shop(client, store, issued)
    llm = use_script([
        call("search_products", {"query": "x", "min_price": "50", "max_price": "10"}),
        say("Sorry."),
    ])

    await send(client, issued, "cheap stuff")

    tool_text = [str(m.content) for m in llm.seen[1] if m.type == "tool"]
    assert tool_text and tool_text[0].startswith("Invalid arguments") and "min_price" in tool_text[0]


async def test_catalog_tools_are_tenant_isolated(client: AsyncClient, store: Any) -> None:
    acme = await make_tenant("acme")
    other = await make_tenant("other")
    products = await seeded_shop(client, store, acme)

    assert (await run_tool(other.tenant.id, "search_products", query="shirt")).startswith("No matching")
    assert await run_tool(other.tenant.id, "get_product_details", product_id=products["1"]["id"]) == "Product not found."
    assert "no product categories" in await run_tool(other.tenant.id, "list_categories")


async def test_product_details_and_categories_tools(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    products = await seeded_shop(client, store, issued)

    details = json.loads(await run_tool(issued.tenant.id, "get_product_details", product_id=products["1"]["id"]))
    categories = json.loads(await run_tool(issued.tenant.id, "list_categories"))
    bad = await run_tool(issued.tenant.id, "get_product_details", product_id="nope")

    assert details["attributes"] == {"Fabric": "Linen", "Origin": "Bangladesh"} and details["tags"] == ["summer", "cotton"]
    assert {v["sku"] for v in details["variants"]} == {"SH-M", "SH-L"}
    assert {c["name"]: c["product_count"] for c in categories} == {"Men": 1, "Shirts": 1, "Accessories": 1}
    assert next(c for c in categories if c["name"] == "Shirts")["parent"] == "Men"
    assert bad.startswith("Unknown product_id")


async def test_inactive_products_are_invisible_to_the_assistant(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    products = await seeded_shop(client, store, issued)
    async with SessionFactory() as session:
        product = await session.get(Product, uuid.UUID(products["1"]["id"]))
        assert product is not None
        product.is_active = False
        await session.commit()

    assert (await run_tool(issued.tenant.id, "search_products", query="shirt")).startswith("No matching")
    assert await run_tool(issued.tenant.id, "get_product_details", product_id=products["1"]["id"]) == "Product not found."


def test_availability_rules() -> None:
    assert availability(None, None) == "unknown"
    assert availability(True, None) == "in_stock" and availability(False, 5) == "out_of_stock"
    assert availability(None, 0) == "out_of_stock" and availability(None, 2) == "in_stock"
    assert shortage(None, None, 99) is None
    assert shortage(True, None, 99) is None
    assert shortage(None, 3, 3) is None and shortage(None, 3, 4) == "has only 3 left"
    assert shortage(False, None, 1) == "is out of stock" and shortage(None, 0, 1) == "is out of stock"


async def proposal(tenant_id: uuid.UUID, *lines: tuple[Any, ...]) -> dict[str, Any]:
    async with SessionFactory() as session:
        return await order_service.build_proposal(session, tenant_id, list(lines), "Rahim", "01712345678", "Dhaka")


async def test_variant_price_overrides_and_inherits(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    products = await seeded_shop(client, store, issued)
    shirt = products["1"]
    in_stock = next(v for v in shirt["variants"] if v["external_id"] == "v-m")

    built = await proposal(issued.tenant.id, (shirt["id"], 2, in_stock["id"]))

    (line,) = built["lines"]
    assert line["unit_price"] == "2600.00" and built["total"] == "5200.00"
    assert line["variant_external_id"] == "v-m" and line["variant_label"] == "size: M, color: Red"
    assert "(size: M, color: Red)" in order_service.proposal_summary(built)


async def test_orders_for_variant_products_need_a_variant_choice(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    products = await seeded_shop(client, store, issued)

    with pytest.raises(order_service.OrderValidationError, match="several variants"):
        await proposal(issued.tenant.id, (products["1"]["id"], 1))


@pytest.mark.parametrize(
    ("external_id", "quantity", "message"),
    [("v-l", 1, "is out of stock"), ("v-m", 4, "has only 3 left")],
)
async def test_known_variant_shortages_block_the_proposal(client: AsyncClient, store: Any, external_id: str, quantity: int, message: str) -> None:
    issued = await make_tenant("acme")
    products = await seeded_shop(client, store, issued)
    variant = next(v for v in products["1"]["variants"] if v["external_id"] == external_id)

    with pytest.raises(order_service.OrderValidationError, match=message):
        await proposal(issued.tenant.id, (products["1"]["id"], quantity, variant["id"]))


async def test_split_lines_of_one_variant_are_checked_together(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    products = await seeded_shop(client, store, issued)
    variant = next(v for v in products["1"]["variants"] if v["external_id"] == "v-m")

    with pytest.raises(order_service.OrderValidationError, match="has only 3 left"):
        await proposal(issued.tenant.id, (products["1"]["id"], 2, variant["id"]), (products["1"]["id"], 2, variant["id"]))


async def test_product_level_stock_rules(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    products = await seeded_shop(client, store, issued)
    scarf = products["2"]  # tracked stock of 0

    with pytest.raises(order_service.OrderValidationError, match="Silk Scarf is out of stock"):
        await proposal(issued.tenant.id, (scarf["id"], 1))

    async with SessionFactory() as session:
        row = await session.get(Product, uuid.UUID(scarf["id"]))
        assert row is not None
        row.stock_quantity, row.in_stock = 2, True
        await session.commit()
    ok = await proposal(issued.tenant.id, (scarf["id"], 2))
    with pytest.raises(order_service.OrderValidationError, match="has only 2 left"):
        await proposal(issued.tenant.id, (scarf["id"], 3))
    assert ok["total"] == "1999.00"


async def test_unknown_stock_never_blocks_an_order(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    store(authed({"data": {"items": [{"id": 1, "name": "Mug", "price_cents": 1000}]}}))
    await client.put("/api/v1/integrations", json={"products_url": "https://store.test/products", "orders_url": "https://store.test/orders",
                     "auth_token": "Bearer store-token", "products_mapping": SHOP_MAPPING}, headers=bearer(issued))
    await client.post("/api/v1/integrations/sync", headers=bearer(issued))
    mug = (await client.get("/api/v1/products", headers=bearer(issued))).json()[0]

    built = await proposal(issued.tenant.id, (mug["id"], 50))

    assert built["total"] == "500.00"


async def test_variant_ids_are_validated_and_scoped(client: AsyncClient, store: Any) -> None:
    acme = await make_tenant("acme")
    other = await make_tenant("other")
    products = await seeded_shop(client, store, acme)
    other_products = await seeded_shop(client, store, other)
    shirt_id = products["1"]["id"]
    foreign_variant = other_products["1"]["variants"][0]["id"]
    own_variant = products["1"]["variants"][0]["id"]

    with pytest.raises(order_service.OrderValidationError, match="Unknown variant id"):
        await proposal(acme.tenant.id, (shirt_id, 1, "not-a-uuid"))
    with pytest.raises(order_service.OrderValidationError, match="Variant not available"):
        await proposal(acme.tenant.id, (shirt_id, 1, foreign_variant))
    with pytest.raises(order_service.OrderValidationError, match="Variant not available"):
        await proposal(acme.tenant.id, (products["2"]["id"], 1, own_variant))
    async with SessionFactory() as session:
        variant = await session.get(ProductVariant, uuid.UUID(own_variant))
        assert variant is not None
        variant.is_active = False
        await session.commit()
    with pytest.raises(order_service.OrderValidationError, match="Variant not available"):
        await proposal(acme.tenant.id, (shirt_id, 1, own_variant))


async def test_a_two_tuple_line_still_works_for_products_without_variants(client: AsyncClient, store: Any) -> None:
    issued = await make_tenant("acme")
    store(authed({"data": {"items": [shop_item(5, "Plain Cap", 50000)]}}))
    await client.put("/api/v1/integrations", json={"products_url": "https://store.test/products", "orders_url": "https://store.test/orders",
                     "auth_token": "Bearer store-token", "products_mapping": SHOP_MAPPING}, headers=bearer(issued))
    await client.post("/api/v1/integrations/sync", headers=bearer(issued))
    cap = (await client.get("/api/v1/products", headers=bearer(issued))).json()[0]

    built = await proposal(issued.tenant.id, (cap["id"], 1))

    assert built["total"] == "500.00" and "variant_id" not in built["lines"][0]


async def test_chat_order_with_a_variant_reaches_the_store_with_variant_details(client: AsyncClient, store: Any, use_script: Any) -> None:
    issued = await make_tenant("acme")
    pushed: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST":
            pushed.append(request)
            return httpx.Response(200, json={"order_id": "S-9"})
        return httpx.Response(200, json=shop_payload())

    store(authed(handler))
    await client.put("/api/v1/integrations", json={"products_url": "https://store.test/products", "orders_url": "https://store.test/orders",
                     "auth_token": "Bearer store-token", "products_mapping": SHOP_MAPPING}, headers=bearer(issued))
    await client.post("/api/v1/integrations/sync", headers=bearer(issued))
    shirt = next(p for p in (await client.get("/api/v1/products", headers=bearer(issued))).json() if p["external_id"] == "1")
    variant = next(v for v in shirt["variants"] if v["external_id"] == "v-m")
    use_script([
        call("propose_order", {"items": [{"product_id": shirt["id"], "quantity": 2, "variant_id": variant["id"]}], **DETAILS}),
        say("2 x Linen Shirt (M, Red), total 5200. Confirm?"),
        call("confirm_order", {}),
        say("Placed!"),
    ])

    first = await send(client, issued, "2 medium red shirts, Rahim 01712345678, Dhaka")
    final = await send(client, issued, "yes", first.json()["conversation_id"])

    assert final.json()["order"]["status"] == "confirmed" and final.json()["order"]["total"] == "5200.00"
    (request,) = pushed
    (item,) = json.loads(request.content)["items"]
    assert item == {
        "product_id": "1", "name": "Linen Shirt", "quantity": 2, "unit_price": "2600.00",
        "variant_id": "v-m", "variant_label": "size: M, color: Red",
    }  # fmt: skip
    async with SessionFactory() as session:
        stored = (await session.scalars(select(OrderItem))).one()
    assert (stored.variant_external_id, stored.variant_label) == ("v-m", "size: M, color: Red")


async def test_out_of_stock_proposals_fail_with_a_message_the_model_can_relay(client: AsyncClient, store: Any, use_script: Any) -> None:
    issued = await make_tenant("acme")
    products = await seeded_shop(client, store, issued)
    llm = use_script([
        call("propose_order", {"items": [{"product_id": products["2"]["id"], "quantity": 1}], **DETAILS}),
        say("Sorry, that scarf is sold out."),
    ])

    response = await send(client, issued, "one scarf please, Rahim 01712345678, Dhaka")

    tool_text = [str(m.content) for m in llm.seen[1] if m.type == "tool"]
    assert response.json()["order"] is None
    assert tool_text == ["Invalid order: Silk Scarf is out of stock"]
    assert storefront(issued)  # keeps the helper import used
