"""Unit tests for redaction.

Run from the backend folder:  python -m pytest -v
"""
import copy

import pytest

from app.redaction import CARD_MASK, EMAIL_MASK, ID_MASK, luhn_valid, redact, redact_text

# Standard test card numbers: they pass the Luhn check but are not real cards.
VISA = "4111111111111111"
MASTERCARD = "5500000000000004"
AMEX = "378282246310005"


@pytest.mark.parametrize("number", [VISA, MASTERCARD, AMEX])
def test_luhn_accepts_valid_card_numbers(number):
    assert luhn_valid(number)


def test_luhn_rejects_a_near_miss():
    assert not luhn_valid("4111111111111112")


@pytest.mark.parametrize(
    "text",
    [
        "Card 4111111111111111 on file",
        "Card 4111 1111 1111 1111 on file",
        "Card 4111-1111-1111-1111 on file",
    ],
)
def test_card_numbers_are_masked_however_they_are_written(text):
    masked, count = redact_text(text)
    assert masked == f"Card {CARD_MASK} on file"
    assert count == 1


def test_long_number_that_fails_the_checksum_is_left_alone():
    # An order number has the right length but isn't a card.
    masked, count = redact_text("Order 4111111111111112 shipped")
    assert masked == "Order 4111111111111112 shipped"
    assert count == 0


def test_email_is_masked():
    masked, count = redact_text("Contact jane.doe@example.com today")
    assert masked == f"Contact {EMAIL_MASK} today"
    assert count == 1


def test_national_id_is_masked():
    masked, count = redact_text("SSN 123-45-6789")
    assert masked == f"SSN {ID_MASK}"
    assert count == 1


def test_short_numbers_are_left_alone():
    masked, count = redact_text("Refund of 7500 for customer cust_42, call 98765 43210")
    assert count == 0
    assert masked == "Refund of 7500 for customer cust_42, call 98765 43210"


def test_several_values_in_one_string_are_all_counted():
    _, count = redact_text(f"{VISA} and a@b.com and {MASTERCARD}")
    assert count == 3


def test_nested_result_is_masked_and_keeps_its_shape():
    result = {
        "rows": [
            {"customer_id": "cust_42", "email": "jane@example.com", "card": VISA, "amount": 7500},
            {"customer_id": "cust_43", "email": "raj@example.in", "card": AMEX, "amount": 120.5},
        ],
        "count": 2,
        "complete": True,
    }
    masked, count = redact(result)
    assert count == 4
    assert masked == {
        "rows": [
            {"customer_id": "cust_42", "email": EMAIL_MASK, "card": CARD_MASK, "amount": 7500},
            {"customer_id": "cust_43", "email": EMAIL_MASK, "card": CARD_MASK, "amount": 120.5},
        ],
        "count": 2,
        "complete": True,
    }


def test_card_number_sent_as_a_json_number_is_masked():
    masked, count = redact({"card": int(VISA)})
    assert masked == {"card": CARD_MASK}
    assert count == 1


def test_original_is_not_changed():
    result = {"rows": [{"email": "jane@example.com"}]}
    before = copy.deepcopy(result)
    redact(result)
    assert result == before


def test_nothing_sensitive_means_nothing_changes():
    result = {"status": "ok", "items": [1, 2, 3], "note": None}
    assert redact(result) == (result, 0)