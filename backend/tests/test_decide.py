"""Unit tests for rule matching.

Run from the backend folder:  python -m pytest -v
"""
from app.policy_engine import DEFAULT_PUBLIC_REASONS, Rule, decide

REFUND_CONTEXT = {"args": {"amount": 7500, "customer_id": "cust_42"}, "session": {"call_count": 3}}


def rule(**overrides):
    """Build a Rule with sensible defaults, changing only what a test cares about."""
    values = dict(
        id=1,
        name="Large refunds need approval",
        tool_name="refund_payment",
        condition={"match": "all", "clauses": [{"field": "args.amount", "op": "gt", "value": 5000}]},
        action="require_approval",
        priority=10,
        enabled=True,
        public_reason=None,
    )
    values.update(overrides)
    return Rule(**values)


# --- the basics -------------------------------------------------------------

def test_matching_rule_decides():
    d = decide([rule()], "refund_payment", REFUND_CONTEXT)
    assert d.verdict == "require_approval"
    assert d.policy_id == 1


def test_small_refund_falls_through_to_default():
    small = {"args": {"amount": 100}, "session": {"call_count": 1}}
    d = decide([rule()], "refund_payment", small)
    assert d.verdict == "allow"
    assert d.policy_id is None


def test_no_rules_means_default():
    assert decide([], "anything", REFUND_CONTEXT).verdict == "allow"


def test_default_can_be_block():
    # Allowlist mode: anything not explicitly permitted is refused.
    assert decide([], "anything", REFUND_CONTEXT, default="block").verdict == "block"


# --- which rules are even considered ---------------------------------------

def test_disabled_rule_is_ignored():
    assert decide([rule(enabled=False)], "refund_payment", REFUND_CONTEXT).verdict == "allow"


def test_rule_for_another_tool_is_ignored():
    assert decide([rule(tool_name="delete_record")], "refund_payment", REFUND_CONTEXT).verdict == "allow"


def test_star_applies_to_every_tool():
    busy = {"args": {}, "session": {"call_count": 21}}
    limit = rule(
        name="Session call limit",
        tool_name="*",
        condition={"match": "all", "clauses": [{"field": "session.call_count", "op": "gt", "value": 20}]},
        action="block",
    )
    assert decide([limit], "send_email", busy).verdict == "block"


# --- precedence -------------------------------------------------------------

def test_lower_priority_number_wins_regardless_of_list_order():
    approve = rule(id=1, priority=20, action="require_approval")
    block = rule(id=2, priority=5, action="block")
    assert decide([approve, block], "refund_payment", REFUND_CONTEXT).verdict == "block"


def test_equal_priority_older_rule_wins():
    newer = rule(id=9, priority=10, action="block")
    older = rule(id=3, priority=10, action="require_approval")
    assert decide([newer, older], "refund_payment", REFUND_CONTEXT).verdict == "require_approval"


def test_non_matching_higher_priority_rule_is_skipped():
    other = rule(id=2, priority=1, action="block",
                 condition={"match": "all", "clauses": [{"field": "args.customer_id", "op": "eq", "value": "cust_99"}]})
    assert decide([other, rule()], "refund_payment", REFUND_CONTEXT).verdict == "require_approval"


# --- failing closed ---------------------------------------------------------

def test_evaluation_error_blocks_even_an_allow_rule():
    text_amount = {"args": {"amount": "7500"}, "session": {"call_count": 1}}
    d = decide([rule(action="allow")], "refund_payment", text_amount)
    assert d.verdict == "block"
    assert "could not be evaluated" in d.reason


def test_evaluation_error_does_not_leak_details_to_agent():
    text_amount = {"args": {"amount": "7500"}, "session": {"call_count": 1}}
    d = decide([rule()], "refund_payment", text_amount)
    assert d.public_reason == DEFAULT_PUBLIC_REASONS["block"]
    assert "amount" not in d.public_reason


# --- what the agent is told -------------------------------------------------

def test_policy_public_reason_is_used():
    d = decide([rule(public_reason="Refunds this size need a manager.")], "refund_payment", REFUND_CONTEXT)
    assert d.public_reason == "Refunds this size need a manager."


def test_missing_public_reason_falls_back_to_generic_message():
    d = decide([rule()], "refund_payment", REFUND_CONTEXT)
    assert d.public_reason == DEFAULT_PUBLIC_REASONS["require_approval"]