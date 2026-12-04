"""Read tools that let a customer ask about their own orders. See services/order_lookup.py for the
trust model: the model passes only what the customer says; the server decides what is proven."""

from langchain_core.tools import BaseTool, StructuredTool
from pydantic import BaseModel, Field

from app.agents.deps import AgentDeps
from app.services import order_lookup


class LookupOrderInput(BaseModel):
    order_reference: str = Field(
        max_length=100, description="The order number (the store's own) or the reference the customer states; either works"
    )
    phone: str | None = Field(
        default=None, max_length=40, description="Phone number the customer says was used on the order"
    )
    email: str | None = Field(
        default=None, max_length=320, description="Email the customer says was used on the order"
    )


class ListMyOrdersInput(BaseModel):
    phone: str | None = Field(
        default=None, max_length=40, description="Phone number the customer says was used on their orders"
    )
    email: str | None = Field(
        default=None, max_length=320, description="Email the customer says was used on their orders"
    )


def _context(deps: AgentDeps) -> order_lookup.LookupContext:
    return order_lookup.LookupContext(
        session_factory=deps.session_factory,
        tenant_id=deps.tenant_id,
        conversation_id=deps.conversation_id,
        customer_ref=deps.customer_ref,
    )


def build_order_lookup_tools(deps: AgentDeps) -> list[BaseTool]:
    ctx = _context(deps)

    async def lookup_order(
        order_reference: str, phone: str | None = None, email: str | None = None
    ) -> str:
        return await order_lookup.lookup_order(ctx, order_reference, phone, email)

    async def list_my_orders(phone: str | None = None, email: str | None = None) -> str:
        return await order_lookup.list_my_orders(ctx, phone, email)

    return [
        StructuredTool.from_function(
            coroutine=lookup_order,
            name="lookup_order",
            description=(
                "Status, items, total and tracking of ONE order. Orders placed in this chat need "
                "no proof; any other order needs the phone number or email used on it (pass "
                "what the customer says). Reply 'couldn't match' means it did not verify."
            ),
            args_schema=LookupOrderInput,
        ),
        StructuredTool.from_function(
            coroutine=list_my_orders,
            name="list_my_orders",
            description=(
                "The customer's recent orders: those placed in this chat plus, when they give the "
                "phone number or email used, orders placed with it."
            ),
            args_schema=ListMyOrdersInput,
        ),
    ]
