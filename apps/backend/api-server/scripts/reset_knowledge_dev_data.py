"""Explicit development-only reset of this application's disposable knowledge corpus.

No backup, export, alternate runtime, or arbitrary target arguments. The application
must be stopped before --execute. Other business tables and external sources stay intact.
"""

from __future__ import annotations

import argparse
import json
import secrets
import shutil
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from uuid import UUID

from pydantic import SecretStr
from qdrant_client import QdrantClient
from sqlalchemy import create_engine, inspect, text

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.infrastructure.config.settings import Settings
from src.modules.knowledge.artifacts.store import ArtifactStore, _filesystem_path

_TABLES = (
    "knowledge_mutations",
    "knowledge_chunk_versions",
    "knowledge_chunk_identities",
    "knowledge_ingestion_jobs",
    "knowledge_deletion_jobs",
    "knowledge_document_versions",
    "knowledge_documents",
    "knowledge_bases",
)
_CORPUS_DIRECTORIES = frozenset({"artifacts", "staging", "quarantine"})


@dataclass(frozen=True)
class ResetReport:
    executed: bool
    rows: dict[str, int]
    artifact_file_count: int
    collection_present: bool


def _verified_root(settings: Settings) -> Path:
    if settings.api_server_environment != "development" or not settings.api_server_data_dir:
        raise ValueError("reset requires an explicitly configured development data directory")
    base = Path(settings.api_server_data_dir)
    root = base / "knowledge"
    if base.is_symlink() or base.is_junction() or root.is_symlink() or root.is_junction():
        raise ValueError("linked reset roots are forbidden")
    base = base.resolve(strict=True)
    root = root.resolve(strict=True)
    if root.parent != base or root.name != "knowledge" or base == Path(base.anchor):
        raise ValueError("reset target must be the dedicated knowledge child")
    if any(child.name not in _CORPUS_DIRECTORIES | {"provider-cache"} for child in root.iterdir()):
        raise ValueError("reset root contains unrecognized entries")
    for directory in root.iterdir():
        if directory.name not in _CORPUS_DIRECTORIES:
            continue  # Model cache is not corpus data and is never traversed or deleted.
        for child in (directory, *directory.rglob("*")):
            if (
                child.is_symlink()
                or child.is_junction()
                or not child.resolve().is_relative_to(root)
            ):
                raise ValueError("linked or escaping artifact entries are forbidden")
    return root


def reset_knowledge_dev_data(settings: Settings, *, execute: bool) -> ResetReport:
    root = _verified_root(settings)
    engine = create_engine(settings.database_url.get_secret_value())
    client = QdrantClient(
        url=str(settings.qdrant_url),
        api_key=settings.qdrant_api_key.get_secret_value() if settings.qdrant_api_key else None,
        timeout=20,
        check_compatibility=False,
    )
    try:
        actual = set(inspect(engine).get_table_names())
        if {name for name in actual if name.startswith("knowledge_")} - set(_TABLES):
            raise ValueError("unrecognized knowledge tables require owner review")
        tables = [name for name in _TABLES if name in actual]
        with engine.connect() as connection:
            rows = {
                name: int(connection.execute(text(f'SELECT count(*) FROM "{name}"')).scalar_one())
                for name in tables
            }
            base_ids = {
                UUID(str(value))
                for value in connection.execute(text("SELECT id FROM knowledge_bases")).scalars()
            }
        files = sum(
            child.is_file()
            for directory in root.iterdir()
            if directory.name in _CORPUS_DIRECTORIES
            for child in directory.rglob("*")
        )
        present = client.collection_exists("knowledge")
        if present:
            offset = None
            while True:
                points, offset = client.scroll(
                    collection_name="knowledge",
                    limit=256,
                    offset=offset,
                    with_payload=["knowledge_base_id"],
                    with_vectors=False,
                )
                for point in points:
                    if (
                        not point.payload
                        or UUID(str(point.payload.get("knowledge_base_id"))) not in base_ids
                    ):
                        raise ValueError("vector collection contains unverified tenant scope")
                if offset is None:
                    break
        if not execute:
            return ResetReport(False, rows, files, present)
        # Revalidate the entire resolved target immediately before filesystem mutation.
        if _verified_root(settings) != root:
            raise ValueError("reset root changed during preflight")
        if present and (
            not client.delete_collection("knowledge") or client.collection_exists("knowledge")
        ):
            raise RuntimeError("vector cleanup was not confirmed")
        for child in root.iterdir():
            if child.name not in _CORPUS_DIRECTORIES:
                continue
            if not child.resolve().is_relative_to(root):
                raise ValueError("artifact cleanup escaped its root")
            if child.is_dir():
                shutil.rmtree(_filesystem_path(child), onexc=ArtifactStore._remove_read_only)
            else:
                child.unlink()
        with engine.begin() as connection:
            connection.execute(text("SET LOCAL lock_timeout = '5s'"))
            for name in tables:
                if name == "knowledge_document_versions":
                    connection.execute(
                        text("UPDATE knowledge_documents SET current_version_id=NULL")
                    )
                connection.execute(text(f'DELETE FROM "{name}"'))
        return ResetReport(True, rows, files, present)
    finally:
        client.close()
        engine.dispose()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    try:
        # This standalone owner tool does not call HTTP. These throwaway principals
        # satisfy shared settings validation; they grant no running Host authority.
        settings = Settings(  # type: ignore[call-arg]  # Remaining required values come from API .env.
            api_server_public_token=SecretStr(secrets.token_hex(32)),
            api_server_tauri_token=SecretStr(secrets.token_hex(32)),
            api_server_agent_token=SecretStr(secrets.token_hex(32)),
        )
        report = reset_knowledge_dev_data(settings, execute=args.execute)
        print(json.dumps(asdict(report), sort_keys=True))
        return 0
    except Exception as error:  # noqa: BLE001 - CLI boundary must never print provider secrets.
        print("Knowledge reset refused or incomplete: " + type(error).__name__, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
