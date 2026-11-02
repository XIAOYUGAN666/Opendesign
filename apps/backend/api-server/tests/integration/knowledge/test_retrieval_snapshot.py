"""Exact-current-version manifest gate on a disposable PostgreSQL database."""

import asyncio
from uuid import uuid4

from alembic import command
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from src.infrastructure.app_factory import uvicorn_selector_event_loop_factory
from src.modules.knowledge.retrieval.contracts import AllActiveGlobalScope, SelectedScope
from src.modules.knowledge.retrieval.snapshot import freeze_snapshot, revalidate_snapshot
from tests.integration.knowledge.test_knowledge_catalog_api import _clear, _config


def test_snapshot_excludes_deleting_and_superseded_rows_and_detects_publish(
    postgres_url: str,
) -> None:
    command.upgrade(_config(postgres_url), "head")
    _clear(postgres_url)
    base, deleting_base, document, first_version, second_version = (uuid4() for _ in range(5))
    sync_engine = create_engine(postgres_url)
    with sync_engine.begin() as connection:
        connection.execute(
            text("INSERT INTO knowledge_bases (id,name,state) VALUES (:id,'Active','active')"),
            {"id": base},
        )
        connection.execute(
            text("INSERT INTO knowledge_bases (id,name,state) VALUES (:id,'Deleting','deleting')"),
            {"id": deleting_base},
        )
        connection.execute(
            text(
                "INSERT INTO knowledge_documents "
                "(id,knowledge_base_id,source_kind,source_identity_sha256,display_name,state) "
                "VALUES (:id,:base,'local_file',:sha,'synthetic.pdf','active')"
            ),
            {"id": document, "base": base, "sha": "a" * 64},
        )
        for version_id, number, publish_state in (
            (first_version, 1, "published"),
            (second_version, 2, "pending"),
        ):
            connection.execute(
                text(
                    "INSERT INTO knowledge_document_versions "
                    "(id,document_id,version_number,source_sha256,content_fingerprint_sha256,"
                    "source_mime_type,source_size_bytes,mineru_model,mineru_output_version,"
                    "artifact_manifest_sha256,publish_state,published_at) "
                    "VALUES (:id,:document,:number,:sha,:sha,'application/pdf',4,'vlm','api-v4',"
                    ":sha,:state,:published_at)"
                ),
                {
                    "id": version_id,
                    "document": document,
                    "number": number,
                    "sha": ("b" if number == 1 else "c") * 64,
                    "state": publish_state,
                    "published_at": "2026-09-15T00:00:00Z"
                    if publish_state == "published"
                    else None,
                },
            )
        connection.execute(
            text("UPDATE knowledge_documents SET current_version_id = :version WHERE id = :id"),
            {"version": first_version, "id": document},
        )

    async def verify() -> None:
        async_engine = create_async_engine(postgres_url)
        sessions = async_sessionmaker(async_engine, expire_on_commit=False)
        try:
            frozen = await freeze_snapshot(sessions, AllActiveGlobalScope(kind="all_active_global"))
            assert frozen.knowledge_base_ids == (base,)
            assert frozen.version_ids == (first_version,)
            assert await revalidate_snapshot(sessions, frozen)
            with sync_engine.begin() as connection:
                connection.execute(
                    text(
                        "UPDATE knowledge_document_versions SET publish_state='superseded' "
                        "WHERE id=:first"
                    ),
                    {"first": first_version},
                )
                connection.execute(
                    text(
                        "UPDATE knowledge_document_versions SET publish_state='published', "
                        "published_at=CURRENT_TIMESTAMP WHERE id=:second"
                    ),
                    {"second": second_version},
                )
                connection.execute(
                    text(
                        "UPDATE knowledge_documents SET current_version_id=:second WHERE id=:document"
                    ),
                    {"second": second_version, "document": document},
                )
            assert not await revalidate_snapshot(sessions, frozen)
            selected = await freeze_snapshot(
                sessions, SelectedScope(kind="selected", knowledge_base_ids=(base,))
            )
            assert selected.version_ids == (second_version,)
            with sync_engine.begin() as connection:
                connection.execute(
                    text(
                        "UPDATE knowledge_documents SET enabled=false,revision=revision+1 WHERE id=:id"
                    ),
                    {"id": document},
                )
            disabled = await freeze_snapshot(
                sessions, SelectedScope(kind="selected", knowledge_base_ids=(base,))
            )
            assert disabled.documents == ()
            assert not await revalidate_snapshot(sessions, selected)
        finally:
            await async_engine.dispose()

    try:
        with asyncio.Runner(loop_factory=uvicorn_selector_event_loop_factory) as runner:
            runner.run(verify())
    finally:
        sync_engine.dispose()
