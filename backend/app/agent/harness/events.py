from __future__ import annotations

import re
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any, Literal, TypedDict, overload
from uuid import uuid4

HARNESS_EVENT_SCHEMA_VERSION = "2026-06-10.v1"
SECRET_KEY_TOKENS = {"authorization", "auth", "password", "secret"}
SECRET_KEY_EXACT_TOKENS = {"token"}
SECRET_KEY_COMPACT_TOKENS = {"apikey", "xapikey"}
SECRET_KEY_TOKEN_SUFFIXES = (
    ("token",),
    ("api", "key"),
    ("x", "api", "key"),
    ("access", "token"),
    ("refresh", "token"),
    ("client", "secret"),
)
MAX_PREVIEW_CHARS = 512
MAX_STRING_CHARS = 256
MAX_TEXT_INSPECT_CHARS = MAX_STRING_CHARS * 4
MAX_MAPPING_ENTRIES = 50
MAX_SEQUENCE_ITEMS = 50
MAX_SANITIZE_DEPTH = 6
MAX_SANITIZE_NODES = 600
TRUNCATED_TEXT = "<truncated>"
TRUNCATED_PREVIEW_SUFFIX = "... [truncated]"
JSON_SECRET_PATTERN = re.compile(
    r"(?P<prefix>(?P<key_quote>[\"'])(?P<key>[^\"'\r\n{}\[\]:,]+)"
    r"(?P=key_quote)\s*:\s*(?P<value_quote>[\"']))(?P<value>.*?)"
    r"(?P<suffix>(?P=value_quote))"
)
JSON_SECRET_UNTERMINATED_PATTERN = re.compile(
    r"(?P<prefix>(?P<key_quote>[\"'])(?P<key>[^\"'\r\n{}\[\]:,]+)"
    r"(?P=key_quote)\s*:\s*(?P<value_quote>[\"']))"
    r"(?P<value>[^\"'\r\n}\]]*)"
)
SECRET_ASSIGNMENT_PATTERN = re.compile(
    r"\b(?P<key>[0-9A-Za-z][0-9A-Za-z_-]*)(?P<separator>\s*[:=]\s*)"
    r"(?P<value>[^\r\n,;&}\]]*?)"
    r"(?=$|[\r\n,;&}\]]|\s+[0-9A-Za-z][0-9A-Za-z_-]*\s*[:=])"
)
AUTH_ASSIGNMENT_PATTERN = re.compile(
    r"\b(authorization)(\s*[:=]\s*)([^\r\n,;&}\]]+)",
    re.IGNORECASE,
)
AUTH_TEXT_PATTERN = re.compile(
    r"\b(?:authorization\s*:\s*)?(?:bearer|basic)\s+[^\s,'\"}\]]+",
    re.IGNORECASE,
)
AUTH_TOKEN_PATTERN = re.compile(
    r"\b(?:bearer|basic)\s+[^\s,'\"}\]]+",
    re.IGNORECASE,
)
BARE_SECRET_TOKEN_PATTERN = re.compile(
    r"(?<![0-9A-Za-z_-])(?:"
    r"sk-(?:live|test|proj)-[0-9A-Za-z_-]{6,}|"
    r"ghp_[0-9A-Za-z_]{6,}|"
    r"xox[baprs]-[0-9A-Za-z-]{6,}|"
    r"AIza[0-9A-Za-z_-]{6,}"
    r")(?![0-9A-Za-z_-])"
)

HarnessEventStatus = Literal["started", "success", "error", "skipped"]


class HarnessEvent(TypedDict, total=False):
    event_id: str
    event_type: str
    schema_version: str
    timestamp: str
    thread_id: str
    run_id: str
    graph_id: str
    node_name: str | None
    middleware: str | None
    sequence: int
    parent_event_id: str | None
    status: str
    duration_ms: int | None
    input_summary: dict[str, Any]
    output_summary: dict[str, Any]
    error: dict[str, Any] | None
    recovery: dict[str, Any] | None
    state_diff: dict[str, Any] | None
    metadata: dict[str, Any]


class _SanitizeBudget:
    def __init__(self, max_nodes: int) -> None:
        self.remaining = max_nodes

    @property
    def exhausted(self) -> bool:
        return self.remaining <= 0

    def consume(self) -> bool:
        if self.exhausted:
            return False
        self.remaining -= 1
        return True


def utc_now_iso() -> str:
    return datetime.now(UTC).isoformat()


def _normalize_key(key: object) -> str:
    return re.sub(r"[^0-9A-Za-z]", "", str(key)).lower()


def _key_tokens(key: object) -> list[str]:
    key_text = str(key)
    tokenized = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", key_text)
    return [
        token.lower()
        for token in re.split(r"[^0-9A-Za-z]+", tokenized)
        if token
    ]


def _is_secret_key(key: object) -> bool:
    tokens = _key_tokens(key)
    if len(tokens) == 1 and tokens[0] in SECRET_KEY_EXACT_TOKENS:
        return True

    if any(token in SECRET_KEY_TOKENS for token in tokens):
        return True

    if any(token in SECRET_KEY_COMPACT_TOKENS for token in tokens):
        return True

    for suffix in SECRET_KEY_TOKEN_SUFFIXES:
        if len(tokens) >= len(suffix) and tuple(tokens[-len(suffix) :]) == suffix:
            return True

    return _normalize_key(key) in SECRET_KEY_COMPACT_TOKENS


def _truncation_marker() -> dict[str, bool]:
    return {"_truncated": True}


def _is_truncation_marker(value: object) -> bool:
    return isinstance(value, Mapping) and value == _truncation_marker()


def _truncate_string(value: str, max_string_chars: int | None) -> tuple[str, bool]:
    if max_string_chars is None or len(value) <= max_string_chars:
        return value, False
    if max_string_chars <= len(TRUNCATED_TEXT):
        return TRUNCATED_TEXT[:max_string_chars], True
    return value[: max_string_chars - len(TRUNCATED_TEXT)] + TRUNCATED_TEXT, True


def _redact_secret_text(value: str) -> str:
    redacted = JSON_SECRET_PATTERN.sub(_redact_json_secret_match, value)
    redacted = JSON_SECRET_UNTERMINATED_PATTERN.sub(
        _redact_json_secret_match,
        redacted,
    )
    if AUTH_TEXT_PATTERN.fullmatch(redacted.strip()):
        return "<redacted>"
    redacted = AUTH_ASSIGNMENT_PATTERN.sub(r"\1\2<redacted>", redacted)
    redacted = AUTH_TOKEN_PATTERN.sub("<redacted>", redacted)
    redacted = SECRET_ASSIGNMENT_PATTERN.sub(
        _redact_assignment_secret_match,
        redacted,
    )
    return BARE_SECRET_TOKEN_PATTERN.sub("<redacted>", redacted)


def _redact_json_secret_match(match: re.Match[str]) -> str:
    if not _is_secret_key(match.group("key")):
        return match.group(0)
    suffix = match.groupdict().get("suffix") or ""
    return f"{match.group('prefix')}<redacted>{suffix}"


def _redact_assignment_secret_match(match: re.Match[str]) -> str:
    if not _is_secret_key(match.group("key")):
        return match.group(0)
    return f"{match.group('key')}{match.group('separator')}<redacted>"


def _text_inspect_limit(max_string_chars: int | None) -> int:
    if max_string_chars is None:
        return MAX_TEXT_INSPECT_CHARS
    return max(max_string_chars * 4, max_string_chars, len(TRUNCATED_TEXT))


def _sanitize_string(value: str, max_string_chars: int | None) -> tuple[str, bool]:
    inspect_limit = _text_inspect_limit(max_string_chars)
    inspect_value = value[:inspect_limit]
    inspect_truncated = len(value) > len(inspect_value)
    redacted = _redact_secret_text(inspect_value)
    bounded, output_truncated = _truncate_string(redacted, max_string_chars)
    return bounded, inspect_truncated or output_truncated


def _sanitize_mapping_key(
    key: object, max_string_chars: int | None
) -> tuple[str, bool]:
    if isinstance(key, bytes):
        return _sanitize_bytes(key, max_string_chars)
    return _sanitize_string(str(key), max_string_chars)


def _secret_key_classification_key(key: object, sanitized_key_text: str) -> object:
    if isinstance(key, bytes):
        try:
            return bytes(key).decode("utf-8")
        except UnicodeDecodeError:
            return key
    return sanitized_key_text


def _sanitize_bytes(value: bytes, max_string_chars: int | None) -> tuple[str, bool]:
    inspect_limit = _text_inspect_limit(max_string_chars)
    inspect_value = bytes(value[:inspect_limit])
    inspect_truncated = len(value) > len(inspect_value)
    try:
        decoded = inspect_value.decode("utf-8")
    except UnicodeDecodeError:
        decoded = None
    is_redacted = decoded is not None and _redact_secret_text(decoded) != decoded
    markers = []
    if is_redacted:
        markers.append("<redacted>")
    if inspect_truncated:
        markers.append(TRUNCATED_TEXT)
    suffix = f" {' '.join(markers)}" if markers else ""
    return f"<bytes len={len(value)}{suffix}>", inspect_truncated


def _bounded_sanitize(
    value: Any,
    *,
    max_depth: int = MAX_SANITIZE_DEPTH,
    max_mapping_entries: int = MAX_MAPPING_ENTRIES,
    max_sequence_items: int = MAX_SEQUENCE_ITEMS,
    max_nodes: int = MAX_SANITIZE_NODES,
    max_string_chars: int | None = MAX_STRING_CHARS,
    _depth: int = 0,
    _budget: _SanitizeBudget | None = None,
) -> tuple[Any, bool]:
    if _budget is None:
        _budget = _SanitizeBudget(max_nodes)

    if not _budget.consume():
        return _truncation_marker(), True

    if _depth >= max_depth:
        return _truncation_marker(), True

    if isinstance(value, Mapping):
        sanitized: dict[str, Any] = {}
        truncated = False
        for index, (key, item) in enumerate(value.items()):
            if index >= max_mapping_entries:
                sanitized["_truncated"] = True
                truncated = True
                break

            if not _budget.consume():
                sanitized["_truncated"] = True
                truncated = True
                break

            key_text, key_truncated = _sanitize_mapping_key(key, max_string_chars)
            truncated = truncated or key_truncated
            classification_key = _secret_key_classification_key(key, key_text)
            if _is_secret_key(classification_key):
                if not _budget.consume():
                    sanitized["_truncated"] = True
                    truncated = True
                    break
                sanitized[key_text] = "<redacted>"
                continue

            sanitized_item, item_truncated = _bounded_sanitize(
                item,
                max_depth=max_depth,
                max_mapping_entries=max_mapping_entries,
                max_sequence_items=max_sequence_items,
                max_nodes=max_nodes,
                max_string_chars=max_string_chars,
                _depth=_depth + 1,
                _budget=_budget,
            )
            sanitized[key_text] = sanitized_item
            truncated = truncated or item_truncated
            if _budget.exhausted:
                sanitized["_truncated"] = True
                truncated = True
                break
        return sanitized, truncated

    if isinstance(value, (list, tuple, set)):
        sanitized_items: list[Any] = []
        truncated = False
        for index, item in enumerate(value):
            if index >= max_sequence_items:
                sanitized_items.append(_truncation_marker())
                truncated = True
                break

            sanitized_item, item_truncated = _bounded_sanitize(
                item,
                max_depth=max_depth,
                max_mapping_entries=max_mapping_entries,
                max_sequence_items=max_sequence_items,
                max_nodes=max_nodes,
                max_string_chars=max_string_chars,
                _depth=_depth + 1,
                _budget=_budget,
            )
            sanitized_items.append(sanitized_item)
            truncated = truncated or item_truncated
            if _budget.exhausted:
                if index + 1 < len(value):
                    truncated = True
                    if not _is_truncation_marker(sanitized_item):
                        sanitized_items.append(_truncation_marker())
                break

        if isinstance(value, tuple):
            return tuple(sanitized_items), truncated
        return sanitized_items, truncated

    if isinstance(value, str):
        return _sanitize_string(value, max_string_chars)

    if isinstance(value, bytes):
        return _sanitize_bytes(value, max_string_chars)

    if value is None or isinstance(value, (bool, int, float)):
        return value, False

    return f"<{type(value).__name__}>", False


def redact_mapping(value: dict[str, Any]) -> dict[str, Any]:
    sanitized, _ = _bounded_sanitize(value)
    return sanitized


def _summarize_mapping(value: dict[str, Any] | None) -> dict[str, Any]:
    sanitized, _ = _bounded_sanitize(value or {})
    return sanitized


def _summarize_event_metadata(
    metadata: dict[str, Any] | None,
    *,
    kernel_mode: str,
) -> dict[str, Any]:
    sanitized_metadata, _ = _bounded_sanitize(metadata or {})
    sanitized_metadata.pop("kernel_mode", None)
    sanitized_kernel_mode, _ = _bounded_sanitize(kernel_mode)
    sanitized_metadata["kernel_mode"] = sanitized_kernel_mode
    return sanitized_metadata


@overload
def _sanitize_envelope_text(value: str) -> str: ...


@overload
def _sanitize_envelope_text(value: None) -> None: ...


def _sanitize_envelope_text(value: str | None) -> str | None:
    if value is None:
        return None
    sanitized, _ = _sanitize_string(value, MAX_STRING_CHARS)
    return sanitized


def _preview_text(text: str) -> str:
    if len(text) <= MAX_PREVIEW_CHARS:
        return text
    return (
        text[: MAX_PREVIEW_CHARS - len(TRUNCATED_PREVIEW_SUFFIX)]
        + TRUNCATED_PREVIEW_SUFFIX
    )


def summarize_value(value: Any) -> dict[str, Any]:
    sanitized, sanitizer_truncated = _bounded_sanitize(value)
    text = repr(sanitized)
    preview_truncated = len(text) > MAX_PREVIEW_CHARS
    return {
        "type": "none" if value is None else type(value).__name__,
        "size": len(text),
        "truncated": sanitizer_truncated or preview_truncated,
        "preview": _preview_text(text),
    }


class HarnessEventBuilder:
    def __init__(
        self,
        *,
        thread_id: str,
        run_id: str,
        graph_id: str,
        kernel_mode: str,
    ) -> None:
        self._thread_id = _sanitize_envelope_text(thread_id)
        self._run_id = _sanitize_envelope_text(run_id)
        self._graph_id = _sanitize_envelope_text(graph_id)
        self._kernel_mode = kernel_mode
        self._sequence = 0
        self._last_event_id: str | None = None

    def build(
        self,
        event_type: str,
        *,
        node_name: str | None = None,
        middleware: str | None = None,
        status: HarnessEventStatus | str = "success",
        duration_ms: int | None = None,
        input_summary: dict[str, Any] | None = None,
        output_summary: dict[str, Any] | None = None,
        error: dict[str, Any] | None = None,
        recovery: dict[str, Any] | None = None,
        state_diff: dict[str, Any] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> HarnessEvent:
        self._sequence += 1
        event_id = f"hev_{uuid4().hex}"
        event: HarnessEvent = {
            "event_id": event_id,
            "event_type": _sanitize_envelope_text(event_type),
            "schema_version": HARNESS_EVENT_SCHEMA_VERSION,
            "timestamp": utc_now_iso(),
            "thread_id": self._thread_id,
            "run_id": self._run_id,
            "graph_id": self._graph_id,
            "node_name": _sanitize_envelope_text(node_name),
            "middleware": _sanitize_envelope_text(middleware),
            "sequence": self._sequence,
            "parent_event_id": self._last_event_id,
            "status": _sanitize_envelope_text(str(status)),
            "duration_ms": duration_ms,
            "input_summary": _summarize_mapping(input_summary),
            "output_summary": _summarize_mapping(output_summary),
            "error": _summarize_mapping(error) if error else None,
            "recovery": _summarize_mapping(recovery) if recovery else None,
            "state_diff": _summarize_mapping(state_diff) if state_diff else None,
            "metadata": _summarize_event_metadata(
                metadata,
                kernel_mode=self._kernel_mode,
            ),
        }
        self._last_event_id = event_id
        return event
