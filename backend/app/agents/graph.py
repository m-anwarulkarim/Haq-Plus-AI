from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.store.base import BaseStore

from app.agents.deps import AgentDeps
from app.agents.nodes import (
    make_assistant,
    make_read_tools,
    make_submit_order,
    make_validate_order,
    route_after_assistant,
)
from app.agents.state import OrderState
from app.agents.tools import ACTION_TOOLS, build_read_tools


def build_order_graph(
    deps: AgentDeps,
    *,
    checkpointer: BaseCheckpointSaver,
    store: BaseStore | None,
) -> CompiledStateGraph:
    with_memory = store is not None
    read_tools = build_read_tools(deps, with_memory=with_memory)

    builder = StateGraph(OrderState)
    builder.add_node("assistant", make_assistant(deps, [*read_tools, *ACTION_TOOLS], with_memory=with_memory))
    builder.add_node("read_tools", make_read_tools({tool.name: tool for tool in read_tools}))
    builder.add_node("validate_order", make_validate_order(deps))
    builder.add_node("submit_order", make_submit_order(deps))

    builder.add_edge(START, "assistant")
    builder.add_conditional_edges(
        "assistant",
        route_after_assistant,
        {
            "read_tools": "read_tools",
            "validate_order": "validate_order",
            "submit_order": "submit_order",
            "__end__": END,
        },
    )
    for node in ("read_tools", "validate_order", "submit_order"):
        builder.add_edge(node, "assistant")

    return builder.compile(checkpointer=checkpointer, store=store)
