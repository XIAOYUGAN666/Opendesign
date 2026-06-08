from __future__ import annotations

import json

from app.runtime.model_registry import (
    available_model_catalog,
    is_model_available,
    normalize_model_selection,
)


def test_available_model_catalog_only_returns_providers_with_keys(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    monkeypatch.delenv("MODEL_CATALOG_JSON", raising=False)

    catalog = available_model_catalog()

    assert [provider["id"] for provider in catalog["providers"]] == ["openai"]
    assert [model["id"] for model in catalog["providers"][0]["models"]] == [
        "openai:gpt-5.5",
        "openai:gpt-5.4-mini",
        "openai:gpt-5.4-nano",
    ]
    models = catalog["providers"][0]["models"]
    assert models[0]["provider"] == "openai"
    assert models[0]["model"] == "gpt-5.5"
    assert models[0]["defaultFor"] == ["auto-complex"]
    assert catalog["defaultSelection"] == {"mode": "auto"}


def test_available_model_catalog_returns_empty_without_provider_keys(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    monkeypatch.delenv("MODEL_CATALOG_JSON", raising=False)

    catalog = available_model_catalog()

    assert catalog == {
        "defaultSelection": None,
        "providers": [],
        "emptyReason": "missing_provider_credentials",
    }


def test_malformed_model_catalog_json_returns_invalid_catalog(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    monkeypatch.setenv("MODEL_CATALOG_JSON", "{not-json")

    catalog = available_model_catalog()

    assert catalog == {
        "defaultSelection": None,
        "providers": [],
        "emptyReason": "invalid_model_catalog",
    }


def test_available_model_catalog_reports_no_enabled_models_when_all_disabled(
    monkeypatch,
):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    monkeypatch.setenv(
        "MODEL_CATALOG_JSON",
        json.dumps(
            {
                "disabled_model_ids": [
                    "openai:gpt-5.5",
                    "openai:gpt-5.4-mini",
                    "openai:gpt-5.4-nano",
                ],
            }
        ),
    )

    catalog = available_model_catalog()

    assert catalog == {
        "defaultSelection": None,
        "providers": [],
        "emptyReason": "no_enabled_models",
    }


def test_model_catalog_json_can_update_and_disable_models(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    monkeypatch.setenv(
        "MODEL_CATALOG_JSON",
        json.dumps(
            {
                "models": [
                    {
                        "id": "openai:gpt-5.4-mini",
                        "displayName": "GPT-5.4 Mini 自定义",
                        "tags": ["快速", "项目默认"],
                        "defaultFor": "project-default",
                    },
                    {
                        "id": "openai:gpt-5.6",
                        "displayName": "GPT-5.6",
                        "tags": ["实验"],
                        "defaultFor": ["auto-experimental", ""],
                    },
                ],
                "disabled_model_ids": ["openai:gpt-5.4-nano"],
            }
        ),
    )

    catalog = available_model_catalog()
    models = catalog["providers"][0]["models"]

    assert [model["id"] for model in models] == [
        "openai:gpt-5.5",
        "openai:gpt-5.4-mini",
        "openai:gpt-5.6",
    ]
    assert models[1]["displayName"] == "GPT-5.4 Mini 自定义"
    assert models[1]["tags"] == ["快速", "项目默认"]
    assert models[1]["defaultFor"] == ["project-default"]
    assert models[2]["provider"] == "openai"
    assert models[2]["model"] == "gpt-5.6"
    assert models[2]["defaultFor"] == ["auto-experimental"]


def test_model_selection_normalization_and_availability(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "ds-test")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    assert normalize_model_selection(None) == {"mode": "auto"}
    assert normalize_model_selection(
        {"mode": "manual", "model_id": " deepseek:deepseek-v4-pro "}
    ) == {
        "mode": "manual",
        "model_id": "deepseek:deepseek-v4-pro",
    }
    assert is_model_available("deepseek:deepseek-v4-pro")
    assert not is_model_available("openai:gpt-5.5")


def test_model_selection_canonicalizes_provider_model_ids(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "ds-test")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    assert normalize_model_selection(
        {"mode": "manual", "model_id": " DeepSeek: deepseek-v4-pro "}
    ) == {
        "mode": "manual",
        "model_id": "deepseek:deepseek-v4-pro",
    }
    assert is_model_available("DeepSeek: deepseek-v4-pro")


def test_invalid_manual_model_ids_fall_back_to_auto():
    assert normalize_model_selection({"mode": "manual", "model_id": "openai:"}) == {
        "mode": "auto"
    }
    assert normalize_model_selection({"mode": "manual", "model_id": ":gpt-5.5"}) == {
        "mode": "auto"
    }
    assert normalize_model_selection({"mode": "manual", "model_id": "gpt-5.5"}) == {
        "mode": "auto"
    }
