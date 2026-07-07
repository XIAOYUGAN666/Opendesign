# Runtime MCP Config Registry Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build Agent Server runtime MCP discovery from `apps/agent-server/.mcp.json`, remove RFEM-only tool-name logic, and scope MCP execution through a run-scoped registry.

**Architecture:** Agent Server reads a local `.mcp.json` server-connection config, validates only loopback `http`/`sse` entries, discovers tools through `langchain-mcp-adapters`, and stores discovered MCP tools in an in-memory run registry keyed by LangGraph `run_id`. Desktop/Tauri remains the only tool enable/disable control plane; Agent Server consumes only MCP `tools/list`.

**Tech Stack:** Python 3.12.10, uv, LangChain middleware, LangGraph runtime, `langchain-mcp-adapters`, FastMCP/MCP protocol, pytest.

## Global Constraints

- `apps/agent-server/.mcp.json` is local private config and must not be committed.
- `apps/agent-server/.mcp.example.json` is committed and documents the RFEM local provider.
- Agent Server reads MCP config only from `apps/agent-server/.mcp.json`.
- First version supports only `http` and `sse` transports with loopback URLs.
- First version rejects `stdio`, remote URLs, `headers`, `env`, `command`, `args`, `auth`, `oauth`, `allowedTools`, and `disabledTools`.
- Agent Server does not set `tool_name_prefix`; keep the official `MultiServerMCPClient` default.
- Desktop/Tauri visibility is the only tool-level enablement control.
- Runtime MCP tools use annotations-driven HITL approval.
- Native tools must pass through when they are not in the runtime MCP registry.
- Local MCP HTTP/SSE clients must use `trust_env=False`.

---

## File Structure

- Create `apps/agent-server/app/agent/params/middleware/runtime_mcp_config.py`
  - Owns `.mcp.json` path resolution, JSON loading, validation, mtime snapshot caching, no-proxy HTTP client factory, and `MultiServerMCPClient` config creation.
- Modify `apps/agent-server/app/agent/params/middleware/runtime_mcp.py`
  - Owns runtime MCP registry, model-call injection, tool-call scoping, and generic annotations-driven HITL.
- Modify `apps/agent-server/tests/agent/test_runtime_mcp_middleware.py`
  - Replaces RFEM-only middleware tests with config/registry-aware middleware tests.
- Modify `apps/agent-server/tests/agent/test_mcp.py`
  - Replaces fixed endpoint test with `.mcp.example.json` and local config behavior tests.
- Create `apps/agent-server/tests/agent/test_runtime_mcp_config.py`
  - Covers config loader validation, unsupported fields, loopback rules, mtime caching, and client config construction.
- Create `apps/agent-server/.mcp.example.json`
  - RFEM example config with only `type` and `url`.
- Modify `.gitignore`
  - Ignore `.mcp.json` while leaving `.mcp.example.json` trackable.
- Modify current-state docs:
  - `docs/architecture/windows-desktop-agent-core-loop.md`
  - `docs/architecture/agent-server-architecture.md`
  - `docs/current-architecture.md`
  - `docs/DEVELOPMENT_TESTING.md`

---

### Task 1: Add Agent Server MCP Config Loader

**Files:**
- Create: `apps/agent-server/app/agent/params/middleware/runtime_mcp_config.py`
- Create: `apps/agent-server/tests/agent/test_runtime_mcp_config.py`
- Create: `apps/agent-server/.mcp.example.json`
- Modify: `.gitignore`

**Interfaces:**
- Produces: `RuntimeMCPServerConfig(name: str, transport: str, url: str)`
- Produces: `RuntimeMCPConfigSnapshot(path: Path, mtime_ns: int | None, servers: tuple[RuntimeMCPServerConfig, ...], errors: tuple[str, ...])`
- Produces: `RuntimeMCPConfigSource(path: Path | None = None, logger: logging.Logger | None = None).get_snapshot() -> RuntimeMCPConfigSnapshot`
- Produces: `build_mcp_server_config(server: RuntimeMCPServerConfig) -> dict[str, Any]`
- Produces: `create_runtime_mcp_client(connections: dict[str, dict[str, Any]]) -> MultiServerMCPClient`
- Produces: `create_local_mcp_http_client(...) -> httpx.AsyncClient`
- Consumes: `langchain_mcp_adapters.client.MultiServerMCPClient`

- [ ] **Step 1: Write failing config loader tests**

Create `apps/agent-server/tests/agent/test_runtime_mcp_config.py` with these tests:

```python
from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.agent.params.middleware.runtime_mcp_config import (
    RuntimeMCPConfigSource,
    RuntimeMCPServerConfig,
    build_mcp_server_config,
    create_local_mcp_http_client,
)


def write_config(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data), encoding="utf-8")


def test_missing_config_yields_empty_snapshot(tmp_path: Path) -> None:
    path = tmp_path / ".mcp.json"
    snapshot = RuntimeMCPConfigSource(path=path).get_snapshot()

    assert snapshot.path == path
    assert snapshot.mtime_ns is None
    assert snapshot.servers == ()
    assert snapshot.errors == ()


def test_valid_loopback_http_server_is_loaded(tmp_path: Path) -> None:
    path = tmp_path / ".mcp.json"
    write_config(
        path,
        {
            "mcpServers": {
                "dlubal_rfem": {
                    "type": "http",
                    "url": "http://127.0.0.1:8765/mcp",
                }
            }
        },
    )

    snapshot = RuntimeMCPConfigSource(path=path).get_snapshot()

    assert snapshot.errors == ()
    assert snapshot.servers == (
        RuntimeMCPServerConfig(
            name="dlubal_rfem",
            transport="http",
            url="http://127.0.0.1:8765/mcp",
        ),
    )


def test_transport_alias_is_accepted(tmp_path: Path) -> None:
    path = tmp_path / ".mcp.json"
    write_config(
        path,
        {
            "mcpServers": {
                "demo": {
                    "transport": "sse",
                    "url": "http://localhost:9000/sse",
                }
            }
        },
    )

    snapshot = RuntimeMCPConfigSource(path=path).get_snapshot()

    assert snapshot.errors == ()
    assert snapshot.servers[0].transport == "sse"


@pytest.mark.parametrize(
    ("name", "server"),
    [
        (
            "stdio",
            {
                "type": "stdio",
                "command": "python",
                "args": ["server.py"],
            },
        ),
        (
            "remote",
            {
                "type": "http",
                "url": "https://example.com/mcp",
            },
        ),
        (
            "headers",
            {
                "type": "http",
                "url": "http://127.0.0.1:8765/mcp",
                "headers": {"Authorization": "Bearer token"},
            },
        ),
        (
            "tool_filter",
            {
                "type": "http",
                "url": "http://127.0.0.1:8765/mcp",
                "allowedTools": ["health_check"],
            },
        ),
    ],
)
def test_unsupported_server_entries_are_skipped(
    tmp_path: Path,
    name: str,
    server: dict,
) -> None:
    path = tmp_path / ".mcp.json"
    write_config(path, {"mcpServers": {name: server}})

    snapshot = RuntimeMCPConfigSource(path=path).get_snapshot()

    assert snapshot.servers == ()
    assert len(snapshot.errors) == 1
    assert name in snapshot.errors[0]


def test_invalid_json_yields_empty_snapshot_with_error(tmp_path: Path) -> None:
    path = tmp_path / ".mcp.json"
    path.write_text("{invalid json", encoding="utf-8")

    snapshot = RuntimeMCPConfigSource(path=path).get_snapshot()

    assert snapshot.servers == ()
    assert len(snapshot.errors) == 1
    assert "Invalid MCP config JSON" in snapshot.errors[0]


def test_snapshot_reloads_when_mtime_changes(tmp_path: Path) -> None:
    path = tmp_path / ".mcp.json"
    source = RuntimeMCPConfigSource(path=path)

    write_config(
        path,
        {"mcpServers": {"a": {"type": "http", "url": "http://127.0.0.1:1/mcp"}}},
    )
    first = source.get_snapshot()

    write_config(
        path,
        {"mcpServers": {"b": {"type": "http", "url": "http://127.0.0.1:2/mcp"}}},
    )
    path.touch()
    second = source.get_snapshot()

    assert first.servers[0].name == "a"
    assert second.servers[0].name == "b"


def test_build_mcp_server_config_injects_no_proxy_client() -> None:
    config = build_mcp_server_config(
        RuntimeMCPServerConfig(
            name="dlubal_rfem",
            transport="http",
            url="http://127.0.0.1:8765/mcp",
        )
    )

    assert config == {
        "transport": "http",
        "url": "http://127.0.0.1:8765/mcp",
        "httpx_client_factory": create_local_mcp_http_client,
    }


@pytest.mark.asyncio
async def test_local_mcp_http_client_ignores_system_proxy_settings() -> None:
    client = create_local_mcp_http_client()
    try:
        assert getattr(client, "_trust_env") is False
    finally:
        await client.aclose()
```

- [ ] **Step 2: Run tests to verify they fail**

Run:

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest tests/agent/test_runtime_mcp_config.py -q
```

Expected: FAIL with `ModuleNotFoundError: No module named 'app.agent.params.middleware.runtime_mcp_config'`.

- [ ] **Step 3: Add `.mcp.example.json` and ignore local `.mcp.json`**

Create `apps/agent-server/.mcp.example.json`:

```json
{
  "mcpServers": {
    "dlubal_rfem": {
      "type": "http",
      "url": "http://127.0.0.1:8765/mcp"
    }
  }
}
```

Modify `.gitignore` under the local runtime data section:

```gitignore
# Local runtime data
.worktrees/
.langgraph_api/
.run/
.uv-cache/
output/
mcp.json
.mcp.json
.env*
!.env.example
!**/.env.example
coverage/
```

- [ ] **Step 4: Implement config loader**

Create `apps/agent-server/app/agent/params/middleware/runtime_mcp_config.py`:

```python
from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx
from langchain_mcp_adapters.client import MultiServerMCPClient

SUPPORTED_TRANSPORTS = frozenset({"http", "sse"})
UNSUPPORTED_SERVER_FIELDS = frozenset(
    {
        "command",
        "args",
        "env",
        "headers",
        "auth",
        "oauth",
        "allowedTools",
        "disabledTools",
    }
)


@dataclass(frozen=True)
class RuntimeMCPServerConfig:
    name: str
    transport: str
    url: str


@dataclass(frozen=True)
class RuntimeMCPConfigSnapshot:
    path: Path
    mtime_ns: int | None
    servers: tuple[RuntimeMCPServerConfig, ...]
    errors: tuple[str, ...] = ()


def default_mcp_config_path() -> Path:
    return Path(__file__).resolve().parents[4] / ".mcp.json"


def create_local_mcp_http_client(
    *,
    headers: dict[str, str] | None = None,
    timeout: httpx.Timeout | None = None,
    auth: httpx.Auth | None = None,
) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        headers=headers,
        timeout=timeout,
        auth=auth,
        trust_env=False,
    )


def _is_loopback_http_url(url: str) -> bool:
    parsed = urlparse(url)
    if parsed.scheme != "http":
        return False
    return (parsed.hostname or "").lower() in {"127.0.0.1", "localhost"}


def _validate_server(
    *,
    name: str,
    raw: Any,
) -> tuple[RuntimeMCPServerConfig | None, str | None]:
    if not isinstance(raw, dict):
        return None, f"MCP server {name!r} must be an object"

    unsupported = sorted(UNSUPPORTED_SERVER_FIELDS.intersection(raw))
    if unsupported:
        return None, (
            f"MCP server {name!r} uses unsupported fields: "
            f"{', '.join(unsupported)}"
        )

    raw_transport = raw.get("transport", raw.get("type"))
    if not isinstance(raw_transport, str):
        return None, f"MCP server {name!r} must define type or transport"
    transport = raw_transport.lower()
    if transport not in SUPPORTED_TRANSPORTS:
        return None, (
            f"MCP server {name!r} uses unsupported transport {raw_transport!r}"
        )

    raw_url = raw.get("url")
    if not isinstance(raw_url, str) or not raw_url:
        return None, f"MCP server {name!r} must define a non-empty url"
    if not _is_loopback_http_url(raw_url):
        return None, f"MCP server {name!r} must use a loopback http URL"

    return RuntimeMCPServerConfig(name=name, transport=transport, url=raw_url), None


def load_runtime_mcp_config(path: Path) -> RuntimeMCPConfigSnapshot:
    if not path.exists():
        return RuntimeMCPConfigSnapshot(path=path, mtime_ns=None, servers=())

    mtime_ns = path.stat().st_mtime_ns
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        return RuntimeMCPConfigSnapshot(
            path=path,
            mtime_ns=mtime_ns,
            servers=(),
            errors=(f"Invalid MCP config JSON in {path}: {error}",),
        )

    servers_payload = payload.get("mcpServers") if isinstance(payload, dict) else None
    if not isinstance(servers_payload, dict):
        return RuntimeMCPConfigSnapshot(
            path=path,
            mtime_ns=mtime_ns,
            servers=(),
            errors=(f"MCP config {path} must contain object field 'mcpServers'",),
        )

    servers: list[RuntimeMCPServerConfig] = []
    errors: list[str] = []
    for name, raw_server in servers_payload.items():
        server, error = _validate_server(name=str(name), raw=raw_server)
        if error is not None:
            errors.append(error)
            continue
        if server is not None:
            servers.append(server)

    return RuntimeMCPConfigSnapshot(
        path=path,
        mtime_ns=mtime_ns,
        servers=tuple(servers),
        errors=tuple(errors),
    )


class RuntimeMCPConfigSource:
    def __init__(
        self,
        *,
        path: Path | None = None,
        logger: logging.Logger | None = None,
    ) -> None:
        self.path = path or default_mcp_config_path()
        self.logger = logger or logging.getLogger(__name__)
        self._snapshot: RuntimeMCPConfigSnapshot | None = None

    def get_snapshot(self) -> RuntimeMCPConfigSnapshot:
        current_mtime = self.path.stat().st_mtime_ns if self.path.exists() else None
        if self._snapshot is not None and self._snapshot.mtime_ns == current_mtime:
            return self._snapshot

        snapshot = load_runtime_mcp_config(self.path)
        for error in snapshot.errors:
            self.logger.warning("%s", error)
        if snapshot.mtime_ns is None:
            self.logger.info("No runtime MCP config found at %s", snapshot.path)
        self._snapshot = snapshot
        return snapshot


def build_mcp_server_config(server: RuntimeMCPServerConfig) -> dict[str, Any]:
    return {
        "transport": server.transport,
        "url": server.url,
        "httpx_client_factory": create_local_mcp_http_client,
    }


def create_runtime_mcp_client(
    connections: dict[str, dict[str, Any]],
) -> MultiServerMCPClient:
    return MultiServerMCPClient(
        connections,
        handle_tool_errors=True,
    )
```

- [ ] **Step 5: Run config tests to verify they pass**

Run:

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest tests/agent/test_runtime_mcp_config.py -q
```

Expected: PASS.

- [ ] **Step 6: Commit config loader**

```powershell
git add .gitignore apps/agent-server/.mcp.example.json apps/agent-server/app/agent/params/middleware/runtime_mcp_config.py apps/agent-server/tests/agent/test_runtime_mcp_config.py
git commit -m "feat: add runtime mcp config loader"
```

---

### Task 2: Add Run-Scoped Runtime MCP Registry

**Files:**
- Modify: `apps/agent-server/app/agent/params/middleware/runtime_mcp.py`
- Modify: `apps/agent-server/tests/agent/test_runtime_mcp_middleware.py`

**Interfaces:**
- Consumes: `RuntimeMCPConfigSource`, `RuntimeMCPServerConfig`, `build_mcp_server_config`, `create_runtime_mcp_client`
- Produces: `RuntimeMCPToolEntry(name: str, server_name: str, transport: str, url: str, tool: BaseTool, metadata: dict[str, Any], policy: McpReviewPolicy)`
- Produces: `RuntimeMCPRegistry(tools_by_name: dict[str, RuntimeMCPToolEntry])`
- Produces: `RuntimeMCPToolsMiddleware.discover_registry() -> RuntimeMCPRegistry`
- Produces: `RuntimeMCPToolsMiddleware.get_registry_for_runtime(runtime: Any) -> Awaitable[RuntimeMCPRegistry]`

- [ ] **Step 1: Replace RFEM config imports in middleware tests**

Update imports in `apps/agent-server/tests/agent/test_runtime_mcp_middleware.py`:

```python
from app.agent.params.middleware.runtime_mcp import (
    HITLDecisionError,
    McpReviewPolicy,
    RuntimeMCPRegistry,
    RuntimeMCPToolEntry,
    RuntimeMCPToolsMiddleware,
    policy_from_metadata,
)
from app.agent.params.middleware.runtime_mcp_config import (
    RuntimeMCPConfigSnapshot,
    RuntimeMCPServerConfig,
)
```

Remove imports for:

```python
RFEM_MCP_ENDPOINT
RFEM_MCP_SERVER_NAME
RFEM_MCP_TOOL_NAMES
build_rfem_mcp_server_config
create_local_mcp_http_client
```

- [ ] **Step 2: Add fake config source and fake client tests**

Add this support code to `test_runtime_mcp_middleware.py`:

```python
class FakeConfigSource:
    def __init__(self, snapshot: RuntimeMCPConfigSnapshot) -> None:
        self.snapshot = snapshot

    def get_snapshot(self) -> RuntimeMCPConfigSnapshot:
        return self.snapshot


class FakeClient:
    def __init__(
        self,
        *,
        server_name: str,
        tools_by_server: dict[str, list[Any] | Exception],
    ) -> None:
        self.server_name = server_name
        self.tools_by_server = tools_by_server

    async def get_tools(self, *, server_name: str | None = None) -> list[Any]:
        selected = server_name or self.server_name
        result = self.tools_by_server[selected]
        if isinstance(result, Exception):
            raise result
        return result


def snapshot_with_servers(*servers: RuntimeMCPServerConfig) -> RuntimeMCPConfigSnapshot:
    return RuntimeMCPConfigSnapshot(
        path=Path("D:/AI/Opendesign/apps/agent-server/.mcp.json"),
        mtime_ns=1,
        servers=servers,
    )


def runtime_with_run_id(run_id: str) -> Runtime:
    return Runtime(
        context=AgentRuntimeContext(),
        execution_info=ExecutionInfo(
            checkpoint_id="checkpoint",
            checkpoint_ns="",
            task_id="task",
            run_id=run_id,
        ),
    )
```

Also import:

```python
from pathlib import Path
from langgraph.runtime import ExecutionInfo
```

- [ ] **Step 3: Write failing registry discovery tests**

Add tests:

```python
@pytest.mark.asyncio
async def test_discover_registry_collects_tools_by_server() -> None:
    server = RuntimeMCPServerConfig(
        name="dlubal_rfem",
        transport="http",
        url="http://127.0.0.1:8765/mcp",
    )
    middleware = RuntimeMCPToolsMiddleware(
        config_source=FakeConfigSource(snapshot_with_servers(server)),
        client_factory=lambda connections: FakeClient(
            server_name=next(iter(connections)),
            tools_by_server={"dlubal_rfem": [dynamic_tool]},
        ),
    )

    registry = await middleware.discover_registry()

    assert set(registry.tools_by_name) == {"dynamic_tool"}
    entry = registry.tools_by_name["dynamic_tool"]
    assert entry.server_name == "dlubal_rfem"
    assert entry.transport == "http"
    assert entry.url == "http://127.0.0.1:8765/mcp"
    assert entry.tool is dynamic_tool


@pytest.mark.asyncio
async def test_discover_registry_isolates_failed_servers() -> None:
    good = RuntimeMCPServerConfig(
        name="good",
        transport="http",
        url="http://127.0.0.1:8765/mcp",
    )
    bad = RuntimeMCPServerConfig(
        name="bad",
        transport="http",
        url="http://127.0.0.1:8766/mcp",
    )
    middleware = RuntimeMCPToolsMiddleware(
        config_source=FakeConfigSource(snapshot_with_servers(good, bad)),
        client_factory=lambda connections: FakeClient(
            server_name=next(iter(connections)),
            tools_by_server={
                "good": [dynamic_tool],
                "bad": ConnectionError("down"),
            },
        ),
    )

    registry = await middleware.discover_registry()

    assert set(registry.tools_by_name) == {"dynamic_tool"}


@pytest.mark.asyncio
async def test_get_registry_for_runtime_reuses_same_run_registry() -> None:
    server = RuntimeMCPServerConfig(
        name="dlubal_rfem",
        transport="http",
        url="http://127.0.0.1:8765/mcp",
    )
    calls = 0

    def client_factory(connections: dict[str, dict[str, Any]]) -> FakeClient:
        nonlocal calls
        calls += 1
        return FakeClient(
            server_name=next(iter(connections)),
            tools_by_server={"dlubal_rfem": [dynamic_tool]},
        )

    middleware = RuntimeMCPToolsMiddleware(
        config_source=FakeConfigSource(snapshot_with_servers(server)),
        client_factory=client_factory,
    )
    runtime = runtime_with_run_id("run-1")

    first = await middleware.get_registry_for_runtime(runtime)
    second = await middleware.get_registry_for_runtime(runtime)

    assert first is second
    assert calls == 1
```

- [ ] **Step 4: Run tests to verify they fail**

Run:

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest tests/agent/test_runtime_mcp_middleware.py -q
```

Expected: FAIL because `RuntimeMCPRegistry`, `RuntimeMCPToolEntry`, `config_source`, and `discover_registry()` are not implemented.

- [ ] **Step 5: Implement registry dataclasses and discovery**

Update `apps/agent-server/app/agent/params/middleware/runtime_mcp.py`:

```python
from app.agent.params.middleware.runtime_mcp_config import (
    RuntimeMCPConfigSource,
    build_mcp_server_config,
    create_runtime_mcp_client,
)
```

Remove RFEM constants and helper functions:

```python
RFEM_MCP_SERVER_NAME
RFEM_MCP_ENDPOINT
RFEM_MCP_TOOL_NAMES
build_rfem_mcp_server_config
create_rfem_mcp_client
create_local_mcp_http_client
```

Add registry types:

```python
@dataclass(frozen=True)
class RuntimeMCPToolEntry:
    name: str
    server_name: str
    transport: str
    url: str
    tool: BaseTool
    metadata: dict[str, Any]
    policy: McpReviewPolicy


@dataclass(frozen=True)
class RuntimeMCPRegistry:
    tools_by_name: dict[str, RuntimeMCPToolEntry]

    @property
    def tools(self) -> list[BaseTool]:
        return [entry.tool for entry in self.tools_by_name.values()]
```

Update middleware constructor:

```python
class RuntimeMCPToolsMiddleware(AgentMiddleware):
    def __init__(
        self,
        *,
        config_source: RuntimeMCPConfigSource | None = None,
        client_factory: Callable[[dict[str, dict[str, Any]]], Any] = (
            create_runtime_mcp_client
        ),
        interrupt_fn: Callable[[dict[str, Any]], Any] = interrupt,
        logger: logging.Logger | None = None,
        max_run_registries: int = 128,
    ) -> None:
        self.config_source = config_source or RuntimeMCPConfigSource(logger=logger)
        self.client_factory = client_factory
        self.interrupt_fn = interrupt_fn
        self.logger = logger or logging.getLogger(__name__)
        self.max_run_registries = max_run_registries
        self._run_registries: dict[str, RuntimeMCPRegistry] = {}
```

Add registry methods:

```python
    def _runtime_cache_key(self, runtime: Any) -> str:
        execution_info = getattr(runtime, "execution_info", None)
        run_id = getattr(execution_info, "run_id", None)
        if run_id:
            return str(run_id)
        return f"runtime:{id(runtime)}"

    def _store_run_registry(
        self,
        *,
        key: str,
        registry: RuntimeMCPRegistry,
    ) -> RuntimeMCPRegistry:
        self._run_registries[key] = registry
        while len(self._run_registries) > self.max_run_registries:
            oldest_key = next(iter(self._run_registries))
            self._run_registries.pop(oldest_key, None)
        return registry

    async def discover_registry(self) -> RuntimeMCPRegistry:
        snapshot = self.config_source.get_snapshot()
        entries: dict[str, RuntimeMCPToolEntry] = {}
        for server in snapshot.servers:
            connections = {server.name: build_mcp_server_config(server)}
            client = self.client_factory(connections)
            try:
                tools = list(await client.get_tools(server_name=server.name))
            except Exception as error:
                self.logger.info(
                    "Runtime MCP server %s unavailable during discovery: %s",
                    server.name,
                    error,
                )
                continue

            for tool in tools:
                name = tool_name(tool)
                metadata = getattr(tool, "metadata", None) or {}
                entries[name] = RuntimeMCPToolEntry(
                    name=name,
                    server_name=server.name,
                    transport=server.transport,
                    url=server.url,
                    tool=tool,
                    metadata=metadata,
                    policy=policy_from_metadata(metadata),
                )
        return RuntimeMCPRegistry(tools_by_name=entries)

    async def get_registry_for_runtime(self, runtime: Any) -> RuntimeMCPRegistry:
        key = self._runtime_cache_key(runtime)
        existing = self._run_registries.get(key)
        if existing is not None:
            return existing
        return self._store_run_registry(
            key=key,
            registry=await self.discover_registry(),
        )
```

- [ ] **Step 6: Run registry tests to verify they pass**

Run:

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest tests/agent/test_runtime_mcp_middleware.py::test_discover_registry_collects_tools_by_server tests/agent/test_runtime_mcp_middleware.py::test_discover_registry_isolates_failed_servers tests/agent/test_runtime_mcp_middleware.py::test_get_registry_for_runtime_reuses_same_run_registry -q
```

Expected: PASS.

- [ ] **Step 7: Commit runtime registry**

```powershell
git add apps/agent-server/app/agent/params/middleware/runtime_mcp.py apps/agent-server/tests/agent/test_runtime_mcp_middleware.py
git commit -m "feat: add runtime mcp registry"
```

---

### Task 3: Use Registry in Model and Tool Middleware Hooks

**Files:**
- Modify: `apps/agent-server/app/agent/params/middleware/runtime_mcp.py`
- Modify: `apps/agent-server/tests/agent/test_runtime_mcp_middleware.py`

**Interfaces:**
- Consumes: `RuntimeMCPToolsMiddleware.get_registry_for_runtime(runtime: Any)`
- Produces: `awrap_model_call()` merges registry tools into `request.tools`
- Produces: `awrap_tool_call()` handles only registry tools and passes through non-registry tools

- [ ] **Step 1: Update fake request classes**

Update fake requests in `test_runtime_mcp_middleware.py`:

```python
@dataclass
class FakeModelRequest:
    runtime: Runtime
    tools: list[Any]

    def override(self, **kwargs: Any) -> "FakeModelRequest":
        return FakeModelRequest(
            runtime=kwargs.get("runtime", self.runtime),
            tools=kwargs.get("tools", self.tools),
        )


@dataclass
class FakeToolRequest:
    tool_call: dict[str, Any]
    runtime: Runtime
    tool: Any | None = None

    def override(self, **kwargs: Any) -> "FakeToolRequest":
        return FakeToolRequest(
            tool_call=kwargs.get("tool_call", self.tool_call),
            runtime=kwargs.get("runtime", self.runtime),
            tool=kwargs.get("tool", self.tool),
        )
```

- [ ] **Step 2: Replace old model-call tests**

Replace `test_awrap_model_call_injects_runtime_mcp_tools` with:

```python
@pytest.mark.asyncio
async def test_awrap_model_call_injects_runtime_mcp_registry_tools() -> None:
    server = RuntimeMCPServerConfig(
        name="dlubal_rfem",
        transport="http",
        url="http://127.0.0.1:8765/mcp",
    )
    middleware = RuntimeMCPToolsMiddleware(
        config_source=FakeConfigSource(snapshot_with_servers(server)),
        client_factory=lambda connections: FakeClient(
            server_name=next(iter(connections)),
            tools_by_server={"dlubal_rfem": [dynamic_tool]},
        ),
    )
    request = FakeModelRequest(
        runtime=runtime_with_run_id("run-1"),
        tools=[static_tool],
    )

    async def handler(updated: FakeModelRequest) -> list[str]:
        return tool_names(updated.tools)

    assert await middleware.awrap_model_call(request, handler) == [
        "static_tool",
        "dynamic_tool",
    ]
```

Replace `test_awrap_model_call_ignores_unavailable_endpoint` with:

```python
@pytest.mark.asyncio
async def test_awrap_model_call_keeps_native_tools_when_mcp_unavailable() -> None:
    server = RuntimeMCPServerConfig(
        name="dlubal_rfem",
        transport="http",
        url="http://127.0.0.1:8765/mcp",
    )
    middleware = RuntimeMCPToolsMiddleware(
        config_source=FakeConfigSource(snapshot_with_servers(server)),
        client_factory=lambda connections: FakeClient(
            server_name=next(iter(connections)),
            tools_by_server={"dlubal_rfem": ConnectionError("down")},
        ),
    )
    request = FakeModelRequest(
        runtime=runtime_with_run_id("run-1"),
        tools=[static_tool],
    )

    async def handler(updated: FakeModelRequest) -> list[str]:
        return tool_names(updated.tools)

    assert await middleware.awrap_model_call(request, handler) == ["static_tool"]
```

- [ ] **Step 3: Replace old unavailable RFEM tool-call tests**

Remove `test_awrap_tool_call_reports_known_rfem_tool_when_mcp_unavailable`.

Update `test_awrap_tool_call_passes_non_rfem_tool_when_mcp_unavailable` to the generic behavior:

```python
@pytest.mark.asyncio
async def test_awrap_tool_call_passes_native_tool_when_mcp_unavailable() -> None:
    server = RuntimeMCPServerConfig(
        name="dlubal_rfem",
        transport="http",
        url="http://127.0.0.1:8765/mcp",
    )
    middleware = RuntimeMCPToolsMiddleware(
        config_source=FakeConfigSource(snapshot_with_servers(server)),
        client_factory=lambda connections: FakeClient(
            server_name=next(iter(connections)),
            tools_by_server={"dlubal_rfem": ConnectionError("down")},
        ),
    )
    request = FakeToolRequest(
        runtime=runtime_with_run_id("run-1"),
        tool_call={
            "name": "static_tool",
            "args": {},
            "id": "call-1",
            "type": "tool_call",
        },
        tool=static_tool,
    )

    async def handler(updated: FakeToolRequest) -> ToolMessage:
        return ToolMessage(
            content=f"handled {updated.tool_call['name']}",
            tool_call_id=str(updated.tool_call["id"]),
            name=str(updated.tool_call["name"]),
            status="success",
        )

    result = await middleware.awrap_tool_call(request, handler)

    assert isinstance(result, ToolMessage)
    assert result.content == "handled static_tool"
    assert result.status == "success"
```

Add a registry execution test:

```python
@pytest.mark.asyncio
async def test_awrap_tool_call_executes_registry_tool() -> None:
    server = RuntimeMCPServerConfig(
        name="dlubal_rfem",
        transport="http",
        url="http://127.0.0.1:8765/mcp",
    )
    middleware = RuntimeMCPToolsMiddleware(
        config_source=FakeConfigSource(snapshot_with_servers(server)),
        client_factory=lambda connections: FakeClient(
            server_name=next(iter(connections)),
            tools_by_server={"dlubal_rfem": [dynamic_tool]},
        ),
        interrupt_fn=lambda payload: {"decisions": [{"type": "approve"}]},
    )
    runtime = runtime_with_run_id("run-1")
    await middleware.get_registry_for_runtime(runtime)
    request = FakeToolRequest(
        runtime=runtime,
        tool_call={
            "name": "dynamic_tool",
            "args": {},
            "id": "call-1",
            "type": "tool_call",
        },
    )

    async def handler(updated: FakeToolRequest) -> str:
        assert updated.tool is dynamic_tool
        return updated.tool_call["name"]

    assert await middleware.awrap_tool_call(request, handler) == "dynamic_tool"
```

- [ ] **Step 4: Run tests to verify they fail before implementation**

Run:

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest tests/agent/test_runtime_mcp_middleware.py -q
```

Expected: FAIL because `awrap_model_call()` and `awrap_tool_call()` still call `discover_tools()` and still contain RFEM-specific fallback behavior.

- [ ] **Step 5: Update `awrap_model_call()`**

Replace `discover_tools()` usage in `awrap_model_call()` with registry lookup:

```python
    async def awrap_model_call(
        self,
        request: ModelRequest,
        handler: Callable[[ModelRequest], Awaitable[ModelResponse]],
    ) -> ModelResponse:
        registry = await self.get_registry_for_runtime(request.runtime)
        existing = {tool_name(tool) for tool in request.tools}
        merged = list(request.tools) + [
            tool for tool in registry.tools if tool_name(tool) not in existing
        ]
        return await handler(request.override(tools=merged))
```

- [ ] **Step 6: Update `awrap_tool_call()`**

Replace the full method with:

```python
    async def awrap_tool_call(self, request, handler):
        name = str(request.tool_call["name"])
        registry = await self.get_registry_for_runtime(request.runtime)
        entry = registry.tools_by_name.get(name)
        if entry is None:
            return await handler(request)

        tool_call = dict(request.tool_call)
        if entry.policy.should_interrupt:
            decision = self.apply_human_decision(
                tool_call=tool_call,
                policy=entry.policy,
                metadata=entry.metadata,
            )
            if isinstance(decision, ToolMessage):
                return decision
            tool_call = decision

        return await handler(request.override(tool_call=tool_call, tool=entry.tool))
```

Update RFEM-specific error text:

```python
raise HITLDecisionError(
    f"Decision {decision_type!r} is not allowed for runtime MCP tool"
)
```

```python
raise HITLDecisionError("Edited runtime MCP tool name must not change")
```

```python
raise HITLDecisionError(f"Unsupported runtime MCP decision: {decision_type!r}")
```

- [ ] **Step 7: Run middleware tests**

Run:

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest tests/agent/test_runtime_mcp_middleware.py -q
```

Expected: PASS.

- [ ] **Step 8: Commit middleware behavior**

```powershell
git add apps/agent-server/app/agent/params/middleware/runtime_mcp.py apps/agent-server/tests/agent/test_runtime_mcp_middleware.py
git commit -m "feat: scope runtime mcp tools through registry"
```

---

### Task 4: Replace Fixed RFEM Endpoint Tests and Refresh Docs

**Files:**
- Modify: `apps/agent-server/tests/agent/test_mcp.py`
- Modify: `docs/architecture/windows-desktop-agent-core-loop.md`
- Modify: `docs/architecture/agent-server-architecture.md`
- Modify: `docs/current-architecture.md`
- Modify: `docs/DEVELOPMENT_TESTING.md`

**Interfaces:**
- Consumes: `RuntimeMCPConfigSource`, `build_mcp_server_config`
- Produces: current docs that describe `apps/agent-server/.mcp.json` instead of fixed RFEM endpoint constants

- [ ] **Step 1: Replace `test_mcp.py`**

Replace `apps/agent-server/tests/agent/test_mcp.py` with:

```python
from __future__ import annotations

import json
from pathlib import Path

from app.agent.params.middleware.runtime_mcp_config import (
    RuntimeMCPConfigSource,
    build_mcp_server_config,
)


def test_mcp_example_config_is_valid() -> None:
    example_path = Path(__file__).resolve().parents[2] / ".mcp.example.json"

    snapshot = RuntimeMCPConfigSource(path=example_path).get_snapshot()

    assert snapshot.errors == ()
    assert len(snapshot.servers) == 1
    server = snapshot.servers[0]
    assert server.name == "dlubal_rfem"
    assert server.transport == "http"
    assert server.url == "http://127.0.0.1:8765/mcp"


def test_mcp_example_contains_only_connection_fields() -> None:
    example_path = Path(__file__).resolve().parents[2] / ".mcp.example.json"
    payload = json.loads(example_path.read_text(encoding="utf-8"))

    assert payload == {
        "mcpServers": {
            "dlubal_rfem": {
                "type": "http",
                "url": "http://127.0.0.1:8765/mcp",
            }
        }
    }


def test_runtime_mcp_client_config_uses_loopback_no_proxy_factory() -> None:
    example_path = Path(__file__).resolve().parents[2] / ".mcp.example.json"
    snapshot = RuntimeMCPConfigSource(path=example_path).get_snapshot()

    config = build_mcp_server_config(snapshot.servers[0])

    assert config["transport"] == "http"
    assert config["url"] == "http://127.0.0.1:8765/mcp"
    assert callable(config["httpx_client_factory"])
```

- [ ] **Step 2: Run focused tests to verify docs-facing behavior**

Run:

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest tests/agent/test_mcp.py tests/agent/test_runtime_mcp_config.py tests/agent/test_runtime_mcp_middleware.py -q
```

Expected: PASS.

- [ ] **Step 3: Update architecture docs wording**

In `docs/architecture/windows-desktop-agent-core-loop.md`, replace the Agent Server fixed RFEM endpoint bullet with:

```markdown
- 对第一方本地 MCP provider，Agent Server 从 `apps/agent-server/.mcp.json` 读取官方形态 `mcpServers` 连接配置，只接受 loopback `http` / `sse` endpoint，并通过 `langchain-mcp-adapters` 在模型调用和工具调用运行时发现/执行当前 MCP `tools/list` 可见的工具。Desktop/Tauri 仍是唯一的本地进程管理者，并通过本地 FastMCP custom route 控制 server-side tool visibility。Agent Server 不读取 Desktop Host runtime state，也不通过 `.mcp.json` 管理工具级 enable/disable。
```

In the same document, replace the MCP server control-plane fixed endpoint bullet with:

```markdown
- 对第一方本地 MCP provider，Agent Server 只消费 `apps/agent-server/.mcp.json` 中的 server 连接配置；它不安装、启动、停止或管理本地 MCP 进程，也不从 Desktop Host runtime state 推断 endpoint。
```

In `docs/architecture/agent-server-architecture.md`, replace fixed RFEM endpoint language with:

```markdown
`params/middleware/runtime_mcp.py` 通过 `apps/agent-server/.mcp.json` 的 `mcpServers` 连接配置发现本地 MCP tools，并通过 run-scoped registry 限定 runtime MCP tool execution。RFEM 只是示例第一方 provider，不再是 Agent Server middleware 的硬编码 endpoint 或工具名来源。
```

In `docs/current-architecture.md`, replace the RFEM MCP tools paragraph with:

```markdown
- Runtime MCP tools：`apps/agent-server/.mcp.json` 声明 Agent Server 可连接的本地 MCP server；`apps/agent-server/app/agent/params/middleware/runtime_mcp.py` 通过 `langchain-mcp-adapters` 在 runtime model call 中注入当前 MCP `tools/list` 可见工具，并在 runtime tool call 中只处理 run-scoped registry 内的 MCP tools。Desktop/Tauri visibility 是唯一工具级启用控制；禁用工具必须通过 FastMCP visibility 从 MCP `tools/list` 中消失。
```

In `docs/DEVELOPMENT_TESTING.md`, replace fixed endpoint guidance with:

```markdown
Agent Server 在运行时读取 `apps/agent-server/.mcp.json`，并通过 `langchain-mcp-adapters` 连接其中声明的本地 loopback MCP endpoint 发现和执行 tools。手动联调时先复制 `apps/agent-server/.mcp.example.json` 为 `.mcp.json`，再确认 Desktop/Tauri 已启动对应 MCP server。Desktop/Tauri 只管理本地 FastMCP lifecycle 和 visibility，不编辑 Agent Server 的 `.mcp.json`。
```

- [ ] **Step 4: Search for stale fixed RFEM config references**

Run:

```powershell
cd D:\AI\Opendesign
git grep -n -I -E "RFEM_MCP_ENDPOINT|RFEM_MCP_TOOL_NAMES|build_rfem_mcp_server_config|create_rfem_mcp_client|fixed local endpoint|固定.*RFEM.*endpoint" -- apps/agent-server docs
```

Expected: no matches in `apps/agent-server`; docs matches may remain only in historical `docs/superpowers/specs` or `docs/superpowers/plans`.

- [ ] **Step 5: Commit test and docs refresh**

```powershell
git add apps/agent-server/tests/agent/test_mcp.py docs/architecture/windows-desktop-agent-core-loop.md docs/architecture/agent-server-architecture.md docs/current-architecture.md docs/DEVELOPMENT_TESTING.md
git commit -m "docs: document runtime mcp config source"
```

---

### Task 5: Full Verification and Graph Update

**Files:**
- Modify: `graphify-out/**` through `graphify update .`

**Interfaces:**
- Consumes: all implementation tasks
- Produces: verified implementation and updated code graph

- [ ] **Step 1: Run Agent Server focused tests**

Run:

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest tests/agent/test_runtime_mcp_config.py tests/agent/test_runtime_mcp_middleware.py tests/agent/test_mcp.py -q
```

Expected: PASS.

- [ ] **Step 2: Run full Agent Server tests**

Run:

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest -q
```

Expected: PASS.

- [ ] **Step 3: Run graph update**

Run:

```powershell
cd D:\AI\Opendesign
graphify update .
```

Expected: command exits 0 and updates `graphify-out`.

- [ ] **Step 4: Inspect final git diff**

Run:

```powershell
cd D:\AI\Opendesign
git status --short
git diff --stat
```

Expected: changes include only the files listed in this plan plus graphify output. Existing unrelated dirty files from before this implementation remain untouched unless they are the same files required by this plan.

- [ ] **Step 5: Commit verification graph update**

```powershell
git add graphify-out
git commit -m "chore: update graph after runtime mcp config registry"
```

If `graphify update .` reports no changes, skip this commit and record that graph output was already current.

---

## Self-Review Notes

- Spec coverage: config source, loopback-only validation, no `allowedTools` / `disabledTools`, no `tool_name_prefix`, Desktop/Tauri as sole visibility control, run-scoped registry, native tool pass-through, annotations-driven HITL, no-proxy HTTP client, docs updates, and verification are all mapped to tasks.
- Marker scan: this plan contains no unresolved markers or open-ended implementation steps.
- Type consistency: `RuntimeMCPServerConfig`, `RuntimeMCPConfigSnapshot`, `RuntimeMCPConfigSource`, `RuntimeMCPToolEntry`, and `RuntimeMCPRegistry` are introduced before downstream tasks use them.
