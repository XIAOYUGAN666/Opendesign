from __future__ import annotations

import asyncio
from dataclasses import replace
from io import BytesIO
from pathlib import Path
from uuid import uuid4, uuid5

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from src.modules.knowledge.artifacts.manifest import SourceInventory
from src.modules.knowledge.artifacts.store import ArtifactIds, ArtifactStore
from src.modules.knowledge.models import CanonicalRevision, KnowledgeIngestionJob, SourceRevision
from src.modules.knowledge.representation.canonical import CanonicalWriter
from src.modules.knowledge.schemas import KnowledgeChunkMutationCommand, KnowledgeChunkQuery
from src.modules.knowledge.service import KnowledgeService
from tests.unit.modules.knowledge.test_canonical_representation import body


def config(url):
    value = Config(str(Path(__file__).resolve().parents[3] / "alembic.ini"))
    value.set_main_option("sqlalchemy.url", str(url).replace("%", "%%"))
    return value


def run(coro):
    with asyncio.Runner(loop_factory=asyncio.SelectorEventLoop) as runner:
        return runner.run(coro)


def test_retirement_migration_preserves_business_and_terminal_receipts(postgres_url):
    cfg = config(postgres_url)
    command.upgrade(cfg, "a10c94e21b76")
    engine = create_engine(postgres_url)
    job, receipt, base, deletion = (uuid4() for _ in range(4))
    with engine.begin() as c:
        c.execute(text("INSERT INTO knowledge_bases(id,name) VALUES (:id,'kept')"), {"id": base})
        c.execute(
            text(
                "INSERT INTO knowledge_ingestion_jobs(id,knowledge_base_id,version_id,source_kind,idempotency_key,display_name,stage,terminal_at) VALUES (:id,:base,:receipt,'local_file',:key,'receipt','terminal_failed',now())"
            ),
            {"id": job, "base": base, "receipt": None, "key": uuid4()},
        )
        c.execute(
            text(
                "INSERT INTO knowledge_deletion_jobs(id,knowledge_base_id,target_kind,state,target_version_ids_json) VALUES (:id,:base,'knowledge_base','deleted',jsonb_build_array(cast(:receipt AS text)))"
            ),
            {"id": deletion, "base": base, "receipt": str(receipt)},
        )
        # Existing unrelated business row (the workspace seed) is kept byte-for-byte.
        before = c.execute(text("SELECT row_to_json(w) FROM workspaces w ORDER BY id")).all()
    command.upgrade(cfg, "head")
    with engine.connect() as c:
        names = inspect(c).get_table_names()
        assert "knowledge_document_versions" not in names
        assert "knowledge_chunk_versions" not in names
        assert (
            c.execute(text("SELECT row_to_json(w) FROM workspaces w ORDER BY id")).all() == before
        )
        assert c.scalar(
            text("SELECT target_version_ids_json FROM knowledge_deletion_jobs WHERE id=:id"),
            {"id": deletion},
        ) == [str(receipt)]
        assert (
            c.scalar(
                text("SELECT count(*) FROM knowledge_ingestion_jobs WHERE id=:id"), {"id": job}
            )
            == 1
        )
    engine.dispose()


@pytest.mark.parametrize("blocking", ["writer", "unreceipted_content"])
def test_retirement_refuses_active_legacy_writers_without_deleting(postgres_url, blocking):
    cfg = config(postgres_url)
    command.upgrade(cfg, "a10c94e21b76")
    engine = create_engine(postgres_url)
    base = uuid4()
    with engine.begin() as c:
        c.execute(text("INSERT INTO knowledge_bases(id,name) VALUES (:id,'kept')"), {"id": base})
        if blocking == "writer":
            c.execute(
                text(
                    "INSERT INTO knowledge_ingestion_jobs(id,knowledge_base_id,source_kind,idempotency_key,display_name) VALUES (:id,:base,'local_file',:key,'pending')"
                ),
                {"id": uuid4(), "base": base, "key": uuid4()},
            )
        else:
            document = uuid4()
            c.execute(
                text(
                    "INSERT INTO knowledge_documents(id,knowledge_base_id,source_kind,source_identity_sha256,display_name,state) VALUES (:id,:base,'local_file',:sha,'unreceipted.pdf','deleted')"
                ),
                {"id": document, "base": base, "sha": "d" * 64},
            )
            c.execute(
                text(
                    "INSERT INTO knowledge_document_versions(id,document_id,version_number,source_sha256,content_fingerprint_sha256,source_mime_type,source_size_bytes,mineru_model,mineru_output_version,artifact_manifest_sha256) VALUES (:id,:document,1,:sha,:sha,'application/pdf',8,'vlm','v4',:sha)"
                ),
                {"id": uuid4(), "document": document, "sha": "e" * 64},
            )
    reason = (
        "requires stopped writers"
        if blocking == "writer"
        else "requires approved completed deletion receipts"
    )
    with pytest.raises(DBAPIError, match=reason):
        command.upgrade(cfg, "head")
    with engine.connect() as c:
        assert c.scalar(text("SELECT version_num FROM alembic_version")) == "a10c94e21b76"
        assert "knowledge_document_versions" in inspect(c).get_table_names()
    engine.dispose()


def test_retirement_accepts_only_receipted_t2_tombstones(postgres_url):
    cfg = config(postgres_url)
    command.upgrade(cfg, "a10c94e21b76")
    engine = create_engine(postgres_url)
    bases, documents, versions = ([uuid4() for _ in range(n)] for n in (5, 2, 8))
    workspace, binding = uuid4(), uuid4()
    with engine.begin() as c:
        c.execute(
            text(
                "INSERT INTO workspaces(id,name,kind,primary_workspace_binding_id) VALUES (:id,'preserved chat workspace','linked',:binding)"
            ),
            {"id": workspace, "binding": binding},
        )
        c.execute(
            text(
                "INSERT INTO workspace_bindings(id,workspace_id,kind,canonical_root_private,canonical_root_key_private,display_name,binding_version) VALUES (:id,:workspace,'linked','private-fixture','private-key','fixture',1)"
            ),
            {"id": binding, "workspace": workspace},
        )
        for base in bases:
            c.execute(
                text(
                    "INSERT INTO knowledge_bases(id,name,state) VALUES (:id,'deleted test corpus','deleted')"
                ),
                {"id": base},
            )
        for i, document in enumerate(documents):
            c.execute(
                text(
                    "INSERT INTO knowledge_documents(id,knowledge_base_id,source_kind,source_identity_sha256,display_name,state) VALUES (:id,:base,'local_file',:sha,'deleted.pdf','deleted')"
                ),
                {"id": document, "base": bases[i], "sha": "d" * 64},
            )
        for i, version in enumerate(versions):
            c.execute(
                text(
                    "INSERT INTO knowledge_document_versions(id,document_id,version_number,source_sha256,content_fingerprint_sha256,source_mime_type,source_size_bytes,mineru_model,mineru_output_version,artifact_manifest_sha256) VALUES (:id,:document,:ordinal,:sha,:sha,'application/pdf',8,'vlm','v4',:sha)"
                ),
                {"id": version, "document": documents[i % 2], "ordinal": i + 1, "sha": "e" * 64},
            )
        for i, base in enumerate(bases):
            import json

            c.execute(
                text(
                    "INSERT INTO knowledge_deletion_jobs(id,knowledge_base_id,target_kind,state,qdrant_deleted,artifacts_deleted,metadata_finalized,target_version_ids_json) VALUES (:id,:base,'knowledge_base','deleted',true,true,true,cast(:versions AS jsonb))"
                ),
                {
                    "id": uuid4(),
                    "base": base,
                    "versions": json.dumps([str(v) for j, v in enumerate(versions) if j % 2 == i]),
                },
            )
        c.execute(
            text(
                "INSERT INTO knowledge_mutations(id,knowledge_base_id,document_id,idempotency_key,command_sha256,command_json,expected_revisions_json,state,candidate_version_id,result_json) SELECT gen_random_uuid(),:base,:document,gen_random_uuid(),:sha,cast(:command AS jsonb),'{}','applied',:candidate,'{\"publishedVersionId\":\"receipt\"}' FROM generate_series(1,164)"
            ),
            {
                "base": bases[0],
                "document": documents[0],
                "sha": "f" * 64,
                "candidate": versions[0],
                "command": '{"action":"patch","patch":{"fields":{"text":"retired full body"}}}',
            },
        )
        before = c.execute(text("SELECT row_to_json(w) FROM workspaces w ORDER BY id")).all()
    command.upgrade(cfg, "head")
    with engine.connect() as c:
        assert c.scalar(text("SELECT count(*) FROM knowledge_bases")) == 5
        assert c.scalar(text("SELECT count(*) FROM knowledge_documents")) == 2
        assert c.scalar(text("SELECT count(*) FROM knowledge_mutations")) == 164
        assert c.scalar(text("SELECT count(*) FROM knowledge_deletion_jobs")) == 5
        assert (
            c.scalar(
                text(
                    "SELECT count(*) FROM knowledge_mutations WHERE terminal_version_receipt_id IS NOT NULL"
                )
            )
            == 164
        )
        assert (
            c.scalar(
                text(
                    "SELECT count(*) FROM knowledge_mutations WHERE command_json::text LIKE '%retired full body%'"
                )
            )
            == 0
        )
        assert (
            c.execute(text("SELECT row_to_json(w) FROM workspaces w ORDER BY id")).all() == before
        )
    engine.dispose()


def test_source_intake_catalog_body_assets_and_mutation_use_canonical(postgres_url, tmp_path):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        from src.modules.knowledge.assets import KnowledgeAssetNotFound
        from src.modules.knowledge.exceptions import KnowledgeRevisionConflict
        from src.modules.knowledge.management import (
            admit_chunk_mutation,
            asset_uuid,
            prepare_chunk_mutation,
        )

        engine = create_async_engine(postgres_url)
        factory = async_sessionmaker(engine, expire_on_commit=False)
        base = uuid4()
        async with factory.begin() as session:
            await session.execute(
                text("INSERT INTO knowledge_bases(id,name) VALUES (:id,'test')"), {"id": base}
            )
        store = ArtifactStore(tmp_path / "knowledge", max_source_bytes=1024 * 1024)
        service = KnowledgeService(factory, store)
        from PIL import Image

        buffer = BytesIO()
        Image.new("RGB", (4, 4), "white").save(buffer, format="PNG")
        source_bytes = buffer.getvalue()
        key, job_id = uuid4(), uuid4()
        staged = replace(
            store.stage_source(job_id, BytesIO(source_bytes), ".png"),
            display_name="test.png",
            source_identity_sha256="a" * 64,
            source_mime_type="image/png",
        )
        view = await service._commit_staged_local_file(base, job_id, key, staged, store)
        async with factory() as session:
            job = await session.get(KnowledgeIngestionJob, job_id)
            source = await session.get(SourceRevision, job.source_revision_id)
            assert job.candidate_canonical_id and job.source_revision_id
            assert await session.get(CanonicalRevision, job.candidate_canonical_id) is None
            assert source.sha256 == staged.sha256 and source.size_bytes == staged.size_bytes
            candidate, document = job.candidate_canonical_id, job.document_id
        # Same key is replayed without reopening a deleted caller-owned source/staging path.
        assert (await service._find_ingestion_by_key(base, key)).id == view.id
        again_id = uuid4()
        again = replace(
            store.stage_source(again_id, BytesIO(source_bytes), ".png"),
            display_name="renamed.png",
            source_identity_sha256="b" * 64,
            source_mime_type="image/png",
        )
        duplicate = await service._commit_staged_local_file(base, again_id, uuid4(), again, store)
        assert duplicate.stage == "duplicate" and duplicate.document_id == document
        record = next(
            record
            for record in __import__(
                "src.modules.knowledge.artifacts.manifest", fromlist=["_read_manifest"]
            )._read_manifest(
                store,
                ArtifactIds(base, document, candidate),
                "artifacts.json",
                job.checkpoint_json["artifactManifestSha256"],
            )
            if str(record.relative_path).startswith("source/original.")
        )
        writer = CanonicalWriter(factory, store)
        canonical = await writer.write(
            operation_id=job_id,
            canonical_revision_id=candidate,
            source_revision_id=source.id,
            source_reference=store.reference(ArtifactIds(base, document, candidate), record),
            parser_version="fixture",
            normalizer_version="fixture",
            inventory=SourceInventory(objects=(), status="unknown", gaps=("fixture",)),
            blocks=(body(),),
            assets=(),
        )
        generation = uuid4()
        async with factory.begin() as session:
            await session.execute(
                text(
                    "INSERT INTO knowledge_index_generations(id,manifest_json,manifest_sha256) VALUES (:id,'{}',:sha)"
                ),
                {"id": generation, "sha": "c" * 64},
            )
            await session.execute(
                text(
                    "INSERT INTO knowledge_generation_canonical_revisions(generation_id,canonical_revision_id,source_revision_id) VALUES (:g,:c,:s)"
                ),
                {"g": generation, "c": canonical.id, "s": source.id},
            )
            await session.execute(
                text("UPDATE knowledge_index_generations SET state='published' WHERE id=:id"),
                {"id": generation},
            )
            await session.execute(
                text(
                    "UPDATE knowledge_generation_catalog SET current_generation_id=:id WHERE id=1"
                ),
                {"id": generation},
            )
            await session.execute(
                text("UPDATE knowledge_documents SET state='active' WHERE id=:id"), {"id": document}
            )
        detail = await service.get_document(base, document)
        assert detail.current_version_id == candidate
        assert (
            detail.versions[0].id == candidate and detail.versions[0].publish_state == "published"
        )
        assert detail.versions[0].source_size_bytes == len(source_bytes)
        assert detail.versions[0].source_revision_id == source.id
        assert detail.versions[0].source_sha256 == source.sha256
        assert detail.versions[0].canonical_manifest_sha256 == canonical.manifest_sha256
        chunks = await service.list_chunks(base, document, KnowledgeChunkQuery())
        assert chunks.total == 1 and chunks.items[0].version_id == candidate
        download = await service.get_download(base, document, candidate)
        assert download.sha256 == source.sha256
        with pytest.raises(KnowledgeAssetNotFound):
            await service.get_asset(uuid4(), document, candidate, download.asset_id)
        with pytest.raises(KnowledgeAssetNotFound):
            await service.get_asset(
                base, document, candidate, asset_uuid(document, "canonical/blocks/x.json")
            )
        with pytest.raises(KnowledgeAssetNotFound):
            await service.get_asset(
                base,
                document,
                candidate,
                asset_uuid(document, f"canonical/blocks/{chunks.items[0].chunk_id}.json"),
            )
        import json

        content_asset = await service.get_asset(
            base, document, candidate, uuid5(candidate, f"chunk-content:{chunks.items[0].chunk_id}")
        )
        assert json.loads(content_asset.data)["kind"] == "table"
        assert "raw_block" not in content_asset.data.decode()
        assert (await service.get_preview(base, document, candidate)).status == "ready"
        command_value = KnowledgeChunkMutationCommand(
            action="disable",
            targets=[{"chunk_id": chunks.items[0].chunk_id, "expected_revision": 1}],
        )
        from src.modules.knowledge.representation.canonical import CanonicalReader

        reader = CanonicalReader(factory, store)
        from src.modules.knowledge.exceptions import KnowledgeChunkContentInvalid

        with pytest.raises(KnowledgeChunkContentInvalid):
            await prepare_chunk_mutation(
                factory,
                base_id=base,
                document_id=document,
                command=KnowledgeChunkMutationCommand.model_validate(
                    {
                        "action": "create",
                        "create": {
                            "chunkId": str(uuid4()),
                            "content": {"kind": "image", "assetIds": [str(uuid4())]},
                        },
                    }
                ),
                reader=reader,
                store=store,
            )
        mutation_key = uuid4()
        prepared = await prepare_chunk_mutation(
            factory,
            base_id=base,
            document_id=document,
            command=command_value,
            reader=reader,
            store=store,
        )
        async with factory.begin() as session:
            mutation = await admit_chunk_mutation(
                session,
                base_id=base,
                document_id=document,
                command=command_value,
                idempotency_key=mutation_key,
                prepared=prepared,
            )
            assert (
                mutation.expected_canonical_id == candidate
                and mutation.candidate_canonical_id != candidate
            )
            assert mutation.command_json["scope"] == "chunk_revision"
            assert "targets" not in mutation.command_json
        async with factory.begin() as session:
            replay = await admit_chunk_mutation(
                session,
                base_id=base,
                document_id=document,
                command=command_value,
                idempotency_key=mutation_key,
                prepared=prepared,
            )
            assert replay.id == mutation.id
        async with factory.begin() as session:
            with pytest.raises(KnowledgeRevisionConflict):
                await admit_chunk_mutation(
                    session,
                    base_id=base,
                    document_id=document,
                    command=command_value.model_copy(update={"action": "enable"}),
                    idempotency_key=mutation_key,
                    prepared=prepared,
                )
        from src.modules.knowledge.management import (
            materialize_mutation_command,
            read_mutation_command,
        )

        command_patch = KnowledgeChunkMutationCommand.model_validate(
            {
                "action": "patch",
                "patch": {
                    "chunkId": str(chunks.items[0].chunk_id),
                    "expectedRevision": 1,
                    "fields": {"html": "<table>complete edited content only in artifact</table>"},
                },
            }
        )
        patch_prepared = await prepare_chunk_mutation(
            factory,
            base_id=base,
            document_id=document,
            command=command_patch,
            reader=reader,
            store=store,
        )
        async with factory.begin() as session:
            patch = await admit_chunk_mutation(
                session,
                base_id=base,
                document_id=document,
                command=command_patch,
                idempotency_key=uuid4(),
                prepared=patch_prepared,
            )
        assert "complete edited content" not in str(patch.command_json)
        with pytest.raises(KnowledgeRevisionConflict):
            read_mutation_command(store, patch)
        materialize_mutation_command(store, patch, command_patch)
        assert read_mutation_command(store, patch, allow_pending=True) == command_patch
        assert patch.command_json["ready"] is False
        patch.candidate_canonical_id = uuid4()
        assert read_mutation_command(store, patch, allow_pending=True) == command_patch
        # Same source and even different sources of the same document cannot share a generation.
        with create_engine(postgres_url).begin() as sync:
            second, another_source, third, building = (uuid4() for _ in range(4))
            sync.execute(
                text(
                    "INSERT INTO knowledge_canonical_revisions(id,source_revision_id,parser_version,normalizer_version,manifest_sha256) VALUES (:id,:source,'fixture','fixture',:sha)"
                ),
                {"id": second, "source": source.id, "sha": "f" * 64},
            )
            sync.execute(
                text(
                    "INSERT INTO knowledge_source_revisions(id,knowledge_base_id,document_id,sha256,size_bytes,artifact_ref) VALUES (:id,:base,:doc,:sha,8,'source/original.png')"
                ),
                {"id": another_source, "base": base, "doc": document, "sha": "e" * 64},
            )
            sync.execute(
                text(
                    "INSERT INTO knowledge_canonical_revisions(id,source_revision_id,parser_version,normalizer_version,manifest_sha256) VALUES (:id,:source,'fixture','fixture',:sha)"
                ),
                {"id": third, "source": another_source, "sha": "f" * 64},
            )
            sync.execute(
                text(
                    "INSERT INTO knowledge_index_generations(id,manifest_json,manifest_sha256) VALUES (:id,'{}',:sha)"
                ),
                {"id": building, "sha": "f" * 64},
            )
            sync.execute(
                text(
                    "INSERT INTO knowledge_generation_canonical_revisions(generation_id,canonical_revision_id,source_revision_id) VALUES (:g,:c,:s)"
                ),
                {"g": building, "c": candidate, "s": source.id},
            )
            for rejected, rejected_source in ((second, source.id), (third, another_source)):
                with pytest.raises(DBAPIError), sync.begin_nested():
                    sync.execute(
                        text(
                            "INSERT INTO knowledge_generation_canonical_revisions(generation_id,canonical_revision_id,source_revision_id) VALUES (:g,:c,:s)"
                        ),
                        {"g": building, "c": rejected, "s": rejected_source},
                    )
        await engine.dispose()

    run(exercise())


@pytest.mark.parametrize("crash", ["before_copy", "after_copy", "tampered_copy"])
def test_intake_crash_retry_uses_only_reserved_owned_bytes(
    postgres_url, tmp_path, monkeypatch, crash
):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        from src.modules.knowledge.crud import operation_claim
        from src.modules.knowledge.schemas import LocalFileIngestionRequest

        engine = create_async_engine(postgres_url)
        factory = async_sessionmaker(engine, expire_on_commit=False)
        base, job_id, request_key = uuid4(), uuid4(), uuid4()
        key = uuid5(request_key, "local-file:0")
        async with factory.begin() as session:
            await session.execute(
                text("INSERT INTO knowledge_bases(id,name) VALUES (:id,'test')"), {"id": base}
            )
        store = ArtifactStore(tmp_path / "knowledge", max_source_bytes=1024)
        service = KnowledgeService(factory, store)
        staged = replace(
            store.stage_source(job_id, BytesIO(b"measured bytes"), ".png"),
            display_name="test.png",
            source_identity_sha256="c" * 64,
            source_mime_type="image/png",
        )
        commit = ArtifactStore.commit_source
        owned = None

        def crash_commit(self, ids, value):
            nonlocal owned
            owned = ids
            if crash != "before_copy":
                commit(self, ids, value)
            raise RuntimeError("simulated process stop")

        with monkeypatch.context() as patch:
            patch.setattr(ArtifactStore, "commit_source", crash_commit)
            with pytest.raises(RuntimeError, match="simulated process stop"):
                await service._commit_staged_local_file(base, job_id, key, staged, store)
        async with factory() as session:
            reserved = await session.get(KnowledgeIngestionJob, job_id)
            assert reserved.stage == "accepted" and reserved.source_revision_id is None
            assert reserved.candidate_canonical_id == owned.version_id
        # The physical job claim prevents another retry/recovery from failing live intake.
        async with operation_claim(factory, job_id, wait=True):
            assert (await service._find_ingestion_by_key(base, key)).stage == "accepted"
        if crash == "tampered_copy":
            import os

            target = store.version_root(owned) / "source/original.png"
            os.chmod(target, 0o666)
            target.write_bytes(b"tampered")
        request = LocalFileIngestionRequest(
            idempotency_key=request_key,
            files=[
                {
                    "ordinal": 0,
                    "selected_path": str(tmp_path / "never-open-this-deleted-user-file.png"),
                }
            ],
        )
        recovered = (await service.accept_local_files(base, request))[0]
        assert recovered.id == job_id
        assert recovered.stage == (
            "source_prepared" if crash == "after_copy" else "terminal_failed"
        )
        assert (await service._finish_source_intake(job_id, store)).stage == recovered.stage
        async with factory() as session:
            job = await session.get(KnowledgeIngestionJob, job_id)
            assert job.candidate_canonical_id == owned.version_id
            if crash == "after_copy":
                assert job.source_revision_id is not None
            else:
                assert (
                    job.source_revision_id is None
                    and job.safe_error_category == "artifact_integrity_failed"
                )
        await engine.dispose()

    run(exercise())
