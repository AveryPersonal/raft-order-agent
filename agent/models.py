from typing import Optional

from pydantic import BaseModel, Field


class Order(BaseModel):
    """One parsed order from messy API text."""

    orderId: str = Field(description="Order ID, e.g. 1001")
    buyer: str = Field(description="Buyer full name")
    state: str = Field(description="Two-letter US state code, e.g. OH")
    total: float = Field(description="Order total in dollars")


class QueryClassification(BaseModel):
    """Whether the user's question is in scope for order analysis."""

    is_order_query: bool = Field(
        description="True only if the question can be answered using orderId, buyer, state, or total"
    )
    message: Optional[str] = Field(
        default=None,
        description="User-facing reminder when the question is out of scope",
    )


class QueryFilter(BaseModel):
    """Filters extracted from the user's natural language question."""

    state: Optional[str] = Field(default=None, description="Two-letter state code")
    min_total: Optional[float] = Field(default=None, description="Minimum order total")
    max_total: Optional[float] = Field(default=None, description="Maximum order total")
    buyer_contains: Optional[str] = Field(
        default=None, description="Buyer name must contain this text"
    )


class ParsedOrders(BaseModel):
    """Wrapper for structured output when parsing raw order text."""

    orders: list[Order]


class AgentResponse(BaseModel):
    """Final JSON shape returned to the user."""

    orders: list[Order]
