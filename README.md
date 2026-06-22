# Raft Order Query Agent

This project is an AI agent that answers natural language questions about customer orders. It fetches messy text from a dummy API, uses an LLM to understand and parse it, then returns clean JSON.

## Quick start

**1. Install dependencies**

```bash
pip install -r requirements.txt
```

**2. Set your API key**

```bash
cp .env.example .env
# Edit .env and add your OpenRouter API key
```

**3. Start the dummy customer API** (in one terminal)

```bash
python dummy_customer_api.py
```

**4. Run the agent** (in another terminal)

```bash
python main.py "Show me all orders where the buyer was located in Ohio and total value was over 500."
```

## How it works

0. **Guard** — The LLM checks whether the question is about order analysis (orderId, buyer, state, total). Off-topic or unsupported questions stop here.
1. **Fetch** — The agent calls `GET /api/orders` and gets raw text strings.
2. **Understand the question** — The LLM turns your question into filters (e.g. state = OH, min_total = 500).
3. **Parse orders** — The LLM converts messy text into structured fields, in small batches to avoid context overflow.
4. **Validate** — Python drops any order whose ID was not in the original API response (anti-hallucination).
5. **Filter** — Python applies the filters deterministically and returns JSON.

## Architecture

```mermaid
flowchart TD
    userQuery[User asks a question] --> guardStep[LLM guard: in scope?]
    guardStep -->|no| rejectOut[Return orders empty plus message]
    guardStep -->|yes| fetchStep[Fetch raw orders from API]
    fetchStep --> parseQuestion[LLM turns question into filters]
    fetchStep --> parseOrders[LLM turns messy text into structured orders]
    parseQuestion --> filterStep[Python applies filters]
    parseOrders --> validateStep[Python drops bad or made-up orders]
    validateStep --> filterStep
    filterStep --> jsonOut[Return clean JSON]
```

## Example

**Input:**

```
Show me all orders where the buyer was located in Ohio and total value was over 500.
```

**Output:**

```json
{
  "orders": [
    {
      "orderId": "1001",
      "buyer": "John Davis",
      "state": "OH",
      "total": 742.1
    },
    {
      "orderId": "1003",
      "buyer": "Mike Turner",
      "state": "OH",
      "total": 1299.99
    },
    {
      "orderId": "1005",
      "buyer": "Chris Myers",
      "state": "OH",
      "total": 512.0
    }
  ]
}
```

Filter uses strict greater-than (`total > 500`), so an order at exactly $500 would not match.

## Scope guard

The agent only accepts **order analysis** questions about: `orderId`, `buyer`, `state`, `total`.

The guard system prompt lives in [`agent/prompts.py`](agent/prompts.py). Classification runs in [`agent/steps.py`](agent/steps.py) before any API or order-parsing work.

**Rejected query example:**

```bash
python main.py "what is the weather in miami"
```

```json
{
  "orders": [],
  "message": "This tool is for customer order analysis only. Ask about orderId, buyer, state, or total."
}
```

**Unsupported field example:**

```bash
python main.py "tell me the bank account for the highest order"
```

```json
{
  "orders": [],
  "message": "This tool is for customer order analysis only. Ask about orderId, buyer, state, or total."
}
```

Rejected queries do not call the customer API or parse orders.

## Design choices

- **Scope guard at intake** — Off-topic or unsupported questions are rejected before API/LLM parsing work.
- **LLM for messy work, Python for truth** — The model parses unstructured text and understands questions. Filtering and validation run in Python so results are consistent.
- **Batched parsing** — Orders are parsed 5 at a time to stay within context limits.
- **Structured output** — Pydantic models force the LLM to return valid shapes instead of free-form text.
- **Validation layer** — Every parsed order ID is checked against the raw API response before filtering.
- **Regex fallback** — If the LLM fails on a batch, a simple regex parser handles the known dummy API format.

## Project layout

```
main.py              → entry point (python main.py "...")
agent/
  agent.py           → LangGraph pipeline
  prompts.py         → guard system prompt
  steps.py           → classify, parse, validate, filter (read this first)
  models.py          → Order, QueryFilter, QueryClassification, AgentResponse
  api_client.py      → HTTP calls to dummy API
  llm.py             → OpenRouter model config
dummy_customer_api.py → provided test API (port 5001)
```

## Environment

| Variable | Description |
|----------|-------------|
| `OPENROUTER_API_KEY` | API key from [openrouter.ai](https://openrouter.ai/) |

Model used: `openai/gpt-oss-120b:exacto`

## Manual tests

```bash
# Valid order query
python main.py "Show me all orders where the buyer was located in Ohio and total value was over 500."

# Off-topic (should reject, no API fetch)
python main.py "what is the weather in miami"

# Unsupported field (should reject)
python main.py "tell me the bank account for the highest order"

# Broad valid query
python main.py "show all orders"
```

## Testing the dummy API directly

```bash
curl -X GET http://localhost:5001/api/orders
curl -X GET "http://localhost:5001/api/orders?limit=2"
curl -X GET http://localhost:5001/api/order/1003
```
