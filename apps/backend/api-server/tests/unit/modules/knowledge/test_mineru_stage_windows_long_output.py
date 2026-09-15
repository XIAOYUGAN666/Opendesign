"""MinerU stage must validate extracted members using readable Windows paths."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path, PurePosixPath

import pytest

from src.modules.knowledge.artifacts.manifest import ArtifactRecord
from src.modules.knowledge.artifacts.store import _filesystem_path
from src.modules.knowledge.ingestion.stages.parse import MinerUParseStage


@pytest.mark.skipif(os.name != "nt", reason="Windows extended path contract")
def test_mineru_output_validation_accepts_real_members_beyond_legacy_max_path(
    tmp_path: Path,
) -> None:
    extracted = tmp_path / ("long-extracted-directory-" * 10)
    _filesystem_path(extracted).mkdir(parents=True)
    assert len(str(extracted / "document_content_list.json")) > 260
    files = {
        PurePosixPath("document.md"): b"# Synthetic document\n",
        PurePosixPath("document_content_list.json"): (
            b'[{"type":"image","page_idx":0,"img_path":"images/plot.png"}]'
        ),
        PurePosixPath("images/plot.png"): b"synthetic image bytes",
    }
    records = []
    for relative, content in files.items():
        target = _filesystem_path(extracted.joinpath(*relative.parts))
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        records.append(
            ArtifactRecord(
                relative,
                "application/octet-stream",
                "mineru",
                len(content),
                hashlib.sha256(content).hexdigest(),
            )
        )
    MinerUParseStage._validate_output(extracted, tuple(records), is_webpage=False)
