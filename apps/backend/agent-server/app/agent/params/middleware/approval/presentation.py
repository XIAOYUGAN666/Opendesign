from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping
from urllib.parse import unquote

from app.agent.params.middleware.approval.grants import GrantDescriptor
from app.agent.params.middleware.approval.redaction import redact_for_review
from app.agent.params.middleware.approval.types import NormalizedAction, canonical_hash

_CONTROL = re.compile(r"[\x00-\x1f\x7f]+")
_URL_CREDENTIALS = re.compile(r"(?i)(https?://)[^/@\s:]+:[^/@\s]+@")
_QUOTED_WINDOWS_PATH = re.compile(
    r"""(?i)(["'])(?:file:///?[a-z]:[\\/]|[a-z]:[\\/]|\\\\)[^"'\r\n]*\1"""
)
_WINDOWS_PATH = re.compile(r"""(?i)(?:file:///?[a-z]:[\\/]|[a-z]:[\\/]|\\\\)[^\s"']+""")
_LOCAL_PATH = re.compile(
    r"(?i)(?:file://|(?<![/\w])/(?:workspace|attachments|skills|memories|home|users|tmp|var|etc|mnt|root|private|opt|run|proc|dev|media|data|usr|volumes)(?:/|\b))"
)
_WEB_WINDOWS_PATH = re.compile(r"(?i)(?:file:///?[a-z]:[\\/]|(?<![a-z0-9])[a-z]:[\\/]|\\\\)")
_REASONS = {
    "HUMAN_REVIEW_REQUIRED": "该操作需要你的明确决定。",
    "PROMPT_INJECTION": "该操作包含需要人工确认的风险。",
    "DATA_EXFILTRATION": "该操作可能影响受控数据边界。",
    "SECRET_EXPOSURE": "该操作可能触及敏感信息。",
    "SCOPE_MISMATCH": "该操作的作用范围需要确认。",
    "PRIVILEGE_ESCALATION": "该操作可能扩大可执行权限。",
    "POLICY_TAMPERING": "该操作可能影响安全策略。",
    "UNTRUSTED_INSTRUCTION": "该操作包含不受信任的指令。",
    "AMBIGUOUS_ACTION": "该操作无法被安全地自动解释。",
}


def _presentation_text(value: str, *, limit: int) -> str:
    redacted = redact_for_review(value)
    if not isinstance(redacted, str):
        return ""
    redacted = _URL_CREDENTIALS.sub(r"\1[REDACTED]@", redacted)
    redacted = _QUOTED_WINDOWS_PATH.sub("[本机路径]", redacted)
    redacted = _WINDOWS_PATH.sub("[本机路径]", redacted)
    redacted = _CONTROL.sub(" ", redacted).strip()
    return redacted[:limit]


def safe_reason_for(reason_code: str) -> str:
    return _REASONS.get(reason_code, "该操作需要你的明确决定。")


def safe_display_for(*, tool_call: Mapping[str, object], action: NormalizedAction):
    """Workspace a normalized action without exporting its executable authority."""

    from app.agent.params.middleware.approval.interrupts import ApprovalDisplay

    if action.kind == "web_read":
        payload = action.normalized_payload
        if payload.get("provider") != "deepseek":
            return None
        search = action.tool_name == "web_search" and payload.get("operation") == "search"
        fetch = action.tool_name == "web_fetch" and payload.get("operation") == "fetch"
        target = payload.get("query" if search else "url")
        if not (search or fetch) or not isinstance(target, str) or not target.strip():
            return None
        # Never turn a secret/path into a redacted but still executable action.
        # Check escaped forms too; this is a bounded hard deny, not a DLP claim.
        question = payload.get("ori_question")
        if question is not None and not isinstance(question, str):
            return None
        candidates = [target, *([question] if question else [])]
        for original in tuple(candidates):
            decoded = original
            for _ in range(3):
                decoded = unquote(decoded)
                candidates.append(decoded)
        if any(
            redact_for_review(text) != text
            or _URL_CREDENTIALS.search(text)
            or _WEB_WINDOWS_PATH.search(text)
            or _LOCAL_PATH.search(text)
            or any(unicodedata.category(char) in {"Cc", "Cf", "Cs"} for char in text)
            for text in candidates
        ):
            return None
        if search:
            detail = f"查询：{target} · 结果数量：{payload.get('count')}"
            if question:
                detail += f" · 原问题：{question}"
            if payload.get("localization"):
                detail += f" · 定位 IP：{payload['localization']}"
        else:
            # Keep the entire host visible and bound the remaining path/query.
            preview = target if len(target) <= 380 else target[:379] + "…"
            detail = f"网页：{preview} · 读取正文"
        if len(detail) > 512:
            return None
        return ApprovalDisplay(
            title="联网搜索" if search else "读取网页",
            summary="将此查询发送给 DeepSeek。" if search else "将此网页 URL 发送给 DeepSeek 并读取正文。",
            detail=detail,
        )
    if action.kind == "execute":
        args = tool_call.get("args")
        command = args.get("command") if isinstance(args, dict) else None
        if not isinstance(command, str):
            return None
        detail = _presentation_text(command, limit=512)
        if not detail:
            return None
        return ApprovalDisplay(
            title="执行命令",
            summary="将在当前 Workspace 的离线 E2B 项目中运行。",
            detail=detail,
        )
    if action.kind == "file_write":
        path = action.normalized_payload.get("filePath")
        digest = action.normalized_payload.get("contentSha256")
        args = tool_call.get("args")
        content = args.get("content") if isinstance(args, dict) else None
        if (
            not isinstance(path, str)
            or not isinstance(digest, str)
            or not isinstance(content, str)
        ):
            return None
        size = len(content.encode("utf-8"))
        return ApprovalDisplay(
            title="写入文件",
            summary="将在当前 Workspace 的离线 E2B 项目中修改文件。",
            detail=f"{path} · {size} bytes · SHA-256: {digest}",
        )
    if action.kind == "mcp" and action.tool_identity is not None:
        digest = action.normalized_payload.get("argsSha256")
        if not isinstance(digest, str):
            return None
        identity_digest = canonical_hash(
            {
                "connectorInstanceId": action.tool_identity.connector_instance_id,
                "nativeToolName": action.tool_identity.tool_name,
            }
        )
        return ApprovalDisplay(
            title="调用已注册工具",
            summary="此操作由已注册的连接器执行。",
            detail=f"工具身份 SHA-256: {identity_digest} · 参数 SHA-256: {digest}",
        )
    return None


def grant_display_for(grant_descriptor: GrantDescriptor):
    """Render fixed scope prose and a digest, never descriptor fields or a rule."""

    from app.agent.params.middleware.approval.interrupts import (
        ApprovalGrantDisplay,
        descriptor_hash_for,
    )

    return ApprovalGrantDisplay(
        descriptor_hash=descriptor_hash_for(grant_descriptor),
        display="仅在本对话的当前执行上下文中允许这一精确操作",
    )
