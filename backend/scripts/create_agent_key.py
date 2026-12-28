"""Create an API key for an agent.

Run from the backend folder:
    python -m scripts.create_agent_key support-agent

The key is printed once and never stored, only its hash. Copy it into the
agent's environment (AGENT_API_KEY) straight away.
"""
import argparse

from app.auth import generate_api_key, hash_api_key
from app.database import SessionLocal
from app.models import AgentKey


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m scripts.create_agent_key")
    parser.add_argument("name", help="the agent's name, as it will appear on its sessions")
    args = parser.parse_args()

    key = generate_api_key()
    with SessionLocal() as db:
        db.add(AgentKey(name=args.name, key_hash=hash_api_key(key), prefix=key[:11]))
        db.commit()
    print(f"API key for '{args.name}' (shown once, copy it now):\n\n  {key}\n")


if __name__ == "__main__":
    main()