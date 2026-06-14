# OpenDesign 文档治理规范

更新时间：2026-06-01

执行入口（给任务代理）：`docs/DOCS_UPDATE_PLAYBOOK.md`

## 目标

为 AI 驱动研发建立可持续、可检索、可审计的文档体系，降低以下风险：

- 功能已变更但文档未更新
- 决策过程不可追溯
- 提示词与评测资产分散
- 线上故障依赖个人经验

## 1. 必备文档清单（MVP）

每个功能域至少覆盖以下 8 类：

1. 项目导航：范围、术语、边界、入口
2. 运行与开发指南：环境、启动、调试、常见故障
3. 架构说明：组件关系、状态流、边界
4. 接口参考：API、配置、错误码、兼容策略
5. ADR 决策记录：决策、备选、权衡、后果
6. AI 专项：模型策略、提示词策略、工具调用策略、降级策略
7. 评测与质量：评测集、指标、回归门禁、失败样例
8. 运维 Runbook：告警、排障、回滚、值班路径

## 2. 文档生命周期

1. 草稿（Draft）：需求/方案阶段
2. 生效（Active）：与代码一致，可被执行
3. 待复核（Review Due）：接近复核日期
4. 归档（Archived）：不再适用但保留历史

状态建议写在文档头部。

## 3. 文档元数据（建议每篇都写）

```md
Owner: @team-or-person
Status: Active
Last Updated: YYYY-MM-DD
Review Due: YYYY-MM-DD
Scope: backend|frontend|tauri|cross-cutting
```

## 4. 变更触发规则（何时必须改文档）

满足任一条件即需文档变更：

- 新增或修改 API、配置项、错误码
- 调整核心流程、状态机或模型路由逻辑
- 新增/替换模型供应商、Prompt 策略、Tool 策略
- 调整部署、运维、回滚流程
- 影响用户可见行为

## 5. PR 合并门禁（最小）

- [ ] 本 PR 是否影响行为？若是，已更新文档
- [ ] 若涉及架构/技术取舍，已新增或更新 ADR
- [ ] 若涉及 AI 策略，已更新评测说明与回归结果
- [ ] 新增配置已记录默认值、风险、回滚方式

## 6. 目录约定（新增优先）

- `docs/tutorials/`
- `docs/runbooks/`
- `docs/reference/`
- `docs/architecture/`
- `docs/decisions/`
- `docs/templates/`

## 7. AI 专项治理要求

### 7.1 Prompt 版本化

- 每次重要提示词调整都要记录目的、预期收益、风险。
- 记录与评测结果绑定，避免只改 Prompt 不做回归。

### 7.2 评测最小集

至少覆盖：

- 正常样本（Happy path）
- 边界样本（长输入、缺字段、冲突指令）
- 失败样本（工具超时、外部依赖异常）

### 7.3 可观测性文档

记录关键指标定义与阈值：

- 成功率、平均延迟、超时率
- 工具调用失败率
- 重试次数与熔断条件

## 8. 维护节奏

- 每周：抽查新增 PR 的文档同步率
- 每两周：复核核心 runbook 与运行指南
- 每月：清理过期文档，更新文档地图

## 9. 推荐模板

- `docs/templates/adr-template.md`
- `docs/templates/runbook-template.md`
- `docs/templates/ai-eval-template.md`

## 10. 当前态事实源

更新文档前优先核对：

- `langgraph.json`
- `backend/app/agent/graph.py`
- `backend/app/agent/deep/__init__.py`
- `backend/app/agent/deep/context.py`
- `backend/app/agent/deep/state.py`
- `backend/app/agent/deep/subagents.py`
- `backend/app/agent/deep/mcp.py`
- `backend/app/agent/deep/hitl.py`
- `backend/app/agent/deep/backends.py`
- `backend/app/agent/tools/registry.py`
- `backend/app/mcp_runtime/`
- `backend/main.py` 与 `backend/app/api/routers/`
- `src/features/chat/ChatLayout.tsx`
- `src/features/chat/lib/deepAgentStream.ts`
- `src/features/admin/`

历史 ADR、旧 specs、`docs/superpowers/` 过程记录不能覆盖当前代码事实。
