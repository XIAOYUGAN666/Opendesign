# 技术栈说明

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-03-29
Review Due: 2026-04-15
Scope: cross-cutting

## 1. 选型原则

1. 核心编排先行，界面体验后置。
2. 单轨架构，不保留长期双轨兼容。
3. 配置驱动扩展，减少硬编码分支。

## 2. 当前技术栈

| 层级 | 技术 | 版本 | 部署位置 |
|---|---|---|---|
| 桌面框架 | Tauri v2 | latest | 客户端 |
| 前端 | React + TypeScript + Vite | React 18.3+, Vite 5.4+ | 客户端 |
| UI 组件库 | Ant Design | 5.x | 客户端 |
| 状态管理 | Zustand | 4.5+ | 客户端 |
| 后端 | FastAPI + Uvicorn | FastAPI 0.115+ | 客户端 |
| AI 编排 | LangChain + LangGraph | 0.3+ / 1.x 能力路径 | 客户端 |
| 知识库 | Neo4j | 5.x+ | 云端服务器 |
| 有限元软件 | Dlubal RFEM 6（官方 MCP） | v6.13+ | 客户端 |
| 工具协议 | MCP | - | 客户端 <-> RFEM |
| MCP 适配层 | langchain-mcp-adapters | 0.1.9+ | 客户端 |
| Python 打包 | PyInstaller | 6.x（计划） | 客户端 |

## 3. 关联文档

- 架构总览：`overview.md`
- 后端架构：`backend.md`
- Web 前端：`frontend-web.md`
- Desktop 壳层：`frontend-tauri.md`
- 决策记录：`../decisions/20260321-001-tech-stack.md`
