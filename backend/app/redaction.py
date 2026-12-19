"""Redaction: mask sensitive-looking values in a tool's result.

Pure functions, like policy_engine.py: plain data in, plain data out,
no database, so the tests can call them directly.

redact() walks any JSON-shaped value (dicts, lists, strings, numbers)
and returns a masked copy plus how many values it masked. The original
is never changed.
"""
import re
from typing import Any

CARD_MASK = "[REDACTED CARD]"
EMAIL_MASK = "[REDACTED EMAIL]"
ID_MASK = "[REDACTED ID]"

_EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")

# US Social Security number shape: 123-45-6789
_NATIONAL_ID = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")

# 13 to 19 digits, optionally split by single spaces or dashes.
# This alone also matches order numbers and tracking codes, so every
# candidate is double-checked with the Luhn checksum below.
_CARD_CANDIDATE = re.compile(r"\b(?:\d[ -]?){12,18}\d\b")


def luhn_valid(digits: str) -> bool:
    """The checksum every real card number satisfies.

    From the rightmost digit, double every second digit (subtracting 9
    if that gives more than 9), add everything up, and a valid number's
    total is a multiple of 10. A random 16-digit number passes only
    1 time in 10, so this cuts most false alarms.
    """
    total = 0
    for position, char in enumerate(reversed(digits)):
        n = int(char)
        if position % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


def _looks_like_card(text: str) -> bool:
    digits = re.sub(r"\D", "", text)
    return 13 <= len(digits) <= 19 and luhn_valid(digits)


def redact_text(text: str) -> tuple[str, int]:
    """Mask every sensitive-looking value inside one string."""
    count = 0

    def mask_with(label: str):
        def replace(match: re.Match[str]) -> str:
            nonlocal count
            count += 1
            return label
        return replace

    def mask_card(match: re.Match[str]) -> str:
        nonlocal count
        if not _looks_like_card(match.group()):
            return match.group()  # failed the checksum: leave it alone
        count += 1
        return CARD_MASK

    text = _EMAIL.sub(mask_with(EMAIL_MASK), text)
    text = _NATIONAL_ID.sub(mask_with(ID_MASK), text)
    text = _CARD_CANDIDATE.sub(mask_card, text)
    return text, count


def redact(value: Any) -> tuple[Any, int]:
    """Return a masked copy of any JSON-shaped value, and how many values were masked."""
    # bool first: in Python, True is also an int.
    if isinstance(value, bool) or value is None or isinstance(value, float):
        return value, 0

    if isinstance(value, int):
        # A card number can arrive as a JSON number, not just as text.
        if _looks_like_card(str(value)):
            return CARD_MASK, 1
        return value, 0

    if isinstance(value, str):
        return redact_text(value)

    if isinstance(value, list):
        total = 0
        masked_items = []
        for item in value:
            masked, n = redact(item)
            masked_items.append(masked)
            total += n
        return masked_items, total

    if isinstance(value, dict):
        # Keys are field names like "email", not data, so only values are checked.
        total = 0
        masked_dict = {}
        for key, item in value.items():
            masked, n = redact(item)
            masked_dict[key] = masked
            total += n
        return masked_dict, total

    return value, 0