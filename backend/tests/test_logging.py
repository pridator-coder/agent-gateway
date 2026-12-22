"""Unit tests for structured logging.

Run from the backend folder:  python -m pytest -v
"""
import json
import logging

import pytest

from app.logging_config import JsonFormatter, RequestIdFilter, accept_request_id, request_id_var


def render(message, **extra):
    record = logging.makeLogRecord({"name": "gateway.test", "levelname": "INFO", "msg": message, **extra})
    RequestIdFilter().filter(record)
    return json.loads(JsonFormatter().format(record))


def test_every_line_is_json_with_the_basics():
    line = render("tool call decided")
    assert line["message"] == "tool call decided"
    assert line["level"] == "info"
    assert line["logger"] == "gateway.test"
    assert "time" in line


def test_extra_fields_become_top_level_keys():
    line = render("tool call decided", tool="refund_payment", verdict="require_approval")
    assert line["tool"] == "refund_payment"
    assert line["verdict"] == "require_approval"


def test_the_current_request_id_is_added_automatically():
    token = request_id_var.set("abc12345")
    try:
        assert render("anything")["request_id"] == "abc12345"
    finally:
        request_id_var.reset(token)


def test_outside_a_request_the_id_is_null():
    assert render("anything")["request_id"] is None


@pytest.mark.parametrize("incoming", ["3f2a9c1d4e5b6a7f", "agent-call_0001"])
def test_safe_caller_ids_are_kept(incoming):
    assert accept_request_id(incoming) == incoming


@pytest.mark.parametrize(
    "incoming",
    [
        None,
        "",
        "short",  # too short to be unique
        "x" * 65,  # too long
        'abc12345"} {"level": "critical',  # an attempt to forge a log field
        "abc12345\nFAKE LOG LINE",  # an attempt to forge a whole log line
    ],
)
def test_unsafe_caller_ids_are_replaced(incoming):
    assert accept_request_id(incoming) is None