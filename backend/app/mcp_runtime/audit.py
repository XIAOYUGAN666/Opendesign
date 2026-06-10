from __future__ import annotations

import json
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_MAX_SUMMARY_CHARS = 2000
_TRUNCATED_SUFFIX = "... [truncated]"
_SECRET_KEY_NAMES = {
    "apikey",
    "authorization",
    "auth",
    "token",
    "accesstoken",
    "refreshtoken",
    "secret",
    "password",
    "clientsecret",
    "xapikey",
}
_SECRET_KEY_FRAGMENTS = {
    "apikey",
    "authorization",
    "auth",
    "token",
    "accesstoken",
    "refreshtoken",
    "secret",
    "password",
    "clientsecret",
    "xapikey",
}
_SECRET_KEY_PATTERN = (
    r"access[_-]?token|refresh[_-]?token|client[_-]?secret|"
    r"api[_-]?key|x-api-key|authorization|auth|token|secret|password"
)
_SECRET_ASSIGNMENT_RE = re.compile(
    rf"(?i)\b({_SECRET_KEY_PATTERN})(\s*[:=]\s*)([^\s,;&]+)"
)
_JSON_SECRET_RE = re.compile(
    rf"(?i)([\"'](?:{_SECRET_KEY_PATTERN})[\"']\s*:\s*[\"'])(.*?)([\"'])"
)
_AUTH_SCHEME_ASSIGNMENT_RE = re.compile(
    r"(?i)\b(authorization)(\s*[:=]\s*)(Bearer|Basic|Token)\s+([^\s,;&]+)"
)
_BEARER_RE = re.compile(r"(?i)\bBearer\s+([A-Za-z0-9._~+/=-]+)")


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _json_dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)


def _normalized_key(key: object) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(key).lower())


def _is_secret_key(key: object) -> bool:
    normalized = _normalized_key(key)
    return normalized in _SECRET_KEY_NAMES or any(
        fragment in normalized for fragment in _SECRET_KEY_FRAGMENTS
    )


def _redact_string(value: str) -> str:
    redacted = _JSON_SECRET_RE.sub(r"\1***\3", value)
    redacted = _AUTH_SCHEME_ASSIGNMENT_RE.sub(r"\1\2\3 ***", redacted)
    redacted = _BEARER_RE.sub("Bearer ***", redacted)
    return _SECRET_ASSIGNMENT_RE.sub(r"\1\2***", redacted)


def _redact(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            key: "***" if _is_secret_key(key) else _redact(entry)
            for key, entry in value.items()
        }
    if isinstance(value, list):
        return [_redact(entry) for entry in value]
    if isinstance(value, tuple):
        return [_redact(entry) for entry in value]
    if isinstance(value, str):
        return _redact_string(value)
    return value


def _truncate_json_text(text: str, max_chars: int) -> str:
    wrapper_overhead = len(_json_dumps({"preview": "", "truncated": True}))
    preview_chars = max(0, max_chars - wrapper_overhead)
    summary = _json_dumps({"preview": text[:preview_chars], "truncated": True})
    while len(summary) > max_chars and preview_chars > 0:
        preview_chars = max(0, preview_chars - (len(summary) - max_chars))
        summary = _json_dumps({"preview": text[:preview_chars], "truncated": True})
    return summary


def _summarize_json(value: Any, *, max_chars: int = _MAX_SUMMARY_CHARS) -> str:
    if max_chars <= 0:
        return ""
    text = _json_dumps(_redact(value))
    if len(text) <= max_chars:
        return text
    return _truncate_json_text(text, max_chars)


def _summarize_error(error: Any, *, max_chars: int = _MAX_SUMMARY_CHARS) -> str:
    if max_chars <= 0:
        return ""
    text = _redact_string(str(error))
    if len(text) <= max_chars:
        return text
    suffix = _TRUNCATED_SUFFIX if max_chars > len(_TRUNCATED_SUFFIX) else ""
    return f"{text[: max_chars - len(suffix)]}{suffix}"


def _validate_call_id(call_id: object) -> str:
    if not isinstance(call_id, str) or not call_id.strip():
        raise ValueError("call_id must be a non-empty string")
    return call_id


class McpAuditStore:
    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self._ensure_schema()

    def _connect(self) -> sqlite3.Connection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.db_path, timeout=30)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout = 5000")
        connection.execute("PRAGMA journal_mode = WAL")
        return connection

    def _ensure_schema(self) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS mcp_tool_audit (
                    call_id TEXT NOT NULL PRIMARY KEY CHECK(length(call_id) > 0),
                    thread_id TEXT,
                    run_id TEXT,
                    connector_id TEXT NOT NULL,
                    tool_name TEXT NOT NULL,
                    canonical_name TEXT NOT NULL,
                    profile TEXT,
                    risk_level TEXT NOT NULL,
                    args_json TEXT NOT NULL,
                    approval_status TEXT NOT NULL,
                    status TEXT NOT NULL,
                    output_json TEXT,
                    error TEXT,
                    duration_ms INTEGER,
                    started_at TEXT NOT NULL,
                    finished_at TEXT
                )
                """
            )

    def record_started(
        self,
        *,
        thread_id: str | None,
        run_id: str | None,
        call_id: str,
        connector_id: str,
        tool_name: str,
        canonical_name: str,
        profile: str | None,
        risk_level: str,
        args: Any,
        approval_status: str,
    ) -> None:
        call_id = _validate_call_id(call_id)
        timestamp = _utc_now()
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO mcp_tool_audit
                    (call_id, thread_id, run_id, connector_id, tool_name,
                     canonical_name, profile, risk_level, args_json,
                     approval_status, status, output_json, error, duration_ms,
                     started_at, finished_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    call_id,
                    thread_id,
                    run_id,
                    connector_id,
                    tool_name,
                    canonical_name,
                    profile,
                    risk_level,
                    _summarize_json(args),
                    approval_status,
                    "started",
                    None,
                    None,
                    None,
                    timestamp,
                    None,
                ),
            )

    def record_finished(self, call_id: str, output: Any, duration_ms: int) -> None:
        call_id = _validate_call_id(call_id)
        self._update(
            call_id,
            status="finished",
            output_json=_summarize_json(output),
            error=None,
            duration_ms=duration_ms,
            finished_at=_utc_now(),
        )

    def record_error(self, call_id: str, error: str, duration_ms: int) -> None:
        call_id = _validate_call_id(call_id)
        self._update(
            call_id,
            status="error",
            output_json=None,
            error=_summarize_error(error),
            duration_ms=duration_ms,
            finished_at=_utc_now(),
        )

    def _update(self, call_id: str, **updates: Any) -> None:
        call_id = _validate_call_id(call_id)
        allowed = {"status", "output_json", "error", "duration_ms", "finished_at"}
        assignments = [f"{key} = ?" for key in updates if key in allowed]
        values = [updates[key] for key in updates if key in allowed]
        values.append(call_id)
        with self._connect() as connection:
            cursor = connection.execute(
                f"UPDATE mcp_tool_audit SET {', '.join(assignments)} WHERE call_id = ?",
                values,
            )
            if cursor.rowcount == 0:
                raise KeyError(call_id)

    def query(self, thread_id: str | None = None, limit: int = 100) -> list[dict[str, Any]]:
        sql = "SELECT * FROM mcp_tool_audit"
        params: list[Any] = []
        if thread_id is not None:
            sql += " WHERE thread_id = ?"
            params.append(thread_id)
        sql += " ORDER BY COALESCE(finished_at, started_at) DESC, rowid DESC LIMIT ?"
        params.append(max(0, int(limit)))
        with self._connect() as connection:
            rows = connection.execute(sql, params).fetchall()
        return [dict(row) for row in rows]
