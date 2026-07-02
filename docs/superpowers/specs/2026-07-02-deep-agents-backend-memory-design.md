# Deep Agents Backend 与 Memory 设计

Owner: OpenDesign Team
Status: Approved
Date: 2026-07-02

## 背景

OpenDesign Agent Server 是一个 LangGraph Agent Server graph，通过
`apps/agent-server/app/agent/agent.py:make_agent` 导出 `agent`。当前 Agent
由 Deep Agents `create_deep_agent(...)` 组装，
`apps/agent-server/app/agent/params/` 只作为官方参数适配层存在。

当前 backend 已经传入：

```python
CompositeBackend(
    default=StateBackend(),
    routes={
        "/skills/": FilesystemBackend(
            root_dir=apps/agent-server/skills,
            virtual_mode=True,
        ),
    },
)
```

本设计在这个形态上启用官方 Deep Agents `memory` 参数和 `StoreBackend`，
同时继续把项目内置 skills 作为版本化文件保存在
`apps/agent-server/skills`。

已查阅的官方资料：

- Deep Agents Skills: https://docs.langchain.com/oss/python/deepagents/skills
- Deep Agents Memory: https://docs.langchain.com/oss/python/deepagents/memory
- Deep Agents Backends: https://docs.langchain.com/oss/python/deepagents/backends
- LangGraph Stores: https://docs.langchain.com/oss/python/langgraph/stores
- `create_deep_agent` API reference: https://reference.langchain.com/python/deepagents/graph/create_deep_agent

## 目标

- 使用 `CompositeBackend` 作为主要 Deep Agents backend。
- 保持默认 backend 为 `StateBackend()`，让 scratch files、内部 conversation
  history 和 offloaded tool results 继续保持 thread-scoped。
- 保持项目内置 skills 位于 `apps/agent-server/skills`，虚拟挂载为
  `/skills/`。
- 启用长期记忆：`memory=["/memories/AGENTS.md"]`。
- 将 `/memories/` 路由到 `StoreBackend`，不使用 `FilesystemBackend`。
- 保持 Agent Server 使用官方 Deep Agents 与 LangGraph store 扩展点。
- 不把生产级多用户 memory、auth 或用户自管理 skills 描述为已完成能力。

## 非目标

- 不实现自研 Agent runtime、自定义文件协议或私有 memory schema。
- 不修改 Desktop Host 或 Tauri 的本地进程生命周期控制。
- 不实现用户自管理任意 skill library。
- 不实现生产 auth、tenant isolation 或 store authorization。
- 不实现 RAG 或 knowledge-base。
- 不把 `apps/agent-server/skills` 迁移到 `.run`、用户 home 目录或 CLI 约定目录。

## 官方模型

Deep Agents skills 是包含 `SKILL.md` 的目录。SDK 只加载
`skills=[...]` 显式传入的路径，不会自动扫描 `~/.deepagents` 或
`~/.agents` 这类 CLI 目录。

Deep Agents memory 在 Agent 看来是文件形态。memory 文件通过
`memory=[...]` 传入，启动时加载，并通过配置的 backend 访问。长期 memory
应通过 LangGraph Store 跨 thread 持久化，常见方式是把 `/memories/` 路由到
`StoreBackend`。

`CompositeBackend` 按虚拟路径前缀路由。没有命中任何 route 的路径使用默认
backend。官方文档建议，在路由真实存储时默认 backend 仍使用
`StateBackend`，因为 Deep Agents 内部文件会写入默认 backend。

## 决策

### Backend 形态

backend 应调整为：

```python
CompositeBackend(
    default=StateBackend(),
    routes={
        "/skills/": FilesystemBackend(
            root_dir=AGENT_SERVER_ROOT / "skills",
            virtual_mode=True,
        ),
        "/memories/": StoreBackend(
            namespace=lambda _runtime: (
                "opendesign",
                "personal",
                "memories",
            ),
        ),
    },
)
```

这样 `/skills/` 仍是版本化本地应用上下文，`/memories/` 则是
Store-backed 长期记忆。

### Skills 位置

项目内置 skills 保持在：

```text
D:\AI\Opendesign\apps\agent-server\skills
```

虚拟挂载路径保持：

```text
/skills/
```

这是当前 OpenDesign 最合适的位置：这些 skills 是 Agent Server 应用能力的一部分，
需要随 repo 版本管理、review 和测试，并由 Agent Server graph 消费。
`params/skills` 包仍只保存参数适配代码，不应放置 `SKILL.md` 内容。

现有 `/skills/**` write-deny permission 保持不变。项目内置 skills 对 Agent
filesystem tools 只读。

### Memory 位置与 Store Scope

启用官方 memory 参数：

```python
memory=["/memories/AGENTS.md"]
```

将 `/memories/` 路由到 `StoreBackend`，并使用明确的原型期 namespace：

```python
("opendesign", "personal", "memories")
```

这个 namespace 匹配当前原型假设：本地个人使用、单用户、无生产 auth、无 tenant
isolation。它不从 Desktop Host 私有状态派生。

### Store 参数

主 Agent Server graph 不从 `apps/agent-server/app/agent/params` 传入自定义
`store` 参数。

LangGraph Agent Server 在 server 执行环境中提供 store 基础设施。直接实例化或测试
Store-backed 行为的单元测试可以本地使用 `InMemoryStore` 或测试替身，但生产 graph
assembly 不应在 `params/store` 中发展出项目自研 store 框架。

`params/store` 在 coverage 中继续保持 `runtime_owned`，直到后续单独设计官方 store
provisioning。

### 初始 Memory 文件

Agent 可见的第一个 memory 文件路径为：

```text
/memories/AGENTS.md
```

当前阶段不初始化这个文件的内容。实现只启用
`memory=["/memories/AGENTS.md"]` 和 `/memories/` 到 `StoreBackend` 的路由；
如果 Store 中没有对应文件，Agent 启动时等价于没有长期 memory 内容。

Deep Agents `MemoryMiddleware` 对缺失 source file 会跳过。这个行为在当前个人原型阶段
可以接受，因为目标是先确定 memory 的虚拟路径和持久后端，而不是立即实现 memory
seed、自动总结或静默写入。

后续如果需要写入 memory，可以走两个官方入口：

- Agent 通过 Deep Agents 文件工具写 `/memories/AGENTS.md`，并受现有
  `interrupt_on` 审批约束；
- 管理员或应用代码通过 LangGraph SDK / Store API 写入。

当前不新增 bootstrap script，不把 `.langgraph_api` 作为人工编辑接口，也不在
`params/store` 中创建自研 app store 框架。

## 备选方案

### 继续省略 Memory

这可以保持当前行为并避免 store 相关问题，但不满足确定 `/memories/AGENTS.md`
为长期 memory 入口的决策。

### 将 Memory 路由到 FilesystemBackend

这便于本地检查，但会把长期 memory 绑定到本地磁盘布局，并把 durable user data 与
filesystem concern 混在一起。它不如 `StoreBackend` 符合官方长期 memory 指南。

### 将 Skills 移到 StoreBackend

这适合 user-scoped 或 tenant-managed skill libraries，但当前 skills 是内置应用上下文。
在用户自管理 skills 尚不存在时，把它们迁到 StoreBackend 会提前引入 seeding 和
authorization 复杂度。

### 将 Skills 移到 `.run`

`.run` 是 ignored 本地 runtime data，适合日志和临时产物，不适合作为版本化内置 Agent
能力来源。放到 `.run` 还会削弱测试和 code review，因为 skills 可能在 source control
之外静默漂移。

## 实现范围

实现应保持小范围，并留在官方参数目录内：

- 新增 `memory/factory.py`，返回 `["/memories/AGENTS.md"]`。
- 从 `memory/__init__.py` re-export `create_memory_param`。
- 为 `MEMORIES_MOUNT` 和 StoreBackend namespace 增加 backend 常量。
- 更新 `backend/factory.py`，把 `/memories/` 路由到 `StoreBackend`。
- 保持 `/skills/` 通过 `FilesystemBackend(..., virtual_mode=True)` 路由到
  `apps/agent-server/skills`。
- 更新 `assembly.py`，传入 `memory=create_memory_param()`。
- 更新 `coverage.py`，让 `memory` 变为 active，同时让 `store` 继续保持
  `runtime_owned`。
- 保持 `/skills/**` write-deny permission。
- 不 deny `/memories/**` 写入；memory 按设计应可写。
- 增加聚焦测试：
  - `memory` 参数值。
  - backend default 为 `StateBackend`。
  - `/skills/` 路由到 `FilesystemBackend`。
  - `/memories/` 路由到 `StoreBackend`。
  - memory namespace 值。
  - assembly 仍不传入 `store`。

## 文档影响

实现落地后需要更新当前架构文档：

- `docs/architecture/windows-desktop-agent-core-loop.md`
- 其他列出 active `create_deep_agent(...)` 参数的 params 或测试文档

文档必须说明：

- 实现后已完成：Agent Server mainline 启用 Store-backed
  `/memories/AGENTS.md` memory 入口。
- 仍未完成：初始 memory 内容 seed、自动长期记忆总结和写入策略、生产
  auth/authorization、多用户 memory isolation、用户自管理 skills、生产 custom store
  provisioning。

## 验证计划

先运行聚焦 Agent Server 测试：

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest -q tests\agent\test_params.py tests\agent\test_params_package_boundaries.py
```

再运行完整 Agent Server 测试：

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest -q
```

如果只修改文档，记录无需运行 runtime verification。如果实现修改 runtime assembly，则在
最终总结和同步更新的文档中记录实际执行的命令和结果。

## 待确认问题

- 当前使用固定原型 namespace：
  `("opendesign", "personal", "memories")`。
- 项目内置 skills 保持在 `apps/agent-server/skills`。
- 立即启用 writable memory 入口：`/memories/AGENTS.md`，但不初始化内容。

上述内容确认后，下一步是先写 implementation plan，再开始代码修改。
