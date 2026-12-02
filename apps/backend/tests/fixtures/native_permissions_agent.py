"""Replace only the model and reviewer for the installed Windows acceptance run."""

from __future__ import annotations

import json
from typing import Any, ClassVar

from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult

import src.agent.approvals.reviewer as review_module
import src.agent.graphs.assembly as assembly_module
import src.agent.middleware.runtime.model as runtime_model
from src.agent.approvals.reviewer import ReviewerDecision
from src.agent.graphs.main import agent

__all__ = ["agent"]

MARKER = "OD_WINDOWS_PERMISSIONS "


def _text(content: Any) -> str:
    if isinstance(content, str):
        return content
    return "\n".join(block.get("text", "") for block in content if isinstance(block, dict))


class DesktopAcceptanceModel(FakeMessagesListChatModel):
    profile: ClassVar[dict[str, Any]] = {"tool_calling": True}

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        for index in range(len(messages) - 1, -1, -1):
            message = messages[index]
            if not isinstance(message, HumanMessage):
                continue
            text = _text(message.content)
            if not text.startswith(MARKER):
                continue
            if any(isinstance(value, ToolMessage) for value in messages[index + 1 :]):
                break
            call = json.loads(text.removeprefix(MARKER))
            return ChatResult(generations=[ChatGeneration(message=AIMessage(
                content="", tool_calls=[{"name": call["name"], "args": call["args"], "id": call["id"]}],
            ))])
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content="本机验收完成"))])

    async def _agenerate(self, messages, stop=None, run_manager=None, **kwargs):
        return self._generate(messages, stop=stop, **kwargs)


class DesktopAcceptanceReviewer:
    async def ainvoke(self, messages):
        request = _text(messages[-1].content)
        if "auto_error.txt" in request:
            raise RuntimeError("deterministic reviewer failure")
        return {"parsed": ReviewerDecision(
            decision="deny" if "auto_denied.txt" in request else "allow",
            risk_codes=["NONE"],
            reason="受控测试决定",
        )}


assembly_module.create_model_param = lambda **kwargs: DesktopAcceptanceModel(responses=[])
runtime_model.create_model = lambda *_args, **_kwargs: DesktopAcceptanceModel(responses=[])
review_module.create_reviewer = lambda *_args, **_kwargs: DesktopAcceptanceReviewer()
