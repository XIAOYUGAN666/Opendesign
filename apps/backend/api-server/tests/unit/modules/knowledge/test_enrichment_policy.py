import asyncio
import json
from uuid import uuid4

import httpx
import pytest
from pydantic import SecretStr

from src.modules.knowledge.ingestion.stages.chunk import KnowledgeChunk
from src.modules.knowledge.ingestion.stages.enrich import (
    EnrichmentFailed,
    EnrichmentPlan,
    ExtractionOption,
    MetadataField,
    Transformer,
)
from src.modules.knowledge.integrations.bailian import BailianProvider


class ExtractionStub:
    def __init__(self, values):
        self.values = values
        self.calls = []

    async def extract(self, model, instruction, passage, *, images):
        config = json.loads(instruction)
        self.calls.append((model, config, passage))
        value = self.values[(config["custom_instruction"], passage)]
        if isinstance(value, Exception):
            raise value
        return json.dumps(value, ensure_ascii=False)


def chunk(text, ordinal=0):
    return KnowledgeChunk(
        chunk_id=uuid4(),
        block_ids=(uuid4(),),
        ordinal=ordinal,
        content=text,
        text_format="plain",
        token_count=1,
    )


def test_enrichment_disabled_by_default_and_features_run_in_order():
    async def exercise():
        provider = ExtractionStub(
            {
                ("keywords", "胶合木"): ["胶合木", "胶合木", "木"],
                ("tags", "胶合木"): ["木材", "其他"],
                ("questions", "胶合木"): ["使用的材料是什么？"],
            }
        )
        stage = Transformer(provider)
        canonical = uuid4()
        block = chunk("胶合木")
        assert not EnrichmentPlan().enabled
        assert (await stage.run(canonical, (block,), EnrichmentPlan())).chunks == {}
        assert not provider.calls
        plan = EnrichmentPlan(
            keywords=ExtractionOption(enabled=True, count=1, prompt="keywords"),
            tags=ExtractionOption(enabled=True, prompt="tags"),
            questions=ExtractionOption(enabled=True, model="qwen-custom", prompt="questions"),
            tag_source=("木材",),
        )
        receipt = await stage.run(canonical, (block,), plan)
        assert receipt.chunks[block.chunk_id].keywords == ("胶合木",)
        assert receipt.chunks[block.chunk_id].tags == ("木材",)
        assert receipt.chunks[block.chunk_id].questions == ("使用的材料是什么？",)
        assert [config["custom_instruction"] for _, config, _ in provider.calls] == [
            "keywords",
            "tags",
            "questions",
        ]
        assert provider.calls[-1][0] == "qwen-custom"
        assert block.content == "胶合木"

    asyncio.run(exercise())


def test_transformer_preserves_successes_and_fails_all_timeouts():
    async def exercise():
        first, second = chunk("first"), chunk("second", ordinal=1)
        provider = ExtractionStub({("", "first"): {"year": 2025}, ("", "second"): TimeoutError()})
        stage = Transformer(provider)
        plan = EnrichmentPlan(
            metadata=ExtractionOption(enabled=True),
            metadata_fields={"year": MetadataField(kind="integer")},
        )
        receipt = await stage.run(uuid4(), (first, second), plan)
        assert receipt.document_metadata == {"year": 2025}
        assert receipt.timed_out == {"metadata": (second.chunk_id,)}
        with pytest.raises(EnrichmentFailed, match="all chunks timed out in metadata"):
            await stage.run(uuid4(), (second,), plan)

    asyncio.run(exercise())


def test_model_studio_extracts_text_and_vision_with_official_model_endpoints():
    def respond(request):
        body = json.loads(request.content)
        content = body["input"]["messages"][0]["content"]
        if body["model"] == "qwen-plus":
            assert request.url.path.endswith("/text-generation/generation")
            assert isinstance(content, str)
            answer = '["timber"]'
        else:
            assert request.url.path.endswith("/multimodal-generation/generation")
            assert content[0] == {"image": "data:image/jpeg;base64,AA=="}
            answer = [{"text": '"diagram with units"'}]
        return httpx.Response(200, json={"output": {"choices": [{"message": {"content": answer}}]}})

    async def exercise():
        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
            provider = BailianProvider(
                SecretStr("fixture"), workspace_id="ws-fixture", client=client
            )
            assert (
                await provider.extract("qwen-plus", "keywords", "timber", images=()) == '["timber"]'
            )
            assert (
                await provider.extract(
                    "qwen3-vl-plus", "describe", "diagram", images=("data:image/jpeg;base64,AA==",)
                )
                == '"diagram with units"'
            )

    asyncio.run(exercise())
