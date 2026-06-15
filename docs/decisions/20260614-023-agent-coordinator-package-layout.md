# ADR-023: Agent Coordinator Package Layout

Owner: OpenDesign Team
Status: Superseded by ADR-024
Last Updated: 2026-06-15
Review Due: 2026-06-28
Scope: backend

## 背景

ADR-022 将 OpenDesign agent 主线切换到 Deep Agents clean core。实现完成后，源码仍保留
`app.agent.deep` 和 `app.agent.tools` 等旧语义路径，容易把当前主线误解为旁路能力，也让工具
catalog、MCP 加载、工具过滤、旧 harness 过滤和 coordinator middleware 混在一起。

## 决策

后端 agent 主线采用 `app.agent.coordinator` 包。

- `backend/app/agent/graph.py` 仍是 LangGraph Agent Server graph factory。
- `app.agent.coordinator` 负责 Deep Agents coordinator factory、runtime context、state schema、
  subagents、CompositeBackend、HITL、model middleware 和 run-scoped MCP middleware。
- `app.capabilities` 负责公共 LangChain tool catalog、MCP tool loading、web tools 和通用
  risk/read-only policy。
- `app.attachments`、`app.knowledge`、`app.mcp_runtime`、`app.integrations` 继续作为领域能力包存在。

不保留 `app.agent.deep` 或 `app.agent.tools` 兼容导出。

## 取代内容

以下模块不再是当前主线：

- `app.agent.deep`
- `app.agent.tools`
- `app.agent.context`
- `app.agent.prompting`
- `app.agent.runtime.memory`
- `app.agent.runtime.execution_context`
- 旧 tool hook/policy 执行体系

Deep Agents 官方 todo、filesystem、subagents、skills、summarization 和 HITL 是基础能力。

## 后果

收益：

- 主线包名表达产品角色，而不是底层框架细节。
- tools/capabilities 成为可复用公共层，不和 coordinator 编排耦合。
- 旧自研 prompt、compaction、memory 和 hook/policy 不再干扰主线。
- 后端测试可以围绕 coordinator、capabilities 和领域包组织。

代价：

- 这是内部破坏式改名，所有后端 import 和测试必须同步更新。
- 历史文档中的 `app.agent.deep` 只能作为历史路径出现，不能作为当前实现说明。

## 验证

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests -q
npm run agent:check
```

## 回滚

不建议恢复 `app.agent.deep` 作为主线包名。如果迁移出现问题，应回退本次包布局提交，修正 import 或测试缺口后重新迁移。
