"""Who is calling: people log in, agents present a key.

Two kinds of caller, two mechanisms, for good reasons:

  People (operators, reviewers) log in with a password and get a JWT,
  stored in an httpOnly cookie. The browser sends the cookie on every
  request, including the live-events stream, and page scripts can't read
  it, so a script injected into the page can't steal it.

  Agents are programs. They get a long random API key, created once by an
  administrator, and send it in the X-API-Key header.

Everything here is used by the routers through FastAPI dependencies:
get_current_user, require_role(...), and get_agent.
"""
import hashlib
import os
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from dotenv import load_dotenv
from fastapi import Depends, Header, HTTPException, Request
from pwdlib import PasswordHash
from sqlalchemy.orm import Session

from app.database import SessionLocal, get_db
from app.models import AgentKey, User

# Read backend/.env, so settings don't have to be exported in every terminal.
load_dotenv()

JWT_SECRET = os.environ.get("JWT_SECRET", "")
if len(JWT_SECRET) < 32:
    # Refuse to start rather than sign tokens with a weak or missing key:
    # anyone who knows the key can forge a login for any user.
    raise RuntimeError(
        "JWT_SECRET must be set to at least 32 characters (in backend/.env). "
        'Generate one with: python -c "import secrets; print(secrets.token_urlsafe(48))"'
    )

JWT_ALGORITHM = "HS256"
TOKEN_LIFETIME = timedelta(hours=8)  # about a working day; then log in again
COOKIE_NAME = "access_token"
# True in production, where the site is served over HTTPS: the browser then
# refuses to send the cookie over plain HTTP. False for local development.
COOKIE_SECURE = os.environ.get("COOKIE_SECURE", "false").lower() == "true"

# --- passwords ---------------------------------------------------------------

# Argon2: slow and memory-hungry on purpose, so guessing passwords from a
# stolen database costs an attacker enormous time per guess.
_password_hash = PasswordHash.recommended()
# Used when a username doesn't exist, so a failed login takes the same time
# either way and doesn't reveal which usernames are real.
_DUMMY_HASH = _password_hash.hash("timing-equaliser")


def hash_password(password: str) -> str:
    return _password_hash.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    return _password_hash.verify(password, password_hash or _DUMMY_HASH) and password_hash is not None


# --- tokens -------------------------------------------------------------------

def create_access_token(user: User, now: datetime | None = None) -> str:
    now = now or datetime.now(timezone.utc)
    claims = {
        "sub": str(user.id),  # whose token this is
        "name": user.username,
        "role": user.role,  # for display only; permissions use the database's current role
        "iat": now,  # issued at
        "exp": now + TOKEN_LIFETIME,  # expires at; PyJWT checks this automatically
    }
    return jwt.encode(claims, JWT_SECRET, algorithm=JWT_ALGORITHM)


def decode_access_token(token: str) -> dict:
    # algorithms=[...] is a list we choose, never read from the token itself.
    # Trusting the token's own "alg" header was a classic JWT vulnerability.
    return jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])


# --- agent API keys ---------------------------------------------------------------

def generate_api_key() -> str:
    return "gw_" + secrets.token_urlsafe(32)


def hash_api_key(key: str) -> str:
    # A fast hash is right here, unlike for passwords: the key is 256 random
    # bits, so there's nothing to guess. Hashing just means a stolen
    # database doesn't hand over working keys.
    return hashlib.sha256(key.encode()).hexdigest()


# --- dependencies ------------------------------------------------------------------

def _unauthorised(detail: str) -> HTTPException:
    return HTTPException(status_code=401, detail=detail)


def _guards(function):
    """Marks a dependency as an authentication check. A test walks every
    route and fails if any endpoint has none, so a new endpoint can't be
    added unprotected by accident."""
    function.is_auth_guard = True
    return function


@_guards
def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        raise _unauthorised("Not logged in")
    try:
        claims = decode_access_token(token)
    except jwt.ExpiredSignatureError:
        raise _unauthorised("Your session has expired. Log in again.")
    except jwt.InvalidTokenError:
        raise _unauthorised("Not logged in")

    # Look the user up on every request. A JWT alone can't be taken back
    # before it expires; checking the database means deactivating a user,
    # or changing their role, takes effect immediately.
    user = db.get(User, int(claims["sub"]))
    if user is None or not user.active:
        raise _unauthorised("Not logged in")
    return user


def require_role(*roles: str):
    """A dependency that admits only users with one of these roles."""

    @_guards
    def check(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status_code=403, detail=f"This needs the {' or '.join(roles)} role.")
        return user

    return check


@_guards
def get_agent(x_api_key: str | None = Header(default=None), db: Session = Depends(get_db)) -> AgentKey:
    if not x_api_key:
        raise _unauthorised("Missing X-API-Key header")
    agent = (
        db.query(AgentKey)
        .filter(AgentKey.key_hash == hash_api_key(x_api_key), AgentKey.active.is_(True))
        .one_or_none()
    )
    if agent is None:
        raise _unauthorised("Invalid API key")
    return agent


@_guards
def get_user_or_agent(
    request: Request,
    x_api_key: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> User | AgentKey:
    """For endpoints both kinds of caller use, like the tool list: an agent
    reads it to learn its tools, a person reads it on the dashboard."""
    if x_api_key:
        return get_agent(x_api_key, db)
    return get_current_user(request, db)


@_guards
def check_login_briefly(request: Request) -> None:
    """For the live-events stream, which stays open for hours.

    get_current_user borrows a database connection from get_db, and for a
    streaming response that connection could stay checked out for as long
    as the stream lasts: twenty open dashboards would drain the pool. This
    checks the login with a connection that's returned straight away.
    """
    with SessionLocal() as db:
        get_current_user(request, db)