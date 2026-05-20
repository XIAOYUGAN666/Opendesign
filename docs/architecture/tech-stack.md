# 技术栈说明

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-05-19
Review Due: 2026-06-15
Scope: cross-cutting

## 1. 选型原则

1. 优先使用 LangChain/LangGraph 官方运行时与前端协议。
2. 单轨架构，不保留长期双轨兼容。
3. 配置驱动扩展，减少硬编码分支。

## 2. 当前技术栈

| 层级 | 技术 | 当前版本/约束 | 部署位置 |
|---|---|---|---|
| 桌面框架 | Tauri v2 | 保留壳层，当前验证以 Web 为主 | 客户端 |
| 前端 | React + TypeScript + Vite | React 18.3+, Vite 5.4+ | 客户端 |
| 前端 Agent SDK | `@langchain/react` | `1.0.4`，v2-native `useStream` | 客户端 |
| 消息渲染 | `react-markdown` + `remark-gfm` | Markdown/GFM | 客户端 |
| 图标 | `lucide-react` | 1.x | 客户端 |
| Agent Server | LangGraph Agent Server | `langgraph-api==0.9.0rc1` | 客户端 |
| Agent Server CLI | `langgraph-cli` | `0.4.26`，不使用 `[inmem]` extra | 客户端 |
| 本地 runtime | `langgraph-runtime-inmem` | `0.29.0.dev3` | 客户端 |
| AI Agent | LangGraph `StateGraph` + LangChain chat models/tools | LangGraph 1.x | 客户端 |
| 状态持久化 | `langgraph-checkpoint-sqlite` | SQLite checkpoint | 客户端 |
| 模型供应商 | OpenAI / DeepSeek | `provider:model` 标识 | 远程 API |
| 工具协议 | MCP | `langchain-mcp-adapters` | 客户端 <-> 工具服务 |
| 有限元软件 | Dlubal RFEM 6（官方 MCP） | v6.13+，按工具配置接入 | 客户端 |

## 3. 关键版本说明

1. v2 event streaming

- 需要 `langgraph-api==0.9.0rc1`
- 需要 `langgraph>=1.2.0` 与 `langchain-core>=1.4.0`
- 需要启动环境变量 `FF_V2_EVENT_STREAMING=true`
- 前端使用 `@langchain/react==1.0.4`
- 当前主请求为 `/threads/{thread_id}/commands` 与 `/threads/{thread_id}/stream/events`

2. Windows 本地启动

- 需要 `PYTHONUTF8=1`
- 需要 `PYTHONIOENCODING=utf-8`

3. 不再使用

- Ant Design
- Zustand 主会话 store
- 自定义 FastAPI Chat Runtime
- 自定义 WebSocket event stream

## 4. 关联文档

- 架构总览：`overview.md`
- 后端架构：`backend.md`
- Web 前端：`frontend-web.md`
- Desktop 壳层：`frontend-tauri.md`
- v2 streaming ADR：`../decisions/20260519-006-langgraph-agent-server-v2-streaming.md`

