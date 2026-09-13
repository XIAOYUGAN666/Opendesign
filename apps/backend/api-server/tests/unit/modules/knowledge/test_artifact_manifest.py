from __future__ import annotations

import io
import json
from pathlib import PurePosixPath

from src.modules.knowledge.artifacts.manifest import ArtifactManifest, ArtifactRecord


def test_manifest_is_deterministic_safe_and_newline_terminated() -> None:
    record = ArtifactRecord(
        relative_path=PurePosixPath("mineru/extracted/content.json"),
        media_type="application/json",
        source_stage="mineru",
        size_bytes=2,
        sha256="a" * 64,
    )
    manifest = ArtifactManifest((record,))
    first = manifest.to_bytes()
    assert first == manifest.to_bytes()
    assert first.endswith(b"\n")
    assert json.loads(first) == {
        "artifacts": [
            {
                "mediaType": "application/json",
                "relativePath": "mineru/extracted/content.json",
                "sha256": "a" * 64,
                "sizeBytes": 2,
                "sourceStage": "mineru",
            }
        ],
        "schemaVersion": 1,
    }
    assert "absolute" not in first.decode()
    assert (
        ArtifactRecord.from_stream(
            PurePosixPath("derived/chunks.jsonl"),
            "application/x-ndjson",
            "derived",
            io.BytesIO(b"{}\n"),
        ).size_bytes
        == 3
    )
