# Tasks: 生产级 assistant-ui 助理界面落地

**输入**: 来自 `/specs/004-build-assistant-ui/` 的设计文档
**前置条件**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**测试要求**: 自动化测试为强制项。每个用户故事必须先补测试再实现，并在故事收口前执行真实依赖 E2E。所有编码任务开始前必须完成 Docs by LangChain MCP 官方检索并留痕；每个任务完成后必须更新 `docs/CHANGELOG.md` 并按 `docs/DOCS_GOVERNANCE.md` 同步受影响文档或记录未更新原因。

**组织方式**: 任务按用户故事分组，以支持独立实现与独立测试。

## 格式: `[ID] [P?] [Story] 描述`

## 阶段 1: 初始化（共享基础设施）

**目标**: 初始化依赖、开发基线与文档留痕机制

- [ ] T001 读取文档治理入口并在 docs/DOCS_UPDATE_PLAYBOOK.md 记录本次执行范围
- [ ] T002 [P] 在 specs/004-build-assistant-ui/research.md 记录本次实现启动所需的 Docs by LangChain MCP 证据链接
- [ ] T003 [P] 在 package.json 增加 assistant-ui 及相关前端运行时依赖
- [ ] T004 [P] 在 package.json 增加前端集成测试与 E2E 测试脚本
- [ ] T005 [P] 在 backend/.env.example 增加队列/保留期/附件策略运行配置占位项
- [ ] T006 在 backend/tests/contract/test_assistant_ui_runtime.py 与 backend/tests/integration/test_assistant_ui_flow.py 创建功能测试骨架
- [ ] T007 [P] 在 src/test/assistant-ui-runtime.spec.ts 与 src/test/assistant-ui-e2e.spec.ts 创建前端集成/E2E 测试骨架
- [ ] T008 在 specs/004-build-assistant-ui/quickstart.md 增加按任务粒度的验证检查点

---

## 阶段 2: 基础能力（阻塞型前置能力）

**目标**: 所有用户故事共享的运行时基础能力

**⚠️ 关键约束**: 在本阶段完成前，任何用户故事实现不得开始。

- [ ] T009 在 backend/app/runtime/event_mapper.py 实现 HTTP 与 WS 统一运行时事件结构映射
- [ ] T010 [P] 在 backend/app/runtime/queue_scheduler.py 实现“队列串行 + 可取消当前任务”的调度器
- [ ] T011 [P] 在 backend/app/runtime/model_router.py 实现“禁止自动回退”的守卫策略
- [ ] T012 [P] 在 backend/app/security/session_access.py 实现用户级会话访问策略与管理员临时授权校验
- [ ] T013 [P] 在 backend/app/state/retention_policy.py 实现保留期生命周期策略服务（180 天热数据、365 天删除）
- [ ] T014 [P] 在 backend/app/tools/attachment_pipeline.py 实现附件动态裁剪流水线契约（扫描/配额/裁剪/结果）
- [ ] T015 在 backend/app/runtime/config.py 暴露基础运行时配置加载与校验
- [ ] T016 [P] 在 src/features/agent/runtimeTypes.ts 实现与契约一致的前端运行时事件类型定义
- [ ] T017 [P] 在 src/features/agent/api.ts 更新 assistant 运行时流程所需的鉴权与错误标准化
- [ ] T018 [P] 在 src/features/agent/ws.ts 基于 last_event_seq 实现 WS 断线重连/续传
- [ ] T019 在 backend/app/telemetry/events.py 增加基础可观测字段（trace/session/task/tenant）
- [ ] T020 在 backend/tests/test_runtime_config.py 运行并修复基础运行时契约测试

**检查点**: 基础运行时、策略与协议基线已完成。

---

## 阶段 3: 用户故事 1 - 端到端可用的助理对话主流程（优先级: P1）🎯 MVP

**目标**: 用户可稳定完成会话创建、流式响应、工具可视化与历史恢复

**独立验收**: 仅部署 US1 改动，可完成“新建会话 -> 提问 -> 流式输出 -> 工具状态展示 -> 刷新后历史恢复”

### User Story 1 测试任务（强制）

- [ ] T021 [P] [US1] 在 backend/tests/contract/test_assistant_ui_runtime.py 增加 execute/status/retry/ws 事件一致性契约测试
- [ ] T022 [P] [US1] 在 backend/tests/integration/test_assistant_ui_flow.py 增加会话历史恢复与所有权校验集成测试
- [ ] T023 [P] [US1] 在 src/test/assistant-ui-runtime.spec.ts 增加流式渲染与工具状态卡前端集成测试
- [ ] T024 [US1] 在 src/test/assistant-ui-e2e.spec.ts 增加“创建会话-流式响应-历史恢复”E2E 场景

### User Story 1 实现任务

- [ ] T025 [P] [US1] 在 src/features/agent/useAssistantRuntime.ts 基于 external store runtime 实现 assistant-ui 运行时适配 Hook
- [ ] T026 [P] [US1] 在 src/features/agent/AssistantRuntimeSurface.tsx 实现 assistant 风格对话主界面组件
- [ ] T027 [US1] 在 src/components/ChatLayout.tsx 集成 assistant 运行时主界面
- [ ] T028 [P] [US1] 在 backend/app/models/assistant_runtime.py 实现运行时流状态对应的会话/消息持久化映射
- [ ] T029 [US1] 在 backend/app/api/agent.py 实现会话历史恢复查询接口
- [ ] T030 [US1] 在 backend/app/runtime/orchestrator.py 实现面向前端渲染的工具执行状态序列化
- [ ] T031 [US1] 在 src/features/agent/AgentRuntimePanel.tsx 打通 UI 重试动作到 API 并实现状态对齐
- [ ] T032 [US1] 在 backend/app/api/agent.py 强制非会话所有者访问拒绝并发送审计事件

**检查点**: US1 可独立运行并可演示。

---

## 阶段 4: 用户故事 2 - 生产级稳定性与异常恢复（优先级: P2）

**目标**: 在网络抖动、超时、故障场景下实现可恢复、可提示、可重试

**独立验收**: 通过故障注入可独立验证断线恢复、手动重试、取消执行和错误可见性

### User Story 2 测试任务（强制）

- [ ] T033 [P] [US2] 在 backend/tests/contract/test_assistant_ui_runtime.py 增加超时/错误/重试/取消事件语义契约测试
- [ ] T034 [P] [US2] 在 backend/tests/integration/test_assistant_ui_flow.py 增加队列串行行为与取消当前任务流程测试
- [ ] T035 [P] [US2] 在 src/test/assistant-ui-runtime.spec.ts 增加断线重连与续传渲染前端集成测试
- [ ] T036 [US2] 在 src/test/assistant-ui-e2e.spec.ts 增加“Provider 故障且无自动回退”E2E 故障注入场景

### User Story 2 实现任务

- [ ] T037 [P] [US2] 在 backend/app/api/agent.py 实现显式取消接口与 cancel_ack 事件回传
- [ ] T038 [US2] 在 backend/app/runtime/error_policy.py 实现运行时失败分类与可执行重试提示
- [ ] T039 [P] [US2] 在 src/features/agent/AgentRuntimePanel.tsx 实现 WS 中断重连提示条与恢复控制
- [ ] T040 [US2] 在 backend/app/runtime/orchestrator.py 执行入口严格落实“禁止自动模型回退”
- [ ] T041 [P] [US2] 在 src/features/agent/useAssistantRuntime.ts 实现队列位次更新与待执行任务 UX
- [ ] T042 [US2] 在 backend/app/telemetry/metrics.py 输出稳定性指标（超时率/重试结果/恢复时长）

**检查点**: US2 在可控故障演练下可独立测试。

---

## 阶段 5: 用户故事 3 - 运营可配置与审计能力（优先级: P3）

**目标**: 支持配置版本化生效、回滚和审计追踪

**独立验收**: 可独立完成“配置变更 -> 新会话生效 -> 回滚 -> 审计核对”

### User Story 3 测试任务（强制）

- [ ] T043 [P] [US3] 在 backend/tests/contract/test_assistant_ui_runtime.py 增加配置版本应用/回滚 API 契约测试
- [ ] T044 [P] [US3] 在 backend/tests/integration/test_assistant_ui_flow.py 增加配置变更与回滚审计完整性集成测试
- [ ] T045 [P] [US3] 在 src/test/assistant-ui-runtime.spec.ts 增加配置可见性与生效范围提示前端集成测试
- [ ] T046 [US3] 在 src/test/assistant-ui-e2e.spec.ts 增加“配置仅影响新会话”E2E 场景

### User Story 3 实现任务

- [ ] T047 [P] [US3] 在 backend/app/models/assistant_config.py 实现配置版本实体与仓储
- [ ] T048 [US3] 在 backend/app/runtime/config_service.py 实现配置应用与回滚服务
- [ ] T049 [P] [US3] 在 backend/app/api/agent.py 实现带访问控制的管理员配置 API
- [ ] T050 [P] [US3] 在 src/features/agent/AssistantConfigPanel.tsx 实现配置管理面板
- [ ] T051 [US3] 在 src/components/ChatLayout.tsx 集成配置面板与生效范围提示
- [ ] T052 [US3] 在 src/features/agent/AgentRuntimePanel.tsx 实现配置变更审计轨迹渲染

**检查点**: US3 可独立部署并供运营使用。

---

## 阶段 6: 收口与跨域事项（全局收口）

**目标**: 全局收口、性能与发布前验证

- [ ] T053 [P] 在 backend/tests/ 运行后端完整测试集（contract/integration/performance）
- [ ] T054 [P] 在 src/test/ 运行前端集成测试与 E2E 测试
- [ ] T055 执行真实依赖 E2E 验证（>=30 轮）并在 specs/004-build-assistant-ui/quickstart.md 记录证据
- [ ] T056 在 backend/tests/integration/test_retention_lifecycle.py 验证保留期生命周期任务与审计记录
- [ ] T057 在 docs/architecture/frontend-web.md 与 docs/architecture/backend.md 同步前后端架构变更
- [ ] T058 [P] 在 docs/architecture/overview.md 与 docs/architecture/project-structure.md 同步总览与目录结构
- [ ] T059 [P] 在 docs/reference/api-agent-runtime.md 与 docs/reference/configuration.md 同步 API 与配置参考
- [ ] T060 [P] 在 docs/reference/ai-strategy.md 与 docs/reference/evaluation-standard.md 同步“禁止自动回退 + 附件裁剪”策略
- [ ] T061 在 docs/runbooks/local-runtime-troubleshooting.md 与 docs/runbooks/incident-provider-unavailable.md 更新排障与恢复流程
- [ ] T062 在 docs/CHANGELOG.md 追加已完成任务组的变更记录
- [ ] T063 在 specs/004-build-assistant-ui/release-readiness.md 输出最终生产就绪评审与上线阻断项报告

---

## 依赖关系与执行顺序

### 阶段依赖

- 初始化（阶段 1）: 可立即开始
- 基础能力（阶段 2）: 依赖初始化完成，阻塞所有用户故事
- 用户故事阶段（阶段 3-5）: 依赖基础能力完成
- 收口阶段（阶段 6）: 依赖所有目标用户故事完成

### 用户故事依赖

- US1（P1）: 在阶段 2 完成后优先启动，定义 MVP 基线
- US2（P2）: 依赖 US1 运行时主界面可用，但可独立测试
- US3（P3）: 依赖基础策略与审计基础设施，与 US2 故障演练细节相互独立

### 并行机会

- Setup 阶段中的 T002/T003/T004/T005/T007 可并行
- Foundational 阶段中 T010/T011/T012/T013/T014/T016/T017/T018/T019 在 T009/T015 完成后可并行
- 每个用户故事中标记 [P] 的测试任务可并行
- 触达不同文件的模型/API/UI 实现任务可按 [P] 并行
- Polish 阶段文档同步任务 T057-T061 可并行

---

## 并行执行示例

### 用户故事 1

- T021 + T022 + T023 可在阶段 2 后并行执行
- T025 + T026 + T028 可在测试任务创建后并行执行

### 用户故事 2

- T033 + T034 + T035 可并行执行
- 在后端取消契约稳定后，T037 + T039 + T041 可并行执行

### 用户故事 3

- T043 + T044 + T045 可并行执行
- T047 + T050 可并行执行，随后通过 T048/T051 汇合

---

## 实施策略

### MVP 优先

1. 完成阶段 1 与阶段 2
2. 交付 US1（阶段 3）
3. 对 US1 执行独立验证
4. 先演示 MVP 并收集反馈，再进入 US2/US3

### 增量交付

1. US1: 建立具备生产能力的 assistant 运行时 UI 基线
2. US2: 加固稳定性与故障恢复路径
3. US3: 增加运营配置与审计能力
4. 阶段 6: 完成真实 E2E 与文档/上线收口

### 任务收口纪律

- 在任何编码任务前: 记录 Docs by LangChain MCP 检索证据
- 每完成一个任务或任务组后: 更新 docs/CHANGELOG.md
- 每个收口节点: 读取 docs/DOCS_GOVERNANCE.md，并同步受影响文档或记录未变更原因
