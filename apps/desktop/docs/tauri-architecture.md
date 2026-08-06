---
title: "Desktop Host Tauri 架构说明"
owner: "desktop-team"
status: "active"
ssot_level: "secondary"
last_updated: "2026-07-07"
---

# Desktop Host Tauri 架构说明

Scope: `apps/desktop/src-tauri`

Tauri 层是本地 MCP server 生命周期控制面。它负责安装、启动、停止、健康检查、端口分配、进程监督和 FastMCP visibility 控制。

## 职责

Tauri 负责：

- 启动本地 LangGraph Agent Server。
- 启动和监督本地 MCP server 进程。
- 向 React 暴露 MCP lifecycle、全量工具可见性快照和 visibility toggle command。
- 保存本地 secret reference，不把 secret 写进前端。

Tauri 不负责：

- 实现 agent 推理。
- 直接调用模型。
- 替 Agent Server 执行工具授权。
- 把本地进程 metadata 写入 Agent Server config。

## 目录结构

```txt
apps/desktop/src-tauri/src/
  commands/
    agent_server.rs
    mcp_servers.rs
  domain/
    mcp_server.rs
    permission_policy.rs
    plugin_catalog.rs
    tool_manifest.rs
  services/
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

Desktop Host 的本地 MCP lifecycle 状态、进程 metadata 和日志只保留在 Tauri 私有 runtime state 中，不导出为 Agent Server 工具来源。Agent Server 不从 Tauri 私有 runtime state 推断 command、cwd、env、port 或 process id。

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

RFEM 是第一个 adapter，不是 Agent Server 主线特例。Agent Server 可见的 MCP 工具列表来自运行中的 FastMCP server 的 `tools/list`，不从本地 manifest 文件复制。Desktop/Tauri 的 `/opendesign/visibility/tools` route 是本地控制面：它返回 provider 全量工具和 `enabled` 状态，并通过 FastMCP server-level `enable()` / `disable()` 改变后续 MCP `tools/list` 结果。

## Commands

主要 command：

```txt
start_agent_server
list_plugins
install_plugin
start_mcp_server
stop_mcp_server
refresh_mcp_health
list_mcp_tools
set_mcp_tool_visibility
```

## Agent Server 启动环境

`start_agent_server` 只负责复用健康的 `127.0.0.1:2024` LangGraph server，或启动本地 `uv run langgraph dev --no-browser --host 127.0.0.1 --port 2024`。Tauri 不向 Agent Server 注入 RFEM MCP 工具来源。

## 验证

```powershell
cd D:\AI\Opendesign\apps\desktop\src-tauri
cargo test
cargo check
```

2026-07-07 legacy Desktop MCP config write path removal validation:

```powershell
cd D:\AI\Opendesign\apps\desktop\src-tauri
cargo check --tests
# passed

cargo test --test mcp_server_runtime_tests start_does_not_write_desktop_mcp_config_file -- --nocapture
# blocked at test binary startup with STATUS_ENTRYPOINT_NOT_FOUND after compilation; no Rust assertion failure was reported.
```

## RFEM visibility token and process tree (2026-07)

Tauri 在每次实际 provider spawn 时生成 32-byte CSPRNG control token，私有保存于 tracked provider state，并仅为 `/opendesign/visibility/tools` 发送 Bearer header。token 不进入 `.mcp.json`、UI snapshots、日志或 Agent Server。tracked provider 同时持有 Windows Job Object kill-on-close guard，provider stop 或 tracked exit 时释放 guard 以回收 descendants；Tauri 不管理 provider 内部 worker PID 或 MCP schema。Bearer request/token unit tests 与 `cargo check` 已通过；process-tree integration binary 仍受上述本机 entrypoint 问题阻塞。
