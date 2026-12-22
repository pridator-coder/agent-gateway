"""The policies from the build plan, as data.

scripts/seed_policies.py copies these into the policies table, and
tests/test_plan_policies.py runs scenarios against them, so the rules
you demo are the rules that are tested.

Priority decides which rule speaks first (lowest number first), and
the order here is a design decision worth defending:

  1  Rate limit              stops runaway loops, even for harmless tools
  5  Never delete records    a hard no, whoever is asking
  6  Internal email only     a hard no for any outside address
  7  Read-only tools         low-risk tools skip the approval rules below
  8  Long sessions           a person checks in after 20 calls
  10 Large refunds           a person approves refunds over ₹5,000
  20 Mask customer data      query results are redacted

Change COMPANY_EMAIL_PATTERN to your own domain.
"""
from typing import Any

COMPANY_EMAIL_PATTERN = r"@ourcompany\.com$"


def _when(*clauses: tuple[str, str, Any], match: str = "all") -> dict[str, Any]:
    return {"match": match, "clauses": [{"field": f, "op": op, "value": v} for f, op, v in clauses]}


POLICY_CATALOG: list[dict[str, Any]] = [
    {
        "name": "Rate limit",
        "tool_name": "*",
        "condition": _when(("session.calls_last_minute", "gt", 10)),
        "action": "block",
        "priority": 1,
        "public_reason": "Too many actions in a short time. Slow down and try again later.",
    },
    {
        "name": "Never delete records",
        "tool_name": "delete_record",
        "condition": _when(),
        "action": "block",
        "priority": 5,
        "public_reason": "Deleting records isn't permitted.",
    },
    {
        "name": "Internal email only",
        "tool_name": "send_email",
        "condition": _when(("args.to", "not_matches", COMPANY_EMAIL_PATTERN)),
        "action": "block",
        "priority": 6,
        # This one says what the rule is, on purpose: the agent can't act
        # sensibly (tell the user, or draft the email for a person to send)
        # without knowing email to outside addresses is off-limits.
        "public_reason": "Email can only be sent to internal company addresses.",
    },
    {
        "name": "Read-only tools are always allowed",
        "tool_name": "*",
        "condition": _when(("tool.risk_level", "eq", "low")),
        "action": "allow",
        "priority": 7,
        "public_reason": "This tool is classified as low risk and is permitted without additional approval.",
    },
    {
        "name": "Long sessions need approval",
        "tool_name": "*",
        "condition": _when(("session.call_count", "gt", 20)),
        "action": "require_approval",
        "priority": 8,
        "public_reason": "This session has made many calls. A reviewer needs to approve further actions.",
    },
    {
        "name": "Large refunds need approval",
        "tool_name": "refund_payment",
        "condition": _when(("args.amount", "gt", 5000)),
        "action": "require_approval",
        "priority": 10,
        "public_reason": "Refunds this large require human approval before execution.",
    },
    {
        "name": "Mask customer data",
        "tool_name": "query_database",
        "condition": _when(),
        "action": "redact",
        "priority": 20,
        "public_reason": "Customer data is masked to protect sensitive information.",
    },
]