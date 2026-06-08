from __future__ import annotations

import json
import os
from typing import Any

PROVIDER_KEY_ENV = {"openai": "OPENAI_API_KEY", "deepseek": "DEEPSEEK_API_KEY"}
PROVIDER_NAMES = {"openai": "OpenAI", "deepseek": "DeepSeek"}

_DEFAULT_MODELS: list[dict[str, Any]] = [
    {
        "id": "openai:gpt-5.5",
        "displayName": "GPT-5.5",
        "tags": ["默认", "推理", "编码", "长上下文"],
        "defaultFor": "auto-complex",
    },
    {
        "id": "openai:gpt-5.4-mini",
        "displayName": "GPT-5.4 Mini",
        "tags": ["快速", "均衡"],
        "defaultFor": "auto-default",
    },
    {
        "id": "openai:gpt-5.4-nano",
        "displayName": "GPT-5.4 Nano",
        "tags": ["低成本", "快速"],
    },
    {
        "id": "deepseek:deepseek-v4-pro",
        "displayName": "DeepSeek V4 Pro",
        "tags": ["推理", "编码"],
        "defaultFor": "auto-complex",
    },
    {
        "id": "deepseek:deepseek-v4-flash",
        "displayName": "DeepSeek V4 Flash",
        "tags": ["快速", "低成本"],
        "defaultFor": "auto-default",
    },
]


def _load_catalog_overrides() -> dict[str, Any]:
    raw = os.getenv("MODEL_CATALOG_JSON", "").strip()
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"MODEL_CATALOG_JSON 不是合法 JSON: {exc}") from exc
    if not isinstance(parsed, dict):
        raise RuntimeError("MODEL_CATALOG_JSON 必须是 JSON 对象")
    return parsed


def _merged_models() -> list[dict[str, Any]]:
    models_by_id = {str(model["id"]): dict(model) for model in _DEFAULT_MODELS}
    ordered_ids = [str(model["id"]) for model in _DEFAULT_MODELS]
    overrides = _load_catalog_overrides()

    raw_models = overrides.get("models", [])
    if raw_models is None:
        raw_models = []
    if not isinstance(raw_models, list):
        raise RuntimeError("MODEL_CATALOG_JSON.models 必须是数组")

    for raw_model in raw_models:
        if not isinstance(raw_model, dict):
            raise RuntimeError("MODEL_CATALOG_JSON.models 的每一项必须是 JSON 对象")
        model_id = str(raw_model.get("id") or "").strip()
        if not model_id:
            raise RuntimeError("MODEL_CATALOG_JSON.models 包含空模型 id")
        model = dict(raw_model)
        model["id"] = model_id
        if model_id in models_by_id:
            models_by_id[model_id].update(model)
        else:
            models_by_id[model_id] = model
            ordered_ids.append(model_id)

    disabled_model_ids = _disabled_model_ids(overrides)
    return [
        models_by_id[model_id]
        for model_id in ordered_ids
        if model_id not in disabled_model_ids
    ]


def _disabled_model_ids(overrides: dict[str, Any]) -> set[str]:
    raw_disabled = overrides.get("disabled_model_ids", [])
    if raw_disabled is None:
        return set()
    if not isinstance(raw_disabled, list):
        raise RuntimeError("MODEL_CATALOG_JSON.disabled_model_ids 必须是数组")
    return {str(model_id).strip() for model_id in raw_disabled if str(model_id).strip()}


def _provider_from_model_id(model_id: str) -> str | None:
    provider, separator, model_name = model_id.partition(":")
    provider = provider.strip().lower()
    if not separator or not provider or not model_name.strip():
        return None
    return provider


def _provider_has_key(provider_id: str) -> bool:
    env_name = PROVIDER_KEY_ENV.get(provider_id)
    return bool(env_name and os.getenv(env_name, "").strip())


def available_model_catalog() -> dict[str, Any]:
    providers_by_id: dict[str, dict[str, Any]] = {}

    for model in _merged_models():
        model_id = str(model.get("id") or "").strip()
        provider_id = _provider_from_model_id(model_id)
        if provider_id is None or not _provider_has_key(provider_id):
            continue
        provider = providers_by_id.setdefault(
            provider_id,
            {
                "id": provider_id,
                "displayName": PROVIDER_NAMES.get(provider_id, provider_id),
                "models": [],
            },
        )
        provider["models"].append(model)

    providers = [
        provider
        for provider_id, provider in providers_by_id.items()
        if provider["models"] and _provider_has_key(provider_id)
    ]
    if not providers:
        return {
            "defaultSelection": None,
            "providers": [],
            "emptyReason": "missing_provider_credentials",
        }
    return {"defaultSelection": {"mode": "auto"}, "providers": providers}


def normalize_model_selection(value: Any) -> dict[str, str]:
    if not isinstance(value, dict) or value.get("mode") != "manual":
        return {"mode": "auto"}
    model_id = value.get("model_id")
    if not isinstance(model_id, str):
        return {"mode": "auto"}
    normalized_model_id = model_id.strip()
    if not normalized_model_id:
        return {"mode": "auto"}
    return {"mode": "manual", "model_id": normalized_model_id}


def is_model_available(model_id: str) -> bool:
    normalized_model_id = str(model_id).strip()
    if not normalized_model_id:
        return False
    for provider in available_model_catalog()["providers"]:
        if any(model["id"] == normalized_model_id for model in provider["models"]):
            return True
    return False
