"""Fire several approvals at the same held call at the same moment.

Run from the backend folder, with the API running:
    python scripts/race_approvals.py

Expected: exactly one 201 (that reviewer's decision counts) and 409s
for everyone else, and the tool run****actly once.
"""
import json
import threading
import urllib.error
import urllib.request

API = "http://localhost:8000"
REVIEWERS = ["asha", "ben", "chen", "dina", "eli"]


def post(path, body):
    request = urllib.request.Request(
        f"{API}{path}",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read())


# 1. Start a session, then make a call that a policy holds for approval.
status, session = post("/v1/sessions", {"agent_name": "race-script", "task": "Race test"})
status, held = post("/v1/tool-calls", {
    "session_id": session["id"],
    "tool_name": "refund_payment",
    "arguments": {"amount": 7500, "customer_id": "cust_42"},
})
print(f"Held call {held['id']}: verdict {held['verdict']}")
if held["verdict"] != "require_approval":
    raise SystemExit("Expected require_approval. Is the large-refund policy enabled?")

# 2. Every reviewer waits at the barrier, then all click Approve together.
barrier = threading.Barrier(len(REVIEWERS))
results = {}


def review(name):
    barrier.wait()
    results[name] = post("/v1/approvals", {
        "tool_call_id": held["id"],
        "decision": "approve",
        "reviewer": name,
    })


threads = [threading.Thread(target=review, args=(name,)) for name in REVIEWERS]
for t in threads:
    t.start()
for t in threads:
    t.join()

# 3. Report.
for name in REVIEWERS:
    code, body = results[name]
    print(f"{name:>5}: {code}  {body.get('status') or body.get('detail')}")

winners = [name for name, (code, _) in results.items() if code == 201]
print(f"\n{len(winners)} decision recorded (winner: {', '.join(winners) or 'none'})")
post(f"/v1/sessions/{session['id']}/end", {"status": "completed"})