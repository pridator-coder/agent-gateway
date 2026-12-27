"""Unit tests for input validation at the API boundary.

Run from the backend folder:  python -m pytest -v
"""
import pytest
from pydantic import ValidationError

from app.policy_catalog import POLICY_CATALOG
from app.schemas import MAX_ARGUMENTS_BYTES, PolicyCreate, ToolCallRequest


def policy(**condition_clause):
    clause = {"field": "args.amount", "op": "gt", "value": 5000, **condition_clause}
    return {
        "name": "Test",
        "tool_name": "refund_payment",
        "condition": {"match": "all", "clauses": [clause]},
        "action": "require_approval",
        "priority": 10,
    }


def test_a_valid_policy_passes():
    PolicyCreate(**policy())


@pytest.mark.parametrize("entry", POLICY_CATALOG, ids=lambda e: e["name"])
def test_every_catalog_policy_passes(entry):
    # The seed data must obey the same rules as anything typed into the form.
    PolicyCreate(**entry)


@pytest.mark.parametrize(
    "clause, problem",
    [
        # Patterns
        ({"op": "matches", "value": "[unclosed"}, "invalid pattern"),
        ({"op": "not_matches", "value": "a" * 201}, "limited to 200"),
        ({"op": "matches", "value": 5}, "pattern as text"),
        # Values that don't suit the operator
        ({"op": "gt", "value": "5000"}, "must be a number"),
        ({"op": "gt", "value": True}, "must be a number"),
        ({"op": "in", "value": []}, "non-empty list"),
        ({"op": "eq", "value": ["a", "b"]}, "use 'in'"),
        # Fields that don't exist, so the policy would silently never fire
        ({"field": "session.call_cnt"}, "unknown field"),
        ({"field": "amount"}, "unknown field"),
        ({"field": "args."}, "unknown field"),
    ],
)
def test_bad_clauses_are_refused(clause, problem):
    with pytest.raises(ValidationError, match=problem):
        PolicyCreate(**policy(**clause))


@pytest.mark.parametrize("field", ["args.amount", "args.meta.region", "session.calls_last_minute", "tool.risk_level"])
def test_known_fields_are_accepted(field):
    PolicyCreate(**policy(field=field, op="eq", value="x"))


@pytest.mark.parametrize(
    "change",
    [
        {"tool_name": "Refund Payment"},  # not a tool name
        {"priority": -1},
        {"priority": 10_001},
        {"public_reason": "x" * 501},
        {"name": ""},
    ],
)
def test_bad_policy_fields_are_refused(change):
    with pytest.raises(ValidationError):
        PolicyCreate(**{**policy(), **change})


def test_too_many_clauses_are_refused():
    body = policy()
    body["condition"]["clauses"] = body["condition"]["clauses"] * 21
    with pytest.raises(ValidationError):
        PolicyCreate(**body)


def test_oversized_tool_arguments_are_refused():
    with pytest.raises(ValidationError, match="limit"):
        ToolCallRequest(session_id="s", tool_name="send_email", arguments={"body": "x" * MAX_ARGUMENTS_BYTES})


def test_normal_tool_arguments_pass():
    ToolCallRequest(session_id="s", tool_name="send_email", arguments={"to": "a@b.com", "subject": "s", "body": "b"})


def test_a_policy_saved_under_older_rules_can_still_be_read():
    # Written before field names were checked: the strict schema refuses it,
    # but reading it back must still work.
    from types import SimpleNamespace

    from app.schemas import PolicyRead

    old_row = SimpleNamespace(
        id=1, name="Old", tool_name="refund_payment", action="block", priority=5, enabled=False,
        public_reason=None,
        condition={"match": "all", "clauses": [{"field": "session.call_cnt", "op": "gt", "value": "3"}]},
    )
    assert PolicyRead.model_validate(old_row).condition.clauses[0].field == "session.call_cnt"