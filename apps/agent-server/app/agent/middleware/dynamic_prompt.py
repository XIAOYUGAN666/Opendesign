from __future__ import annotations

from typing import Any

from langchain.agents.middleware import AgentMiddleware
from langchain.agents.middleware.types import ModelRequest
from langchain_core.messages import SystemMessage


class DynamicPromptMiddleware(AgentMiddleware):
    tools = ()

    def __init__(self, prompt: str) -> None:
        self.prompt = prompt

    def wrap_model_call(self, request: ModelRequest, handler: Any) -> Any:
        prompt = self._resolved_prompt(request)
        return handler(request.override(system_message=SystemMessage(content=prompt)))

    async def awrap_model_call(self, request: ModelRequest, handler: Any) -> Any:
        prompt = self._resolved_prompt(request)
        return await handler(request.override(system_message=SystemMessage(content=prompt)))

    def _resolved_prompt(self, request: ModelRequest) -> str:
        base = (
            str(request.system_message.content)
            if request.system_message is not None
            else self.prompt
        )
        state = request.state
        visible_tools = state.get("visibleToolNames")
        workflow_profile = state.get("workflowProfile")
        policy = state.get("policy")
        additions: list[str] = []
        if workflow_profile:
            additions.append(f"Workflow profile: {workflow_profile}")
        if visible_tools is not None:
            additions.append(f"Visible tools: {', '.join(visible_tools) or 'none'}")
        if policy is not None:
            additions.append(
                "Allowed domains: "
                + (", ".join(policy.allowedDomains) or "none")
            )
        if not additions:
            return base
        return base + "\n\nGovernance context:\n" + "\n".join(additions)
