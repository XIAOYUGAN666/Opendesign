---
title: "OpenDesign 文档中心与文档治理指南"
owner: "architecture-team"
status: "active"
ssot_level: "primary"
last_updated: "2026-08-06"
---

# OpenDesign 文档中心与文档治理指南

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-08-06
Scope: Windows desktop agent mainline

本文档既是 `docs/` 目录的入口索引与全局地图，也是 OpenDesign 的**文档治理指南与更新 Playbook**。

---

## 1. 主线架构与可部署单元

当前系统主线由 React/Vite 前端 UI、Tauri v2 Rust 本地宿主与控制面、LangGraph Agent Server 和 FastMCP Provider 协作组成：

- **`apps/desktop`**：Tauri + assistant-ui 桌面宿主，负责 UI、本地 MCP server 生命周期和本地进程状态。
- **`apps/backend/agent-server`**：本地 LangGraph Agent Server，导出 Deep Agents mainline `agent`。
- **`apps/backend/mcp-providers`**：第一方 FastMCP provider package（如 `dlubal-rfem`）。
- **`scripts/smoke-mainline-local.ps1`**：本地主线全量 smoke 测试脚本。
- **`scripts/smoke-core-loop.ps1`**：核心闭环 smoke 测试脚本。

新增能力时，先通过 `PRODUCT_POSITIONING.md` 判断它是否服务于跨软件工程 Cowork 主线，再判定能力归属（Desktop Host、Tauri 控制面、Agent Server、MCP provider 或文档/测试）。涉及 Tauri、assistant-ui、LangGraph、LangChain、Deep Agents、MCP 和 FastMCP 等领域时，优先使用对应官方生态的架构、协议和扩展点。

---

## 2. Diátaxis 内容分类与事实源索引

OpenDesign 遵循 **Diátaxis 4 向内容模型**，所有文档按其性质归入四大类：

| Diátaxis 分类 | 代表文档 / 目录 | 职责说明 | SSOT 级别 |
|---|---|---|---|
| **Explanation (架构与原理)** | [`PRODUCT_POSITIONING.md`](file:///d:/AI/Opendesign/docs/PRODUCT_POSITIONING.md) | **产品方向唯一事实源**：产品定位、目标受众与红线边界。 | Primary |
| | [`architecture/windows-desktop-agent-core-loop.md`](file:///d:/AI/Opendesign/docs/architecture/windows-desktop-agent-core-loop.md) | **系统架构唯一事实源**：全栈闭环架构、通信协议与分层规则。 | Primary |
| | [`architecture/current-architecture.md`](file:///d:/AI/Opendesign/docs/architecture/current-architecture.md) | 当前架构高级摘要与核心模块交互全景。 | Secondary |
| **How-to (指南与操作)** | [`development/DEVELOPMENT_TESTING.md`](file:///d:/AI/Opendesign/docs/development/DEVELOPMENT_TESTING.md) | 全栈环境搭建、测试运行、smoke 冒烟验证与排错指南。 | Secondary |
| | [`apps/desktop/docs/`](file:///d:/AI/Opendesign/apps/desktop/docs) | 桌面宿主（React 19 / Vite + Tauri v2 Rust）私有实现指南。 | Secondary |
| | [`apps/backend/agent-server/docs/`](file:///d:/AI/Opendesign/apps/backend/agent-server/docs) | LangGraph Agent Server + Deep Agents 模块私有指南。 | Secondary |
| | [`apps/backend/mcp-providers/docs/`](file:///d:/AI/Opendesign/apps/backend/mcp-providers/docs) | FastMCP Provider 软件适配器私有指南。 | Secondary |
| **Reference (参考手册)** | [`development/python-environments.md`](file:///d:/AI/Opendesign/docs/development/python-environments.md) | 基于 `uv` 的 Python 3.12.10 多子项目虚拟环境规范。 | Secondary |
| | [`architecture/adr/`](file:///d:/AI/Opendesign/docs/architecture/adr) | 架构决策记录 (Architectural Decision Records)。 | Secondary |
| | [`templates/`](file:///d:/AI/Opendesign/docs/templates) | 文档标准规范模版 (Frontmatter, ADR, Runbook 等)。 | Template |
| | *自动生成的 Schema/API* | FastMCP Tool Schema, OpenAPI, Tauri IPC 命令表 (禁止手写)。 | Reference |
| **Tutorials (教程/快速上手)** | [`README.md` (本文件)](#54-推荐标准验证命令) | 全栈快速搭建与冒烟测试速查教程。 | Secondary |
| **Background (背景与历史)** | [`_archive/`](file:///d:/AI/Opendesign/docs/_archive) | 已废弃或已被替代的历史参考文档（隔离区）。 | Background |
| | [`superpowers/`](file:///d:/AI/Opendesign/docs/superpowers) | 历史演进 Plan 与 Spec 记录（不可作为当前事实源）。 | Background |
| | [`CHANGELOG.md`](file:///d:/AI/Opendesign/docs/CHANGELOG.md) | 历史版本变更日志。 | Background |

---

## 3. 文档治理规范与事实源权威规则

### 3.1 产品定位文档
- [`PRODUCT_POSITIONING.md`](file:///d:/AI/Opendesign/docs/PRODUCT_POSITIONING.md) 是产品方向事实源。
- 新增产品能力、改变用户核心对象、引入新的工作区/项目/记忆/连接器概念，或调整跨软件 Cowork 定位时，**必须先更新并评审产品定位文档**，不能只在实现计划或历史 Spec 中改变方向。
- 它不声明代码完成状态；当前实现、运行路径和验证结果以当前架构文档和实际代码为准。

### 3.2 当前态文档
当前态文档必须准确描述新主线结构（`apps/desktop`、`apps/backend/agent-server`、`apps/backend/mcp-providers` 及对应的本地运行脚本）。
- 产品方向事实来源是 `docs/PRODUCT_POSITIONING.md`。
- 架构事实来源是 `docs/architecture/windows-desktop-agent-core-loop.md`。

### 3.3 架构决策记录 (ADR)
系统级 ADR 存放在 `docs/adr/`，文件名使用递增编号：
```txt
docs/adr/0001-short-title.md
docs/adr/0002-short-title.md
```
ADR 记录已经形成的架构决策和取舍；如果 ADR 与当前代码或当前架构文档冲突，应更新 ADR 或重新记录 superseded 决策，而不是继续引用旧路径。

### 3.4 历史文档归档规则
以下目录仅保留历史背景与设计推导，**绝对不能作为当前运行态事实来源**：
- `docs/superpowers/specs/`
- `docs/superpowers/plans/`
- `docs/CHANGELOG.md`

如果历史文档与当前代码冲突，严格以当前代码和 [`docs/architecture/windows-desktop-agent-core-loop.md`](file:///d:/AI/Opendesign/docs/architecture/windows-desktop-agent-core-loop.md) 为准。

---

## 4. 代码提交与文档更新要求

1. **架构边界变更**：改动架构边界或跨层协作时，必须同步更新 [`docs/architecture/windows-desktop-agent-core-loop.md`](file:///d:/AI/Opendesign/docs/architecture/windows-desktop-agent-core-loop.md)。
2. **验证方式变更**：改动验证方式或 smoke 脚本时，同步更新本文档第 5 节 Playbook。
3. **MCP / Tool 变更**：改动 MCP server、工具策略、官方 MCP config 或验证方式时，同步更新对应 `apps/backend/mcp-providers`、Agent Server、Desktop Host 和当前态文档。
4. **废弃路径清理**：严禁在当前态文档中引用已经删除或废弃的旧路径（如单体后端目录等）。

---

## 5. 文档更新 Playbook 与自检 Checklist

当代码改动影响运行方式、架构边界、配置、工具策略、模型策略或用户可见行为时，必须按本 Playbook 更新文档。

### 5.1 优先确认代码事实

修改或自检文档前，优先读取以下代码入口：
- `apps/desktop`：Tauri 桌面宿主、assistant-ui 前端、本地 MCP server 启停入口。
- `apps/desktop/src-tauri/src/services/mcp_server_runtime_registry.rs`：MCP server lifecycle registry。
- `apps/backend/agent-server/langgraph.json`：本地 LangGraph Agent Server graph 配置。
- `apps/backend/agent-server/app/agent`：Deep Agents mainline graph factory。
- `apps/backend/agent-server/app/agent/params`：`create_deep_agent` 参数适配包、官方参数 coverage 和 MCP tools adapter。
- `apps/backend/mcp-providers/<provider>`：第一方 FastMCP server。
- `scripts/smoke-mainline-local.ps1`：当前主线完整 smoke 验证。
- `scripts/smoke-core-loop.ps1`：核心闭环 smoke 验证。

### 5.2 最小更新范围

- **架构或目录边界变化**：更新 `docs/architecture/windows-desktop-agent-core-loop.md`。
- **MCP server、工具策略或 runtime MCP discovery 变化**：更新对应 `apps/backend/mcp-providers/<provider>`、Agent Server、Desktop Host 和架构说明。
- **Desktop Host 进程、权限、UI 或 Tauri command 变化**：更新桌面宿主相关说明。
- **Agent Server、Deep Agents、LangChain tools / middleware 变化**：更新 Agent Server 相关说明。
- **MCP server 新增或协议变化**：更新对应 `apps/backend/mcp-providers/<provider>/README.md` 和架构说明。
- **重要变更收口**：追加 `docs/CHANGELOG.md` 的 `[未发布]`。

### 5.3 提交前自检 Checklist

提交代码与文档前，必须确认以下选项：
- [ ] 文档中引用的所有路径在仓库中依然真实存在。
- [ ] 当前态文档如果引用方案验收项，必须明确标明其在代码中是已完成、预留还是未完成。
- [ ] 当前态文档不再把已移走的根目录 `src/`、根目录 `src-tauri/`、根目录 `langgraph.json` 或 `backend/` 描述为当前主线。
- [ ] 明确标注 Desktop Host 负责本地 MCP server lifecycle 和 FastMCP visibility。
- [ ] 明确标注 Agent Server 通过 runtime MCP middleware 连接第一方 MCP endpoint，并通过 Deep Agents mainline 执行。
- [ ] 明确标注第一方 MCP server 位于 `apps/backend/mcp-providers`。
- [ ] 高风险工具审批必须声明经过 LangGraph / Deep Agents interrupt-resume。
- [ ] 对应 evidence 文档记录了本轮实际运行的验证命令；若本机条件阻塞必须显式说明。

### 5.4 推荐标准验证命令

```powershell
# 1. Agent Server 单元与集成测试
cd D:\AI\Opendesign\apps\backend\agent-server
uv run python -m pytest -q

# 2. FastMCP Provider 测试 (以 dlubal-rfem 为例)
cd D:\AI\Opendesign\apps\backend\mcp-providers\dlubal-rfem
uv run --extra test python -m pytest -q

# 3. Desktop 前端测试与构建
cd D:\AI\Opendesign\apps\desktop
npm test
npm run build

# 4. Tauri Core Rust 测试与编译检查
cd D:\AI\Opendesign\apps\desktop\src-tauri
cargo test
cargo check

# 5. 主线全量 Smoke 脚本验证
cd D:\AI\Opendesign
powershell -ExecutionPolicy Bypass -File scripts\smoke-mainline-local.ps1
```
