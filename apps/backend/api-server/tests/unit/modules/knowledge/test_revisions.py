from __future__ import annotations

from uuid import UUID

import pytest

from src.modules.knowledge.exceptions import KnowledgeRevisionConflict
from src.modules.knowledge.management import RevisionChunk, apply_chunk_command
from src.modules.knowledge.schemas import KnowledgeChunkMutationCommand


def test_rebase_keeps_other_committed_targets() -> None:
    rows = tuple(
        RevisionChunk(
            chunk_id=UUID(int=i),
            revision=1,
            ordinal=i,
            content={"kind": "text_chunk", "text": str(i)},
        )
        for i in (1, 2)
    )

    def edit(target, text):
        return KnowledgeChunkMutationCommand.model_validate(
            {
                "action": "patch",
                "patch": {
                    "chunkId": str(UUID(int=target)),
                    "expectedRevision": 1,
                    "fields": {"text": text},
                },
            }
        )

    first, _ = apply_chunk_command(rows, edit(1, "A"))
    rebased, _ = apply_chunk_command(first, edit(2, "B"))
    assert [row.content.text for row in rebased] == ["A", "B"]
    with pytest.raises(KnowledgeRevisionConflict):
        apply_chunk_command(rebased, edit(1, "stale"))
