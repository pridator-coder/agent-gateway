"""Create a dashboard user.

Run from the backend folder:
    python -m scripts.create_user alice reviewer
    python -m scripts.create_user omar operator

You'll be asked for the password twice; it isn't shown as you type.
"""
import argparse
import getpass
import sys

from app.auth import hash_password
from app.database import SessionLocal
from app.models import User

MIN_PASSWORD_LENGTH = 10


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m scripts.create_user")
    parser.add_argument("username")
    parser.add_argument("role", choices=["operator", "reviewer"])
    parser.add_argument("--password", help="for scripts only; otherwise you'll be asked")
    args = parser.parse_args()

    password = args.password
    if password is None:
        password = getpass.getpass("Password: ")
        if getpass.getpass("Again: ") != password:
            sys.exit("The passwords didn't match.")
    if len(password) < MIN_PASSWORD_LENGTH:
        sys.exit(f"Use at least {MIN_PASSWORD_LENGTH} characters.")

    with SessionLocal() as db:
        if db.query(User).filter(User.username == args.username).one_or_none():
            sys.exit(f"User '{args.username}' already exists.")
        db.add(User(username=args.username, password_hash=hash_password(password), role=args.role))
        db.commit()
    print(f"Created {args.role} '{args.username}'.")


if __name__ == "__main__":
    main()