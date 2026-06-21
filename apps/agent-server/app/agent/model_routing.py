from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from langchain.agents.middleware import AgentMiddleware, ModelRequest
from langchain_core.messages import BaseMessage, HumanMessage
from langgraph.config import get_config

from app.agent.models import AgentRuntimeContext, ConcreteModelId


LONG_PROMPT = 600
VERY_LONG_PROMPT = 1500
ADVANCED_SCORE = 2
COMPLEX_KEYWORDS = ("架构", "重构", "详细分析", "规划", "推理", "比较", "完整实现")
CODE_PATTERN = re.compile(r"```|\b(def|class|function|import|SELECT|CREATE TABLE)\b|[{};]{2,}", re.I)


@dataclass(frozen=True)
class RouteScore:
    total: int
    reasons: tuple[str, ...]


def score_conversation(messages: list[BaseMessage]) -> RouteScore:
    users = [message for message in messages if isinstance(message, HumanMessage)]
    text = str(users[-1].content) if users else ""
    points = 0
    reasons: list[str] = []
    if len(text) > LONG_PROMPT:
        points += 1
        reasons.append("over_600_chars")
    if len(text) > VERY_LONG_PROMPT:
        points += 1
        reasons.append("over_1500_chars")
    if CODE_PATTERN.search(text):
        points += 2
        reasons.append("code")
    if any(keyword in text for keyword in COMPLEX_KEYWORDS):
        points += 1
        reasons.append("complex_keyword")
    if len(users) >= 8:
        points += 1
        reasons.append("eight_user_turns")
    return RouteScore(points, tuple(reasons))


def route_dynamic_model(score: RouteScore) -> ConcreteModelId:
    return "deepseek:deepseek-v4-pro" if score.total >= ADVANCED_SCORE else "deepseek:deepseek-v4-flash"


def record_resolved_model(resolved: ConcreteModelId) -> None:
    try:
        config = get_config()
    except RuntimeError:
        return
    config.setdefault("metadata", {})["resolved_model"] = resolved


class ModelRouterMiddleware(AgentMiddleware):
    tools = ()

    def __init__(self, models: dict[ConcreteModelId, Any], logger: Any) -> None:
        self.models = models
        self.logger = logger

    def _override_request(self, request: ModelRequest) -> ModelRequest:
        context = request.runtime.context
        requested = context.modelName if isinstance(context, AgentRuntimeContext) else "dynamic"
        score = score_conversation(list(request.messages))
        resolved = route_dynamic_model(score) if requested == "dynamic" else requested
        record_resolved_model(resolved)
        self.logger.info(
            "model_routed",
            extra={
                "requested_model": requested,
                "resolved_model": resolved,
                "score": score.total,
                "reasons": score.reasons,
            },
        )
        return request.override(model=self.models[resolved])

    def wrap_model_call(self, request: ModelRequest, handler: Any) -> Any:
        return handler(self._override_request(request))

    async def awrap_model_call(self, request: ModelRequest, handler: Any) -> Any:
        return await handler(self._override_request(request))


def create_model_router(models: dict[ConcreteModelId, Any], logger: Any):
    return ModelRouterMiddleware(models, logger)
