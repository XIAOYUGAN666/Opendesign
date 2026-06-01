# OpenDesign 文档中心

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-01
Review Due: 2026-06-15
Scope: cross-cutting

本目录是项目文档单一入口。当前文档以实际代码为准：前端主链路是 React + `@langchain/react` `useStream`，后端主链路是 LangGraph Agent Server + 显式 `StateGraph`，辅助管理接口通过 `langgraph.json` 的 `http.app` 挂载到同一个 Agent Server。

## 1. 先读什么

- 新同学上手：`tutorials/local-web-agent-quickstart.md`
- 当前系统架构：`architecture/overview.md`
- 后端 graph / 工具 / RAG：`architecture/backend.md`
- Web 与管理端：`architecture/frontend-web.md`
- 桌面壳层：`architecture/frontend-tauri.md`
- 技术栈：`architecture/tech-stack.md`
- 项目目录结构：`architecture/project-structure.md`
- 技术决策历史：`decisions/`
- 文档治理规则：`DOCS_GOVERNANCE.md`
- 文档更新清单：`DOCS_UPDATE_PLAYBOOK.md`

高优先级参考：

- API 与辅助管理接口：`reference/api-chat-runtime.md`
- 配置参考：`reference/configuration.md`
- AI / 模型 / 工具策略：`reference/ai-strategy.md`
- 评测标准：`reference/evaluation-standard.md`
- 本地排障：`runbooks/local-runtime-troubleshooting.md`
- 发布前检查：`runbooks/deploy-local-production-checklist.md`
- Provider 故障处置：`runbooks/incident-provider-unavailable.md`

## 2. 当前运行态速览

```text
React/Vite Web UI
  ├─ /                  ChatLayout + useStream(SSE)
  ├─ /admin             本机管理入口
  ├─ /admin/knowledge   Dlubal 知识来源与索引任务
  └─ /admin/mcp         RFEM MCP 连接、工具策略、审计
        │
        ▼
LangGraph Agent Server 127.0.0.1:2024
  ├─ graph id: agent -> backend/app/agent/graph.py:make_graph
  ├─ v2 event streaming -> /threads/{thread_id}/commands + /stream/events
  └─ auxiliary FastAPI -> backend/main.py:app
        │
        ▼
Explicit StateGraph
  ├─ 普通 agent/tool loop
  ├─ Dlubal 专用 agentic RAG 分支
  ├─ Tool Registry + state/intent selector
  ├─ RFEM MCP 高风险工具 interrupt 审批
  ├─ SQLite checkpoint / Store 长期记忆
  └─ Chroma Dlubal 知识索引
```

## 3. 文档分类（Diataxis）

采用 Diataxis 四分法，减少“文档写了但找不到”的问题：

- Tutorial（教程）：面向第一次做某件事的人
- How-to（操作指南）：完成具体任务的步骤
- Reference（参考）：API、配置、错误码等可查表信息
- Explanation（解释）：设计原理与取舍

## 4. OpenDesign 目录约定

- `architecture/`：Explanation（架构原理、模块边界）
- `decisions/`：Explanation（ADR 决策与权衡）
- `runbooks/`：How-to（运维、排障、发布流程）
- `reference/`：Reference（接口、配置、模型/工具策略）
- `tutorials/`：Tutorial（新人学习路径）
- `templates/`：文档模板
- `superpowers/`：任务计划与设计记录，保留为过程文档，不作为当前运行态唯一事实来源

## 5. 维护原则

- 代码与文档同 PR 提交。
- 影响行为的改动必须同步更新至少一份当前态文档。
- 每篇核心文档需包含 Owner、Status、Last Updated、Review Due、Scope。
- ADR 用于记录“为什么这么做”，不要把历史 ADR 改写成当前实现说明。
- 当前态以代码为准：`langgraph.json`、`backend/app/agent/*`、`backend/main.py`、`src/components/ChatLayout.tsx` 和 `src/features/admin/*` 是优先校验入口。
