# Implementation Plan: Deep Agents 生产化后端与前端联通

**Branch**: `003-deep-agent-production` | **Date**: 2026-03-28 | **Spec**: [003-deep-agent-production/spec.md](spec.md)
**Input**: Feature specification from `/specs/003-deep-agent-production/spec.md`

## Summary

本计划在现有 Python + FastAPI + LangGraph 运行时之上，实施 Deep Agents 风格的生产化改造：
1) 引入 Coordinator-Worker 分层以实现任务规划与步骤执行分离；
2) 建立多租户 API Key 鉴权与任务隔离；
3) 固化 WebSocket-only 实时协议；
4) 采用失败步骤恢复重试与单任务单重试并发控制；
5) 以真实模型（OpenAI/Anthropic/Gemini）完成可观测、可压测、可验收的 Web 试运行版本。

## Technical Context

**Language/Version**:
- Python 3.11+（后端）
- TypeScript 5.x + React 18/19（前端）
- Rust 1.75+（Tauri 宿主）

**Primary Dependencies**:
- FastAPI, Uvicorn
- LangChain, LangGraph
- provider SDK: OpenAI, Anthropic, Google Gemini
- aiosqlite（状态持久化）
- WebSocket（实时事件）

**Storage**:
- 本地 sqlite：任务、步骤、恢复状态、审计记录（MVP）
- 内存态缓存：短时会话和事件序列窗口

**Testing**:
- pytest（unit/integration）
- WebSocket 协议集成测试
- k6/Locust 压测
- 真实模型 E2E 验收（非 mock）

**Target Platform**:
- 自托管私有机（Linux/Windows 均可，首期按现有项目运行环境）

**Project Type**:
- 桌面应用内嵌本地后端 + Web 前端交互的全栈应用

**Performance Goals**:
- 短任务 p95 <= 8s
- 复杂任务 p95 <= 20s
- 状态查询成功率 >= 99%，且 <= 1s
- 峰值 1000+ QPS 下任务状态不丢失

**Constraints**:
- 多租户 API Key（租户 + 调用方）隔离
- 同任务重试单飞，冲突返回 409
- 实时通道仅 WebSocket
- 真实模型调用，不使用 mock 收口

**Scale/Scope**:
- 首批供应商：OpenAI、Anthropic、Google Gemini
- 目标先完成生产试运行版（连续 3 天无阻断级故障）

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

### Pre-Design Gate（Phase 0 前）

- [x] **I. 中文环境与文档优先**: 本计划与输出文档全部使用中文。
- [x] **II. AI 驱动的规范先行开发**: `spec.md` 已澄清并无关键歧义。
- [x] **III. 确定性架构与模块化**: API/运行时/状态/鉴权/观测边界明确。
- [x] **IV. 严格的测试驱动**: 已定义 unit/integration/E2E/压测矩阵。
- [x] **V. 上下文经济学**: 采用模块化拆分，避免超级文件。
- [x] **VI. 声明式优于命令式**: 前端继续声明式 React，后端流程声明式 Graph。
- [x] **VII. 任务闭环与版本同步**: 计划纳入 changelog + 提交同步要求。
- [x] **VIII. 官方检索优先**: 已通过 docs-langchain MCP 完成 Deep Agents/LangGraph 调研。
- [x] **IX. Mock 开发可用，真实端到端收口**: 本功能明确要求真实模型 E2E 收口。
- [x] **X. 架构文档与代码强一致**: 完成后必须同步 docs/architecture 相关文档。

### Post-Design Gate（Phase 1 后复核）

- [x] 架构契约已落地到 [003-deep-agent-production/contracts/deep-agent-interface.md](contracts/deep-agent-interface.md)
- [x] 数据模型已落地到 [003-deep-agent-production/data-model.md](data-model.md)
- [x] 研究决策已落地到 [003-deep-agent-production/research.md](research.md)
- [x] 真实链路启动步骤已落地到 [003-deep-agent-production/quickstart.md](quickstart.md)
- [x] 未发现违宪项，无需复杂度豁免

## Project Structure

### Documentation (this feature)

```text
specs/003-deep-agent-production/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── deep-agent-interface.md
└── tasks.md   # Phase 2 由 /speckit.tasks 生成
```

### Source Code (repository root)

```text
backend/
├── app/
│   ├── api/
│   │   ├── chat.py
│   │   ├── websocket.py
│   │   └── agent.py                # 新增：execute/status/retry
│   ├── runtime/
│   │   ├── orchestrator.py
│   │   ├── model_router.py
│   │   ├── planner.py              # 新增：Coordinator 计划层
│   │   ├── executor.py             # 新增：Worker 执行层
│   │   ├── retry_policy.py         # 新增：恢复重试策略
│   │   └── model_adapters/         # 新增：openai/anthropic/gemini
│   ├── state/
│   │   ├── store.py
│   │   ├── checkpointer.py
│   │   └── task_repository.py      # 新增：任务/步骤持久化访问层
│   ├── telemetry/
│   │   ├── tracing.py
│   │   ├── metrics.py              # 新增：成功率、延迟、重试、冲突
│   │   └── alerts.py               # 新增：阈值告警规则
│   └── security/
│       ├── api_key_auth.py         # 新增：多租户鉴权
│       └── scope_guard.py          # 新增：权限范围校验
└── tests/
    ├── contract/
    ├── integration/
    ├── performance/
    └── unit/

src/
├── features/
│   └── agent/
│       ├── api.ts                  # execute/status/retry
│       ├── ws.ts                   # WebSocket 协议与 resume
│       └── AgentRuntimePanel.tsx   # 任务与步骤可视化
└── hooks/
    └── useAgentRuntime.ts
```

**Structure Decision**: 采用现有单仓全栈结构，后端按“API/运行时/状态/鉴权/观测”分层增量扩展；前端新增 agent feature 子域，避免侵入现有聊天主链路。

## Implementation Phases (M1/M2/M3)

### M1：核心执行链路可用（后端优先）

**目标**: 打通 execute/status/retry 与 WebSocket progress/result/error 主链路。

**主要实施点**:
1. 新增 `agent.py` API 路由与请求校验。
2. 抽离 Planner/Executor，接入现有 orchestrator。
3. 实现任务与步骤持久化模型（sqlite MVP）。
4. 接入 OpenAI 首个 provider adapter，验证真实调用。

**完成定义**:
1. 能创建任务并得到实时步骤事件。
2. 能查询状态并看到 current_step。
3. 失败后可从失败步骤恢复。

**可验证证据**:
1. 集成测试报告（execute/status/retry）。
2. 单次任务 WebSocket 事件回放日志。

### M2：多模型 + 多租户 + 可观测

**目标**: 扩展 Anthropic/Gemini，完成租户隔离与指标追踪。

**主要实施点**:
1. 完成三家 provider adapter 与统一错误码。
2. 实现多租户 API Key 鉴权与 scope 校验。
3. 增加 trace/metrics/alerts，覆盖关键 SLI/SLO。
4. 完成 retry 单飞冲突控制（409）。

**完成定义**:
1. 跨租户不可见，鉴权与审计可追溯。
2. 三家模型均可跑通真实链路。
3. 指标面板可观察成功率、延迟、冲突率。

**可验证证据**:
1. 租户隔离测试与越权测试报告。
2. 三供应商真实调用截图/日志。
3. 监控指标快照。

### M3：性能与生产试运行

**目标**: 满足 1000+ QPS 与 3 天稳定运行。

**主要实施点**:
1. 网关限流、应用背压、连接池调优。
2. 压测脚本与故障注入场景完善。
3. 回滚预案演练（模型切换/降级/重试策略）。

**完成定义**:
1. 达成全部验收指标（SLA/成功率/稳定性）。
2. 连续 3 天真实模型试运行无阻断故障。

**可验证证据**:
1. k6/Locust 报告（含 p95/p99 与错误率）。
2. 试运行日报与故障演练记录。

## 风险与回滚预案

1. 模型供应商波动
- 风险: 单供应商超时/限流导致任务失败增多。
- 缓解: provider fallback 策略 + 指数退避重试 + 熔断。
- 回滚: 将默认 provider 切回稳定版本并降低并发。

2. 流量突增
- 风险: 事件堆积导致状态延迟与连接超时。
- 缓解: 网关限流、队列背压、按租户配额。
- 回滚: 提升拒绝比例（429）并保护核心读接口。

3. 依赖失效（数据库/网络）
- 风险: 任务状态写入失败造成可见性不一致。
- 缓解: 写前日志 + 重试 + 关键路径幂等键。
- 回滚: 暂停新任务接入，仅保留状态查询与恢复。

4. 数据一致性
- 风险: 并发重试导致步骤覆盖或重复执行。
- 缓解: 单任务单飞锁 + optimistic version 检查。
- 回滚: 冻结重试入口并转人工恢复。

## Acceptance Mapping

1. SLA: 短任务 p95<=8s，复杂任务 p95<=20s。
2. 状态查询: 成功率>=99%，响应<=1s。
3. 重试恢复: 成功率>=70%。
4. 压测: 1000+ QPS 无任务状态丢失。
5. 稳定性: 真实模型链路连续 3 天无阻断级故障。

## Complexity Tracking

无宪法违例，不需要豁免。
