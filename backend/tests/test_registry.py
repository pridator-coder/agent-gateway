"""Unit tests for the registry check and the tool catalog.

Run from the backend folder:  python -m pytest -v
"""
import pytest
from jsonschema import Draft202012Validator

from app.proxy import UNKNOWN_TOOL_MESSAGE
from app.registry import DISABLED_TOOL_MESSAGE, ToolSpec, check_call
from app.tool_catalog import TOOL_CATALOG
from app.tools import TOOLS

REFUND_SCHEMA = next(t["args_schema"] for t in TOOL_CATALOG if t["name"] == "refund_payment")


def refund(enabled=True):
    return ToolSpec(name="refund_payment", args_schema=REFUND_SCHEMA, enabled=enabled)


# --- the check --------------------------------------------------------------

def test_valid_call_passes():
    assert check_call(refund(), "refund_payment", {"customer_id": "cust_42", "amount": 7500}) is None


def test_unknown_tool_is_blocked():
    d = check_call(None, "launch_rockets", {})
    assert d.verdict == "block"
    assert d.public_reason == UNKNOWN_TOOL_MESSAGE


def test_disabled_tool_is_blocked():
    d = check_call(refund(enabled=False), "refund_payment", {"customer_id": "cust_42", "amount": 1})
    assert d.verdict == "block"
    assert d.public_reason == DISABLED_TOOL_MESSAGE


def test_number_sent_as_text_is_caught_at_the_door():
    # Step 1's fail-closed rule caught this inside the engine. Now the
    # schema catches it first, with a message the agent can act on.
    d = check_call(refund(), "refund_payment", {"customer_id": "cust_42", "amount": "7500"})
    assert d.verdict == "block"
    assert "amount" in d.public_reason
    assert "number" in d.public_reason


@pytest.mark.parametrize(
    "arguments, expected_in_message",
    [
        ({"customer_id": "cust_42"}, "'amount' is a required property"),
        ({"customer_id": "cust_42", "amount": -5}, "amount"),
        ({"customer_id": "42", "amount": 10}, "customer_id"),
        ({"customer_id": "cust_42", "amount": 10, "bonus": True}, "'bonus' was unexpected"),
    ],
)
def test_invalid_arguments_are_explained(arguments, expected_in_message):
    d = check_call(refund(), "refund_payment", arguments)
    assert d.verdict == "block"
    assert expected_in_message in d.public_reason


def test_every_problem_is_reported_at_once():
    d = check_call(refund(), "refund_payment", {"amount": "lots"})
    assert "customer_id" in d.public_reason
    assert "amount" in d.public_reason


# --- the catalog ------------------------------------------------------------

def test_catalog_and_implementations_name_the_same_tools():
    # If someone adds a tool to one list and forgets the other, this fails.
    assert {t["name"] for t in TOOL_CATALOG} == set(TOOLS)


@pytest.mark.parametrize("tool", TOOL_CATALOG, ids=lambda t: t["name"])
def test_every_catalog_schema_is_valid_json_schema(tool):
    Draft202012Validator.check_schema(tool["args_schema"])


@pytest.mark.parametrize("tool", TOOL_CATALOG, ids=lambda t: t["name"])
def test_every_catalog_entry_has_a_known_risk_level(tool):
    assert tool["risk_level"] in {"low", "medium", "high"}