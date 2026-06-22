import logging
import re
from typing import Optional

from agent.llm import get_llm
from agent.models import Order, ParsedOrders, QueryClassification, QueryFilter
from agent.prompts import ORDER_GUARD_SYSTEM_PROMPT

logger = logging.getLogger(__name__)

BATCH_SIZE = 5

# Backup when the model fails — matches the known dummy API format.
ORDER_REGEX = re.compile(
    r"Order (\d+): Buyer=([^,]+), Location=[^,]+,\s*(\w{2}),\s*Total=\$([\d.]+)"
)


def classify_user_query(query: str) -> QueryClassification:
    """Decide whether the user's question is in scope for order analysis."""
    logger.info("Classifying user query: %s", query)

    llm = get_llm()
    structured_llm = llm.with_structured_output(
        QueryClassification, method="function_calling"
    )

    classification = structured_llm.invoke(
        [
            ("system", ORDER_GUARD_SYSTEM_PROMPT),
            ("human", query),
        ]
    )

    logger.info(
        "Query classification: is_order_query=%s",
        classification.is_order_query,
    )
    return classification


def parse_user_question(query: str) -> QueryFilter:
    """Turn a natural language question into structured filters."""
    logger.info("Parsing user question: %s", query)

    llm = get_llm()
    structured_llm = llm.with_structured_output(QueryFilter)

    filters = structured_llm.invoke(
        [
            (
                "system",
                "You extract search filters from questions about orders. "
                "Return only the filters the user asked for. "
                "Use two-letter US state codes. "
                "Leave fields null if not mentioned.",
            ),
            ("human", query),
        ]
    )

    logger.info("Extracted filters: %s", filters.model_dump())
    return filters


def _parse_batch_with_llm(raw_texts: list[str]) -> list[Order]:
    """Parse one batch of raw order strings using the LLM."""
    llm = get_llm()
    # function_calling avoids completions.parse, which hangs on exacto for ParsedOrders
    structured_llm = llm.with_structured_output(ParsedOrders, method="function_calling")

    numbered = "\n".join(f"{i + 1}. {text}" for i, text in enumerate(raw_texts))

    result = structured_llm.invoke(
        [
            (
                "system",
                "Parse each order string into structured fields. "
                "Extract orderId, buyer, state (two-letter code), and total (number). "
                "Return one entry per input line. Do not invent orders.",
            ),
            ("human", numbered),
        ]
    )

    return result.orders


def _parse_with_regex(raw_text: str) -> Optional[Order]:
    """Backup parser for the known order text format."""
    match = ORDER_REGEX.search(raw_text)
    if not match:
        return None

    order_id, buyer, state, total = match.groups()
    return Order(
        orderId=order_id,
        buyer=buyer.strip(),
        state=state.upper(),
        total=float(total),
    )


def parse_raw_orders(raw_texts: list[str]) -> list[Order]:
    """Turn messy API text into structured orders, processing in small batches."""
    if not raw_texts:
        return []

    all_orders: list[Order] = []

    for start in range(0, len(raw_texts), BATCH_SIZE):
        batch = raw_texts[start : start + BATCH_SIZE]
        logger.info("Parsing batch %d–%d of %d", start + 1, start + len(batch), len(raw_texts))

        try:
            batch_orders = _parse_batch_with_llm(batch)
            all_orders.extend(batch_orders)
        except Exception as exc:
            logger.warning("LLM parse failed for batch, trying regex fallback: %s", exc)
            for raw_text in batch:
                order = _parse_with_regex(raw_text)
                if order:
                    all_orders.append(order)
                else:
                    logger.warning("Could not parse order: %s", raw_text)

    logger.info("Parsed %d orders from %d raw strings", len(all_orders), len(raw_texts))
    return all_orders


def validate_orders(orders: list[Order], raw_texts: list[str]) -> list[Order]:
    """Drop orders whose ID does not appear in the original API response."""
    valid_ids: set[str] = set()
    for text in raw_texts:
        match = re.search(r"Order (\d+):", text)
        if match:
            valid_ids.add(match.group(1))

    validated = [order for order in orders if order.orderId in valid_ids]
    dropped = len(orders) - len(validated)
    if dropped:
        logger.warning("Dropped %d orders not found in raw API data", dropped)

    logger.info("Validated %d orders", len(validated))
    return validated


def filter_orders(orders: list[Order], filters: QueryFilter) -> list[Order]:
    """Apply query filters in plain Python for deterministic results."""
    result = orders

    if filters.state:
        state = filters.state.upper()
        result = [o for o in result if o.state.upper() == state]

    if filters.min_total is not None:
        result = [o for o in result if o.total > filters.min_total]

    if filters.max_total is not None:
        result = [o for o in result if o.total < filters.max_total]

    if filters.buyer_contains:
        needle = filters.buyer_contains.lower()
        result = [o for o in result if needle in o.buyer.lower()]

    logger.info("Filtered to %d orders", len(result))
    return result
