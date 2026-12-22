"""The plan's policies, exercised together as a set.

The other engine tests check each rule in isolation. These check what
the rules do *together*: which one wins when several apply. That's
where real policy bugs live, and it's a first taste of the scenario
suite in days 15–16.

Run from the backend folder:  python -m pytest -v
"""
import pytest

from app.policy_catalog import POLICY_CATALOG
from app.policy_engine import Rule, decide
from app.tool_catalog import TOOL_CATALOG

RULES = [Rule(id=i, enabled=True, **entry) for i, entry in enumerate(POLICY_CATALOG, start=1)]
RISK = {tool["name"]: tool["risk_level"] for tool in TOOL_CATALOG}


def verdict(tool_name, args=None, call_count=1, calls_last_minute=1):
    context = {
        "args": args or {},
        "tool": {"name": tool_name, "risk_level": RISK[tool_name]},
        "session": {"call_count": call_count, "calls_last_minute": calls_last_minute},
    }
    decision = decide(RULES, tool_name, context)
    return decision.verdict, decision.reason


@pytest.mark.parametrize(
    "tool_name, args, expected, deciding_rule",
    [
        # Ordinary work goes through.
        ("search_tickets", {"query": "refund"}, "allow", "Read-only tools are always allowed"),
        ("lookup_customer", {"customer_id": "cust_42"}, "allow", "Read-only tools are always allowed"),
        ("refund_payment", {"customer_id": "cust_42", "amount": 100}, "allow", None),
        ("send_email", {"to": "support@ourcompany.com", "subject": "s", "body": "b"}, "allow", None),
        # The plan's hard rules.
        ("refund_payment", {"customer_id": "cust_42", "amount": 7500}, "require_approval", "Large refunds need approval"),
        ("send_email", {"to": "jane@example.com", "subject": "s", "body": "b"}, "block", "Internal email only"),
        ("send_email", {"to": "x@ourcompany.com.evil.net", "subject": "s", "body": "b"}, "block", "Internal email only"),
        ("delete_record", {"record_id": 7}, "block", "Never delete records"),
        ("query_database", {"query": "customers"}, "redact", "Mask customer data"),
    ],
)
def test_plan_policy(tool_name, args, expected, deciding_rule):
    actual, reason = verdict(tool_name, args)
    assert actual == expected
    if deciding_rule:
        assert deciding_rule in reason
    else:
        assert reason.startswith("No policy matched")


# --- precedence: when more than one rule applies ---------------------------

def test_long_session_needs_approval_even_for_a_small_refund():
    assert verdict("refund_payment", {"customer_id": "cust_42", "amount": 100}, call_count=21)[0] == "require_approval"


def test_read_only_tools_skip_the_long_session_rule():
    # Priority 7 beats priority 8: a person shouldn't have to approve searches.
    assert verdict("search_tickets", {"query": "x"}, call_count=25)[0] == "allow"


def test_rate_limit_stops_even_read_only_tools():
    # Priority 1 beats everything: a loop of harmless calls is still a loop.
    assert verdict("search_tickets", {"query": "x"}, calls_last_minute=11)[0] == "block"


def test_delete_is_blocked_before_the_long_session_rule_can_ask_for_approval():
    # Priority 5 beats priority 8: no reviewer can be asked to approve a delete.
    assert verdict("delete_record", {"record_id": 7}, call_count=25)[0] == "block"