"""Public synthetic tool-call cases; no production renderer recognizes these markers."""

import json
from datetime import UTC, datetime
from langchain_core.messages import ToolMessage
from src.agent.tools.schemas import (
    WebReadArtifactV1, WebSearchResult, WebSearchResultItem,
)
from src.agent.middleware.file_change import (
    AvailableFileChange,
    FileChangeIdentity,
    attach_file_change,
)
from src.agent.middleware.run_activity import MCPToolDisplay

CASE_PROMPT = "验证分类工具UI"
SOURCE_ID = "fixture-tool-activity-ai"
BEFORE = "def calculate():\n    return 1\n"
AFTER = "def calculate():\n    return 2\n"


def tool_ui_calls():
    specs = [
        ("execute", {"command": "python validate_model.py"}),
        ("read_file", {"file_path": "/workspace/model.py", "offset": 0, "limit": 40}),
        (
            "write_file",
            {"file_path": "/workspace/analysis.py", "content": 'print("analysis")\n'},
        ),
        (
            "edit_file",
            {
                "file_path": "/workspace/model.py",
                "old_string": "return 1",
                "new_string": "return 2",
                "replace_all": False,
            },
        ),
        ("ls", {"path": "/workspace"}),
        ("glob", {"pattern": "**/*.py", "path": "/workspace"}),
        ("grep", {"pattern": "calculate", "path": "/workspace"}),
        ("web_search", {"query": "assistant-ui tool UI"}),
        ("search_knowledge", {"query": "梁柱连接"}),
        (
            "read_file",
            {"file_path": "/skills/rfem-timber/SKILL.md", "offset": 0, "limit": 40},
        ),
        ("read_file", {"file_path": "/memories/modeling.md", "offset": 0, "limit": 40}),
        (
            "write_todos",
            {
                "todos": [
                    {"content": "检查模型", "status": "completed"},
                    {"content": "核对结果", "status": "in_progress"},
                ]
            },
        ),
        (
            "task",
            {
                "subagent_type": "knowledge-researcher",
                "description": "检索梁柱连接的刚度资料。",
            },
        ),
        ("fixture_dynamic_mcp", {"query": "tool UI renderer registration", "limit": 3}),
        ("unrecognized_tool", {"query": "model summary"}),
    ]
    return [
        {"name": name, "args": args, "id": f"ui-call-{i}", "type": "tool_call"}
        for i, (name, args) in enumerate(specs)
    ]


def tool_ui_displays(calls):
    titles = {
        "fixture_dynamic_mcp": "Search documentation",
        "fixture_capture_viewport": "Capture viewport",
        "fixture_followup": "Followup",
    }
    return tuple(
        MCPToolDisplay(
            tool_call_id=call["id"],
            adapter_tool_name=call["name"],
            package_id="fixture-mcp",
            source_identity="official-market",
            native_tool_name=call["name"],
            title=titles[call["name"]],
        )
        for call in calls
        if call["name"] in titles
    )


def tool_ui_results(run):
    values = [
        "Model validation completed.\nNodes: 128\nMembers: 96",
        BEFORE,
        "Successfully wrote /workspace/analysis.py",
        "Successfully replaced 1 occurrence.",
        {
            "entries": [
                {"path": "/workspace/models", "is_dir": True},
                {"path": "/workspace/model.py", "is_dir": False},
            ]
        },
        ["/workspace/model.py", "/workspace/scripts/check.py"],
        {
            "matches": [
                {"path": "/workspace/model.py", "line": 1, "text": "def calculate():"}
            ]
        },
        WebSearchResult(
            query="assistant-ui tool UI",
            results=[WebSearchResultItem(
                title="Tool UI · assistant-ui",
                url="https://www.assistant-ui.com/docs/tools/tool-ui",
                snippet="Render backend tool calls with a toolkit renderer.",
                rerank_score=2.4,
                summary="Render backend tool calls with a toolkit renderer.",
                content="",
                site_name="assistant-ui",
                site_icon=None,
                date=None,
                authority=3,
            )],
            fetched_at=datetime(2026, 11, 7, tzinfo=UTC),
        ),
        "木结构设计笔记 · 第 18 页\n连接刚度应与连接构造及分析假定一致。",
        "# RFEM timber\n确认模型单位与材料等级。",
        "# 建模约定\n长度单位 m，荷载单位 kN。",
        "Updated 2 todos",
        "已整理连接刚度资料与适用范围。",
        {
            "content": [
                {"type": "text", "text": "Register tool renderers through a toolkit."}
            ],
            "isError": False,
        },
        {"message": "Example result", "count": 3},
    ]
    messages = []
    for i, (call, value) in enumerate(zip(tool_ui_calls(), values, strict=True)):
        # This file is a presentation boundary double, not execution evidence.
        # Use the current authority's artifact, never a legacy provider parser.
        web = WebReadArtifactV1(result=value) if isinstance(value, WebSearchResult) else None
        message = ToolMessage(
            content=value.model_dump_json() if web else value
            if isinstance(value, str)
            else json.dumps(value, ensure_ascii=False),
            tool_call_id=call["id"],
            artifact=web.model_dump(mode="json") if web else {"exit_code": 0} if i == 0 else None,
        )
        if i == 3 and run:
            identity = FileChangeIdentity(
                thread_id=run.thread_id,
                logical_run_id=run.logical_run_id,
                branch_checkpoint_id=run.branch_checkpoint_id,
                task_tool_call_id=None,
                source_message_id=SOURCE_ID,
                tool_call_id=call["id"],
                sandbox_generation=1,
            )
            message = attach_file_change(
                message,
                AvailableFileChange(
                    identity=identity,
                    operation="edit",
                    virtual_path="/workspace/model.py",
                    before_text=BEFORE,
                    after_text=AFTER,
                    occurrences=1,
                ),
            )
        messages.append(message)
    return messages
