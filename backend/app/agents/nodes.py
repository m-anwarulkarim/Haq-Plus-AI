import logging
from typing import Any

from langchain_core.messages import (
    AIMessage,
    BaseMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
    trim_messages,
)
from langchain_core.tools import BaseTool
from pydantic import ValidationError

from app.agents import order_messages
from app.agents.deps import AgentDeps
from app.agents.prompts import build_system_prompt
from app.agents.state import OrderState
from app.agents.tools import CONFIRM_ORDER, PROPOSE_ORDER, ProposeOrderInput
from app.services import order_service, order_verify
from app.services.order_verify import (
    OrderVerificationFailedError,
    OrderVerificationUnavailableError,
)

logger = logging.getLogger(__name__)

MAX_HISTORY_MESSAGES = 40
MAX_QUOTE_ATTEMPTS = 2
TOOL_ERROR = "That action failed. Apologise briefly and ask the customer to try again."
NOT_YET_SHOWN = (
    "The customer has not seen this order summary yet. Show it and wait for their reply "
    "before calling confirm_order."
)


def _human_turns(state: OrderState) -> int:
    return sum(isinstance(message, HumanMessage) for message in state["messages"])


def _last_ai(state: OrderState) -> AIMessage:
    message = state["messages"][-1]
    assert isinstance(message, AIMessage)  # noqa: S101 - graph invariant: tools run after the assistant
    return message


def _error(call: dict[str, Any], text: str) -> ToolMessage:
    return ToolMessage(text, tool_call_id=call["id"], name=call["name"], status="error")


def _skipped(calls: list[dict[str, Any]], handled_id: str | None) -> list[ToolMessage]:
    return [_error(call, "Skipped: make one tool call at a time.") for call in calls if call["id"] != handled_id]


def _validation_text(exc: ValidationError) -> str:
    return "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors())[:300]


def repair_dangling_tool_calls(messages: list[BaseMessage]) -> list[BaseMessage]:
    """Answers tool calls left unanswered by an earlier failure so the LLM API never rejects the thread."""
    answered = {m.tool_call_id for m in messages if isinstance(m, ToolMessage)}
    repaired: list[BaseMessage] = []
    for message in messages:
        repaired.append(message)
        if isinstance(message, AIMessage):
            repaired.extend(
                _error(call, "That action did not complete.")
                for call in message.tool_calls
                if call["id"] not in answered
            )
    return repaired


def make_assistant(deps: AgentDeps, tools: list[BaseTool], *, with_memory: bool):
    llm = deps.llm.bind_tools(tools)
    system = SystemMessage(
        build_system_prompt(
            deps.tenant_name,
            with_memory=with_memory,
            assistant_instructions=deps.assistant_instructions,
            customer_name=deps.customer_name,
            customer_phone=deps.customer_phone,
            customer_email=deps.customer_email,
        )
    )

    async def assistant(state: OrderState) -> dict[str, Any]:
        history = trim_messages(
            repair_dangling_tool_calls(state["messages"]),
            max_tokens=MAX_HISTORY_MESSAGES,
            token_counter=len,
            strategy="last",
            start_on="human",
        )
        return {"messages": [await llm.ainvoke([system, *history])]}

    return assistant


def route_after_assistant(state: OrderState) -> str:
    calls = getattr(state["messages"][-1], "tool_calls", None) or []
    names = {call["name"] for call in calls}
    if CONFIRM_ORDER in names:
        return "submit_order"
    if PROPOSE_ORDER in names:
        return "validate_order"
    return "read_tools" if calls else "__end__"


def make_read_tools(registry: dict[str, BaseTool]):
    async def read_tools(state: OrderState) -> dict[str, Any]:
        outputs: list[ToolMessage] = []
        for call in _last_ai(state).tool_calls:
            tool = registry.get(call["name"])
            if tool is None:
                outputs.append(_error(call, "Unknown tool."))
                continue
            try:
                result = await tool.ainvoke(call)
            except ValidationError as exc:
                outputs.append(_error(call, f"Invalid arguments: {_validation_text(exc)}"))
                continue
            except Exception:
                logger.exception("Tool %s failed", call["name"])
                outputs.append(_error(call, TOOL_ERROR))
                continue
            outputs.append(
                result
                if isinstance(result, ToolMessage)
                else ToolMessage(str(result), tool_call_id=call["id"], name=call["name"])
            )
        return {"messages": outputs}

    return read_tools


async def _priced_proposal(deps: AgentDeps, args: ProposeOrderInput) -> dict[str, Any]:
    """Our proposal plus the store's current delivery charge.

    When the store reports a different price or availability, our catalog copy is refreshed and the
    order is priced once more, so the customer's first summary is already correct.
    """
    for attempt in range(MAX_QUOTE_ATTEMPTS):
        async with deps.session_factory() as session:
            proposal = await order_service.build_proposal(
                session,
                deps.tenant_id,
                [(line.product_id, line.quantity, line.variant_id) for line in args.items],
                args.customer_name,
                args.phone,
                args.address,
            )
            try:
                return await order_verify.quote_proposal(session, deps.tenant_id, proposal)
            except OrderVerificationFailedError as exc:
                if not exc.changed_items or attempt == MAX_QUOTE_ATTEMPTS - 1:
                    raise
    raise AssertionError("unreachable")  # pragma: no cover


def make_validate_order(deps: AgentDeps):
    async def validate_order(state: OrderState) -> dict[str, Any]:
        calls = _last_ai(state).tool_calls
        call = next(c for c in calls if c["name"] == PROPOSE_ORDER)
        pending: dict[str, Any] | None = None
        try:
            args = ProposeOrderInput.model_validate(call["args"])
            proposal = await _priced_proposal(deps, args)
            pending = {**proposal, "turn": _human_turns(state)}
            result = ToolMessage(
                order_service.proposal_summary(proposal), tool_call_id=call["id"], name=PROPOSE_ORDER
            )
        except ValidationError as exc:
            result = _error(call, f"Invalid order: {_validation_text(exc)}")
        except order_service.OrderValidationError as exc:
            result = _error(call, f"Invalid order: {exc}")
        except OrderVerificationFailedError as exc:
            result = _error(call, order_messages.quote_rejected(exc))
        except Exception:
            logger.exception("Order validation failed")
            result = _error(call, TOOL_ERROR)
        return {"messages": [result, *_skipped(calls, call["id"])], "pending_order": pending}

    return validate_order


def _submit_result(placed: order_service.PlacedOrder) -> str:
    number = placed.order_number
    if placed.status == "confirmed" and number:
        return (
            f"Order placed. The store's order number is {number}; tell the customer this number "
            f"(internal reference {placed.reference} only if asked). Total {placed.total} "
            f"{placed.currency}. Thank the customer."
        )
    if placed.status == "confirmed":
        return f"Order {placed.reference} placed. Total {placed.total} {placed.currency}. Thank the customer."
    if placed.status == "pending":
        return f"Order {placed.reference} is being processed. Tell the customer it will be confirmed shortly."
    return (
        f"Order {placed.reference} was recorded but could not be sent to the store. "
        "Tell the customer the store will follow up."
    )


def make_submit_order(deps: AgentDeps):
    async def submit_order(state: OrderState) -> dict[str, Any]:
        calls = _last_ai(state).tool_calls
        call = next(c for c in calls if c["name"] == CONFIRM_ORDER)
        proposal = state.get("pending_order")

        def reply(message: ToolMessage, **update: Any) -> dict[str, Any]:
            return {"messages": [message, *_skipped(calls, call["id"])], **update}

        if not proposal:
            return reply(_error(call, "No order is awaiting confirmation. Call propose_order first."))
        if _human_turns(state) <= proposal.get("turn", -1):
            return reply(_error(call, NOT_YET_SHOWN))

        try:
            async with deps.session_factory() as session:
                placed = await order_service.place_order(
                    session,
                    tenant_id=deps.tenant_id,
                    conversation_id=deps.conversation_id,
                    customer_ref=deps.customer_ref,
                    proposal=proposal,
                )
        except OrderVerificationFailedError as exc:
            # The store disagrees: drop the proposal so the customer must confirm a NEW summary.
            return reply(_error(call, order_messages.verification_failed(exc)), pending_order=None)
        except OrderVerificationUnavailableError:
            return reply(_error(call, order_messages.verification_unavailable()))
        except Exception:
            logger.exception("Order placement failed")
            return reply(_error(call, TOOL_ERROR))

        outcome = {
            "reference": placed.reference,
            "order_number": placed.order_number,
            "status": placed.status,
            "total": str(placed.total),
            "currency": placed.currency,
            "tracking_number": placed.tracking_number,
            "tracking_url": placed.tracking_url,
        }
        message = ToolMessage(_submit_result(placed), tool_call_id=call["id"], name=CONFIRM_ORDER)
        return reply(message, pending_order=None, order_result=outcome)

    return submit_order
