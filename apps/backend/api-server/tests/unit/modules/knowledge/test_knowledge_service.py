from __future__ import annotations

from typing import cast

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.modules.knowledge.artifacts.store import ArtifactStore
from src.modules.knowledge.provider_policy import MINERU_POLICY
from src.modules.knowledge.service import KnowledgeService


def test_ingestion_policy_is_derived_from_qualified_policy(tmp_path) -> None:
    service = KnowledgeService(
        cast(async_sessionmaker[AsyncSession], object()),
        ArtifactStore(tmp_path / "knowledge", max_source_bytes=2_147_483_648),
    )
    view = service.get_ingestion_policy()
    assert tuple(item.extension for item in view.formats) == tuple(
        sorted(MINERU_POLICY.accepted_extensions)
    )
    html = next(item for item in view.formats if item.extension == ".html")
    assert html.parser_route == "MinerU-HTML" and html.native_location_kind == "web"
    assert view.max_files_per_selection == MINERU_POLICY.max_batch_files == 20
    assert view.max_local_source_bytes == 2_147_483_648
    assert view.provider_submission_bytes == MINERU_POLICY.max_submission_bytes
    assert view.provider_submission_pages == MINERU_POLICY.max_submission_pages
    assert view.pdf_auto_segmentation is True
    assert "segmentConfirmationThreshold" not in view.model_dump(by_alias=True)
