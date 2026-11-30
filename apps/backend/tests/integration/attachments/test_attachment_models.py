from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect


def test_migration_preserves_existing_workspaces_and_knowledge(postgres_url):
    config = Config(str(Path(__file__).resolve().parents[3] / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", postgres_url)
    command.upgrade(config, "head")
    engine = create_engine(postgres_url)
    try:
        inspector = inspect(engine)
        tables = set(inspector.get_table_names())
        assert {
            "chat_attachments",
            "chat_attachment_references",
            "chat_attachment_extractions",
            "workspaces",
            "knowledge_bases",
        } <= tables
        constraints = inspector.get_unique_constraints("chat_attachment_extractions")
        assert any(
            set(item["column_names"])
            == {"attachment_id", "source_sha256", "converter_version", "profile"}
            for item in constraints
        )
    finally:
        engine.dispose()
