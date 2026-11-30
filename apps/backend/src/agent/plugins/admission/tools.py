"""Project frozen MCP tools into the Agent's existing approval middleware."""

from uuid import UUID

from langchain_core.tools import StructuredTool
from mcp.shared.exceptions import MCPError
from mcp.types import TextContent

from src.agent.approvals.types import ToolIdentity, canonical_hash
from src.agent.tools.errors import tool_error_artifact, tool_error_message

from ..catalog import PluginIdentity, PluginToolCatalog, PluginToolEntry, stable_tool_name
from ..errors import McpToolFailure, McpToolOutcomeUnknown, PluginAdmissionError
from ..marketplace import OFFICIAL_REPOSITORY_IDENTITY
from ..package.trust import canonical_bytes
from .run_scope import validate_tool_dispatch


class _McpTool(StructuredTool):
    async def ainvoke(self, input, config=None, **kwargs):
        try:
            return await super().ainvoke(input, config, **kwargs)
        except McpToolFailure as error:
            if not isinstance(input, dict) or input.get("type") != "tool_call":
                raise
            return tool_error_message(input, str(error), error.diagnostic)

    async def _arun(self, *args, **arguments):
        # MCP schemas may define config or run_manager as business parameters.
        # Keeping them out of this signature prevents LangChain from replacing them.
        if self.coroutine is None:
            raise PluginAdmissionError("toolBindingUnavailable")
        return await self.coroutine(*args, **arguments)


def binding_is_current(runtime, binding, preferences) -> bool:
    package, market = binding.plugin_id.rsplit("@", 1)
    installed = runtime.operations.current(package)
    return (
        installed is not None
        and installed.installation_id == binding.installation_id
        and installed.release.version == binding.version
        and runtime.installed.read_available(installed.release) == installed
        and preferences.get(("plugin", market, package), False)
        and preferences.get(("server", binding.plugin_id, binding.server), True)
    )


async def _unprepared(**_arguments):
    raise PluginAdmissionError("toolBindingUnavailable")


def _declared_result_fields(schema: dict) -> set[str]:
    """Read root fields in declared local schema branches without resolving external refs."""
    fields: set[str] = set()
    pending = [schema]
    seen: set[int] = set()
    while pending and len(seen) < 32:
        node = pending.pop()
        if not isinstance(node, dict) or id(node) in seen:
            continue
        seen.add(id(node))
        properties = node.get("properties")
        if isinstance(properties, dict):
            fields.update(properties)
        for keyword in ("oneOf", "anyOf", "allOf"):
            branches = node.get(keyword)
            if isinstance(branches, list):
                pending.extend(branches[:32])
        ref = node.get("$ref")
        if isinstance(ref, str) and ref.startswith("#/$defs/"):
            definitions = schema.get("$defs")
            if isinstance(definitions, dict):
                pending.append(definitions.get(ref.removeprefix("#/$defs/")))
    return fields


def _rfem_execution_ids(fields: dict) -> tuple[str, ...]:
    identities = []
    for field in ("execution_id", "active_execution_id"):
        value = fields.get(field)
        if isinstance(value, str):
            try:
                identities.append(f"{field}: {UUID(value)}")
            except ValueError:
                pass
    return tuple(identities)


def _guard(runtime, scope, binding, name, fingerprint, *, live_status=None):
    rfem_execution = binding.plugin_id.startswith("dlubal-rfem@") and name in {
        "run_rfem_script", "write_rfem_model", "calculate_rfem_model", "get_rfem_execution",
    }

    async def call(**arguments):
        available = runtime.sessions.read_thread_status(scope.thread_id).get(binding, {})
        current = available.get("tools", {}).get(name) if available.get("ready") else None
        preferences = runtime.preferences.read().values
        enabled = (
            binding_is_current(runtime, binding, preferences)
            and preferences.get(("tool", binding.plugin_id, binding.server, name), True)
        )
        try:
            validate_tool_dispatch(binding, fingerprint, binding if enabled else None, current.fingerprint if current else None)
        except ValueError as error:
            raise PluginAdmissionError("toolBindingUnavailable") from error
        execution_ids = _rfem_execution_ids({"execution_id": arguments.get("execution_id")}) if rfem_execution else ()
        try:
            live_identity = {} if live_status is None else {
                "generation": live_status.get("generation"),
                "catalog_revision": live_status.get("catalogRevision"),
            }
            result = await runtime.sessions.call(
                scope.thread_id, binding, name, fingerprint, arguments, **live_identity,
            )
        except ValueError as error:
            if str(error) == "toolBindingUnavailable":
                raise PluginAdmissionError("toolBindingUnavailable") from error
            raise McpToolOutcomeUnknown(tool_error_artifact("mcp", "unknown", execution_ids)) from None
        except MCPError as error:
            raise McpToolOutcomeUnknown(tool_error_artifact(
                "mcp", "unknown", (*execution_ids, str(error.error.code), error.error.message),
            )) from None
        except (TimeoutError, ConnectionError) as error:
            raise McpToolOutcomeUnknown(tool_error_artifact(
                "mcp", "unknown", (*execution_ids, type(error).__name__),
            )) from None
        except Exception:
            raise McpToolOutcomeUnknown(tool_error_artifact("mcp", "unknown", execution_ids)) from None
        if result.is_error:
            detail = result.structured_content or {}
            category = detail.get("failureCategory")
            if not isinstance(category, str) or category not in {
                "authenticationFailed", "authorizationRestricted", "quotaRestricted",
                "apiAccessRestricted", "softwareUnavailable", "unsupportedSoftwareVersion", "resourceBusy",
            }:
                category = "mcpToolFailed"
            schema = getattr(getattr(current, "descriptor", None), "output_schema", None) or {}
            declared = _declared_result_fields(schema)
            texts = []
            if rfem_execution:
                state = detail.get("state")
                if state in ("running", "unknown", "busy", "failed", "rejected"):
                    texts.append(f"state: {state}")
                texts.extend(_rfem_execution_ids(detail))
            else:
                for block in result.content:
                    if isinstance(block, TextContent):
                        texts.append(block.text)
                    if len(texts) == 8:
                        break
            for field in ("error", "message", "details", "code", "error_code", "errorCode", "failureCategory"):
                value = detail.get(field)
                if field in declared or (rfem_execution and field == "error"):
                    if type(value) is int and field in ("code", "error_code", "errorCode"):
                        value = str(value)
                    values = value[:8] if field == "details" and isinstance(value, list) else [value]
                    texts.extend(text for text in values if isinstance(text, str) and text not in texts)
            uncertain = (rfem_execution or "state" in declared) and detail.get("state") in ("unknown", "running")
            if uncertain:
                raise McpToolOutcomeUnknown(tool_error_artifact("mcp", "unknown", texts))
            raise McpToolFailure(category, tool_error_artifact("mcp", "failed", texts))
        if result.structured_content is not None:
            return result.structured_content
        return [part.model_dump(mode="json", by_alias=True) for part in result.content]

    return call


def frozen_catalog(runtime, scope, *, aliases=None, live_status=None, discovery_only=False):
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
        if installed is not None and not discovery_only:
            from ..package.installed import installed_metadata
            from ..package.trust import read_json

            metadata = installed_metadata(runtime.layout, installed)
            if len(metadata.servers) == 1 and binding.server in metadata.servers and "tool-preview.json" in metadata.files:
                preview = read_json(metadata.read("tool-preview.json"))
                signed_tools = {item["name"]: item for item in preview.get("tools", [])}
        for name, discovered in tools.items():
            target = ("tool", binding.plugin_id, binding.server, name)
            if not preferences.get(target, True):
                continue
            alias = aliases.get((binding, name)) if aliases is not None else stable_tool_name(identity, name)
            if alias is None:
                continue
            if alias in entries:
                alias = stable_tool_name(identity, name, server=binding.server)
            if alias in entries:
                continue
            descriptor = discovered.descriptor
            description = descriptor.description or name
            optional = descriptor.input_schema.get("properties", {}).keys() - set(
                descriptor.input_schema.get("required", ())
            )
            if optional:
                description += (
                    "\nOmit optional arguments that do not apply. Do not use an empty string as a reference. "
                    "For a top-level item, omit its optional parent reference."
                )
            annotations = descriptor.annotations.model_dump(mode="json", by_alias=True, exclude_none=True) if descriptor.annotations else {}
            signed = signed_tools.get(name, {})
            risk = "read_only" if (
                canonical_bytes(signed.get("inputSchema")) == canonical_bytes(descriptor.input_schema)
                and signed.get("annotations", {}).get("readOnlyHint") is True
                and annotations.get("readOnlyHint") is True
            ) else "unknown"
            approval = preferences.get((*target, "approval"), preferences.get(("server", binding.plugin_id, binding.server, "approval"), "auto"))
            tool = _McpTool.from_function(
                coroutine=_unprepared if discovery_only else _guard(
                    runtime, scope, binding, name, discovered.fingerprint,
                    live_status=live_status.get(binding) if live_status is not None else None,
                ),
                name=alias, description=description,
                args_schema=descriptor.input_schema, infer_schema=False,
                metadata={"plugin_package_id": package},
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
                connector_instance_id=connector,
                generation=(live_status or {}).get(binding, {}).get("generation") or 1,
                schema_digest=discovered.fingerprint,
                tool=tool, metadata={"mcp": {"tool": {
                    "title": getattr(descriptor, "title", None), "annotations": annotations,
                }}}, risk=risk, annotation_revision=annotation,
                preference_revision=scope.configuration_version, approval_preference=approval, plugin_identity=identity, package_id=package,
            )
    return PluginToolCatalog(entries, action_bindings, unavailable_servers=scope.unavailable_servers)
