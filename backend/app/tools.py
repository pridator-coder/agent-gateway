"""The tools the gateway can run, as simple fake implementations.

The agent never runs these itself: it asks the gateway, and the gateway
runs them only after the policy engine allows it. They return made-up
data, which is all the demo needs. Swapping one for a real API call
later changes nothing else in the system.

TOOLS doubles as a list of everything that can run at all: a tool name
that isn't in it can never execute, whatever the policies say.
"""
from collections.abc import Callable
from typing import Any

ToolResult = dict[str, Any]


class UnknownToolError(Exception):
    """The agent asked for a tool the gateway doesn't have."""


def refund_payment(args: dict[str, Any]) -> ToolResult:
    return {
        "status": "refunded",
        "customer_id": args.get("customer_id"),
        "amount": args.get("amount"),
    }


def send_email(args: dict[str, Any]) -> ToolResult:
    return {"status": "sent", "to": args.get("to"), "subject": args.get("subject", "")}


def query_database(args: dict[str, Any]) -> ToolResult:
    # Deliberately full of sensitive-looking values, so the redaction
    # policy from the plan has something to catch.
    return {
        "query": args.get("query", ""),
        "rows": [
            {"customer_id": "cust_42", "name": "Jane Doe", "email": "jane@example.com",
             "card": "4111 1111 1111 1111", "ssn": "123-45-6789"},
            {"customer_id": "cust_43", "name": "Raj Mehta", "email": "raj@example.in",
             "card": "5500-0000-0000-0004", "ssn": "987-65-4321"},
        ],
    }


def delete_record(args: dict[str, Any]) -> ToolResult:
    return {"status": "deleted", "record_id": args.get("record_id")}


TOOLS: dict[str, Callable[[dict[str, Any]], ToolResult]] = {
    "refund_payment": refund_payment,
    "send_email": send_email,
    "query_database": query_database,
    "delete_record": delete_record,
}


def execute_tool(tool_name: str, args: dict[str, Any]) -> ToolResult:
    tool = TOOLS.get(tool_name)
    if tool is None:
        raise UnknownToolError(tool_name)
    return tool(args)
