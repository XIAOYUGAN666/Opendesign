# 技术栈说明

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-01
Review Due: 2026-06-15
Scope: cross-cutting

## 1. 选型原则

1. 前端与后端协议优先使用 LangChain/LangGraph 官方 runtime。
2. 主链路保持单轨：`@langchain/react` v2 event streaming + LangGraph Agent Server。
3. 复杂控制流使用显式 LangGraph `StateGraph`。
4. 工具扩展走 LangChain tools、MCP adapters 和 Tool Registry，不在模型节点里硬编码工具分支。
5. 本机管理 API 只服务运维/配置/索引，不承载聊天 streaming 主协议。

## 2. 当前技术栈

| 层级 | 技术 | 当前版本/约束 | 部署位置 |
|---|---|---|---|
| 桌面框架 | Tauri v2 | 壳层与 sidecar 生命周期 | 客户端 |
| 前端 | React + TypeScript + Vite | React 18.3+, Vite 5.4+ | 客户端 |
| 前端 Agent SDK | `@langchain/react` | `1.0.4`，v2-native `useStream` | 客户端 |
| 消息渲染 | `react-markdown` + `remark-gfm` + `remark-math` + `rehype-katex` | Markdown/GFM/公式 | 客户端 |
| 图标 | `lucide-react` | 1.x | 客户端 |
| Agent Server | LangGraph Agent Server | `langgraph-api==0.9.0rc1` | 本机 |
| Agent Server CLI | `langgraph-cli` | `0.4.26`，不使用 `[inmem]` extra | 本机 |
| 本地 runtime | `langgraph-runtime-inmem` | requirements 为 `0.28.1`，`agent:deps` no-deps 覆盖为 `0.29.0.dev3` | 本机 |
| AI Agent | LangGraph `StateGraph` + LangChain models/tools | `langgraph>=1.2,<1.3` | 本机 |
| LangChain | `langchain` / `langchain-core` | `langchain>=1.3.1,<1.4`，`langchain-core>=1.4,<2` | 本机 |
| 状态持久化 | `langgraph-checkpoint-sqlite` | SQLite checkpoint + Store | 本机 |
| 辅助 API | FastAPI | 通过 `langgraph.json` `http.app` 挂载 | 本机 |
| 模型供应商 | OpenAI / DeepSeek / mock | `provider:model` 标识 | 远程 API / 本地 mock |
| Web search | Tavily | `langchain-tavily`，由 `TAVILY_API_KEY` 启用 | 远程 API |
| 工具协议 | MCP | `langchain-mcp-adapters` `MultiServerMCPClient` | 本机 <-> 工具服务 |
| 有限元软件 | Dlubal RFEM/RSTAB | RFEM MCP via HTTP，按 `backend/mcp.json` 与 `RFEM_MCP_URL` 接入 | 本机/局域服务 |
| 知识库索引 | Chroma + OpenAI Embeddings | `langchain-chroma`、`text-embedding-3-large` 默认 | 本机 |
| 文档加载 | PyPDFLoader / WebBaseLoader | PDF / URL 知识来源 | 本机/网络 |

## 3. 关键版本说明

1. v2 event streaming

- 需要 `langgraph-api==0.9.0rc1`。
- 需要启动环境变量 `FF_V2_EVENT_STREAMING=true`。
- 前端使用 `@langchain/react==1.0.4`。
- 当前主请求为 `/threads/{thread_id}/commands` 与 `/threads/{thread_id}/stream/events`。

2. runtime pre-release override

- `backend/requirements.txt` 保留 `langgraph-runtime-inmem==0.28.1` 以满足包元数据。
- `npm run agent:deps` 会再执行 no-deps 覆盖到 `langgraph-runtime-inmem==0.29.0.dev3`。
- `npm run agent:check` 会验证 `Threads.Stream.join_event_streaming` 能力。

3. Windows 本地启动

- 需要 `PYTHONUTF8=1`。
- 需要 `PYTHONIOENCODING=utf-8`。
- `npm run agent:dev` 已内置这些变量。

4. 不再使用

- Ant Design
- Zustand 主会话 store
- 自定义 FastAPI Chat Runtime
- 自定义 WebSocket event stream
- 固定 `web_research` 专用工具节点
- LangChain `create_agent()` 作为当前主编排入口

## 4. 关联文档

- 架构总览：`overview.md`
- 后端架构：`backend.md`
- Web 前端：`frontend-web.md`
- Desktop 壳层：`frontend-tauri.md`
- 配置参考：`../reference/configuration.md`
- v2 streaming ADR：`../decisions/20260519-006-langgraph-agent-server-v2-streaming.md`
- Tool Registry / RAG / RFEM ADR：`../decisions/20260601-007-tool-registry-and-agentic-rag.md`
