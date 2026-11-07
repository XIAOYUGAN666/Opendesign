from __future__ import annotations

import hashlib
import json
import unicodedata
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

TEXT_EMBEDDING_TOKEN_CAP = 8192
TEXT_EMBEDDING_FRAMING_RESERVE = 128
TEXT_PAYLOAD_BYTE_CAP = TEXT_EMBEDDING_TOKEN_CAP - TEXT_EMBEDDING_FRAMING_RESERVE


def text_payload_nfd_bytes(text: str) -> int:
    """Conservative byte-BPE bound, without changing source text."""
    return len(unicodedata.normalize("NFD", text).encode("utf-8"))


def text_embedding_token_bound(text: str) -> int:
    return text_payload_nfd_bytes(text) + TEXT_EMBEDDING_FRAMING_RESERVE


def canonical_json_bytes(value: object) -> bytes:
    """Private artifact wire encoding: canonical UTF-8 JSON and one newline."""
    return (
        json.dumps(
            value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
        )
        + "\n"
    ).encode("utf-8")


class RepresentationProfile(BaseModel):
    """Immutable representation settings frozen with each generation."""

    model_config = ConfigDict(extra="forbid", frozen=True, revalidate_instances="always")

    version: str = Field(min_length=1, max_length=128)
    text_embedding_model: Literal["text-embedding-v4"] = "text-embedding-v4"
    text_dimensions: Literal[2048] = 2048
    visual_embedding_model: Literal["qwen3-vl-embedding"] = "qwen3-vl-embedding"
    visual_dimensions: Literal[2560] = 2560
    sparse_model: Literal["qdrant-bm25-multilingual"] = "qdrant-bm25-multilingual"
    chunking_version: str = Field(min_length=1, max_length=128)
    representation_manifest_version: Literal["content-references-v2"] = "content-references-v2"
    effective_content_version: Literal["fragments-current-visual-v2"] = (
        "fragments-current-visual-v2"
    )
    parser_contract_version: str = Field(default="mineru-cloud-v1", min_length=1, max_length=128)
    normalizer_version: str = Field(default="normalized-native-v2", min_length=1, max_length=128)
    text_query_task: Literal["query"] = "query"
    text_document_task: Literal["document"] = "document"
    text_preprocessing_version: str = Field(default="utf8-v1", min_length=1, max_length=128)
    visual_preprocessing_version: str = Field(
        default="verified-raster-v2", min_length=1, max_length=128
    )
    tokenizer: Literal["multilingual"] = "multilingual"
    full_text_scoring: Literal[True] = True
    chunk_budget: int = Field(default=1024, ge=128, le=32000)
    chunk_overlap: int = Field(default=128, ge=0, le=4096)
    chunk_encoding_name: Literal["cl100k_base"] = "cl100k_base"
    chunk_encoding_policy: Literal["ordinary-source-v1"] = "ordinary-source-v1"
    text_envelope_version: Literal["nfd-utf8-dual-limit-v1"] = "nfd-utf8-dual-limit-v1"
    text_payload_byte_budget: int = Field(
        default=TEXT_PAYLOAD_BYTE_CAP, ge=1, le=TEXT_PAYLOAD_BYTE_CAP
    )
    splitter_implementation: Literal["langchain-text-splitters-1.1.2"] = (
        "langchain-text-splitters-1.1.2"
    )
    tokenizer_implementation: Literal["tiktoken-0.14.0"] = "tiktoken-0.14.0"
    page_render_version: str = Field(default="page-render-v1", min_length=1, max_length=128)
    index_schema_version: str = Field(default="knowledge-index-v1", min_length=1, max_length=128)

    @model_validator(mode="after")
    def valid_overlap(self) -> RepresentationProfile:
        if self.chunk_overlap >= self.chunk_budget:
            raise ValueError("chunk overlap must be smaller than budget")
        return self

    def to_bytes(self) -> bytes:
        validated = type(self).model_validate(self.model_dump(mode="json"))
        return canonical_json_bytes(validated.model_dump(mode="json"))

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.to_bytes()).hexdigest()


def production_representation_profile() -> RepresentationProfile:
    return RepresentationProfile(
        version="beijing-structured-visual-v1",
        chunking_version="source-spans-dual-envelope-v1",
    )
