# OpenDesign 当前架构

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-26
Scope: Desktop Host, Agent Server, MCP providers, assistant-ui

本文档记录当前主线架构事实。系统收紧为四层：assistant-ui 交互层、Tauri 本地控制面、LangGraph Governance Harness、LangChain / Deep Agents 执行与能力基座。

## 四层边界

```mermaid
flowchart LR
    UI["Layer 1: assistant-ui Conversation Surface"]
    Tauri["Layer 2: Tauri Desktop Control Plane"]
    Graph["Layer 3: LangGraph Governance Harness"]
    Exec["Layer 4: LangChain / Deep Agents / MCP"]

    UI -->|"messages / resume"| Graph
    UI -->|"local commands"| Tauri
    Tauri -->|"Capability Registry"| Graph
    Tauri -->|"Tool Runtime State"| Graph
    Graph -->|"governed route"| Exec
    Exec -->|"MCP session"| RFEM["dlubal-rfem-mcp_server"]
```

- assistant-ui 只负责 Thread、Composer、消息渲染、审批 UI 和 resume command。
- Tauri 是本地控制面，负责进程、provider、registry/state 落盘和工具开关。
- Agent Server 是 LangGraph 应用边界，负责分类、能力检测、policy、工具可见性、审批、trace 和 deterministic/deep-agent route。
- LangChain / Deep Agents / MCP 是执行基座。Deep Agent 是复杂任务 route，不是绕过治理的执行入口。

## 持久状态

当前持久控制面由两个文件组成：

```txt
%APPDATA%/OpenDesign/capability-registry/current.json
%APPDATA%/OpenDesign/tool-runtime-state/current.json
```

没有文件时，Tauri 和 Agent Server 都使用同一套安全默认值：

- `opendesign-system/read_system_status` 默认启用；
- `opendesign-system/web_search` 默认存在但禁用；
- 第一方 MCP provider 只有安装或注册 manifest 后才进入 runtime state。

旧 Tool Registry 不再是当前 source of truth。

## 当前工具来源

- Native server tools：Agent Server 本地工具，例如 `web_search`。
- MCP tools：本地 provider 暴露的工具，例如 `dlubal-rfem-mcp_server`。
- Frontend headless tools：Phase 1 不考虑，当前不保留执行分支。

RFEM 当前只作为第一方 MCP provider 和 typed tool 集合存在。硬编码 RFEM 1m 工字钢梁 MVP workflow 已从 Phase 1 架构移除。

## 审批与执行

所有副作用工具调用必须经过同一条治理链路：

```txt
classify -> capability detection -> policy -> visible tools -> workflow route
-> LangGraph interrupt/resume when required
-> revalidate runtime/policy/budget
-> governed executor
-> trace/eval
```

前端只提交用户决定，不能直接执行工具。`approve`、`edit`、`reject`、`respond` 都由后端最终解释。

## 暂缓范围

Phase 1 不做：

- Knowledge / RAG；
- 长期记忆；
- 子智能体编排；
- recurring automation；
- user-managed MCP；
- general script execution；
- RFEM 业务 workflow。

## 验证入口

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run pytest -q

cd D:\AI\Opendesign\apps\desktop-host
npm test

cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo test --lib
```
