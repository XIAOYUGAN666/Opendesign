# Desktop Host Tauri 架构说明

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-28
Scope: `apps/desktop-host/src-tauri`

Tauri 层是本地 MCP server 生命周期控制面。它负责安装、启动、停止、健康检查、端口分配、进程监督、MCP manifest 读取和 official MCP config 写入。

## 职责

Tauri 负责：

- 启动本地 LangGraph Agent Server。
- 启动和监督本地 MCP server 进程。
- 将就绪 server 写入 official MCP config。
- 向 React 暴露 MCP lifecycle command。
- 维护最近工具调用历史。
- 保存本地 secret reference，不把 secret 写进前端。

Tauri 不负责：

- 实现 agent 推理。
- 直接调用模型。
- 替 Agent Server 执行工具授权。
- 把本地进程 metadata 写入 Agent Server config。

## 目录结构

```txt
apps/desktop-host/src-tauri/src/
  commands/
    agent_server.rs
    mcp_servers.rs
    tool_history.rs
  domain/
    mcp_manifest.rs
    mcp_server.rs
    permission_policy.rs
    plugin_catalog.rs
    tool_manifest.rs
  services/
    config_store.rs
    health_check.rs
    mcp_server_runtime.rs
    mcp_server_runtime_registry.rs
    plugin_catalog.rs
    port_allocator.rs
    process_supervisor.rs
    rfem_runtime.rs
    secret_store.rs
    tool_history_store.rs
```

## Persistent Files

```txt
%APPDATA%/OpenDesign/mcp-server-config/current.json
%APPDATA%/OpenDesign/tool-history/recent.json
```

没有 `APPDATA` 时使用 OpenDesign fallback path。MCP config 是 Agent Server 可读的唯一跨进程配置文件。

## MCP Runtime Adapter

MCP lifecycle 通过 adapter trait 泛化：

```rust
pub trait McpServerRuntimeAdapter {
    fn server_id(&self) -> &str;
    fn manifest_path(&self) -> PathBuf;
    fn install(&self) -> Result<McpServerInstallResult>;
    fn launch_spec(&self) -> Result<McpServerLaunchSpec>;
    fn health_spec(&self) -> Result<McpServerHealthSpec>;
}
```

RFEM 是第一个 adapter，不是 Agent Server 主线特例。

## Commands

主要 command：

```txt
start_agent_server
list_plugins
install_plugin
start_mcp_server
stop_mcp_server
refresh_mcp_health
list_recent_tool_calls
```

## Agent Server Environment

启动 Agent Server 时传递：

```txt
OPENDESIGN_MCP_SERVER_CONFIG_PATH=<absolute path>
```

## 验证

```powershell
cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo test
cargo check
```
