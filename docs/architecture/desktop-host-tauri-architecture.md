# Desktop Host Tauri 架构说明

Owner: OpenDesign Team  
Status: Active  
Last Updated: 2026-06-22  
Scope: `apps/desktop-host/src-tauri`

本文档描述 `apps/desktop-host` 的 Tauri / Rust 桌面宿主架构。该层是本地设备能力边界，负责进程启动、路径选择、Tool Registry 写入和 Tauri command 暴露。

相关文档：

- `windows-desktop-agent-core-loop.md`：主线闭环和跨层边界。
- `desktop-host-frontend-architecture.md`：React / assistant-ui 前端边界。
- `agent-server-architecture.md`：LangGraph Agent Server 边界。
- `../current-architecture.md`：当前落地事实。

## 架构定位

Tauri 层是 Desktop Host 的本地控制面。它运行在用户机器上，连接 WebView 前端和本地进程。

它负责：

- 注册 Tauri command。
- 启动本地 LangGraph Agent Server。
- 安装和启动第一方 MCP provider。
- 维护 Tool Registry snapshot 文件。
- 写入 native tool 默认记录，例如搜索工具。
- 分配本地端口和本地路径。
- 对本地进程做最小健康检查。

它不负责：

- 渲染聊天 UI。
- 直接调用大模型。
- 在 Rust 中实现 Agent 推理逻辑。
- 在 Rust 中实现 native tool 或 MCP tool 业务逻辑。
- 在前端可处理的 UI 状态里保存本地进程句柄。

## 目录结构

```txt
apps/desktop-host/src-tauri/
  tauri.conf.json
  capabilities/default.json
  src/
    main.rs
    lib.rs
    commands/
      agent_server.rs
      mcp_servers.rs
      tool_registry.rs
    domain/
      mcp_manifest.rs
      plugin_catalog.rs
      tool_manifest.rs
    services/
      config_store.rs
      health_check.rs
      port_allocator.rs
      process_supervisor.rs
      plugin_catalog.rs
      rfem_runtime.rs
      secret_store.rs
      tool_history_store.rs
      tool_registry_store.rs
```

## 应用启动

`src/main.rs` 只调用：

```rust
opendesign_desktop_host::run();
```

`src/lib.rs` 创建 Tauri app，并注册当前 command：

```txt
start_agent_server
list_plugins
install_plugin
start_mcp_server
stop_mcp_server
list_mcp_servers
refresh_mcp_health
get_tool_registry
set_tool_enabled
list_recent_tool_calls
```

旧 `set_mcp_tool_enabled` 不保留兼容。

## Command 层

Command 层是前端唯一可调用的 Rust API。它应该保持薄封装，把业务逻辑交给 services。

### `commands/agent_server.rs`

`start_agent_server()`：

1. 计算默认 Tool Registry 路径。
2. 将路径转为字符串。
3. 调用 `spawn_agent_server(registry_path)`。
4. 将 Rust error 转换为前端可接收的 `String`。

### `commands/mcp_servers.rs`

`list_plugins()` 返回本地可安装插件目录。当前目录从 RFEM MCP `manifest.json` 读取名称、版本和说明，并通过 Tool Registry 判断 `installState`。

`install_plugin(plugin_id)` 当前只支持：

```txt
dlubal-rfem-mcp_server
```

安装流程：

1. 解析 RFEM MCP Python 和 package 目录。
2. 校验 `server.py` 和 `manifest.json` 存在。
3. 执行 Python import preflight，确认关键依赖可加载。
4. 从 manifest 注册 provider 和工具，状态写为 `stopped`。
5. 返回新的 Tool Registry snapshot。

安装不启动 MCP 子进程，也不要求 `DLUBAL_RFEM_API_KEY` 已配置。重复安装是幂等的，并保留用户对单个工具的 enabled 选择。

`start_mcp_server(server_id)` 当前支持 OpenDesign 管理的第一方 MCP provider。RFEM 启动流程：

1. 校验 server id。
2. 解析 RFEM MCP 专用 Python、MCP package 和 `apps/agent-server/.env`。
3. 读取 `manifest.json` 并刷新 provider 状态为 `starting`。
4. 校验 `DLUBAL_RFEM_API_KEY` 是否可由真实环境或 `OPENDESIGN_ENV_FILE` 读取。
5. 启动 `server.py --host 127.0.0.1 --port <port> --transport streamable-http`。
6. 使用 TCP readiness 检查 endpoint。
7. 成功后写入 `running` 和 endpoint，失败后写入 `error` 与可操作错误摘要。

`stop_mcp_server(server_id)` 会停止当前追踪的 MCP 子进程并把 provider 状态更新为 `stopped`。

`refresh_mcp_health(server_id)` 会检查追踪中的 MCP 子进程和 TCP 端口，并刷新 provider 状态。

### `commands/tool_registry.rs`

`get_tool_registry()`：

1. 使用默认路径创建 `ToolRegistryStore`。
2. 调用 `read_or_default()`。
3. 返回 snapshot。

如果文件不存在，service 会创建带 native 搜索工具默认记录的 snapshot。

`set_tool_enabled(provider_id, tool_name, enabled)` 更新 registry 中任意 provider/tool 的开关，并保留后续 manifest 重新注册时的用户选择。

`list_recent_tool_calls(limit)` 从 OpenDesign 工具历史文件读取最近调用，损坏或缺失文件返回空列表。

## Domain 层

### `domain/tool_manifest.rs`

定义 Rust 版 Tool Registry snapshot：

- `ToolRegistrySnapshot`
- `ToolProviderSnapshot`
- `ToolSnapshot`
- `InterruptPolicy`
- `ProviderUi`
- `ToolRequirements`
- `ToolUi`

`serde(rename_all = "camelCase")` 用于保证 Rust 的字段序列化为 registry 契约中的 camelCase。

这些结构必须与以下文件同步：

- `packages/tool-contracts/schemas/tool-registry.schema.json`
- `apps/agent-server/app/tool_registry/schema.py`
- `apps/desktop-host/src/lib/toolRegistry.ts`

### `domain/mcp_manifest.rs`

定义 MCP manifest 的 Rust 结构，用于读取 `packages/mcp-servers/dlubal-rfem/manifest.json`。Manifest 是 MCP 工具静态元数据来源。

## Service 层

### `services/config_store.rs`

负责选择本地 Tool Registry 默认路径：

```txt
%APPDATA%/OpenDesign/tool-registry/current.json
```

如果没有 `APPDATA`，回退到相对路径：

```txt
.opendesign/OpenDesign/tool-registry/current.json
```

同一模块也集中选择工具历史路径：

```txt
%APPDATA%/OpenDesign/tool-history/recent.json
```

### `services/tool_registry_store.rs`

Tool Registry 文件读写服务。

当前行为：

- `read_or_default()`：确保 snapshot 中存在 native provider `opendesign-agent-native` 和默认禁用的 `web_search`。
- 写入使用临时文件原子替换。
- `register_manifest(...)` 从 MCP manifest 注册 provider 和工具。
- RFEM provider 默认 `sessionMode: "stateful"`。
- 重新注册时保留用户对单个工具的 enabled 选择。
- `set_tool_enabled(...)` 拒绝未知 provider 或 tool。
- 不再迁移旧 RFEM alias，不保留旧接口兼容。

这里是当前 Desktop Host 写入 Tool Registry 的事实来源。

### `services/process_supervisor.rs`

本地进程管理核心。当前包含两类启动：

#### Agent Server

`spawn_agent_server(registry_path)` 的防重复逻辑：

1. 如果已有被当前进程追踪的 child 且仍在运行，直接返回。
2. 如果 `127.0.0.1:2024/ok` 已返回 `{"ok":true}`，认为已有 LangGraph server 运行，直接返回。
3. 再次检查 child slot。
4. 启动：

```txt
D:/AI/Opendesign/.venvs/agent-server/Scripts/langgraph.exe dev --host 127.0.0.1 --port 2024
cwd: D:/AI/Opendesign/apps/agent-server
env: OPENDESIGN_TOOL_REGISTRY_PATH=<registry_path>
```

可用 `OPENDESIGN_AGENT_SERVER_LANGGRAPH` 覆盖 `langgraph.exe` 路径。

#### MCP Server

`spawn_mcp_server(provider_id, runtime, port)` 启动并追踪第一方 MCP 子进程。启动前会执行 Python import preflight，启动时只传递非命令行 secret：

```txt
OPENDESIGN_ENV_FILE=<Agent Server .env absolute path>
OPENDESIGN_TOOL_HISTORY_PATH=<OpenDesign history path>
OPENDESIGN_RFEM_MCP_PORT=<port>
```

进程以 provider id 存入 MCP child map。`stop_mcp_server_process(provider_id)` 负责 kill 并 wait。

### `services/rfem_runtime.rs`

负责解析 RFEM MCP 运行时路径和安全配置：

- OpenDesign RFEM MCP Python：默认 `D:/AI/Opendesign/.venvs/dlubal-rfem-mcp/Scripts/python.exe`。
- MCP package 目录。
- Agent Server `.env`。
- OpenDesign 工具历史路径。

支持环境变量覆盖：

```txt
OPENDESIGN_RFEM_PYTHON
OPENDESIGN_RFEM_PACKAGE_DIR
OPENDESIGN_ENV_FILE
```

`validate_configuration()` 只检查 key 是否存在，不把 key 展开到 registry、日志或 command payload。

### `services/health_check.rs`

当前提供 TCP readiness 检查，并支持从 endpoint 解析端口后等待本地端口可连接。

真实 MCP protocol-level initialize 健康检查后续可以在此模块扩展。

### `services/secret_store.rs`

当前 `local_mcp_token()` 返回固定 `local-dev-token`。

这只是开发占位。后续本地 MCP 鉴权、token 轮换、系统 keychain 集成应从这里演进，不应把 token 写在前端或 registry 中。

## Tool Registry 写入流程

```mermaid
sequenceDiagram
    participant UI as "React"
    participant Cmd as "Tauri command"
    participant Proc as "process_supervisor"
    participant Store as "ToolRegistryStore"
    participant File as "current.json"
    participant Agent as "Agent Server"

    UI->>Cmd: get_tool_registry()
    Cmd->>Store: read_or_default()
    Store->>File: ensure opendesign-agent-native/web_search
    Cmd-->>UI: ToolRegistrySnapshot
    UI->>Cmd: install_plugin("dlubal-rfem-mcp_server")
    Cmd->>Store: register_manifest(status="stopped")
    Cmd-->>UI: ToolRegistrySnapshot
    UI->>Cmd: start_mcp_server("dlubal-rfem-mcp_server")
    Cmd->>Store: set_provider_status("starting")
    Cmd->>Proc: spawn_mcp_server(...)
    Cmd->>Store: set_provider_status("running", endpoint)
    Store->>File: write snapshot
    Cmd-->>UI: ToolRegistrySnapshot
    Agent->>File: read_tool_registry()
```

关键点：

- Tauri 是 registry 写入方。
- Agent Server 是 registry 读取方。
- React 前端只接收 snapshot 并渲染。
- MCP server 不直接修改 registry。

## 错误处理

当前 command 统一返回：

```rust
Result<T, String>
```

service 内部多用 `anyhow::Result`，command 边界再 `.map_err(|error| error.to_string())`。

短期这足够支持 MVP。后续建议引入结构化错误：

- `code`：稳定错误码。
- `message`：用户可见摘要。
- `detail`：开发诊断信息。
- `source`：agent_server、mcp_server、registry、permission 等。

## 测试入口

常用命令：

```powershell
cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo test --lib
cargo test
cargo check
```

跨层闭环使用：

```powershell
cd D:\AI\Opendesign
.\scripts\smoke-core-loop.ps1
```

## 扩展规则

### 新增 native tool

1. 在 Agent Server 实现工具。
2. 在 Desktop Host registry writer 中写入 provider/tool 默认记录。
3. 在前端根据 `ui.placement` 增加入口或复用通用菜单。
4. 保证 tool 默认是否启用由 Registry 决定。

### 新增 MCP provider

1. 在 `packages/mcp-servers/<provider>` 放置 server 和 manifest。
2. 在 Tauri service 中补充 provider catalog 条目和 runtime adapter。
3. 在 command 层支持 `install_plugin(provider_id)` 和 `start_mcp_server(provider_id)`。
4. 安装时注册 manifest，启动时更新运行状态。
5. 返回 snapshot 给前端。

不要让前端硬编码 provider 的 `cwd`、端口、环境变量或工具清单。

### 新增密钥或本地鉴权

不要把 token 放进前端 bundle 或 Tool Registry snapshot。Tauri 层应负责：

- 生成或读取本地 token。
- 注入 MCP server 环境变量。
- 给 Agent Server 提供连接所需的本地凭据。
- 后续接入 OS keychain。

## 当前已知缺口

- `secret_store.rs` 使用固定开发 token。
- provider catalog 只有第一版固定 RFEM provider，尚未支持远程插件市场。
- command 错误仍是字符串，缺少结构化错误码。
- Agent Server 与 MCP server 日志路径尚未暴露给前端。
