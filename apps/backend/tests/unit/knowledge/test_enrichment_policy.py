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

    async def extract(self, model, instruction, passage, *, images, result_type=None):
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


async def test_summary_records_invalid_output_without_losing_valid_chunks():
    first, second = chunk("first"), chunk("second", ordinal=1)
    provider = ExtractionStub({("", "first"): "摘要", ("", "second"): {"not": "a summary"}})
    stage = Transformer(provider)
    plan = EnrichmentPlan(summary=ExtractionOption(enabled=True))
    result = await stage.run(uuid4(), (first, second), plan)
    assert result.chunks[first.chunk_id].summary == "摘要"
    assert result.invalid_output == {"summary": (second.chunk_id,)}
    assert sum(passage == "second" for _, _, passage in provider.calls) == 2
    with pytest.raises(EnrichmentFailed, match="no valid output"):
        await stage.run(uuid4(), (second,), plan)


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


def test_metadata_retries_wrong_shape_and_omits_unsupported_fields():
    class Provider:
        def __init__(self):
            self.responses = iter(("[]", '{"规范编号": "GB 00000-2025", "规范名称": "  "}'))
            self.instructions = []

        async def extract(self, model, instruction, passage, *, images, result_type=None):
            self.instructions.append(instruction)
            return next(self.responses)

    provider = Provider()
    plan = EnrichmentPlan(
        metadata=ExtractionOption(enabled=True),
        metadata_fields={
            "规范编号": MetadataField(kind="text"),
            "规范名称": MetadataField(kind="text"),
        },
    )
    receipt = asyncio.run(Transformer(provider).run(uuid4(), (chunk("GB 00000-2025"),), plan))
    assert receipt.document_metadata == {"规范编号": "GB 00000-2025"}
    assert len(provider.instructions) == 2
