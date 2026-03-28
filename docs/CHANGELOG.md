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

### 内部修订 (2026-03-28)
- 🗑️ 删除: 下线 legacy chat 能力，移除后端 `backend/app/api/chat.py` 以及 chat 会话模型文件。
- 🗑️ 删除: 移除前端 legacy chat 层（`src/hooks/useChat.ts`、`src/store/chatStore.ts`、`src/features/chat/*`）。
- 🔧 修改: `src/components/ChatLayout.tsx` 清理为 Agent-only 运行面板，前端 UI 不再包含会话聊天入口。

### 内部修订 (2026-03-28)
- ✨ 新增: 完成 T050-T052，多 Provider 适配与路由降级能力落地（OpenAI/Anthropic/Gemini + fallback 链）。
- ✨ 新增: 完成 T053，多租户越权安全测试 `backend/tests/integration/test_multitenant_isolation.py`。
- ✨ 新增: 完成 T054，k6 压测脚本 `backend/tests/performance/k6-agent-runtime.js`，覆盖 execute/status/retry。
- 🔧 修改: 生产起步参数与超时阈值落地（tenant/client 固定策略，QPS 60/20，LLM 20s/45s，HTTP 60s，WS 心跳 15s）。
- 📝 文档: 同步 `docs/architecture/*` 多份架构文档与 `specs/003-deep-agent-production/quickstart.md`。
- 🧪 验收: 完成 T055 真实链路验证证据记录；完成 T062 最终 E2E 验收报告（当前判定 NOT READY，阻断为 PROVIDER_UNAVAILABLE）。

### 内部修订 (2026-03-27)
- ✨ 新增: 落地任务包 B（模型策略），`ModelRouter` 支持复杂度选模（default/complex）与失败降级链（fallback_models）。
- ✨ 新增: 落地任务包 C（持久化与恢复第一版），新增 `CHECKPOINTER_BACKEND=sqlite` 与 `RUN_STATE_BACKEND=sqlite` 能力，支持按 `thread_id` 保存/恢复中断任务上下文（`resume=true`）。
- 🔧 修改: `chat` WebSocket 入口接入 `thread_id + resume` 流程；中断后保存 pending，上次任务成功完成后自动清理 pending。
- ✅ 测试: 新增 `test_model_router.py`、`test_run_state_store.py`、`test_checkpointer.py`，并扩展 `test_runtime_config.py`。
- ✅ 验证: 后端测试通过（`22 passed`）。

### 内部修订 (2026-03-27)
- ✨ 新增: 落地任务包 A（多 MCP 生产接入第一批），`ToolGateway` 支持服务级 `enabled/retries/timeout/backoff` 控制与配置清洗。
- ✨ 新增: `MCPRegistry` 增加本地工具注册/反注册能力，便于后续扩展本地或模拟 server。
- ✅ 测试: 新增 `backend/tests/test_runtime_config.py`，并扩展 `backend/tests/test_tool_gateway.py` 覆盖禁用 server、服务级重试、client 配置清洗场景。
- ✅ 验证: 后端测试通过（`15 passed`）。

### 内部修订 (2026-03-27)
- 🧱 架构重构: 后端改为全新单轨架构，不再保留旧逻辑兼容分支，用于避免后续开发混淆。
- 📝 新增: 新增后端架构设计文档 [docs/architecture/backend-architecture-v2.md](architecture/backend-architecture-v2.md)，用于后续开发指导。
- 🗑️ 删除: 保持删除旧版架构文档 `docs/architecture/backend-architecture-design.md`，不再回退。

### 内部修订 (2026-03-27)
-  新增: 增加 `docs/RUN_GUIDE.md`，提供面向新成员的完整启动文档（Web、Tauri、RFEM MCP 与常见故障处理）。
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
