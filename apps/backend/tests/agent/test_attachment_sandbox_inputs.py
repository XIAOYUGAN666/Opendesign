from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4
import hashlib
import pytest
from src.agent.attachments.sandbox_inputs import AttachmentSandboxInputs
from src.agent.attachments.client import AttachmentError


@pytest.mark.asyncio
async def test_inputs_are_generation_scoped_originals_outside_workspace():
    view = SimpleNamespace(
        id=uuid4(),
        path="/attachments/id/original/data.xlsx",
        sha256=SimpleNamespace(root=hashlib.sha256(b"PK\x00\x01").hexdigest()),
        size_bytes=4,
        extraction=SimpleNamespace(status="not_requested"),
    )
    client = SimpleNamespace(
        directory=AsyncMock(return_value=SimpleNamespace(attachments=[view])),
        verified_download=AsyncMock(return_value=b"PK\x00\x01"),
    )
    backend = SimpleNamespace(
        aupload_files=AsyncMock(return_value=[SimpleNamespace(path=view.path, error=None)]),
        adownload_files=AsyncMock(
            return_value=[SimpleNamespace(error=None, content=b"PK\x00\x01")]
        ),
    )
    session = SimpleNamespace(
        managed=SimpleNamespace(record=SimpleNamespace(generation=1), backend=backend)
    )
    inputs = AttachmentSandboxInputs(client, "scope")
    await inputs.prepare(session)
    await inputs.prepare(session)
    assert backend.aupload_files.await_count == 1
    assert backend.aupload_files.call_args.args[0] == [(view.path, b"PK\x00\x01")]
    backend.adownload_files.return_value = [SimpleNamespace(error=None, content=b"mutated")]
    await inputs.prepare(session)
    assert backend.aupload_files.await_count == 2
    session.managed.record.generation = 2
    await inputs.prepare(session)
    assert backend.aupload_files.await_count == 3
    session.managed.record.generation = 3
    backend.aupload_files.return_value = [
        SimpleNamespace(path=view.path, error="permission_denied")
    ]
    with pytest.raises(AttachmentError):
        await inputs.prepare(session)
    assert not any(item[0] == 3 for item in inputs._prepared)


@pytest.mark.asyncio
async def test_ready_markdown_is_a_separate_execution_copy_and_never_replaces_original():
    view = SimpleNamespace(
        id=uuid4(),
        path="/attachments/id/original/report.docx",
        size_bytes=4,
        sha256=SimpleNamespace(root=hashlib.sha256(b"DOCX").hexdigest()),
        extraction=SimpleNamespace(
            status="ready",
            extraction_id=uuid4(),
            path="/attachments/id/derived/extraction/content.md",
        ),
    )
    client = SimpleNamespace(
        directory=AsyncMock(return_value=SimpleNamespace(attachments=[view])),
        verified_download=AsyncMock(return_value=b"DOCX"),
        extraction_content=AsyncMock(return_value=b"# extracted"),
    )
    stored = {}

    async def upload(files):
        stored.update(dict(files))
        return [SimpleNamespace(path=path, error=None) for path, _ in files]

    backend = SimpleNamespace(aupload_files=AsyncMock(side_effect=upload))
    session = SimpleNamespace(
        managed=SimpleNamespace(record=SimpleNamespace(generation=1), backend=backend)
    )
    await AttachmentSandboxInputs(client, "scope").prepare(session)
    assert stored == {view.path: b"DOCX", view.extraction.path: b"# extracted"}
