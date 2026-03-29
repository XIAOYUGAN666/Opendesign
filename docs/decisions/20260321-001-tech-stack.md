# ADR-001: 技术栈选型

- 状态：Accepted
- 日期：2026-03-21
- 决策人：OpenDesign Team
- 相关文档：`docs/architecture/tech-stack.md`

## 背景

项目目标是构建基于 AI Agent 的土木工程设计助手，需要同时满足：

- 本地桌面分发能力
- 可扩展后端编排能力
- 可维护的前端交互

## 决策

采用以下主技术栈：

- 桌面：Tauri v2
- 前端：React + TypeScript + Vite + Zustand
- 后端：FastAPI
- AI 编排：LangChain + LangGraph
- 数据与状态：SQLite（当前阶段）

## 备选方案

1. Electron + Node 后端
2. PyQt 桌面一体化
3. Flask + 自研流程编排

## 权衡

- 收益：生态成熟、分层清晰、便于 AI 辅助开发
- 成本：跨技术栈（Rust/TS/Python）协同成本更高
- 风险：多层配置与运行环境更复杂

## 后果

- 后续文档必须按“前端/后端/桌面壳层”分层维护。
- 新增能力优先走配置和注册机制，减少硬编码分支。

## 回滚/替代路径

如后续桌面能力受阻，可评估 Electron；如后端编排复杂度上升，可进一步规范 Graph 模板与中间层。