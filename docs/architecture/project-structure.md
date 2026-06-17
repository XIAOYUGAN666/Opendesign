# 项目结构

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-17
Review Due: 2026-06-28
Scope: cross-cutting

当前仓库是前后端一体项目。后端采用简化模块化单体，Agent Server 和 Deep Agents 负责智能体运行态，OpenDesign 模块负责产品能力与业务元数据。

## 顶层目录

```text
.
├── backend/
│   ├── app/
│   │   ├── api/             # HTTP 外壳
│   │   ├── agent/           # Deep Agents 运行内核
│   │   ├── modules/         # 平台产品功能
│   │   ├── integrations/    # 外部系统适配器
│   │   └── platform/        # 公共基础设施
│   ├── skills/              # Deep Agents skills
│   ├── tests/
│   └── requirements.txt
├── docs/
├── e2e/
├── src/
├── langgraph.json
└── package.json
```

## Backend

```text
backend/app/
├── api/
│   ├── app.py               # FastAPI 创建和模块 router 挂载
│   └── health.py
├── agent/
│   ├── graph.py             # Agent Server graph factory
│   ├── coordinator/         # context、state、middleware、subagents、HITL
│   └── capabilities/        # tool catalog、MCP/web tools、risk policy
├── modules/
│   ├── accounts/
│   ├── agents/
│   ├── approvals/
│   ├── artifacts/
│   ├── attachments/
│   ├── audit/
│   ├── connectors/
│   ├── conversations/
│   ├── evaluations/
│   ├── knowledge/
│   ├── marketplace/
│   ├── memory/
│   ├── notifications/
│   ├── projects/
│   ├── skills/
│   ├── usage/
│   └── workflows/
├── integrations/
│   ├── dlubal/
│   ├── langgraph_server/
│   └── mock_mcp/
└── platform/
    ├── config.py
    ├── context.py
    ├── database/
    ├── events/
    ├── observability/
    ├── security/
    └── storage/
```

新增功能的归类规则见 [backend/app/README.md](../../backend/app/README.md)，模块目录见 [backend/app/modules/README.md](../../backend/app/modules/README.md)。核心依赖方向：

```text
api -> agent / modules
agent -> modules / integrations / platform
modules -> integrations / platform
integrations -> platform
platform -> Python / third-party libraries
```

模块之间不能读取对方 repository；跨模块调用公开 service 或领域事件。每个模块从 `api.py`、`service.py`、`models.py`、`repository.py`、`tools.py` 中按需增加文件，不创建全局 services/models/repositories。

## Agent Server 资源边界

Agent Server 拥有 assistants、threads、runs、checkpoints、crons、streaming、interrupts 和 Deep Agents 运行态。OpenDesign 数据库保存产品配置、业务归属以及 `assistant_id`、`thread_id`、`run_id`、`cron_id` 映射，不复制运行状态。

## Skills

Deep Agents skills 位于 `backend/skills/*/SKILL.md`，现有技能包括附件分析、Dlubal/RFEM、工程报告、知识引用、审批安全和 RFEM 建模。

## Frontend

```text
src/
├── main.tsx
├── features/
│   ├── admin/
│   ├── chat/
│   └── connectors/
└── test/
```

`src/features/chat` 当前采用 assistant-ui 推荐的 runtime/primitives 分层：

```text
src/features/chat/
├── ChatLayout.tsx
├── assistant-ui/       # markdown、tool fallback、data parts、MCP 配置入口
├── features/
│   ├── attachments/    # assistant-ui AttachmentAdapter + /api/attachments
│   ├── data-parts/     # todos、subagents、mcp_snapshot 渲染
│   └── mcp/            # assistant-ui MCP connector/storage bridge
├── runtime/            # OpenDesignRuntimeProvider + run context helpers
└── ui/                 # Thread、Message、Composer、ThreadSidebar
```

旧 `src/features/chat/components`、`extensions`、`lib` 和 `tools` 目录已从当前聊天 UI 主线移除。

## Tests

- Backend pytest：`backend/tests`
- 架构约束：`backend/tests/architecture`
- Frontend Vitest：`src/test`
- Agent Server E2E：`e2e/chat-runtime-e2e.spec.ts`

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests -q
npm run agent:check
npm test
npm run build
```
