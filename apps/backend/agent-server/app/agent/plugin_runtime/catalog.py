from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import TYPE_CHECKING, Any

from langchain_core.tools import BaseTool

from app.agent.plugin_runtime.registry import PluginRuntimeError
from app.agent.plugin_runtime.types import PluginIdentityV2


def stable_tool_name(identity: PluginIdentityV2, native_name: str) -> str:
    """Version 1 model projection; never a native MCP routing identity."""
    namespace = identity.packageId.replace("-", "_")
    ordinary = namespace + "__" + native_name
    if (
        re.fullmatch(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*", identity.packageId)
        and re.fullmatch(r"[A-Za-z][A-Za-z0-9]*(?:_[A-Za-z0-9]+)*", native_name)
        and len(ordinary) <= 64
    ):
        return ordinary

    def stem(value: str, fallback: str) -> str:
        value = re.sub(r"_+", "_", re.sub(r"[^A-Za-z0-9_]", "_", value)).strip("_")
        if not value:
            return fallback
        return value if value[0].isascii() and value[0].isalpha() else fallback + "_" + value

    namespace = stem(identity.packageId, "plugin")[:16].rstrip("_")
    native = stem(native_name, "tool")[: 45 - len(namespace) - 2].rstrip("_")
    canonical = json.dumps(
        [identity.sourceIdentity, identity.packageId, native_name],
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    )
    suffix = hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]
    return namespace + "__" + native + "__h" + suffix


def validate_tool_aliases(
    entries: Sequence[PluginToolEntry], reserved_names: frozenset[str]
) -> None:
    seen = set(reserved_names)
    for entry in entries:
        if entry.adapter_tool_name in seen:
            raise PluginRuntimeError("toolAliasCollision")
        seen.add(entry.adapter_tool_name)

if TYPE_CHECKING:
    from app.agent.params.middleware.approval.types import ToolIdentity, ToolRisk
    from app.agent.plugin_runtime.run_scope import LogicalPluginScope


def plugin_action_binding(
    scope: LogicalPluginScope,
    native_tool_name: str,
    *,
    identity: PluginIdentityV2 | None = None,
) -> dict[str, object]:
    """Ordinary action authority comes only from the original logical scope."""
    from app.agent.params.middleware.approval.types import canonical_hash
    from app.agent.plugin_runtime.discovery import classify_risk
    matches = []
    for configuration in scope.configurations:
        resource = configuration.resource
        if identity is not None and resource.identity != identity:
            continue
        selection = configuration.selection
        for choice in selection.tools:
            if choice.nativeToolName == native_tool_name:
                if choice.permission == "disabled":
                    raise PluginRuntimeError("toolBlocked")
                publication = configuration._publication.publication
                declaration = next(tool for tool in publication.tools if tool.name == native_tool_name)
                annotations = declaration.model_dump(mode="json", by_alias=True, exclude_none=True).get("annotations", {})
                risk_annotations = (
                    declaration.annotations.model_dump(mode="json", by_alias=False, exclude_none=True)
                    if declaration.annotations is not None else {}
                )
                matches.append({
                    **resource.model_dump(mode="json"),
                    "nativeToolName": native_tool_name,
                    "semanticFingerprint": choice.semanticFingerprint,
                    "toolPreferenceRevision": selection.revision,
                    "toolApprovalPreference": "always_allow" if choice.permission == "allow" else "ask",
                    "annotationRevision": canonical_hash({"annotations": annotations}),
                    "risk": classify_risk({"mcp": {"tool": {"annotations": risk_annotations}}}),
                })
    if len(matches) != 1:
        raise PluginRuntimeError("toolIdentityMismatch")
    return matches[0]


@dataclass(frozen=True, slots=True)
class PluginToolEntry:
    identity: ToolIdentity
    adapter_tool_name: str
    native_tool_name: str
    connector_instance_id: str
    generation: int
    schema_digest: str
    tool: BaseTool
    metadata: Mapping[str, Any]
    risk: ToolRisk
    annotation_revision: str
    preference_revision: int = 1
    approval_preference: str = "ask"
    plugin_identity: PluginIdentityV2 | None = None


@dataclass(frozen=True, slots=True)
class PluginToolCatalog:
    tools_by_adapter_name: Mapping[str, PluginToolEntry] = field(default_factory=dict)
    action_bindings: Mapping[str, Mapping[str, object]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "tools_by_adapter_name",
            MappingProxyType(dict(self.tools_by_adapter_name)),
        )
        object.__setattr__(self, "action_bindings", MappingProxyType({
            name: MappingProxyType(dict(binding)) for name, binding in self.action_bindings.items()
        }))

    def for_scope(self, scope: LogicalPluginScope) -> PluginToolCatalog:
        bindings = {}
        for name, entry in self.tools_by_adapter_name.items():
            if entry.plugin_identity is None:
                continue
            binding = plugin_action_binding(scope, entry.native_tool_name, identity=entry.plugin_identity)
            if (entry.schema_digest != binding["toolCatalogDigest"]
                    or name != stable_tool_name(entry.plugin_identity, entry.native_tool_name)
                    or entry.identity.tool_name != entry.native_tool_name):
                raise PluginRuntimeError("capabilityDrift")
            bindings[name] = binding
        return PluginToolCatalog(self.tools_by_adapter_name, bindings)

    @property
    def tools(self) -> list[BaseTool]:
        return [entry.tool for entry in self.tools_by_adapter_name.values()]

    async def get_registry_for_runtime(self, runtime: Any) -> PluginToolCatalog:
        return self

    async def refresh_registry_for_runtime(self, runtime: Any) -> PluginToolCatalog:
        # The run catalog is immutable. Live admission is owned by the execution gate.
        return self
