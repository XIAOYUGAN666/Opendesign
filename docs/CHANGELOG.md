# 变更记录

本文件记录项目的所有重要变更，格式参考 [Keep a Changelog](https://keepachangelog.com/zh-CN/)。


---

<!--
模板：每次 git commit 后追加

## [版本号] - YYYY-MM-DD

### 新增
-

### 修改
-

### 修复
-

### 删除
-
-->

## [未发布]

### 内部修订 (2026-03-27)
- 🚨 架构重构: 后端切换为全新单轨架构，明确不保留旧逻辑兼容层，避免未来双轨混淆。
- ✨ 新增: 引入运行时编排层与图注册中心，新增 runtime/graphs/tools/state/telemetry 模块体系。
- ✨ 新增: 新增 Tool Gateway 与 MCP Registry，支持多 MCP 服务路由与本地/远程工具统一执行。
- ✨ 新增: 新增 Orchestrator 流式执行入口，WebSocket 改为统一事件流输出（updates/final/aborted）。
- ✨ 新增: 新增图模板与测试基线（graph registry、tool gateway、orchestrator）。
- 🧹 删除: 移除旧后端核心模块 app/engine、app/mcp、app/services（Neo4j 旧服务层）及对应旧测试文件。
- 🧹 删除: 删除 docs/PROGRESS.md，保持删除状态，不再维护旧进度口径。
- 🔧 修改: 更新 requirements，新增 langchain-mcp-adapters 依赖。
- ✅ 验证: 后端测试在新架构下通过（10 passed）。

### 内部修订 (2026-03-27)
- 📝 新增: 增加 `docs/RUN_GUIDE.md`，提供面向新成员的完整启动文档（Web、Tauri、RFEM MCP 与常见故障处理）。
- 📝 修改: 同步更新 `docs/PLAN.md` 与 `docs/architecture/overview.md`，对齐当前代码实况（端口 8000、WebSocket 路径、MCP Streamable HTTP、M6 进展状态与 sidecar 现状）。
- ✨ 新增: 完成 T009~T032，补齐 Neo4j 配置、LangGraph 工作流节点与测试、前端 StepTracker/ReferenceView/Disclaimer、中止控制与状态灯能力。
- ✨ 新增: 完成 T033~T035，`RFEMClient` 增加校验和与心跳重连，工作流增加异常安全跳出机制。
- ✨ 新增: 补齐 `src-tauri` Cargo 工程文件（`Cargo.toml`/`build.rs`/`capabilities`），并接入 Tauri CLI 与图标资源生成链路。
- 🔧 修改: `RFEMClient` 从本地桩切换为真实 MCP Streamable HTTP 调用（支持 `real/auto/stub` 模式），并完成本机 RFEM MCP 连通性验证。
- 🐞 修复: 修复 Tauri capability 权限名、sidecar 缺失容错、Rust `spawn/kill` 类型与所有权问题、以及开发端口冲突问题。
- ✅ 验证: 在 Windows Build Tools 环境补齐后，`tauri dev` 终验通过，已启动 `target\\debug\\opendesign-desktop.exe`。

### 内部修订 (2026-03-24)
- ✨ 新增: 完成任务 T008，实现了全局 WebSocket `ConnectionManager`、`/api/sessions` HTTP 路由，以及 `/ws/chat/{session_id}` 实时双工通道，从 `backend/main.py` 统一挂载并集成 CORS 配置。
- ✨ 新增: 完成任务 T007，基于 SQLAlchemy 2.0 在 `backend/app/models` 中构建了 `ChatSession` 与 `Message` 的一对多实体关联模型。
- ✨ 新增: 完成任务 T006，在 `backend/app/core/db.py` 中实现了基于 SQLAlchemy 2.0 和 aiosqlite 的全异步 SQLite 数据库引擎与会话工厂。
- ✨ 新增: 完成任务 T005.1，在 `backend/requirements.txt` 中追加了 `langgraph-checkpoint-sqlite`, `sqlalchemy` 和 `aiosqlite` 依赖，以支持高级图记忆持久化。
- ✨ 新增: 完成任务 T005，为 React 前端配置 ESLint + Prettier，为 Python 后端引入 Ruff，并完成工程化基建（阶段 1 结束）。
- ✨ 新增: 完成任务 T004，在 `backend/requirements.txt` 中配置并安装 Python 后端核心库依赖（FastAPI, LangGraph, Neo4j 等）。
- ✨ 新增: 完成任务 T003，在 `backend/` 下初始化 Python 虚拟环境 (venv) 及依赖配置和 `.env.example`。
- ✨ 新增: 完成任务 T002，在 `package.json` 中初始化 React 前端（引入 Vite, Ant Design 和 Zustand）。
- ✨ 新增: 完成任务 T001，创建项目核心目录结构 (src-tauri, src, backend) 及 .gitignore 文件。

### 内部修订 (2026-03-23)
- 📝 更新: `constitution.md` 升级至 v1.3.0，新增第七项原则“任务闭环与版本同步”，要求每次任务完成后必须推送代码并更新 CHANGELOG。
- 📝 更新: `tasks-template.md` 任务模板，增加任务完成时的 Git push 和日志记录检查项。

### 项目初始化（2026-03-21）
- 📋 新增：`docs/PLAN.md` — 渐进式开发计划（M0-M8 里程碑）
- 📊 新增：`docs/PROGRESS.md` — 开发进度日志
- 📝 新增：`docs/CHANGELOG.md` — 变更记录
- 🏗️ 新增：`docs/architecture/overview.md` — 架构概览
- 🧭 新增：`docs/decisions/001-tech-stack.md` — 技术栈选型决策
