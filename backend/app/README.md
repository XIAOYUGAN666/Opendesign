# Backend Application Layout

OpenDesign 后端采用简化模块化单体。新增功能先判断它属于哪一种责任，再决定目录，不按技术名词随意新建顶层包。

## 功能放置决策

1. 用户能直接理解、配置或购买的产品功能放在 `modules/<feature>/`。
2. Deep Agents 编排、middleware、subagents、工具装配和 graph 运行逻辑放在 `agent/`。
3. 外部 API、SDK、协议、MCP Server 或桌面程序适配放在 `integrations/`。
4. 配置、数据库连接、对象存储、日志、鉴权基础设施和事件总线放在 `platform/`。
5. HTTP 应用创建、路由挂载、异常转换和健康检查放在 `api/`；这里不实现业务。

## 依赖方向

```text
api -> agent / modules
agent -> modules / integrations / platform
modules -> integrations / platform
integrations -> platform
platform -> Python / third-party infrastructure libraries
```

模块之间不能读取对方的 `repository.py`。跨模块协作只能调用公开 `service.py`，或发布领域事件。

## 模块内部结构

新模块从最少文件开始，按需要增加：

- `api.py`：HTTP router 和请求/响应转换。
- `service.py`：用例编排、权限校验和事务边界。
- `models.py`：本模块的数据模型和 DTO。
- `repository.py`：本模块的数据持久化。
- `tools.py`：提供给智能体的 LangChain tools。

禁止创建全局 `services/`、`models/` 或 `repositories/` 顶层目录。

## Agent Server 边界

Agent Server 拥有 assistants、threads、runs、checkpoints、crons、streaming、interrupts，以及 Deep Agents 的运行态。OpenDesign 数据库只保存 `assistant_id`、`thread_id`、`run_id`、`cron_id` 等产品映射和业务元数据。

不要预建自研 `threads`、`runs`、`crons`、`agent_teams` 或 `task_runtime` 包。长期工作管理确有产品需求时，在 `modules/workflows` 中设计，并与 Deep Agents todos 区分。

所有 Agent Server 资源 metadata 使用 `platform.context.RequestContext` 生成租户字段，并由资源授权规则过滤。
