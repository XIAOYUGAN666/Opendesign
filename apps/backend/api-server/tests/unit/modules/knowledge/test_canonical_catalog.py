from uuid import uuid4

from src.modules.knowledge import models


def test_catalog_has_only_source_canonical_generation_revision_owners():
    assert not hasattr(models, "KnowledgeDocumentVersion")
    assert not hasattr(models, "KnowledgeChunkVersion")
    assert "current_version_id" not in models.KnowledgeDocument.__table__.c
    assert {"source_revision_id", "candidate_canonical_id"} <= set(
        models.KnowledgeIngestionJob.__table__.c.keys()
    )
    assert {"expected_canonical_id", "candidate_canonical_id"} <= set(
        models.KnowledgeMutation.__table__.c.keys()
    )


def test_generation_mapping_enforces_one_document_and_source():
    table = models.GenerationCanonicalRevision.__table__
    unique = {
        tuple(column.name for column in constraint.columns)
        for constraint in table.constraints
        if constraint.__class__.__name__ == "UniqueConstraint"
    }
    assert ("generation_id", "source_revision_id") in unique
    assert ("generation_id", "document_id") in unique


def test_management_projection_reads_canonical_semantics_and_provenance():
    from src.modules.knowledge.management import body_view
    from src.modules.knowledge.representation.canonical import canonical_from_content
    from src.modules.knowledge.schemas import KnowledgeTextContent

    block = uuid4()
    body = canonical_from_content(
        block_id=block,
        content=KnowledgeTextContent(text="complete text"),
        prior=None,
        enabled=False,
        deleted=False,
        revision=3,
        mutation_id=uuid4(),
    )
    row = body_view(body, document_id=uuid4(), ordinal=4)
    assert row.chunk_id == block and row.revision == 3 and row.ordinal == 4
    assert row.content.text == "complete text" and not row.enabled
    assert row.origin == "manual"


def test_management_preserves_image_body_when_parser_has_no_visual_asset():
    from src.modules.knowledge.ingestion.stages.normalize import NormalizedBlock
    from src.modules.knowledge.management import body_view
    from src.modules.knowledge.representation.canonical import canonical_from_normalized
    from src.modules.knowledge.retrieval.contracts import UnknownLocation

    body = canonical_from_normalized(
        NormalizedBlock(
            block_id=uuid4(),
            source_format="content_list",
            source_pointer="/0",
            type="image",
            reading_order=0,
            text="observed caption",
            raw_block={},
            raw_block_sha256="a" * 64,
        ),
        location=UnknownLocation(kind="unknown"),
    )
    view = body_view(body, document_id=uuid4(), ordinal=0)
    assert view.content.asset_ids == () and view.content.recognized_text == "observed caption"
