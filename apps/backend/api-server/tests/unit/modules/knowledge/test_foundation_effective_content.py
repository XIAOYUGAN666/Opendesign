from __future__ import annotations

from io import BytesIO
from pathlib import PurePosixPath
from uuid import uuid4

import pytest
from PIL import Image

from src.modules.knowledge.management import body_view
from src.modules.knowledge.models import CanonicalRevision
from src.modules.knowledge.representation.builder import RepresentationBuilder
from src.modules.knowledge.representation.canonical import (
    CanonicalReader,
    CanonicalWriter,
    canonical_from_content,
)
from src.modules.knowledge.schemas import (
    KnowledgeFormulaContent,
    KnowledgeImageContent,
    KnowledgeTableContent,
)
from tests.unit.modules.knowledge.test_representation_builder import (
    materialize,
    pdf_bytes,
    profile,
    read,
    setup_source,
)


def revision(store, source, parent, bodies, *, assets=()):
    from src.modules.knowledge.representation.canonical import _reference

    manifest = CanonicalWriter(None, store).materialize(
        operation_id=uuid4(),
        canonical_revision_id=uuid4(),
        source_revision_id=source.id,
        source_reference=_reference(parent.source),
        parser_version=parent.parser_version,
        normalizer_version=parent.normalizer_version,
        inventory=parent.inventory,
        blocks=tuple(bodies),
        assets=tuple(
            _reference(a)
            for a in parent.artifacts
            if a.relative_path.startswith(("mineru/", "derived/"))
        )
        + tuple(assets),
        parent_canonical_revision_id=parent.canonical_revision_id,
        current_mutation_id=uuid4(),
    )

    class Reader(CanonicalReader):
        async def load_manifest(self, canonical):
            self.verify_materialized(manifest)
            return manifest

        async def load_source(self, canonical):
            return source

    reader = Reader(None, store)
    canonical = CanonicalRevision(id=manifest.canonical_revision_id, source_revision_id=source.id)
    return (
        RepresentationBuilder(reader, store),
        canonical,
        manifest,
        reader.verify_materialized(manifest),
    )


def edit(body, parent, content, **changes):
    return canonical_from_content(
        block_id=body.block.block_id,
        content=content,
        prior=body,
        enabled=changes.pop("enabled", body.enabled),
        deleted=changes.pop("deleted", body.deleted),
        revision=body.revision + 1,
        mutation_id=uuid4(),
        prior_canonical_revision_id=parent.canonical_revision_id,
        **changes,
    )


async def test_disabled_provider_aggregate_continuation_not_current_read_or_search(tmp_path):
    store, ids, source, ref = setup_source(tmp_path, pdf_bytes(pages=2))
    aggregate = "| Item |\n| --- |\n| SAME |\n| SECRET |\n| SAME |"
    builder, canonical, parent, bodies = materialize(
        store,
        ids,
        source,
        ref,
        [
            {"type": "table", "table_body": aggregate, "page_idx": 0, "bbox": [150, 400, 300, 700]},
            {"type": "table", "page_idx": 1, "bbox": [150, 400, 300, 700]},
        ],
        table_merges={1: 0},
    )
    assert "SECRET" in next(
        u.searchable_text
        for u in (await builder.build(canonical, profile())).units
        if u.representation_kind == "text"
    )
    disabled = edit(bodies[1], parent, KnowledgeTableContent(), enabled=False)
    current, canonical, manifest, read_bodies = revision(
        store, source, parent, (bodies[0], disabled)
    )
    assert body_view(read_bodies[0], document_id=source.document_id, ordinal=0).content.html is None
    assert "SECRET" not in (read_bodies[0].block.text or "")
    assert read_bodies[0].block.raw_block == bodies[0].block.raw_block
    result = await current.build(canonical, profile())
    assert not any("SECRET" in (u.searchable_text or "") for u in result.units)
    assert result.coverage == "partial" and any(
        g.startswith("fragment_ownership_unavailable:") for g in result.coverage_gaps
    )
    page = next(
        u
        for u in result.units
        if u.representation_kind == "page_visual" and u.location.physical_page == 2
    )
    assert Image.open(BytesIO(read(store, page.content_reference))).getpixel((67, 82))[:3] == (
        255,
        255,
        255,
    )
    enabled = edit(read_bodies[1], manifest, KnowledgeTableContent(), enabled=True)
    again, canonical, _, again_bodies = revision(store, source, manifest, (read_bodies[0], enabled))
    assert again_bodies[0].block.text == aggregate
    assert "SECRET" in next(
        u.searchable_text
        for u in (await again.build(canonical, profile())).units
        if u.representation_kind == "text"
    )


@pytest.mark.parametrize("kind", ["table", "text"])
async def test_independent_fragment_ownership_preserves_repeated_rows_and_edit(tmp_path, kind):
    store, ids, source, ref = setup_source(tmp_path, pdf_bytes(pages=3))
    from src.modules.knowledge.ingestion.stages.normalize import (
        MinerUNormalizer,
        SegmentRepresentation,
    )
    from src.modules.knowledge.representation.canonical import canonical_from_normalized
    from src.modules.knowledge.retrieval.contracts import PageLocation, PageRegion

    texts = (
        ["| H |\n| --- |\n| SAME |", "| H |\n| --- |\n| SECRET |", "| H |\n| --- |\n| SAME |"]
        if kind == "table"
        else ["SAME", "SECRET", "SAME"]
    )
    block_input = [
        {
            "type": kind,
            "table_body" if kind == "table" else "text": text,
            "page_idx": i,
            "bbox": [150, 400, 300, 700],
        }
        for i, text in enumerate(texts)
    ]
    seg = SegmentRepresentation(
        segment_id="x",
        source_file="content_list_v2.json",
        source_format="content_list_v2",
        blocks=block_input,
        page_map={0: 0, 1: 1, 2: 2},
        core_original_pages=frozenset({0, 1, 2}),
        table_merge_owner_ordinals={1: 0, 2: 0} if kind == "table" else {},
        text_merge_owner_ordinals={1: 0, 2: 0} if kind == "text" else {},
    )
    normalized = MinerUNormalizer(ids.version_id, {}).normalize((seg,)).blocks
    bodies = tuple(
        canonical_from_normalized(
            b,
            location=PageLocation(
                kind="page",
                physical_page=i + 1,
                region=PageRegion(bbox=b.bbox, coordinate_space="normalized_1000"),
            ),
        )
        for i, b in enumerate(normalized)
    )
    _, _, parent, _ = materialize(
        store, ids, source, ref, [{"type": "text", "text": "seed", "page_idx": 0}]
    )
    builder, canonical, parent, bodies = revision(store, source, parent, bodies)
    content = (
        KnowledgeTableContent(html=texts[1])
        if kind == "table"
        else __import__(
            "src.modules.knowledge.schemas", fromlist=["KnowledgeTextContent"]
        ).KnowledgeTextContent(text=texts[1])
    )
    changed = edit(bodies[1], parent, content, enabled=False)
    builder, canonical, _manifest, current = revision(
        store, source, parent, (bodies[0], changed, bodies[2])
    )
    result = await builder.build(canonical, profile())
    texts = [u.searchable_text for u in result.units if u.representation_kind == "text"]
    assert "SECRET" not in "\n".join(texts) and "\n".join(texts).count("SAME") == 2
    assert (
        current[0].block.text.endswith("SAME |")
        if kind == "table"
        else current[0].block.text == "SAME"
    )
    assert result.coverage == "complete"


@pytest.mark.parametrize("kind", ["table", "formula", "image"])
async def test_semantic_edit_masks_old_pixels_but_preserves_unrelated_pixels(tmp_path, kind):
    store, ids, source, ref = setup_source(tmp_path)
    raw = {
        "type": "equation" if kind == "formula" else kind,
        "page_idx": 0,
        "bbox": [150, 400, 300, 700],
    }
    raw["table_body" if kind == "table" else "text"] = "old"
    _, _, parent, bodies = materialize(
        store,
        ids,
        source,
        ref,
        [raw, {"type": "text", "text": "blue", "page_idx": 0, "bbox": [550, 400, 700, 700]}],
    )
    content = {
        "table": KnowledgeTableContent(html="new"),
        "formula": KnowledgeFormulaContent(latex="new"),
        "image": KnowledgeImageContent(asset_ids=(), recognized_text="new"),
    }[kind]
    changed = edit(bodies[0], parent, content)
    builder, canonical, _, _ = revision(store, source, parent, (changed, bodies[1]))
    result = await builder.build(canonical, profile())
    page = next(u for u in result.units if u.representation_kind == "page_visual")
    image = Image.open(BytesIO(read(store, page.content_reference)))
    assert image.getpixel((67, 82))[:3] == (255, 255, 255)
    assert image.getpixel((187, 82))[:3] == (0, 0, 255)
    assert changed.block.block_id not in page.canonical_block_ids
    assert not any(
        u.representation_kind == "region_visual" and changed.block.block_id in u.canonical_block_ids
        for u in result.units
    )
    assert any(g.startswith("current_visual_unavailable:") for g in result.coverage_gaps)
    assert source.sha256 == ref.sha256


async def test_replacement_visual_uses_actual_verified_image_not_source_crop(tmp_path):
    from src.modules.knowledge.ingestion.stages.normalize import AssetReference

    store, ids, source, ref = setup_source(tmp_path)
    _, _, parent, bodies = materialize(
        store,
        ids,
        source,
        ref,
        [{"type": "image", "text": "old", "page_idx": 0, "bbox": [150, 400, 300, 700]}],
    )
    stream = BytesIO()
    Image.new("RGB", (9, 7), "lime").save(stream, format="PNG")
    record = store.write_immutable(
        ids, PurePosixPath("derived/replacement.png"), BytesIO(stream.getvalue())
    )
    asset = AssetReference(
        relative_path=str(record.relative_path), size_bytes=record.size_bytes, sha256=record.sha256
    )
    changed = edit(
        bodies[0],
        parent,
        KnowledgeImageContent(asset_ids=(), recognized_text="new"),
        replacement_visual=asset,
    )
    builder, canonical, _, _ = revision(
        store, source, parent, (changed,), assets=(store.reference(ids, record),)
    )
    result = await builder.build(canonical, profile())
    region = next(u for u in result.units if u.representation_kind == "region_visual")
    actual = Image.open(BytesIO(read(store, region.content_reference)))
    assert actual.size == (9, 7) and actual.getpixel((3, 3))[:3] == (0, 255, 0)
    assert not any(g.startswith("current_visual_unavailable:") for g in result.coverage_gaps)


async def test_replacement_plural_assets_are_all_current_and_no_stale_binding_on_later_edit(
    tmp_path,
):
    from src.modules.knowledge.ingestion.stages.normalize import AssetReference

    store, ids, source, ref = setup_source(tmp_path)
    _, _, parent, bodies = materialize(
        store,
        ids,
        source,
        ref,
        [{"type": "image", "text": "old", "page_idx": 0, "bbox": [150, 400, 300, 700]}],
    )
    refs = []
    measured = []
    for i, color in enumerate(("lime", "yellow")):
        stream = BytesIO()
        Image.new("RGB", (9, 7), color).save(stream, format="PNG")
        record = store.write_immutable(
            ids, PurePosixPath(f"derived/replacement-{i}.png"), BytesIO(stream.getvalue())
        )
        refs.append(store.reference(ids, record))
        measured.append(
            AssetReference(
                relative_path=str(record.relative_path),
                size_bytes=record.size_bytes,
                sha256=record.sha256,
            )
        )
    changed = edit(
        bodies[0],
        parent,
        KnowledgeImageContent(asset_ids=(), recognized_text="current"),
        replacement_visual=measured[0],
        verified_asset_refs=tuple(measured),
    )
    builder, canonical, manifest, current = revision(store, source, parent, (changed,), assets=refs)
    result = await builder.build(canonical, profile())
    images = [
        Image.open(BytesIO(read(store, u.content_reference)))
        for u in result.units
        if u.representation_kind == "region_visual"
    ]
    assert len(images) == 2 and {im.getpixel((3, 3))[:3] for im in images} == {
        (0, 255, 0),
        (255, 255, 0),
    }
    edited = edit(
        current[0], manifest, KnowledgeImageContent(asset_ids=(), recognized_text="changed again")
    )
    assert edited.replacement_visual is None and edited.block.asset_refs == ()


async def test_unchanged_semantic_toggle_preserves_source_pixels_and_hash(tmp_path):
    store, ids, source, ref = setup_source(tmp_path)
    _, _, parent, bodies = materialize(
        store,
        ids,
        source,
        ref,
        [
            {
                "type": "table",
                "table_body": "same",
                "page_idx": 0,
                "bbox": [150, 400, 300, 700],
                "caption": ["one", "two"],
            }
        ],
    )
    content = KnowledgeTableContent(html="same", caption="one\ntwo")
    unchanged = edit(bodies[0], parent, content, enabled=False)
    assert unchanged.source_pixels_current
    builder, canonical, parent, current = revision(store, source, parent, (unchanged,))
    restored = edit(current[0], parent, content, enabled=True)
    builder, canonical, _, _ = revision(store, source, parent, (restored,))
    result = await builder.build(canonical, profile())
    region = next(u for u in result.units if u.representation_kind == "region_visual")
    assert Image.open(BytesIO(read(store, region.content_reference))).getpixel((20, 20))[:3] == (
        255,
        0,
        0,
    )


@pytest.mark.parametrize("kind", ["table", "text"])
@pytest.mark.parametrize("action", ["delete", "edit", "remove"])
async def test_unresolved_partial_group_never_retains_aggregate_semantics(tmp_path, kind, action):
    from src.modules.knowledge.ingestion.stages.normalize import (
        MinerUNormalizer,
        SegmentRepresentation,
    )
    from src.modules.knowledge.representation.canonical import canonical_from_normalized
    from src.modules.knowledge.retrieval.contracts import PageLocation, PageRegion
    from src.modules.knowledge.schemas import KnowledgeTextContent

    store, ids, source, ref = setup_source(tmp_path, pdf_bytes(pages=3))
    aggregate = (
        "| H |\n| --- |\n| OWNER |\n| SECRET |\n| SAME |"
        if kind == "table"
        else "OWNER SECRET SAME"
    )
    raw = [
        {
            "type": kind,
            "table_body" if kind == "table" else "text": aggregate,
            "page_idx": 0,
            "bbox": [150, 400, 300, 700],
        },
        {"type": kind, "page_idx": 1, "bbox": [150, 400, 300, 700]},
        {"type": kind, "page_idx": 2, "bbox": [150, 400, 300, 700]},
    ]
    segment = SegmentRepresentation(
        segment_id="x",
        source_file="content_list_v2.json",
        source_format="content_list_v2",
        blocks=raw,
        page_map={0: 0, 1: 1, 2: 2},
        core_original_pages=frozenset({0, 1, 2}),
        table_merge_owner_ordinals={1: 0, 2: 0} if kind == "table" else {},
        text_merge_owner_ordinals={1: 0, 2: 0} if kind == "text" else {},
    )
    normalized = MinerUNormalizer(ids.version_id, {}).normalize((segment,)).blocks
    bodies = tuple(
        canonical_from_normalized(
            b,
            location=PageLocation(
                kind="page",
                physical_page=i + 1,
                region=PageRegion(bbox=b.bbox, coordinate_space="normalized_1000"),
            ),
        )
        for i, b in enumerate(normalized)
    )
    _, _, parent, _ = materialize(
        store, ids, source, ref, [{"type": "text", "text": "seed", "page_idx": 0}]
    )
    _, _, parent, bodies = revision(store, source, parent, bodies)
    content = (
        KnowledgeTableContent(html="CURRENT" if action == "edit" else None)
        if kind == "table"
        else KnowledgeTextContent(text="CURRENT" if action == "edit" else "")
    )
    changed = edit(bodies[1], parent, content, deleted=action == "delete")
    inputs = (bodies[0], bodies[2]) if action == "remove" else (bodies[0], changed, bodies[2])
    builder, canonical, _, current = revision(store, source, parent, inputs)
    assert (
        current[0].block.text is None
        and not current[0].block.captions
        and not current[0].block.footnotes
        and not current[0].block.asset_refs
        and not current[0].block.structure
    )
    result = await builder.build(canonical, profile())
    text = "\n".join(u.searchable_text or "" for u in result.units)
    assert "SECRET" not in text and "OWNER" not in text
    if action == "edit":
        assert "CURRENT" in text
    assert result.coverage == "partial"


async def test_changed_unknown_location_blocks_original_page_visual(tmp_path):
    store, ids, source, ref = setup_source(tmp_path)
    _, _, parent, bodies = materialize(
        store, ids, source, ref, [{"type": "equation", "text": "old", "page_idx": 0}], unknown=True
    )
    changed = edit(bodies[0], parent, KnowledgeFormulaContent(latex="new"))
    builder, canonical, _, _ = revision(store, source, parent, (changed,))
    result = await builder.build(canonical, profile())
    assert not any(u.representation_kind.endswith("visual") for u in result.units)
    assert "page_mask_unavailable:1" in result.coverage_gaps


async def test_provider_aggregate_owner_toggle_restores_full_current_group(tmp_path):
    store, ids, source, ref = setup_source(tmp_path, pdf_bytes(pages=2))
    _, _, parent, bodies = materialize(
        store,
        ids,
        source,
        ref,
        [
            {
                "type": "table",
                "table_body": "OWNER SECRET",
                "page_idx": 0,
                "bbox": [150, 400, 300, 700],
            },
            {"type": "table", "page_idx": 1, "bbox": [150, 400, 300, 700]},
        ],
        table_merges={1: 0},
    )
    off = edit(bodies[0], parent, KnowledgeTableContent(html="OWNER SECRET"), enabled=False)
    _, _, parent, bodies = revision(store, source, parent, (off, bodies[1]))
    assert bodies[0].block.text is None
    on = edit(bodies[0], parent, KnowledgeTableContent(), enabled=True)
    builder, canonical, _, current = revision(store, source, parent, (on, bodies[1]))
    assert current[0].block.text == "OWNER SECRET" and current[0].source_pixels_current
    assert "OWNER SECRET" in "\n".join(
        u.searchable_text or "" for u in (await builder.build(canonical, profile())).units
    )


def test_declared_page_point_validation_uses_render_crop_without_writing(tmp_path):
    from src.modules.knowledge.representation.pages import PageRenderer, PageRenderingError
    from src.modules.knowledge.retrieval.contracts import PageLocation, PageRegion

    store, ids, source, ref = setup_source(tmp_path, pdf_bytes(crop=True, rotation=90))
    locations = (
        PageLocation(
            kind="page",
            physical_page=1,
            region=PageRegion(bbox=(30, 30, 60, 60), coordinate_space="page_points"),
        ),
    )
    before = set(store.version_root(ids).glob("**/*"))
    assert (
        PageRenderer(store).validate_locations(source, ref, ids=ids, locations=locations)
        == locations
    )
    assert set(store.version_root(ids).glob("**/*")) == before
    with pytest.raises(PageRenderingError):
        PageRenderer(store).validate_locations(
            source,
            ref,
            ids=ids,
            locations=(
                PageLocation(
                    kind="page",
                    physical_page=1,
                    region=PageRegion(bbox=(0, 0, 30, 30), coordinate_space="page_points"),
                ),
            ),
        )


@pytest.mark.parametrize("kind", ["table", "text"])
@pytest.mark.parametrize("pages,local_last", [(2, False), (3, False), (3, True)])
async def test_edited_aggregate_owner_invalidates_original_unresolved_page_pixels(
    tmp_path, kind, pages, local_last
):
    import hashlib

    from src.modules.knowledge.ingestion.stages.normalize import (
        AssetReference,
        MinerUNormalizer,
        SegmentRepresentation,
    )
    from src.modules.knowledge.representation.canonical import _reference, canonical_from_normalized
    from src.modules.knowledge.retrieval.contracts import PageLocation, PageRegion
    from src.modules.knowledge.schemas import KnowledgeTextContent

    store, ids, source, ref = setup_source(tmp_path, pdf_bytes(pages=pages))
    original_source = read(store, ref)
    raw = [
        {
            "type": kind,
            "table_body" if kind == "table" else "text": "OLD_OWNER OLD_CONTINUATION INDEPENDENT",
            "page_idx": 0,
            "bbox": [150, 400, 300, 700],
        }
    ]
    for i in range(1, pages):
        item = {"type": kind, "page_idx": i, "bbox": [150, 400, 300, 700]}
        if local_last and i == pages - 1:
            item["table_body" if kind == "table" else "text"] = "INDEPENDENT"
        raw.append(item)
    seg = SegmentRepresentation(
        segment_id="x",
        source_file="content_list_v2.json",
        source_format="content_list_v2",
        blocks=raw,
        page_map={i: i for i in range(pages)},
        core_original_pages=frozenset(range(pages)),
        table_merge_owner_ordinals={i: 0 for i in range(1, pages)} if kind == "table" else {},
        text_merge_owner_ordinals={i: 0 for i in range(1, pages)} if kind == "text" else {},
    )
    normalized = MinerUNormalizer(ids.version_id, {}).normalize((seg,)).blocks
    bodies = tuple(
        canonical_from_normalized(
            b,
            location=PageLocation(
                kind="page",
                physical_page=i + 1,
                region=PageRegion(bbox=b.bbox, coordinate_space="normalized_1000"),
            ),
        )
        for i, b in enumerate(normalized)
    )
    _, _, seed, _ = materialize(
        store, ids, source, ref, [{"type": "text", "text": "seed", "page_idx": 0}]
    )
    _, _, parent, bodies = revision(store, source, seed, bodies)
    content = (
        KnowledgeTableContent(html="CURRENT_OWNER")
        if kind == "table"
        else KnowledgeTextContent(text="CURRENT_OWNER")
    )
    kwargs = {}
    assets = ()
    if kind == "table":
        stream = BytesIO()
        Image.new("RGB", (9, 7), "lime").save(stream, format="PNG")
        record = store.write_immutable(
            ids, PurePosixPath("derived/current-owner.png"), BytesIO(stream.getvalue())
        )
        asset = AssetReference(
            relative_path=str(record.relative_path),
            size_bytes=record.size_bytes,
            sha256=record.sha256,
        )
        kwargs = {"replacement_visual": asset, "verified_asset_refs": (asset,)}
        assets = (store.reference(ids, record),)
    changed = edit(bodies[0], parent, content, **kwargs)
    builder, canonical, manifest, current = revision(
        store, source, parent, (changed, *bodies[1:]), assets=assets
    )
    assert not current[0].source_pixels_current
    assert not current[1].source_pixels_current
    assert current[1].block.block_id in current[0].block.aggregate_unresolved_member_ids
    assert current[1].source_semantic_sha256 == bodies[1].source_semantic_sha256
    assert current[1].block.raw_block == bodies[1].block.raw_block
    if local_last:
        assert current[-1].source_pixels_current
        assert current[-1].block.block_id not in current[0].block.aggregate_unresolved_member_ids
    assert current[0].block.source_aggregate == bodies[0].block.source_aggregate
    result = await builder.build(canonical, profile())
    text = "\n".join(u.searchable_text or "" for u in result.units)
    assert "CURRENT_OWNER" in text and "OLD_CONTINUATION" not in text
    if local_last:
        assert "INDEPENDENT" in text
    for page in range(1, pages + 1):
        unit = next(
            u
            for u in result.units
            if u.representation_kind == "page_visual" and u.location.physical_page == page
        )
        image = Image.open(BytesIO(read(store, unit.content_reference)))
        expected = (255, 0, 0) if local_last and page == pages else (255, 255, 255)
        assert image.getpixel((67, 82))[:3] == expected
        assert image.getpixel((187, 82))[:3] == (0, 0, 255)
        if expected == (255, 255, 255):
            assert current[page - 1].block.block_id not in unit.canonical_block_ids
    if kind == "table":
        owner_image = next(
            u
            for u in result.units
            if u.representation_kind == "region_visual" and u.entity_id == changed.block.block_id
        )
        actual = Image.open(BytesIO(read(store, owner_image.content_reference)))
        assert actual.size == (9, 7) and actual.getpixel((3, 3))[:3] == (0, 255, 0)
    assert read(store, _reference(manifest.source)) == original_source
    assert hashlib.sha256(original_source).hexdigest() == source.sha256
