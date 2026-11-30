from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from alembic import command
from fastapi.testclient import TestClient
from pydantic import TypeAdapter
from sqlalchemy import select

from src.interfaces.api.app_factory import create_app
from src.infrastructure.auth.principals import Principal
from src.modules.knowledge.deletion import KnowledgeDeletionCoordinator
from src.modules.knowledge.exceptions import KnowledgeSearchFailure
from src.modules.knowledge.ingestion.checkpoints import OperationCheckpointConflict
from src.modules.knowledge.models import (
    CanonicalBlock,
    GenerationCanonicalRevision,
    IndexGeneration,
    KnowledgeDocument,
    KnowledgeGenerationCatalog,
)
from src.modules.knowledge.publication import CatalogConflict, PublicationService
from src.modules.knowledge.research import ResearchService
from src.modules.knowledge.retrieval.contracts import (
    EvidenceLocator,
    SafeSearchCorrelation,
    SelectedScope,
    SourceLocation,
)
from tests.integration.knowledge.test_canonical_catalog import config, run
from tests.integration.knowledge.test_generation_coordinator import (
    candidate,
    fixture,
    publish,
    ready,
)
from tests.integration.knowledge.test_knowledge_catalog_api import _settings
from tests.integration.knowledge.test_knowledge_deletion import ScopedVectors

AGENT = Principal("agent-internal")
CORRELATION = SafeSearchCorrelation(
    thread_id="thread-1", run_id="run-1", task_tool_call_id="task-1"
)


async def _published(factory, store, coordinator):
    job, canonical = await candidate(factory, store)
    manifest = await ready(coordinator, job, canonical)
    await publish(factory, store, job, manifest)
    return canonical, manifest, job.knowledge_base_id


@pytest.mark.parametrize("change", ["same_task", "different_task", "disable", "publish"])
def test_research_pins_snapshot_and_revalidates_current_members(postgres_url, tmp_path, change):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        engine, factory, store, _provider, _vectors, coordinator = await fixture(
            postgres_url, tmp_path
        )
        try:
            canonical, manifest, base_id = await _published(factory, store, coordinator)
            service = ResearchService(factory, store)
            scope = SelectedScope(kind="selected", knowledge_base_ids=(base_id,))
            context = await service.open(scope, CORRELATION, principal=AGENT)
            assert context.generation_id == manifest.generation_id
            assert tuple(item.canonical_revision_id for item in context.members) == (canonical.id,)
            if change == "same_task":
                assert await service.load(context.id, CORRELATION, principal=AGENT) == context
                return
            other = CORRELATION
            if change == "different_task":
                other = CORRELATION.model_copy(update={"task_tool_call_id": "task-other"})
            elif change == "disable":
                async with factory.begin() as session:
                    document = await session.get(KnowledgeDocument, canonical.document_id)
                    document.enabled = False
                    document.revision += 1
            else:
                job, replacement = await candidate(
                    factory,
                    store,
                    base=base_id,
                    document=canonical.document_id,
                    parent=canonical.id,
                    text="current revision",
                )
                await publish(factory, store, job, await ready(coordinator, job, replacement))
            with pytest.raises(KnowledgeSearchFailure) as error:
                await service.load(context.id, other, principal=AGENT)
            expected = (
                "research_context_unavailable"
                if change == "different_task"
                else "research_context_stale"
            )
            assert error.value.details == {"code": expected}
        finally:
            await engine.dispose()

    run(exercise())


def test_expired_parent_read_renews_only_after_exact_evidence_validation(postgres_url, tmp_path):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        engine, factory, store, _provider, _vectors, coordinator = await fixture(
            postgres_url, tmp_path
        )
        try:
            canonical, manifest, base_id = await _published(factory, store, coordinator)
            now = datetime(2026, 11, 7, tzinfo=UTC)
            service = ResearchService(factory, store, clock=lambda: now, ttl=timedelta(seconds=30))
            scope = SelectedScope(kind="selected", knowledge_base_ids=(base_id,))
            context = await service.open(scope, CORRELATION, principal=AGENT)
            async with factory() as session:
                block = await session.scalar(
                    select(CanonicalBlock).where(
                        CanonicalBlock.canonical_revision_id == canonical.id
                    )
                )
            assert block is not None
            locator = EvidenceLocator(
                canonical_revision_id=canonical.id,
                block_id=block.block_id,
                location=TypeAdapter(SourceLocation).validate_python(block.source_location_json),
            )
            now += timedelta(seconds=31)
            # Recreate the service before resume. The lease and the exact evidence
            # check must survive the loss of the original service instance.
            service = ResearchService(factory, store, clock=lambda: now, ttl=timedelta(seconds=30))
            invalid = await service.validate(
                context.id,
                (locator.model_copy(update={"block_id": uuid4()}),),
                CORRELATION,
                principal=AGENT,
            )
            assert invalid.status == "unavailable" and invalid.context_id is None
            renewed = await service.validate(context.id, (locator,), CORRELATION, principal=AGENT)
            assert renewed.status == "valid" and renewed.context_id != context.id
            new_context = await service.load(renewed.context_id, CORRELATION, principal=AGENT)
            assert new_context.generation_id == manifest.generation_id
        finally:
            await engine.dispose()

    run(exercise())


def test_switch_generation_preserves_pinned_snapshot_until_lease_expiry(postgres_url, tmp_path):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        engine, factory, store, _provider, _vectors, coordinator = await fixture(
            postgres_url, tmp_path
        )
        try:
            canonical, first, base_id = await _published(factory, store, coordinator)
            service = ResearchService(factory, store)
            scope = SelectedScope(kind="selected", knowledge_base_ids=(base_id,))
            original = await service.open(scope, CORRELATION, principal=AGENT)
            # Rebuild the identical canonical membership into a new index generation.
            second = first.model_copy(update={"generation_id": uuid4()})
            async with factory.begin() as session:
                indexed = IndexGeneration(
                    id=second.generation_id,
                    manifest_json=second.model_dump(mode="json"),
                    manifest_sha256=second.sha256,
                    state="building",
                )
                session.add(indexed)
                await session.flush()
                session.add(
                    GenerationCanonicalRevision(
                        generation_id=second.generation_id,
                        canonical_revision_id=canonical.id,
                        document_id=canonical.document_id,
                        source_revision_id=canonical.source_revision_id,
                    )
                )
                await session.flush()
                indexed.state = "published"
                (await session.get(IndexGeneration, first.generation_id)).state = "superseded"
                catalog = await session.get(KnowledgeGenerationCatalog, 1)
                catalog.current_generation_id = second.generation_id
                catalog.revision += 1
            assert (
                await service.load(original.id, CORRELATION, principal=AGENT)
            ).generation_id == first.generation_id
            assert (
                await service.open(scope, CORRELATION, principal=AGENT)
            ).generation_id == second.generation_id
        finally:
            await engine.dispose()

    run(exercise())


@pytest.mark.parametrize("watermark,floor", [(0, 1), (1, 0)])
def test_restoration_without_required_revocation_facts_fails_closed(
    postgres_url, tmp_path, watermark, floor
):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        engine, factory, store, _provider, _vectors, coordinator = await fixture(
            postgres_url, tmp_path
        )
        try:
            _canonical, _manifest, base_id = await _published(factory, store, coordinator)
            async with factory.begin() as session:
                catalog = await session.get(KnowledgeGenerationCatalog, 1)
                catalog.high_water_mark = watermark
            service = ResearchService(factory, store, restore_watermark_floor=floor)
            scope = SelectedScope(kind="selected", knowledge_base_ids=(base_id,))
            with pytest.raises(KnowledgeSearchFailure) as error:
                await service.open(scope, CORRELATION, principal=AGENT)
            assert error.value.details == {"code": "research_context_unavailable"}
        finally:
            await engine.dispose()

    run(exercise())


@pytest.mark.parametrize("during_validation", [False, True])
def test_delete_revokes_the_retained_research_generation_before_cleanup(
    postgres_url, tmp_path, monkeypatch, during_validation
):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        engine, factory, store, _provider, vectors, coordinator = await fixture(
            postgres_url, tmp_path, vector_store=ScopedVectors()
        )
        try:
            canonical, manifest, base_id = await _published(factory, store, coordinator)
            service = ResearchService(factory, store)
            scope = SelectedScope(kind="selected", knowledge_base_ids=(base_id,))
            context = await service.open(scope, CORRELATION, principal=AGENT)
            deletion = KnowledgeDeletionCoordinator(
                factory,
                store,
                vectors,
                coordinator,
                PublicationService(factory, store),
                profile=manifest.profile,
            )
            if during_validation:
                verify_evidence = service._verified_evidence
                admitted = []

                async def verify_then_delete(snapshot, evidence):
                    verified = await verify_evidence(snapshot, evidence)
                    assert verified
                    admitted.append(await deletion._admit(base_id, canonical.document_id, None))
                    return verified

                monkeypatch.setattr(service, "_verified_evidence", verify_then_delete)
                with pytest.raises(KnowledgeSearchFailure) as error:
                    await service.validate(context.id, (), CORRELATION, principal=AGENT)
                (job_id,) = admitted
            else:
                backfill_job, backfill_canonical = await candidate(factory, store)
                backfill = await ready(coordinator, backfill_job, backfill_canonical)
                job_id = await deletion._admit(base_id, canonical.document_id, None)
                with pytest.raises((OperationCheckpointConflict, CatalogConflict)):
                    await publish(factory, store, backfill_job, backfill)
                with pytest.raises(KnowledgeSearchFailure) as error:
                    await service.load(context.id, CORRELATION, principal=AGENT)
            assert error.value.details == {"code": "research_context_stale"}
            assert not (await service.open(scope, CORRELATION, principal=AGENT)).members
            assert (await deletion.resume(job_id)).state == "deleted"
            assert not (await service.open(scope, CORRELATION, principal=AGENT)).members
        finally:
            await engine.dispose()

    run(exercise())


def test_research_http_requires_agent_principal_and_same_task(postgres_url, tmp_path):
    command.upgrade(config(postgres_url), "head")
    app = create_app(_settings(postgres_url, tmp_path))
    prefix = "/api/internal/v1/knowledge/research-contexts"
    agent = {"authorization": "Bearer agent-token-for-integration-tests"}
    correlation = CORRELATION.model_dump(mode="json", by_alias=True)
    payload = {"scope": {"kind": "all_active_global"}, "correlation": correlation}
    with TestClient(app) as client:
        assert client.post(prefix, json=payload).status_code == 401
        assert (
            client.post(
                prefix,
                json=payload,
                headers={"authorization": "Bearer public-token-for-integration-tests"},
            ).status_code
            == 403
        )
        opened = client.post(prefix, json=payload, headers=agent)
        assert opened.status_code == 201, opened.json()
        result = opened.json()
        assert set(result) == {"id", "expiresAt"}
        path = f"{prefix}/{result['id']}/validate"
        request = {"correlation": correlation, "evidence": []}
        assert client.post(path, json=request, headers=agent).json()["status"] == "valid"
        request["correlation"] = {**correlation, "taskToolCallId": "other-task"}
        incorrect = client.post(path, json=request, headers=agent)
        missing = client.post(f"{prefix}/{uuid4()}/validate", json=request, headers=agent)
        assert incorrect.status_code == missing.status_code == 404
        incorrect_error = incorrect.json()["error"]
        missing_error = missing.json()["error"]
        assert incorrect_error.pop("correlationId") != missing_error.pop("correlationId")
        assert incorrect_error == missing_error


def test_read_finishing_after_delete_cannot_return_old_context(postgres_url, tmp_path):
    from httpx import ASGITransport, AsyncClient

    from src.interfaces.api.app_factory import create_app
    from src.interfaces.api.dependencies import (
        get_knowledge_reader,
        get_knowledge_research,
    )
    from src.modules.knowledge.retrieval.read_contracts import ReadResult
    from tests.unit.infrastructure.test_settings import make_settings

    command.upgrade(config(postgres_url), "head")

    async def exercise():
        engine, factory, store, _, vectors, coordinator = await fixture(
            postgres_url, tmp_path, vector_store=ScopedVectors()
        )
        try:
            canonical, manifest, base_id = await _published(factory, store, coordinator)
            research = ResearchService(factory, store)
            scope = SelectedScope(kind="selected", knowledge_base_ids=(base_id,))
            handle = await research.open(scope, CORRELATION, principal=AGENT)
            deletion = KnowledgeDeletionCoordinator(
                factory,
                store,
                vectors,
                coordinator,
                PublicationService(factory, store),
                profile=manifest.profile,
            )

            class Reader:
                async def read(self, request, context):
                    assert context.members[0].document_id == canonical.document_id
                    await deletion.admit_document(base_id, canonical.document_id)
                    return ReadResult(items=())

            app = create_app(make_settings(api_server_data_dir=str(tmp_path)))
            app.dependency_overrides[get_knowledge_reader] = Reader
            app.dependency_overrides[get_knowledge_research] = lambda: research
            path = f"/api/internal/v1/knowledge/research-contexts/{handle.id}"
            async with AsyncClient(
                transport=ASGITransport(app=app), base_url="http://testserver"
            ) as client:
                result = await client.post(
                    path + "/read",
                    json={
                        "targets": [{"kind": "location", "documentId": str(canonical.document_id),
                                     "location": {"kind": "page", "physicalPage": 1}}],
                        "correlation": CORRELATION.model_dump(by_alias=True),
                    },
                    headers={"Authorization": "Bearer agent-token-for-unit-tests"},
                )
                retired = await client.post(path + "/search", json={}, headers={
                    "Authorization": "Bearer agent-token-for-unit-tests",
                })
            assert retired.status_code == 404
            assert result.status_code == 409
            assert result.json()["error"]["details"] == {"code": "research_context_stale"}
            assert not (await research.open(scope, CORRELATION, principal=AGENT)).members
            assert not vectors.deletions
        finally:
            await engine.dispose()

    run(exercise())
