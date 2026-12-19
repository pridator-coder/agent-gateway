





"""Unit tests for carrying out decisions.

Run from the backend folder:  python -m pytest -v
"""
import pytest

from app.policy_engine import Decision
from app.proxy import TOOL_FAILED_MESSAGE, UNKNOWN_TOOL_MESSAGE, carry_out
from app.redaction import CARD_MASK, EMAIL_MASK


def decision(verdict, reason="Matched policy 'Test'"):
    return Decision(verdict=verdict, reason=reason, public_reason=None, policy_id=1)


class RecordingTool:
    """A fake tool runner that remembers whether it was called."""

    def __init__(self, result=None, error=None):
        self.result = result if result is not None else {"status": "ok"}
        self.error = error
        self.calls = []

    def __call__(self, tool_name, arguments):
        self.calls.append((tool_name, arguments))
        if self.error:
            raise self.error
        return self.result


# --- whether the tool runs at all -------------------------------------------

@pytest.mark.parametrize("verdict", ["block", "require_approval"])
def test_tool_does_not_run_unless_allowed(verdict):
    tool = RecordingTool()
    outcome = carry_out(decision(verdict), "delete_record", {}, execute=tool)
    assert tool.calls == []
    assert outcome.result is None


@pytest.mark.parametrize("verdict", ["allow", "redact"])
def test_tool_runs_when_allowed(verdict):
    tool = RecordingTool()
    carry_out(decision(verdict), "send_email", {"to": "x"}, execute=tool)
    assert tool.calls == [("send_email", {"to": "x"})]


# --- what comes back --------------------------------------------------------

def test_allow_returns_the_result_unchanged():
    tool = RecordingTool(result={"email": "jane@example.com"})
    outcome = carry_out(decision("allow"), "query_database", {}, execute=tool)
    assert outcome.result == {"email": "jane@example.com"}
    assert outcome.resolved


def test_redact_masks_the_result_and_records_how_much():
    tool = RecordingTool(result={"email": "jane@example.com", "card": "4111111111111111"})
    outcome = carry_out(decision("redact"), "query_database", {}, execute=tool)
    assert outcome.result == {"email": EMAIL_MASK, "card": CARD_MASK}
    assert outcome.reason.endswith("2 value(s) redacted")


def test_block_is_final():
    assert carry_out(decision("block"), "delete_record", {}).resolved


def test_require_approval_stays_open():
    assert not carry_out(decision("require_approval"), "refund_payment", {}).resolved


# --- when things go wrong ---------------------------------------------------

def test_unknown_tool_is_reported_not_raised():
    outcome = carry_out(decision("allow"), "launch_rockets", {})
    assert outcome.result is None
    assert outcome.error == "Unknown tool: launch_rockets"
    assert outcome.public_error == UNKNOWN_TOOL_MESSAGE


def test_failing_tool_is_reported_without_leaking_details():
    tool = RecordingTool(error=ConnectionError("db-internal-7:5432 refused"))
    outcome = carry_out(decision("allow"), "query_database", {}, execute=tool)
    assert "db-internal-7" in outcome.error
    assert outcome.public_error == TOOL_FAILED_MESSAGE
    assert "db-internal-7" not in outcome.public_error


# --- the real fake tools ----------------------------------------------------

def test_real_query_database_result_gets_masked():
    outcome = carry_out(decision("redact"), "query_database", {"query": "customers"})
    text = str(outcome.result)
    assert "jane@example.com" not in text
    assert "4111 1111 1111 1111" not in text
    assert "123-45-6789" not in text
    assert "cust_42" in text  # customer ids aren't sensitive by these rules