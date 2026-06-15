# ADR-024: Backend Modular Monolith

Owner: OpenDesign Team
Status: Accepted
Last Updated: 2026-06-15
Review Due: 2026-07-15
Scope: backend

## 背景

后端此前按 capabilities、attachments、knowledge、MCP runtime、core 和 API router 等技术概念分散组织。新增产品能力时难以判断代码入口、归属和依赖方向，也容易把 Agent Server 运行资源在业务数据库中重复实现。

## 决策

采用简化模块化单体：

- `app.api` 只负责 HTTP 应用组装、健康检查和传输层转换。
- `app.agent` 负责 Deep Agents coordinator、graph、middleware、subagents 和工具装配。
- `app.modules` 按用户可理解的产品功能组织。
- `app.integrations` 负责外部 API、SDK、协议和 MCP Server 适配。
- `app.platform` 负责配置、数据库、存储、安全、可观测性和事件基础设施。

固定依赖方向为 `api -> agent/modules -> integrations/platform`，其中 `platform` 不依赖业务层。模块之间不能读取对方 repository，只能调用公开 service 或使用领域事件。

## Agent Server 边界

Agent Server 继续拥有 assistants、threads、runs、checkpoints、crons、streaming、interrupts 和 Deep Agents 运行态。OpenDesign 只保存产品映射与业务元数据。

租户字段由 `RequestContext` 统一生成并写入 Agent Server metadata，资源访问由官方 authorization handler 过滤。不会预建自研 threads、runs、crons、agent teams 或 task runtime 包。

## 后果

收益：新增功能有稳定归类规则；产品模块可以独立演进；Agent Server 与业务数据库边界明确；架构测试可以阻止反向依赖和旧包复活。

代价：本次迁移是内部破坏式改名，所有 import、测试和当前架构文档必须同步更新；历史 ADR 中的旧路径仅保留为历史信息。

## 验证

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests -q
npm run agent:check
```

`backend/tests/architecture/test_package_boundaries.py` 验证目录、依赖方向、跨模块 repository 访问和旧 package import。

## 官方依据

- [LangGraph overview](https://docs.langchain.com/oss/python/langgraph/overview)
- [Deep Agents backends](https://docs.langchain.com/oss/python/deepagents/backends)
- [Deep Agents production](https://docs.langchain.com/oss/python/deepagents/going-to-production)
- [Agent Server persistence](https://docs.langchain.com/langsmith/agent-server#persistence)
- [Agent Server authorization](https://docs.langchain.com/langsmith/auth#authorization)

## 回滚

若模块边界造成不可接受的耦合，应调整单个模块公开 service 或事件边界，而不是恢复全局 services/models/repositories 或复制 Agent Server 运行资源。
