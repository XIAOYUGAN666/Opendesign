from pathlib import Path

from app.modules.knowledge.storage.files import KnowledgeFileStorage


def test_storage_copies_selected_file_into_controlled_root(tmp_path: Path):
    source = tmp_path / "案例.md"
    source.write_text("# 标题\n内容", encoding="utf-8")
    storage = KnowledgeFileStorage(tmp_path / "store")

    stored = storage.copy_local_file(source)

    assert stored.storage_path.is_file()
    assert stored.original_path == source
    assert stored.display_name == "案例.md"
    assert stored.size_bytes == source.stat().st_size
    assert stored.content_hash
    assert stored.storage_path.read_text(encoding="utf-8") == "# 标题\n内容"


def test_storage_rejects_unsupported_extension(tmp_path: Path):
    source = tmp_path / "image.png"
    source.write_bytes(b"png")
    storage = KnowledgeFileStorage(tmp_path / "store")

    try:
        storage.copy_local_file(source)
    except ValueError as exc:
        assert "不支持的文件类型" in str(exc)
    else:
        raise AssertionError("png 文件必须被拒绝")


def test_storage_scans_supported_files_in_directory(tmp_path: Path):
    root = tmp_path / "knowledge"
    nested = root / "nested"
    nested.mkdir(parents=True)
    supported = nested / "guide.md"
    ignored = nested / "image.png"
    supported.write_text("content", encoding="utf-8")
    ignored.write_bytes(b"png")
    storage = KnowledgeFileStorage(tmp_path / "store")

    assert storage.scan_directory(root) == [supported]
