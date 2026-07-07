# 运行时 MCP 配置注册表实施计划

> **给智能体执行者：** 必须使用子技能：`superpowers:subagent-driven-development`（推荐）或 `superpowers:executing-plans`，按任务逐项实施本计划。步骤使用复选框（`- [ ]`）语法跟踪。

**目标：** 基于 `apps/agent-server/.mcp.json` 构建 Agent Server 运行时 MCP 工具发现，移除 RFEM-only 工具名逻辑，并通过 run-scoped registry 限定 MCP 工具执行范围。

**架构：** Agent Server 读取本地 `.mcp.json` server 连接配置，只校验 loopback `http`/`sse` entry，通过 `langchain-mcp-adapters` 发现工具，并把已发现 MCP 工具存入以内存维护、以 LangGraph `run_id` 为 key 的 run registry。Desktop/Tauri 仍是唯一的工具启用/禁用控制面；Agent Server 只消费 MCP `tools/list`。

**技术栈：** Python 3.12.10、uv、LangChain middleware、LangGraph runtime、`langchain-mcp-adapters`、FastMCP/MCP protocol、pytest。

## 全局约束

- `apps/agent-server/.mcp.json` 是本地私有配置，不得提交。
- `apps/agent-server/.mcp.example.json` 提交到仓库，并记录 RFEM 本地 provider 示例。
- Agent Server 只从 `apps/agent-server/.mcp.json` 读取 MCP 配置。
- 第一版只支持 loopback URL 的 `http` 和 `sse` transport。
- 第一版拒绝 `stdio`、remote URLs、`headers`、`env`、`command`、`args`、`auth`、`oauth`、`allowedTools`、`disabledTools`。
- Agent Server 不设置 `tool_name_prefix`；保留官方 `MultiServerMCPClient` 默认行为。
- Desktop/Tauri visibility 是唯一工具级启用控制。
- 运行时 MCP tools 使用 annotations-driven HITL approval。
- 当工具不在 runtime MCP registry 中时，native tools 必须透传。
- 本地 MCP HTTP/SSE clients 必须使用 `trust_env=False`。

---

## 文件结构

- 创建 `apps/agent-server/app/agent/params/middleware/runtime_mcp_config.py`
  - 负责 `.mcp.json` path resolution、JSON loading、validation、mtime snapshot caching、no-proxy HTTP client factory，以及 `MultiServerMCPClient` config 创建。
- 修改 `apps/agent-server/app/agent/params/middleware/runtime_mcp.py`
  - 负责 runtime MCP registry、model-call injection、tool-call scoping，以及通用 annotations-driven HITL。
- 修改 `apps/agent-server/tests/agent/test_runtime_mcp_middleware.py`
  - 用 config/registry-aware middleware tests 替换 RFEM-only middleware tests。
- 修改 `apps/agent-server/tests/agent/test_mcp.py`
  - 用 `.mcp.example.json` 和本地配置行为测试替换固定 endpoint 测试。
- 创建 `apps/agent-server/tests/agent/test_runtime_mcp_config.py`
  - 覆盖 config loader validation、unsupported fields、loopback rules、mtime caching 和 client config construction。
- 创建 `apps/agent-server/.mcp.example.json`
  - 只包含 `type` 和 `url` 的 RFEM 示例配置。
- 修改 `.gitignore`
  - 忽略 `.mcp.json`，同时保持 `.mcp.example.json` 可追踪。
- 修改当前态文档：
  - `docs/architecture/windows-desktop-agent-core-loop.md`
  - `docs/architecture/agent-server-architecture.md`
  - `docs/current-architecture.md`
  - `docs/DEVELOPMENT_TESTING.md`

---

### 任务 1：添加 Agent Server MCP Config Loader

**文件：**
- 创建：`apps/agent-server/app/agent/params/middleware/runtime_mcp_config.py`
- 创建：`apps/agent-server/tests/agent/test_runtime_mcp_config.py`
- 创建：`apps/agent-server/.mcp.example.json`
- 修改：`.gitignore`

**接口：**
- 产出：`RuntimeMCPServerConfig(name: str, transport: str, url: str)`
- 产出：`RuntimeMCPConfigSnapshot(path: Path, mtime_ns: int | None, servers: tuple[RuntimeMCPServerConfig, ...], errors: tuple[str, ...])`
- 产出：`RuntimeMCPConfigSource(path: Path | None = None, logger: logging.Logger | None = None).get_snapshot() -> RuntimeMCPConfigSnapshot`
- 产出：`build_mcp_server_config(server: RuntimeMCPServerConfig) -> dict[str, Any]`
- 产出：`create_runtime_mcp_client(connections: dict[str, dict[str, Any]]) -> MultiServerMCPClient`
- 产出：`create_local_mcp_http_client(...) -> httpx.AsyncClient`
- 消费：`langchain_mcp_adapters.client.MultiServerMCPClient`

- [ ] **步骤 1：编写失败的 config loader 测试**

创建 `apps/agent-server/tests/agent/test_runtime_mcp_config.py`，内容如下：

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

- [ ] **步骤 2：运行测试，确认当前失败**

运行：

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest tests/agent/test_runtime_mcp_config.py -q
```

预期：失败，错误包含 `ModuleNotFoundError: No module named 'app.agent.params.middleware.runtime_mcp_config'`。

- [ ] **步骤 3：添加 `.mcp.example.json` 并忽略本地 `.mcp.json`**

创建 `apps/agent-server/.mcp.example.json`：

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

修改 `.gitignore` 的 local runtime data 区段：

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

- [ ] **步骤 4：实现 config loader**

创建 `apps/agent-server/app/agent/params/middleware/runtime_mcp_config.py`：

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

- [ ] **步骤 5：运行 config 测试，确认通过**

运行：

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest tests/agent/test_runtime_mcp_config.py -q
```

预期：通过。

- [ ] **步骤 6：提交 config loader**

```powershell
git add .gitignore apps/agent-server/.mcp.example.json apps/agent-server/app/agent/params/middleware/runtime_mcp_config.py apps/agent-server/tests/agent/test_runtime_mcp_config.py
git commit -m "feat: add runtime mcp config loader"
```

---

### 任务 2：添加 Run-Scoped Runtime MCP Registry

**文件：**
- 修改：`apps/agent-server/app/agent/params/middleware/runtime_mcp.py`
- 修改：`apps/agent-server/tests/agent/test_runtime_mcp_middleware.py`

**接口：**
- 消费：`RuntimeMCPConfigSource`、`RuntimeMCPServerConfig`、`build_mcp_server_config`、`create_runtime_mcp_client`
- 产出：`RuntimeMCPToolEntry(name: str, server_name: str, transport: str, url: str, tool: BaseTool, metadata: dict[str, Any], policy: McpReviewPolicy)`
- 产出：`RuntimeMCPRegistry(tools_by_name: dict[str, RuntimeMCPToolEntry])`
- 产出：`RuntimeMCPToolsMiddleware.discover_registry() -> RuntimeMCPRegistry`
- 产出：`RuntimeMCPToolsMiddleware.get_registry_for_runtime(runtime: Any) -> Awaitable[RuntimeMCPRegistry]`

- [ ] **步骤 1：替换 middleware tests 中的 RFEM config imports**

更新 `apps/agent-server/tests/agent/test_runtime_mcp_middleware.py` 中的 imports：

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

移除以下 imports：

```python
RFEM_MCP_ENDPOINT
RFEM_MCP_SERVER_NAME
RFEM_MCP_TOOL_NAMES
build_rfem_mcp_server_config
create_local_mcp_http_client
```

- [ ] **步骤 2：添加 fake config source 和 fake client 测试辅助代码**

向 `test_runtime_mcp_middleware.py` 添加以下辅助代码：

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

同时添加 import：

```python
from pathlib import Path
from langgraph.runtime import ExecutionInfo
```

- [ ] **步骤 3：编写失败的 registry discovery 测试**

添加测试：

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

- [ ] **步骤 4：运行测试，确认当前失败**

运行：

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest tests/agent/test_runtime_mcp_middleware.py -q
```

预期：失败，因为 `RuntimeMCPRegistry`、`RuntimeMCPToolEntry`、`config_source` 和 `discover_registry()` 尚未实现。

- [ ] **步骤 5：实现 registry dataclasses 和 discovery**

更新 `apps/agent-server/app/agent/params/middleware/runtime_mcp.py`：

```python
from app.agent.params.middleware.runtime_mcp_config import (
    RuntimeMCPConfigSource,
    build_mcp_server_config,
    create_runtime_mcp_client,
)
```

移除 RFEM constants 和 helper functions：

```python
RFEM_MCP_SERVER_NAME
RFEM_MCP_ENDPOINT
RFEM_MCP_TOOL_NAMES
build_rfem_mcp_server_config
create_rfem_mcp_client
create_local_mcp_http_client
```

添加 registry 类型：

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

更新 middleware constructor：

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

添加 registry methods：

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

- [ ] **步骤 6：运行 registry 测试，确认通过**

运行：

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest tests/agent/test_runtime_mcp_middleware.py::test_discover_registry_collects_tools_by_server tests/agent/test_runtime_mcp_middleware.py::test_discover_registry_isolates_failed_servers tests/agent/test_runtime_mcp_middleware.py::test_get_registry_for_runtime_reuses_same_run_registry -q
```

预期：通过。

- [ ] **步骤 7：提交 runtime registry**

```powershell
git add apps/agent-server/app/agent/params/middleware/runtime_mcp.py apps/agent-server/tests/agent/test_runtime_mcp_middleware.py
git commit -m "feat: add runtime mcp registry"
```

---

### 任务 3：在 Model 和 Tool Middleware Hooks 中使用 Registry

**文件：**
- 修改：`apps/agent-server/app/agent/params/middleware/runtime_mcp.py`
- 修改：`apps/agent-server/tests/agent/test_runtime_mcp_middleware.py`

**接口：**
- 消费：`RuntimeMCPToolsMiddleware.get_registry_for_runtime(runtime: Any)`
- 产出：`awrap_model_call()` 将 registry tools 合并到 `request.tools`
- 产出：`awrap_tool_call()` 只处理 registry tools，并透传 non-registry tools

- [ ] **步骤 1：更新 fake request classes**

更新 `test_runtime_mcp_middleware.py` 中的 fake requests：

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

- [ ] **步骤 2：替换旧 model-call 测试**

将 `test_awrap_model_call_injects_runtime_mcp_tools` 替换为：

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

将 `test_awrap_model_call_ignores_unavailable_endpoint` 替换为：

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

- [ ] **步骤 3：替换旧的 unavailable RFEM tool-call 测试**

移除 `test_awrap_tool_call_reports_known_rfem_tool_when_mcp_unavailable`。

把 `test_awrap_tool_call_passes_non_rfem_tool_when_mcp_unavailable` 更新为通用行为：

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

添加 registry execution 测试：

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

- [ ] **步骤 4：运行测试，确认实现前失败**

运行：

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest tests/agent/test_runtime_mcp_middleware.py -q
```

预期：失败，因为 `awrap_model_call()` 和 `awrap_tool_call()` 仍会调用 `discover_tools()`，并且仍包含 RFEM-specific fallback behavior。

- [ ] **步骤 5：更新 `awrap_model_call()`**

把 `awrap_model_call()` 中对 `discover_tools()` 的使用替换为 registry lookup：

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

- [ ] **步骤 6：更新 `awrap_tool_call()`**

将整个方法替换为：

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

更新 RFEM-specific error text：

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

- [ ] **步骤 7：运行 middleware 测试**

运行：

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest tests/agent/test_runtime_mcp_middleware.py -q
```

预期：通过。

- [ ] **步骤 8：提交 middleware behavior**

```powershell
git add apps/agent-server/app/agent/params/middleware/runtime_mcp.py apps/agent-server/tests/agent/test_runtime_mcp_middleware.py
git commit -m "feat: scope runtime mcp tools through registry"
```

---

### 任务 4：替换固定 RFEM Endpoint 测试并刷新文档

**文件：**
- 修改：`apps/agent-server/tests/agent/test_mcp.py`
- 修改：`docs/architecture/windows-desktop-agent-core-loop.md`
- 修改：`docs/architecture/agent-server-architecture.md`
- 修改：`docs/current-architecture.md`
- 修改：`docs/DEVELOPMENT_TESTING.md`

**接口：**
- 消费：`RuntimeMCPConfigSource`、`build_mcp_server_config`
- 产出：当前态文档描述 `apps/agent-server/.mcp.json`，而不是固定 RFEM endpoint constants

- [ ] **步骤 1：替换 `test_mcp.py`**

将 `apps/agent-server/tests/agent/test_mcp.py` 替换为：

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

- [ ] **步骤 2：运行 focused tests，验证文档面向的行为**

运行：

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest tests/agent/test_mcp.py tests/agent/test_runtime_mcp_config.py tests/agent/test_runtime_mcp_middleware.py -q
```

预期：通过。

- [ ] **步骤 3：更新架构文档表述**

在 `docs/architecture/windows-desktop-agent-core-loop.md` 中，把 Agent Server 固定 RFEM endpoint 的 bullet 替换为：

```markdown
- 对第一方本地 MCP provider，Agent Server 从 `apps/agent-server/.mcp.json` 读取官方形态 `mcpServers` 连接配置，只接受 loopback `http` / `sse` endpoint，并通过 `langchain-mcp-adapters` 在模型调用和工具调用运行时发现/执行当前 MCP `tools/list` 可见的工具。Desktop/Tauri 仍是唯一的本地进程管理者，并通过本地 FastMCP custom route 控制 server-side tool visibility。Agent Server 不读取 Desktop Host runtime state，也不通过 `.mcp.json` 管理工具级 enable/disable。
```

在同一文档中，把 MCP server control-plane fixed endpoint bullet 替换为：

```markdown
- 对第一方本地 MCP provider，Agent Server 只消费 `apps/agent-server/.mcp.json` 中的 server 连接配置；它不安装、启动、停止或管理本地 MCP 进程，也不从 Desktop Host runtime state 推断 endpoint。
```

在 `docs/architecture/agent-server-architecture.md` 中，把固定 RFEM endpoint 表述替换为：

```markdown
`params/middleware/runtime_mcp.py` 通过 `apps/agent-server/.mcp.json` 的 `mcpServers` 连接配置发现本地 MCP tools，并通过 run-scoped registry 限定 runtime MCP tool execution。RFEM 只是示例第一方 provider，不再是 Agent Server middleware 的硬编码 endpoint 或工具名来源。
```

在 `docs/current-architecture.md` 中，把 RFEM MCP tools 段落替换为：

```markdown
- Runtime MCP tools：`apps/agent-server/.mcp.json` 声明 Agent Server 可连接的本地 MCP server；`apps/agent-server/app/agent/params/middleware/runtime_mcp.py` 通过 `langchain-mcp-adapters` 在 runtime model call 中注入当前 MCP `tools/list` 可见工具，并在 runtime tool call 中只处理 run-scoped registry 内的 MCP tools。Desktop/Tauri visibility 是唯一工具级启用控制；禁用工具必须通过 FastMCP visibility 从 MCP `tools/list` 中消失。
```

在 `docs/DEVELOPMENT_TESTING.md` 中，把 fixed endpoint guidance 替换为：

```markdown
Agent Server 在运行时读取 `apps/agent-server/.mcp.json`，并通过 `langchain-mcp-adapters` 连接其中声明的本地 loopback MCP endpoint 发现和执行 tools。手动联调时先复制 `apps/agent-server/.mcp.example.json` 为 `.mcp.json`，再确认 Desktop/Tauri 已启动对应 MCP server。Desktop/Tauri 只管理本地 FastMCP lifecycle 和 visibility，不编辑 Agent Server 的 `.mcp.json`。
```

- [ ] **步骤 4：搜索过时的 fixed RFEM config 引用**

运行：

```powershell
cd D:\AI\Opendesign
git grep -n -I -E "RFEM_MCP_ENDPOINT|RFEM_MCP_TOOL_NAMES|build_rfem_mcp_server_config|create_rfem_mcp_client|fixed local endpoint|固定.*RFEM.*endpoint" -- apps/agent-server docs
```

预期：`apps/agent-server` 中没有匹配；docs 中的匹配只允许保留在历史 `docs/superpowers/specs` 或 `docs/superpowers/plans` 中。

- [ ] **步骤 5：提交 test 和 docs refresh**

```powershell
git add apps/agent-server/tests/agent/test_mcp.py docs/architecture/windows-desktop-agent-core-loop.md docs/architecture/agent-server-architecture.md docs/current-architecture.md docs/DEVELOPMENT_TESTING.md
git commit -m "docs: document runtime mcp config source"
```

---

### 任务 5：完整验证和 Graph Update

**文件：**
- 修改：通过 `graphify update .` 更新 `graphify-out/**`

**接口：**
- 消费：所有 implementation tasks
- 产出：已验证实现和更新后的 code graph

- [ ] **步骤 1：运行 Agent Server focused tests**

运行：

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest tests/agent/test_runtime_mcp_config.py tests/agent/test_runtime_mcp_middleware.py tests/agent/test_mcp.py -q
```

预期：通过。

- [ ] **步骤 2：运行完整 Agent Server tests**

运行：

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest -q
```

预期：通过。

- [ ] **步骤 3：运行 graph update**

运行：

```powershell
cd D:\AI\Opendesign
graphify update .
```

预期：命令以 0 退出，并更新 `graphify-out`。

- [ ] **步骤 4：检查最终 git diff**

运行：

```powershell
cd D:\AI\Opendesign
git status --short
git diff --stat
```

预期：变更只包含本计划列出的文件和 graphify 输出。实施前已存在的无关 dirty files 保持不动，除非它们正好是本计划要求修改的同一批文件。

- [ ] **步骤 5：提交 verification graph update**

```powershell
git add graphify-out
git commit -m "chore: update graph after runtime mcp config registry"
```

如果 `graphify update .` 报告没有变更，则跳过该提交，并记录图谱输出已经是最新。

---

## 自检记录

- Spec 覆盖：config source、loopback-only validation、不支持 `allowedTools` / `disabledTools`、不设置 `tool_name_prefix`、Desktop/Tauri 作为唯一 visibility control、run-scoped registry、native tool pass-through、annotations-driven HITL、no-proxy HTTP client、docs updates 和 verification 都已映射到任务。
- 标记扫描：本计划不包含未解决标记或开放式实施步骤。
- 类型一致性：`RuntimeMCPServerConfig`、`RuntimeMCPConfigSnapshot`、`RuntimeMCPConfigSource`、`RuntimeMCPToolEntry`、`RuntimeMCPRegistry` 都在下游任务使用前先定义。
