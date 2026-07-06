# Desktop Host Tauri 架构说明

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-07-05
Scope: `apps/desktop-host/src-tauri`

Tauri 层是本地 MCP server 生命周期控制面。它负责安装、启动、停止、健康检查、端口分配、进程监督和 official MCP config 写入。

## 职责

Tauri 负责：

- 启动本地 LangGraph Agent Server。
- 启动和监督本地 MCP server 进程。
- 将就绪 server 写入 official MCP config。
- 向 React 暴露 MCP lifecycle command。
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
  domain/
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
```

## Persistent Files

```txt
%APPDATA%/OpenDesign/mcp-server-config/current.json
```

没有 `APPDATA` 时使用 OpenDesign fallback path。MCP config 是 Desktop Host 本地控制面或未来外部 MCP client config 产物，不是第一方 RFEM Agent Server 工具来源；Agent Server 不读取该文件，也不从 Tauri 私有 runtime state 推断 command、cwd、env、port 或 process id。

## MCP Runtime Adapter

MCP lifecycle 通过 adapter trait 泛化：

```rust
pub trait McpServerRuntimeAdapter {
    fn server_id(&self) -> &str;
    fn install(&self) -> Result<McpServerInstallResult>;
    fn launch_spec(&self) -> Result<McpServerLaunchSpec>;
    fn health_spec(&self) -> Result<McpServerHealthSpec>;
}
```

RFEM 是第一个 adapter，不是 Agent Server 主线特例。MCP 工具列表来自运行中的 FastMCP server 的 `tools/list`，不从本地 manifest 文件复制。

## Commands

主要 command：

```txt
start_agent_server
list_plugins
install_plugin
start_mcp_server
stop_mcp_server
refresh_mcp_health
```

## Agent Server 启动环境

`start_agent_server` 只负责复用健康的 `127.0.0.1:2024` LangGraph server，或启动本地 `uv run langgraph dev --no-browser --host 127.0.0.1 --port 2024`。Tauri 不向 Agent Server 注入 `OPENDESIGN_MCP_SERVER_CONFIG_PATH`。

## 验证

```powershell
cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo test
cargo check
```
