from typing import Any

from langgraph.graph import MessagesState


class OrderState(MessagesState):
    pending_order: dict[str, Any] | None
    order_result: dict[str, Any] | None
