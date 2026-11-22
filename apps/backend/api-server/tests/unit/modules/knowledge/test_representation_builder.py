from __future__ import annotations

from io import BytesIO
from pathlib import PurePosixPath
from uuid import uuid4

import pytest
from PIL import Image
from pypdf import PdfReader, PdfWriter
from pypdf.annotations import Text
from pypdf.generic import DecodedStreamObject, NameObject, RectangleObject
from reportlab.pdfgen.canvas import Canvas

from src.modules.knowledge.artifacts.manifest import SourceInventory, SourceObject
from src.modules.knowledge.artifacts.store import (
    ArtifactIds,
    ArtifactStore,
    ArtifactStoreError,
    _filesystem_path,
)
from src.modules.knowledge.ingestion.chunking.registry import resolve_template
from src.modules.knowledge.ingestion.stages.chunk import KnowledgeChunk
from src.modules.knowledge.ingestion.stages.normalize import MinerUNormalizer, SegmentRepresentation
from src.modules.knowledge.models import CanonicalRevision, SourceRevision
from src.modules.knowledge.reading import KnowledgeReader
from src.modules.knowledge.representation.builder import RepresentationBuilder
from src.modules.knowledge.representation.canonical import (
    CanonicalReader,
    CanonicalWriter,
    canonical_from_content,
    canonical_from_normalized,
)
from src.modules.knowledge.representation.pages import PageRenderer, PageRenderingError
from src.modules.knowledge.research import ResearchMember
from src.modules.knowledge.retrieval.contracts import PageLocation, PageRegion, UnknownLocation
from src.modules.knowledge.retrieval.profile import RepresentationProfile
from src.modules.knowledge.schemas import KnowledgeTextContent


def pdf_bytes(*, pages=1, rotation=0, crop=False, labels=False):
    stream = BytesIO()
    canvas = Canvas(stream, pagesize=(200, 100), invariant=1)
    for _ in range(pages):
        canvas.setFillColorRGB(1, 0, 0)
        canvas.rect(30, 30, 30, 30, fill=1, stroke=0)
        canvas.setFillColorRGB(0, 0, 1)
        canvas.rect(110, 30, 30, 30, fill=1, stroke=0)
        canvas.showPage()
    canvas.save()
    writer = PdfWriter(clone_from=BytesIO(stream.getvalue()))
    for page in writer.pages:
        if crop:
            page.cropbox = RectangleObject((20, 10, 180, 90))
        page.rotate(rotation)
    if labels:
        writer.set_page_label(0, pages - 1, prefix="A-")
    output = BytesIO()
    writer.write(output)
    return output.getvalue()


def setup_source(tmp_path, data=None, suffix="pdf", mime="application/pdf"):
    store = ArtifactStore(tmp_path / "knowledge", max_source_bytes=2_000_000)
    ids = ArtifactIds(uuid4(), uuid4(), uuid4())
    record = store.write_immutable(
        ids, PurePosixPath(f"source/original.{suffix}"), BytesIO(data or pdf_bytes())
    )
    source = SourceRevision(
        id=uuid4(),
        knowledge_base_id=ids.knowledge_base_id,
        document_id=ids.document_id,
        sha256=record.sha256,
        size_bytes=record.size_bytes,
        artifact_ref=str(record.relative_path),
        source_mime_type=mime,
        source_kind="local_file",
    )
    return store, ids, source, store.reference(ids, record)


def materialize(
    store,
    ids,
    source,
    reference,
    raw,
    *,
    disabled=(),
    unknown=False,
    table_merges=None,
    locations=None,
    chunking=None,
):
    normalized = (
        MinerUNormalizer(ids.version_id, {})
        .normalize(
            (
                SegmentRepresentation(
                    segment_id="one",
                    source_format="content_list_v2",
                    source_file="content_list_v2.json",
                    blocks=raw,
                    page_map={i: i for i in range(10)},
                    core_original_pages=frozenset(range(10)),
                    table_merge_owner_ordinals=table_merges or {},
                ),
            )
        )
        .blocks
    )
    bodies = tuple(
        canonical_from_normalized(
            block,
            location=locations[i]
            if locations
            else UnknownLocation(kind="unknown")
            if unknown
            else PageLocation(
                kind="page",
                physical_page=(block.page_index or 0) + 1,
                region=PageRegion(bbox=block.bbox, coordinate_space="normalized_1000")
                if block.bbox
                else None,
            ),
        ).model_copy(update={"enabled": i not in disabled})
        for i, block in enumerate(normalized)
    )
    inventory = SourceInventory(
        objects=()
        if unknown
        else tuple(
            SourceObject(
                object_key=f"page/{i + 1}", location=PageLocation(kind="page", physical_page=i + 1)
            )
            for i in range(len(PdfReader(BytesIO(read(store, reference))).pages))
        ),
        status="unknown" if unknown else "verified",
        gaps=("native_location_unknown",) if unknown else (),
    )
    manifest = CanonicalWriter(None, store).materialize(
        operation_id=uuid4(),
        canonical_revision_id=ids.version_id,
        source_revision_id=source.id,
        source_reference=reference,
        parser_version="mineru-cloud-v1",
        normalizer_version="normalized-v1",
        chunking=chunking,
        inventory=inventory,
        blocks=bodies,
        assets=(),
    )

    class Reader(CanonicalReader):
        # Only the SQL boundary is replaced. Real immutable closure is always verified.
        async def load_manifest(self, canonical):
            assert canonical.id == manifest.canonical_revision_id
            self.verify_materialized(manifest)
            return manifest

        async def load_source(self, canonical):
            assert canonical.source_revision_id == source.id
            return source

    canonical = CanonicalRevision(id=ids.version_id, source_revision_id=source.id)
    return RepresentationBuilder(Reader(None, store), store), canonical, manifest, bodies


def read(store, reference):
    from src.modules.knowledge.representation.canonical import _reference

    if hasattr(reference, "knowledge_base_id"):
        reference = _reference(reference)
    with store.open_verified(reference) as stream:
        return stream.read()


def profile(**updates):
    return RepresentationProfile(
        version="v1", chunking_version="c1", chunk_budget=128, chunk_overlap=16, **updates
    )


async def test_frozen_one_template_persists_a_chunk_with_both_original_page_locations(tmp_path):
    store, ids, source, ref = setup_source(tmp_path, data=pdf_bytes(pages=2))
    configuration = resolve_template("manual.pdf", "one").freeze()
    builder, canonical, manifest, bodies = materialize(
        store,
        ids,
        source,
        ref,
        [
            {"type": "text", "text": "First page.", "page_idx": 0},
            {"type": "text", "text": "Second page.", "page_idx": 1},
        ],
        chunking=configuration,
    )
    assert manifest.chunking == configuration
    result = await builder.build(canonical, profile())
    assert result.chunk_content is not None
    (record,) = read(store, result.chunk_content).splitlines()
    chunk = KnowledgeChunk.model_validate_json(record)
    assert chunk.content == "First page.\n\nSecond page."
    assert chunk.block_ids == tuple(body.block.block_id for body in bodies)
    assert tuple(item.physical_page for item in chunk.source_locations if item.kind == "page") == (
        1,
        2,
    )


async def test_long_section_navigation_and_text_use_profile_envelope(tmp_path):
    from src.modules.knowledge.retrieval.profile import text_payload_nfd_bytes

    store, ids, source, ref = setup_source(tmp_path)
    heading = "木" * 1100
    builder, canonical, _, _ = materialize(
        store,
        ids,
        source,
        ref,
        [
            {"type": "title", "text": heading, "text_level": 1, "page_idx": 0},
            {"type": "text", "text": "木" * 300, "page_idx": 0},
        ],
    )
    selected = profile(text_payload_byte_budget=100).model_copy(update={"chunk_overlap": 0})
    result = await builder.build(canonical, selected)
    text_units = [u for u in result.units if u.searchable_text is not None]
    assert text_units
    assert all(text_payload_nfd_bytes(u.searchable_text) <= 100 for u in text_units)
    navigation = [u for u in result.units if u.entity_kind == "section"]
    assert "".join(u.searchable_text for u in navigation) == heading
    assert len({u.entity_id for u in navigation}) == 1
    assert len({u.representation_id for u in navigation}) == len(navigation)
    assert any("exact_field_unavailable" in gap for gap in result.coverage_gaps)
    assert result == await builder.build(canonical, selected)


async def test_ingest_edit_rebuild_same_representation(tmp_path):
    store, ids, source, ref = setup_source(tmp_path)
    builder, canonical, manifest, bodies = materialize(
        store,
        ids,
        source,
        ref,
        [{"type": "text", "text": "Original complete content", "page_idx": 0}],
    )
    first = await builder.build(canonical, profile())
    assert first == await builder.build(canonical, profile())
    text = [unit for unit in first.units if unit.representation_kind == "text"]
    assert len(text) == 1 and text[0].searchable_text == "Original complete content"
    assert read(store, text[0].content_reference).decode() == text[0].searchable_text
    changed = await builder.build(canonical, profile(text_preprocessing_version="utf8-v2"))
    assert {u.representation_id for u in first.units}.isdisjoint(
        u.representation_id for u in changed.units
    )
    assert (
        text[0].input_sha256
        != next(u for u in changed.units if u.representation_kind == "text").input_sha256
    )
    edited_ids = ArtifactIds(ids.knowledge_base_id, ids.document_id, uuid4())
    edited = canonical_from_content(
        block_id=bodies[0].block.block_id,
        content=KnowledgeTextContent(text="Edited complete content"),
        prior=bodies[0],
        enabled=True,
        deleted=False,
        revision=2,
        mutation_id=uuid4(),
        prior_canonical_revision_id=canonical.id,
    )
    revised = CanonicalWriter(None, store).materialize(
        operation_id=uuid4(),
        canonical_revision_id=edited_ids.version_id,
        source_revision_id=source.id,
        source_reference=ref,
        parser_version=manifest.parser_version,
        normalizer_version=manifest.normalizer_version,
        inventory=manifest.inventory,
        blocks=(edited,),
        assets=(),
        parent_canonical_revision_id=canonical.id,
        current_mutation_id=edited.mutation_id,
    )

    class EditReader(CanonicalReader):
        async def load_manifest(self, canonical):
            return revised

        async def load_source(self, canonical):
            return source

    edit_builder = RepresentationBuilder(EditReader(None, store), store)
    edited_canonical = CanonicalRevision(id=edited_ids.version_id, source_revision_id=source.id)
    current = await edit_builder.build(edited_canonical, profile())
    assert current == await edit_builder.build(edited_canonical, profile())
    assert (
        next(u for u in current.units if u.representation_kind == "text").searchable_text
        == "Edited complete content"
    )
    assert {u.representation_id for u in first.units}.isdisjoint(
        u.representation_id for u in current.units
    )
    assert edited.block.raw_block == bodies[0].block.raw_block


def test_rotated_bbox_and_printed_page_mapping(tmp_path):
    store, ids, source, ref = setup_source(tmp_path, pdf_bytes(rotation=90, crop=True, labels=True))
    asset = PageRenderer(store).render_page(source, ref, ids=ids, page=1, masks=())
    assert asset.location.physical_page == 1 and asset.location.printed_label == "A-"
    assert asset.transform.crop_box_points == (20.0, 10.0, 180.0, 90.0)
    assert asset.transform.rotation_degrees == 90
    image = Image.open(BytesIO(read(store, asset.reference)))
    assert image.size == asset.transform.pixel_size == (120, 240)
    a, b, c, d, e, f = asset.transform.page_points_to_pixels
    # PDF red rectangle center (45,45), independently computed: (52.5,37.5).
    assert (a * 45 + c * 45 + e, b * 45 + d * 45 + f) == pytest.approx((52.5, 37.5), abs=0.01)
    assert image.getpixel((52, 37))[:3] == (255, 0, 0)


def test_prepared_pdf_reads_source_once_and_preserves_page_assets(tmp_path, monkeypatch):
    store, ids, source, ref = setup_source(tmp_path, pdf_bytes(pages=3, labels=True))
    renderer = PageRenderer(store)
    expected = [renderer.render_page(source, ref, ids=ids, page=p, masks=()) for p in (1, 2, 3)]
    reads = []
    open_verified = store.open_verified

    def observe(reference):
        reads.append(reference)
        return open_verified(reference)

    monkeypatch.setattr(store, "open_verified", observe)
    prepared = renderer.prepare_pdf(source, ref, ids=ids)
    actual = [renderer.render_prepared_page(prepared, page=p, masks=()) for p in prepared.pages]
    assert actual == expected
    assert reads == [ref]


async def test_formula_keeps_symbols_units_conditions(tmp_path):
    store, ids, source, ref = setup_source(tmp_path)
    builder, canonical, _, _ = materialize(
        store,
        ids,
        source,
        ref,
        [
            {
                "type": "equation",
                "text": r"\sigma = N/A ≤ f_d [N/mm²]",
                "page_idx": 0,
                "caption": ["For θ ≤ 30°"],
                "footnote": ["k_mod = 0.8; moisture < 12%"],
            }
        ],
    )
    result = await builder.build(canonical, profile())
    text = "\n".join(
        u.searchable_text or "" for u in result.units if u.representation_kind == "text"
    )
    assert r"\sigma = N/A ≤ f_d [N/mm²]" in text
    assert "For θ ≤ 30°" in text and "k_mod = 0.8; moisture < 12%" in text


async def test_oversized_table_has_bounded_search_pieces_and_complete_canonical_text(tmp_path):
    from src.modules.knowledge.retrieval.profile import (
        production_representation_profile,
        text_payload_nfd_bytes,
    )

    store, ids, source, ref = setup_source(tmp_path)
    table = (
        "| Grade | Conditions |\n| --- | --- |\n| GL24 | "
        + ("层板抗弯强度与含水率。" * 400)
        + "保留最后一列 |"
    )
    builder, canonical, _, bodies = materialize(
        store,
        ids,
        source,
        ref,
        [{"type": "table", "table_body": table, "page_idx": 0}],
    )
    active_profile = production_representation_profile()
    manifest = await builder.build(canonical, active_profile)
    texts = [unit for unit in manifest.units if unit.representation_kind == "text"]
    assert len(texts) > 1
    assert all(
        unit.searchable_text
        and text_payload_nfd_bytes(unit.searchable_text) <= active_profile.text_payload_byte_budget
        and unit.canonical_block_ids == (bodies[0].block.block_id,)
        and unit.location.physical_page == 1
        for unit in texts
    )
    assert any("保留最后一列" in unit.searchable_text for unit in texts)
    assert bodies[0].block.text == table


async def test_continued_table_keeps_headers(tmp_path):
    store, ids, source, ref = setup_source(tmp_path)
    table = "| Grade | f [MPa] |\n| --- | --- |\n" + "\n".join(
        f"| GL{i} | {i}.5 |" for i in range(50)
    )
    builder, canonical, _, _ = materialize(
        store,
        ids,
        source,
        ref,
        [
            {
                "type": "table",
                "table_body": table,
                "table_caption": ["Strength table"],
                "table_footnote": ["Service class 2; γ_M = 1.25"],
                "page_idx": 0,
            }
        ],
    )
    result = await builder.build(canonical, profile())
    texts = [u.searchable_text for u in result.units if u.representation_kind == "text"]
    assert len(texts) > 1
    assert all("| Grade | f [MPa] |" in t and "Strength table" in t for t in texts)
    assert all("Service class 2; γ_M = 1.25" in t for t in texts)
    assert any("| GL49 | 49.5 |" in t for t in texts)


async def test_disabled_region_not_in_page_image(tmp_path):
    store, ids, source, ref = setup_source(tmp_path)
    builder, canonical, _, bodies = materialize(
        store,
        ids,
        source,
        ref,
        [
            {"type": "text", "text": "SECRET", "page_idx": 0, "bbox": [150, 400, 300, 700]},
            {"type": "text", "text": "public", "page_idx": 0, "bbox": [550, 400, 700, 700]},
        ],
        disabled=(0,),
    )
    result = await builder.build(canonical, profile())
    page = next(u for u in result.units if u.representation_kind == "page_visual")
    image = Image.open(BytesIO(read(store, page.content_reference)))
    assert image.getpixel((67, 82))[:3] == (255, 255, 255)
    assert image.getpixel((187, 82))[:3] == (0, 0, 255)
    assert all(bodies[0].block.block_id not in u.canonical_block_ids for u in result.units)
    assert all("SECRET" not in (u.searchable_text or "") for u in result.units)


async def test_source_page_missing_from_parser_is_gap(tmp_path):
    store, ids, source, ref = setup_source(tmp_path, pdf_bytes(pages=2))
    builder, canonical, _, _ = materialize(
        store, ids, source, ref, [{"type": "text", "text": "first", "page_idx": 0}]
    )
    result = await builder.build(canonical, profile())
    assert result.coverage == "partial" and "source_page_missing:2" in result.coverage_gaps
    assert len([u for u in result.units if u.representation_kind == "page_visual"]) == 2


async def test_verified_blank_pdf_pages_need_no_parser_blocks(tmp_path):
    writer = PdfWriter(clone_from=BytesIO(pdf_bytes()))
    writer.add_blank_page(width=200, height=100)
    empty_content_page = writer.add_blank_page(width=200, height=100)
    empty_content_page.replace_contents(DecodedStreamObject())
    assert NameObject("/Contents") in empty_content_page
    stream = BytesIO()
    writer.write(stream)

    store, ids, source, ref = setup_source(tmp_path, stream.getvalue())
    builder, canonical, _, _ = materialize(
        store, ids, source, ref, [{"type": "text", "text": "first", "page_idx": 0}]
    )

    result = await builder.build(canonical, profile())

    assert result.coverage == "complete"
    assert result.coverage_gaps == ()
    assert {
        u.location.physical_page
        for u in result.units
        if u.representation_kind == "page_visual" and u.location.kind == "page"
    } == {1, 2, 3}


async def test_unparsed_pdf_page_with_annotation_retains_gap(tmp_path):
    writer = PdfWriter(clone_from=BytesIO(pdf_bytes()))
    writer.add_blank_page(width=200, height=100)
    writer.add_annotation(1, Text(rect=(0, 0, 20, 20), text="Review note"))
    stream = BytesIO()
    writer.write(stream)
    store, ids, source, ref = setup_source(tmp_path, stream.getvalue())
    builder, canonical, _, _ = materialize(
        store, ids, source, ref, [{"type": "text", "text": "first", "page_idx": 0}]
    )

    result = await builder.build(canonical, profile())

    assert result.coverage == "partial"
    assert result.coverage_gaps == ("source_page_missing:2",)


async def test_build_resumes_only_exact_legacy_blank_gap_artifact(tmp_path, monkeypatch):
    writer = PdfWriter(clone_from=BytesIO(pdf_bytes()))
    writer.add_blank_page(width=200, height=100)
    stream = BytesIO()
    writer.write(stream)
    store, ids, source, ref = setup_source(tmp_path, stream.getvalue())
    builder, canonical, _, _ = materialize(
        store, ids, source, ref, [{"type": "text", "text": "first", "page_idx": 0}]
    )
    with monkeypatch.context() as legacy:
        legacy.setattr(
            "src.modules.knowledge.representation.builder.unverified_pdf_page_gaps",
            lambda _source, pages: pages,
        )
        original = await builder.build(canonical, profile())
    assert original.coverage_gaps == ("source_page_missing:2",)

    resumed = await builder.build(canonical, profile())

    assert resumed.to_bytes() == original.to_bytes()
    path = _filesystem_path(
        store.version_root(ids) / "representations" / profile().sha256 / "manifest.json"
    )
    path.chmod(0o666)
    path.write_bytes(original.to_bytes()[:-1] + b" ")
    with pytest.raises(ArtifactStoreError):
        await builder.build(canonical, profile())


async def test_unknown_disabled_region_disables_all_page_visuals(tmp_path):
    store, ids, source, ref = setup_source(tmp_path)
    builder, canonical, _, _ = materialize(
        store, ids, source, ref, [{"type": "text", "text": "secret", "page_idx": 0}], disabled=(0,)
    )
    result = await builder.build(canonical, profile())
    assert not any(u.representation_kind.endswith("visual") for u in result.units)
    assert "page_mask_unavailable:1" in result.coverage_gaps


async def test_disabled_invalid_page_mapping_cannot_leave_unmasked_source(tmp_path):
    store, ids, source, ref = setup_source(tmp_path)
    builder, canonical, _, _ = materialize(
        store,
        ids,
        source,
        ref,
        [{"type": "text", "text": "SECRET", "page_idx": 0, "bbox": [150, 400, 300, 700]}],
        disabled=(0,),
        locations=(
            PageLocation(
                kind="page",
                physical_page=2,
                region=PageRegion(bbox=(150, 400, 300, 700), coordinate_space="normalized_1000"),
            ),
        ),
    )
    result = await builder.build(canonical, profile())
    assert not any(u.representation_kind.endswith("visual") for u in result.units)
    assert "page_mask_unavailable:1" in result.coverage_gaps


async def test_disabled_table_owner_removes_and_masks_continuation(tmp_path):
    store, ids, source, ref = setup_source(tmp_path, pdf_bytes(pages=2))
    builder, canonical, _, bodies = materialize(
        store,
        ids,
        source,
        ref,
        [
            {
                "type": "table",
                "table_body": "| SECRET |\n| --- |\n| 42 |",
                "page_idx": 0,
                "bbox": [150, 400, 300, 700],
            },
            {"type": "table", "page_idx": 1, "bbox": [150, 400, 300, 700]},
        ],
        disabled=(0,),
        table_merges={1: 0},
    )
    assert bodies[1].block.parent_block_id == bodies[0].block.block_id
    result = await builder.build(canonical, profile())
    assert not any(u.representation_kind == "text" for u in result.units)
    assert all(not u.canonical_block_ids for u in result.units)
    for unit in result.units:
        if unit.representation_kind == "page_visual":
            assert Image.open(BytesIO(read(store, unit.content_reference))).getpixel((67, 82))[
                :3
            ] == (255, 255, 255)


async def test_continued_table_representation_retains_both_page_owners(tmp_path):
    store, ids, source, ref = setup_source(tmp_path, pdf_bytes(pages=2))
    builder, canonical, _, bodies = materialize(
        store,
        ids,
        source,
        ref,
        [
            {
                "type": "table",
                "table_body": "| Grade | f [MPa] |\n| --- | --- |\n| GL24 | 24 |",
                "page_idx": 0,
                "bbox": [150, 400, 300, 700],
            },
            {"type": "table", "page_idx": 1, "bbox": [150, 400, 300, 700]},
        ],
        table_merges={1: 0},
    )
    result = await builder.build(canonical, profile())
    text = next(u for u in result.units if u.representation_kind == "text")
    assert text.canonical_block_ids == tuple(b.block.block_id for b in bodies)
    assert text.exact_fields["physical_page"] == ("1", "2")
    assert "| Grade | f [MPa] |" in text.searchable_text and "| GL24 | 24 |" in text.searchable_text
    assert result.coverage == "complete"


async def test_markdown_derived_sections_have_materialized_parents(tmp_path):
    store, ids, source, ref = setup_source(tmp_path)
    builder, canonical, _, _ = materialize(
        store,
        ids,
        source,
        ref,
        [
            {
                "type": "text",
                "markdown": "# Loads\n\n## Wind\n\nDesign pressure 2 kPa",
                "page_idx": 0,
            }
        ],
    )
    result = await builder.build(canonical, profile())
    entities = {u.entity_id for u in result.units}
    assert all(
        u.parent_entity_id in entities for u in result.units if u.parent_entity_id is not None
    )
    assert any(
        u.entity_kind == "section" and u.searchable_text == "Loads > Wind" for u in result.units
    )


@pytest.mark.parametrize("data", [b"not a pdf", b"%PDF-1.7 broken"])
def test_renderer_rejects_corrupt_pdf(tmp_path, data):
    store, ids, source, ref = setup_source(tmp_path, data)
    with pytest.raises(PageRenderingError):
        PageRenderer(store).render_page(source, ref, ids=ids, page=1, masks=())


def test_renderer_rejects_password_and_pixel_budget(tmp_path):
    writer = PdfWriter(clone_from=BytesIO(pdf_bytes()))
    writer.encrypt("secret")
    stream = BytesIO()
    writer.write(stream)
    store, ids, source, ref = setup_source(tmp_path, stream.getvalue())
    with pytest.raises(PageRenderingError):
        PageRenderer(store).render_page(source, ref, ids=ids, page=1, masks=())
    writer = PdfWriter()
    writer.add_blank_page(width=100000, height=100000)
    stream = BytesIO()
    writer.write(stream)
    store, ids, source, ref = setup_source(tmp_path / "large", stream.getvalue())
    with pytest.raises(PageRenderingError):
        PageRenderer(store).render_page(source, ref, ids=ids, page=1, masks=())


async def test_unknown_html_native_location_no_external_fetch_or_execution(tmp_path, monkeypatch):
    import socket

    monkeypatch.setattr(
        socket, "create_connection", lambda *a, **k: pytest.fail("network must not be used")
    )
    html = b'<script>fetch("https://external.invalid")</script><img src="https://external.invalid/a.png">'
    store, ids, source, ref = setup_source(tmp_path, html, "html", "text/html")
    builder, canonical, _, _ = materialize(
        store,
        ids,
        source,
        ref,
        [{"type": "code", "text": "=1+1; macro()", "page_idx": 0}],
        unknown=True,
    )
    result = await builder.build(canonical, profile())
    assert result.coverage == "partial" and "page_render_unavailable" in result.coverage_gaps
    assert all(u.location.kind == "unknown" for u in result.units)
    assert (
        next(u for u in result.units if u.representation_kind == "text").searchable_text
        == "=1+1; macro()"
    )


async def test_region_image_and_hierarchy_use_observed_locations(tmp_path):
    store, ids, source, ref = setup_source(tmp_path)
    builder, canonical, _, _ = materialize(
        store,
        ids,
        source,
        ref,
        [
            {"type": "title", "text": "Design", "text_level": 1, "page_idx": 0},
            {
                "type": "table",
                "table_body": "| Value |\n| --- |\n| 7 |",
                "bbox": [150, 400, 300, 700],
                "page_idx": 0,
            },
        ],
    )
    result = await builder.build(canonical, profile())
    region = next(u for u in result.units if u.representation_kind == "region_visual")
    image = Image.open(BytesIO(read(store, region.content_reference)))
    assert image.size == (45, 45) and image.getpixel((20, 20))[:3] == (255, 0, 0)
    sections = [u for u in result.units if u.entity_kind == "section"]
    assert sections and sections[0].searchable_text == "Design"
    assert all(
        u.parent_entity_id in {x.entity_id for x in result.units}
        for u in result.units
        if u.parent_entity_id
    )


async def test_captionless_figure_read_includes_same_page_visual_context(tmp_path):
    store, ids, source, reference = setup_source(tmp_path, pdf_bytes(pages=2))
    builder, canonical, _, (figure,) = materialize(
        store,
        ids,
        source,
        reference,
        [{"type": "image", "text": "Figure", "bbox": [150, 400, 300, 700], "page_idx": 0}],
    )
    manifest = await builder.build(canonical, profile())
    member = ResearchMember(
        knowledge_base_id=ids.knowledge_base_id,
        document_id=ids.document_id,
        source_revision_id=source.id,
        canonical_revision_id=canonical.id,
        document_revision=1,
    )
    chunk = KnowledgeChunk(
        chunk_id=uuid4(),
        block_ids=(figure.block.block_id,),
        ordinal=0,
        content="Figure",
        text_format="plain",
        token_count=1,
        source_locations=(figure.location,),
    )
    body_map = {figure.block.block_id: figure}
    normal = KnowledgeReader._chunk_view(member, chunk, body_map, manifest)
    assert normal is not None and not normal.visuals
    visual = KnowledgeReader._chunk_view(member, chunk, body_map, manifest, visuals=True)
    assert visual is not None and visual.source_locations == (figure.location,)
    region, page = visual.visuals
    assert region.location == figure.location
    assert page.location == PageLocation(kind="page", physical_page=1)
    assert page.representation_id != region.representation_id


@pytest.mark.parametrize(
    "rotation,expected_size,red_center",
    [
        (0, (240, 120), (37, 67)),
        (90, (120, 240), (52, 37)),
        (180, (240, 120), (202, 52)),
        (270, (120, 240), (67, 202)),
    ],
)
def test_all_crop_rotations_and_masks_use_pdf_affine(tmp_path, rotation, expected_size, red_center):
    store, ids, source, ref = setup_source(tmp_path, pdf_bytes(rotation=rotation, crop=True))
    renderer = PageRenderer(store)
    original = renderer.render_page(source, ref, ids=ids, page=1, masks=())
    assert original.location.printed_label is None
    image = Image.open(BytesIO(read(store, original.reference)))
    assert image.size == expected_size and image.getpixel(red_center)[:3] == (255, 0, 0)
    masked = renderer.render_page(
        source,
        ref,
        ids=ids,
        page=1,
        masks=(PageRegion(bbox=(30, 30, 60, 60), coordinate_space="page_points"),),
    )
    assert masked.reference.sha256 != original.reference.sha256
    assert Image.open(BytesIO(read(store, masked.reference))).getpixel(red_center)[:3] == (
        255,
        255,
        255,
    )


def test_invalid_point_mask_is_fail_closed(tmp_path):
    store, ids, source, ref = setup_source(tmp_path)
    with pytest.raises(PageRenderingError, match="region_mapping_unavailable"):
        PageRenderer(store).render_page(
            source,
            ref,
            ids=ids,
            page=1,
            masks=(PageRegion(bbox=(-10, -10, 50, 50), coordinate_space="page_points"),),
        )


def test_normalized_rotated_frame_maps_to_same_redacted_pixels(tmp_path):
    store, ids, source, ref = setup_source(tmp_path, pdf_bytes(rotation=90, crop=True))
    renderer = PageRenderer(store)
    points = renderer.render_page(
        source,
        ref,
        ids=ids,
        page=1,
        masks=(PageRegion(bbox=(30, 30, 60, 60), coordinate_space="page_points"),),
    )
    normalized = renderer.render_page(
        source,
        ref,
        ids=ids,
        page=1,
        masks=(
            PageRegion(
                bbox=(0.25, 0.0625, 0.625, 0.25),
                coordinate_space="normalized_1",
                rotation_degrees=90,
            ),
        ),
    )
    assert read(store, points.reference) == read(store, normalized.reference)


def test_renderer_rejects_source_byte_budget_before_loading_pdf(tmp_path):
    store, ids, source, ref = setup_source(tmp_path)
    bounded = ArtifactStore(store.root, max_source_bytes=1)
    with pytest.raises(PageRenderingError, match="source_render_budget"):
        PageRenderer(bounded).render_page(source, ref, ids=ids, page=1, masks=())


async def test_reuse_rejects_tampered_complete_text(tmp_path):
    store, ids, source, ref = setup_source(tmp_path)
    builder, canonical, _, _ = materialize(
        store, ids, source, ref, [{"type": "text", "text": "complete", "page_idx": 0}]
    )
    result = await builder.build(canonical, profile())
    unit = next(u for u in result.units if u.representation_kind == "text")
    path = _filesystem_path(store.version_root(ids) / unit.content_reference.relative_path)
    path.chmod(0o666)
    path.write_bytes(b"tampered")
    with pytest.raises((ValueError, RuntimeError)):
        await builder.build(canonical, profile())
