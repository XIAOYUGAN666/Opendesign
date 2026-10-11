import logging

from deepagents import create_deep_agent
from langchain.agents.middleware import (
    ModelCallLimitMiddleware,
    ToolCallLimitMiddleware,
)
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from app.agent.params.middleware import create_middleware_param
from app.agent.params.model import ModelEnvironment


class ToolCallingFakeModel(FakeMessagesListChatModel):
    def bind_tools(self, tools, *, tool_choice=None, **kwargs):
        return self


def test_agent_preserves_model_budget_without_cumulative_task_limit() -> None:
    middleware = create_middleware_param(
        model_environment=ModelEnvironment(
            openai_api_key="openai-test",
            deepseek_api_key="deepseek-test",
        ),
        logger=logging.getLogger(__name__),
    )

    assert not any(isinstance(item, ToolCallLimitMiddleware) and item.tool_name == "task"
                   for item in middleware)

    model_limit = next(
        item for item in middleware if isinstance(item, ModelCallLimitMiddleware)
    )
    assert model_limit.run_limit == 24
    assert model_limit.exit_behavior == "end"


async def test_later_standard_delegation_is_not_discarded_as_cumulative_excess() -> None:
    main_model = ToolCallingFakeModel(
        responses=[
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "id": "first-task",
                        "name": "task",
                        "args": {
                            "description": "Find one graph fact",
                            "subagent_type": "researcher",
                        },
                    }
                ],
            ),
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "id": "second-task",
                        "name": "task",
                        "args": {
                            "description": "Retry the same graph fact",
                            "subagent_type": "researcher",
                        },
                    }
                ],
            ),
            AIMessage(content="The graph service was unavailable, so I stopped."),
        ]
    )
    subagent_model = ToolCallingFakeModel(responses=[AIMessage(content="No evidence")])
    agent = create_deep_agent(
        model=main_model,
        subagents=[
            {
                "name": "researcher",
                "description": "Return deterministic research evidence.",
                "system_prompt": "Return the evidence.",
                "tools": [],
                "model": subagent_model,
            }
        ],
    )

    result = await agent.ainvoke({"messages": [HumanMessage(content="go")]})
    task_messages = [
        message
        for message in result["messages"]
        if isinstance(message, ToolMessage) and message.name == "task"
    ]

    assert len(task_messages) == 2
    assert all("limit exceeded" not in str(message.content).lower() for message in task_messages)
    assert all(str(message.content) == "No evidence" for message in task_messages)
    assert result["messages"][-1].content == "The graph service was unavailable, so I stopped."
