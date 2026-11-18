"""Safe, occurrence-local diagnostics carried by standard ToolMessage artifacts."""

import re
from collections.abc import Iterable
from typing import Annotated, Literal

from langchain_core.messages import ToolMessage
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.agent.params.middleware.approval.redaction import redact_for_review

_BEARER = re.compile(r"(?i)\bBearer[ \t]+[A-Za-z0-9._~+/=-]+")
_API_KEY = re.compile(r"(?i)\bak-[a-z0-9_-]{12,}\b")
_SECRET_FIELD = re.compile(
    r"""(?i)(["']?(?:[a-z0-9]+[_-])*(?:api[_ -]?key|token|password|passwd|secret|authorization|cookie|credential)["']?[ \t]*[:=][ \t]*)(?:(?:Basic|Bearer)[ \t]+)?(?:"(?:\\.|[^"\\\r\n])*"|'(?:\\.|[^'\\\r\n])*'|[^\s,;}]+)"""
)
_URL_CREDENTIALS = re.compile(r"(?i)(https?://)[^/@\s]+@")
_PATH = re.compile(
    r"""(?i)(?:file://[^\s"']+|["'](?:[a-z]:[\\/]|\\\\)[^"'\r\n]*["']|(?<!\w)(?:[a-z]:[\\/]|\\\\)[^\s"'<>]+|(?<![\w/])/(?:home|users|tmp|var|etc|mnt|root|private|opt|run|proc|dev|media|data|usr|volumes|workspace)(?:/[^\s"'<>]*)?)"""
)
_PRIVATE_LINE = re.compile(r"(?im)^[ \t]*(?:traceback \(most recent call last\):|(?:raw )?(?:command|environment|env|headers|cookies|set-cookie)[ \t]*:|at\s+\S+\s*\(|File\s+[\"']).*$")
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u202a-\u202e\u2066-\u2069\ud800-\udfff]")
_UNQUOTED_WINDOWS_PATH = re.compile(r"""(?i)(?<![\w"'])(?:[a-z]:[\\/]|\\\\)[^\r\n"']+""")
_COOKIE_HEADER = re.compile(r"(?im)^([ \t]*(?:set-)?cookie[ \t]*:[ \t]*)[^\r\n]+")


def safe_tool_error_text(text: str, *, secrets: Iterable[str] = ()) -> str:
    for secret in secrets:
        if secret:
            text = text.replace(secret, "[REDACTED]")
    text = _COOKIE_HEADER.sub(r"\1[REDACTED]", text)
    text = _SECRET_FIELD.sub(r"\1[REDACTED]", text)
    text = _BEARER.sub("Bearer [REDACTED]", text)
    text = str(redact_for_review(text))
    text = _API_KEY.sub("[REDACTED]", text)
    text = _URL_CREDENTIALS.sub(r"\1[REDACTED]@", text)
    text = _PRIVATE_LINE.sub("[REDACTED]", text)
    text = _UNQUOTED_WINDOWS_PATH.sub("[REDACTED]", text)
    text = _PATH.sub("[REDACTED]", text)
    return _CONTROL.sub("", text)[:8192]


class ToolErrorArtifactV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["tool-error"] = "tool-error"
    version: Literal[1] = 1
    source: Literal["mcp", "web", "command"]
    outcome: Literal["failed", "unknown", "not_dispatched"]
    details: list[Annotated[str, StringConstraints(min_length=1, max_length=8192)]] = Field(max_length=8)


def tool_error_artifact(
    source: Literal["mcp", "web", "command"],
    outcome: Literal["failed", "unknown", "not_dispatched"],
    texts: Iterable[str],
) -> ToolErrorArtifactV1:
    details: list[str] = []
    for text in texts:
        safe = safe_tool_error_text(text)
        if safe.strip():
            details.append(safe)
        if len(details) == 8:
            break
    return ToolErrorArtifactV1(source=source, outcome=outcome, details=details)


def tool_error_message(tool_call, category: str, diagnostic: ToolErrorArtifactV1) -> ToolMessage:
    return ToolMessage(
        content=category,
        artifact=diagnostic.model_dump(mode="json"),
        tool_call_id=tool_call["id"],
        name=tool_call["name"],
        status="error",
    )
