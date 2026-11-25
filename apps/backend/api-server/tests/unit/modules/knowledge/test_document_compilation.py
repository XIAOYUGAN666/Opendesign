import asyncio
import json
from uuid import uuid4

import pytest

from src.modules.knowledge.composition import EmbeddingBatch
from src.modules.knowledge.ingestion.compilation.contracts import (
    CompilationPlan,
    CompilationTemplate,
)
from src.modules.knowledge.ingestion.compilation.evidence import SourceScope, exact_match
from src.modules.knowledge.ingestion.stages.chunk import KnowledgeChunk
from src.modules.knowledge.ingestion.stages.compile import CompilationFailed, DocumentCompiler
from src.modules.knowledge.retrieval.contracts import PageLocation


def test_exact_anchor_uses_original_character_ranges_with_repeated_text():
    content = "前言。 设计   年份\n为2025年。设计   年份\n为2025年。"
    query = "设计 年份 为2025年"
    assert exact_match(content, query) is None
    start = content.rfind("设计")
    end = content.rfind("年") + 1
    assert exact_match(content, query, preferred_start=start) == (start, end)
    assert exact_match(content, "不存在") is None


class FixtureCompiler:
    def __init__(self, chunks):
        self.chunks = chunks
        self.fail_wiki = False

    async def embed_text(self, items, *, query, guard=None):
        assert not query
        return EmbeddingBatch({item.id: (1.0, float(i)) for i, item in enumerate(items)}, {})

    async def extract(self, model, instruction, passage, *, images, result_type=None):
        if "Summarize supplied" in instruction:
            return '["文档概要","2025 年规定胶合木"]'
        quote = "设计 年份 为2025年"
        one, two = self.chunks
        citations = [
            {"chunk_id": str(one.chunk_id), "quote": quote},
            {"chunk_id": str(two.chunk_id), "quote": quote},
        ]
        anchor = citations[1:]
        if "Extract the named" in instruction:
            assert json.loads(passage)["source_chunks"]
            records = [
                {"key": "doc", "title": "木结构手册", "category": "document", "anchors": anchor},
                {
                    "key": "material",
                    "title": "胶合木",
                    "category": "material",
                    "anchors": citations,
                },
            ]
        elif "Extract relationships" in instruction:
            assert json.loads(passage)["named_endpoints"][0]["key"] == "doc"
            records = [
                {
                    "key": "mentions",
                    "title": "提及",
                    "source": "doc",
                    "target": "material",
                    "anchors": anchor,
                }
            ]
        elif "Map the subject" in instruction:
            records = [
                {"key": "wood", "title": "木材", "anchors": citations},
                {"key": "wood/glulam", "title": "胶合木", "parent": "wood", "anchors": anchor},
            ]
        elif "Extract dated" in instruction:
            records = [
                {
                    "key": "issued",
                    "title": "发布",
                    "date_text": "2025年",
                    "iso_date": "2025",
                    "anchors": citations,
                },
                {
                    "key": "effect",
                    "title": "生效",
                    "date_text": "2026年2月",
                    "iso_date": "2026-02",
                    "anchors": anchor,
                },
            ]
        elif "Extract explicitly stated temporal" in instruction:
            records = [
                {
                    "key": "sequence",
                    "title": "生效顺序",
                    "source": "issued",
                    "target": "effect",
                    "anchors": anchor,
                }
            ]
        elif "Draft encyclopedic" in instruction:
            if self.fail_wiki:
                return "invalid JSON"
            records = [
                {
                    "key": "glulam/types",
                    "title": "材料分类",
                    "page": "胶合木",
                    "text": "**胶合木**",
                    "links": ["木结构"],
                    "anchors": citations,
                },
            ]
        else:
            assert "Extract independent factual" in instruction
            records = [
                {"key": "year", "title": "设计年份", "text": "设计年份为2025年", "anchors": anchor},
                {
                    "key": "date",
                    "title": "其他条款",
                    "text": "条款无依据",
                    "anchors": [
                        {"chunk_id": str(one.chunk_id), "quote": "句子不存在"},
                    ],
                },
            ]
        return json.dumps(records, ensure_ascii=False)


def test_document_compiler_outputs_every_selected_product_with_actual_source_anchors():
    def chunk(page, title, text):
        return KnowledgeChunk(
            chunk_id=uuid4(),
            block_ids=(uuid4(),),
            ordinal=page - 1,
            section_path=title,
            content=text,
            text_format="plain",
            token_count=42,
            source_locations=(PageLocation(kind="page", physical_page=page),),
        )

    async def exercise():
        chunks = (
            chunk(1, ("第一章",), "设计 年份 为2025年。胶合木。"),
            chunk(2, ("第一章", "生效日期"), "设计   年份\n为2025年。2026年2月生效。"),
        )
        provider = FixtureCompiler(chunks)
        compiler = DocumentCompiler(provider, provider)
        scope = SourceScope(uuid4(), uuid4(), uuid4(), uuid4())
        plan = CompilationPlan(
            templates=tuple(
                CompilationTemplate(kind=kind)
                for kind in ("page_index", "tree", "graph", "mindmap", "timeline", "wiki", "claims")
            )
        )
        products = {item.template.kind: item for item in await compiler.run(scope, chunks, plan)}
        outline = products["page_index"].records
        assert [section.title for section in outline] == ["第一章", "生效日期"]
        assert outline[1].parent_id == outline[0].id
        assert outline[1].sources[0].locations == chunks[1].source_locations
        tree = products["tree"].records
        assert len(tree) == 3
        assert all(child.parent_id == tree[0].id for child in tree[1:])
        *entities, relation = products["graph"].records
        assert relation.from_id == entities[0].id
        assert relation.to_id == entities[1].id
        assert relation.sources[0].chunk_id == chunks[1].chunk_id
        root, branch = products["mindmap"].records
        assert branch.parent_id == root.id
        issue, effective, order = products["timeline"].records
        assert issue.date_precision == "year"
        assert effective.date_precision == "month"
        assert order.from_id == issue.id and order.to_id == effective.id
        (wiki,) = products["wiki"].records
        assert wiki.slug == "胶合木"
        assert wiki.related_slugs == ("木结构",)
        claim, unsupported = products["claims"].records
        assert claim.verified and not unsupported.verified
        (evidence,) = claim.sources
        assert evidence.quote == "设计   年份\n为2025年"
        assert evidence.chunk_id == chunks[1].chunk_id
        assert evidence.source_revision_id == scope.source_revision_id
        assert evidence.canonical_revision_id == scope.canonical_revision_id
        assert chunks[1].content[evidence.start : evidence.end] == evidence.quote
        provider.fail_wiki = True
        with pytest.raises(CompilationFailed, match="wiki compilation failed"):
            await compiler.run(scope, chunks, plan)

    asyncio.run(exercise())
