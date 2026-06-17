from pathlib import Path

import pytest

from app.modules.attachments.models import AttachmentCreate
from app.modules.attachments.service import AttachmentService


def test_attachment_service_stores_metadata_and_builds_virtual_path(tmp_path: Path):
    service = AttachmentService(root=tmp_path)
    record = service.create(
        thread_id="thread-a",
        payload=AttachmentCreate(
            filename="beam.png",
            mime_type="image/png",
            content=b"png-bytes",
        ),
    )

    assert record.thread_id == "thread-a"
    assert record.filename == "beam.png"
    assert record.mime_type == "image/png"
    assert record.size_bytes == len(b"png-bytes")
    assert record.virtual_path == f"/attachments/{record.attachment_id}/beam.png"
    assert service.read_bytes(record.attachment_id) == b"png-bytes"


def test_attachment_service_rejects_unsupported_mime_type(tmp_path: Path):
    service = AttachmentService(root=tmp_path)

    with pytest.raises(ValueError, match="Unsupported attachment type"):
        service.create(
            thread_id="thread-a",
            payload=AttachmentCreate(
                filename="script.exe",
                mime_type="application/x-msdownload",
                content=b"bad",
            ),
        )


def test_attachment_to_langchain_multimodal_blocks(tmp_path: Path):
    service = AttachmentService(root=tmp_path)
    image = service.create(
        thread_id="thread-a",
        payload=AttachmentCreate(filename="beam.png", mime_type="image/png", content=b"png"),
    )
    pdf = service.create(
        thread_id="thread-a",
        payload=AttachmentCreate(filename="report.pdf", mime_type="application/pdf", content=b"%PDF"),
    )

    assert service.to_multimodal_block(image.attachment_id) == {
        "type": "image",
        "source_type": "url",
        "url": f"/api/attachments/{image.attachment_id}",
        "mime_type": "image/png",
        "metadata": {"virtual_path": image.virtual_path, "filename": "beam.png"},
    }
    assert service.to_multimodal_block(pdf.attachment_id) == {
        "type": "file",
        "source_type": "url",
        "url": f"/api/attachments/{pdf.attachment_id}",
        "mime_type": "application/pdf",
        "filename": "report.pdf",
        "metadata": {"virtual_path": pdf.virtual_path},
    }
