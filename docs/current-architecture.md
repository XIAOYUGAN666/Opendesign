# OpenDesign 当前架构

Owner: OpenDesign Team  
Status: Active  
Last Updated: 2026-06-22  
Scope: Desktop Host、Agent Server、Dlubal RFEM MCP 第一版

本文档记录当前已经落地的主线架构事实。历史分层文档仍可用于理解基础边界；涉及 RFEM MCP、工具注册表、审批和 Composer UI 的细节以本文为准。

## 总体边界

```mermaid
flowchart LR
    UI["React / assistant-ui"] --> Tauri["Tauri commands"]
    UI --> Runtime["useLangGraphRuntime"]
    Runtime --> Agent["LangGraph Agent Server :2024"]
    Tauri --> Registry["Tool Registry current.json"]
    Tauri --> History["Tool History recent.json"]
    Tauri --> Supervisor["MCP process supervisor"]
    Supervisor --> RFEMMCP["dlubal-rfem-mcp_server"]
    Agent --> Registry
    Agent --> MCPClient["MultiServerMCPClient"]
    MCPClient --> RFEMMCP
    Agent --> DeepAgents["Deep Agents"]
    DeepAgents --> HITL["HumanInTheLoopMiddleware"]
    HITL --> Runtime
```

- Deep Agents 是顶层 agent harness。
- LangGraph Agent Server 是 runs、threads、streaming、interrupt/resume 协议层。
- LangChain 提供模型、工具、middleware 和 MCP adapter 基础层。
- Tauri Desktop Host 是本机进程、路径、registry 和工具历史的控制面。
- React 前端继续使用 `useLangGraphRuntime` 直连 `http://127.0.0.1:2024`。
- MCP provider 固定由 OpenDesign 管理，前端用户不能添加任意 MCP server。

## 固定 RFEM Provider

第一版 RFEM provider 全链路 ID 固定为：

```txt
dlubal-rfem-mcp_server
```

实现位置：

```txt
packages/mcp-servers/dlubal-rfem
```

Python package：

```txt
dlubal_rfem_mcp_server
```

该 provider 同时提供脚本执行工具和结构化 RFEM 操作工具，共 18 个工具。`start_rfem` 不需要审批；计算、脚本执行、创建、更新、删除和关闭模型需要 Deep Agents 审批。

## 环境与密钥

RFEM API key 不使用 RFEM 安装目录、当前工作目录或独立 `config.ini`。开发环境统一复用 Git 忽略的 Agent Server 环境文件：

```txt
apps/agent-server/.env
```

预留变量：

```dotenv
DLUBAL_RFEM_API_KEY=
DLUBAL_RFEM_API_KEY_NAME=default
DLUBAL_RFEM_API_URL=localhost
DLUBAL_RFEM_HISTORY_LIMIT=100
```

配置优先级：

1. MCP 子进程真实环境变量。
2. `OPENDESIGN_ENV_FILE` 指向的 `.env`。
3. 代码中的非敏感默认值。

Tauri 启动 MCP server 时只传递：

```txt
PYTHONPATH=<RFEM 6.14 site-packages>
OPENDESIGN_ENV_FILE=<apps/agent-server/.env absolute path>
OPENDESIGN_TOOL_HISTORY_PATH=<OpenDesign history path>
OPENDESIGN_RFEM_MCP_PORT=<port>
```

`DLUBAL_RFEM_API_KEY` 不写入命令行、Tool Registry、工具历史、普通日志或 UI payload。缺失或为空时 provider 进入 `error` 状态，并向 UI 返回可操作错误，例如提示在 `apps/agent-server/.env` 设置 `DLUBAL_RFEM_API_KEY` 后重试。

## Tauri 控制面

Tauri 负责：

- 发现 OpenDesign Python、RFEM 6.14 `site-packages`、RFEM MCP 包目录和共享 `.env`。
- 从 `packages/mcp-servers/dlubal-rfem/manifest.json` 注册 provider 和工具元数据。
- 启动、停止和健康检查 `dlubal-rfem-mcp_server` 子进程。
- 写入 `%APPDATA%/OpenDesign/tool-registry/current.json`。
- 读取 `%APPDATA%/OpenDesign/tool-history/recent.json`。
- 持久化单工具启用/禁用状态。

前端可调用的 MCP/registry 命令包括：

```txt
list_mcp_servers
start_mcp_server
stop_mcp_server
refresh_mcp_health
get_tool_registry
set_mcp_tool_enabled
list_recent_tool_calls
```

`resume_interrupt` 已从 Tauri command 链路移除。Deep Agents interrupt 由 assistant-ui LangGraph runtime 直接 resume。

## Tool Registry

Tool Registry 是 Agent 可见工具的唯一入口：

```txt
%APPDATA%/OpenDesign/tool-registry/current.json
```

Registry 中保存：

- provider id、name、kind、status、endpoint、version、description、error。
- tool name、displayName、provider、kind、category、risk、enabled、description、source、interrupt。

Manifest 是 RFEM 工具静态元数据来源；registry 保存运行状态和用户开关。API key、工具参数、脚本文本和工具结果都不进入 registry。

Agent Server 每次构造 graph 时读取 registry，先筛选 `status == "running"` 的 MCP provider，再按 `enabled == true` 筛选单个 MCP tool。禁用 `dlubal_rfem.run_rfem_script` 后，下一次 Agent 工具加载不会包含该工具。

## 工具历史

工具历史路径：

```txt
%APPDATA%/OpenDesign/tool-history/recent.json
```

默认保留最近 100 条，可由 `DLUBAL_RFEM_HISTORY_LIMIT` 覆盖。历史记录只保存：

- `id`
- `providerId`
- `toolName`
- `status`
- `startedAt`
- `durationMs`
- `risk`
- 脱敏错误摘要

历史中不保存工具参数、RFEM 脚本、返回结果或 API key。

## Agent Server

Agent Server 位于：

```txt
apps/agent-server
```

当前 graph factory：

```txt
app/agent/agent.py:make_agent
```

它负责：

- 读取 Tool Registry snapshot。
- 通过 `MultiServerMCPClient` 加载运行中且启用的 MCP tools。
- 将 registry interrupt policy 转换为 Deep Agents `interrupt_on`。
- 装配模型路由、工具观测 middleware 和 Deep Agents harness。

它不负责启动 MCP server、停止本地进程、写 registry 或管理 RFEM 密钥。

## Composer MCP UI

前端 MCP 入口放在 assistant-ui Composer 输入区域下方，不放在左侧状态卡。

主要组件：

```txt
src/mcp/ToolRegistryProvider.tsx
src/mcp/ComposerMcpToolbar.tsx
src/mcp/McpProviderSheet.tsx
src/mcp/McpToolList.tsx
src/mcp/McpStatusBadge.tsx
```

UI 能力：

- 显示 RFEM 未运行、启动中、运行中、连接错误。
- 显示启用工具数和需确认工具数。
- 启动、停止、重新检查固定 provider。
- 搜索工具。
- 禁用或重新启用单个工具。
- 打开详情 Sheet 查看 endpoint、版本、错误、完整工具清单和最近调用。

不提供：

- 添加自定义 MCP server。
- 输入 MCP URL。
- OAuth 配置。
- 删除固定 provider。

`@assistant-ui/react-mcp` 只作为 user-managed MCP 的参考，不作为第一版主数据流。

## Deep Agents 审批

高风险工具由 LangChain `HumanInTheLoopMiddleware` 通过 Deep Agents `interrupt_on` 暂停 run。前端使用：

```txt
useLangGraphInterruptState
useLangGraphSendCommand
```

将用户决定恢复为 Deep Agents 期望的 payload：

```json
{
  "decisions": [
    { "type": "approve" },
    { "type": "reject", "message": "用户拒绝执行 ..." }
  ]
}
```

审批顺序与 `action_requests` 顺序保持一致。`dlubal_rfem.start_rfem` 不进入审批面板。

## 验证入口

常用自动化验证：

```powershell
cd D:\AI\Opendesign\packages\mcp-servers\dlubal-rfem
$env:PYTHONPATH='D:\APP\Dlubal\Dlubal\RFEM 6.14\bin\Lib\site-packages'
D:\AI\Opendesign\.venv\Scripts\python.exe -m pytest -v

cd D:\AI\Opendesign\apps\agent-server
D:\AI\Opendesign\.venv\Scripts\python.exe -m pytest -v

cd D:\AI\Opendesign\apps\desktop-host
npm test
npm run build

cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo test --all-targets -- --nocapture
```

