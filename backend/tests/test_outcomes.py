"""Unit tests for what the agent is told when it polls.

Run from the backend folder:  python -m pytest -v
"""
from types import SimpleNamespace

from app.outcomes import DENIED_MESSAGE, EXPIRED_MESSAGE, WAITING_MESSAGE, describe_outcome
from app.proxy import TOOL_FAILED_MESSAGE


# SimpleNamespace builds a throwaway object with whatever attributes we
# give it. describe_outcome only reads attributes, so these stand in
# for database rows without needing a database.
def call(verdict, result=None, error=None):
    return SimpleNamespace(verdict=verdict, result=result, error=error)


def approval(status, result=None, error=None, reviewer="asha", note="Looks fine"):
    return SimpleNamespace(status=status, result=result, error=error, reviewer=reviewer, note=note)


def test_held_call_with_no_decision_is_pending():
    view = describe_outcome(call("require_approval"), None)
    assert view.status == "pending"
    assert view.message == WAITING_MESSAGE


def test_approved_call_returns_the_result():
    view = describe_outcome(call("require_approval"), approval("approved", result={"status": "refunded"}))
    assert view.status == "completed"
    assert view.result == {"status": "refunded"}
    assert view.error is None


def test_approved_call_whose_tool_failed_reports_a_generic_error():
    view = describe_outcome(call("require_approval"), approval("approved", error="ConnectionError: db-7"))
    assert view.status == "completed"
    assert view.error == TOOL_FAILED_MESSAGE


def test_denied_call_is_refused():
    view = describe_outcome(call("require_approval"), approval("denied"))
    assert view.status == "refused"
    assert view.message == DENIED_MESSAGE
    assert view.result is None


def test_expired_call_is_refused():
    view = describe_outcome(call("require_approval"), approval("expired", reviewer=None, note=None))
    assert view.status == "refused"
    assert view.message == EXPIRED_MESSAGE


def test_reviewer_name_and_note_never_reach_the_agent():
    view = describe_outcome(
        call("require_approval"),
        approval("denied", reviewer="asha", note="This customer has a fraud history"),
    )
    assert "asha" not in str(view)
    assert "fraud" not in str(view)


def test_blocked_call_is_refused():
    assert describe_outcome(call("block"), None).status == "refused"


def test_allowed_call_is_completed_with_its_result():
    view = describe_outcome(call("allow", result={"status": "sent"}), None)
    assert view.status == "completed"
    assert view.result == {"status": "sent"}


def test_redacted_call_returns_the_stored_masked_result():
    view = describe_outcome(call("redact", result={"email": "[REDACTED EMAIL]"}), None)
    assert view.result == {"email": "[REDACTED EMAIL]"}