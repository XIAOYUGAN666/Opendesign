# Opendesign Development Guidelines

Auto-generated from all feature plans. Last updated: 2026-03-30

## Active Technologies
- 前端 TypeScript (React 18.3+ / Vite 5.4+), 后端 Python 3.11+ + assistant-ui（官方集成形态）、LangChain/LangGraph、FastAPI 0.115+、Uvicorn、Zustand、Ant Design 5.x (004-build-assistant-ui)
- 本地 SQLite（会话与状态）、可选云端 Neo4j（知识检索） (004-build-assistant-ui)
- Python 3.11+（后端）, TypeScript 5.x + React 18/19（前端）, Rust 1.75+（Tauri 壳层后置） + FastAPI, Uvicorn, LangChain, LangGraph, assistant-ui, WebSocket, MCP 网关适配层 (005-desktop-agent-product)
- SQLite（会话/任务/步骤/工具调用/审计）, LangGraph checkpointer（线程状态与恢复点） (005-desktop-agent-product)



## Project Structure

```text
src/
tests/
```

## Commands

# Add commands for 

## Code Style

General: Follow standard conventions

## Recent Changes
- 005-desktop-agent-product: Added Python 3.11+（后端）, TypeScript 5.x + React 18/19（前端）, Rust 1.75+（Tauri 壳层后置） + FastAPI, Uvicorn, LangChain, LangGraph, assistant-ui, WebSocket, MCP 网关适配层
- 004-build-assistant-ui: Added 前端 TypeScript (React 18.3+ / Vite 5.4+), 后端 Python 3.11+ + assistant-ui（官方集成形态）、LangChain/LangGraph、FastAPI 0.115+、Uvicorn、Zustand、Ant Design 5.x



<!-- MANUAL ADDITIONS START -->
<!-- MANUAL ADDITIONS END -->
