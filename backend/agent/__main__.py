"""Run the agent from the command line.

From the backend folder, with the API running:

  python -m agent --scenario refund              a scripted run (free)
  python -m agent "Refund ₹7,500 to cust_42"     uses the model in AGENT_MODEL

Scenarios: lookup, refund, email, delete, query, malformed.
"""
import argparse
import os
import sys

import httpx
from dotenv import load_dotenv

from langchain_core.messages import HumanMessage

from agent.gateway import Gateway
from agent.graph import build_graph, turn_usage
from agent.model import load_model
from agent.scenarios import SCENARIOS

# Stops a confused model from looping forever: each model turn and each
# tools turn counts as one step.
MAX_STEPS = 25


def main() -> None:
    # Windows terminals don't always default to UTF-8; ₹ and ✓ need it.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(prog="python -m agent", description="Run the support agent.")
    parser.add_argument("task", nargs="?", help="What to ask the agent")
    parser.add_argument("--scenario", choices=sorted(SCENARIOS), help="Run a scripted scenario instead")
    parser.add_argument("--gateway", default=os.environ.get("GATEWAY_URL", "http://localhost:8000"))
    args = parser.parse_args()

    if args.scenario:
        task = SCENARIOS[args.scenario].task
        model_setting = f"scripted:{args.scenario}"
    elif args.task:
        task = args.task
        model_setting = os.environ.get("AGENT_MODEL")
        if not model_setting or model_setting.startswith("scripted"):
            parser.error("a free-text task needs a real model: set AGENT_MODEL, or use --scenario")
    else:
        parser.error("give a task, or --scenario NAME")

    # The key lives in backend/.env (AGENT_API_KEY), created with
    # python -m scripts.create_agent_key support-agent
    load_dotenv()
    api_key = os.environ.get("AGENT_API_KEY")
    if not api_key:
        parser.error("AGENT_API_KEY isn't set: create a key with python -m scripts.create_agent_key and add it to backend/.env")

    gateway = Gateway(args.gateway, api_key)
    tools = gateway.list_tools()
    model = load_model(model_setting).bind_tools(tools)

    session_id = gateway.start_session(task)
    print(f"Session {session_id} · model {model_setting}")
    print(f"Task: {task}\n")

    status = "failed"
    usage = None
    try:
        graph = build_graph(model, gateway, session_id, log=print)
        final = graph.invoke(
            {"messages": [HumanMessage(task)]},
            config={"recursion_limit": MAX_STEPS},
        )
        messages = final["messages"]
        print(f"\nAgent: {messages[-1].content}")

        # Real models report token use; the scripted one reports none.
        turns = [u for u in (turn_usage(m) for m in messages) if u]
        if turns:
            usage = {
                "input_tokens": sum(u["input_tokens"] for u in turns),
                "output_tokens": sum(u["output_tokens"] for u in turns),
            }
            print(f"Tokens used: {usage['input_tokens']} in, {usage['output_tokens']} out")
        status = "completed"
    except httpx.HTTPStatusError as error:
        # The gateway answered with an error. Show its message and the
        # request id, which finds the full story in the gateway's logs.
        response = error.response
        try:
            detail = response.json().get("detail")
        except ValueError:
            detail = response.text
        print(f"\nGateway error {response.status_code}: {detail}")
        print(f"Request id: {response.headers.get('x-request-id', 'unknown')}")
        sys.exit(1)
    except httpx.TransportError:
        print("\nCan't reach the gateway. Is the backend running?")
        sys.exit(1)
    finally:
        # Ends the session even if something above crashed, as "failed".
        try:
            gateway.end_session(session_id, status, usage)
            print(f"Session {status}.")
        except httpx.HTTPError:
            print("Couldn't tell the gateway the session ended.")


if __name__ == "__main__":
    main()