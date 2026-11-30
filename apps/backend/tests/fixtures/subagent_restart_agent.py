"""Real checkpoint topology; deterministic models and a harmless local test tool."""

import asyncio
from contextlib import asynccontextmanager
from uuid import UUID

from deepagents import create_deep_agent
from langchain.agents import create_agent
from langchain.tools import tool
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableConfig
from langgraph_sdk.runtime import ServerRuntime

from src.agent.middleware.run_activity import RunActivityMiddleware
from src.agent.runtime.run_context import EffectiveRunContext


class Model(FakeMessagesListChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


@tool
async def lookup(mode: str = "complete") -> str:
    """Return a restart marker after a measurable delay."""
    if mode == "error":
        raise RuntimeError("RESTART_CHILD_FAILURE")
    await asyncio.sleep(60 if mode == "cancelled" else 1.2)
    return "RESTART_TOOL_RESULT"


@asynccontextmanager
async def agent(config: RunnableConfig, runtime: ServerRuntime):
    effective = None
    if runtime.execution_runtime is not None:
        cfg = config["configurable"]
        effective = EffectiveRunContext(
            web_access_enabled=False,
            thread_id=UUID(cfg["thread_id"]),
            logical_run_id=UUID(cfg["run_id"]),
            workspace_id=UUID(int=1),
            workspace_binding_version=1,
            permission_profile="ask_user",
            permission_profile_revision=1,
            reviewer_route="human",
        )
    yield await asyncio.to_thread(
        build, effective, config.get("configurable", {}).get("restart_case", "complete")
    )


def build(effective, mode):
    child = create_agent(
        model=Model(
            responses=[
                AIMessage(
                    content="RESTART_COMMENTARY",
                    tool_calls=[
                        {
                            "name": "lookup",
                            "id": "lookup-restart",
                            "args": {"mode": mode},
                        }
                    ],
                ),
                AIMessage(content="RESTART_CHILD_ANSWER"),
            ]
        ),
        tools=[lookup],
        middleware=[
            RunActivityMiddleware(effective_run_context=effective, scope="task")
        ],
    )
    return create_deep_agent(
        model=Model(
            responses=[
                AIMessage(
                    content="",
                    tool_calls=[
                        {
                            "name": "task",
                            "id": "restart-task",
                            "args": {
                                "description": "RESTART_CHILD_PROMPT",
                                "subagent_type": "worker",
                            },
                        }
                    ],
                ),
                AIMessage(content="RESTART_PARENT_ANSWER"),
            ]
        ),
        subagents=[
            {"name": "worker", "description": "restart worker", "runnable": child}
        ],
        middleware=[RunActivityMiddleware(effective_run_context=effective)],
    )
