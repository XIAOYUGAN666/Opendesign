"""Durable, non-secret submission checkpoint for the single synthetic HTML probe."""

from __future__ import annotations

import json
import os
from pathlib import Path
from uuid import uuid4

from src.modules.knowledge.integrations.mineru import (
    MinerUClient,
    MinerUSubmission,
    SourceSegmentInput,
)


async def submit_or_resume(
    client: MinerUClient, source: Path, digest: str, checkpoint: Path
) -> MinerUSubmission:
    if checkpoint.exists():
        state = json.loads(checkpoint.read_text(encoding="utf-8"))
        if state.get("model") != "MinerU-HTML" or state.get("input_sha256") != digest:
            raise ValueError("probe checkpoint does not match input")
        if (
            state.get("kind") != "batch"
            or not isinstance(state.get("batch_id"), str)
            or not isinstance(state.get("data_id"), str)
        ):
            raise ValueError("invalid probe checkpoint")
        return MinerUSubmission("batch", state["data_id"], batch_id=state["batch_id"])
    submission = await client.submit_file(SourceSegmentInput(source, uuid4().hex, "html"))
    if submission.kind != "batch" or not submission.batch_id:
        raise ValueError("invalid probe submission")
    state = {
        "kind": "batch",
        "batch_id": submission.batch_id,
        "data_id": submission.data_id,
        "model": "MinerU-HTML",
        "input_sha256": digest,
    }
    checkpoint.parent.mkdir(parents=True, exist_ok=True)
    temp = checkpoint.with_suffix(".partial")
    with temp.open("x", encoding="utf-8") as target:
        json.dump(state, target)
        target.flush()
        os.fsync(target.fileno())
    os.replace(temp, checkpoint)
    return submission
