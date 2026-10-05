from __future__ import annotations

import stat
import zipfile
from pathlib import Path
from uuid import uuid4

import pytest

from src.modules.knowledge.artifacts.archive import ArchiveExtractionError, SafeArchiveExtractor
from src.modules.knowledge.provider_policy import ArchivePolicy


def _archive(path: Path, members: dict[str, bytes]) -> Path:
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as target:
        for name, data in members.items():
            target.writestr(name, data)
    return path


@pytest.mark.parametrize("name", ["../escape", "/absolute", "D:/private", "safe/CON"])
def test_archive_rejects_unsafe_member_before_extracting(tmp_path, name: str) -> None:
    root = tmp_path / "knowledge"
    destination = root / "staging" / str(uuid4()) / "extract"
    archive = _archive(tmp_path / "bad.zip", {name: b"bad", "safe.txt": b"safe"})
    extractor = SafeArchiveExtractor(root, ArchivePolicy(10, 100, 100, 4, 20))
    with pytest.raises(ArchiveExtractionError):
        extractor.extract(archive, destination)
    assert not destination.exists()


def test_archive_rejects_symlink_duplicates_and_limits(tmp_path) -> None:
    root = tmp_path / "knowledge"
    extractor = SafeArchiveExtractor(root, ArchivePolicy(2, 4, 6, 2, 3))
    duplicate = tmp_path / "duplicate.zip"
    with zipfile.ZipFile(duplicate, "w") as target:
        target.writestr("A.txt", b"a")
        target.writestr("a.TXT", b"b")
    with pytest.raises(ArchiveExtractionError):
        extractor.extract(duplicate, root / "staging" / str(uuid4()) / "extract")

    link = tmp_path / "link.zip"
    info = zipfile.ZipInfo("link")
    info.create_system = 3
    info.external_attr = (stat.S_IFLNK | 0o777) << 16
    with zipfile.ZipFile(link, "w") as target:
        target.writestr(info, "target")
    with pytest.raises(ArchiveExtractionError):
        extractor.extract(link, root / "staging" / str(uuid4()) / "extract")

    oversized = _archive(tmp_path / "oversized.zip", {"large.bin": b"12345"})
    with pytest.raises(ArchiveExtractionError):
        extractor.extract(oversized, root / "staging" / str(uuid4()) / "extract")

    compressed = _archive(tmp_path / "compressed.zip", {"zeros.bin": b"0" * 1000})
    ratio_extractor = SafeArchiveExtractor(root, ArchivePolicy(2, 2000, 2000, 2, 2))
    with pytest.raises(ArchiveExtractionError, match="ratio"):
        ratio_extractor.extract(compressed, root / "staging" / str(uuid4()) / "extract")


@pytest.mark.parametrize(
    "members",
    [
        {"one": b"1", "two": b"2", "three": b"3"},
        {"one": b"1234", "two": b"1234"},
        {"one/two/three": b"1"},
    ],
)
def test_archive_rejects_count_total_and_depth_limits(tmp_path, members) -> None:
    root = tmp_path / "knowledge"
    archive = _archive(tmp_path / "bounded.zip", members)
    extractor = SafeArchiveExtractor(root, ArchivePolicy(2, 4, 6, 2, 20))
    with pytest.raises(ArchiveExtractionError):
        extractor.extract(archive, root / "staging" / str(uuid4()) / "extract")


def test_mid_extraction_corruption_quarantines_only_job_tree(tmp_path) -> None:
    root = tmp_path / "knowledge"
    job_id = uuid4()
    job_root = root / "staging" / str(job_id)
    job_root.mkdir(parents=True)
    marker = job_root / "owned.marker"
    marker.write_text("owned", encoding="utf-8")
    archive = tmp_path / "corrupt.zip"
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_STORED) as target:
        target.writestr("data.bin", b"payload")
    contents = bytearray(archive.read_bytes())
    offset = contents.index(b"payload")
    contents[offset] ^= 0xFF
    archive.write_bytes(contents)

    extractor = SafeArchiveExtractor(root, ArchivePolicy(10, 100, 100, 4, 20))
    with pytest.raises(ArchiveExtractionError):
        extractor.extract(archive, job_root / "extract")
    assert not job_root.exists()
    assert (root / "quarantine" / str(job_id) / "owned.marker").is_file()


def test_archive_extracts_every_member_and_records_manifest_data(tmp_path) -> None:
    root = tmp_path / "knowledge"
    job_id = uuid4()
    destination = root / "staging" / str(job_id) / "extract"
    archive = _archive(tmp_path / "good.zip", {"unknown.bin": b"abc", "nested/data.json": b"{}"})
    records = SafeArchiveExtractor(root, ArchivePolicy(10, 100, 100, 4, 20)).extract(
        archive, destination
    )
    assert {str(item.relative_path) for item in records} == {"nested/data.json", "unknown.bin"}
    assert (destination / "unknown.bin").read_bytes() == b"abc"


def test_archive_preflights_expanded_disk_budget(tmp_path) -> None:
    root = tmp_path / "knowledge"
    job_id = uuid4()
    destination = root / "staging" / str(job_id) / "extract"
    archive = _archive(tmp_path / "disk.zip", {"data.bin": b"1234"})
    extractor = SafeArchiveExtractor(
        root, ArchivePolicy(10, 100, 100, 4, 20), free_bytes=lambda _path: 3
    )
    with pytest.raises(ArchiveExtractionError, match="space"):
        extractor.extract(archive, destination)
    assert not destination.exists()
