"""Optional Transformer stages and their versioned output contract."""

from __future__ import annotations

import asyncio
import json
from collections import Counter
from collections.abc import Awaitable, Callable
from datetime import date
from typing import TYPE_CHECKING, Annotated, Literal, Protocol, cast
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from src.modules.knowledge.provider_policy import DEFAULT_GENERATION_MODEL

if TYPE_CHECKING:
    from src.modules.knowledge.ingestion.stages.chunk import KnowledgeChunk

Feature = Literal["keywords", "tags", "questions", "summary", "metadata", "visual_description"]
ExtractionResultType = Literal["string", "string_array"]
MetadataValue = str | int | float | bool | list[str]
FieldName = Annotated[str, Field(pattern=r"^[\w-]{1,64}$")]
_ORDER: tuple[Feature, ...] = (
    "keywords",
    "tags",
    "questions",
    "summary",
    "metadata",
    "visual_description",
)
_INSTRUCTIONS: dict[Feature, str] = {
    "keywords": "Extract keywords present in the passage. Return a JSON array of strings.",
    "tags": "Select only tags listed in tag_source. Return a JSON array of strings.",
    "questions": "Write questions this passage actually answers. Return a JSON array of strings.",
    "summary": "Summarize the passage faithfully, preserving units and conditions. Return a JSON string.",
    "metadata": (
        "Extract only values that the passage explicitly supports. Use exactly the provided "
        "field names and types. Format dates as YYYY-MM-DD. Omit fields with no supported "
        "value. Return a JSON object, using {} when no fields are supported."
    ),
    "visual_description": "Describe visible content and transcribe meaningful labels. Return a JSON string.",
}


class ExtractionOption(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)

    enabled: bool = False
    model: str | None = Field(default=None, min_length=1, max_length=100)
    count: int = Field(default=5, ge=1, le=32)
    prompt: str = Field(default="", max_length=8000, repr=False)


class MetadataField(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    kind: Literal["text", "number", "integer", "boolean", "date", "text_list"]
    description: str = Field(default="", max_length=1000)

    def normalize(self, value: object) -> MetadataValue:
        match self.kind, value:
            case ("text", str(raw)) if raw.strip() and len(raw) <= 4096:
                return raw.strip()
            case ("date", str(raw)) if len(raw) == 10:
                return date.fromisoformat(raw).isoformat()
            case ("boolean", bool(raw)):
                return raw
            case ("integer", int(raw)) if type(raw) is int and abs(raw) <= 2**53 - 1:
                return raw
            case ("number", float(raw) | int(raw)) if (
                type(raw) in (float, int) and abs(raw) < 1e100
            ):
                return raw
            case ("text_list", list(raw)) if len(raw) <= 100 and all(
                isinstance(item, str) and item.strip() and len(item) <= 1024 for item in raw
            ):
                return list(dict.fromkeys(item.strip() for item in raw))
        raise ValueError("invalid metadata field value")


class EnrichmentPlan(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    keywords: ExtractionOption = Field(default_factory=ExtractionOption)
    tags: ExtractionOption = Field(default_factory=ExtractionOption)
    questions: ExtractionOption = Field(default_factory=ExtractionOption)
    summary: ExtractionOption = Field(default_factory=ExtractionOption)
    metadata: ExtractionOption = Field(default_factory=ExtractionOption)
    visual_description: ExtractionOption = Field(default_factory=ExtractionOption)
    tag_source: tuple[Annotated[str, Field(min_length=1, max_length=120)], ...] = Field(
        default=(), max_length=256
    )
    metadata_fields: dict[FieldName, MetadataField] = Field(default_factory=dict, max_length=100)

    @model_validator(mode="after")
    def validate_sources(self) -> EnrichmentPlan:
        if self.tags.enabled and not self.tag_source:
            raise ValueError("tag extraction requires a tag source")
        if self.metadata.enabled and not self.metadata_fields:
            raise ValueError("automatic metadata requires field declarations")
        return self

    def option(self, feature: Feature) -> ExtractionOption:
        return cast(ExtractionOption, getattr(self, feature))

    @property
    def enabled(self) -> bool:
        return any(self.option(feature).enabled for feature in _ORDER)


class ChunkEnhancement(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    keywords: tuple[str, ...] = ()
    tags: tuple[str, ...] = ()
    questions: tuple[str, ...] = ()
    summary: str | None = None
    metadata: dict[str, MetadataValue] = Field(default_factory=dict)
    visual_description: str | None = None


class EnrichmentReceipt(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    canonical_revision_id: UUID
    chunks: dict[UUID, ChunkEnhancement]
    timed_out: dict[Feature, tuple[UUID, ...]]
    invalid_output: dict[Feature, tuple[UUID, ...]] = Field(default_factory=dict)
    document_metadata: dict[str, MetadataValue]


class EnrichmentProvider(Protocol):
    async def extract(
        self,
        model: str,
        instruction: str,
        passage: str,
        *,
        images: tuple[str, ...],
        result_type: ExtractionResultType | None = None,
    ) -> str: ...


class EnrichmentFailed(RuntimeError):
    pass


class EnrichmentOutputInvalid(EnrichmentFailed):
    """An individual model response failed the required result contract."""


def validate_metadata(
    fields: dict[str, MetadataField], values: dict[str, object]
) -> dict[str, MetadataValue]:
    return {name: fields[name].normalize(value) for name, value in values.items()}


def _extract_value(plan: EnrichmentPlan, feature: Feature, response: str) -> object:
    if len(response) > 128_000:
        raise ValueError("extraction output too large")
    response = response.strip()
    if response.startswith("```json\n") and response.endswith("\n```"):
        response = response.removeprefix("```json\n").removesuffix("\n```")
    raw = json.loads(response)
    if feature == "metadata":
        if not isinstance(raw, dict):
            raise ValueError("invalid metadata")
        return validate_metadata(
            plan.metadata_fields,
            {
                name: value
                for name, value in raw.items()
                if value is not None and (not isinstance(value, str) or value.strip())
            },
        )
    if feature in ("summary", "visual_description"):
        if not isinstance(raw, str):
            raise ValueError("invalid text")
        return raw.strip()[:16_384] or None
    if not isinstance(raw, list) or not all(isinstance(value, str) for value in raw):
        raise ValueError("invalid list")
    return tuple(
        dict.fromkeys(
            item.strip()[:1024]
            for item in raw
            if item.strip() and (feature != "tags" or item.strip() in plan.tag_source)
        )
    )[: plan.option(feature).count]


def _aggregate(chunks: dict[UUID, ChunkEnhancement]) -> dict[str, MetadataValue]:
    by_field: dict[str, list[MetadataValue]] = {}
    for chunk in chunks.values():
        for name, value in chunk.metadata.items():
            by_field.setdefault(name, []).append(value)
    result: dict[str, MetadataValue] = {}
    for name, values in by_field.items():
        if all(isinstance(value, list) for value in values):
            result[name] = list(
                dict.fromkeys(item for value in values if isinstance(value, list) for item in value)
            )[:100]
        else:
            counts = Counter(json.dumps(value, ensure_ascii=False) for value in values)
            most_common = counts.most_common(1)[0][0]
            result[name] = next(
                value for value in values if json.dumps(value, ensure_ascii=False) == most_common
            )
    return result


class Transformer:
    def __init__(
        self, provider: EnrichmentProvider, *, concurrency: int = 8, timeout: float = 60
    ) -> None:
        if concurrency < 1 or timeout <= 0:
            raise ValueError("invalid Transformer execution settings")
        self.provider = provider
        self.slots = asyncio.Semaphore(concurrency)
        self.batch_size = concurrency
        self.timeout = timeout

    async def run(
        self,
        canonical_id: UUID,
        chunks: tuple[KnowledgeChunk, ...],
        plan: EnrichmentPlan,
        *,
        image_loader: Callable[[KnowledgeChunk], Awaitable[tuple[str, ...]]] | None = None,
    ) -> EnrichmentReceipt:
        fields: dict[UUID, dict[str, object]] = {}
        timeouts: dict[Feature, tuple[UUID, ...]] = {}
        invalid_output: dict[Feature, tuple[UUID, ...]] = {}
        for feature in _ORDER:
            option = plan.option(feature)
            if not option.enabled:
                continue
            candidates = tuple(
                chunk
                for chunk in chunks
                if (
                    chunk.asset_refs and image_loader
                    if feature == "visual_description"
                    else chunk.content.strip()
                )
            )
            instruction = json.dumps(
                {
                    "instruction": _INSTRUCTIONS[feature],
                    "custom_instruction": option.prompt,
                    "count": option.count,
                    "tag_source": plan.tag_source if feature == "tags" else (),
                    "metadata_fields": {
                        name: field.model_dump() for name, field in plan.metadata_fields.items()
                    }
                    if feature == "metadata"
                    else {},
                },
                ensure_ascii=False,
            )
            model = option.model or DEFAULT_GENERATION_MODEL
            missed: list[UUID] = []
            invalid: list[UUID] = []
            for start in range(0, len(candidates), self.batch_size):
                batch = candidates[start : start + self.batch_size]
                values = await asyncio.gather(
                    *(
                        self._extract(
                            plan,
                            feature,
                            model,
                            instruction,
                            chunk,
                            image_loader if feature == "visual_description" else None,
                        )
                        for chunk in batch
                    ),
                    return_exceptions=True,
                )
                for chunk, value in zip(batch, values, strict=True):
                    if isinstance(value, TimeoutError):
                        missed.append(chunk.chunk_id)
                    elif isinstance(value, EnrichmentOutputInvalid):
                        invalid.append(chunk.chunk_id)
                    elif isinstance(value, BaseException):
                        raise value
                    else:
                        fields.setdefault(chunk.chunk_id, {})[feature] = value
            if missed:
                if len(missed) == len(candidates):
                    raise EnrichmentFailed(f"all chunks timed out in {feature}")
                timeouts[feature] = tuple(missed)
            if invalid:
                if len(invalid) + len(missed) == len(candidates):
                    raise EnrichmentFailed(f"no valid output from {feature}")
                invalid_output[feature] = tuple(invalid)
        results = {
            chunk_id: ChunkEnhancement.model_validate(value) for chunk_id, value in fields.items()
        }
        return EnrichmentReceipt(
            canonical_revision_id=canonical_id,
            chunks=results,
            timed_out=timeouts,
            invalid_output=invalid_output,
            document_metadata=_aggregate(results),
        )

    async def _extract(
        self,
        plan: EnrichmentPlan,
        feature: Feature,
        model: str,
        instruction: str,
        chunk: KnowledgeChunk,
        image_loader: Callable[[KnowledgeChunk], Awaitable[tuple[str, ...]]] | None,
    ) -> object:
        async with self.slots:
            async with asyncio.timeout(self.timeout):
                images = await image_loader(chunk) if image_loader is not None else ()
                if feature == "visual_description" and not images:
                    return None
                result_type: ExtractionResultType | None = None
                correction = instruction
                if feature in ("summary", "visual_description"):
                    result_type = "string"
                elif feature != "metadata":
                    result_type = "string_array"
                else:
                    correction += (
                        "\nThe previous response was invalid. Return only a JSON object "
                        "with supported fields. If there are none, respond with {}."
                    )
                for attempt, prompt in enumerate((instruction, correction)):
                    try:
                        response = await self.provider.extract(
                            model, prompt, chunk.content, images=images, result_type=result_type
                        )
                        return _extract_value(plan, feature, response)
                    except (
                        KeyError,
                        ValueError,
                        ValidationError,
                        EnrichmentOutputInvalid,
                    ) as error:
                        if attempt == 1:
                            raise EnrichmentOutputInvalid(
                                f"invalid output from {feature}"
                            ) from error
                raise AssertionError("unreachable extraction retry")
