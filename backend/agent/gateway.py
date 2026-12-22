"""The agent's only connection to the outside world: the gateway.

Every tool the agent "has" is really a request to the gateway, which
decides, runs the tool if allowed, and answers. This file turns those
answers into plain text the model can read.
"""
import json
import time
import uuid
from dataclasses import dataclass
from typing import Any

import httpx


@dataclass(frozen=True)
class ToolOutcome:
    ok: bool  # did the tool run successfully?
    text: str  # what the model is told
    verdict: str  # the gateway's verdict, for the terminal printout
    request_id: str = ""  # find this call in the gateway's logs
    waited_for_approval: bool = False


class Gateway:
    def __init__(self, base_url: str, poll_seconds: float = 2.0, max_wait_seconds: float = 20 * 60):
        self._http = httpx.Client(base_url=base_url, timeout=30)
        self._poll_seconds = poll_seconds
        # Longer than the gateway's approval timeout (15 minutes), so the
        # gateway's own expiry is what normally ends a wait, not this.
        self._max_wait_seconds = max_wait_seconds

    # --- sessions ----------------------------------------------------------

    def start_session(self, agent_name: str, task: str) -> str:
        response = self._http.post("/v1/sessions", json={"agent_name": agent_name, "task": task})
        response.raise_for_status()
        return response.json()["id"]

    def end_session(self, session_id: str, status: str, usage: dict[str, int] | None = None) -> None:
        self._http.post(f"/v1/sessions/{session_id}/end", json={"status": status, "usage": usage})

    # --- tools ----------------------------------------------------------------

    def list_tools(self) -> list[dict[str, Any]]:
        """The enabled tools, in the shape LLM providers expect for tool calling."""
        response = self._http.get("/v1/tools")
        response.raise_for_status()
        return [
            {
                "type": "function",
                "function": {
                    "name": tool["name"],
                    "description": tool["description"],
                    # The same schema the gateway validates against.
                    "parameters": tool["args_schema"],
                },
            }
            for tool in response.json()
            if tool["enabled"]
        ]

    def request(
        self, session_id: str, tool_name: str, arguments: dict[str, Any], usage: dict[str, int] | None = None
    ) -> dict[str, Any]:
        """Send one tool call and return the gateway's immediate answer.

        The agent picks the request id and sends it as X-Request-ID, so the
        same id appears in the agent's output and in every gateway log line
        about this call. The answer comes back with "request_id" added.
        """
        request_id = uuid.uuid4().hex
        response = self._http.post(
            "/v1/tool-calls",
            json={"session_id": session_id, "tool_name": tool_name, "arguments": arguments, "usage": usage},
            headers={"X-Request-ID": request_id},
        )
        response.raise_for_status()
        return {**response.json(), "request_id": request_id}

    def decide(self, tool_call_id: int, decision: str, reviewer: str, note: str | None = None) -> None:
        """Approve or deny a held call, as a reviewer would from the dashboard."""
        self._http.post(
            "/v1/approvals",
            json={"tool_call_id": tool_call_id, "decision": decision, "reviewer": reviewer, "note": note},
        ).raise_for_status()

    def call_tool(
        self, session_id: str, tool_name: str, arguments: dict[str, Any], on_wait=None, usage: dict[str, int] | None = None
    ) -> ToolOutcome:
        decision = self.request(session_id, tool_name, arguments, usage)
        verdict = decision["verdict"]
        request_id = decision["request_id"]

        if verdict == "require_approval":
            if on_wait:
                on_wait(decision["message"])
            outcome = self._wait_for_decision(decision["id"])
            return ToolOutcome(**{**outcome.__dict__, "request_id": request_id})

        if verdict == "block":
            return ToolOutcome(
                ok=False,
                verdict="block",
                text=f"Refused by the security gateway: {decision['message']}",
                request_id=request_id,
            )

        # allow or redact: the tool ran (or failed while running).
        if decision["error"]:
            return ToolOutcome(ok=False, verdict=verdict, text=f"Error: {decision['error']}", request_id=request_id)
        return ToolOutcome(ok=True, verdict=verdict, text=json.dumps(decision["result"]), request_id=request_id)

    def _wait_for_decision(self, tool_call_id: int) -> ToolOutcome:
        """Poll until a reviewer (or the timeout) decides.

        The gateway answered at once with "pending" and holds nothing open,
        so the waiting happens here, in the agent, one short request at a time.
        """
        deadline = time.monotonic() + self._max_wait_seconds
        while time.monotonic() < deadline:
            outcome = self._http.get(f"/v1/tool-calls/{tool_call_id}/outcome").json()
            status = outcome["status"]
            if status == "completed":
                if outcome["error"]:
                    return ToolOutcome(ok=False, verdict="approved", text=f"Error: {outcome['error']}", waited_for_approval=True)
                return ToolOutcome(ok=True, verdict="approved", text=json.dumps(outcome["result"]), waited_for_approval=True)
            if status == "refused":
                return ToolOutcome(
                    ok=False,
                    verdict="refused",
                    text=f"Refused after review: {outcome['message']}",
                    waited_for_approval=True,
                )
            time.sleep(self._poll_seconds)
        return ToolOutcome(
            ok=False,
            verdict="pending",
            text="Still waiting for approval; stopped waiting.",
            waited_for_approval=True,
        )