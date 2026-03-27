# OpenDesign - 开发计划（新架构单轨版）

> 目标：后端全面采用 LangChain + LangGraph 的平台化架构，支持多任务、多模型、多 MCP 服务接入，不再保留旧逻辑兼容层。

## 当前基线（2026-03-27）

- 后端已切换到新架构目录：app/runtime、app/graphs、app/tools、app/state、app/telemetry。
- 旧目录 app/engine、app/mcp、app/services 已删除，不再作为开发入口。
- WebSocket 已改为统一事件流编排出口，后续功能扩展统一走 Orchestrator。

## 架构原则

1. 单轨原则：不保留旧实现、旧接口、旧分支。
2. 编排与工具解耦：Graph 仅做流程编排，工具执行由 Tool Gateway 统一管理。
3. 运行时配置优先：模型、图模板、MCP 服务通过运行时配置注入。
4. 可恢复执行：thread + checkpointer 作为执行状态基线。
5. 统一可观测：结构化事件 + tracing 为唯一排障入口。

## 目标里程碑（从当前基线出发）

### M1：平台化骨架收口（进行中）

- 统一 graph registry 与模板规范（design、qa 之外的模板接口固定化）。
- 固化 Tool Gateway 的错误分级、重试、超时与降级语义。
- 完成事件协议文档并与前端消息协议对齐。

交付物：
- 图模板开发规范
- 统一事件协议文档
- 工具调用错误码规范

### M2：多 MCP Provider 接入

- 引入多 server 配置策略（stdio/http 混合）。
- 接入至少第二个结构计算 Provider（真实或模拟）。
- 增加基于 interceptor 的认证头注入与上下文透传。

交付物：
- MCP 服务注册配置模板
- provider 接入示例与验收用例

### M3：动态模型路由

- 按任务类型、成本策略、复杂度切换模型。
- 增加 per-request 模型覆盖策略。
- 增加模型失败 fallback 策略。

交付物：
- Model Router 路由策略文档
- 模型切换回归测试

### M4：持久化与中断恢复增强

- 从内存 checkpointer 升级到持久化 checkpointer（SQLite/Postgres）。
- 支持中断后恢复、失败后重放、关键状态回放。
- 引入状态快照查询与执行轨迹定位。

交付物：
- 持久化部署指南
- 中断恢复集成测试

### M5：可观测与生产治理

- 接入 LangSmith tracing 与 metadata/tag 规范。
- 增加敏感数据脱敏策略。
- 建立错误预算与运行质量看板指标。

交付物：
- tracing 启用手册
- 脱敏规则配置
- 运行质量指标清单

## 验收标准

必须全部满足：

1. 新增 MCP 服务无需修改主流程编排代码。
2. 模型切换无需修改图节点代码。
3. WebSocket 仅输出统一事件协议，不含业务特判格式。
4. 不存在旧目录代码回流（app/engine、app/mcp、app/services）。
5. 后端测试持续通过。

## 开发约束

- 禁止新增任何兼容旧架构的桥接层。
- 禁止恢复已删除旧模块。
- 新功能必须落在新目录体系。
- 所有变更必须同步更新 CHANGELOG 与架构文档。

## 关联文档

- docs/architecture/overview.md
- docs/architecture/backend-architecture-design.md
- docs/CHANGELOG.md
