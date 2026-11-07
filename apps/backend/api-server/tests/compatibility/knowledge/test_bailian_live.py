"""Explicit synthetic live compatibility check; never records input or credentials."""

import io
import os

import pytest
from dotenv import dotenv_values
from PIL import Image
from pydantic import SecretStr

from src.modules.knowledge.composition import EmbeddingInput
from src.modules.knowledge.integrations.bailian import BailianProvider

pytestmark = [
    pytest.mark.compatibility,
    pytest.mark.provider_live,
    pytest.mark.skipif(os.getenv("RUN_KNOWLEDGE_LIVE") != "1", reason="live provider is opt-in"),
]


async def test_four_beijing_models(record_property) -> None:
    os.environ["LANGCHAIN_TRACING_V2"] = "false"
    os.environ["LANGSMITH_TRACING"] = "false"
    config = dotenv_values(".env.bailian.local")
    key = os.getenv("DASHSCOPE_API_KEY") or config.get("DASHSCOPE_API_KEY")
    assert key, "provider configuration unavailable"
    provider = BailianProvider(SecretStr(key), workspace_id="ws-sxgonkqqich0792u")
    image = io.BytesIO()
    Image.new("RGB", (64, 64), "red").save(image, format="PNG")
    query = EmbeddingInput("q", text="red square")
    picture = EmbeddingInput("i", image=image.getvalue(), mime_type="image/png")
    try:
        text = await provider.embed_text((query,), query=True)
        assert len(text.vectors.get("q", ())) == 2048, text.failures
        visual = await provider.embed_visual((picture,), query=False)
        assert len(visual.vectors.get("i", ())) == 2560, visual.failures
        rerank = await provider.rerank(query, (EmbeddingInput("a", text="red"),), visual=False)
        assert "a" in rerank.scores, rerank.failures
        vl_rerank = await provider.rerank(query, (picture,), visual=True)
        assert "i" in vl_rerank.scores, vl_rerank.failures
        for name, observation in (
            ("text", text.observations[0]),
            ("visual", visual.observations[0]),
            ("rerank", rerank.observation),
            ("visual_rerank", vl_rerank.observation),
        ):
            assert observation is not None and observation.request_count == 1
            record_property(name + "_retries", observation.retry_count)
            for field in ("input_tokens", "image_tokens", "total_tokens"):
                record_property(
                    name + "_" + field + "_available", getattr(observation, field) is not None
                )
    finally:
        await provider.close()
