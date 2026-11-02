from __future__ import annotations

import importlib.util
from uuid import UUID

import pytest

from src.modules.knowledge.schemas import KnowledgeChunkMutationCommand


def _owner():
    assert importlib.util.find_spec("src.modules.knowledge.management") is not None, (
        "mutation owner is missing"
    )
    from src.modules.knowledge import management

    return management


def test_content_edit_preserves_other_target_and_rejects_fabricated_image_fields() -> None:
    module = _owner()
    rows = (
        module.RevisionChunk(
            chunk_id=UUID(int=1), revision=1, ordinal=0, content={"kind": "text_chunk", "text": "A"}
        ),
        module.RevisionChunk(
            chunk_id=UUID(int=2),
            revision=1,
            ordinal=1,
            content={"kind": "image", "asset_ids": [str(UUID(int=9))]},
        ),
    )
    command = KnowledgeChunkMutationCommand.model_validate(
        {
            "action": "patch",
            "patch": {
                "chunkId": str(UUID(int=1)),
                "expectedRevision": 1,
                "fields": {"text": "changed"},
            },
        }
    )
    updated, outcomes = module.apply_chunk_command(rows, command)
    assert updated[0].content.text == "changed" and updated[0].revision == 2
    assert updated[1] == rows[1] and outcomes[0].state == "applied"
    invalid = KnowledgeChunkMutationCommand.model_validate(
        {
            "action": "patch",
            "patch": {
                "chunkId": str(UUID(int=2)),
                "expectedRevision": 1,
                "fields": {"caption": "invented"},
            },
        }
    )
    with pytest.raises(module.KnowledgeRevisionConflict):
        module.apply_chunk_command(rows, invalid)


def test_disable_all_and_delete_last_are_valid_management_results() -> None:
    module = _owner()
    rows = (
        module.RevisionChunk(
            chunk_id=UUID(int=1), revision=1, ordinal=0, content={"kind": "text_chunk", "text": "A"}
        ),
    )
    for action in ("disable", "delete"):
        command = KnowledgeChunkMutationCommand.model_validate(
            {"action": action, "targets": [{"chunkId": str(UUID(int=1)), "expectedRevision": 1}]}
        )
        updated, _ = module.apply_chunk_command(rows, command)
        assert len(updated) == 1 and not any(item.enabled and not item.deleted for item in updated)


def test_batch_conflict_preserves_other_target_result() -> None:
    module = _owner()
    rows = tuple(
        module.RevisionChunk(
            chunk_id=UUID(int=i),
            revision=i,
            ordinal=i,
            content={"kind": "text_chunk", "text": str(i)},
        )
        for i in (1, 2)
    )
    command = KnowledgeChunkMutationCommand.model_validate(
        {
            "action": "disable",
            "targets": [{"chunkId": str(UUID(int=i)), "expectedRevision": 1} for i in (1, 2)],
        }
    )
    updated, outcomes = module.apply_chunk_command(rows, command, allow_partial=True)
    assert not updated[0].enabled and updated[1] == rows[1]
    assert [item.state for item in outcomes] == ["applied", "conflict"]
