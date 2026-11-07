"""Current canonical SQL fixture, independent of HTTP/lifespan composition."""

from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine


def alembic_config(database_url):
    config = Config(str(Path(__file__).resolve().parents[2] / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", str(database_url).replace("%", "%%"))
    return config


@pytest.fixture
def setup_catalog(postgres_url):
    # postgres_url is the existing conftest's maintenance-authorized, uniquely
    # named disposable DB. No test can redirect this fixture to application data.
    command.upgrade(alembic_config(postgres_url), "head")
    engine = create_engine(postgres_url)
    base_id, document_id = uuid4(), uuid4()
    with engine.begin() as connection:
        connection.execute(
            text("INSERT INTO knowledge_bases(id,name) VALUES (:id,'test')"), {"id": base_id}
        )
        connection.execute(
            text(
                "INSERT INTO knowledge_documents(id,knowledge_base_id,source_kind,source_identity_sha256,display_name) VALUES (:id,:base,'local_file',:sha,'test.pdf')"
            ),
            {"id": document_id, "base": base_id, "sha": "a" * 64},
        )
    factory = async_sessionmaker(
        create_async_engine(str(postgres_url), pool_pre_ping=True), expire_on_commit=False
    )
    try:
        yield engine, factory, base_id, document_id
    finally:
        engine.dispose()
