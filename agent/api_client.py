import logging

import requests

logger = logging.getLogger(__name__)

API_BASE_URL = "http://localhost:5001"
DEFAULT_TIMEOUT_SECONDS = 10


class ApiError(Exception):
    """Raised when the customer API cannot be reached or returns an error."""


def fetch_all_orders(limit: int = 100) -> list[str]:
    """Fetch raw order strings from the customer API."""
    url = f"{API_BASE_URL}/api/orders"
    logger.info("Fetching orders from %s (limit=%d)", url, limit)

    try:
        response = requests.get(
            url,
            params={"limit": limit},
            timeout=DEFAULT_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
    except requests.ConnectionError as exc:
        logger.error("Could not connect to customer API at %s", API_BASE_URL)
        raise ApiError(
            "Customer API is not running. Start it with: python dummy_customer_api.py"
        ) from exc
    except requests.Timeout as exc:
        logger.error("Customer API timed out after %d seconds", DEFAULT_TIMEOUT_SECONDS)
        raise ApiError("Customer API timed out.") from exc
    except requests.HTTPError as exc:
        logger.error("Customer API returned HTTP error: %s", exc)
        raise ApiError(f"Customer API error: {exc}") from exc

    data = response.json()
    if data.get("status") != "ok":
        raise ApiError(f"Unexpected API response: {data}")

    raw_orders = data.get("raw_orders", [])
    logger.info("Fetched %d raw orders", len(raw_orders))
    return raw_orders
