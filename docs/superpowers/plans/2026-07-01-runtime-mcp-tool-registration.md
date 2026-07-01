# Runtime MCP Tool Registration 实施计划

> **给 agentic workers 的要求：** 必须使用 `superpowers:subagent-driven-development`（推荐）或 `superpowers:executing-plans` 按任务逐项执行本计划。步骤使用 checkbox（`- [ ]`）语法追踪进度。

**目标：** 将 RFEM MCP 工具从启动期预注册改为 LangChain 运行时发现/执行，并用 FastMCP annotations 驱动 HITL、用 FastMCP v3 server-level visibility 驱动前端工具启用/禁用。

**架构：** `dlubal-rfem` 仍是唯一第一方 FastMCP server，负责 tool schema、annotations、tags 和 visibility。Desktop/Tauri 只管理本地 FastMCP server 生命周期，并通过本地 FastMCP custom route 调用 `mcp.enable()` / `mcp.disable()`；Agent Server 不管理进程、不读取 MCP config、不保存 enabled tool list，只在每次运行时通过 `MultiServerMCPClient` 发现当前可见 tools。动态 MCP 工具注入、执行、HITL 审批由一个 LangChain `AgentMiddleware` 通过 `awrap_model_call` 和 `awrap_tool_call` 完成。

**技术栈：** Python 3.12、uv、FastMCP 3.4.x、`langchain-mcp-adapters`、LangChain OSS middleware、LangGraph interrupts、Deep Agents、pytest、Rust/Tauri、serde、React、Vitest、Testing Library、assistant-ui。

---

## 文件结构

- 修改 `apps/mcp-servers/dlubal-rfem/dlubal_rfem_mcp_server/app.py`：为每个 RFEM tool 增加 `ToolAnnotations`、tags、visibility snapshot helper 和本地 custom route。
- 修改 `apps/mcp-servers/dlubal-rfem/tests/test_app.py`：覆盖 annotations、tags、FastMCP server-level visibility 和 local visibility control route。
- 修改 `apps/desktop-host/src-tauri/src/domain/mcp_server.rs`：增加可序列化的 visible tool / visibility update 数据结构。
- 修改 `apps/desktop-host/src-tauri/src/services/health_check.rs`：把 MCP HTTP JSON-RPC helper 抽成可复用函数。
- 新建 `apps/desktop-host/src-tauri/src/services/mcp_tool_visibility.rs`：调用 FastMCP 本地 visibility route。
- 修改 `apps/desktop-host/src-tauri/src/services/mcp_server_runtime_registry.rs`：增加 list visible tools / set tool visibility 操作。
- 修改 `apps/desktop-host/src-tauri/src/commands/mcp_servers.rs`：暴露新的 Tauri commands。
- 修改 `apps/desktop-host/src-tauri/src/lib.rs`：注册新的 Tauri commands。
- 新建 `apps/desktop-host/src-tauri/tests/mcp_tool_visibility_tests.rs`：覆盖 Rust 侧 visibility request 形态。
- 修改 `apps/desktop-host/src/lib/commands.ts`：增加前端 command wrappers。
- 修改 `apps/desktop-host/src/lib/pluginCatalog.ts`：增加 `McpVisibleTool` 类型。
- 修改 `apps/desktop-host/src/mcp/McpServerManagerProvider.tsx`：保存每个 server 当前可见 tools，并暴露刷新/禁用函数。
- 修改 `apps/desktop-host/src/plugins/PluginDetailsView.tsx`：展示当前可见 tools，并提供禁用 switch。
- 修改 `apps/desktop-host/src/test/commands.test.ts`、`apps/desktop-host/src/test/PluginWorkspace.test.tsx`：覆盖前端命令和 UI toggle。
- 新建 `apps/agent-server/app/agent/params/middleware/runtime_mcp.py`：实现固定 endpoint runtime discovery、动态 tool execution、annotations policy 和 HITL decision handling。
- 修改 `apps/agent-server/app/agent/params/middleware/factory.py`：加入 `RuntimeMCPToolsMiddleware`。
- 修改 `apps/agent-server/app/agent/params/tools/factory.py`：移除 MCP startup tool loading。
- 修改 `apps/agent-server/app/agent/params/tools/__init__.py`：停止导出 `load_mcp_tools`。
- 修改 `apps/agent-server/app/agent/params/assembly.py`：移除 `mcp_server_config` 参数，不再按 MCP tool names 生成 `interrupt_on`。
- 修改 `apps/agent-server/app/agent/agent.py`：移除 `OPENDESIGN_MCP_SERVER_CONFIG_PATH` / config-file 读取。
- 修改或删除 `apps/agent-server/app/agent/params/tools/mcp.py`：不再作为 RFEM runtime path。
- 修改 `apps/agent-server/app/agent/params/interrupt_on/policy.py`：删除 RFEM prefix 策略，只保留静态本地工具策略。
- 新建 `apps/agent-server/tests/agent/test_runtime_mcp_middleware.py`：覆盖 runtime discovery、visibility-hidden tools、annotations policy 和 HITL decisions。
- 修改 `apps/agent-server/tests/agent/test_params.py`、`apps/agent-server/tests/agent/test_mcp.py`、`apps/agent-server/tests/agent/test_mcp_missing_interrupt_contract.py`：锁定新的 no-config runtime path。
- 修改 `docs/architecture/windows-desktop-agent-core-loop.md`、`docs/current-architecture.md`、`docs/architecture/agent-server-architecture.md`、`docs/architecture/agent-harness-contract.md`：同步架构事实源。

## 任务

### 任务 1：为 RFEM FastMCP Tools 增加 Annotations 和 Tags

**文件：**
- 修改：`apps/mcp-servers/dlubal-rfem/dlubal_rfem_mcp_server/app.py`
- 修改：`apps/mcp-servers/dlubal-rfem/tests/test_app.py`

- [ ] **步骤 1：先写失败测试**

在 `apps/mcp-servers/dlubal-rfem/tests/test_app.py` 追加：

```python
@pytest.mark.asyncio
async def test_rfem_tools_expose_annotations_and_tags(tmp_path: Path) -> None:
    app = create_app(
        make_settings(tmp_path),
        session=SimpleNamespace(is_connected=True),
        history=ToolHistoryStore(tmp_path / "recent.json"),
        catalog=MagicMock(),
        objects=make_objects(),
    )

    tools = await list_tools_by_name(app)

    for name in TOOL_NAMES:
        assert tools[name].annotations is not None, name
        assert tools[name].tags, name
        assert "rfem" in tools[name].tags

    assert tools["dlubal_rfem_get_active_model_info"].annotations.readOnlyHint is True
    assert tools["dlubal_rfem_get_object"].annotations.readOnlyHint is True
    assert tools["dlubal_rfem_get_pydantic_schema"].annotations.readOnlyHint is True

    assert tools["dlubal_rfem_create_object"].annotations.readOnlyHint is False
    assert tools["dlubal_rfem_create_object"].annotations.destructiveHint is False
    assert tools["dlubal_rfem_update_object"].annotations.destructiveHint is False

    assert tools["dlubal_rfem_delete_object"].annotations.readOnlyHint is False
    assert tools["dlubal_rfem_delete_object"].annotations.destructiveHint is True
    assert tools["dlubal_rfem_close_all_models"].annotations.destructiveHint is True

    assert tools["dlubal_rfem_run_calculation"].annotations.readOnlyHint is False
    assert tools["dlubal_rfem_run_calculation"].annotations.destructiveHint is False
    assert tools["dlubal_rfem_run_rfem_script"].annotations.readOnlyHint is False
    assert tools["dlubal_rfem_run_rfem_script"].annotations.destructiveHint is True


@pytest.mark.asyncio
async def test_rfem_tools_have_visibility_group_tags(tmp_path: Path) -> None:
    app = create_app(
        make_settings(tmp_path),
        session=SimpleNamespace(is_connected=True),
        history=ToolHistoryStore(tmp_path / "recent.json"),
        catalog=MagicMock(),
        objects=make_objects(),
    )

    tools = await list_tools_by_name(app)

    assert {"rfem", "read"}.issubset(tools["dlubal_rfem_get_object"].tags)
    assert {"rfem", "write", "create"}.issubset(
        tools["dlubal_rfem_create_object"].tags
    )
    assert {"rfem", "write", "update"}.issubset(
        tools["dlubal_rfem_update_object"].tags
    )
    assert {"rfem", "destructive", "delete"}.issubset(
        tools["dlubal_rfem_delete_object"].tags
    )
    assert {"rfem", "execute", "calculation"}.issubset(
        tools["dlubal_rfem_run_calculation"].tags
    )
    assert {"rfem", "execute", "script", "destructive"}.issubset(
        tools["dlubal_rfem_run_rfem_script"].tags
    )
```

- [ ] **步骤 2：运行测试，确认失败**

```powershell
cd D:\AI\Opendesign\apps\mcp-servers\dlubal-rfem
uv run --extra test python -m pytest tests/test_app.py -q
```

预期：新增测试失败，因为当前 tool 未设置 annotations 或 tags。

- [ ] **步骤 3：增加 annotations helper**

在 `apps/mcp-servers/dlubal-rfem/dlubal_rfem_mcp_server/app.py` 的 import 区增加：

```python
from mcp.types import ToolAnnotations
```

在 `TOOL_NAMES` 后增加：

```python
def read_annotations(title: str) -> ToolAnnotations:
    return ToolAnnotations(title=title, readOnlyHint=True, openWorldHint=True)


def write_annotations(title: str) -> ToolAnnotations:
    return ToolAnnotations(
        title=title,
        readOnlyHint=False,
        destructiveHint=False,
        idempotentHint=False,
        openWorldHint=True,
    )


def destructive_annotations(title: str) -> ToolAnnotations:
    return ToolAnnotations(
        title=title,
        readOnlyHint=False,
        destructiveHint=True,
        idempotentHint=False,
        openWorldHint=True,
    )


TOOL_METADATA = {
    "dlubal_rfem_start_rfem": (write_annotations("Start RFEM"), {"rfem", "external_effect"}),
    "dlubal_rfem_health_check": (read_annotations("Read RFEM health"), {"rfem", "read", "health"}),
    "dlubal_rfem_get_active_model_info": (read_annotations("Read active RFEM model"), {"rfem", "read"}),
    "dlubal_rfem_run_calculation": (write_annotations("Run RFEM calculation"), {"rfem", "execute", "calculation"}),
    "dlubal_rfem_run_rfem_script": (destructive_annotations("Run RFEM script"), {"rfem", "execute", "script", "destructive"}),
    "dlubal_rfem_close_all_models": (destructive_annotations("Close all RFEM models"), {"rfem", "destructive"}),
    "dlubal_rfem_create_model": (write_annotations("Create RFEM model"), {"rfem", "write", "create"}),
    "dlubal_rfem_get_object_list": (read_annotations("Read RFEM objects"), {"rfem", "read"}),
    "dlubal_rfem_get_object_id_list": (read_annotations("Read RFEM object ids"), {"rfem", "read"}),
    "dlubal_rfem_get_object": (read_annotations("Read RFEM object"), {"rfem", "read"}),
    "dlubal_rfem_update_object_list": (write_annotations("Update RFEM objects"), {"rfem", "write", "update"}),
    "dlubal_rfem_update_object": (write_annotations("Update RFEM object"), {"rfem", "write", "update"}),
    "dlubal_rfem_delete_object_list": (destructive_annotations("Delete RFEM objects"), {"rfem", "destructive", "delete"}),
    "dlubal_rfem_delete_object": (destructive_annotations("Delete RFEM object"), {"rfem", "destructive", "delete"}),
    "dlubal_rfem_create_object_list": (write_annotations("Create RFEM objects"), {"rfem", "write", "create"}),
    "dlubal_rfem_create_object": (write_annotations("Create RFEM object"), {"rfem", "write", "create"}),
    "dlubal_rfem_list_dlubal_api_files": (read_annotations("List Dlubal API schema files"), {"rfem", "read", "schema"}),
    "dlubal_rfem_get_pydantic_schema": (read_annotations("Read Dlubal Pydantic schema"), {"rfem", "read", "schema"}),
}
```

- [ ] **步骤 4：给每个 `@app.tool` 增加 annotations 和 tags**

每个 tool decorator 按 tool name 使用 `TOOL_METADATA`。示例：

```python
@app.tool(
    name="dlubal_rfem_get_object",
    description="Read one RFEM object.",
    annotations=TOOL_METADATA["dlubal_rfem_get_object"][0],
    tags=TOOL_METADATA["dlubal_rfem_get_object"][1],
)
```

所有 18 个 RFEM tools 都必须显式设置 `annotations` 和 `tags`。

- [ ] **步骤 5：运行 RFEM MCP 测试**

```powershell
cd D:\AI\Opendesign\apps\mcp-servers\dlubal-rfem
uv run --extra test python -m pytest tests/test_app.py -q
```

预期：`tests/test_app.py` 全部通过。

- [ ] **步骤 6：提交**

```powershell
git add apps/mcp-servers/dlubal-rfem/dlubal_rfem_mcp_server/app.py apps/mcp-servers/dlubal-rfem/tests/test_app.py
git commit -m "feat: annotate RFEM MCP tools"
```

### 任务 2：实现 FastMCP Server-Level Visibility Route

**文件：**
- 修改：`apps/mcp-servers/dlubal-rfem/dlubal_rfem_mcp_server/app.py`
- 修改：`apps/mcp-servers/dlubal-rfem/tests/test_app.py`

- [ ] **步骤 1：先写 visibility 失败测试**

在 `tests/test_app.py` 追加：

```python
@pytest.mark.asyncio
async def test_fastmcp_visibility_disable_and_enable_tool(tmp_path: Path) -> None:
    app = create_app(
        make_settings(tmp_path),
        session=SimpleNamespace(is_connected=True),
        history=ToolHistoryStore(tmp_path / "recent.json"),
        catalog=MagicMock(),
        objects=make_objects(),
    )

    app.disable(keys={"tool:dlubal_rfem_run_rfem_script"})
    disabled_tools = await list_tools_by_name(app)

    assert "dlubal_rfem_run_rfem_script" not in disabled_tools

    app.enable(keys={"tool:dlubal_rfem_run_rfem_script"})
    enabled_tools = await list_tools_by_name(app)

    assert "dlubal_rfem_run_rfem_script" in enabled_tools


@pytest.mark.asyncio
async def test_disabled_tool_cannot_be_called(tmp_path: Path) -> None:
    app = create_app(
        make_settings(tmp_path),
        session=SimpleNamespace(is_connected=True),
        history=ToolHistoryStore(tmp_path / "recent.json"),
        catalog=MagicMock(),
        objects=make_objects(),
    )
    app.disable(keys={"tool:dlubal_rfem_run_rfem_script"})

    async with Client(app) as client:
        result = await client.call_tool(
            "dlubal_rfem_run_rfem_script",
            {"code": "print('blocked')"},
        )

    assert result.is_error is True


@pytest.mark.asyncio
async def test_visible_tool_snapshot_marks_visible_tools(tmp_path: Path) -> None:
    app = create_app(
        make_settings(tmp_path),
        session=SimpleNamespace(is_connected=True),
        history=ToolHistoryStore(tmp_path / "recent.json"),
        catalog=MagicMock(),
        objects=make_objects(),
    )
    app.disable(keys={"tool:dlubal_rfem_run_rfem_script"})

    snapshot = await app_visibility_snapshot(app)
    tool_names = {tool["name"] for tool in snapshot["tools"]}

    assert snapshot["serverId"] == PROVIDER_ID
    assert "dlubal_rfem_health_check" in tool_names
    assert "dlubal_rfem_run_rfem_script" not in tool_names
    assert all(tool["key"] == "tool:" + tool["name"] for tool in snapshot["tools"])
```

- [ ] **步骤 2：运行测试，确认失败**

```powershell
cd D:\AI\Opendesign\apps\mcp-servers\dlubal-rfem
uv run --extra test python -m pytest tests/test_app.py::test_fastmcp_visibility_disable_and_enable_tool tests/test_app.py::test_visible_tool_snapshot_marks_visible_tools -q
```

预期：`app_visibility_snapshot` 未定义。

- [ ] **步骤 3：增加 key 规范化和 snapshot helper**

在 `app.py` 的 `TOOL_METADATA` 后增加：

```python
def tool_key(tool_name_or_key: str) -> str:
    value = tool_name_or_key.strip()
    return value if value.startswith("tool:") else f"tool:{value}"


def tool_name_from_key(tool_name_or_key: str) -> str:
    return tool_key(tool_name_or_key).removeprefix("tool:")


async def app_visibility_snapshot(app: FastMCP) -> dict[str, Any]:
    tools = await app.list_tools()
    return {
        "serverId": PROVIDER_ID,
        "tools": [
            {
                "key": tool.key,
                "name": tool.name,
                "title": getattr(tool.annotations, "title", None)
                if tool.annotations is not None
                else tool.name,
                "description": tool.description,
                "tags": sorted(tool.tags),
                "annotations": tool.annotations.model_dump()
                if tool.annotations is not None
                else {},
            }
            for tool in tools
        ],
    }
```

- [ ] **步骤 4：增加本地 custom route**

在 `create_app(...)` 内、`return app` 前增加：

```python
    @app.custom_route("/opendesign/visibility/tools", methods=["GET", "POST"])
    async def visibility_tools_route(request):
        from starlette.responses import JSONResponse

        if request.method == "GET":
            return JSONResponse(await app_visibility_snapshot(app))

        payload = await request.json()
        tool_name = str(payload.get("toolName") or payload.get("key") or "")
        enabled = bool(payload.get("enabled"))
        key = tool_key(tool_name)
        if tool_name_from_key(key) not in TOOL_NAMES:
            return JSONResponse(
                {
                    "ok": False,
                    "error": f"Unknown RFEM MCP tool: {tool_name}",
                    "snapshot": await app_visibility_snapshot(app),
                },
                status_code=400,
            )

        if enabled:
            app.enable(keys={key})
        else:
            app.disable(keys={key})
        return JSONResponse(
            {
                "ok": True,
                "toolName": tool_name_from_key(key),
                "enabled": enabled,
                "snapshot": await app_visibility_snapshot(app),
            }
        )
```

- [ ] **步骤 5：运行 RFEM MCP 测试**

```powershell
cd D:\AI\Opendesign\apps\mcp-servers\dlubal-rfem
uv run --extra test python -m pytest tests/test_app.py -q
```

预期：RFEM FastMCP 测试全部通过。

- [ ] **步骤 6：提交**

```powershell
git add apps/mcp-servers/dlubal-rfem/dlubal_rfem_mcp_server/app.py apps/mcp-servers/dlubal-rfem/tests/test_app.py
git commit -m "feat: add RFEM MCP visibility route"
```

### 任务 3：实现 Tauri Visibility 控制面

**文件：**
- 修改：`apps/desktop-host/src-tauri/src/domain/mcp_server.rs`
- 修改：`apps/desktop-host/src-tauri/src/services/health_check.rs`
- 新建：`apps/desktop-host/src-tauri/src/services/mcp_tool_visibility.rs`
- 修改：`apps/desktop-host/src-tauri/src/services/mod.rs`
- 修改：`apps/desktop-host/src-tauri/src/services/mcp_server_runtime_registry.rs`
- 修改：`apps/desktop-host/src-tauri/src/commands/mcp_servers.rs`
- 修改：`apps/desktop-host/src-tauri/src/lib.rs`
- 新建：`apps/desktop-host/src-tauri/tests/mcp_tool_visibility_tests.rs`

- [ ] **步骤 1：先写 Rust 失败测试**

创建 `apps/desktop-host/src-tauri/tests/mcp_tool_visibility_tests.rs`：

```rust
use opendesign_desktop_host::services::mcp_tool_visibility::{
    visibility_control_path, visibility_request_body,
};

#[test]
fn visibility_control_path_is_local_fastmcp_route() {
    assert_eq!(
        visibility_control_path("http://127.0.0.1:8765/mcp"),
        "/opendesign/visibility/tools"
    );
}

#[test]
fn visibility_request_body_uses_tool_name_and_enabled_flag() {
    let body = visibility_request_body("dlubal_rfem_run_rfem_script", false);

    assert_eq!(
        body,
        r#"{"toolName":"dlubal_rfem_run_rfem_script","enabled":false}"#
    );
}
```

- [ ] **步骤 2：运行测试，确认失败**

```powershell
cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo test mcp_tool_visibility --test mcp_tool_visibility_tests
```

预期：编译失败，因为 `mcp_tool_visibility` 模块不存在。

- [ ] **步骤 3：增加 Rust domain 类型**

在 `apps/desktop-host/src-tauri/src/domain/mcp_server.rs` 增加：

```rust
#[derive(Debug, Clone, serde::Serialize, serde::Deserialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub struct McpVisibleTool {
    pub key: String,
    pub name: String,
    pub title: Option<String>,
    pub description: Option<String>,
    pub tags: Vec<String>,
}

#[derive(Debug, Clone, serde::Serialize, serde::Deserialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub struct McpVisibleToolsSnapshot {
    pub server_id: String,
    pub tools: Vec<McpVisibleTool>,
}
```

- [ ] **步骤 4：增加 visibility service**

创建 `apps/desktop-host/src-tauri/src/services/mcp_tool_visibility.rs`：

```rust
use anyhow::{anyhow, Result};

use crate::domain::mcp_server::McpVisibleToolsSnapshot;

use super::health_check::{parse_http_endpoint, send_http_json, HttpEndpoint};

pub fn visibility_control_path(_mcp_endpoint: &str) -> &'static str {
    "/opendesign/visibility/tools"
}

pub fn visibility_request_body(tool_name: &str, enabled: bool) -> String {
    serde_json::json!({
        "toolName": tool_name,
        "enabled": enabled,
    })
    .to_string()
}

pub async fn list_visible_mcp_tools(endpoint: &str) -> Result<McpVisibleToolsSnapshot> {
    let endpoint = visibility_endpoint(endpoint)?;
    let response = tokio::task::spawn_blocking(move || {
        send_http_json(&endpoint, "GET", None, None)
    })
    .await??;
    if !(200..300).contains(&response.status_code) {
        return Err(anyhow!("FastMCP visibility route returned HTTP {}", response.status_code));
    }
    Ok(serde_json::from_str(&response.body)?)
}

pub async fn set_mcp_tool_visibility(
    endpoint: &str,
    tool_name: &str,
    enabled: bool,
) -> Result<McpVisibleToolsSnapshot> {
    let endpoint = visibility_endpoint(endpoint)?;
    let body = visibility_request_body(tool_name, enabled);
    let response = tokio::task::spawn_blocking(move || {
        send_http_json(&endpoint, "POST", Some(&body), None)
    })
    .await??;
    if !(200..300).contains(&response.status_code) {
        return Err(anyhow!("FastMCP visibility route returned HTTP {}", response.status_code));
    }
    let value: serde_json::Value = serde_json::from_str(&response.body)?;
    if value.get("ok").and_then(serde_json::Value::as_bool) == Some(false) {
        let error = value
            .get("error")
            .and_then(serde_json::Value::as_str)
            .unwrap_or("FastMCP visibility update failed");
        return Err(anyhow!(error.to_string()));
    }
    let snapshot = value.get("snapshot").cloned().unwrap_or(value);
    Ok(serde_json::from_value(snapshot)?)
}

fn visibility_endpoint(mcp_endpoint: &str) -> Result<HttpEndpoint> {
    let mut endpoint = parse_http_endpoint(mcp_endpoint)?;
    endpoint.path = visibility_control_path(mcp_endpoint).to_string();
    Ok(endpoint)
}
```

- [ ] **步骤 5：复用 HTTP helper**

在 `apps/desktop-host/src-tauri/src/services/health_check.rs` 中，把以下类型/函数改为 `pub`：

```rust
pub struct HttpEndpoint {
    pub host: String,
    pub port: u16,
    pub path: String,
}

pub struct HttpResponse {
    pub status_code: u16,
    pub headers: HashMap<String, String>,
    pub body: String,
}

pub fn send_http_json(...)
pub fn parse_http_endpoint(...)
```

`ensure_success`、`parse_json_rpc_response` 和 chunk decoding 继续保持私有。

- [ ] **步骤 6：注册 service 和 Tauri commands**

在 `apps/desktop-host/src-tauri/src/services/mod.rs` 增加：

```rust
pub mod mcp_tool_visibility;
```

在 `mcp_server_runtime_registry.rs` 增加：

```rust
pub async fn list_registered_mcp_tools(server_id: &str) -> Result<McpVisibleToolsSnapshot> {
    let registry = default_mcp_server_runtime_registry();
    let endpoint = registry.get(server_id)?.health_spec()?.endpoint;
    list_visible_mcp_tools(&endpoint).await
}

pub async fn set_registered_mcp_tool_visibility(
    server_id: &str,
    tool_name: &str,
    enabled: bool,
) -> Result<McpVisibleToolsSnapshot> {
    let registry = default_mcp_server_runtime_registry();
    let endpoint = registry.get(server_id)?.health_spec()?.endpoint;
    set_mcp_tool_visibility(&endpoint, tool_name, enabled).await
}
```

在 `commands/mcp_servers.rs` 增加：

```rust
#[tauri::command]
pub async fn list_mcp_tools(server_id: String) -> Result<McpVisibleToolsSnapshot, String> {
    list_registered_mcp_tools(&server_id)
        .await
        .map_err(|error| error.to_string())
}

#[tauri::command]
pub async fn set_mcp_tool_visibility(
    server_id: String,
    tool_name: String,
    enabled: bool,
) -> Result<McpVisibleToolsSnapshot, String> {
    set_registered_mcp_tool_visibility(&server_id, &tool_name, enabled)
        .await
        .map_err(|error| error.to_string())
}
```

在 `src-tauri/src/lib.rs` 的 `tauri::generate_handler![...]` 注册 `list_mcp_tools` 和 `set_mcp_tool_visibility`。

- [ ] **步骤 7：运行 Rust 测试**

```powershell
cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo test mcp_tool_visibility
cargo test
```

预期：Rust 测试全部通过。

- [ ] **步骤 8：提交**

```powershell
git add apps/desktop-host/src-tauri/src apps/desktop-host/src-tauri/tests/mcp_tool_visibility_tests.rs
git commit -m "feat: add MCP tool visibility commands"
```

### 任务 4：前端展示当前可见 Tools 并支持禁用

**文件：**
- 修改：`apps/desktop-host/src/lib/pluginCatalog.ts`
- 修改：`apps/desktop-host/src/lib/commands.ts`
- 修改：`apps/desktop-host/src/mcp/McpServerManagerProvider.tsx`
- 修改：`apps/desktop-host/src/plugins/PluginDetailsView.tsx`
- 修改：`apps/desktop-host/src/test/commands.test.ts`
- 修改：`apps/desktop-host/src/test/PluginWorkspace.test.tsx`

- [ ] **步骤 1：先写 command 失败测试**

在 `apps/desktop-host/src/test/commands.test.ts` 增加 imports：

```ts
import {
  installMcpServer,
  listMcpTools,
  listPlugins,
  listRecentToolCalls,
  refreshMcpHealth,
  setMcpToolVisibility,
  startAgentServer,
  startMcpServer,
  stopMcpServer,
} from "../lib/commands";
```

增加测试：

```ts
it("uses MCP tool visibility commands", async () => {
  const snapshot = { serverId: "server-a", tools: [] };
  vi.mocked(invoke).mockResolvedValue(snapshot);

  await expect(listMcpTools("server-a")).resolves.toBe(snapshot);
  await expect(
    setMcpToolVisibility("server-a", "dlubal_rfem_run_rfem_script", false),
  ).resolves.toBe(snapshot);

  expect(invoke).toHaveBeenNthCalledWith(1, "list_mcp_tools", {
    serverId: "server-a",
  });
  expect(invoke).toHaveBeenNthCalledWith(2, "set_mcp_tool_visibility", {
    serverId: "server-a",
    toolName: "dlubal_rfem_run_rfem_script",
    enabled: false,
  });
});
```

- [ ] **步骤 2：增加 frontend 类型和 command wrapper**

在 `apps/desktop-host/src/lib/pluginCatalog.ts` 增加：

```ts
export type McpVisibleTool = {
  key: string;
  name: string;
  title?: string;
  description?: string;
  tags: string[];
};

export type McpVisibleToolsSnapshot = {
  serverId: string;
  tools: McpVisibleTool[];
};
```

在 `apps/desktop-host/src/lib/commands.ts` 增加：

```ts
import type {
  McpVisibleToolsSnapshot,
  PluginCatalogEntry,
} from "./pluginCatalog";

export function listMcpTools(serverId: string): Promise<McpVisibleToolsSnapshot> {
  return invoke("list_mcp_tools", { serverId });
}

export function setMcpToolVisibility(
  serverId: string,
  toolName: string,
  enabled: boolean,
): Promise<McpVisibleToolsSnapshot> {
  return invoke("set_mcp_tool_visibility", { serverId, toolName, enabled });
}
```

- [ ] **步骤 3：扩展 MCP manager provider**

在 `McpServerManagerProvider.tsx`：

```ts
import {
  installMcpServer,
  listMcpTools,
  listPlugins,
  listRecentToolCalls,
  refreshMcpHealth,
  setMcpToolVisibility,
  startMcpServer,
  stopMcpServer,
} from "@/lib/commands";
import type {
  McpVisibleTool,
  PluginCatalogEntry,
} from "@/lib/pluginCatalog";
```

扩展 context 类型：

```ts
visibleToolsForServer: (serverId: string) => McpVisibleTool[];
refreshTools: (serverId: string) => Promise<void>;
setToolVisibility: (
  serverId: string,
  toolName: string,
  enabled: boolean,
) => Promise<void>;
```

增加 state 和 callbacks：

```ts
const [visibleTools, setVisibleTools] = useState<Record<string, McpVisibleTool[]>>({});

const refreshTools = useCallback(async (serverId: string) => {
  const snapshot = await listMcpTools(serverId);
  setVisibleTools((previous) => ({
    ...previous,
    [serverId]: snapshot.tools,
  }));
}, []);

const setToolVisibility = useCallback(
  async (serverId: string, toolName: string, enabled: boolean) => {
    setMutatingServerId(serverId);
    setError(null);
    try {
      const snapshot = await setMcpToolVisibility(serverId, toolName, enabled);
      setVisibleTools((previous) => ({
        ...previous,
        [serverId]: snapshot.tools,
      }));
    } catch (caught) {
      setError(errorMessage(caught));
    } finally {
      setMutatingServerId(null);
    }
  },
  [],
);

const visibleToolsForServer = useCallback(
  (serverId: string) => visibleTools[serverId] ?? [],
  [visibleTools],
);
```

成功启动 server 或 refresh health 为 running 后，调用 `void refreshTools(serverId)`。

- [ ] **步骤 4：先写 UI 失败测试**

在 `PluginWorkspace.test.tsx` 扩展 mocks：

```ts
visibleTools: [] as McpVisibleTool[],
refreshTools: vi.fn(),
setToolVisibility: vi.fn(),
```

扩展 mocked provider value：

```ts
visibleToolsForServer: () => mocks.visibleTools,
refreshTools: mocks.refreshTools,
setToolVisibility: mocks.setToolVisibility,
```

增加测试：

```ts
it("shows visible MCP tools and disables a selected tool", async () => {
  const user = userEvent.setup();
  mocks.catalog = [rfemPlugin("installed")];
  mocks.server = {
    serverId: RFEM_SERVER_ID,
    status: "running",
    url: "http://127.0.0.1:8765/mcp",
  };
  mocks.visibleTools = [
    {
      key: "tool:dlubal_rfem_health_check",
      name: "dlubal_rfem_health_check",
      title: "Read RFEM health",
      description: "Read MCP server and RFEM connection health.",
      tags: ["rfem", "read", "health"],
    },
    {
      key: "tool:dlubal_rfem_run_rfem_script",
      name: "dlubal_rfem_run_rfem_script",
      title: "Run RFEM script",
      description: "Execute validated Python with app, rfem, and math.",
      tags: ["rfem", "execute", "script", "destructive"],
    },
  ];

  render(<PluginDetailsView pluginId={RFEM_SERVER_ID} />);

  expect(screen.getByRole("heading", { name: "MCP 工具" })).toBeInTheDocument();
  expect(screen.getByText("Read RFEM health")).toBeInTheDocument();
  expect(screen.getByText("Run RFEM script")).toBeInTheDocument();

  await user.click(
    screen.getByRole("switch", { name: "禁用 dlubal_rfem_run_rfem_script" }),
  );

  expect(mocks.setToolVisibility).toHaveBeenCalledWith(
    RFEM_SERVER_ID,
    "dlubal_rfem_run_rfem_script",
    false,
  );
});
```

- [ ] **步骤 5：在插件详情页展示 tool list**

在 `PluginDetailsView.tsx` 中：

```ts
const visibleTools = manager.visibleToolsForServer(plugin.id);
```

在“最近调用”前增加：

```tsx
{isRunning ? (
  <section className="space-y-2">
    <div className="flex items-center justify-between gap-3">
      <h2 className="text-sm font-medium">MCP 工具</h2>
      <Button
        type="button"
        variant="outline"
        size="sm"
        onClick={() => void manager.refreshTools(plugin.id)}
        disabled={isMutating}
      >
        <RefreshCwIcon className="size-4" />
        刷新工具
      </Button>
    </div>
    <ul className="space-y-1.5" aria-label="MCP 工具">
      {visibleTools.map((tool) => (
        <li
          key={tool.key}
          className="flex items-center justify-between gap-3 rounded-lg border border-border/60 px-3 py-2 text-xs"
        >
          <div className="min-w-0">
            <div className="truncate font-medium">{tool.title || tool.name}</div>
            <div className="truncate font-mono text-muted-foreground">{tool.name}</div>
            <div className="mt-1 flex flex-wrap gap-1 text-muted-foreground">
              {tool.tags.map((tag) => (
                <span key={tag} className="rounded border px-1 py-0.5">
                  {tag}
                </span>
              ))}
            </div>
          </div>
          <button
            type="button"
            role="switch"
            aria-checked="true"
            aria-label={"禁用 " + tool.name}
            disabled={isMutating}
            onClick={() =>
              void manager.setToolVisibility(plugin.id, tool.name, false)
            }
            className="inline-flex h-6 w-10 items-center rounded-full bg-emerald-600 px-1"
          >
            <span className="size-4 translate-x-4 rounded-full bg-white" />
          </button>
        </li>
      ))}
      {visibleTools.length === 0 ? (
        <li className="rounded-lg border border-dashed px-3 py-6 text-center text-sm text-muted-foreground">
          当前没有可见工具
        </li>
      ) : null}
    </ul>
  </section>
) : null}
```

第一版只展示当前可见 tools；禁用后 tool 从 FastMCP `tools/list` 消失，因此不会再展示。

- [ ] **步骤 6：运行前端测试**

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- commands.test.ts PluginWorkspace.test.tsx
```

预期：测试通过。

- [ ] **步骤 7：提交**

```powershell
git add apps/desktop-host/src/lib apps/desktop-host/src/mcp apps/desktop-host/src/plugins apps/desktop-host/src/test
git commit -m "feat: show and toggle visible MCP tools"
```

### 任务 5：实现 Agent Server Runtime MCP Discovery Middleware

**文件：**
- 新建：`apps/agent-server/app/agent/params/middleware/runtime_mcp.py`
- 新建：`apps/agent-server/tests/agent/test_runtime_mcp_middleware.py`
- 修改：`apps/agent-server/app/agent/params/middleware/factory.py`

- [ ] **步骤 1：先写 runtime discovery 失败测试**

创建 `apps/agent-server/tests/agent/test_runtime_mcp_middleware.py`：

```python
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pytest
from langchain_core.tools import tool
from langgraph.runtime import Runtime

from app.agent.params.context_schema import AgentRuntimeContext
from app.agent.params.middleware.runtime_mcp import (
    RFEM_MCP_ENDPOINT,
    RFEM_MCP_SERVER_NAME,
    RuntimeMCPToolsMiddleware,
    build_rfem_mcp_server_config,
)


@tool
def static_tool() -> str:
    """Static tool."""
    return "static"


@tool
def dynamic_tool() -> str:
    """Dynamic MCP tool."""
    return "dynamic"


@dataclass
class FakeModelRequest:
    runtime: Runtime
    tools: list[Any]

    def override(self, **kwargs: Any) -> "FakeModelRequest":
        return FakeModelRequest(
            runtime=kwargs.get("runtime", self.runtime),
            tools=kwargs.get("tools", self.tools),
        )


class FakeClient:
    def __init__(self, tools: list[Any] | Exception) -> None:
        self.tools = tools

    async def get_tools(self) -> list[Any]:
        if isinstance(self.tools, Exception):
            raise self.tools
        return self.tools


def tool_names(tools: list[Any]) -> list[str]:
    return [tool.name for tool in tools]


def test_rfem_mcp_server_config_is_fixed() -> None:
    assert build_rfem_mcp_server_config() == {
        RFEM_MCP_SERVER_NAME: {
            "transport": "http",
            "url": RFEM_MCP_ENDPOINT,
        }
    }
    assert RFEM_MCP_ENDPOINT == "http://127.0.0.1:8765/mcp"


@pytest.mark.asyncio
async def test_awrap_model_call_injects_runtime_mcp_tools() -> None:
    middleware = RuntimeMCPToolsMiddleware(
        client_factory=lambda: FakeClient([dynamic_tool])
    )
    request = FakeModelRequest(
        runtime=Runtime(context=AgentRuntimeContext()),
        tools=[static_tool],
    )

    async def handler(updated: FakeModelRequest) -> list[str]:
        return tool_names(updated.tools)

    assert await middleware.awrap_model_call(request, handler) == [
        "static_tool",
        "dynamic_tool",
    ]


@pytest.mark.asyncio
async def test_awrap_model_call_ignores_unavailable_endpoint() -> None:
    middleware = RuntimeMCPToolsMiddleware(
        client_factory=lambda: FakeClient(ConnectionError("down"))
    )
    request = FakeModelRequest(
        runtime=Runtime(context=AgentRuntimeContext()),
        tools=[static_tool],
    )

    async def handler(updated: FakeModelRequest) -> list[str]:
        return tool_names(updated.tools)

    assert await middleware.awrap_model_call(request, handler) == ["static_tool"]
```

- [ ] **步骤 2：运行测试，确认失败**

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest tests/agent/test_runtime_mcp_middleware.py -q
```

预期：`runtime_mcp.py` 不存在，import 失败。

- [ ] **步骤 3：实现 runtime discovery middleware**

创建 `apps/agent-server/app/agent/params/middleware/runtime_mcp.py`：

```python
from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from typing import Any

from langchain.agents.middleware import AgentMiddleware, ModelRequest, ModelResponse
from langchain_core.tools import BaseTool
from langchain_mcp_adapters.client import MultiServerMCPClient

RFEM_MCP_SERVER_NAME = "dlubal_rfem"
RFEM_MCP_ENDPOINT = "http://127.0.0.1:8765/mcp"


def build_rfem_mcp_server_config() -> dict[str, dict[str, str]]:
    return {
        RFEM_MCP_SERVER_NAME: {
            "transport": "http",
            "url": RFEM_MCP_ENDPOINT,
        }
    }


def create_rfem_mcp_client() -> MultiServerMCPClient:
    return MultiServerMCPClient(
        build_rfem_mcp_server_config(),
        tool_name_prefix=False,
    )


def tool_name(tool: object) -> str:
    return str(getattr(tool, "name", ""))


class RuntimeMCPToolsMiddleware(AgentMiddleware):
    def __init__(
        self,
        *,
        client_factory: Callable[[], Any] = create_rfem_mcp_client,
        logger: logging.Logger | None = None,
    ) -> None:
        self.client_factory = client_factory
        self.logger = logger or logging.getLogger(__name__)

    async def discover_tools(self) -> list[BaseTool]:
        client = self.client_factory()
        return list(await client.get_tools())

    async def awrap_model_call(
        self,
        request: ModelRequest,
        handler: Callable[[ModelRequest], Awaitable[ModelResponse]],
    ) -> ModelResponse:
        try:
            mcp_tools = await self.discover_tools()
        except Exception as error:
            self.logger.info(
                "RFEM MCP tools unavailable during runtime discovery: %s",
                error,
            )
            return await handler(request)

        existing = {tool_name(tool) for tool in request.tools}
        merged = list(request.tools) + [
            tool for tool in mcp_tools if tool_name(tool) not in existing
        ]
        return await handler(request.override(tools=merged))
```

- [ ] **步骤 4：加入 middleware factory**

在 `apps/agent-server/app/agent/params/middleware/factory.py` 引入：

```python
from app.agent.params.middleware.runtime_mcp import RuntimeMCPToolsMiddleware
```

在 middleware list 中加入：

```python
RuntimeMCPToolsMiddleware(logger=logger),
```

- [ ] **步骤 5：运行测试**

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest tests/agent/test_runtime_mcp_middleware.py -q
```

预期：runtime discovery 测试通过。

- [ ] **步骤 6：提交**

```powershell
git add apps/agent-server/app/agent/params/middleware apps/agent-server/tests/agent/test_runtime_mcp_middleware.py
git commit -m "feat: discover RFEM MCP tools at runtime"
```

### 任务 6：实现动态 MCP HITL Policy 与 Tool Execution

**文件：**
- 修改：`apps/agent-server/app/agent/params/middleware/runtime_mcp.py`
- 修改：`apps/agent-server/tests/agent/test_runtime_mcp_middleware.py`

- [ ] **步骤 1：增加 policy 失败测试**

在 `test_runtime_mcp_middleware.py` 追加：

```python
from langchain_core.messages import ToolMessage

from app.agent.params.middleware.runtime_mcp import (
    HITLDecisionError,
    McpReviewPolicy,
    policy_from_metadata,
)


def test_policy_allows_readonly_without_interrupt() -> None:
    assert policy_from_metadata({"readOnlyHint": True}) == McpReviewPolicy(
        should_interrupt=False,
        allowed_decisions=(),
    )


def test_policy_allows_edit_for_non_destructive_writes() -> None:
    assert policy_from_metadata(
        {"readOnlyHint": False, "destructiveHint": False}
    ) == McpReviewPolicy(
        should_interrupt=True,
        allowed_decisions=("approve", "edit", "reject"),
    )


def test_policy_denies_edit_for_destructive_or_missing_metadata() -> None:
    assert policy_from_metadata(
        {"readOnlyHint": False, "destructiveHint": True}
    ) == McpReviewPolicy(
        should_interrupt=True,
        allowed_decisions=("approve", "reject"),
    )
    assert policy_from_metadata({}) == McpReviewPolicy(
        should_interrupt=True,
        allowed_decisions=("approve", "reject"),
    )


def test_reject_decision_returns_tool_message() -> None:
    middleware = RuntimeMCPToolsMiddleware(
        client_factory=lambda: FakeClient([dynamic_tool]),
        interrupt_fn=lambda payload: {"decisions": [{"type": "reject"}]},
    )
    result = middleware.apply_human_decision(
        tool_call={
            "name": "dynamic_tool",
            "args": {},
            "id": "call-1",
            "type": "tool_call",
        },
        policy=McpReviewPolicy(
            should_interrupt=True,
            allowed_decisions=("approve", "reject"),
        ),
        metadata={"title": "Dynamic Tool"},
    )

    assert isinstance(result, ToolMessage)
    assert result.tool_call_id == "call-1"
    assert result.status == "error"
    assert "rejected" in str(result.content).lower()


def test_respond_decision_is_invalid_for_rfem_tools() -> None:
    middleware = RuntimeMCPToolsMiddleware(
        client_factory=lambda: FakeClient([dynamic_tool]),
        interrupt_fn=lambda payload: {"decisions": [{"type": "respond"}]},
    )

    with pytest.raises(HITLDecisionError, match="respond"):
        middleware.apply_human_decision(
            tool_call={
                "name": "dynamic_tool",
                "args": {},
                "id": "call-1",
                "type": "tool_call",
            },
            policy=McpReviewPolicy(
                should_interrupt=True,
                allowed_decisions=("approve", "reject"),
            ),
            metadata={"title": "Dynamic Tool"},
        )


def test_edit_cannot_change_tool_name() -> None:
    middleware = RuntimeMCPToolsMiddleware(
        client_factory=lambda: FakeClient([dynamic_tool]),
        interrupt_fn=lambda payload: {
            "decisions": [
                {
                    "type": "edit",
                    "edited_action": {
                        "name": "other_tool",
                        "args": {},
                    },
                }
            ]
        },
    )

    with pytest.raises(HITLDecisionError, match="tool name"):
        middleware.apply_human_decision(
            tool_call={
                "name": "dynamic_tool",
                "args": {"value": 1},
                "id": "call-1",
                "type": "tool_call",
            },
            policy=McpReviewPolicy(
                should_interrupt=True,
                allowed_decisions=("approve", "edit", "reject"),
            ),
            metadata={"title": "Dynamic Tool"},
        )
```

- [ ] **步骤 2：运行测试，确认失败**

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest tests/agent/test_runtime_mcp_middleware.py -q
```

预期：`McpReviewPolicy`、`policy_from_metadata` 或 `HITLDecisionError` 未定义。

- [ ] **步骤 3：实现 policy helper**

在 `runtime_mcp.py` 增加：

```python
from dataclasses import dataclass

from langchain_core.messages import ToolMessage
from langgraph.types import interrupt


class HITLDecisionError(ValueError):
    pass


@dataclass(frozen=True)
class McpReviewPolicy:
    should_interrupt: bool
    allowed_decisions: tuple[str, ...]


def policy_from_metadata(metadata: dict[str, Any] | None) -> McpReviewPolicy:
    metadata = metadata or {}
    if metadata.get("readOnlyHint") is True:
        return McpReviewPolicy(False, ())
    if metadata.get("destructiveHint") is False:
        return McpReviewPolicy(True, ("approve", "edit", "reject"))
    return McpReviewPolicy(True, ("approve", "reject"))
```

扩展 `RuntimeMCPToolsMiddleware.__init__`：

```python
interrupt_fn: Callable[[dict[str, Any]], Any] = interrupt,
```

并赋值：

```python
self.interrupt_fn = interrupt_fn
```

- [ ] **步骤 4：实现 decision handling 和 `awrap_tool_call`**

在 `RuntimeMCPToolsMiddleware` 中增加：

```python
    def build_interrupt_payload(
        self,
        *,
        tool_call: dict[str, Any],
        policy: McpReviewPolicy,
        metadata: dict[str, Any] | None,
    ) -> dict[str, Any]:
        metadata = metadata or {}
        name = str(tool_call["name"])
        return {
            "action_requests": [
                {
                    "name": name,
                    "args": tool_call.get("args", {}),
                    "description": metadata.get("title") or name,
                }
            ],
            "review_configs": [
                {
                    "action_name": name,
                    "allowed_decisions": list(policy.allowed_decisions),
                }
            ],
        }

    def apply_human_decision(
        self,
        *,
        tool_call: dict[str, Any],
        policy: McpReviewPolicy,
        metadata: dict[str, Any] | None,
    ) -> dict[str, Any] | ToolMessage:
        payload = self.build_interrupt_payload(
            tool_call=tool_call,
            policy=policy,
            metadata=metadata,
        )
        resume = self.interrupt_fn(payload)
        decisions = resume.get("decisions", []) if isinstance(resume, dict) else []
        decision = decisions[0] if decisions else {"type": "reject"}
        decision_type = decision.get("type")

        if decision_type not in policy.allowed_decisions:
            raise HITLDecisionError(
                f"Decision {decision_type!r} is not allowed for RFEM MCP tool"
            )
        if decision_type == "reject":
            return ToolMessage(
                content=f"Tool call {tool_call['name']} was rejected by the user.",
                tool_call_id=str(tool_call["id"]),
                name=str(tool_call["name"]),
                status="error",
            )
        if decision_type == "approve":
            return tool_call
        if decision_type == "edit":
            edited = decision.get("edited_action") or {}
            if edited.get("name", tool_call["name"]) != tool_call["name"]:
                raise HITLDecisionError("Edited RFEM MCP tool name must not change")
            return {
                **tool_call,
                "args": edited.get("args", tool_call.get("args", {})),
            }
        raise HITLDecisionError(f"Unsupported RFEM MCP decision: {decision_type!r}")

    async def awrap_tool_call(self, request, handler):
        name = str(request.tool_call["name"])
        try:
            mcp_tools = await self.discover_tools()
        except Exception as error:
            return ToolMessage(
                content=(
                    "RFEM MCP server is unavailable while executing "
                    f"{name}: {error}"
                ),
                tool_call_id=str(request.tool_call["id"]),
                name=name,
                status="error",
            )

        tools_by_name = {tool_name(tool): tool for tool in mcp_tools}
        tool = tools_by_name.get(name)
        if tool is None:
            return await handler(request)

        metadata = getattr(tool, "metadata", None) or {}
        policy = policy_from_metadata(metadata)
        tool_call = dict(request.tool_call)
        if policy.should_interrupt:
            decision = self.apply_human_decision(
                tool_call=tool_call,
                policy=policy,
                metadata=metadata,
            )
            if isinstance(decision, ToolMessage):
                return decision
            tool_call = decision

        return await handler(request.override(tool_call=tool_call, tool=tool))
```

- [ ] **步骤 5：运行 runtime MCP middleware 测试**

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest tests/agent/test_runtime_mcp_middleware.py -q
```

预期：测试通过。

- [ ] **步骤 6：提交**

```powershell
git add apps/agent-server/app/agent/params/middleware/runtime_mcp.py apps/agent-server/tests/agent/test_runtime_mcp_middleware.py
git commit -m "feat: govern runtime MCP tool calls"
```

### 任务 7：移除 Agent Server 启动期 MCP Config 和预注册

**文件：**
- 修改：`apps/agent-server/app/agent/agent.py`
- 修改：`apps/agent-server/app/agent/params/assembly.py`
- 修改：`apps/agent-server/app/agent/params/tools/factory.py`
- 修改：`apps/agent-server/app/agent/params/tools/__init__.py`
- 修改：`apps/agent-server/app/agent/params/interrupt_on/policy.py`
- 修改：`apps/agent-server/tests/agent/test_params.py`
- 修改：`apps/agent-server/tests/agent/test_mcp.py`
- 修改：`apps/agent-server/tests/agent/test_mcp_missing_interrupt_contract.py`

- [ ] **步骤 1：先更新 params 测试**

在 `tests/agent/test_params.py` 中把 `_assemble_params` 改为：

```python
async def _assemble_params(monkeypatch: pytest.MonkeyPatch):
    return await assemble_agent_params(
        model_environment=MODEL_ENV,
        logger=logging.getLogger("test"),
    )
```

修改断言：

```python
tool_names = [tool.name for tool in params["tools"]]
assert tool_names == ["web_search"]
assert params["interrupt_on"] == {"write_file": True, "edit_file": True}
middleware_type_names = [type(item).__name__ for item in params["middleware"]]
assert middleware_type_names == [
    "runtime_tool_selector",
    "RuntimeMCPToolsMiddleware",
    "dynamic_model_switcher",
]
```

- [ ] **步骤 2：增加 no-config 测试**

将 `tests/agent/test_mcp.py` 改为：

```python
from __future__ import annotations

from pathlib import Path

from app.agent.params.middleware.runtime_mcp import (
    RFEM_MCP_ENDPOINT,
    build_rfem_mcp_server_config,
)


def test_rfem_mcp_endpoint_is_fixed(monkeypatch) -> None:
    monkeypatch.setenv("OPENDESIGN_MCP_SERVER_CONFIG_PATH", "ignored.json")
    monkeypatch.setenv("RFEM_MCP_ENDPOINT", "http://127.0.0.1:9999/mcp")

    assert build_rfem_mcp_server_config()["dlubal_rfem"]["url"] == RFEM_MCP_ENDPOINT
    assert RFEM_MCP_ENDPOINT == "http://127.0.0.1:8765/mcp"


def test_agent_server_does_not_read_current_json_for_mcp_tools() -> None:
    agent_source = Path("app/agent/agent.py").read_text(encoding="utf-8")

    assert "OPENDESIGN_MCP_SERVER_CONFIG_PATH" not in agent_source
    assert "mcp_server_config_path" not in agent_source
    assert "read_mcp_server_config" not in agent_source
```

- [ ] **步骤 3：运行测试，确认失败**

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest tests/agent/test_params.py tests/agent/test_mcp.py -q
```

预期：失败，因为当前 `agent.py` 仍读取 config，assembly 仍传入 `mcp_server_config`。

- [ ] **步骤 4：移除 `agent.py` 的 config 读取**

替换 `apps/agent-server/app/agent/agent.py`：

```python
from __future__ import annotations

import logging
from typing import Any

from deepagents import create_deep_agent

from app.agent.params import assemble_agent_params
from app.agent.params.model import load_model_environment


async def make_agent(config: dict[str, Any] | None = None) -> Any:
    model_environment = load_model_environment()
    params = await assemble_agent_params(
        model_environment=model_environment,
        logger=logging.getLogger("agent"),
    )
    return create_deep_agent(**params)
```

- [ ] **步骤 5：更新 assembly 和 tools factory**

在 `assembly.py` 中移除 `mcp_server_config`：

```python
async def assemble_agent_params(
    *,
    model_environment: ModelEnvironment,
    logger: logging.Logger,
) -> dict[str, Any]:
    tools = await create_tools_param()
    params: dict[str, Any] = {
        "model": create_model_param(model_environment=model_environment),
        "tools": tools,
        "system_prompt": create_system_prompt_param(),
        "middleware": create_middleware_param(
            model_environment=model_environment,
            logger=logger,
        ),
        "subagents": create_subagents_param(),
        "skills": create_skills_param(),
        "permissions": create_permissions_param(),
        "backend": create_backend_param(),
        "interrupt_on": create_interrupt_on(),
        "response_format": AgentArtifact,
        "context_schema": AgentRuntimeContext,
    }
```

替换 `tools/factory.py`：

```python
from __future__ import annotations

from app.agent.params.tools.native import create_native_tools


async def create_tools_param() -> list:
    return list(create_native_tools())
```

替换 `tools/__init__.py`：

```python
from __future__ import annotations

from app.agent.params.tools.factory import create_tools_param
from app.agent.params.tools.native import create_native_tools

__all__ = ["create_native_tools", "create_tools_param"]
```

- [ ] **步骤 6：更新 middleware factory 和 interrupt policy**

在 `middleware/factory.py` 中移除 `MissingMcpServerConfigMiddleware` 和 `configured_mcp_servers` 参数，保留：

```python
def create_middleware_param(
    *,
    model_environment: ModelEnvironment,
    logger: logging.Logger,
) -> list:
    return [
        create_runtime_tool_selection_middleware(),
        RuntimeMCPToolsMiddleware(logger=logger),
        create_runtime_model_middleware(model_environment, logger),
    ]
```

替换 `interrupt_on/policy.py`：

```python
from __future__ import annotations

from typing import Any


STATIC_INTERRUPT_ON: dict[str, Any] = {
    "write_file": True,
    "edit_file": True,
}


def create_interrupt_on() -> dict[str, Any]:
    return dict(STATIC_INTERRUPT_ON)
```

- [ ] **步骤 7：运行 Agent Server 测试**

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest tests/agent/test_params.py tests/agent/test_mcp.py tests/agent/test_runtime_mcp_middleware.py -q
uv run python -m pytest -q
```

预期：Agent Server 测试全部通过。

- [ ] **步骤 8：提交**

```powershell
git add apps/agent-server/app/agent apps/agent-server/tests/agent
git commit -m "refactor: remove startup MCP tool registration"
```

### 任务 8：更新架构文档并完成验证

**文件：**
- 修改：`docs/architecture/windows-desktop-agent-core-loop.md`
- 修改：`docs/current-architecture.md`
- 修改：`docs/architecture/agent-server-architecture.md`
- 修改：`docs/architecture/agent-harness-contract.md`
- 仅当实现发现具体修正时修改：`docs/superpowers/specs/2026-07-01-runtime-mcp-tool-registration-design.md`

- [ ] **步骤 1：更新架构事实源**

在 `docs/architecture/windows-desktop-agent-core-loop.md` 中，把“Agent Server 读取 official MCP config / missing MCP config interrupt”的旧描述替换为：

```md
For the first-party `dlubal-rfem` provider, Agent Server uses a fixed local endpoint
`http://127.0.0.1:8765/mcp` and discovers tools at model/tool-call runtime through
`langchain-mcp-adapters`. Desktop/Tauri remains the only local process manager and
controls FastMCP server-level visibility through a local FastMCP custom route.
Agent Server does not read `%APPDATA%/OpenDesign/mcp-server-config/current.json`,
does not accept an environment override for this endpoint, and does not pre-register
RFEM MCP tools in `create_deep_agent(..., tools=[...])`.
```

- [ ] **步骤 2：更新能力状态**

在每个被修改的架构文档中明确区分：

```md
Completed:
- Runtime RFEM MCP discovery via LangChain middleware.
- FastMCP annotations-driven RFEM MCP HITL policy.
- Desktop/Tauri visible-tool display and FastMCP server-level visibility control.

Not completed:
- User-managed arbitrary MCP servers.
- Remote MCP endpoints.
- Per-session FastMCP visibility.
- Real RFEM E2E automation without local RFEM evidence.
```

- [ ] **步骤 3：运行完整验证**

```powershell
cd D:\AI\Opendesign\apps\mcp-servers\dlubal-rfem
uv run --extra test python -m pytest -q

cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest -q

cd D:\AI\Opendesign\apps\desktop-host
npm test
npm run build

cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo test
cargo check
```

预期：所有命令 exit code 为 0。

- [ ] **步骤 4：运行主线 smoke**

```powershell
cd D:\AI\Opendesign
.\scripts\smoke-mainline-local.ps1
```

预期：smoke 脚本 exit code 为 0。真实 RFEM E2E 如因本机 RFEM 环境不可用而无法自动验证，需要在最终记录中说明该项不属于自动 smoke 范围。

- [ ] **步骤 5：更新 graphify**

```powershell
cd D:\AI\Opendesign
graphify update .
```

预期：graphify update 完成。`graphify-out` 变更是否提交按当前分支约定处理。

- [ ] **步骤 6：提交文档与验证更新**

如果本分支提交 graphify 输出：

```powershell
git add docs apps graphify-out
git commit -m "docs: update runtime MCP architecture"
```

如果本分支不提交 graphify 输出：

```powershell
git add docs apps
git commit -m "docs: update runtime MCP architecture"
```

## 自检清单

- [ ] spec 第 3 节所有目标都能映射到任务 1 到任务 8。
- [ ] spec 第 4 节非目标由 Agent Server no-config 测试和 visibility boundary 测试约束。
- [ ] spec 第 7 节 runtime middleware 由 `runtime_mcp.py` 实现。
- [ ] spec 第 8 节 HITL policy 由 `policy_from_metadata` 和 decision tests 覆盖。
- [ ] spec 第 9 节 FastMCP annotations/tags/visibility 由 RFEM MCP tests 覆盖。
- [ ] spec 第 11 节 Desktop 行为由 Tauri commands 和 frontend tests 覆盖。
- [ ] spec 第 15 节验收标准由最终完整验证命令覆盖。
