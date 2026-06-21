from langchain_deepseek import ChatDeepSeek
from langchain_openai import ChatOpenAI

from app.agent.models import AgentRuntimeContext, MODEL_IDS, create_model
from app.settings import Settings


SETTINGS = Settings("deepseek", "openai", "tavily", None)


def test_catalog_has_five_concrete_models() -> None:
    assert MODEL_IDS == (
        "openai:gpt-5.4-2026-03-05",
        "openai:gpt-5.4-mini-2026-03-17",
        "openai:gpt-5.4-nano-2026-03-17",
        "deepseek:deepseek-v4-flash",
        "deepseek:deepseek-v4-pro",
    )


def test_runtime_context_defaults_to_dynamic() -> None:
    assert AgentRuntimeContext().modelName == "dynamic"


def test_openai_factory_returns_native_instance() -> None:
    model = create_model("openai:gpt-5.4-2026-03-05", SETTINGS)
    assert isinstance(model, ChatOpenAI)
    assert model.model_name == "gpt-5.4-2026-03-05"


def test_deepseek_factory_returns_native_instance() -> None:
    model = create_model("deepseek:deepseek-v4-pro", SETTINGS)
    assert isinstance(model, ChatDeepSeek)
    assert model.model_name == "deepseek-v4-pro"
