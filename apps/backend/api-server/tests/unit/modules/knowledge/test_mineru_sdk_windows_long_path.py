"""The official MinerU SDK must receive a readable long Windows source path."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Self

import pytest
from pydantic import SecretStr

from src.modules.knowledge.artifacts.store import _filesystem_path
from src.modules.knowledge.integrations.mineru import MinerUClient, SourceSegmentInput


@pytest.mark.skipif(os.name != "nt", reason="Windows extended path contract")
def test_sdk_submission_can_read_segment_beyond_legacy_max_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Regression: a real published artifact exceeded 260 characters, but the
    # previous MinerU SDK input was the ordinary path and raised FileNotFoundError.
    source = tmp_path / ("long-artifact-directory-" * 10) / "segment.pdf"
    _filesystem_path(source).parent.mkdir(parents=True)
    _filesystem_path(source).write_bytes(b"synthetic PDF segment bytes")
    assert len(str(source)) > 260
    assert _filesystem_path(source).is_file()

    class _LocalReadingSdk:
        def __init__(self, _token: str) -> None:
            pass

        def __enter__(self) -> Self:
            return self

        def __exit__(self, *_args: object) -> None:
            pass

        def submit_batch(self, paths: list[str], **kwargs: object) -> str:
            (rendered,) = paths
            if not Path(rendered).is_file():
                raise FileNotFoundError("segment unavailable to SDK")
            assert Path(rendered).read_bytes() == b"synthetic PDF segment bytes"
            assert kwargs["model"] == "vlm"
            assert list(kwargs["file_params"]) == paths
            return "batch-id"

    import mineru

    monkeypatch.setattr(mineru, "MinerU", _LocalReadingSdk)
    assert (
        MinerUClient(SecretStr("synthetic-token"))._sdk_submit_files(
            (SourceSegmentInput(path=source, model="vlm", data_id="data-id"),)
        )
        == "batch-id"
    )
