"""Fire several approvals at the same held call at the same moment.

Run from the backend folder, with the API running:
    python -m scripts.race_approvals

Uses AGENT_API_KEY, REVIEWER_USERNAME and REVIEWER_PASSWORD from backend/.env.
Five copies of the same reviewer click Approve at once: exactly one wins
(201), everyone else is told it's already decided (409), and the tool runs once.
"""
import os
import threading

from dotenv import load_dotenv

from agent.gateway import Gateway
from evals.reviewer import Reviewer

API = os.environ.get("GATEWAY_URL", "http://localhost:8000")
CLICKS = 5


def main() -> None:
    load_dotenv()
    agent = Gateway(API, os.environ["AGENT_API_KEY"])
    username, password = os.environ["REVIEWER_USERNAME"], os.environ["REVIEWER_PASSWORD"]

    # 1. As the agent: start a session and make a call a policy holds.
    session_id = agent.start_session("Race test")
    held = agent.request(session_id, "refund_payment", {"customer_id": "cust_42", "amount": 7500})
    print(f"Held call {held['id']}: verdict {held['verdict']}")
    if held["verdict"] != "require_approval":
        raise SystemExit("Expected require_approval. Is the large-refund policy enabled?")

    # 2. Log in once per click, before the race, so logging in isn't part of it.
    reviewers = [Reviewer(API, username, password) for _ in range(CLICKS)]

    # 3. Everyone waits at the barrier, then all approve together.
    barrier = threading.Barrier(CLICKS)
    results: dict[int, tuple[int, str]] = {}

    def click(n: int) -> None:
        barrier.wait()
        response = reviewers[n].decide(held["id"], "approve")
        body = response.json()
        results[n] = (response.status_code, body.get("status") or body.get("detail"))

    threads = [threading.Thread(target=click, args=(n,)) for n in range(CLICKS)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    for n in range(CLICKS):
        code, message = results[n]
        print(f"  click {n + 1}: {code}  {message}")
    winners = sum(code == 201 for code, _ in results.values())
    print(f"\n{winners} decision recorded")
    agent.end_session(session_id, "completed")


if __name__ == "__main__":
    main()