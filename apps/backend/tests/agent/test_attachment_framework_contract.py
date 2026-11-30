"""Regression gates against the installed public Deep Agents contracts."""

import base64
import hashlib

import pytest
from deepagents.backends import CompositeBackend
from deepagents.backends.protocol import BackendProtocol, ReadResult
from deepagents.middleware.filesystem import FilesystemMiddleware
from langchain.tools import ToolRuntime
from langchain_core.messages import ToolMessage


class BinaryBackend(BackendProtocol):
    def __init__(self, payload: bytes):
        self.payload = payload
        self.paths: list[str] = []

    async def aread(self, file_path: str, offset: int = 0, limit: int = 2000):
        self.paths.append(file_path)
        return ReadResult(
            file_data={
                "content": base64.b64encode(self.payload).decode(),
                "encoding": "base64",
            }
        )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("name", "kind", "mime"),
    [
        ("image.png", "image", "image/png"),
        ("report.pdf", "file", "application/pdf"),
        ("model.bin", "file", "application/octet-stream"),
    ],
)
async def test_binary_read_uses_official_tool_conversion(name, kind, mime):
    payload = b"\x00\xff attachment contract \r\n"
    backend = BinaryBackend(payload)
    composite = CompositeBackend(default=BinaryBackend(b"wrong"), routes={"/attachments/": backend})
    middleware = FilesystemMiddleware(backend=composite, tools=["read_file"])
    tool = next(tool for tool in middleware.tools if tool.name == "read_file")
    runtime = ToolRuntime(
        state={"messages": []},
        context=None,
        config={},
        stream_writer=lambda _: None,
        tool_call_id="read-1",
        store=None,
    )
    result = await tool.coroutine(file_path=f"/attachments/id/original/{name}", runtime=runtime)
    assert isinstance(result, ToolMessage)
    block = result.content_blocks[0]
    assert block["type"] == kind
    assert block["mime_type"] == mime
    assert (
        hashlib.sha256(base64.b64decode(block["base64"])).digest()
        == hashlib.sha256(payload).digest()
    )
    assert backend.paths == [f"/id/original/{name}"]
