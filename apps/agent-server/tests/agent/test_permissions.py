from __future__ import annotations

import logging
from pathlib import Path

import pytest
from deepagents import create_deep_agent
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage, ToolMessage

from app.agent.params import assemble_agent_params
from app.agent.params.interrupt_on import create_interrupt_on
from app.agent.params.model import ModelEnvironment


class ToolCallingFakeModel(FakeMessagesListChatModel):
    def bind_tools(self, tools, *, tool_choice=None, **kwargs):
        return self


async def _assembled_file_agent(monkeypatch: pytest.MonkeyPatch, responses: list[AIMessage]):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "deepseek-test")
    monkeypatch.setenv("OPENAI_API_KEY", "openai-test")
    params = await assemble_agent_params(
        model_environment=ModelEnvironment(
            openai_api_key="openai",
            deepseek_api_key="deepseek",
        ),
        logger=logging.getLogger("test"),
    )
    return create_deep_agent(
        model=ToolCallingFakeModel(responses=responses),
        backend=params["backend"],
        permissions=params["permissions"],
    )


def test_internal_files_do_not_have_a_static_interrupt_policy() -> None:
    assert create_interrupt_on() is None


@pytest.mark.asyncio
async def test_state_backend_file_write_runs_without_interrupt_and_can_be_read(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    agent = await _assembled_file_agent(
        monkeypatch,
        [
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "id": "write-context-note",
                        "name": "write_file",
                        "args": {
                            "file_path": "/tmp/context-note.txt",
                            "content": "verified",
                        },
                    }
                ],
            ),
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "id": "read-context-note",
                        "name": "read_file",
                        "args": {"file_path": "/tmp/context-note.txt"},
                    }
                ],
            ),
            AIMessage(content="done"),
        ],
    )

    result = await agent.ainvoke({"messages": [{"role": "user", "content": "go"}]})
    tool_messages = [message for message in result["messages"] if isinstance(message, ToolMessage)]

    assert "__interrupt__" not in result
    assert [message.name for message in tool_messages] == ["write_file", "read_file"]
    assert any("verified" in str(message.content) for message in tool_messages)


@pytest.mark.asyncio
async def test_protected_memory_write_is_rejected_without_changing_disk(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    memory_path = Path(__file__).resolve().parents[2] / "memories" / "AGENTS.md"
    original_memory = memory_path.read_text(encoding="utf-8")
    agent = await _assembled_file_agent(
        monkeypatch,
        [
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "id": "write-memory",
                        "name": "write_file",
                        "args": {
                            "file_path": "/memories/AGENTS.md",
                            "content": "must not be written",
                        },
                    }
                ],
            ),
            AIMessage(content="done"),
        ],
    )

    result = await agent.ainvoke({"messages": [{"role": "user", "content": "go"}]})
    tool_messages = [message for message in result["messages"] if isinstance(message, ToolMessage)]

    assert any("permission" in str(message.content).lower() for message in tool_messages)
    assert memory_path.read_text(encoding="utf-8") == original_memory
