# 项目目录结构说明

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-05-20
Review Due: 2026-06-15
Scope: cross-cutting

## 1. 设计目标

目录结构的目标是让 AI 与人协作时边界清晰、改动可控：

1. 前端、Agent Server graph、桌面壳层职责分离。
2. Agent 逻辑集中在 LangGraph Agent Server graph 入口。
3. 文档按 architecture/reference/runbooks/decisions 分类维护。

## 2. 当前目录视图

```text
Opendesign/
├── langgraph.json            # LangGraph Agent Server 配置
├── package.json              # 前端、Agent Server dev scripts
├── backend/                  # Agent Server Python graph 依赖
│   ├── mcp.example.json      # 本地 MCP 配置模板，复制为 backend/mcp.json 使用
│   ├── app/
│   │   ├── agent/
│   │   │   ├── graph.py       # graph id=agent 的工厂入口
│   │   │   ├── state.py       # LangGraph state schema
│   │   │   ├── nodes.py       # StateGraph 节点
│   │   │   ├── routing.py     # 条件边路由
│   │   │   ├── prompts.py     # 系统提示词
│   │   │   ├── modeling.py    # 模型选择、绑定工具、重试
│   │   │   ├── memory.py      # 长期记忆读写
│   │   │   ├── persistence.py # SQLite checkpoint/store adapter
│   │   │   └── mcp.py         # MCP tools 加载
│   │   └── runtime/
│   │       ├── config.py      # 模型/MCP/重试配置
│   │       └── model_factory.py
│   └── tests/
├── src/                      # Web 前端
│   ├── components/
│   │   ├── ChatLayout.tsx     # useStream 主界面
│   │   └── ChatLayout.css
│   └── features/
│       ├── chat/
│       │   └── components/
│       │       └── MarkdownMessage.tsx
│       └── admin/             # 管理端空壳/历史保留
├── src-tauri/                # 桌面壳层
│   ├── src/
│   ├── capabilities/
│   ├── icons/
│   └── tauri.conf.json
└── docs/
    ├── architecture/
    ├── decisions/
    ├── reference/
    ├── runbooks/
    ├── tutorials/
    └── templates/
```

## 3. 当前边界

1. `backend/app`

- 只承载 Agent Server graph 与运行时配置。
- 不再承载自定义 `/api/v1/chat/*` 或 `/ws/v1/chat/*` 主链路。

2. `src/components/ChatLayout.tsx`

- 是当前 Web 聊天体验的主入口。
- 通过 `@langchain/react` `useStream` 连接 Agent Server。

3. `src/features/chat`

- 保留 Markdown 渲染和模块元信息。
- 不再维护旧 `runtimeClient`、`wsClient`、conversation store。

## 4. 维护约束

1. 不在 `src-tauri` 复制 Agent Server 协议逻辑。
2. Agent Server 协议、依赖版本或启动参数变更需同步 `reference/`、`runbooks/` 和 `tutorials/`。
3. 生产故障处理流程沉淀在 `runbooks/`。
4. 技术选型与关键取舍写入 `decisions/`。
5. 功能任务完成后按 `DOCS_UPDATE_PLAYBOOK` 执行最小更新清单与 CHANGELOG 留痕。

## 5. 关联文档

- 架构总览：`overview.md`
- 技术栈：`tech-stack.md`
- 文档中心：`../README.md`
