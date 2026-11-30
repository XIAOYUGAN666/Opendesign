"""Project a live, Run-scoped MCP catalog and pin individually prepared calls."""

import asyncio
from collections import Counter
from dataclasses import dataclass, replace

from jsonschema_rs import ReferencingError, validator_for
from langchain_core.tools import StructuredTool

from src.agent.approvals.normalizer import ActionNormalizer
from src.agent.approvals.types import ActionNormalizationError, canonical_hash

from ..catalog import PluginIdentity, PluginToolCatalog, PluginToolEntry, stable_tool_name
from ..discovery_contract import PLUGIN_DISCOVERY_TOOL_NAME, PluginDiscoveryInput
from ..errors import PluginAdmissionError
from ..marketplace import OFFICIAL_REPOSITORY_IDENTITY, manifest_interface
from ..mcp.session_pool import ServerBinding
from ..package.installed import installed_metadata
from .tools import binding_is_current, frozen_catalog

_DISCOVERY_DESCRIPTION = (
    "Discover tools from enabled plugin connectors that are still starting. "
    "Use this when a requested task needs matching external capabilities and the "
    "tools are not visible yet. Select only relevant server IDs from the candidates. "
    "This checks readiness and lists tools; it does not operate the external software."
)
_STARTUP_GRACE_SECONDS = 1.0
_PUBLIC_FAILURES = {
    "installationUnavailable", "mcpAuthorizationRequired", "mcpConnectionFailed",
    "mcpStartupTimeout", "toolBindingUnavailable",
}


@dataclass(frozen=True, slots=True)
class _PreparedCall:
    name: str
    arguments_hash: str
    catalog: PluginToolCatalog
    binding: ServerBinding
    revision: tuple[int | None, int | None]


def _call_identity(call) -> tuple[str, str, str]:
    call_id, name, arguments = call.get("id"), call.get("name"), call.get("args")
    if not isinstance(call_id, str) or not call_id or not isinstance(name, str) or not isinstance(arguments, dict):
        raise PluginAdmissionError("toolBindingUnavailable")
    try:
        return call_id, name, canonical_hash(arguments)
    except (TypeError, ValueError):
        raise PluginAdmissionError("toolBindingUnavailable") from None


def _reject_external_schema(_uri):
    raise ValueError("External tool schema references are unavailable")


def _validate_arguments(schema, arguments):
    try:
        valid = validator_for(schema, retriever=_reject_external_schema).is_valid(arguments)
    except (ValueError, ReferencingError, TypeError):
        valid = False
    if not valid:
        raise PluginAdmissionError("ACTION_ARGUMENTS_INVALID")


class RunPluginCatalog:
    """Freeze eligible bindings, sample tool definitions per model step, pin calls for HITL."""

    tools_by_adapter_name = PluginToolCatalog().tools_by_adapter_name

    def __init__(self, runtime, scope, *, startup_grace: float = _STARTUP_GRACE_SECONDS, tool_limit=None):
        self.runtime = runtime
        self.scope = scope
        self.startup_grace = startup_grace
        self._tool_limit = tool_limit
        self._initial_model = asyncio.Lock()
        self._initial_wait_done = False
        self._discovery_deadline: float | None = None
        self._prepared: dict[str, _PreparedCall] = {}
        self._bindings = tuple(sorted(scope.allowed_bindings, key=lambda item: (item.plugin_id, item.server)))
        self._bindings_by_connector = {
            f"{item.installation_id}.{item.server}": item for item in self._bindings
        }
        self._package_counts = Counter(binding.plugin_id for binding in self._bindings)
        self.server_ids = {
            binding: "server_" + canonical_hash({"plugin": binding.plugin_id, "server": binding.server})[:16]
            for binding in self._bindings
        }
        self._server_by_id = {key: binding for binding, key in self.server_ids.items()}
        self._plugin_info = {}
        installations = {binding.installation_id for binding in self._bindings}
        for package in scope.packages:
            if package.installation_id not in installations:
                continue
            try:
                metadata = installed_metadata(runtime.layout, package)
            except (OSError, ValueError):
                # Admission metadata is optional here; a retired binding still
                # has to pass the current installation check before use.
                continue
            manifest = metadata.manifest
            label = manifest_interface(manifest).get("displayName") or package.release.package_id
            description = manifest.get("description") or ""
            self._plugin_info[package.installation_id] = (str(label)[:100], str(description)[:220])
            self._package_counts[f"{package.release.package_id}@{package.release.marketplace}"] = len(metadata.servers)
        self._discovery_handler = StructuredTool.from_function(
            name=PLUGIN_DISCOVERY_TOOL_NAME,
            description=_DISCOVERY_DESCRIPTION,
            coroutine=self._discover,
            args_schema=PluginDiscoveryInput,
        )

    @property
    def tools(self):
        return [self._discovery_handler] if self._bindings else []

    def _active_and_status(self, bindings=None):
        preferences = self.runtime.preferences.read().values
        active = {
            binding for binding in self._bindings if (bindings is None or binding in bindings)
            and binding_is_current(self.runtime, binding, preferences)
        }
        return active, self.runtime.sessions.read_thread_status(self.scope.thread_id), preferences

    def _snapshot(self, *, live_bindings=None):
        active, status, preferences = self._active_and_status(live_bindings)
        present = {}
        pending = []
        failures = []
        for binding in self._bindings:
            if binding not in active:
                continue
            state = status.get(binding, {})
            ready = state.get("ready")
            if ready:
                tools = state["tools"]
            elif state.get("error"):
                category = state["error"]
                failures.append((binding.plugin_id, binding.server, category if category in _PUBLIC_FAILURES else "mcpConnectionFailed"))
                continue
            else:
                tools = self.runtime.sessions.cached_tools(binding) if live_bindings is None else {}
            visible = {
                name: tool for name, tool in tools.items()
                if preferences.get(("tool", binding.plugin_id, binding.server, name), True)
                and (self.scope.preferences or {}).get(("tool", binding.plugin_id, binding.server, name), True)
                and self._allows(binding, name, tool.fingerprint)
            }
            if visible:
                present[binding] = visible
            elif not ready:
                pending.append(binding)
        return present, pending, tuple(failures)

    def _aliases(self, servers):
        aliases = {}
        for binding, tools in servers.items():
            package = binding.plugin_id.rsplit("@", 1)[0]
            identity = PluginIdentity(package, OFFICIAL_REPOSITORY_IDENTITY)
            for name in tools:
                server = binding.server if self._package_counts[binding.plugin_id] > 1 else None
                aliases[binding, name] = stable_tool_name(identity, name, server=server)
        return aliases

    async def model_catalog(self) -> PluginToolCatalog:
        async with self._initial_model:
            if not self._initial_wait_done:
                _, pending, _ = self._snapshot()
                if pending and self.startup_grace > 0:
                    await self.runtime.sessions.wait_for(
                        self.scope.thread_id, set(pending), timeout=self.startup_grace,
                    )
                self._initial_wait_done = True
        present, _, failures = self._snapshot()
        return self._model_view(present, failures)

    async def catalog_for_role(self, role) -> PluginToolCatalog:
        servers = {tool.server for tool in role.definition.tools}
        bindings = {
            binding for binding in self._bindings if binding.plugin_id == role.plugin_id
            and binding.installation_id == role.installation_id and binding.server in servers
        }
        present, pending, failures = self._snapshot(live_bindings=bindings)
        if pending:
            await self.runtime.sessions.wait_for(self.scope.thread_id, set(pending))
            present, _, failures = self._snapshot(live_bindings=bindings)
        return self._model_view(present, failures)

    def _model_view(self, present, failures) -> PluginToolCatalog:
        view = frozen_catalog(
            self.runtime, replace(self.scope, servers=present), aliases=self._aliases(present),
            discovery_only=True,
        )
        return replace(view, server_failures=failures)

    @property
    def discovery_tool(self):
        if self._tool_limit is not None:
            return None
        _, pending, _ = self._snapshot()
        if not pending:
            return None
        candidates = []
        for binding in pending:
            label, description = self._plugin_info.get(
                binding.installation_id, (binding.plugin_id.rsplit("@", 1)[0], ""),
            )
            candidates.append(f"- {self.server_ids[binding]} — {label} / {binding.server}. {description}".strip())
        return self._discovery_handler.model_copy(update={
            "description": f"{_DISCOVERY_DESCRIPTION}\nPending connectors:\n" + "\n".join(candidates),
        })

    async def _discover(self, server_ids: list[str]) -> dict:
        active, _, _ = self._active_and_status()
        selected = {key: self._server_by_id.get(key) for key in server_ids}
        eligible = {binding for binding in selected.values() if binding in active}
        loop = asyncio.get_running_loop()
        if self._discovery_deadline is None:
            self._discovery_deadline = loop.time() + self.runtime.sessions.timeout
        remaining = self._discovery_deadline - loop.time()
        if eligible and remaining > 0:
            await self.runtime.sessions.wait_for(self.scope.thread_id, eligible, timeout=remaining)
        active, status, _ = self._active_and_status()
        servers = []
        for key, binding in selected.items():
            state = status.get(binding, {}) if binding in active else {}
            category = state.get("error")
            if binding not in active:
                result = "unavailable"
            elif state.get("ready"):
                result = "ready"
            else:
                result = category if category in _PUBLIC_FAILURES else "mcpStartupTimeout"
            servers.append({"id": key, "status": result})
        return {"servers": servers}

    def _live(self, tool: PluginToolEntry, binding: ServerBinding):
        preferences = self.runtime.preferences.read().values
        state = self.runtime.sessions.read_thread_status(self.scope.thread_id).get(binding, {})
        current = state.get("tools", {}).get(tool.native_tool_name) if state.get("ready") else None
        if not binding_is_current(self.runtime, binding, preferences) or not preferences.get(
            ("tool", binding.plugin_id, binding.server, tool.native_tool_name), True,
        ) or not self._allows(binding, tool.native_tool_name, tool.schema_digest):
            raise PluginAdmissionError("toolBindingUnavailable")
        if current is None:
            category = state.get("error")
            if category not in _PUBLIC_FAILURES:
                category = "toolBindingUnavailable" if state.get("ready") else "mcpStartupTimeout"
            raise PluginAdmissionError(category)
        if current.fingerprint != tool.schema_digest:
            raise PluginAdmissionError("toolBindingUnavailable")
        return current, state

    def _allows(self, binding, native_name, schema_digest):
        return self._tool_limit is None or self._tool_limit.get(
            (f"{binding.installation_id}.{binding.server}", native_name)
        ) == schema_digest

    async def prepare_call(
        self, tool_call, advertised_catalog: PluginToolCatalog, *, checkpointed_action=None,
    ) -> PluginToolCatalog:
        call_id, alias, arguments = _call_identity(tool_call)
        tool = advertised_catalog.tools_by_adapter_name.get(alias)
        if tool is None:
            raise PluginAdmissionError("toolBindingUnavailable")
        binding = self._bindings_by_connector.get(tool.connector_instance_id)
        if binding is None:
            raise PluginAdmissionError("toolBindingUnavailable")
        active, status, _ = self._active_and_status()
        state = status.get(binding, {})
        if binding in active and not (state.get("ready") or state.get("error")):
            await self.runtime.sessions.wait_for(self.scope.thread_id, {binding})
        current, state = self._live(tool, binding)
        _validate_arguments(current.descriptor.input_schema, tool_call["args"])
        registry = frozen_catalog(
            self.runtime, replace(self.scope, servers={binding: {tool.native_tool_name: current}}),
            aliases={(binding, tool.native_tool_name): alias}, live_status={binding: state},
        )
        if checkpointed_action is not None:
            normalized = ActionNormalizer().normalize(tool_call, mcp_registry=registry)
            if normalized.storage_value() != checkpointed_action:
                raise PluginAdmissionError("toolBindingUnavailable")
        prior = self._prepared.get(call_id)
        if prior is not None:
            if (prior.name, prior.arguments_hash) != (alias, arguments) or (
                prior.catalog.action_bindings.get(alias) != registry.action_bindings.get(alias)
                or self._revision(state) != prior.revision
            ):
                raise PluginAdmissionError("toolBindingUnavailable")
            return prior.catalog
        self._prepared[call_id] = _PreparedCall(alias, arguments, registry, binding, self._revision(state))
        return registry

    async def restore_approval_calls(self, snapshot) -> None:
        """Prepare only current checkpoint calls whose live authority still matches."""
        calls = next((
            message["tool_calls"] for message in reversed(snapshot.messages)
            if message.get("type") == "ai" and message.get("tool_calls")
        ), ())
        advertised = await self.model_catalog()
        for call in calls:
            actions = [
                item["action"] for item in (*snapshot.pending_actions, *snapshot.permission_evaluations)
                if item.get("toolCallId") == call.get("id")
                and isinstance(item.get("action"), dict) and item["action"].get("kind") == "mcp"
            ]
            if not actions or any(action != actions[0] for action in actions[1:]):
                continue
            try:
                await self.prepare_call(call, advertised, checkpointed_action=actions[0])
            except (PluginAdmissionError, ActionNormalizationError):
                # Keep rejection usable. An approval cannot dispatch a call
                # whose checkpoint authority cannot be prepared again.
                continue

    def prepared_catalog(self, tool_call) -> PluginToolCatalog:
        call_id, alias, arguments = _call_identity(tool_call)
        found = self._prepared.get(call_id)
        if found is None or (found.name, found.arguments_hash) != (alias, arguments):
            raise PluginAdmissionError("toolBindingUnavailable")
        return found.catalog

    @staticmethod
    def _revision(state) -> tuple[int | None, int | None]:
        return state.get("generation"), state.get("catalogRevision")

    def validate_prepared(self, tool_call) -> PluginToolCatalog:
        registry = self.prepared_catalog(tool_call)
        prepared = self._prepared[tool_call["id"]]
        _, state = self._live(registry.tools_by_adapter_name[prepared.name], prepared.binding)
        if self._revision(state) != prepared.revision:
            raise PluginAdmissionError("toolBindingUnavailable")
        return registry

    def display_entry(self, tool_call):
        try:
            return self.prepared_catalog(tool_call).tools_by_adapter_name.get(tool_call.get("name"))
        except PluginAdmissionError:
            return None
