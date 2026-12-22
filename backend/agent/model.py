"""Which language model the agent thinks with: one setting, AGENT_MODEL.

  AGENT_MODEL=scripted:<scenario>    the scripted stand-in (free, offline)
  AGENT_MODEL=ollama:<model>          a local model through Ollama
  AGENT_MODEL=anthropic:<model>       a hosted provider, and so on

Everything except the scripted option goes through LangChain's
init_chat_model, so switching providers means installing that
provider's package (langchain-ollama, langchain-anthropic, ...) and
changing this one value. No agent code changes.
"""
import os
from collections.abc import Sequence
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from agent.scenarios import SCENARIOS, SayDepending


class ScriptedModel(BaseChatModel):
    """Replays a fixed list of replies, one per turn, ignoring what it's told.

    It can't react to what happens, so each scenario's script is written
    knowing what the gateway will do. That's what makes it reproducible:
    the same script produces the same calls every run.
    """

    replies: list[Any]  # AIMessage or SayDepending
    turn: int = 0

    @property
    def _llm_type(self) -> str:
        return "scripted"

    def bind_tools(self, tools: Sequence[Any], **kwargs: Any) -> "ScriptedModel":
        # A real model needs the tool list; the script already knows its calls.
        return self

    def _generate(self, messages: list[BaseMessage], stop: Any = None, run_manager: Any = None, **kwargs: Any) -> ChatResult:
        if self.turn >= len(self.replies):
            reply = AIMessage(content="(The script has no more steps.)")
        else:
            reply = self.replies[self.turn]
            self.turn += 1
            if isinstance(reply, SayDepending):
                last = messages[-1]
                worked = isinstance(last, ToolMessage) and last.status == "success"
                reply = AIMessage(content=reply.if_ok if worked else reply.if_refused)
        return ChatResult(generations=[ChatGeneration(message=reply)])


def load_model(setting: str | None = None) -> BaseChatModel:
    setting = setting or os.environ.get("AGENT_MODEL", "scripted:refund")
    provider, _, name = setting.partition(":")

    if provider == "scripted":
        if name not in SCENARIOS:
            raise SystemExit(f"Unknown scenario '{name}'. Choose from: {', '.join(SCENARIOS)}")
        return ScriptedModel(replies=SCENARIOS[name].replies)

    from langchain.chat_models import init_chat_model  # only needed for real models

    return init_chat_model(setting)