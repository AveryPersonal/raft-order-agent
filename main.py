"""Entry point for the Raft order-query agent.

Usage:
    python main.py "Show me all orders where the buyer was located in Ohio and total value was over 500."
"""

import json
import logging
import sys

from agent.agent import run_agent
from agent.api_client import ApiError

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


def main() -> None:
    if len(sys.argv) > 1:
        query = " ".join(sys.argv[1:])
    else:
        query = input("Ask a question about orders: ")

    try:
        result = run_agent(query)
        print(json.dumps(result, indent=2))
    except ApiError as exc:
        logger.error("%s", exc)
        print(json.dumps({"error": str(exc), "orders": []}, indent=2))
        sys.exit(1)
    except ValueError as exc:
        logger.error("%s", exc)
        print(json.dumps({"error": str(exc), "orders": []}, indent=2))
        sys.exit(1)
    except Exception as exc:
        logger.exception("Unexpected error")
        print(json.dumps({"error": f"Unexpected error: {exc}", "orders": []}, indent=2))
        sys.exit(1)


if __name__ == "__main__":
    main()
