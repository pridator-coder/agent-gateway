"""Unit tests for the condition evaluator.

Run from the backend folder:  python -m pytest -v
"""
import pytest

from app.policy_engine import ConditionError, evaluate_clause, evaluate_condition


# A fixture is a reusable piece of test data. Any test that lists
# `context` as a parameter receives a fresh copy of this dict.
@pytest.fixture
def context():
    return {
        "args": {
            "amount": 7500,
            "customer_id": "cust_42",
            "to": "someone@external.com",
            "approved": True,
            "meta": {"region": "eu"},
        },
        "session": {"call_count": 21},
    }


def clause(field, op, value):
    return {"field": field, "op": op, "value": value}


# parametrize runs the same test once per row, and pytest reports
# each row separately, so a failure tells you exactly which case broke.
@pytest.mark.parametrize(
    "c, expected",
    [
        (clause("args.amount", "gt", 5000), True),
        (clause("args.amount", "gt", 7500), False),
        (clause("args.amount", "gte", 7500), True),
        (clause("args.amount", "lt", 10000), True),
        (clause("args.amount", "lte", 7499), False),
        (clause("args.customer_id", "eq", "cust_42"), True),
        (clause("args.customer_id", "neq", "cust_42"), False),
        (clause("args.customer_id", "in", ["cust_1", "cust_42"]), True),
        (clause("args.customer_id", "not_in", ["cust_1", "cust_42"]), False),
        (clause("args.to", "matches", r"@external\.com$"), True),
        (clause("args.to", "matches", r"@ourcompany\.com$"), False),
        (clause("args.to", "not_matches", r"@ourcompany\.com$"), True),
        (clause("args.to", "not_matches", r"@external\.com$"), False),
        (clause("session.call_count", "gt", 20), True),
        (clause("args.meta.region", "eq", "eu"), True),
    ],
)
def test_operators(c, expected, context):
    assert evaluate_clause(c, context) is expected


def test_missing_field_does_not_match(context):
    assert evaluate_clause(clause("args.currency", "eq", "USD"), context) is False


def test_missing_nested_field_does_not_match(context):
    assert evaluate_clause(clause("args.amount.cents", "gt", 0), context) is False


def test_number_sent_as_text_is_rejected_not_ignored(context):
    context["args"]["amount"] = "7500"
    with pytest.raises(ConditionError):
        evaluate_clause(clause("args.amount", "gt", 5000), context)


def test_boolean_is_not_treated_as_a_number(context):
    with pytest.raises(ConditionError):
        evaluate_clause(clause("args.approved", "gt", 0), context)


def test_invalid_pattern_raises(context):
    with pytest.raises(ConditionError):
        evaluate_clause(clause("args.to", "matches", "[unclosed"), context)


def test_unknown_operator_raises(context):
    with pytest.raises(ConditionError):
        evaluate_clause(clause("args.amount", "between", [1, 2]), context)


def test_all_needs_every_clause(context):
    condition = {"match": "all", "clauses": [
        clause("args.amount", "gt", 5000),
        clause("args.customer_id", "eq", "someone_else"),
    ]}
    assert evaluate_condition(condition, context) is False


def test_any_needs_one_clause(context):
    condition = {"match": "any", "clauses": [
        clause("args.amount", "gt", 5000),
        clause("args.customer_id", "eq", "someone_else"),
    ]}
    assert evaluate_condition(condition, context) is True


@pytest.mark.parametrize("match", ["all", "any"])
def test_no_clauses_always_matches(match, context):
    assert evaluate_condition({"match": match, "clauses": []}, context) is True


def test_not_matches_on_a_missing_field_does_not_match(context):
    # Same rule as every other operator: a condition about something the
    # call doesn't have never fires. For send_email, the schema makes "to"
    # required, so this can't be used to slip past the domain rule.
    assert evaluate_clause(clause("args.cc", "not_matches", r"@ourcompany\.com$"), context) is False


def test_lookalike_domain_does_not_count_as_internal(context):
    # The $ anchors the pattern to the end of the address, so a domain that
    # merely contains the company's name still counts as outside.
    context["args"]["to"] = "attacker@ourcompany.com.evil.net"
    assert evaluate_clause(clause("args.to", "not_matches", r"@ourcompany\.com$"), context) is True