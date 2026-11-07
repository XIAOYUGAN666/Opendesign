"""Opt-in real MinerU parsing through the production ingestion pipeline."""

import os

import pytest
from alembic import command
from dotenv import dotenv_values
from fastapi.testclient import TestClient
from pydantic import SecretStr

from src.infrastructure.app_factory import create_app
from src.modules.knowledge.composition import KnowledgeIntegrations
from src.modules.knowledge.integrations.mineru import MinerUClient
from src.modules.knowledge.representation.formats import resolve_format
from tests.compatibility.knowledge.fixtures import format_rows, make_format
from tests.integration.knowledge.test_default_ingestion_pipeline import (
    _accept,
    _await_stage,
    _Embeddings,
    _VerifiedVectorStore,
)
from tests.integration.knowledge.test_knowledge_catalog_api import _config, _settings

pytestmark = [
    pytest.mark.compatibility,
    pytest.mark.provider_live,
    pytest.mark.skipif(os.getenv("RUN_KNOWLEDGE_LIVE") != "1", reason="live provider is opt-in"),
]


@pytest.mark.parametrize("row", format_rows(), ids=lambda row: row["extension"])
def test_mineru_format_matrix(row, postgres_url, tmp_path, record_property):
    __tracebackhide__ = True
    token = os.getenv("MINERU_TOKEN") or dotenv_values(".env").get("MINERU_TOKEN")
    assert token, "MinerU configuration unavailable"
    source = make_format(row, tmp_path)
    capability = resolve_format(source)
    assert capability is not None
    command.upgrade(_config(postgres_url), "head")
    vectors = _VerifiedVectorStore()
    providers = KnowledgeIntegrations(MinerUClient(SecretStr(token)), _Embeddings(), vectors)
    with TestClient(
        create_app(_settings(postgres_url, tmp_path), knowledge_integrations=providers)
    ) as client:
        _base, job = _accept(client, source)
        _await_stage(client, job["id"], "published", timeout=650)
    points = list(vectors.points.values())[-1]
    assert points
    assert any(unit.location.kind == capability.location_kind for unit in points.values())
    if capability.family == "image":
        assert any(unit.representation_kind == "region_visual" for unit in points.values())
    if capability.family not in {"pdf", "image"}:
        assert all(unit.location.kind != "page" for unit in points.values())
    record_property("mineru_route", capability.parser_route)
    record_property("native_location", capability.location_kind)
    record_property(
        "visual_units", sum(unit.representation_kind.endswith("visual") for unit in points.values())
    )
