# 项目目录结构说明

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-03
Review Due: 2026-06-15
Scope: cross-cutting

目录结构的目标是让前端、Agent Server graph、辅助管理 API、桌面壳层和文档边界清晰，便于 AI 与人协作时控制改动范围。

## 1. 当前目录视图

```text
Opendesign/
├── langgraph.json             # LangGraph Agent Server 配置，注册 graph 与 http.app
├── package.json               # 前端、Agent Server、测试与构建脚本
├── backend/
│   ├── main.py                # LangGraph http.app 稳定入口，re-export app.api.app:app
│   ├── mcp.example.json       # MCP 配置模板，复制为 backend/mcp.json 使用
│   ├── mcp.json               # 本地 MCP 配置，不作为共享事实来源提交真实密钥
│   ├── requirements.txt       # Python runtime 依赖
│   ├── skills/                # 后端运行时 skill 注入目录，每个子目录一个 SKILL.md
│   ├── app/
│   │   ├── api/
│   │   │   ├── app.py           # 唯一 Auxiliary FastAPI app，include routers
│   │   │   ├── deps.py          # admin store、知识库根目录、HTTP probe 等依赖
│   │   │   ├── schemas.py       # Auxiliary API request schemas
│   │   │   └── routers/
│   │   │       ├── health.py
│   │   │       ├── knowledge_admin.py
│   │   │       ├── mcp_admin.py
│   │   │       └── thread_capabilities.py
│   │   ├── agent/
│   │   │   ├── graph.py          # graph id=agent 的工厂入口
│   │   │   ├── state.py          # LangGraph state schema
│   │   │   ├── nodes.py          # 模型节点与工具选择
│   │   │   ├── context.py        # 上下文压缩、tool result 预算、transcript 与 reactive compact
│   │   │   ├── routing.py        # 普通 agent/tool loop 条件路由
│   │   │   ├── prompting.py      # 运行时系统提示词 section 组装
│   │   │   ├── rag/
│   │   │   │   ├── knowledge.py  # 多知识源编排子流程
│   │   │   │   └── dlubal.py     # Dlubal 兼容函数与 payload grading
│   │   │   ├── runtime/
│   │   │   │   ├── modeling.py   # 模型选择、绑定工具、重试
│   │   │   │   ├── recovery.py   # 模型错误分类、退避、输出截断恢复
│   │   │   │   ├── memory.py     # SQLite Store 结构化长期记忆
│   │   │   │   ├── task_system.py # Persistent Task System SQLite store
│   │   │   │   └── persistence.py # SQLite checkpoint/store adapter
│   │   │   └── tools/
│   │   │       ├── registry.py   # 工具 metadata、registry、runtime 装配
│   │   │       ├── hooks.py      # ToolNode 生命周期 hook registry
│   │   │       ├── todos.py      # todo_write planning tool 与 state update
│   │   │       ├── task_system.py # task_create/list/get/claim/complete 持久任务图工具
│   │   │       ├── skills.py     # load_skill 工具、backend/skills 扫描与 catalog
│   │   │       ├── tasks.py      # task subtask delegation tool 与隔离上下文执行器
│   │   │       ├── compact.py    # compact context tool 与 context_summary state update
│   │   │       ├── capabilities.py # state-aware tool selector 入口
│   │   │       ├── policy.py     # RFEM 风险分类与 HITL interrupt
│   │   │       ├── mcp.py        # MultiServerMCPClient 加载
│   │   │       └── web_search.py # Tavily search tool 构建
│   │   ├── knowledge/
│   │   │   ├── runtime.py        # KnowledgeSourceDescriptor / Registry
│   │   │   ├── sources.py        # PDF / URL / txt 链接清单来源扫描
│   │   │   ├── store.py          # admin SQLite store
│   │   │   ├── indexer.py        # Chroma 索引重建
│   │   │   ├── tools.py          # search_dlubal_knowledge LangChain tool
│   │   │   └── models.py
│   │   └── runtime/
│   │       ├── config.py         # env、MCP、模型、Dlubal 配置
│   │       └── model_factory.py  # provider:model、web intent、middleware helpers
│   └── tests/
├── src/
│   ├── main.tsx              # Web 路由与 admin role guard
│   ├── components/
│   │   ├── ChatLayout.tsx    # useStream 主界面、工具开关、审批 UI
│   │   └── ChatLayout.css
│   └── features/
│       ├── chat/
│       │   ├── README.md
│       │   └── components/
│       │       ├── AppNav.tsx
│       │       └── MarkdownMessage.tsx
│       └── admin/
│           ├── README.md
│           ├── api.ts
│           └── pages/
│               ├── AdminPage.tsx
│               ├── KnowledgeAdminPage.tsx
│               └── McpAdminPage.tsx
├── src-tauri/
│   ├── src/main.rs
│   ├── capabilities/default.json
│   └── tauri.conf.json
└── docs/
    ├── architecture/
    ├── decisions/
    ├── reference/
    ├── runbooks/
    ├── tutorials/
    ├── templates/
    └── superpowers/
```

## 2. 当前边界

1. `backend/app/agent`

- 只承载 LangGraph graph、工具治理、模型节点、RAG 分支和持久化适配。
- `backend/app/agent/tools/skills.py` 只实现加载逻辑；实际运行时技能内容固定放在 `backend/skills/`。
- 不承载前端页面状态。
- 不再承载旧 `/api/v1/chat/*` 或 `/ws/v1/chat/*` 主链路。

2. `backend/main.py`

- 是 `langgraph.json` 指向的稳定 `http.app` 入口。
- 只 re-export [backend/app/api/app.py](../../backend/app/api/app.py) 中的唯一 auxiliary FastAPI app。
- 具体 admin workbench、知识库、MCP 诊断和 thread capabilities 路由位于 `backend/app/api/routers/`。
- 不是聊天 streaming 协议入口。

3. `src/components/ChatLayout.tsx`

- 是当前聊天体验主入口。
- 负责 `useStream`、历史会话、run cancel、tool timeline、RFEM 审批和 capability toggles。

4. `src/features/admin`

- 是当前本机管理工作台，不再是空壳。
- 管理 Dlubal 知识来源/索引任务、RFEM MCP 连接、工具策略和审计列表。

5. `src-tauri`

- 只负责桌面壳层、sidecar 生命周期和最小权限。
- 不复制 Agent Server 协议逻辑。

## 3. 维护约束

1. Graph、工具、RAG 或 MCP 改动需同步 `architecture/backend.md` 与 `reference/ai-strategy.md`。
2. Auxiliary API 改动需同步 `reference/api-chat-runtime.md`。
3. 前端页面、路由或 API client 改动需同步 `architecture/frontend-web.md` 与 feature README。
4. 配置或启动脚本改动需同步 `reference/configuration.md`、runbook 和 tutorial。
5. 架构级取舍写入 `decisions/`。
6. 功能任务完成后按 `DOCS_UPDATE_PLAYBOOK.md` 执行最小更新清单，并追加 `CHANGELOG.md`。

## 4. 关联文档

- 架构总览：`overview.md`
- 后端架构：`backend.md`
- Web 前端：`frontend-web.md`
- 技术栈：`tech-stack.md`
- 文档中心：`../README.md`
