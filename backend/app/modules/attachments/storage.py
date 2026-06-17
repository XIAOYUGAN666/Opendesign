from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path

from app.modules.attachments.models import AttachmentRecord


class AttachmentStorage:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.files_dir = root / "files"
        self.files_dir.mkdir(parents=True, exist_ok=True)

    def write(self, record: AttachmentRecord, content: bytes) -> None:
        path = Path(record.storage_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        path.with_suffix(path.suffix + ".json").write_text(
            json.dumps(asdict(record), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def read(self, attachment_id: str) -> AttachmentRecord:
        matches = list((self.files_dir / attachment_id).glob("*.json"))
        if not matches:
            raise KeyError(attachment_id)
        data = json.loads(matches[0].read_text(encoding="utf-8"))
        return AttachmentRecord(**data)

    def read_bytes(self, attachment_id: str) -> bytes:
        record = self.read(attachment_id)
        return Path(record.storage_path).read_bytes()

    def delete(self, attachment_id: str) -> None:
        record = self.read(attachment_id)
        data_path = Path(record.storage_path)
        meta_path = data_path.with_suffix(data_path.suffix + ".json")
        if data_path.exists():
            data_path.unlink()
        if meta_path.exists():
            meta_path.unlink()
