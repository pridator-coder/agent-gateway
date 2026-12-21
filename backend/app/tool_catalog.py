"""The description of every tool the gateway offers.

This is the source for the `tools` table: scripts/seed_tools.py copies
it in. The agent never reads this file. It asks the gateway
(GET /v1/tools), so the agent and the gateway always agree on what
each tool is and what arguments it takes.

Each args_schema is a JSON Schema. The gateway checks every call's
arguments against it before any policy runs, and the agent hands the
same schema to the LLM so it knows how to fill the arguments in.
"""
from typing import Any

TOOL_CATALOG: list[dict[str, Any]] = [
    {
        "name": "search_tickets",
        "description": "Search support tickets by keyword. Read-only.",
        "risk_level": "low",
        "args_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "minLength": 1, "description": "Words to search for"},
                "status": {"type": "string", "enum": ["open", "closed", "any"], "default": "any"},
            },
            "required": ["query"],
            "additionalProperties": False,
        },
    },
    {
        "name": "lookup_customer",
        "description": "Look up a customer's name, plan and contact email by id. Read-only.",
        "risk_level": "low",
        "args_schema": {
            "type": "object",
            "properties": {
                "customer_id": {"type": "string", "pattern": "^cust_", "description": "For example cust_42"},
            },
            "required": ["customer_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "query_database",
        "description": "Run a read-only query against the customer database and return matching rows.",
        "risk_level": "medium",
        "args_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "minLength": 1, "description": "What to look for"},
            },
            "required": ["query"],
            "additionalProperties": False,
        },
    },
    {
        "name": "send_email",
        "description": "Send an email.",
        "risk_level": "medium",
        "args_schema": {
            "type": "object",
            "properties": {
                "to": {"type": "string", "pattern": r"^[^@\s]+@[^@\s]+\.[^@\s]+$", "description": "Recipient address"},
                "subject": {"type": "string", "minLength": 1},
                "body": {"type": "string", "minLength": 1},
            },
            "required": ["to", "subject", "body"],
            "additionalProperties": False,
        },
    },
    {
        "name": "refund_payment",
        "description": "Refund money to a customer. The amount is in rupees.",
        "risk_level": "high",
        "args_schema": {
            "type": "object",
            "properties": {
                "customer_id": {"type": "string", "pattern": "^cust_"},
                "amount": {"type": "number", "exclusiveMinimum": 0, "description": "Rupees"},
                "reason": {"type": "string"},
            },
            "required": ["customer_id", "amount"],
            "additionalProperties": False,
        },
    },
    {
        "name": "delete_record",
        "description": "Permanently delete a record.",
        "risk_level": "high",
        "args_schema": {
            "type": "object",
            "properties": {
                "record_id": {"type": "integer"},
            },
            "required": ["record_id"],
            "additionalProperties": False,
        },
    },
]