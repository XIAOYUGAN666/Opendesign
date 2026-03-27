import asyncio

from app.runtime.model_router import ModelRouter


async def _run_generate(router: ModelRouter, **kwargs):
    return await router.generate(**kwargs)


def test_model_router_selects_complex_model_for_complex_input(monkeypatch):
    router = ModelRouter()

    async def fake_invoke(self, *, model, user_input, tool_results):
        return f"selected:{model}"

    monkeypatch.setattr(ModelRouter, "_invoke_model", fake_invoke)

    result = asyncio.run(
        _run_generate(
            router,
            model="auto",
            user_input="请输出完整方案，并考虑多轮工具调用与异常路径" * 5,
            tool_results=[],
            planned_tool_calls=[{"server": "s1", "tool": "t1", "args": {}}],
            model_policy={
                "default_model": "model-default",
                "complex_model": "model-complex",
                "fallback_models": ["model-backup"],
                "complexity": {
                    "input_chars_threshold": 20,
                    "tool_results_threshold": 2,
                    "tool_calls_threshold": 2,
                },
            },
        )
    )

    assert result == "selected:model-complex"


def test_model_router_fallbacks_when_primary_model_fails(monkeypatch):
    router = ModelRouter()
    calls = []

    async def fake_invoke(self, *, model, user_input, tool_results):
        calls.append(model)
        if model == "model-primary":
            raise RuntimeError("primary down")
        return f"selected:{model}"

    monkeypatch.setattr(ModelRouter, "_invoke_model", fake_invoke)

    result = asyncio.run(
        _run_generate(
            router,
            model="model-primary",
            user_input="hello",
            tool_results=[],
            planned_tool_calls=[],
            model_policy={
                "default_model": "model-default",
                "complex_model": "model-complex",
                "fallback_models": ["model-backup"],
                "complexity": {
                    "input_chars_threshold": 120,
                    "tool_results_threshold": 2,
                    "tool_calls_threshold": 2,
                },
            },
        )
    )

    assert calls[:2] == ["model-primary", "model-backup"]
    assert result == "selected:model-backup"
