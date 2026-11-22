import asyncio
from dataclasses import replace
from datetime import date
from uuid import uuid4, uuid5

from alembic import command
from pypdf import PdfWriter

from src.modules.knowledge.indexing.stage import IndexProjectionStage
from src.modules.knowledge.ingestion.compilation.contracts import (
    CompilationPlan, CompilationRecord, CompilationTemplate, DocumentProduct,
)
from src.modules.knowledge.ingestion.compilation.library import LibraryPublisher
from src.modules.knowledge.models import KnowledgeBase
from src.modules.knowledge.research import ResearchService
from src.modules.knowledge.retrieval.contracts import AllActiveGlobalScope
from src.modules.knowledge.schemas import VersionedLocalFileIngestionRequest, WikiPublishCommand
from tests.integration.knowledge.test_actual_ingestion import setup
from tests.integration.knowledge.test_canonical_catalog import config, run
from tests.integration.knowledge.test_profile_rebuild import Encoder, Index
from tests.integration.knowledge.test_research_context import AGENT, CORRELATION


class CompiledFixture:
    async def run(self, scope, chunks, plan):
        chunk = chunks[0]
        source = scope.anchor(chunk)
        entity = uuid5(scope.canonical_revision_id, "material")
        other = uuid5(scope.canonical_revision_id, "standard")
        topic = "规范资料" if "separate" not in chunk.content else "其他资料"
        data = {
            "page_index": (
                CompilationRecord(id=uuid4(), role="section", key="index", title=topic, ordinal=0,
                                  text="正文摘要", sources=(source,)),
            ),
            "graph": (
                CompilationRecord(id=entity, role="entity", key="material", title="胶合木", category="材料",
                                  ordinal=0, sources=(source,)),
                CompilationRecord(id=other, role="entity", key="standard", title="规范", category="文档",
                                  ordinal=1, sources=(source,)),
                CompilationRecord(id=uuid4(), role="relation", key="link", title="约束", ordinal=2,
                                  from_id=other, to_id=entity, sources=(source,)),
            ),
            "mindmap": (
                CompilationRecord(id=uuid4(), role="branch", key="material", title="材料", ordinal=0,
                                  sources=(source,)),
            ),
            "timeline": (
                CompilationRecord(id=uuid4(), role="event", key="edition", title="发布", ordinal=0,
                                  date_text="2025年", date_value=date(2025, 1, 1),
                                  date_precision="year", sources=(source,)),
            ),
            "wiki": (
                CompilationRecord(id=uuid4(), role="wiki_section", key="wiki", title="材料说明", ordinal=0,
                                  slug="胶合木", wiki_title="胶合木", text="正文整理", sources=(source,)),
            ),
        }
        return tuple(DocumentProduct(
            knowledge_base_id=scope.knowledge_base_id, document_id=scope.document_id,
            source_revision_id=scope.source_revision_id, canonical_revision_id=scope.canonical_revision_id,
            template=template, compiler_version=plan.compiler_version, records=data[template.kind],
        ) for template in plan.templates)


class GatedIndex(Index):
    def __init__(self):
        super().__init__()
        self.pause = False
        self.started = asyncio.Event()
        self.proceed = asyncio.Event()

    async def put(self, profile, points, *, guard=None):
        if self.pause and points[0].payload["scope"] == "library":
            self.started.set()
            await self.proceed.wait()
        return await super().put(profile, points, guard=guard)


def test_library_merges_actual_sources_and_tracks_wiki_edits_in_one_history(postgres_url, tmp_path):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        engine, factory, store, reader, *_, service, runner, pipeline = await setup(
            postgres_url, tmp_path, compiler=CompiledFixture()
        )
        index = GatedIndex()
        provider = Encoder()
        stage = IndexProjectionStage(factory, store, reader, index, provider)
        runner.coordinator.hybrid_index = stage
        runner.publication.verify_hybrid = True
        library = LibraryPublisher(factory, store, index, provider)
        service = replace(service, library=library)
        research = ResearchService(factory, store)
        base = uuid4()

        async def ingest(width, replaced=None):
            target = tmp_path / f"{width}.pdf"
            writer = PdfWriter()
            writer.add_blank_page(width=width, height=40)
            writer.write(target)
            (job,) = await service.accept_local_files(
                base, VersionedLocalFileIngestionRequest(
                    idempotency_key=uuid4(), files=({"ordinal": 0, "selected_path": str(target)},),
                    replace_document_id=replaced,
                )
            )
            await pipeline.run(job.id)
            return job.document_id

        async def snapshot():
            return await research.open_publication_snapshot(
                AllActiveGlobalScope(kind="all_active_global"), CORRELATION, principal=AGENT
            )

        try:
            async with factory.begin() as session:
                session.add(KnowledgeBase(id=base, name="library"))
            await service.set_compilation(base, CompilationPlan(templates=tuple(
                CompilationTemplate(kind=kind) for kind in ("page_index", "graph", "mindmap", "timeline", "wiki")
            )))
            one, two = await ingest(30), await ingest(31)
            first = await snapshot()
            assert len(first.members) == 2 and first.artifacts == ()
            await library.run_pending()
            published = await snapshot()
            assert {item.kind for item in published.artifacts} == {"navigation", "graph", "mindmap", "timeline", "wiki"}
            wiki = next(item.version_id for item in published.artifacts if item.kind == "wiki")
            old = await service.get_library_artifact(base, wiki)
            assert {source.document_id for source in old.content.sources} == {one, two}
            assert old.content.slug == "胶合木"
            edit = await service.publish_wiki(
                base, wiki, WikiPublishCommand(markdown="# 人工修订\n\n新增说明", note="更正标题"), uuid4(),
            )
            assert edit.version.previous_version_id == wiki
            assert edit.version.origin == "manual"
            assert edit.content.sections == old.content.sections
            assert "+# 人工修订" in (await service.compare_library_artifacts(base, wiki, edit.version.version_id)).lines
            assert (await service.browse_artifacts(base, None, edit.version.key, 0, 30)).items[0] == edit.version

            await ingest(33, one)
            withdrawing = await snapshot()
            assert not any(item.kind in {"wiki", "graph", "mindmap", "timeline"} for item in withdrawing.artifacts)
            (unaffected,) = withdrawing.artifacts
            assert unaffected.kind == "navigation"
            index.pause = True
            async with asyncio.TaskGroup() as tasks:
                tasks.create_task(library.run(base))
                await asyncio.wait_for(index.started.wait(), timeout=10)
                await ingest(34, one)
                index.proceed.set()
            index.pause = False
            assert not any(item.kind == "wiki" for item in (await snapshot()).artifacts)
            await library.run_pending()
            merged = await snapshot()
            assert unaffected in merged.artifacts
            wiki_version = next(item.version_id for item in merged.artifacts if item.kind == "wiki")
            auto = await service.get_library_artifact(base, wiki_version)
            assert auto.version.previous_version_id == edit.version.version_id
            latest_members = {item.canonical_revision_id for item in merged.members}
            assert {source.canonical_revision_id for source in auto.content.sources} == latest_members
            assert not any(point["scope"] == "library" and point["artifact_version_id"] == str(wiki) for point in index.points.values())
        finally:
            await engine.dispose()

    run(exercise())
