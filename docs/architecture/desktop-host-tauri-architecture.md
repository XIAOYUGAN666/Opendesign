# Desktop Host Tauri 架构说明

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-25
Scope: `apps/desktop-host/src-tauri`

Tauri 层是本地设备控制面。它负责启动本地进程、发现第一方 provider manifest、维护 Capability Registry 与 Tool Runtime State，并向 React 暴露薄 command。

## 职责

Tauri 负责：

- 启动本地 LangGraph Agent Server。
- 向 Agent Server 注入 Capability Registry 和 Tool Runtime State 路径。
- 发现、安装、启动、停止和健康检查 provider runtime adapter。
- 持久化 Capability Registry。
- 持久化 Tool Runtime State。
- 维护最近工具调用历史。
- 保存本地 secret reference，不把 secret 写进前端或 registry。

Tauri 不负责：

- 实现 agent 推理。
- 直接调用模型。
- 决定最终工具授权。
- 让前端绕过后端调用 MCP tool。

## 目录结构

```txt
apps/desktop-host/src-tauri/src/
  commands/
    agent_server.rs
    capabilities.rs
    providers.rs
    mcp_servers.rs          # legacy command name wrapper, delegates provider runtime
    tool_runtime_state.rs
    tool_history.rs
  domain/
    capability_registry.rs
    provider_manifest.rs
    tool_runtime_state.rs
    tool_manifest.rs        # shared interrupt/history structs only
  services/
    capability_registry_store.rs
    provider_catalog.rs
    provider_runtime.rs
    provider_runtime_registry.rs
    tool_runtime_state_store.rs
    plugin_catalog.rs
    process_supervisor.rs
```

## Persistent Files

```txt
%APPDATA%/OpenDesign/capability-registry/current.json
%APPDATA%/OpenDesign/tool-runtime-state/current.json
%APPDATA%/OpenDesign/tool-history/recent.json
```

没有 `APPDATA` 时使用 OpenDesign fallback path。Capability Registry 和 Tool Runtime State 是独立文件，任意一个损坏都应被显式暴露，不静默降级为“全部工具可用”。

## Capability Registry Store

Capability Registry 回答“系统有什么能力”。它保存：

- capability id；
- provider id；
- domain；
- resource type；
- actions；
- risks；
- execution；
- manifest/version metadata；
- profiles。

注册 provider manifest 时，capability metadata 必须原样进入 registry。治理层只依赖 domain/action/risk/profile，不写死 RFEM 或其他软件。

## Tool Runtime State Store

Tool Runtime State 回答“当前能否执行”。它保存：

- provider status；
- endpoint；
- sessionMode；
- provider message；
- runtime revision；
- tool enabled；
- tool action；
- tool risks；
- execution；
- UI placement。

重新注册 manifest 时保留用户对单个工具的 enabled 选择，但 action/risk 仍来自 manifest 或内置工具定义。

默认 runtime state 必须是安全默认值：

- `read_system_status` 默认启用；
- `web_search` 默认存在但禁用；
- 首次切换内置工具时，即使 state 文件尚未落盘，也必须基于默认 state 写入新文件。

## Provider Runtime Adapter

provider 生命周期通过 adapter trait 泛化：

```rust
pub trait ProviderRuntimeAdapter {
    fn provider_id(&self) -> &str;
    fn manifest_path(&self) -> PathBuf;
    fn install(&self) -> Result<ProviderInstallResult>;
    fn launch_spec(&self) -> Result<ProviderLaunchSpec>;
    fn health_spec(&self) -> Result<ProviderHealthSpec>;
}
```

RFEM 是第一个 adapter，不是治理架构特例。新增 provider 不应修改 Governance Graph。

## Commands

主要 command：

```txt
start_agent_server
get_capability_registry
get_tool_runtime_state
set_runtime_tool_enabled
list_plugins
install_provider
start_provider
stop_provider
refresh_provider_health
list_recent_tool_calls
```

旧 MCP command 名称只作为产品 UI 兼容包装存在，内部委托通用 provider runtime，不再返回 Tool Registry。

## Agent Server Environment

启动 Agent Server 时必须传递：

```txt
OPENDESIGN_CAPABILITY_REGISTRY_PATH=<absolute path>
OPENDESIGN_TOOL_RUNTIME_STATE_PATH=<absolute path>
```

不再传递 `OPENDESIGN_TOOL_REGISTRY_PATH` 作为治理输入。

## 验证

```powershell
cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo test
cargo check
```
