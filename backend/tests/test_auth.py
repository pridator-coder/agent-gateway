"""Unit tests for authentication: passwords, tokens, API keys, roles.

Run from the backend folder:  python -m pytest -v
"""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import jwt
import pytest
from fastapi import HTTPException
from starlette.requests import Request

from app.auth import (
    COOKIE_NAME,
    JWT_SECRET,
    create_access_token,
    decode_access_token,
    generate_api_key,
    get_current_user,
    hash_api_key,
    hash_password,
    require_role,
    verify_password,
)

ALICE = SimpleNamespace(id=1, username="alice", role="reviewer", active=True)


class FakeDB:
    """Stands in for the database session: get() returns our test users."""

    def __init__(self, *users):
        self.users = {u.id: u for u in users}

    def get(self, model, user_id):
        return self.users.get(user_id)


def request_with_cookie(token: str | None) -> Request:
    headers = [(b"cookie", f"{COOKIE_NAME}={token}".encode())] if token else []
    return Request({"type": "http", "headers": headers})


# --- passwords ---------------------------------------------------------------

def test_a_password_verifies_against_its_hash():
    stored = hash_password("correct horse battery")
    assert verify_password("correct horse battery", stored)
    assert not verify_password("wrong", stored)


def test_the_hash_is_not_the_password():
    stored = hash_password("correct horse battery")
    assert "correct horse" not in stored
    assert stored.startswith("$argon2")


def test_the_same_password_hashes_differently_each_time():
    # A random salt per hash: two users with the same password can't be spotted.
    assert hash_password("same") != hash_password("same")


def test_no_user_means_no_login_whatever_the_password():
    assert not verify_password("timing-equaliser", None)


# --- tokens -------------------------------------------------------------------

def test_a_token_carries_who_and_until_when():
    claims = decode_access_token(create_access_token(ALICE))
    assert claims["sub"] == "1"
    assert claims["role"] == "reviewer"
    assert claims["exp"] > claims["iat"]


def test_an_expired_token_is_refused():
    yesterday = datetime.now(timezone.utc) - timedelta(days=1)
    with pytest.raises(jwt.ExpiredSignatureError):
        decode_access_token(create_access_token(ALICE, now=yesterday))


def test_a_token_signed_with_another_key_is_refused():
    forged = jwt.encode({"sub": "1", "exp": datetime.now(timezone.utc) + timedelta(hours=1)}, "x" * 40, algorithm="HS256")
    with pytest.raises(jwt.InvalidSignatureError):
        decode_access_token(forged)


def test_an_unsigned_token_is_refused():
    # The "alg: none" attack: a token that claims it needs no signature.
    unsigned = jwt.encode({"sub": "1"}, key=None, algorithm="none")
    with pytest.raises(jwt.InvalidTokenError):
        decode_access_token(unsigned)


def test_an_edited_token_is_refused():
    token = create_access_token(ALICE)
    header, payload, signature = token.split(".")
    tampered = ".".join([header, payload[:-2] + ("A" if payload[-2] != "A" else "B") + payload[-1], signature])
    with pytest.raises(jwt.InvalidTokenError):
        decode_access_token(tampered)


# --- get_current_user ---------------------------------------------------------

def test_a_valid_cookie_gives_the_user():
    token = create_access_token(ALICE)
    assert get_current_user(request_with_cookie(token), FakeDB(ALICE)) is ALICE


@pytest.mark.parametrize("token", [None, "not-a-jwt"])
def test_no_or_garbage_cookie_is_401(token):
    with pytest.raises(HTTPException) as caught:
        get_current_user(request_with_cookie(token), FakeDB(ALICE))
    assert caught.value.status_code == 401


def test_a_deactivated_user_is_logged_out_at_once():
    # Their token is still valid, but the database says no: that's why the
    # user is looked up on every request.
    token = create_access_token(ALICE)
    disabled = SimpleNamespace(**{**vars(ALICE), "active": False})
    with pytest.raises(HTTPException) as caught:
        get_current_user(request_with_cookie(token), FakeDB(disabled))
    assert caught.value.status_code == 401


def test_an_expired_cookie_says_so():
    token = create_access_token(ALICE, now=datetime.now(timezone.utc) - timedelta(days=1))
    with pytest.raises(HTTPException) as caught:
        get_current_user(request_with_cookie(token), FakeDB(ALICE))
    assert "expired" in caught.value.detail


# --- roles ----------------------------------------------------------------------

def test_the_right_role_is_admitted():
    assert require_role("reviewer")(ALICE) is ALICE


def test_the_wrong_role_is_403():
    with pytest.raises(HTTPException) as caught:
        require_role("operator")(ALICE)
    assert caught.value.status_code == 403


# --- agent keys --------------------------------------------------------------------

def test_api_keys_are_long_random_and_recognisable():
    first, second = generate_api_key(), generate_api_key()
    assert first.startswith("gw_") and len(first) > 40
    assert first != second


def test_an_api_key_hash_is_stable_and_hides_the_key():
    key = generate_api_key()
    assert hash_api_key(key) == hash_api_key(key)
    assert key not in hash_api_key(key)
    assert len(hash_api_key(key)) == 64


def test_the_secret_is_strong():
    assert len(JWT_SECRET) >= 32