# Tasks: 桌面智能体产品化重构

**Input**: Design documents from /specs/005-desktop-agent-product/
**Prerequisites**: plan.md（必需）, spec.md（必需）, research.md, data-model.md, contracts/, quickstart.md

**Tests**: 本特性严格执行测试驱动，所有用户故事均包含合同测试、集成测试，且在任务收口时包含真实依赖 + 真实数据 E2E 验证。

## Phase 1: Setup（共享初始化）

**Purpose**: 初始化目录、任务执行基线与规范证据文件。

- [X] T001 在 specs/005-desktop-agent-product/plan.md 复核并固定 MVP 与 Phase 1-4 范围边界
- [X] T002 [P] 在 specs/005-desktop-agent-product/research.md 追加本轮 Docs by LangChain MCP 检索关键词与结论证据
- [X] T003 [P] 在 specs/005-desktop-agent-product/contracts/runtime-contract.md 复核 HTTP/WebSocket/工具事件字段并标记 v1 基线
- [X] T004 在 backend/tests/e2e/ 新建 README.md 约定真实链路 E2E 执行与证据留存格式
- [X] T005 [P] 在 src/features/chat/ 新建模块骨架 index.ts 与 README.md
- [X] T006 [P] 在 src/features/admin/ 新建模块骨架 index.ts 与 README.md
- [X] T007 在 docs/DOCS_GOVERNANCE.md 读取后于 specs/005-desktop-agent-product/quickstart.md 追加 docs 更新执行规则摘要
- [X] T008 在 docs/CHANGELOG.md 新增“005-desktop-agent-product 任务分解启动”条目

---

## Phase 2: Foundational（阻塞性基础能力）

**Purpose**: 完成所有用户故事共享的基础设施，未完成前不得进入任一用户故事实现。

**⚠️ CRITICAL**: 本阶段完成前，US1-US10 不得开始实现。

- [X] T009 在 backend/app/security/role_guard.py 实现 user/admin 角色校验中间件
- [X] T010 [P] 在 backend/app/api/_schemas.py 定义统一 API 响应与错误响应模型
- [X] T011 [P] 在 backend/app/runtime/event_stream.py 定义统一事件包络（event_seq/event_type/thread_id/run_id/trace_id）
- [X] T012 [P] 在 backend/app/state/run_state_store.py 建立 Thread/Run/Step/ToolCall/Citation 基础读写接口
- [X] T013 在 backend/app/state/checkpointer.py 对接 thread 维度 checkpoint 持久化接口
- [X] T014 [P] 在 backend/app/tools/gateway.py 实现 MCP 本地与远程统一入口（不含业务工具细节）
- [X] T015 [P] 在 backend/app/telemetry/metrics.py 增加首事件延迟、重试成功率、恢复耗时基础指标
- [X] T016 在 backend/app/telemetry/audit.py 实现管理操作审计写入基础能力
- [X] T017 在 backend/tests/integration/test_foundation_role_event_state.py 编写基础能力集成测试（权限、事件、状态、审计）
- [X] T018 在 backend/tests/contract/test_foundation_contract_baseline.py 编写 v1 契约基线测试（关键字段不可破坏）

**Checkpoint**: 基础能力完成，可进入用户故事并行实施。

---

## Phase 3: User Story 1 - 用户发起任务并获得带来源答案（Priority: P1）

**Goal**: 打通最小闭环“用户对话 -> 自动工具调用 -> 带来源结果返回”。

**Independent Test**: 仅执行 US1 任务即可完成一次端到端回答并返回引用来源。

### Tests for User Story 1

- [X] T019 [P] [US1] 在 backend/tests/contract/test_chat_session_create_contract.py 编写 POST /api/v1/chat/sessions 合同测试
- [X] T020 [P] [US1] 在 backend/tests/contract/test_chat_run_create_contract.py 编写 POST /api/v1/chat/sessions/{thread_id}/runs 合同测试
- [X] T021 [P] [US1] 在 backend/tests/integration/test_us1_answer_with_citations_mock.py 编写最小闭环集成测试（Mock 工具）

### Implementation for User Story 1

- [X] T022 [P] [US1] 在 backend/app/api/chat.py 实现创建会话接口（thread 创建与返回）
- [X] T023 [US1] 在 backend/app/api/chat.py 实现发起运行接口（run 创建与排队）
- [X] T024 [P] [US1] 在 backend/app/runtime/graph_runtime.py 实现最小运行图（planning -> tool_call -> synthesis）
- [X] T025 [P] [US1] 在 backend/app/tools/mcp_remote_adapter.py 接入 web_research 工具并返回标准化结果
- [X] T026 [US1] 在 backend/app/runtime/orchestrator.py 聚合工具结果并生成 final.answer + citations

**Checkpoint**: US1 独立可演示，满足 MVP 最小业务价值。

---

## Phase 4: User Story 2 - 多轮会话与上下文追问（Priority: P1）

**Goal**: 在同一线程内支持连续追问并保持上下文一致。

**Independent Test**: 单会话连续 3 轮追问，结果上下文连续且可复现。

### Tests for User Story 2

- [X] T027 [P] [US2] 在 backend/tests/integration/test_us2_multi_turn_context_mock.py 编写多轮上下文集成测试
- [X] T028 [P] [US2] 在 src/test/us2-multi-turn-context.test.tsx 编写前端会话上下文渲染测试

### Implementation for User Story 2

- [X] T029 [P] [US2] 在 backend/app/state/run_state_store.py 实现 thread 消息历史读取与上下文拼装接口
- [X] T030 [US2] 在 backend/app/runtime/orchestrator.py 引入 thread 历史上下文注入策略
- [X] T031 [P] [US2] 在 src/features/chat/store/conversationStore.ts 实现多轮消息状态管理
- [X] T032 [US2] 在 src/features/chat/components/ConversationView.tsx 实现多轮消息展示与追问交互
- [X] T033 [US2] 在 src/features/chat/services/runtimeClient.ts 对接多轮提交与状态刷新

**Checkpoint**: US2 可独立验证多轮对话一致性。

---

## Phase 5: User Story 3 - 编辑历史消息并重算（Priority: P1）

**Goal**: 支持从单节点编辑点向后重算，避免重开会话。

**Independent Test**: 编辑第 N 条消息后，N 之后结果重算且保留旧版本追溯。

### Tests for User Story 3

- [X] T034 [P] [US3] 在 backend/tests/contract/test_chat_message_edit_contract.py 编写消息编辑接口合同测试
- [X] T035 [P] [US3] 在 backend/tests/integration/test_us3_edit_and_rerun_mock.py 编写编辑重算集成测试

### Implementation for User Story 3

- [X] T036 [P] [US3] 在 backend/app/api/chat.py 新增消息编辑接口与参数校验
- [X] T037 [US3] 在 backend/app/state/run_state_store.py 实现 Message 版本化与 edited_from 关系持久化
- [X] T038 [P] [US3] 在 backend/app/runtime/orchestrator.py 实现从编辑点后的步骤重算逻辑
- [X] T039 [P] [US3] 在 src/features/chat/components/MessageEditor.tsx 实现历史消息编辑入口
- [X] T040 [US3] 在 src/features/chat/services/runtimeClient.ts 对接编辑后重算 API 与状态刷新

**Checkpoint**: US3 独立可用，满足“编辑即重算”核心需求。

---

## Phase 6: User Story 4 - 工具调用可视化（Priority: P1）

**Goal**: 用户可实时看到步骤、工具调用与结果摘要。

**Independent Test**: 执行任务时，前端按事件顺序稳定渲染步骤与工具状态。

### Tests for User Story 4

- [X] T041 [P] [US4] 在 backend/tests/contract/test_ws_event_stream_contract.py 编写 WebSocket 事件合同测试
- [X] T042 [P] [US4] 在 src/test/us4-tool-visualization-timeline.test.tsx 编写工具可视化时间线渲染测试

### Implementation for User Story 4

- [X] T043 [P] [US4] 在 backend/app/api/websocket.py 实现 /ws/v1/chat/threads/{thread_id} 订阅入口
- [X] T044 [US4] 在 backend/app/runtime/event_stream.py 实现 step.progress/tool_call.* 事件序列化与推送
- [X] T045 [P] [US4] 在 src/features/chat/services/wsClient.ts 实现事件订阅、重连与顺序消费
- [X] T046 [P] [US4] 在 src/features/chat/components/RunTimeline.tsx 实现步骤与工具调用可视化组件
- [X] T047 [US4] 在 src/features/chat/components/RunTimeline.tsx 增加输入摘要/输出摘要/耗时展示

**Checkpoint**: US4 独立可演示任务执行可视化过程。

---

## Phase 7: User Story 7 - 管理员维护模型配置（Priority: P1）

**Goal**: 管理端独立完成模型配置增删改启停，并写入审计。

**Independent Test**: 管理员可完成配置变更且审计可检索。

### Tests for User Story 7

- [X] T048 [P] [US7] 在 backend/tests/contract/test_admin_model_config_contract.py 编写模型配置管理合同测试
- [X] T049 [P] [US7] 在 backend/tests/integration/test_us7_admin_model_config.py 编写管理端模型配置集成测试

### Implementation for User Story 7

- [X] T050 [P] [US7] 在 backend/app/api/admin.py 实现模型配置列表/新增/编辑/启停接口
- [X] T051 [US7] 在 backend/app/state/run_state_store.py 实现 ModelConfig 持久化仓储
- [X] T052 [P] [US7] 在 src/features/admin/services/modelConfigClient.ts 对接模型配置 API
- [X] T053 [P] [US7] 在 src/features/admin/pages/ModelConfigPage.tsx 实现模型配置管理页面
- [X] T054 [US7] 在 backend/app/telemetry/audit.py 记录模型配置变更审计事件

**Checkpoint**: US7 独立可用，管理端模型治理闭环成立。

---

## Phase 8: User Story 8 - 提示词版本发布与回滚（Priority: P1）

**Goal**: 支持提示词版本管理、发布和回滚，并即时生效。

**Independent Test**: 发布新版本后可回滚，回滚后新会话立即使用目标版本。

### Tests for User Story 8

- [X] T055 [P] [US8] 在 backend/tests/contract/test_admin_prompt_version_contract.py 编写提示词版本合同测试
- [X] T056 [P] [US8] 在 backend/tests/integration/test_us8_prompt_publish_rollback.py 编写发布回滚集成测试

### Implementation for User Story 8

- [X] T057 [P] [US8] 在 backend/app/api/admin.py 实现提示词版本创建/发布/回滚接口
- [X] T058 [US8] 在 backend/app/state/run_state_store.py 实现 PromptVersion 持久化与 active 版本查询
- [X] T059 [P] [US8] 在 src/features/admin/services/promptVersionClient.ts 对接提示词版本 API
- [X] T060 [P] [US8] 在 src/features/admin/pages/PromptVersionPage.tsx 实现版本管理与回滚交互
- [X] T061 [US8] 在 backend/app/runtime/orchestrator.py 接入 active prompt version 读取逻辑

**Checkpoint**: US8 独立可用，提示词治理与回滚可验证。

---

## Phase 9: User Story 5 - 失败后重试（Priority: P2）

**Goal**: 对可恢复错误提供原参数重试与修改输入重试。

**Independent Test**: 注入超时错误后可重试成功或给出明确终止原因。

### Tests for User Story 5

- [ ] T062 [P] [US5] 在 backend/tests/contract/test_run_retry_contract.py 编写 retry 接口合同测试（含 409 冲突）
- [ ] T063 [P] [US5] 在 backend/tests/integration/test_us5_retry_policy_mock.py 编写重试策略集成测试

### Implementation for User Story 5

- [ ] T064 [P] [US5] 在 backend/app/runtime/retry_policy.py 实现错误分类与重试上限策略
- [ ] T065 [US5] 在 backend/app/api/session.py 实现 POST /api/v1/chat/sessions/{thread_id}/runs/{run_id}/retry
- [ ] T066 [P] [US5] 在 backend/app/runtime/orchestrator.py 实现失败步骤恢复与单任务单并发重试锁
- [ ] T067 [P] [US5] 在 src/features/chat/components/RetryPanel.tsx 实现原参数重试与改写输入重试入口
- [ ] T068 [US5] 在 src/features/chat/services/runtimeClient.ts 对接 retry API 与冲突错误提示

**Checkpoint**: US5 独立可用，失败恢复流程可验证。

---

## Phase 10: User Story 6 - 断线重连与会话恢复（Priority: P2）

**Goal**: 网络中断后基于 last_event_seq 恢复事件流与运行状态。

**Independent Test**: 中断后 30 秒内恢复并补齐缺失事件，无重复终态。

### Tests for User Story 6

- [ ] T069 [P] [US6] 在 backend/tests/contract/test_ws_resume_contract.py 编写断线续传合同测试
- [ ] T070 [P] [US6] 在 backend/tests/integration/test_us6_reconnect_resume.py 编写重连恢复集成测试

### Implementation for User Story 6

- [ ] T071 [P] [US6] 在 backend/app/api/websocket.py 实现 last_event_seq 参数解析与恢复握手
- [ ] T072 [US6] 在 backend/app/runtime/event_stream.py 实现缺失事件回放与终态去重
- [ ] T073 [P] [US6] 在 src/features/chat/services/wsClient.ts 实现自动重连与 last_event_seq 上报
- [ ] T074 [P] [US6] 在 src/features/chat/store/conversationStore.ts 实现恢复态与事件去重状态管理
- [ ] T075 [US6] 在 src/features/chat/components/ConnectionBanner.tsx 实现断线/恢复提示与继续执行反馈

**Checkpoint**: US6 独立可用，恢复体验达标。

---

## Phase 11: User Story 9 - 审计日志检索与异常定位（Priority: P2）

**Goal**: 管理员可按条件检索审计并定位配置变更与运行异常链路。

**Independent Test**: 按会话标识查询，能看到关联配置变更与错误事件。

### Tests for User Story 9

- [ ] T076 [P] [US9] 在 backend/tests/contract/test_admin_audit_query_contract.py 编写审计查询合同测试
- [ ] T077 [P] [US9] 在 backend/tests/integration/test_us9_audit_trace_query.py 编写审计链路集成测试

### Implementation for User Story 9

- [ ] T078 [P] [US9] 在 backend/app/api/admin.py 实现按会话/用户/工具/时间区间的审计查询接口
- [ ] T079 [US9] 在 backend/app/telemetry/audit.py 增加 trace_id/run_id/thread_id 关联索引写入
- [ ] T080 [P] [US9] 在 src/features/admin/services/auditClient.ts 对接审计检索 API
- [ ] T081 [US9] 在 src/features/admin/pages/AuditPage.tsx 实现筛选、列表与链路详情视图

**Checkpoint**: US9 独立可用，异常定位链路可复现。

---

## Phase 12: User Story 10 - 隔离实验能力避免误触（Priority: P2）

**Goal**: 普通用户端不暴露管理/实验能力，前后端双层拦截。

**Independent Test**: user 角色无法看到入口且越权请求被拒绝并审计。

### Tests for User Story 10

- [ ] T082 [P] [US10] 在 backend/tests/integration/test_us10_role_access_control.py 编写 user/admin 越权拦截测试
- [ ] T083 [P] [US10] 在 src/test/us10-admin-entry-hidden.test.tsx 编写普通用户端入口隐藏测试

### Implementation for User Story 10

- [ ] T084 [P] [US10] 在 src/main.tsx 实现基于角色的路由守卫与管理端入口隔离
- [ ] T085 [US10] 在 src/features/chat/components/AppNav.tsx 移除普通用户可见的实验/治理入口
- [ ] T086 [P] [US10] 在 backend/app/security/role_guard.py 增加管理接口强制角色校验与审计记录
- [ ] T087 [US10] 在 backend/app/api/admin.py 统一返回越权错误码 NON_RETRYABLE_PERMISSION

**Checkpoint**: US10 独立可用，角色隔离风险收敛。

---

## Phase 13: Polish & Cross-Cutting

**Purpose**: 跨故事收口、真实 E2E 验证、文档治理闭环。

- [ ] T088 [P] 在 backend/tests/e2e/test_full_chain_real_tools.py 执行真实工具链路端到端测试并固化用例
- [ ] T089 [P] 在 backend/tests/performance/test_stream_first_event_latency.py 增加首事件延迟与恢复耗时性能测试
- [ ] T090 在 docs/architecture/backend.md 同步运行时、网关、工具层改造说明
- [ ] T091 在 docs/architecture/frontend-web.md 同步用户端与管理端页面拆分说明
- [ ] T092 在 docs/architecture/frontend-tauri.md 补充 Phase 4 桌面壳收口前置条件与边界
- [ ] T093 在 specs/005-desktop-agent-product/quickstart.md 更新最新执行步骤与验收门槛
- [ ] T094 在 docs/CHANGELOG.md 记录 005 特性任务分解与阶段收口结果
- [ ] T095 在 docs/runbooks/local-runtime-troubleshooting.md 追加重试冲突、断线恢复与工具降级排障条目
- [ ] T096 在 docs/runbooks/deploy-local-production-checklist.md 追加 MVP 发布前 DoD 与回滚检查项

---

## Dependencies & Execution Order

### Phase Dependencies

- Phase 1（Setup）: 可立即开始。
- Phase 2（Foundational）: 依赖 Phase 1 完成，且阻塞全部用户故事。
- Phase 3-12（用户故事）: 依赖 Phase 2 完成。
- Phase 13（Polish）: 依赖目标用户故事完成后执行。

### User Story Completion Order

- 推荐 MVP 顺序: US1 -> US2 -> US3 -> US4 -> US7 -> US8
- 推荐增强顺序: US5 -> US6 -> US9 -> US10
- 并行规则: Phase 2 完成后，多个用户故事可并行，但需避免同文件并发冲突。

### Story Dependencies

- US1: 无故事依赖，MVP 起点。
- US2: 依赖 US1 的 thread/run 基础接口。
- US3: 依赖 US2 的消息状态管理。
- US4: 依赖 US1 的事件生产能力。
- US7: 仅依赖 Foundational 权限与审计底座。
- US8: 依赖 US7 的管理端基础路由与审计框架。
- US5: 依赖 US1/US4 的运行态与事件链路。
- US6: 依赖 US4 的事件序列化实现。
- US9: 依赖 US7/US8 审计数据源。
- US10: 依赖 US7 管理端路由与 role_guard。

---

## Parallel Execution Examples

### US1
- T019, T020, T021 可并行（不同测试文件）。
- T024 与 T025 可并行（runtime 与工具适配分离）。

### US2
- T027 与 T028 可并行（后端集成测试与前端单测分离）。
- T031 与 T032 可并行（store 与组件文件分离）。

### US3
- T034 与 T035 可并行（合同/集成测试分离）。
- T038 与 T039 可并行（后端重算逻辑与前端编辑组件分离）。

### US4
- T041 与 T042 可并行（后端协议测试与前端渲染测试分离）。
- T045 与 T046 可并行（ws 客户端与时间线组件分离）。

### US7
- T048 与 T049 可并行（合同/集成测试分离）。
- T052 与 T053 可并行（服务层与页面层分离）。

### US8
- T055 与 T056 可并行（合同/集成测试分离）。
- T059 与 T060 可并行（服务层与页面层分离）。

### US5
- T062 与 T063 可并行（合同/集成测试分离）。
- T067 与 T064 可并行（前端重试入口与后端策略分离）。

### US6
- T069 与 T070 可并行（合同/集成测试分离）。
- T073 与 T074 可并行（ws 客户端与 store 文件分离）。

### US9
- T076 与 T077 可并行（合同/集成测试分离）。
- T080 与 T079 可并行（前端审计客户端与后端索引写入分离）。

### US10
- T082 与 T083 可并行（后端权限测试与前端入口测试分离）。
- T084 与 T086 可并行（前端路由守卫与后端强校验分离）。

---

## Implementation Strategy

### MVP First（先交付最小价值）

1. 完成 Phase 1 与 Phase 2。
2. 完成 US1 并独立验证。
3. 继续完成 US2、US3、US4。
4. 在管理端侧完成 US7、US8。
5. 通过真实 E2E 与验收指标后进入下一阶段。

### Incremental Delivery（小步可回滚）

1. 每个用户故事完成后先运行该故事独立测试。
2. 每阶段使用特性开关控制新链路暴露范围。
3. 出现异常时回滚到上一阶段稳定入口。

### Team Parallel Strategy

1. 一组负责后端 runtime/tools/state。
2. 一组负责前端 chat/admin UI。
3. 一组负责 contract/integration/e2e 与文档治理收口。

---

## Notes

- 所有任务均包含明确文件路径，满足自动化执行拆解要求。
- 所有用户故事任务均带 [USx] 标签，便于追踪与并行协作。
- Phase 13 完成前不得宣布特性交付完成。
- 每个任务组收口需补充 docs/CHANGELOG.md 与 docs/architecture 对应文档更新。
- 每个任务组收口至少完成一次 git commit，并按协作策略执行 git push。
