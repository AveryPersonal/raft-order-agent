import logging
from typing import Literal, TypedDict

from langgraph.graph import END, StateGraph

from agent.api_client import fetch_all_orders
from agent.models import AgentResponse, Order, QueryClassification, QueryFilter
from agent.prompts import DEFAULT_REJECTION_MESSAGE
from agent.steps import (
    classify_user_query,
    filter_orders,
    parse_raw_orders,
    parse_user_question,
    validate_orders,
)

logger = logging.getLogger(__name__)


class AgentState(TypedDict):
    query: str
    classification: QueryClassification
    raw_orders: list[str]
    filters: QueryFilter
    parsed_orders: list[Order]
    validated_orders: list[Order]
    result: dict


def _guard_query_node(state: AgentState) -> AgentState:
    classification = classify_user_query(state["query"])
    return {**state, "classification": classification}


def _route_after_guard(state: AgentState) -> Literal["fetch", "reject"]:
    if state["classification"].is_order_query:
        return "fetch"
    return "reject"


def _reject_node(state: AgentState) -> AgentState:
    classification = state["classification"]
    message = classification.message or DEFAULT_REJECTION_MESSAGE
    logger.info("Rejecting out-of-scope query: %s", message)
    return {
        **state,
        "result": {"orders": [], "message": message},
    }


def _fetch_node(state: AgentState) -> AgentState:
    raw_orders = fetch_all_orders()
    return {**state, "raw_orders": raw_orders}


def _parse_question_node(state: AgentState) -> AgentState:
    filters = parse_user_question(state["query"])
    return {**state, "filters": filters}


def _parse_orders_node(state: AgentState) -> AgentState:
    parsed_orders = parse_raw_orders(state["raw_orders"])
    return {**state, "parsed_orders": parsed_orders}


def _validate_node(state: AgentState) -> AgentState:
    validated_orders = validate_orders(state["parsed_orders"], state["raw_orders"])
    return {**state, "validated_orders": validated_orders}


def _filter_node(state: AgentState) -> AgentState:
    filtered = filter_orders(state["validated_orders"], state["filters"])
    response = AgentResponse(orders=filtered)
    return {**state, "result": response.model_dump()}


def _build_graph():
    graph = StateGraph(AgentState)

    graph.add_node("guard_query", _guard_query_node)
    graph.add_node("reject", _reject_node)
    graph.add_node("fetch", _fetch_node)
    graph.add_node("parse_question", _parse_question_node)
    graph.add_node("parse_orders", _parse_orders_node)
    graph.add_node("validate", _validate_node)
    graph.add_node("filter", _filter_node)

    graph.set_entry_point("guard_query")
    graph.add_conditional_edges(
        "guard_query",
        _route_after_guard,
        {"fetch": "fetch", "reject": "reject"},
    )
    graph.add_edge("reject", END)
    graph.add_edge("fetch", "parse_question")
    graph.add_edge("parse_question", "parse_orders")
    graph.add_edge("parse_orders", "validate")
    graph.add_edge("validate", "filter")
    graph.add_edge("filter", END)

    return graph.compile()


_agent = _build_graph()


def run_agent(query: str) -> dict:
    """Run the full agent pipeline and return clean JSON."""
    logger.info("Running agent for query: %s", query)

    final_state = _agent.invoke(
        {
            "query": query,
            "classification": QueryClassification(is_order_query=True),
            "raw_orders": [],
            "filters": QueryFilter(),
            "parsed_orders": [],
            "validated_orders": [],
            "result": {"orders": []},
        }
    )

    return final_state["result"]
