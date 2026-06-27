# OpenDesign 当前架构

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-28
Scope: Desktop Host, Agent Server, MCP servers, assistant-ui

本文档记录当前主线事实。系统收敛为四层：assistant-ui 交互层、Tauri 本地 MCP 控制面、LangGraph Agent Server、LangChain / Deep Agents / MCP 执行层。

## 四层边界

```mermaid
flowchart LR
    UI["assistant-ui Conversation Surface"]
    Tauri["Tauri MCP Control Plane"]
    Agent["LangGraph Agent Server"]
    Deep["Deep Agents Mainline"]
    MCP["Local MCP Servers"]

    UI -->|"messages / resume"| Agent
    UI -->|"local lifecycle commands"| Tauri
    Tauri -->|"official MCP config"| Agent
    Agent -->|"create_deep_agent parameters"| Deep
    Deep -->|"LangChain tools / MCP tools"| MCP
```

- assistant-ui 负责 Thread、Composer、消息渲染、model context、todos 和 HITL resume。
- Tauri 负责本地 MCP server 的 install/start/stop/health、端口、进程和 official MCP config。
- Agent Server 负责 Deep Agents mainline 装配、model allowlist、runtime context、tools、HITL policy、artifact schema、trace 和 eval。
- MCP server 暴露实际工具；`dlubal-rfem` 是显式启用的外部 MCP provider。

## 持久状态

当前跨进程共享配置只有 official MCP config：

```txt
%APPDATA%/OpenDesign/mcp-server-config/current.json
```

Desktop Host 私有 runtime state 可以记录本地进程、端口和健康状态，但这些字段不写入 Agent Server 消费的 config。Agent Server 只读取 `{"transport":"http","url":"http://127.0.0.1:<port>/mcp"}` 这类 MCP client 配置。

## 当前工具来源

- Native LangChain tools：Agent Server 内置工具，例如默认禁用的 web search runtime。
- MCP tools：由 official MCP config 接入的本地 server 工具。
- Deep Agents skills：产品内置 skills，由 mainline 装配层显式加载。

Frontend 不注册浏览器侧工具 runner，也不把本地 UI 状态直接写进模型上下文。

## 验证入口

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run pytest -q

cd D:\AI\Opendesign\apps\desktop-host
npm test
npm run build

cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo test
```
