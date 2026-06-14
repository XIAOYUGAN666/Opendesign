# 技术栈

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-14
Review Due: 2026-06-28
Scope: cross-cutting

## Frontend

- React 18
- Vite 5
- TypeScript 5.5
- `@langchain/react` 1.0.x
- `@langchain/core` 1.1.x
- Vitest
- Playwright
- Tailwind CSS
- lucide-react
- Tauri 2 CLI / API

## Backend

- Python 3.11
- FastAPI
- LangGraph 1.2.x
- LangGraph Agent Server / API 0.9.x
- LangGraph runtime in-memory 0.29.x
- LangGraph SDK 0.4.x
- LangChain 1.3.x
- Deep Agents 0.6.x
- LangSmith 0.8.x
- `langchain-mcp-adapters` 0.3.x
- `langchain-openai`
- `langchain-deepseek`
- `langchain-tavily`
- `langchain-chroma`
- SQLite checkpointer/store
- Chroma for Dlubal knowledge

## Current runtime choices

| Area | Current choice |
| --- | --- |
| Agent framework | Deep Agents via `create_deep_agent` |
| Graph hosting | LangGraph Agent Server |
| Frontend streaming | `@langchain/react useStream` official stream |
| Planning state | Deep Agents built-in `todos` |
| Subtasks | Deep Agents declarative subagents |
| HITL | LangChain/Deep Agents `interrupt_on` |
| MCP | `langchain-mcp-adapters` + runtime middleware |
| Memory/filesystem | Deep Agents backend (`StoreBackend`, `StateBackend`, custom attachments route) |
| Attachments | Auxiliary API upload + read-only `/attachments/...` virtual path |

## Version guardrails

- Do not install `langgraph-cli[inmem]`; use project scripts and `backend/requirements.txt`.
- Run `npm run agent:check` after dependency changes.
- Keep `FF_V2_EVENT_STREAMING=true` in `npm run agent:dev`.
- Keep frontend on `@langchain/react useStream`; do not reintroduce custom stream protocol code.
