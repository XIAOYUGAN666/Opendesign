import json
from dataclasses import replace
from uuid import uuid4

import pytest

from src.modules.knowledge.composition import validate_representation_embeddings
from src.modules.knowledge.representation.types import RepresentationManifest
from tests.support.representations import complete_embeddings, fixture_manifest


def test_reference_manifest_does_not_duplicate_document_text(tmp_path):
    store, original = fixture_manifest(tmp_path, text="x" * 900_000)
    units = tuple(
        original.units[0].model_copy(update={"representation_id": uuid4()}) for _ in range(12)
    )
    manifest = RepresentationManifest(**{**original.model_dump(), "units": units})
    data = manifest.to_bytes()
    assert len(data) < 100_000
    assert b"x" * 1000 not in data
    assert all("searchable_text" not in u for u in json.loads(data)["units"])
    from src.modules.knowledge.representation.builder import load_representation_manifest

    loaded = load_representation_manifest(store, data)
    assert loaded.to_bytes() == data
    assert [u.searchable_text for u in loaded.units] == ["x" * 900_000] * 12
    validate_representation_embeddings(loaded, complete_embeddings(loaded))


def test_unhydrated_or_changed_search_text_is_rejected_before_index(tmp_path):
    _, manifest = fixture_manifest(tmp_path)
    batch = complete_embeddings(manifest)
    for text in (None, "changed"):
        with pytest.raises(ValueError):
            changed = manifest.model_copy(
                update={
                    "units": (
                        manifest.units[0].model_copy(update={"searchable_text": text}),
                        *manifest.units[1:],
                    )
                }
            )
            validate_representation_embeddings(
                changed, replace(batch, manifest_sha256=changed.sha256)
            )


@pytest.mark.parametrize("corruption", ["inline_text", "missing_profile", "unlisted_reference"])
def test_invalid_receipt_is_rejected_before_opening_content(tmp_path, monkeypatch, corruption):
    from src.modules.knowledge.representation.builder import load_representation_manifest
    from src.modules.knowledge.retrieval.profile import canonical_json_bytes

    store, manifest = fixture_manifest(tmp_path)
    payload = json.loads(manifest.to_bytes())
    if corruption == "inline_text":
        payload["units"][0]["searchable_text"] = "unverified"
    elif corruption == "missing_profile":
        del payload["profile"]
    else:
        payload["units"][0]["content_reference"]["relative_path"] = "source/unlisted.txt"

    def refuse_read(*args):
        pytest.fail("invalid metadata opened an artifact")

    monkeypatch.setattr(store, "open_verified", refuse_read)
    with pytest.raises(ValueError):
        load_representation_manifest(store, canonical_json_bytes(payload))
