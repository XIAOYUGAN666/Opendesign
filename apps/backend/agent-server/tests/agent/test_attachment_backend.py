import hashlib
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from app.agent.params.backend.attachments import AttachmentBackend
from app.attachments.contracts_generated import AttachmentScope, AttachmentView, ExtractionView


@pytest.mark.asyncio
async def test_paginated_read_and_all_mutations_denied():
    scope = AttachmentScope(workspace_id=uuid4(), thread_id=uuid4(), workspace_binding_version=1)
    identifier = uuid4()
    payload = b"one\ntwo\nthree"
    view = AttachmentView(
        id=identifier,
        scope=scope,
        filename="same.txt",
        mime_type="text/plain",
        size_bytes=len(payload),
        sha256=hashlib.sha256(payload).hexdigest(),
        status="referenced",
        path=f"/attachments/{identifier}/original/same.txt",
        extraction=ExtractionView(attachment_id=identifier),
    )
    client = SimpleNamespace(
        directory=AsyncMock(return_value=SimpleNamespace(attachments=[view])),
        verified_download=AsyncMock(return_value=payload),
    )
    backend = AttachmentBackend(client, scope)
    path = f"/{identifier}/original/same.txt"
    result = await backend.aread(path, offset=1, limit=1)
    assert result.file_data["content"] == "two\n"
    assert result.next_offset == 2
    assert (await backend.aread("/../same.txt")).error
    assert (await backend.awrite(path, "bad")).error
    assert (await backend.aedit(path, "one", "bad")).error
    assert (await backend.adelete(path)).error
    assert (await backend.aupload_files([(path, b"bad")]))[0].error
    assert (await backend.adownload_files([path]))[0].content == payload
    view.mime_type = "application/octet-stream"
    view.size_bytes = 50 * 1024 * 1024
    client.verified_download.reset_mock()
    assert (
        await backend.aread(path)
    ).error == "ATTACHMENT_TOOL_MEDIA_BUDGET_USE_ORIGINAL_EXECUTION"
    client.verified_download.assert_not_awaited()
