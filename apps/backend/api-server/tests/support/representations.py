from __future__ import annotations

import hashlib
from io import BytesIO
from pathlib import PurePosixPath
from uuid import uuid4

from PIL import Image

from src.modules.knowledge.artifacts.manifest import GenerationArtifact
from src.modules.knowledge.artifacts.store import ArtifactIds, ArtifactStore
from src.modules.knowledge.composition import EmbeddingBatch
from src.modules.knowledge.representation.builder import representation_input_sha256
from src.modules.knowledge.representation.types import RepresentationManifest, RepresentationUnit
from src.modules.knowledge.retrieval.profile import RepresentationProfile


def fixture_manifest(tmp_path, *, text="胶合木 E=11000 MPa 条件 α≤1"):
    store = ArtifactStore(tmp_path / "knowledge", max_source_bytes=1000000)
    ids = ArtifactIds(uuid4(), uuid4(), uuid4())
    profile = RepresentationProfile(version="test", chunking_version="v1")
    image = BytesIO()
    Image.new("RGB", (8, 8), "white").save(image, format="PNG")
    units = []
    refs = []
    for kind, data in (
        ("text", text.encode()),
        ("page_visual", image.getvalue()),
    ):
        path = f"representations/{kind}"
        store.write_immutable(ids, PurePosixPath(path), BytesIO(data))
        ref = GenerationArtifact(
            knowledge_base_id=ids.knowledge_base_id,
            document_id=ids.document_id,
            version_id=ids.version_id,
            relative_path=path,
            size_bytes=len(data),
            sha256=hashlib.sha256(data).hexdigest(),
        )
        refs.append(ref)
        units.append(
            RepresentationUnit(
                representation_id=uuid4(),
                entity_id=uuid4(),
                entity_kind="page",
                representation_kind=kind,
                canonical_block_ids=(),
                location={"kind": "page", "physical_page": 1},
                content_reference=ref,
                input_sha256=representation_input_sha256(
                    data,
                    profile=profile,
                    canonical_revision_id=ids.version_id,
                    kind=kind,
                    content_reference=ref,
                ),
                searchable_text=data.decode() if kind == "text" else None,
                exact_fields={"identifiers": ("E",)},
            )
        )
    return store, RepresentationManifest(
        canonical_revision_id=ids.version_id,
        source_revision_id=uuid4(),
        profile=profile,
        units=tuple(units),
        artifacts=tuple(refs),
        coverage="complete",
        coverage_gaps=(),
    )


def complete_embeddings(manifest):
    return EmbeddingBatch(
        {
            str(u.representation_id): (0.1,)
            * (2560 if u.representation_kind.endswith("visual") else 2048)
            for u in manifest.units
        },
        {},
        (),
        {str(u.representation_id): u.input_sha256 for u in manifest.units},
        manifest.profile.sha256,
        manifest.canonical_revision_id,
        manifest.sha256,
    )
