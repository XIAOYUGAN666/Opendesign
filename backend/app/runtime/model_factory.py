from __future__ import annotations

import re
from collections.abc import Awaitable, Callable, Sequence
from typing import Any

from langchain.agents.middleware import (
    ModelFallbackMiddleware,
    ModelRequest,
    ModelResponse,
    ModelRetryMiddleware,
    wrap_model_call,
)
from langchain.chat_models import init_chat_model
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import BaseMessage

_SUPPORTED_PROVIDERS = {"openai", "deepseek"}
_WEB_SEARCH_TOOL_PATTERN = re.compile(
    r"(tavily|search|web|research|browser|crawl|网页|搜索|检索|联网|资料|来源|引用|链接)",
    re.IGNORECASE,
)
_WEB_SEARCH_INTENT_PATTERN = re.compile(
    r"("
    r"最新|今天|现在|当前|实时|新闻|价格|股价|汇率|天气|日程|官网|网页|网址|链接|来源|引用|"
    r"搜索|检索|查找|查询|联网|资料|调研|研究|文档|公告|release|changelog|latest|today|"
    r"current|recent|news|price|source|citation|search|browse|web|documentation"
    r")",
    re.IGNORECASE,
)
_NO_TOOL_INTENT_PATTERN = re.compile(
    r"("
    r"你是什么模型|什么模型|底层模型|当前模型|介绍你自己|你是谁|"
    r"解释|说明|总结一下|翻译|改写|润色|写一段|帮我想|怎么理解|"
    r"what model|who are you|explain|summarize|translate|rewrite"
    r")",
    re.IGNORECASE,
)
_LATEST_QUESTION_PATTERN = re.compile(r"用户最新问题：\s*(?P<question>.*)", re.DOTALL)


def parse_model_identifier(model: str) -> tuple[str | None, str]:
    raw = model.strip()
    if ":" not in raw:
        return None, raw
    provider, model_name = raw.split(":", 1)
    provider = provider.strip().lower()
    model_name = model_name.strip()
    if not provider or not model_name:
        raise RuntimeError("模型标识必须是 provider:model 形式")
    if provider not in _SUPPORTED_PROVIDERS:
        raise RuntimeError(f"不支持的模型提供商: {provider}")
    return provider, model_name


def _model_params_for(model: str, model_policy: dict[str, Any]) -> dict[str, Any]:
    raw_params = model_policy.get("model_params", {})
    if not isinstance(raw_params, dict):
        return {}

    provider, _ = parse_model_identifier(model)
    params: dict[str, Any] = {}
    for key in ("default", provider or "", model):
        if not key:
            continue
        value = raw_params.get(key, {})
        if isinstance(value, dict):
            params.update(
                {
                    param_key: param_value
                    for param_key, param_value in value.items()
                    if param_value is not None
                }
            )
    return params


def build_chat_model(model: str, model_policy: dict[str, Any] | None = None) -> BaseChatModel:
    """Build a LangChain chat model from a provider:model identifier."""

    model_policy = model_policy or {}
    provider, model_name = parse_model_identifier(model)
    params = _model_params_for(model, model_policy)
    if provider is None:
        return init_chat_model(model_name, **params)
    return init_chat_model(model_name, model_provider=provider, **params)


def _message_text(message: BaseMessage | Any) -> str:
    content = getattr(message, "content", "")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, dict):
                text = item.get("text") or item.get("content")
                if text:
                    parts.append(str(text))
            elif item is not None:
                parts.append(str(item))
        return "\n".join(parts)
    return str(content or "")


def _latest_user_text_from_messages(messages: Sequence[BaseMessage | Any]) -> str:
    for message in reversed(messages):
        message_type = getattr(message, "type", "")
        role = getattr(message, "role", "")
        if message_type not in {"human", "user"} and role not in {"human", "user"}:
            continue
        text = _message_text(message)
        match = _LATEST_QUESTION_PATTERN.search(text)
        return match.group("question").strip() if match else text.strip()
    return ""


def _tool_name(tool: Any) -> str:
    if isinstance(tool, dict):
        return str(tool.get("name") or "")
    return str(getattr(tool, "name", "") or "")


def _tool_description(tool: Any) -> str:
    if isinstance(tool, dict):
        return str(tool.get("description") or "")
    return str(getattr(tool, "description", "") or "")


def _is_web_search_tool(tool: Any) -> bool:
    text = f"{_tool_name(tool)} {_tool_description(tool)}"
    return bool(_WEB_SEARCH_TOOL_PATTERN.search(text))


def should_expose_web_search_tools(user_text: str) -> bool:
    normalized = user_text.strip()
    if not normalized:
        return False
    if _NO_TOOL_INTENT_PATTERN.search(normalized) and not _WEB_SEARCH_INTENT_PATTERN.search(
        normalized
    ):
        return False
    return bool(_WEB_SEARCH_INTENT_PATTERN.search(normalized))


def select_relevant_tools_for_messages(
    *,
    messages: Sequence[BaseMessage | Any],
    tools: Sequence[Any],
) -> list[Any]:
    user_text = _latest_user_text_from_messages(messages)
    if should_expose_web_search_tools(user_text):
        return [tool for tool in tools if _is_web_search_tool(tool)]
    return []


def select_model_for_messages(
    *,
    messages: Sequence[BaseMessage | Any],
    model_policy: dict[str, Any],
) -> str:
    default_model = str(model_policy.get("default_model") or "").strip()
    complex_model = str(model_policy.get("complex_model") or default_model).strip()
    if not default_model:
        raise RuntimeError("MODEL_POLICY_JSON.default_model 不能为空")

    complexity = model_policy.get("complexity", {})
    if not isinstance(complexity, dict):
        complexity = {}
    input_threshold = int(complexity.get("input_chars_threshold", 120))
    input_chars = sum(len(_message_text(message)) for message in messages)
    if complex_model and input_chars >= input_threshold:
        return complex_model
    return default_model


def build_dynamic_model_middleware(model_policy: dict[str, Any]):
    """Select the configured default or complex model at model-call time."""

    model_cache: dict[str, BaseChatModel] = {}

    def get_model(model_name: str) -> BaseChatModel:
        if model_name not in model_cache:
            model_cache[model_name] = build_chat_model(model_name, model_policy)
        return model_cache[model_name]

    @wrap_model_call(name="DynamicModelSelectionMiddleware")
    async def dynamic_model_selection(
        request: ModelRequest,
        handler: Callable[[ModelRequest], Awaitable[ModelResponse]],
    ) -> ModelResponse:
        selected_model = select_model_for_messages(
            messages=request.messages,
            model_policy=model_policy,
        )
        return await handler(request.override(model=get_model(selected_model)))

    return dynamic_model_selection


def build_tool_selection_middleware():
    """Filter pre-registered tools before each model call."""

    @wrap_model_call(name="ToolSelectionMiddleware")
    async def tool_selection(
        request: ModelRequest,
        handler: Callable[[ModelRequest], Awaitable[ModelResponse]],
    ) -> ModelResponse:
        relevant_tools = select_relevant_tools_for_messages(
            messages=request.messages,
            tools=request.tools,
        )
        return await handler(request.override(tools=relevant_tools))

    return tool_selection


def build_model_middleware(
    *,
    model_policy: dict[str, Any],
    retry_policy: dict[str, Any],
    fallback_enabled: bool,
) -> list[Any]:
    middleware: list[Any] = [
        build_tool_selection_middleware(),
        build_dynamic_model_middleware(model_policy),
    ]
    middleware.append(
        ModelRetryMiddleware(
            max_retries=int(retry_policy.get("max_retries", 2)),
            initial_delay=float(retry_policy.get("initial_delay", 1.0)),
            backoff_factor=float(retry_policy.get("backoff_factor", 2.0)),
            max_delay=float(retry_policy.get("max_delay", 60.0)),
            on_failure="error",
        )
    )

    fallback_models = [
        str(item).strip()
        for item in model_policy.get("fallback_models", [])
        if str(item).strip()
    ]
    default_model = str(model_policy.get("default_model") or "").strip()
    fallback_models = [model for model in fallback_models if model != default_model]
    if fallback_enabled and fallback_models:
        middleware.append(
            ModelFallbackMiddleware(
                *[build_chat_model(model, model_policy) for model in fallback_models]
            )
        )
    return middleware
