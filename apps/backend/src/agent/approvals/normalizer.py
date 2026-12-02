from __future__ import annotations

import hashlib
from collections.abc import Mapping
from pathlib import PureWindowsPath
from typing import Protocol

from pydantic import ValidationError

from src.agent.approvals.types import (
    ActionNormalizationError,
    NormalizedAction,
    ToolIdentity,
    canonical_hash,
)
from src.agent.plugins.discovery_contract import (
    PLUGIN_DISCOVERY_TOOL_NAME,
    PluginDiscoveryInput,
)
from src.agent.subagents.collaboration.tasks import (
    COLLABORATION_TOOL_NAMES,
    KNOWLEDGE_TASK_TOOL_NAMES,
)
from src.agent.tools.request_permissions import (
    EXECUTE_OUTSIDE_SANDBOX,
    REQUEST_PERMISSIONS,
    PermissionRequestArgs,
)
from src.agent.tools.schemas import WebFetchInput, WebSearchInput
from src.agent.tools.user_input_contract import USER_INPUT_TOOLS, UserInputArgs

_READ_MOUNTS = ("/workspace", "/skills", "/memories", "/attachments")
_READ_ONLY_COMMANDS = frozenset(
    {
        "pwd",
        "git status --short",
        "git diff --stat",
        "python --version",
        "python3 --version",
        "node --version",
    }
)


class RegisteredMCPTool(Protocol):
    identity: ToolIdentity
    adapter_tool_name: str
    annotation_revision: str
    risk: str


class MCPRegistry(Protocol):
    tools_by_adapter_name: Mapping[str, RegisteredMCPTool]


def _sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _strict_args(
    value: object, *, required: set[str], optional: set[str]
) -> dict[str, object]:
    if not isinstance(value, dict) or not all(isinstance(key, str) for key in value):
        raise ActionNormalizationError("ACTION_ARGUMENTS_INVALID")
    keys = set(value)
    if not required <= keys or not keys <= required | optional:
        raise ActionNormalizationError("ACTION_ARGUMENTS_INVALID")
    return value


def _text(args: Mapping[str, object], key: str) -> str:
    value = args.get(key)
    if not isinstance(value, str) or "\x00" in value:
        raise ActionNormalizationError("ACTION_ARGUMENTS_INVALID")
    return value


def _integer(args: Mapping[str, object], key: str, *, minimum: int = 0) -> int:
    value = args.get(key)
    if not isinstance(value, int) or isinstance(value, bool) or value < minimum:
        raise ActionNormalizationError("ACTION_ARGUMENTS_INVALID")
    return value


def _path(value: str, *, writable: bool) -> str:
    if PureWindowsPath(value).is_absolute():
        return value
    if (
        not value.startswith("/")
        or "\\" in value
        or "//" in value
        or "/./" in value
        or value == "/.."
        or "/../" in value
        or value.endswith(("/.", "/.."))
    ):
        raise ActionNormalizationError("ACTION_PATH_INVALID")
    roots = ("/workspace",) if writable else _READ_MOUNTS
    if not any(value == root or value.startswith(root + "/") for root in roots):
        raise ActionNormalizationError("ACTION_PATH_INVALID")
    return value


def _action(
    *,
    kind: str,
    tool_name: str,
    payload: dict[str, object],
    risk: str,
    tool_identity: ToolIdentity | None = None,
    stable_tool_identity: Mapping[str, object] | None = None,
) -> NormalizedAction:
    hashed = {
        "schemaVersion": 1,
        "kind": kind,
        "toolName": tool_name,
        "payload": payload,
        "risk": risk,
        "toolIdentity": (
            dict(stable_tool_identity)
            if stable_tool_identity is not None
            else None
            if tool_identity is None
            else {
                "connectorInstanceId": tool_identity.connector_instance_id,
                "toolName": tool_identity.tool_name,
            }
        ),
    }
    return NormalizedAction(
        kind=kind,
        tool_name=tool_name,
        normalized_payload=payload,
        normalized_action_hash=canonical_hash(hashed),
        risk=risk,
        tool_identity=tool_identity,
    )


class ActionNormalizer:
    """Pure normalizer for every model-visible Phase 4 tool identity."""

    def normalize(
        self,
        tool_call: Mapping[str, object],
        *,
        mcp_registry: MCPRegistry | None = None,
    ) -> NormalizedAction:
        name = tool_call.get("name")
        args = tool_call.get("args")
        if not isinstance(name, str) or not name:
            raise ActionNormalizationError("ACTION_UNREGISTERED")
        if name == REQUEST_PERMISSIONS:
            try:
                permission = PermissionRequestArgs.model_validate(args)
            except ValidationError:
                raise ActionNormalizationError("ACTION_ARGUMENTS_INVALID") from None
            return _action(
                kind="permissions", tool_name=name,
                payload={"scopeHash": canonical_hash(permission.model_dump(mode="json"))},
                risk="write",
            )
        if name == PLUGIN_DISCOVERY_TOOL_NAME:
            try:
                discovery = PluginDiscoveryInput.model_validate(args)
            except ValidationError:
                raise ActionNormalizationError("ACTION_ARGUMENTS_INVALID") from None
            return _action(
                kind="internal", tool_name=name,
                payload={"serverIds": discovery.server_ids}, risk="read_only",
            )
        if name in USER_INPUT_TOOLS:
            try:
                validated = UserInputArgs.model_validate(args)
            except ValidationError:
                raise ActionNormalizationError("ACTION_ARGUMENTS_INVALID") from None
            return _action(
                kind="internal", tool_name=name,
                payload={"argumentsSha256": canonical_hash(validated.model_dump())},
                risk="read_only",
            )
        if name in KNOWLEDGE_TASK_TOOL_NAMES or name in COLLABORATION_TOOL_NAMES:
            if not isinstance(args, dict):
                raise ActionNormalizationError("ACTION_ARGUMENTS_INVALID")
            return _action(
                kind="internal", tool_name=name,
                payload={"argumentsSha256": canonical_hash(args)}, risk="read_only",
            )
        if name in {"web_search", "web_fetch"}:
            schema = WebSearchInput if name == "web_search" else WebFetchInput
            try:
                parameters = schema.model_validate(args).model_dump(exclude_none=True)
            except ValidationError as error:
                category = "url_not_allowed" if any(
                    item["loc"] == ("url",) and item["type"] == "value_error"
                    for item in error.errors()
                ) else "invalid_parameters"
                raise ActionNormalizationError(category) from None
            return _action(
                kind="web_read", tool_name=name,
                payload={"provider": "deepseek", "operation": "search" if name == "web_search" else "fetch", **parameters},
                risk="read_only",
            )
        if name == "ls":
            values = _strict_args(args, required={"path"}, optional=set())
            return _action(
                kind="file_read",
                tool_name=name,
                payload={"path": _path(_text(values, "path"), writable=False)},
                risk="read_only",
            )
        if name == "read_file":
            values = _strict_args(
                args, required={"file_path"}, optional={"offset", "limit"}
            )
            payload: dict[str, object] = {
                "filePath": _path(_text(values, "file_path"), writable=False)
            }
            if "offset" in values:
                payload["offset"] = _integer(values, "offset")
            if "limit" in values:
                payload["limit"] = _integer(values, "limit", minimum=1)
            return _action(
                kind="file_read", tool_name=name, payload=payload, risk="read_only"
            )
        if name in {"glob", "grep"}:
            optional = {"path"} if name == "glob" else {"path", "glob", "output_mode"}
            values = _strict_args(args, required={"pattern"}, optional=optional)
            path_value = values.get("path", "/workspace")
            if path_value is None:
                path_value = "/workspace"
            if not isinstance(path_value, str):
                raise ActionNormalizationError("ACTION_ARGUMENTS_INVALID")
            payload = {
                "path": _path(path_value, writable=False),
                "patternSha256": _sha256_text(_text(values, "pattern")),
            }
            if name == "grep":
                glob_value = values.get("glob")
                mode = values.get("output_mode", "files_with_matches")
                if glob_value is not None and not isinstance(glob_value, str):
                    raise ActionNormalizationError("ACTION_ARGUMENTS_INVALID")
                if mode not in {"files_with_matches", "content", "count"}:
                    raise ActionNormalizationError("ACTION_ARGUMENTS_INVALID")
                payload["globSha256"] = (
                    None if glob_value is None else _sha256_text(glob_value)
                )
                payload["outputMode"] = mode
            return _action(
                kind="file_read", tool_name=name, payload=payload, risk="read_only"
            )
        if name == "write_file":
            values = _strict_args(
                args, required={"file_path", "content"}, optional=set()
            )
            return _action(
                kind="file_write",
                tool_name=name,
                payload={
                    "filePath": _path(_text(values, "file_path"), writable=True),
                    "contentSha256": _sha256_text(_text(values, "content")),
                },
                risk="write",
            )
        if name == "edit_file":
            values = _strict_args(
                args,
                required={"file_path", "old_string", "new_string"},
                optional={"replace_all"},
            )
            replace_all = values.get("replace_all", False)
            if not isinstance(replace_all, bool):
                raise ActionNormalizationError("ACTION_ARGUMENTS_INVALID")
            return _action(
                kind="file_write",
                tool_name=name,
                payload={
                    "filePath": _path(_text(values, "file_path"), writable=True),
                    "oldStringSha256": _sha256_text(_text(values, "old_string")),
                    "newStringSha256": _sha256_text(_text(values, "new_string")),
                    "replaceAll": replace_all,
                },
                risk="write",
            )
        if name == "execute":
            values = _strict_args(args, required={"command"}, optional={"timeout"})
            timeout = values.get("timeout")
            if timeout is not None and (
                not isinstance(timeout, int) or isinstance(timeout, bool) or timeout < 0
            ):
                raise ActionNormalizationError("ACTION_ARGUMENTS_INVALID")
            command = _text(values, "command")
            return _action(
                kind="execute",
                tool_name=name,
                payload={
                    "commandSha256": _sha256_text(command),
                    "timeout": timeout,
                },
                risk="read_only" if command in _READ_ONLY_COMMANDS else "destructive",
            )
        if name == EXECUTE_OUTSIDE_SANDBOX:
            values = _strict_args(args, required={"command", "justification"}, optional=set())
            command = _text(values, "command")
            justification = _text(values, "justification")
            if not command.strip() or not justification.strip():
                raise ActionNormalizationError("ACTION_ARGUMENTS_INVALID")
            return _action(
                kind="execute", tool_name=name, risk="destructive",
                payload={
                    "commandSha256": _sha256_text(command),
                    "justificationSha256": _sha256_text(justification),
                },
            )
        if name == "write_todos":
            values = _strict_args(args, required={"todos"}, optional=set())
            todos = values["todos"]
            if not isinstance(todos, list):
                raise ActionNormalizationError("ACTION_ARGUMENTS_INVALID")
            try:
                payload = {"todosSha256": canonical_hash({"todos": todos})}
            except (TypeError, ValueError) as error:
                raise ActionNormalizationError("ACTION_ARGUMENTS_INVALID") from error
            return _action(
                kind="internal", tool_name=name, payload=payload, risk="read_only"
            )
        if name == "task":
            # Deep Agents' official TaskToolSchema has exactly these two fields.
            # Only this separately compiled, search-only child is baseline-safe;
            # the built-in general-purpose child must not inherit that permit.
            values = _strict_args(
                args, required={"description", "subagent_type"}, optional=set()
            )
            description = _text(values, "description")
            if (
                not description.strip()
                or _text(values, "subagent_type") != "knowledge-researcher"
            ):
                raise ActionNormalizationError("ACTION_ARGUMENTS_INVALID")
            return _action(
                kind="internal",
                tool_name=name,
                payload={
                    "subagentType": "knowledge-researcher",
                    "descriptionSha256": _sha256_text(description),
                },
                risk="read_only",
            )
        if mcp_registry is not None:
            entry = mcp_registry.tools_by_adapter_name.get(name)
            if entry is not None:
                if entry.adapter_tool_name != name:
                    raise ActionNormalizationError("ACTION_UNREGISTERED")
                if not isinstance(args, dict):
                    raise ActionNormalizationError("ACTION_ARGUMENTS_INVALID")
                try:
                    args_hash = canonical_hash({"args": args})
                except (TypeError, ValueError) as error:
                    raise ActionNormalizationError(
                        "ACTION_ARGUMENTS_INVALID"
                    ) from error
                binding = getattr(mcp_registry, "action_bindings", {}).get(name)
                if binding is not None:
                    return _action(
                        kind="mcp",
                        tool_name=name,
                        payload={
                            "pluginBinding": dict(binding),
                            "nativeToolName": entry.identity.tool_name,
                            "argsSha256": args_hash,
                            "annotationRevision": binding["annotationRevision"],
                            "toolApprovalPreference": binding["toolApprovalPreference"],
                        },
                        risk=binding["risk"],
                        # Keep actual routing identity for existing presentation;
                        # permits/claims hash only original stable authority.
                        tool_identity=entry.identity,
                        stable_tool_identity={
                            "identity": binding["identity"],
                            "nativeToolName": binding["nativeToolName"],
                        },
                    )
                return _action(
                    kind="mcp",
                    tool_name=name,
                    payload={
                        "connectorInstanceId": entry.identity.connector_instance_id,
                        "nativeToolName": entry.identity.tool_name,
                        "argsSha256": args_hash,
                        "annotationRevision": entry.annotation_revision,
                        **(
                            {
                                "pluginGeneration": entry.generation,
                                "toolCatalogDigest": entry.schema_digest,
                                "toolPreferenceRevision": entry.preference_revision,
                                "toolApprovalPreference": entry.approval_preference,
                            }
                            if hasattr(entry, "generation")
                            else {}
                        ),
                    },
                    risk=entry.risk,
                    tool_identity=entry.identity,
                )
        raise ActionNormalizationError("ACTION_UNREGISTERED")


def is_exact_read_only_command(command: str) -> bool:
    return command in _READ_ONLY_COMMANDS


def action_from_storage(value: object) -> NormalizedAction:
    if not isinstance(value, dict):
        raise ValueError("invalid normalized action")
    identity_value = value.get("toolIdentity")
    identity = None
    if identity_value is not None:
        if not isinstance(identity_value, dict):
            raise ValueError("invalid normalized action")
        identity = ToolIdentity(
            str(identity_value["connectorInstanceId"]), str(identity_value["toolName"])
        )
    return NormalizedAction(
        schema_version=value["schemaVersion"],
        kind=value["kind"],
        tool_name=value["toolName"],
        normalized_payload=value["normalizedPayload"],
        normalized_action_hash=value["normalizedActionHash"],
        risk=value["risk"],
        tool_identity=identity,
    )
