"""A reviewer, for scripts that need to approve or deny held calls.

Deliberately separate from the agent's gateway client: an agent must never
be able to approve its own calls, so that power lives only here, behind a
reviewer's login.
"""
import httpx


class Reviewer:
    def __init__(self, base_url: str, username: str, password: str):
        # httpx keeps the login cookie and sends it with every later request.
        self._http = httpx.Client(base_url=base_url, timeout=30)
        response = self._http.post("/v1/auth/login", json={"username": username, "password": password})
        if response.status_code != 200:
            raise SystemExit(f"Couldn't log in as reviewer '{username}': {response.json().get('detail')}")
        if response.json()["role"] != "reviewer":
            raise SystemExit(f"'{username}' is not a reviewer")
        self.username = username

    def decide(self, tool_call_id: int, decision: str, note: str | None = None) -> httpx.Response:
        return self._http.post(
            "/v1/approvals",
            json={"tool_call_id": tool_call_id, "decision": decision, "note": note},
        )