from __future__ import annotations

from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect

WORKSPACE_ROOT = Path(__file__).resolve().parents[3]
PHASE_THREE_TABLES = frozenset(
    {
        "workspace_snapshots",
        "workspace_snapshot_entries",
        "workspace_run_leases",
        "workspace_changesets",
        "workspace_changes",
        "workspace_apply_journals",
        "workspace_apply_journal_steps",
    }
)


def migration_config(postgres_url: str) -> Config:
    config = Config(str(WORKSPACE_ROOT / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", postgres_url)
    return config


def test_workspace_migration_defines_the_phase_one_database_contract(postgres_url: str) -> None:
    assert (WORKSPACE_ROOT / "alembic.ini").is_file()
    assert (WORKSPACE_ROOT / "migrations" / "env.py").is_file()

    config = migration_config(postgres_url)
    command.upgrade(config, "head")
    command.upgrade(config, "head")
    script = ScriptDirectory.from_config(config)

    engine = create_engine(postgres_url)
    with engine.connect() as connection:
        assert (
            MigrationContext.configure(connection).get_current_revision()
            == script.get_current_head()
        )
    inspector = inspect(engine)
    assert {"workspaces", "workspace_bindings", "workspace_folder_intents"} <= set(
        inspector.get_table_names()
    )
    assert PHASE_THREE_TABLES <= set(inspector.get_table_names())

    workspace_foreign_keys = {
        foreign_key["name"]: foreign_key for foreign_key in inspector.get_foreign_keys("workspaces")
    }
    binding_foreign_keys = {
        foreign_key["name"]: foreign_key
        for foreign_key in inspector.get_foreign_keys("workspace_bindings")
    }
    assert workspace_foreign_keys["workspaces_primary_workspace_binding_fk"][
        "constrained_columns"
    ] == [
        "primary_workspace_binding_id",
        "id",
    ]
    assert binding_foreign_keys["workspace_bindings_workspace_fk"]["constrained_columns"] == [
        "workspace_id"
    ]

    binding_checks = {
        constraint["name"] for constraint in inspector.get_check_constraints("workspace_bindings")
    }
    intent_checks = {
        constraint["name"]
        for constraint in inspector.get_check_constraints("workspace_folder_intents")
    }
    assert {
        "workspace_bindings_binding_version_positive",
        "workspace_bindings_sync_policy_version_positive",
        "workspace_bindings_workspace_revision_positive",
    } <= binding_checks
    assert "workspace_folder_intents_expiry_after_creation" in intent_checks

    binding_indexes = {index["name"] for index in inspector.get_indexes("workspace_bindings")}
    assert {
        "workspace_bindings_one_current_workspace_unique",
        "workspace_bindings_one_current_root_unique",
    } <= binding_indexes

    for table_name in ("workspaces", "workspace_bindings", "workspace_folder_intents"):
        columns = {column["name"]: column for column in inspector.get_columns(table_name)}
        assert "UUID" in str(columns["id"]["type"]).upper()
        assert columns["created_at"]["type"].timezone is True


def test_task_draft_abandon_is_a_forward_migration(postgres_url: str) -> None:
    config = migration_config(postgres_url)
    command.upgrade(config, "head")
    engine = create_engine(postgres_url)
    try:
        after = {
            row["name"]: row["sqltext"]
            for row in inspect(engine).get_check_constraints("workspace_task_overlay_stages")
        }
        assert "abandoned" in after["workspace_task_overlay_stages_state_check"]
        assert "abandoned" in after["workspace_task_overlay_stages_sealed_at_check"]
        columns = {
            row["name"]: row for row in inspect(engine).get_columns("workspace_task_overlay_stages")
        }
        assert columns["lease_id"]["nullable"] is True
        lease_fk = next(
            row
            for row in inspect(engine).get_foreign_keys("workspace_task_overlay_stages")
            if row["name"] == "workspace_task_overlay_stages_lease_fk"
        )
        assert lease_fk["constrained_columns"] == ["lease_id"]
        assert lease_fk["referred_table"] == "workspace_run_leases"
    finally:
        engine.dispose()


def test_workspace_sync_downgrade_removes_only_phase_three_records(
    postgres_url: str,
) -> None:
    config = migration_config(postgres_url)
    command.upgrade(config, "0003_workspace_sync_records")
    command.downgrade(config, "0002_project_unavailable")

    engine = create_engine(postgres_url)
    try:
        inspector = inspect(engine)
        assert "workspace_revision" not in {
            column["name"] for column in inspector.get_columns("workspace_bindings")
        }
        assert not PHASE_THREE_TABLES & set(inspector.get_table_names())
    finally:
        engine.dispose()

    command.upgrade(config, "0003_workspace_sync_records")
    engine = create_engine(postgres_url)
    try:
        inspector = inspect(engine)
        assert "workspace_revision" in {
            column["name"] for column in inspector.get_columns("workspace_bindings")
        }
        assert PHASE_THREE_TABLES <= set(inspector.get_table_names())
    finally:
        engine.dispose()
