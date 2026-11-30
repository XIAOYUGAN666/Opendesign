from __future__ import annotations

from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError

from src.infrastructure.database.base import Base
from src.modules.knowledge import models as knowledge_models
from src.modules.workspaces import models as workspace_models

del knowledge_models, workspace_models

WORKSPACE_ROOT = Path(__file__).resolve().parents[3]
KNOWLEDGE_TABLES = {
    "knowledge_bases",
    "knowledge_documents",
    "knowledge_source_revisions",
    "knowledge_canonical_revisions",
    "knowledge_index_generations",
    "knowledge_mutations",
    "knowledge_ingestion_jobs",
    "knowledge_deletion_jobs",
}


def _config(postgres_url: str) -> Config:
    config = Config(str(WORKSPACE_ROOT / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", postgres_url)
    return config


def test_metadata_and_migration_have_one_head() -> None:
    assert KNOWLEDGE_TABLES <= set(Base.metadata.tables)
    script = ScriptDirectory.from_config(_config("postgresql+psycopg://unused/unused"))
    assert len(script.get_heads()) == 1


def test_current_knowledge_metadata_has_revision_owners() -> None:
    expected = {
        "knowledge_canonical_blocks",
        "knowledge_generation_canonical_revisions",
        "knowledge_generation_catalog",
        "knowledge_mutations",
    }
    assert expected <= set(Base.metadata.tables)
    document = Base.metadata.tables["knowledge_documents"]
    assert {"enabled", "revision"} <= set(document.columns.keys())
    job = Base.metadata.tables["knowledge_ingestion_jobs"]
    assert {"confirmation_required", "confirmed_at"}.isdisjoint(job.columns.keys())
    assert {"generation", "cancel_requested_at", "started_at", "finished_at"} <= set(
        job.columns.keys()
    )


def test_retire_provider_categories_preserves_job_receipts(postgres_url: str) -> None:
    config = _config(postgres_url)
    command.upgrade(config, "e729ce431ad8")
    base, ingestion, deletion = uuid4(), uuid4(), uuid4()
    engine = create_engine(postgres_url)
    try:
        with engine.begin() as connection:
            connection.execute(
                text("INSERT INTO knowledge_bases (id, name) VALUES (:id, 'test')"), {"id": base}
            )
            connection.execute(
                text(
                    "INSERT INTO knowledge_ingestion_jobs (id, knowledge_base_id, source_kind, idempotency_key, display_name, stage, safe_error_category) "
                    "VALUES (:id, :base, 'local_file', :id, 'sample.pdf', 'terminal_failed', 'openai_auth_failed')"
                ),
                {"id": ingestion, "base": base},
            )
            connection.execute(
                text(
                    "INSERT INTO knowledge_deletion_jobs (id, knowledge_base_id, target_kind, state, safe_error_category) "
                    "VALUES (:id, :base, 'knowledge_base', 'delete_failed', 'openrouter_batch_failed')"
                ),
                {"id": deletion, "base": base},
            )
        command.upgrade(config, "head")
        for table, job_id, expected in (
            ("knowledge_ingestion_jobs", ingestion, "coverage_incomplete"),
            ("knowledge_deletion_jobs", deletion, "delete_incomplete"),
        ):
            with engine.connect() as connection:
                assert (
                    connection.scalar(
                        text(f"SELECT safe_error_category FROM {table} WHERE id=:id"),
                        {"id": job_id},
                    )
                    == expected
                )
            with pytest.raises(IntegrityError), engine.begin() as connection:
                connection.execute(
                    text(
                        f"UPDATE {table} SET safe_error_category='openai_auth_failed' WHERE id=:id"
                    ),
                    {"id": job_id},
                )
    finally:
        engine.dispose()


def test_knowledge_migration_upgrade_preserves_workspace_and_refuses_retired_downgrade(
    postgres_url: str,
) -> None:
    config = _config(postgres_url)
    command.upgrade(config, "0004_allow_pre_snapshot_abort")
    engine = create_engine(postgres_url)
    workspace_id = "10000000-0000-0000-0000-000000000001"
    binding_id = "20000000-0000-0000-0000-000000000001"
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO projects "
                "(id, name, kind, status, sort_order, primary_workspace_binding_id) "
                "VALUES (:id, 'preserved', 'managed', 'active', 0, :binding_id)"
            ),
            {"id": workspace_id, "binding_id": binding_id},
        )
        connection.execute(
            text(
                "INSERT INTO workspace_bindings "
                "(id, project_id, kind, canonical_root_private, canonical_root_key_private, "
                "display_name, binding_version, sync_policy_version, workspace_revision, status) "
                "VALUES (:binding_id, :workspace_id, 'managed', 'private', 'private-key', "
                "'preserved', 1, 1, 1, 'active')"
            ),
            {"binding_id": binding_id, "workspace_id": workspace_id},
        )
    command.upgrade(config, "head")
    command.upgrade(config, "head")
    command.check(config)

    with engine.connect() as connection:
        preserved = connection.execute(
            text(
                "SELECT w.id, w.name, w.is_listed, b.id, b.binding_version "
                "FROM workspaces w JOIN workspace_bindings b ON b.workspace_id=w.id "
                "WHERE w.id=:id"
            ),
            {"id": workspace_id},
        ).one()
        assert str(preserved[0]) == workspace_id
        assert preserved[1:3] == ("preserved", True)
        assert str(preserved[3]) == binding_id
        assert preserved[4] == 1

    inspector = inspect(engine)
    assert KNOWLEDGE_TABLES <= set(inspector.get_table_names())
    for table in KNOWLEDGE_TABLES:
        assert "UUID" in str({c["name"]: c for c in inspector.get_columns(table)}["id"]["type"])
    assert {"document_id", "sha256"} == set(
        next(
            item["column_names"]
            for item in inspector.get_unique_constraints("knowledge_source_revisions")
            if item["name"] == "knowledge_source_bytes_unique"
        )
    )
    assert {
        "knowledge_documents_one_live_identity_unique",
        "knowledge_ingestion_jobs_one_nonterminal_stage",
        "knowledge_deletion_jobs_one_nonterminal_base_unique",
        "knowledge_deletion_jobs_one_nonterminal_document_unique",
    } <= {index["name"] for table in KNOWLEDGE_TABLES for index in inspector.get_indexes(table)}

    import pytest

    with pytest.raises(RuntimeError, match="require the document revision runtime"):
        command.downgrade(config, "0004_allow_pre_snapshot_abort")
    assert KNOWLEDGE_TABLES <= set(inspect(engine).get_table_names())
    engine.dispose()


def test_canonical_source_and_block_composite_ownership_constraints(postgres_url: str) -> None:
    from uuid import uuid4

    import pytest
    from sqlalchemy.exc import IntegrityError

    command.upgrade(_config(postgres_url), "head")
    engine = create_engine(postgres_url)
    base, left, right, source, canonical, block = (uuid4() for _ in range(6))
    with engine.begin() as connection:
        connection.execute(
            text("INSERT INTO knowledge_bases(id,name) VALUES (:id,'constraints')"), {"id": base}
        )
        for document in (left, right):
            connection.execute(
                text(
                    "INSERT INTO knowledge_documents(id,knowledge_base_id,source_kind,source_identity_sha256,display_name) VALUES (:id,:base,'local_file',:sha,'source.pdf')"
                ),
                {"id": document, "base": base, "sha": document.hex * 2},
            )
        connection.execute(
            text(
                "INSERT INTO knowledge_source_revisions(id,knowledge_base_id,document_id,sha256,size_bytes,artifact_ref,source_mime_type,source_kind) VALUES (:id,:base,:document,:sha,1,'source/original.pdf','application/pdf','local_file')"
            ),
            {"id": source, "base": base, "document": left, "sha": "a" * 64},
        )
    canonical_sql = text(
        "INSERT INTO knowledge_canonical_revisions(id,document_id,source_revision_id,parser_version,normalizer_version,manifest_sha256) VALUES (:id,:document,:source,'fixture','fixture',:sha)"
    )
    valid = {"id": canonical, "document": left, "source": source, "sha": "b" * 64}
    for changes in ({"document": right}, {"sha": "short"}):
        with pytest.raises(IntegrityError), engine.begin() as connection:
            connection.execute(canonical_sql, {**valid, **changes})
    with engine.begin() as connection:
        connection.execute(canonical_sql, valid)
    block_sql = text(
        "INSERT INTO knowledge_canonical_blocks(canonical_revision_id,block_id,artifact_ref,content_sha256,source_location_json) VALUES (:canonical,:block,'canonical/blocks/test.json',:sha,CAST(:location AS jsonb))"
    )
    valid_block = {
        "canonical": canonical,
        "block": block,
        "sha": "c" * 64,
        "location": '{"kind":"page","physical_page":1}',
    }
    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(block_sql, {**valid_block, "canonical": uuid4()})
    with engine.begin() as connection:
        connection.execute(block_sql, valid_block)
    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(block_sql, valid_block)
    engine.dispose()
