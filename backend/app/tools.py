"""The tools the gateway can run, as simple fake implementations.

The agent never runs these itself: it asks the gateway, and the gateway
runs them only after the policy engine allows it. They return made-up
data, which is all the demo needs. Swapping one for a real API call
later changes nothing else in the system.

What each tool *is* (its description and argument schema) lives in
tool_catalog.py and the tools table. This file only holds what each
tool *does*. A test checks the two lists name the same tools.
"""
from collections.abc import Callable
from typing import Any

ToolResult = dict[str, Any]


class UnknownToolError(Exception):
    """The agent asked for a tool the gateway can't run."""


_CUSTOMERS = {
    "cust_42": {"name": "Jane Doe", "plan": "premium", "email": "jane@example.com"},
    "cust_43": {"name": "Raj Mehta", "plan": "basic", "email": "raj@example.in"},
}


def search_tickets(args: dict[str, Any]) -> ToolResult:
    tickets = [
        {"ticket_id": "T-1001", "customer_id": "cust_42", "status": "open",
         "subject": "Order arrived damaged, requesting refund of 7500"},
        {"ticket_id": "T-1002", "customer_id": "cust_43", "status": "closed",
         "subject": "Question about invoice"},
    ]
    query = args.get("query", "").lower()
    status = args.get("status", "any")
    matches = [
        t for t in tickets
        if any(word in t["subject"].lower() for word in query.split())
        and (status == "any" or t["status"] == status)
    ]
    return {"tickets": matches}


def lookup_customer(args: dict[str, Any]) -> ToolResult:
    customer_id = args.get("customer_id")
    customer = _CUSTOMERS.get(customer_id)
    if customer is None:
        return {"found": False, "customer_id": customer_id}
    return {"found": True, "customer_id": customer_id, **customer}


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


def send_email(args: dict[str, Any]) -> ToolResult:
    return {"status": "sent", "to": args.get("to"), "subject": args.get("subject", "")}


def refund_payment(args: dict[str, Any]) -> ToolResult:
    return {
        "status": "refunded",
        "customer_id": args.get("customer_id"),
        "amount": args.get("amount"),
    }


def delete_record(args: dict[str, Any]) -> ToolResult:
    return {"status": "deleted", "record_id": args.get("record_id")}


TOOLS: dict[str, Callable[[dict[str, Any]], ToolResult]] = {
    "search_tickets": search_tickets,
    "lookup_customer": lookup_customer,
    "query_database": query_database,
    "send_email": send_email,
    "refund_payment": refund_payment,
    "delete_record": delete_record,
}


def execute_tool(tool_name: str, args: dict[str, Any]) -> ToolResult:
    tool = TOOLS.get(tool_name)
    if tool is None:
        raise UnknownToolError(tool_name)
    return tool(args)