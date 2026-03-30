# Implementation Plan: 桌面智能体产品化重构

**Branch**: `005-desktop-agent-product` | **Date**: 2026-03-30 | **Spec**: [005-desktop-agent-product/spec.md](spec.md)
**Input**: Feature specification from `/specs/005-desktop-agent-product/spec.md`

## Summary

本计划以“小步可回滚迭代”为原则，将现有“工程控制台 + 联调台”改造为清晰的产品形态：

1. 先完成 MVP 最小闭环：用户对话 -> 自动工具调用 -> 带来源结果返回。
2. 再分离管理端页面与权限，默认隐藏普通用户不可用的配置能力。
3. 最后收口 Tauri 桌面壳与发行流程，不在主链路未稳定前提前耦合桌面打包复杂度。

官方实践对齐（LangChain/LangGraph/MCP）：

- LangGraph Streaming: 采用流式事件输出步骤进度、工具调用和结果。
- LangGraph Persistence/Checkpoint: 会话状态按线程持久化，支持中断恢复。
- LangChain + MCP: 工具以统一网关接入本地工具与远程工具，避免上层业务耦合具体协议细节。

## Scope Lock（T001）

本节在 2026-03-30 固定，后续实现与验收以此为准。

- MVP（必须交付）:
    - 用户对话 -> 自动工具调用 -> 带来源答案返回。
    - 统一事件协议与最小可恢复状态持久化。
    - 管理端基础治理能力（模型配置、提示词版本、审计入口）。
- Phase 1-4 边界:
    - Phase 1: MVP 最小闭环与核心合同稳定。
    - Phase 2: 多轮上下文、编辑重算、失败重试、断线恢复。
    - Phase 3: 管理端治理闭环与权限隔离强化。
    - Phase 4: Tauri 桌面壳与发布流程收口，不提前侵入主链路。
- 明确不在 MVP 范围:
    - 企业级多租户治理深水区能力。
    - 多业务工具大规模扩展与复杂灰度发布体系。

## Technical Context

**Language/Version**: Python 3.11+（后端）, TypeScript 5.x + React 18/19（前端）, Rust 1.75+（Tauri 壳层后置）

**Primary Dependencies**: FastAPI, Uvicorn, LangChain, LangGraph, assistant-ui, WebSocket, MCP 网关适配层

**Storage**: SQLite（会话/任务/步骤/工具调用/审计）, LangGraph checkpointer（线程状态与恢复点）

**Testing**: pytest（unit/integration/contract）, Vitest（前端）, 真实工具链路 E2E

**Target Platform**: Web 主流程优先（浏览器）, Tauri 桌面壳后置收口

**Project Type**: 单仓全栈桌面优先应用（Web + Backend + Tauri）

**Performance Goals**: 95% 会话 3 秒内返回首事件, 普通任务中位完成时间 <= 20 秒, 断线恢复 <= 30 秒

**Constraints**: 普通用户端不暴露实验配置, 管理入口必须独立且服务端强校验, 采用可回滚小步迭代

**Scale/Scope**: MVP 包含 1 个 Web 调研工具 + 1 个业务工具, 角色为普通用户与管理员, 不覆盖企业级多租户治理

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

### Pre-Design Gate（Phase 0 前）

- [x] **I. 中文环境与文档优先**: 本计划与产物均使用中文。
- [x] **II. AI 驱动的规范先行开发**: [spec.md](spec.md) 已完成且验收条款可测试。
- [x] **III. 确定性架构与模块化**: 已定义前端/网关/运行时/工具/存储分层边界。
- [x] **IV. 严格的测试驱动**: 已定义 unit/integration/contract/E2E 测试矩阵。
- [x] **V. 上下文经济学**: 采用增量改造与模块拆分，避免超级文件。
- [x] **VI. 声明式优于命令式**: 前端保持声明式组件，运行时以状态机与事件驱动为主。
- [x] **VII. 任务闭环与版本同步**: 已纳入 CHANGELOG、docs 更新和提交要求。
- [x] **VIII. 官方检索优先**: 已完成 LangChain/LangGraph/MCP 官方检索并形成研究结论。
- [x] **IX. Mock 开发可用，真实端到端收口**: 明确 Mock 阶段与真实 E2E 收口门槛。
- [x] **X. 架构文档与代码强一致**: 完成后同步 docs/architecture 对应文档。
- [x] **XI. 编码前官方示例先行**: 已记录检索关键词与结论摘要，可作为实现前证据。
- [x] **XII. 文档治理闭环执行**: 明确任务完成后 docs 治理与提交闭环。

### Post-Design Gate（Phase 1 后复核）

- [x] 研究决策已落地到 [005-desktop-agent-product/research.md](research.md)
- [x] 数据模型已落地到 [005-desktop-agent-product/data-model.md](data-model.md)
- [x] 接口与事件契约已落地到 [005-desktop-agent-product/contracts/runtime-contract.md](contracts/runtime-contract.md)
- [x] 启动与验收步骤已落地到 [005-desktop-agent-product/quickstart.md](quickstart.md)
- [x] 未发现违宪项，无需复杂度豁免

## 技术架构总览

分层图（前端、网关、运行时、工具层、存储层）：

```text
┌────────────────────────────────────────────────────────────┐
│ 前端层 (React + assistant-ui)                             │
│ - 用户端会话 UI / 工具可视化 / 管理端治理 UI              │
└───────────────▲────────────────────────────────────────────┘
                │ HTTP + WebSocket
┌───────────────┴────────────────────────────────────────────┐
│ 网关层 (FastAPI API Gateway)                              │
│ - 鉴权/鉴权上下文注入/限流/幂等/请求路由                  │
└───────────────▲────────────────────────────────────────────┘
                │ 调度调用
┌───────────────┴────────────────────────────────────────────┐
│ 运行时层 (LangGraph Runtime + LangChain Integration)      │
│ - 线程状态、任务编排、步骤执行、流式事件生产              │
└───────────────▲────────────────────────────────────────────┘
                │ 工具调用协议
┌───────────────┴────────────────────────────────────────────┐
│ 工具层 (MCP Gateway)                                      │
│ - 本地工具适配 / 远程工具适配 / 统一错误码                │
└───────────────▲────────────────────────────────────────────┘
                │ 读写
┌───────────────┴────────────────────────────────────────────┐
│ 存储层 (SQLite + Checkpointer + 审计日志)                 │
│ - 会话/任务/步骤/工具调用/审计持久化                      │
└────────────────────────────────────────────────────────────┘
```

## 模块设计与职责边界

1. 前端用户端模块
- 负责会话输入、多轮消息、工具调用可视化、失败重试与来源展示。
- 不负责模型配置、提示词版本管理与审计策略编辑。

2. 前端管理端模块
- 负责模型配置、提示词版本发布/回滚、审计查询。
- 不承载普通用户会话执行主链路。

3. API 网关模块
- 负责统一鉴权、角色权限、输入校验、限流和协议转换。
- 不承载任务编排细节。

4. Agent Runtime 模块
- 负责线程/任务/步骤状态机与流式事件产出。
- 使用 LangGraph 持久化与恢复能力，不直接处理 UI 权限。

5. MCP 工具网关模块
- 负责本地与远程工具统一调用接口、超时与错误映射。
- 不包含业务决策逻辑。

6. 存储与审计模块
- 负责状态持久化、审计留痕、追踪标识关联查询。
- 不参与业务编排计算。

## 目录与文件级改造方案（新增/修改/删除）

### Documentation (this feature)

```text
specs/005-desktop-agent-product/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── runtime-contract.md
└── tasks.md  # Phase 2 由 /speckit.tasks 生成
```

### Source Code (repository root)

```text
backend/
├── app/
│   ├── api/
│   │   ├── chat.py                   # 修改：用户会话与流式事件入口标准化
│   │   ├── admin.py                  # 新增：管理端模型/提示词/审计 API
│   │   ├── session.py                # 新增：线程、恢复、重试控制 API
│   │   └── websocket.py              # 修改：统一事件协议与断线恢复
│   ├── runtime/
│   │   ├── orchestrator.py           # 修改：流程拆分与状态机收敛
│   │   ├── graph_runtime.py          # 新增：LangGraph 运行时封装
│   │   ├── event_stream.py           # 新增：事件生产与序列保证
│   │   └── retry_policy.py           # 新增：失败分类与重试策略
│   ├── tools/
│   │   ├── gateway.py                # 修改：统一 MCP 本地/远程接入
│   │   ├── mcp_local_adapter.py      # 新增：本地工具适配
│   │   └── mcp_remote_adapter.py     # 新增：远程工具适配
│   ├── state/
│   │   ├── run_state_store.py        # 修改：线程/任务/步骤持久化
│   │   └── checkpointer.py           # 修改：恢复点管理
│   ├── security/
│   │   └── role_guard.py             # 新增：用户/管理员角色校验
│   └── telemetry/
│       ├── metrics.py                # 修改：新增事件/恢复/重试指标
│       └── audit.py                  # 新增：审计写入与查询
└── tests/
    ├── contract/
    ├── integration/
    ├── e2e/
    └── performance/

src/
├── features/
│   ├── chat/
│   │   ├── components/
│   │   ├── hooks/
│   │   └── services/
│   └── admin/
│       ├── pages/
│       ├── components/
│       └── services/
├── components/
│   └── assistant-ui/
└── store/
    ├── conversationStore.ts
    └── adminStore.ts

src-tauri/
├── src/
│   └── commands/
└── tauri.conf.json
```

改造策略（强约束）：

- MVP 期只新增和修改，不做大规模删除。
- 删除动作仅在 Phase 4 收口时执行，并要求已有替代路径通过回归。
- 所有改造按模块逐步上线，每步都可配置回退。

## API 与事件契约（HTTP + WebSocket + 工具事件）

契约细节见 [005-desktop-agent-product/contracts/runtime-contract.md](contracts/runtime-contract.md)。

MVP 核心契约：

1. HTTP
- `POST /api/v1/chat/sessions` 创建会话
- `POST /api/v1/chat/sessions/{thread_id}/runs` 发起任务运行
- `POST /api/v1/chat/sessions/{thread_id}/runs/{run_id}/retry` 失败重试
- `GET /api/v1/chat/sessions/{thread_id}/runs/{run_id}` 查询运行状态
- `GET /api/v1/admin/model-configs` 管理端查询模型配置
- `POST /api/v1/admin/prompt-versions/{prompt_id}/rollback` 管理端回滚

2. WebSocket
- `/ws/v1/chat/threads/{thread_id}` 用于事件流订阅和恢复
- 支持客户端携带 `last_event_seq` 做断线续传

3. 工具事件
- `tool_call.started`
- `tool_call.completed`
- `tool_call.failed`

## 状态模型与会话模型（线程、任务、步骤、工具调用）

状态定义：

- 线程（Thread）: `active | paused | archived`
- 任务（Run）: `queued | running | waiting_tool | composing | completed | failed_retryable | failed_terminal`
- 步骤（Step）: `pending | running | succeeded | failed`
- 工具调用（ToolCall）: `initiated | in_progress | success | timeout | error`

关键约束：

- 每个 run 归属一个 thread。
- 每个 step 归属一个 run 且序号单调递增。
- 每个 tool_call 必须关联触发 step 和统一 trace_id。
- run 在 `failed_retryable` 状态才允许触发 retry。

## 权限模型（普通用户 vs 管理员）

普通用户能力：

- 会话创建、消息编辑、运行重试、查看工具可视化与来源。
- 不可访问模型配置、提示词管理、审计查询接口。

管理员能力：

- 模型配置 CRUD、提示词版本发布/回滚、审计检索。
- 可查看系统健康指标与运行错误分类。

权限控制策略：

- 前端路由守卫 + 后端 RBAC 双重校验。
- 后端权限校验为强制门禁，前端隐藏仅作体验层。

## 数据持久化与恢复策略

1. 会话与运行持久化
- SQLite 保存 thread/run/step/tool_call 基本数据。

2. 恢复点
- LangGraph checkpointer 按 thread_id 保存执行状态。

3. 断线恢复
- 通过事件序号 `last_event_seq` 补发缺失事件。

4. 幂等
- 创建 run、retry 请求携带幂等键，防止重复执行。

## 失败处理与重试策略

错误分类：

- `RETRYABLE_TIMEOUT`：可重试超时
- `RETRYABLE_DEPENDENCY`：外部工具临时不可用
- `NON_RETRYABLE_PERMISSION`：权限拒绝
- `NON_RETRYABLE_VALIDATION`：输入校验失败

重试策略：

- MVP: 手动重试优先，从失败步骤恢复，不从头重跑。
- 同一 run 同一时间只允许一个重试操作（并发冲突返回 409）。
- 超过重试上限进入 `failed_terminal`，提示用户改写输入或联系管理员。

## 观测性方案（日志、指标、审计）

日志：

- 结构化日志字段：trace_id, thread_id, run_id, step_id, tool_call_id, role。

指标：

- 延迟：首事件延迟、总完成耗时
- 稳定性：失败率、超时率、重试成功率
- 恢复性：断线恢复成功率、恢复耗时

审计：

- 管理端操作审计（配置变更、发布、回滚）
- 高风险操作需保留 before/after 摘要

## 测试策略（单元、集成、端到端、关键回归用例）

1. 单元测试
- 运行时状态转换、错误分类、权限守卫、幂等键处理。

2. 集成测试
- HTTP + WebSocket 协议一致性。
- MCP 本地/远程工具网关调用路径。

3. 端到端测试
- 真实工具链路：用户对话 -> 自动工具调用 -> 带来源返回。
- 断线重连恢复与失败重试。

4. 关键回归用例
- 普通用户端不出现管理入口。
- 提示词回滚后新会话立即生效。
- 工具失败后重试不会重复写入最终答案。

## 分阶段里程碑（Phase 1-4）与每阶段验收标准

### Phase 1：MVP 最小闭环（优先）

范围（MVP）：

- 用户端对话、自动工具调用、带来源结果返回。
- 流式事件基础链路（任务开始/步骤进度/工具调用/工具结果/最终答案/错误事件）。
- 1 个 Web 调研工具 + 1 个业务工具。

验收标准：

- 端到端任务成功率 >= 85%。
- 首个流式事件 p95 <= 3 秒。
- 关键来源可追溯率 100%。

Definition of Done：

- 合同测试、集成测试和最小真实 E2E 全通过。
- 支持一键回退到旧会话执行入口（配置开关）。

### Phase 2：会话增强与用户稳定性

范围（MVP 内）：

- 消息编辑重算、会话历史、失败重试、断线重连。
- run/step/tool_call 状态持久化与恢复。

验收标准：

- 30 秒内恢复成功率 >= 99%。
- 重试成功率（可恢复错误）>= 70%。

Definition of Done：

- 恢复与重试场景 E2E 测试通过。
- 发布可通过特性开关快速禁用新重试策略并回滚。

### Phase 3：管理端分离与治理闭环

范围（MVP 内核心 + 治理能力）：

- 管理端独立页面与路由。
- 模型配置、提示词版本发布/回滚、审计查询。
- 普通用户端彻底隐藏治理入口。

验收标准：

- 管理变更审计完整率 100%。
- 普通用户端管理入口暴露事件 0。

Definition of Done：

- 权限回归用例全部通过。
- 回滚链路（提示词版本）可在 2 分钟内完成。

### Phase 4：Tauri 壳层收口与发行

范围（延后能力）：

- Tauri 打包、桌面发布流程、安装升级与崩溃日志收集。
- 清理被替代的工程联调入口（审慎删除）。

验收标准：

- 发行包安装成功率 >= 99%。
- 桌面端升级流程可回滚到上一稳定版本。

Definition of Done：

- Web 主流程全部回归通过后再启用壳层集成。
- 删除旧入口前完成灰度验证与回退预案演练。

## MVP 与延后能力清单

MVP（Phase 1-3）：

- 用户对话闭环、自动工具调用、来源返回
- 流式事件、失败重试、会话恢复
- 管理端模型配置/提示词版本/审计

延后（Phase 4 及以后）：

- Tauri 发行自动化流水线增强
- 旧工程控制台彻底清理
- 更复杂的多租户与企业治理能力

## 风险清单与回滚方案

1. 工具依赖波动
- 风险：远程工具超时导致链路失败率上升。
- 缓解：工具级超时、降级与替代路径。
- 回滚：关闭新工具路由，切回稳定工具集合。

2. 状态一致性风险
- 风险：断线重连时事件乱序或重复。
- 缓解：事件序号 + 幂等消费。
- 回滚：切换为“仅最终态拉取”降级模式。

3. 权限误配风险
- 风险：普通用户可见管理入口。
- 缓解：前端守卫 + 后端 RBAC 双层校验。
- 回滚：立即关闭管理端前端入口并保留后台 API 管控。

4. 大改造耦合风险
- 风险：一次性重构导致不可控故障。
- 缓解：按 Phase 拆分，逐阶段发布。
- 回滚：每阶段配置开关可独立回退。

## 对新手工程师的执行顺序建议（按天拆解）

Day 1-2：

- 熟悉现有会话链路和事件模型。
- 跑通最小 HTTP + WebSocket 本地联调。

Day 3-4：

- 实现 Phase 1 MVP 闭环（先 Mock 后真实工具）。
- 完成最小 contract/integration 测试。

Day 5-6：

- 增加消息编辑重算、重试、断线重连。
- 完成恢复相关 E2E 用例。

Day 7-8：

- 拆分管理端页面和权限。
- 接入模型配置、提示词版本、审计查询。

Day 9：

- 回归测试 + 性能冒烟。
- 更新架构文档和 CHANGELOG。

Day 10：

- 进行发布预演与回滚演练。
- 准备进入 tasks 分解与实现阶段。

## Project Structure

**Structure Decision**: 采用现有单仓全栈结构进行增量改造，后端与前端按领域分层演进，Tauri 壳层后置收口，避免主流程早期耦合。

## Complexity Tracking

无宪法违例，不需要豁免。
