import json
from types import SimpleNamespace

import pytest
from langchain_core.messages import ToolMessage

from app.agent.params.middleware.tool_result_budget import project_tool_results, tool_batch_budget
from app.agent.params.tools.result_read import create_result_reader


class SnapshotBackend:
    def __init__(self):
        self.files = {}

    async def awrite(self, path, content):
        self.files[path] = content.encode()
        return SimpleNamespace(error=None)

    async def adownload_files(self, paths):
        return [SimpleNamespace(content=self.files.get(path)) for path in paths]


@pytest.mark.asyncio
async def test_private_multimodal_tool_result_stays_structured_and_out_of_snapshot_storage():
    backend = SnapshotBackend()
    image = ToolMessage(
        [
            {"type": "text", "text": "Authorized knowledge evidence"},
            {"type": "image", "base64": "dGVzdA==" * 300, "mime_type": "image/png"},
        ],
        tool_call_id="visual",
        name="task",
    )
    ordinary = ToolMessage("文字" * 300, tool_call_id="ordinary", name="search")
    first, second = await project_tool_results(
        [image, ordinary], 350, len, backend, {"visual": "prior text projection"}
    )
    assert first is image
    assert json.loads(second.content)["next_position"] is not None
    assert len(backend.files) == 1
    assert all(b"dGVzdA==" not in data for data in backend.files.values())


@pytest.mark.asyncio
async def test_parallel_results_share_budget_and_keep_full_snapshots():
    backend = SnapshotBackend()
    messages = [
        ToolMessage("甲" * 800, tool_call_id="a", name="mcp"),
        ToolMessage("乙" * 900, tool_call_id="b", name="other"),
    ]
    assert tool_batch_budget(32_000, 20_000) == 2600
    result = await project_tool_results(messages, 420, len, backend)
    assert sum(len(item.content) for item in result) <= 420
    first = json.loads(result[0].content)
    assert first["result_ref"]
    assert first["next_position"] < 800
    assert len(backend.files) == 2
    assert messages[0].content == "甲" * 800
    reader = create_result_reader(backend)
    read = await reader.ainvoke(
        {"type": "tool_call", "id": "read", "name": reader.name,
         "args": {"result_ref": first["result_ref"], "position": first["next_position"]}}
    )
    continuation = await project_tool_results([read], 250, len, backend)
    assert json.loads(continuation[0].content)["position"] == first["next_position"]
    assert len(backend.files) == 2
    denied = await create_result_reader(SnapshotBackend()).ainvoke(
        {"result_ref": first["result_ref"], "position": 0}
    )
    assert denied == "result_unavailable"


@pytest.mark.asyncio
async def test_fetch_snapshot_keeps_source_and_continues_without_fetch():
    backend = SnapshotBackend()
    body = "甲🪵乙" * 300
    message = ToolMessage(
        body, tool_call_id="fetch", name="web_fetch",
        artifact={"result": {
            "operation": "fetch", "title": "文档", "url": "https://example.org/",
            "content": body,
        }},
    )
    [first] = await project_tool_results([message], 300, len, backend)
    item = json.loads(first.content)
    assert item["source"] == {"title": "文档", "url": "https://example.org/"}
    assert item["content"] == body[:item["next_position"]]
    reader = create_result_reader(backend)
    remaining = await reader.ainvoke({
        "type": "tool_call", "id": "read", "name": reader.name,
        "args": {"result_ref": item["result_ref"], "position": item["next_position"]},
    })
    [tail] = await project_tool_results([remaining], 2500, len, backend)
    last = json.loads(tail.content)
    assert last["eof"] and last["next_position"] is None
    assert item["content"] + last["content"] == body
    assert len(backend.files) == 1
    revised = await project_tool_results(
        [message, remaining], 2500, len, backend, {"fetch": first.content},
    )
    assert revised[0].content == first.content
    assert json.loads(revised[1].content)["position"] == item["next_position"]
