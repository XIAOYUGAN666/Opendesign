import io
import zipfile
from pathlib import Path

import pytest

from scripts.build_plugin import extract_verified_zip, verify_download


def test_runtime_download_requires_length_and_digest(tmp_path: Path):
    archive = tmp_path / "runtime.zip"
    archive.write_bytes(b"incomplete")
    with pytest.raises(ValueError, match="artifactDigestMismatch"):
        verify_download(archive, {"byteLength": 999, "sha256": "sha256:" + "0" * 64})


@pytest.mark.parametrize(
    "name", ["../escape", "/absolute", "C:/outside", "a\\b", "a:stream", "a/../b"]
)
def test_builder_rejects_archive_escape(tmp_path: Path, name: str):
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        entry = zipfile.ZipInfo("placeholder")
        entry.filename = (
            name  # Preserve backslashes that ZipInfo normalizes on Windows.
        )
        archive.writestr(entry, "untrusted")
    source = tmp_path / "input.zip"
    source.write_bytes(data.getvalue())
    with pytest.raises(ValueError, match="unsafeArchive"):
        extract_verified_zip(source, tmp_path / "output")
