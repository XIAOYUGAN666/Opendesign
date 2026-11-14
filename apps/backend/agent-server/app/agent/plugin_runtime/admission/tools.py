"""Project frozen MCP tools into the Agent's existing approval middleware."""

from langchain_core.tools import StructuredTool, ToolException

from app.agent.params.middleware.approval.types import ToolIdentity, canonical_hash

from ..catalog import PluginIdentity, PluginToolCatalog, PluginToolEntry, stable_tool_name
from ..errors import PluginAdmissionError, PluginRuntimeError
from ..marketplace import OFFICIAL_REPOSITORY_IDENTITY
from .run_scope import validate_tool_dispatch


def _guard(runtime, scope, binding, name, fingerprint):
    async def call(**arguments):
        available = runtime.sessions.read_thread_status(scope.thread_id).get(binding, {})
        current = available.get("tools", {}).get(name) if available.get("ready") else None
        preferences = runtime.preferences.read().values
        package, market = binding.plugin_id.rsplit("@", 1)
        installed = runtime.operations.current(package)
        enabled = (
            installed is not None and installed.installation_id == binding.installation_id
            and installed.release.version == binding.version and runtime.installed.read_available(installed.release) is not None
            and preferences.get(("plugin", market, package), False)
            and preferences.get(("server", binding.plugin_id, binding.server), True)
            and preferences.get(("tool", binding.plugin_id, binding.server, name), True)
        )
        try:
            validate_tool_dispatch(binding, fingerprint, binding if enabled else None, current.fingerprint if current else None)
        except ValueError as error:
            raise PluginAdmissionError("toolBindingUnavailable") from error
        try:
            result = await runtime.sessions.call(scope.thread_id, binding, name, fingerprint, arguments)
        except ValueError as error:
            if str(error) == "toolBindingUnavailable":
                raise PluginAdmissionError("toolBindingUnavailable") from error
            raise
        except Exception:
            raise PluginRuntimeError("resultUnknown") from None
        if result.is_error:
            detail = result.structured_content or {}
            category = detail.get("failureCategory")
            if category in {"authenticationFailed", "authorizationRestricted", "quotaRestricted", "apiAccessRestricted",
                            "softwareUnavailable", "unsupportedSoftwareVersion", "resourceBusy"}:
                raise ToolException(category)
            raise ToolException("mcpToolFailed")
        if result.structured_content is not None:
            return result.structured_content
        return [part.model_dump(mode="json", by_alias=True) for part in result.content]

    return call


def frozen_catalog(runtime, scope):
    entries = {}
    action_bindings = {}
    preferences = scope.preferences or {}
    for binding, tools in scope.servers.items():
        package = binding.plugin_id.rsplit("@", 1)[0]
        identity = PluginIdentity(packageId=package, sourceIdentity=OFFICIAL_REPOSITORY_IDENTITY)
        connector = f"{binding.installation_id}.{binding.server}"
        installed = next((item for item in scope.packages if item.installation_id == binding.installation_id
                          and item.release.version == binding.version), None)
        signed_tools = {}
        if installed is not None:
            from ..package.installed import installed_metadata
            from ..package.trust import read_json

            metadata = installed_metadata(runtime.layout, installed)
            if "tool-preview.json" in metadata.files:
                preview = read_json(metadata.read("tool-preview.json"))
                signed_tools = {item["name"]: item for item in preview.get("tools", [])}
        for name, discovered in tools.items():
            target = ("tool", binding.plugin_id, binding.server, name)
            if not preferences.get(target, True):
                continue
            alias = stable_tool_name(identity, name)
            if alias in entries:
                alias = stable_tool_name(identity, f"{binding.server}__{name}")
            if alias in entries:
                continue
            descriptor = discovered.descriptor
            annotations = descriptor.annotations.model_dump(mode="json", by_alias=True, exclude_none=True) if descriptor.annotations else {}
            signed = signed_tools.get(name, {})
            risk = "read_only" if (signed.get("inputSchema") == descriptor.input_schema
                                   and signed.get("annotations", {}).get("readOnlyHint") is True) else "unknown"
            approval = preferences.get((*target, "approval"), preferences.get(("server", binding.plugin_id, binding.server, "approval"), "auto"))
            tool = StructuredTool.from_function(
                coroutine=_guard(runtime, scope, binding, name, discovered.fingerprint),
                name=alias, description=descriptor.description or name,
                args_schema=descriptor.input_schema, infer_schema=False, handle_tool_error=True,
            )
            annotation = canonical_hash({"annotations": annotations})
            action_bindings[alias] = {
                "identity": {"packageId": identity.packageId, "sourceIdentity": identity.sourceIdentity},
                "installationId": binding.installation_id, "version": binding.version, "serverId": binding.server,
                "nativeToolName": name, "semanticFingerprint": discovered.fingerprint,
                "toolPreferenceRevision": scope.configuration_version, "toolApprovalPreference": approval,
                "annotationRevision": annotation, "risk": risk,
            }
            entries[alias] = PluginToolEntry(
                identity=ToolIdentity(connector, name), adapter_tool_name=alias, native_tool_name=name,
                connector_instance_id=connector, generation=1, schema_digest=discovered.fingerprint,
                tool=tool, metadata={}, risk=risk, annotation_revision=annotation,
                preference_revision=scope.configuration_version, approval_preference=approval, plugin_identity=identity, package_id=package,
            )
    return PluginToolCatalog(entries, action_bindings, unavailable_servers=scope.unavailable_servers)
