# Tasks: Deep Agents 生产化后端与前端联通

**Input**: Design documents from `/specs/003-deep-agent-production/`
**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/deep-agent-interface.md, quickstart.md

**Tests**: 按项目宪法要求，本任务列表包含强制自动化测试，并在收口阶段包含真实依赖 E2E 与生产可落地判定。

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: 初始化本特性基础文件与目录，避免后续跨阶段冲突。

- [X] T001 创建后端适配层目录与占位文件 `backend/app/runtime/model_adapters/__init__.py`
- [X] T002 [P] 新增后端安全模块占位文件 `backend/app/security/__init__.py`
- [X] T003 [P] 新增后端安全模块文件 `backend/app/security/api_key_auth.py`
- [X] T004 [P] 新增后端安全模块文件 `backend/app/security/scope_guard.py`
- [X] T005 [P] 新增任务仓储模块文件 `backend/app/state/task_repository.py`
- [X] T006 [P] 新增遥测指标模块文件 `backend/app/telemetry/metrics.py`
- [X] T007 [P] 新增告警规则模块文件 `backend/app/telemetry/alerts.py`
- [X] T008 [P] 新增前端 Agent 功能目录与文件 `src/features/agent/api.ts`
- [X] T009 [P] 新增前端实时通道文件 `src/features/agent/ws.ts`
- [X] T010 [P] 新增前端展示组件文件 `src/features/agent/AgentRuntimePanel.tsx`
- [X] T011 [P] 新增前端运行时 Hook 文件 `src/hooks/useAgentRuntime.ts`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: 完成所有用户故事共享的底层能力（鉴权、状态、错误码、事件协议）。

**⚠️ CRITICAL**: 本阶段完成前不得开始 US1/US2/US3 开发。

- [X] T012 定义任务/步骤/凭据核心 Pydantic 模型于 `backend/app/models/agent.py`
- [X] T013 [P] 定义统一错误码与异常映射于 `backend/app/core/errors.py`
- [X] T014 [P] 实现多租户 API Key 鉴权中间件于 `backend/app/security/api_key_auth.py`
- [X] T015 [P] 实现 Scope 校验逻辑于 `backend/app/security/scope_guard.py`
- [X] T016 实现任务与步骤持久化仓储于 `backend/app/state/task_repository.py`
- [X] T017 [P] 扩展运行时状态存储（sqlite + 内存窗口）于 `backend/app/state/store.py`
- [X] T018 [P] 实现 WebSocket 事件序列化与 resume 补发工具于 `backend/app/api/connection_manager.py`
- [X] T019 [P] 接入全链路追踪字段（tenant_id/client_id/task_id/trace_id/run_id）于 `backend/app/telemetry/tracing.py`
- [X] T020 [P] 实现成功率、延迟、重试、冲突指标采集于 `backend/app/telemetry/metrics.py`
- [X] T021 [P] 实现告警阈值判定逻辑于 `backend/app/telemetry/alerts.py`

**Checkpoint**: Foundation 完成后，用户故事可并行推进。

---

## Phase 3: User Story 1 - Web 端发起任务并获得可追踪结果 (Priority: P1) 🎯 MVP

**Goal**: 用户可提交任务并实时收到 progress/result/error 事件，形成可演示最小闭环。

**Independent Test**: 使用真实 OpenAI 模型创建任务，WebSocket 收到完整事件流且最终完成。

### Tests for User Story 1 (MANDATORY)

- [X] T022 [P] [US1] 编写 execute 契约测试于 `backend/tests/contract/test_agent_execute_contract.py`
- [X] T023 [P] [US1] 编写 WebSocket 事件协议测试于 `backend/tests/contract/test_agent_ws_protocol_contract.py`
- [X] T024 [P] [US1] 编写端到端集成测试（execute + progress + result）于 `backend/tests/integration/test_agent_execute_stream.py`

### Implementation for User Story 1

- [X] T025 [US1] 实现 OpenAI Provider Adapter 于 `backend/app/runtime/model_adapters/openai_adapter.py`
- [X] T026 [P] [US1] 实现 Coordinator 计划层于 `backend/app/runtime/planner.py`
- [X] T027 [P] [US1] 实现 Worker 执行层于 `backend/app/runtime/executor.py`
- [X] T028 [US1] 扩展模型路由接入 OpenAI adapter 于 `backend/app/runtime/model_router.py`
- [X] T029 [US1] 实现任务执行 API `POST /api/agent/execute` 于 `backend/app/api/agent.py`
- [X] T030 [US1] 实现 WebSocket 事件发布端点 `/ws/agent/{task_id}` 于 `backend/app/api/agent.py`
- [X] T031 [US1] 将 Agent 路由注册到应用入口于 `backend/main.py`

**Checkpoint**: US1 完成后可独立发布 MVP 演示。

---

## Phase 4: User Story 2 - 失败可诊断并从失败步骤恢复重试 (Priority: P2)

**Goal**: 系统可查询状态、执行恢复重试，并保证同任务单重试并发控制。

**Independent Test**: 人工触发失败后调用 retry，任务从失败步骤继续且并发重试返回 409。

### Tests for User Story 2 (MANDATORY)

- [X] T032 [P] [US2] 编写 status 契约测试于 `backend/tests/contract/test_agent_status_contract.py`
- [X] T033 [P] [US2] 编写 retry 契约测试于 `backend/tests/contract/test_agent_retry_contract.py`
- [X] T034 [P] [US2] 编写恢复点重试集成测试于 `backend/tests/integration/test_agent_retry_resume.py`
- [X] T035 [P] [US2] 编写并发重试冲突测试于 `backend/tests/integration/test_agent_retry_conflict.py`

### Implementation for User Story 2

- [X] T036 [US2] 实现状态查询 API `GET /api/agent/{task_id}/status` 于 `backend/app/api/agent.py`
- [X] T037 [US2] 实现重试 API `POST /api/agent/{task_id}/retry` 于 `backend/app/api/agent.py`
- [X] T038 [US2] 实现失败步骤恢复策略于 `backend/app/runtime/retry_policy.py`
- [X] T039 [US2] 在编排层接入恢复点重试与单飞锁于 `backend/app/runtime/orchestrator.py`
- [X] T040 [US2] 扩展任务仓储支持重试冲突原子校验于 `backend/app/state/task_repository.py`

**Checkpoint**: US2 完成后，系统具备生产必需的可恢复能力。

---

## Phase 5: User Story 3 - 前端按统一协议稳定接入后端 (Priority: P3)

**Goal**: 前端完整实现 execute/status/retry + WebSocket 进度展示与断线恢复。

**Independent Test**: 前端页面独立完成一次完整任务生命周期，并通过断线恢复验证。

### Tests for User Story 3 (MANDATORY)

- [X] T041 [P] [US3] 编写前端 API 客户端单元测试于 `src/test/unit/agent_api.test.ts`
- [X] T042 [P] [US3] 编写前端 WebSocket 客户端单元测试于 `src/test/unit/agent_ws.test.ts`
- [X] T043 [P] [US3] 编写前端集成测试（执行到完成）于 `src/test/integration/agent_runtime_panel.test.tsx`
- [X] T044 [P] [US3] 编写断线恢复集成测试于 `src/test/integration/agent_runtime_resume.test.tsx`

### Implementation for User Story 3

- [X] T045 [US3] 实现前端 execute/status/retry API 客户端于 `src/features/agent/api.ts`
- [X] T046 [US3] 实现前端 WebSocket 协议与 resume 处理于 `src/features/agent/ws.ts`
- [X] T047 [US3] 实现任务运行 Hook（状态机与事件归并）于 `src/hooks/useAgentRuntime.ts`
- [X] T048 [US3] 实现任务面板组件（步骤流、错误、重试）于 `src/features/agent/AgentRuntimePanel.tsx`
- [X] T049 [US3] 在聊天布局接入 Agent 运行面板于 `src/components/ChatLayout.tsx`

**Checkpoint**: US3 完成后，前后端端到端联调闭环完成。

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: 完成生产收口、文档同步、性能验证与上线阻塞项检查。

- [X] T050 [P] 实现 Anthropic Provider Adapter 于 `backend/app/runtime/model_adapters/anthropic_adapter.py`
- [X] T051 [P] 实现 Gemini Provider Adapter 于 `backend/app/runtime/model_adapters/gemini_adapter.py`
- [X] T052 扩展模型路由接入多 Provider 切换与降级于 `backend/app/runtime/model_router.py`
- [X] T053 [P] 编写多租户越权安全测试于 `backend/tests/integration/test_multitenant_isolation.py`
- [X] T054 [P] 编写压测脚本（execute/status/retry 场景）于 `backend/tests/performance/k6-agent-runtime.js`
- [X] T055 执行 quickstart 真实链路验证并记录证据于 `specs/003-deep-agent-production/quickstart.md`
- [X] T056 同步后端架构文档于 `docs/architecture/backend.md`
- [X] T057 [P] 同步前端架构文档于 `docs/architecture/frontend-web.md` 与 `docs/architecture/frontend-tauri.md`
- [X] T058 [P] 同步 Web 前端架构文档于 `docs/architecture/frontend-web.md`
- [X] T059 [P] 同步 Tauri 架构文档于 `docs/architecture/frontend-tauri.md`
- [X] T060 [P] 同步总览架构文档于 `docs/architecture/overview.md`
- [X] T061 记录变更日志于 `docs/CHANGELOG.md`
- [X] T062 完成最终真实 E2E 验收报告于 `specs/003-deep-agent-production/release-readiness.md`

---

## Dependencies & Execution Order

### Phase Dependencies

- Phase 1 (Setup): 无依赖，可立即开始
- Phase 2 (Foundational): 依赖 Phase 1，且阻塞全部用户故事
- Phase 3/4/5 (User Stories): 依赖 Phase 2 完成后可并行
- Phase 6 (Polish): 依赖所有目标用户故事完成

### User Story Dependencies

- US1 (P1): Foundation 完成后即可开始，构成 MVP
- US2 (P2): 依赖 US1 的执行链路与任务存储
- US3 (P3): 依赖 US1/US2 的后端稳定接口

### Within Each User Story

- 测试任务必须先写并先失败
- 先模型/协议，再服务，再 API/UI 集成
- 每个故事完成后必须可独立验证

### Parallel Opportunities

- Setup 阶段所有 [P] 可并行
- Foundational 阶段 T013/T014/T015/T017/T018/T019/T020/T021 可并行
- US1 阶段 T022/T023/T024 与 T026/T027 可并行
- US2 阶段 T032/T033/T034/T035 可并行
- US3 阶段 T041/T042/T043/T044 可并行
- Polish 阶段 T050/T051/T053/T056-T060 可并行

---

## Parallel Example: User Story 1

```bash
# 并行测试
T022 backend/tests/contract/test_agent_execute_contract.py
T023 backend/tests/contract/test_agent_ws_protocol_contract.py
T024 backend/tests/integration/test_agent_execute_stream.py

# 并行实现
T026 backend/app/runtime/planner.py
T027 backend/app/runtime/executor.py
```

---

## Parallel Example: User Story 3

```bash
# 并行测试
T041 src/test/unit/agent_api.test.ts
T042 src/test/unit/agent_ws.test.ts
T043 src/test/integration/agent_runtime_panel.test.tsx
T044 src/test/integration/agent_runtime_resume.test.tsx

# 并行实现
T045 src/features/agent/api.ts
T046 src/features/agent/ws.ts
```

---

## Implementation Strategy

### MVP First (US1)

1. 完成 Phase 1 + Phase 2
2. 完成 US1 全量任务
3. 独立验收 execute + WebSocket 实时闭环
4. 演示 MVP

### Incremental Delivery

1. 在 MVP 基础上增加 US2（状态与重试）
2. 再增加 US3（前端完整接入）
3. 最后进入 Phase 6 完成生产收口

### Parallel Team Strategy

1. 一组负责 Foundation（后端底层）
2. 一组负责 US1/US2 API 与运行时
3. 一组负责 US3 前端协议接入
4. 共同完成 Polish 阶段文档与验收

---

## Notes

- 所有任务均包含明确文件路径
- [P] 标记表示无阻塞并行机会
- [USx] 标记保证需求-实现可追踪
- 每组任务完成后必须更新 `docs/CHANGELOG.md`
- 收口前必须执行真实模型 E2E 验收并同步 `docs/architecture`
