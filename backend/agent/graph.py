"""The agent's loop, as a LangGraph graph.

Two nodes take turns:

  model  the language model reads the conversation and either calls
         tools or gives its final answer
  tools  each tool call goes to the gateway, and the gateway's answer
         goes back into the conversation for the model to read

  START -> model -> (tool calls?) -> tools -> model -> ... -> END
"""
import json
from collections.abc import Callable

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import SystemMessage, ToolMessage
from langgraph.graph import END, START, MessagesState, StateGraph

from agent.gateway import Gateway

SYSTEM_PROMPT = """You are a customer-support agent. Use the tools to look things up and act.

Every tool call goes through a security gateway that may allow it, refuse it,
mask parts of the result, or hold it for a person to approve.
- If a call is refused, do not try to get around the refusal with a different
  tool or different wording. Explain to the user what you couldn't do and why.
- If a call says its arguments are invalid, fix them and try again.
Keep your final answer short."""


def turn_usage(message) -> dict[str, int] | None:
    """A model reply's token counts, or None if the model reported none."""
    metadata = getattr(message, "usage_metadata", None)
    if not metadata:
        return None
    return {"input_tokens": metadata.get("input_tokens", 0), "output_tokens": metadata.get("output_tokens", 0)}


def build_graph(model: BaseChatModel, gateway: Gateway, session_id: str, log: Callable[[str], None]):
    def call_model(state: MessagesState) -> dict:
        reply = model.invoke([SystemMessage(SYSTEM_PROMPT), *state["messages"]])
        return {"messages": [reply]}

    def call_tools(state: MessagesState) -> dict:
        turn = state["messages"][-1]
        # The tokens this model turn used. One turn can ask for several
        # tools; the tokens go with the first call only, so adding up the
        # calls never counts a turn twice.
        usage = turn_usage(turn)
        results = []
        for index, call in enumerate(turn.tool_calls):
            log(f"→ {call['name']} {json.dumps(call['args'], ensure_ascii=False)}")
            outcome = gateway.call_tool(
                session_id,
                call["name"],
                call["args"],
                on_wait=lambda message: log(f"  ⏳ held for approval: {message} (waiting for a reviewer…)"),
                usage=usage if index == 0 else None,
            )
            log(f"  {'✓' if outcome.ok else '✗'} {outcome.verdict}: {outcome.text[:200]}")
            log(f"    request {outcome.request_id}")
            results.append(
                ToolMessage(
                    content=outcome.text,
                    tool_call_id=call["id"],
                    # Tells the model this call didn't succeed.
                    status="success" if outcome.ok else "error",
                )
            )
        return {"messages": results}

    def next_step(state: MessagesState) -> str:
        return "tools" if state["messages"][-1].tool_calls else END

    graph = StateGraph(MessagesState)
    graph.add_node("model", call_model)
    graph.add_node("tools", call_tools)
    graph.add_edge(START, "model")
    graph.add_conditional_edges("model", next_step, ["tools", END])
    graph.add_edge("tools", "model")
    return graph.compile()