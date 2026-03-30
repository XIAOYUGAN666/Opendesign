# 项目目录结构说明

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-03-30
Review Due: 2026-04-15
Scope: cross-cutting

## 1. 设计目标

目录结构的目标是让 AI 与人协作时边界清晰、改动可控：

1. 前后端与桌面壳层职责分离。
2. 运行时编排、工具网关、状态存储分层。
3. 文档按 architecture/reference/runbooks/decisions 分类维护。

## 2. 推荐目录视图

```text
Opendesign/
├── src-tauri/               # 桌面壳层（窗口、权限、sidecar 生命周期）
│   ├── src/
│   ├── capabilities/
│   ├── icons/
│   └── tauri.conf.json
├── src/                     # Web 前端
│   ├── components/
│   ├── features/
│   │   ├── agent/            # assistant-ui runtime、配置面板、API 适配
│   │   ├── chat/             # chat v1 多轮会话模块（US1/US2）
│   │   │   ├── components/
│   │   │   ├── services/
│   │   │   └── store/
│   │   └── admin/            # 管理端功能骨架
│   ├── hooks/
│   └── store/
├── backend/                 # Python 后端
│   ├── app/
│   │   ├── api/
│   │   │   ├── agent.py
│   │   │   └── chat.py
│   │   ├── runtime/
│   │   ├── graphs/
│   │   ├── tools/
│   │   ├── state/
│   │   ├── telemetry/
│   │   └── models/           # 运行时消息与配置版本存储
│   └── tests/
└── docs/
    ├── architecture/
    ├── decisions/
    ├── reference/
    ├── runbooks/
    ├── tutorials/
    └── templates/
```

## 3. 维护约束

1. 不在 `src-tauri` 复制业务协议逻辑。
2. 后端 API 与状态行为变更需同步 `reference/` 文档。
3. 生产故障处理流程沉淀在 `runbooks/`。
4. 技术选型与关键取舍写入 `decisions/`。
5. 功能任务完成后按 `DOCS_UPDATE_PLAYBOOK` 执行最小更新清单与 CHANGELOG 留痕。

## 4. 关联文档

- 架构总览：`overview.md`
- 技术栈：`tech-stack.md`
- 文档中心：`../README.md`
