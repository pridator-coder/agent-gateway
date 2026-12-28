from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.auth import (
    COOKIE_NAME,
    COOKIE_SECURE,
    TOKEN_LIFETIME,
    create_access_token,
    get_current_user,
    verify_password,
)
from app.database import get_db
from app.models import User

router = APIRouter(prefix="/v1/auth", tags=["auth"])


class LoginRequest(BaseModel):
    username: str
    password: str


class Me(BaseModel):
    username: str
    role: str


@router.post("/login", response_model=Me)
def login(body: LoginRequest, response: Response, db: Session = Depends(get_db)) -> Me:
    user = db.query(User).filter(User.username == body.username).one_or_none()
    stored_hash = user.password_hash if user and user.active else None
    # verify_password does the same slow work whether or not the user exists,
    # and the message is the same for a wrong username and a wrong password,
    # so neither the timing nor the wording reveals which usernames are real.
    if not verify_password(body.password, stored_hash):
        raise HTTPException(status_code=401, detail="Incorrect username or password")

    response.set_cookie(
        COOKIE_NAME,
        create_access_token(user),
        max_age=int(TOKEN_LIFETIME.total_seconds()),
        httponly=True,  # page scripts can't read it, so injected scripts can't steal it
        samesite="strict",  # never sent with requests that start on another site
        secure=COOKIE_SECURE,  # HTTPS only, in production
    )
    return Me(username=user.username, role=user.role)


@router.post("/logout", status_code=204)
def logout(response: Response) -> None:
    response.delete_cookie(COOKIE_NAME, samesite="strict", secure=COOKIE_SECURE, httponly=True)


@router.get("/me", response_model=Me)
def me(user: User = Depends(get_current_user)) -> Me:
    return Me(username=user.username, role=user.role)