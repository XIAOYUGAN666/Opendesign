# Feature Specification: Deep Agents 风格后端与前端连接方案

**Feature Branch**: `002-deep-agent-backend`  
**Created**: 2026-03-28  
**Status**: Draft  
**Input**: User description: "请你先调研angchain官网上面的Deep Agents，以及langchain和langgraph然后再调研我自己的后端，我想先让我的后端框架类似这个Deep Agents一样，拥有和他一样的能力，因为我自己不太懂怎么做我的后端，想直接参考人家官方现场做好的，后续再开发成适合自己的产品。以及前端应该怎么和后端连接，我希望这次任务可以直接产出一个生产环境的完整应用，先完成到可以让我用web模型，进行实际测试吧，至于前端如何设计，怎么与后端连接请你也查看langchain进行调研。还有我不知道生产环境需要什么东西，请你时刻问我，我好给你提供达到生产环境的东西。"

## User Scenarios & Testing *(mandatory)*

### User Story 1 - 通过 Web UI 触发 Deep Agents 模式的文本交互 (Priority: P1)

用户希望在浏览器里输入自然语言问题，后端（参考 Deep Agents 架构）生成一条 agent 执行路径并返回结果。最终目标是用于生产环境验证 Web 模型调用与流程编排是否可用。

**Why this priority**: 这是最核心的可用性需求，验证系统是否具备 Deep Agents 核心能力（多步骤决策 + 后端控制调用）。

**Independent Test**: 使用 Mock 模型（本地 API stubs）可在开发阶段验证输入输出链路。对接真实模型后执行同样流程，输出结果一致且可复现即通过。

**Acceptance Scenarios**:

1. **Given** 已登录用户或匿名测试模式，**When** 在 Web UI 输入指令 "帮我写一段 Python 代码实现矩阵乘法" 并提交，**Then** 后端返回包含 agent 计划、步骤状态、最终模型回答的 JSON。
2. **Given** 后端在模型调用服务不可用时，**When** 用户提交请求，**Then** 返回标准化错误码和友好提示，同时不阻塞服务器其他请求。

---

### User Story 2 - Deep Agents 运行时状态与重试机制 (Priority: P2)

系统需要提供后端接口查询 agent 执行状态（running、failed、completed）及自动重试失败步骤的能力，确保业务稳定。

**Why this priority**: 生效监控和可恢复性是生产部署必备，可降低中断风险。

**Independent Test**: Mock agent steps 状态并模拟失败；检查 /status API 返回预期状态，进行人工或自动重试验证。

**Acceptance Scenarios**:

1. **Given** 用户已提交任务，**When** 查询 `/api/agent/{task_id}/status`，**Then** 返回当前 `step_index`, `status` 和 `last_updated`。
2. **Given** 上次执行失败且 `retry_allowed=true`，**When** 触发 `/api/agent/{task_id}/retry`，**Then** 新执行路径开始并记录 `retry_count`。

---

### User Story 3 - 前端与后端通用架构文档和示例 (Priority: P3)

为前端开发者提供一套通过 WebSocket/HTTP 与 Deep Agents 后端联通的参考方案，包含连接初始化、请求格式、错误处理、超时机制。

**Why this priority**: 让前端能快速接入，减少沟通成本，并为后续产品迭代奠定基础。

**Independent Test**: 通过 Postman/浏览器脚本完成一次端到端请求；具备文档即可作为验收指标。

**Acceptance Scenarios**:

1. **Given** 前端已读取 SDK 规范，**When** 发起 `POST /api/agent/execute` 及 `WS /ws/agent`，**Then** 能收到 JSON 通知和命令回复。

---

### Edge Cases

- 当用户请求体不包含 `user_id` 或 `session_id` 时，系统应使用匿名模式并记录追踪 ID。
- 当模型响应超时（默认 30s）时，执行 DDS (Distributed Decision Step) 失败并返回可恢复状态，而不是崩溃。
- 并发请求高峰（> 1000 RPS）时，系统在接口级应用限流，返回 429 并保留队列。

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: 系统必须提供 `POST /api/agent/execute` 接口，输入可配置上下文和目标指令，输出包含 agent 计划、每步预期动作与结果。
- **FR-002**: 系统必须支持基于规则或模型的多步骤决策流程（Deep Agents 核心），并在每一步保存状态供查询。
- **FR-003**: 系统必须提供 `GET /api/agent/{task_id}/status` 接口, 返回 `status`、`step_index`、`timestamps`、`error` 等字段。
- **FR-004**: 系统必须提供 `POST /api/agent/{task_id}/retry` 接口，支持失败步骤重试，并限制重试次数上限（默认 3 次）。
- **FR-005**: 系统必须提供前端连接方案：HTTP + WebSocket，包含操作消息（request、progress、result、error）。
- **FR-006**: 系统必须在后端框架层支持可插拔 LLM 模型适配器（LangChain、LangGraph 兼容，参考启动参数配置），优先支持 OpenAI、Anthropic、Google Gemini，后续扩展其他模型。
- **FR-007**: 系统必须实施生产级别日志和指标采集（请求追踪 ID、步骤耗时、成功率、失败原因）。

### Key Entities *(include if feature involves data)*

- **AgentTask**: 代表用户提交的 Deep Agent 执行任务；关键属性 `task_id`, `user_id`, `input_prompt`, `plan`, `current_step`, `status`, `retry_count`, `created_at`, `updated_at`。
- **AgentStep**: 代表 Deep Agent 执行过程中的单步操作；包含 `step_id`, `task_id`, `description`, `type` (`model_call`/`action_call`), `state` (`pending`/`running`/`completed`/`failed`), `output`, `duration`。
- **ModelAdapterConfig**: 代表模型适配配置；`provider` (`openai`, `openrouter`, `local`...), `model_name`, `temperature`, `timeout`, `retries`。
- **ConnectionSession**: 代表前端与后端会话（WebSocket/HTTP），包含 `session_id`, `user_id`, `status`, `last_activity`, `socket_id`。

## Assumptions

- 当前后端框架为 Python + FastAPI（目录：`backend/app`），采用 LangGraph/StateGraph 运行模式并与前端 Tauri/React 交互。
- 默认使用现有后端 `backend/app` 结构，新增 `api/agent.py` 和 `runtime` 组件，支持快速对接 LangChain/graph 模式。
- 生产环境级别需完成：HTTPS、认证、限流、监控、日志、模型密钥管理、回滚策略、单测/集成测试、容器化部署。
- 生产部署要求：自托管私有机 + API key 管理（建议结合 Vault/Kubernetes Secret） + 支持 1000+ QPS 峰值。此项会驱动架构选型（水平扩缩容 + 网关限流 + 连接池）。
- 目标直接接真模型（OpenAI、Anthropic、Google Gemini），不做 Mock。按 `openaicreate`/`anthropic`/`gemini` SDK 调用。后续支持本地推理模型。
- 已调研 LangChain Deep Agents：核心包含“计划生成（plan）+步骤执行（step executor）+状态跟踪+回溯/重试”，推荐借鉴 Python与JS版本实现模式，最终与后端路径一致。

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% 通过 P1 用户故事核心路径：从前端提交 `POST /api/agent/execute` 到返回最终结果，响应时延在 10s 内（在低负载环境）。
- **SC-002**: `GET /api/agent/{task_id}/status` 查询成功率达到 99%，并能在 1s 内返回最新状态。
- **SC-003**: Agent 执行失败后，`POST /api/agent/{task_id}/retry` 的重试成功率至少 70%。
- **SC-004**: 前端联通测试（HTTP+WebSocket）通过率 100%，展示可观测执行进度、完成通知和错误处理。
- **SC-005**: 生产部署指标：至少完成 10 次真实模型端到端测试，并验证整体流程在 3 天内稳定运行不崩溃。

