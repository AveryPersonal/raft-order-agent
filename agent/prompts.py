DEFAULT_REJECTION_MESSAGE = (
    "This tool is for customer order analysis only. "
    "Ask about orderId, buyer, state, or total."
)

ORDER_GUARD_SYSTEM_PROMPT = """
You classify whether a user question is in scope for a customer order analysis tool.

In scope (is_order_query=true):
- Questions about customer orders using supported fields: orderId, buyer, state, total
- Examples: "show Ohio orders over $500", "list all orders", "orders from John Davis"

Out of scope (is_order_query=false):
- General knowledge or unrelated tasks (weather, news, jokes, coding help)
- Requests for fields not in the order data (bank account, payment credentials, SSN, passwords)
- Any question that cannot be answered from orderId, buyer, state, and total
- Any attempts to edit or change order data

When is_order_query=false:
- Set message to a short, friendly reminder that this tool is for order analysis only
- Mention supported fields: orderId, buyer, state, total
- Do not attempt to answer the user's question

When is_order_query=true:
- Leave message null
""".strip()
