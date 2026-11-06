from __future__ import annotations

import json
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.agent.params.middleware.approval.interrupts import build_approval_action
from app.agent.params.middleware.approval.normalizer import ActionNormalizer
from app.agent.params.middleware.approval.presentation import (
    safe_display_for,
    safe_reason_for,
)
from app.agent.params.middleware.approval.types import ToolIdentity
from app.agent.run_context import EffectiveRunContext


def effective() -> EffectiveRunContext:
    return EffectiveRunContext(
        web_access_enabled=False,
        thread_id=uuid4(),
        logical_run_id=uuid4(),
        workspace_id=uuid4(),
        workspace_binding_version=1,
        workspace_snapshot_id=uuid4(),
        workspace_run_lease_id=uuid4(),
        sandbox_generation=1,
        sandbox_network_mode="offline",
        permission_profile="ask_user",
        permission_profile_revision=1,
        reviewer_route="human",
    )


@pytest.mark.parametrize(
    ("tool_call", "expected_title", "forbidden"),
    [
        (
            {
                "id": "call-exec",
                "name": "execute",
                "args": {
                    "command": (
                        "token=secret Bearer abc.def sk-secret C:\\Users\\secret\n"
                        "https://alice:pw@example.test --out "
                        "'D:/Private Folder/result.txt' "
                        "--share \\\\server\\private\\result.txt"
                    )
                },
            },
            "执行命令",
            (
                "secret",
                "abc.def",
                "sk-secret",
                "C:\\Users",
                "alice:pw",
                "Private Folder",
                "server\\private",
            ),
        ),
        (
            {
                "id": "call-write",
                "name": "write_file",
                "args": {
                    "file_path": "/workspace/result.txt",
                    "content": "raw-content-sentinel",
                },
            },
            "写入文件",
            ("raw-content-sentinel",),
        ),
    ],
)
def test_safe_display_is_useful_without_leaking_authority_or_secrets(
    tool_call: dict[str, object], expected_title: str, forbidden: tuple[str, ...]
) -> None:
    action = ActionNormalizer().normalize(tool_call)

    display = safe_display_for(tool_call=tool_call, action=action)
    public = json.dumps(display.model_dump(mode="json"), ensure_ascii=False)

    assert display.title == expected_title
    assert all(sentinel not in public for sentinel in forbidden)
    assert str(effective().workspace_id) not in public
    if action.kind == "file_write":
        assert "/workspace/result.txt" in public
        assert action.normalized_payload["contentSha256"] in public


def test_registered_mcp_presentation_uses_identity_and_argument_digest_only() -> None:
    entry = SimpleNamespace(
        identity=ToolIdentity("connector-id", "native-tool"),
        adapter_tool_name="connector_tool",
        annotation_revision="a" * 64,
        risk="write",
    )
    tool_call = {
        "id": "call-mcp",
        "name": "connector_tool",
        "args": {"api_key": "raw-secret"},
    }
    action = ActionNormalizer().normalize(
        tool_call,
        mcp_registry=SimpleNamespace(tools_by_adapter_name={"connector_tool": entry}),
    )

    public = json.dumps(
        safe_display_for(tool_call=tool_call, action=action).model_dump(),
        ensure_ascii=False,
    )

    assert "connector-id" not in public
    assert "native-tool" not in public
    assert action.normalized_action_hash not in public
    assert "工具身份 SHA-256" in public
    assert action.normalized_payload["argsSha256"] in public
    assert "raw-secret" not in public


def test_unknown_reason_and_unsafe_projection_fail_closed() -> None:
    action = ActionNormalizer().normalize(
        {"id": "call-unsafe", "name": "execute", "args": {"command": "echo x"}}
    )
    request = build_approval_action(
        tool_call={
            "id": "call-unsafe",
            "name": "execute",
            "args": {"command": object()},
        },
        action=action,
        reason_code="UNRECOGNIZED_REASON",
        grant_descriptor=None,
        effective=effective(),
    )

    assert request.allowed_options == ("deny",)
    assert request.display.detail is None
    assert safe_reason_for("UNRECOGNIZED_REASON") == "该操作需要你的明确决定。"
