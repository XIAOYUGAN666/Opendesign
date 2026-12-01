# 通用子智能体协作实施计划

> 按 superpowers:executing-plans 由当前执行者逐项完成。直接使用 `005-desktop-agent-product`，每项验证通过后单独提交并推送到 `origin/005-desktop-agent-product`。

**目标**是在 OpenDesign 实现 Codex V2 默认通用协作，从可寻址派遣、同轮来信与重判到审批替代、结果投递和恢复。

**架构**基于已重构的 `apps/backend` 与 Desktop `features/`。Agent Server 持有团队、收件与准入顺序，LangGraph 持有 Thread、Run、checkpoint 与执行，模型 middleware 接入 Responses 输出项边界。FastAPI 负责业务数据并独立运行。Desktop 沿现有 assistant-ui runtime 提交用户意图、查看事件与审批。

**技术栈**为锁定的 Deep Agents、LangChain、LangGraph、OpenAI GPT 的 Responses SDK、Python SQLite、Next.js、assistant-ui、Windows Tauri 和标准 MCP。

**Spec**见[通用子智能体协作](../specs/2026-11-30-codex-v2-subagent-collaboration-design.md)。计划编制时的上游 `main` 是 [39e7013](https://github.com/openai/codex/commit/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c)。实施跨会话时重新核对上游 `main`，把本项使用的源码与测试位置记入执行记录；明确的 OpenDesign 契约以 Spec 为准。

## 全局约束

- 以当前后端重构提交 `6ffc4b01` 为 OpenDesign 代码基线。FastAPI 和 LangGraph 共用 `apps/backend` 的源码、环境和依赖锁，由 Tauri 分别启动，使用 `.env.api` 与 `.env.agent`、各自的凭据与状态。协作 RPC 属于 LangGraph HTTP，Agent 读取业务事实走受保护 HTTP。 [ADR 0020](../../architecture/adr/0020-use-one-python-backend-with-two-processes.md)
- Desktop 以重构提交 `849d6c0a` 为源码基线。App Router 只组合路由和并行插槽，`features/chat` 拥有唯一 Runtime 及聊天状态投影，`lib/backend` 拥有连接和传输。 [Desktop 架构](../../../apps/desktop/docs/architecture.md)
- 在现有 checkout 串行执行，逐项验证、提交和普通 fast-forward 推送。执行过程及最终审查都由当前执行者完成。记录起始 Git 状态。已有作者改动逐文件保留；同文件有重叠时检查基准、工作区和暂存的三个版本，只暂存本项 hunks。部分暂存后用暂存版本的临时文件快照独立验证其依赖，快照用于验证。
- 运行、恢复、投递和 UI 契约直接采用新版。发布只在完整链路通过时启用；发布切换前按 Spec 收束旧轮与失效审批。本次计划中的中间提交都可以按现有入口运行，新入口在任务 8 统一切换。
- 默认每团队 4 个并行 Thread 名额含根。受保护的待审批逻辑轮继续占位。默认等待 30 秒，下限 10 秒，上限 1 小时。规范根路径为 `/root`。协作的身份与队列按 Workspace 和团队隔离。
- 已确认的项才可触发邮件抢占。原子接纳把消息序号和工具调用先后落在同一事务边界。已接纳调用以原回执结算。旧提议、审批和一次性许可不能跨采样或审批世代重新获得执行资格。
- 任务 2 计划由现有 `TaskRepository` 承载 SQLite 事务，文件位于 Agent Server 私有状态目录，由 `src/interfaces/langgraph/lifespan.py` 持有和关闭。Team、收件与派发排序进入该应用级存储。LangGraph checkpoint、Run 和消息历史继续走官方接口，执行回执由 ExecutionGate 记录，业务 PostgreSQL 属 FastAPI。以稳定身份核对各 owner 的确认事实。
- 本次验收的真实模型调用只使用当前目录中的 OpenAI GPT。记录主轮、各子轮实际使用的 Model ID 及推理档位，使用启用 GPT 的验收角色。真实审批场景使用现有 `ask_user` 权限配置，以人工确认验证 HITL 和审批替代。确定性 fixture 和仓库全量回归按各自命令运行。测试使用专用 Thread、状态目录和隔离 MCP Server，分别记录 GPT Responses、Windows WebView 和 Connector 证据。
- 记录每项源码基线、红绿测试、提交及远端验证。根目录文档门禁为 `pwsh -NoProfile -File scripts/check-docs.ps1` 与 `git diff --check`。每个后端代码任务从 `apps/backend` 运行本项 focused pytest 和 `uv run --frozen python -m pytest -q`，涉及业务源码时再按后端规范运行 Ruff/mypy。代码改动后运行 `graphify update .`。每项提交前检查已有暂存与本项 diff，仅提交本项改动，再用 `git push origin HEAD:refs/heads/005-desktop-agent-product` 和 `git ls-remote origin refs/heads/005-desktop-agent-product` 核对远端。

## 失效与竞争复核

- 派遣响应丢失时，同一个派遣 ID 只能回到同一个实例，且首条指令只有一份。任务 2、3。
- 存储或 checkpoint 的确认丢失时，重放稳定消息身份，避免漏读或两次入模。任务 2、6。
- 同一批工具已有部分接纳时，先发生的执行保留回执，未接纳调用进入重判。任务 2、5。
- 旧审批提交晚于授权续派时，即使来自重连的客户端也不能派发；已接纳但未知的等价副作用必须先核对原回执。任务 5。
- 旧 Thread 的补充、审批或子会话详情读回晚于用户切换时，只原样保留旧草稿或原记录，新 Thread 无状态污染。任务 7。
- 最终回答已经在收尾缓冲区时，以最终答复和合法同轮输入共同决定后续，普通来信不单独重开正在收尾的轮。任务 4。

## 涉及的项目目录

### Python 后端

```text
apps/backend/
├── pyproject.toml / uv.lock                 共用环境
├── langgraph.json                           三张 LangGraph 图与扩展入口
├── src/
│   ├── agent/
│   │   ├── graphs/
│   │   │   ├── main.py / assembly.py        主图与唯一参数组装点
│   │   │   ├── plugin_subagent.py           通用子图与运行授权
│   │   │   ├── knowledge_subagent.py        知识专用图
│   │   │   └── system_prompt/prompt.py
│   │   ├── subagents/
│   │   │   ├── collaboration/
│   │   │   │   ├── tasks.py                 任务类型、事件与 TaskRepository
│   │   │   │   ├── service.py               SubagentService 和官方 SDK
│   │   │   │   ├── tools.py / mentions.py   模型工具与角色引用
│   │   │   │   └── definition.py / model.py / snapshot.py
│   │   │   └── knowledge_researcher/        专用检索与交付
│   │   ├── models/                          模型目录、工厂和 Responses 适配
│   │   ├── middleware/
│   │   │   ├── factory.py / runtime/model.py
│   │   │   └── run_activity.py
│   │   ├── approvals/                      策略、HITL、ExecutionGate 和回执
│   │   ├── plugins/run_scope.py             冻结的插件与 MCP 授权
│   │   └── runtime/run_config.py            官方 Run 选项与 graph schema 版本
│   ├── interfaces/
│   │   ├── langgraph/
│   │   │   ├── app.py / lifespan.py        Agent HTTP 与状态目录 owner
│   │   │   ├── auth.py / run_requests.py
│   │   │   ├── approval_resume.py / thread_execution_contract.py
│   │   │   └── routes/
│   │   │       ├── thread_execution.py     主 Thread 执行入口
│   │   │       └── subagents.py            子会话与审批入口
│   │   └── api/main.py                      独立 FastAPI 入口
│   ├── modules/                            业务事务
│   └── infrastructure/                     业务配置与数据库
├── scripts/                                 Agent 合同导出
├── schema/
├── tests/
│   ├── agent/                              Agent focused
│   ├── integration/agent/                  独立 Agent 进程与协议
│   └── integration/api/                    FastAPI 入口与进程隔离
├── templates/ / memories/
└── docs/agent.md / docs/api.md
```

已存在的 `src/agent/subagents/collaboration/` 是子智能体生命周期的改造位置。模型、审批、插件授权、LangGraph HTTP 和展示各自扩展现有模块。从 `apps/backend` 运行统一 uv 环境，FastAPI 与 Agent Server 使用各自的入口、环境文件、监听地址和状态。 [后端架构](../../../apps/backend/docs/README.md) · [ADR 0020](../../architecture/adr/0020-use-one-python-backend-with-two-processes.md)

### Desktop 与仓库文档

```text
apps/desktop/
├── src/
│   ├── app/(chat)/
│   │   ├── layout.tsx / page.tsx / default.tsx
│   │   └── @sidepanel/                首页侧栏插槽及空回退
│   ├── features/
│   │   ├── chat/
│   │   │   ├── MyAssistant.tsx        唯一 Runtime、主 Thread 与连接
│   │   │   ├── threads/thread-list-adapter.ts
│   │   │   ├── hooks/use-thread-refetch.ts
│   │   │   ├── components/
│   │   │   │   ├── chat-layout.tsx / chat-page.tsx
│   │   │   │   ├── task-presentation.tsx
│   │   │   │   ├── run-activity-presentation.tsx
│   │   │   │   ├── approval-presentation.tsx
│   │   │   │   └── sidepanel/
│   │   │   │       ├── sidepanel-context.tsx
│   │   │   │       ├── sidepanel-header.tsx
│   │   │   │       └── sidepanel-content.tsx
│   │   │   └── generated/             审批和活动契约
│   │   └── plugins/
│   │       ├── agent-client.ts         现有子会话、审批与 Thread 控制 HTTP
│   │       └── generated/agent-contract.ts
│   ├── components/assistant-ui/elements/
│   │   ├── thread.aui.tsx              主 Composer、编辑 Composer 与工具展示
│   │   └── composer.tsx                共享输入控件
│   └── lib/backend/
│       ├── lifecycle/                  连接状态与恢复
│       └── transport/http-transport.ts 原生 Agent HTTP fetch
├── scripts/
│   ├── generate-plugin-contracts.mjs
│   ├── generate-presentation-contracts.mjs
│   ├── generate-approval-contracts.mjs
│   └── generate-agent-http-contract.mjs
├── tests/e2e/collaboration.spec.ts      计划新增
└── src-tauri/src/backend/
    ├── lifecycle.rs
    └── agent/
        ├── launcher.rs
        └── http_transport.rs
```

`(chat)` 路由把主区和 `@sidepanel` 交给 `ChatLayout`；功能组件及选中身份归 `features/chat`。主 Composer 的发送条件在官方 Thread Element 中接入，复用 `MyAssistant.tsx` 的官方 Runtime。Agent HTTP 扩展现有客户端并经连接级 fetch 传输。运行事件、审批和 HTTP 类型由后端导出，IPC DTO 由 Rust 导出。长期文档更新落在 `docs/status.md`、`docs/development/testing.md`、`apps/backend/docs/agent.md` 和 Desktop 架构。 [Desktop 前端职责](../../../apps/desktop/docs/frontend-engineering.md) · [现有原生传输](../../../apps/desktop/src/lib/backend/transport/http-transport.ts)

## 文件与职责

以下后端文件以 `apps/backend/` 为根，新增 Agent 集成测试放 `tests/integration/agent/`；Desktop 文件以 `apps/desktop/` 为根。

| 组件 | 所有者与文件 |
| --- | --- |
| 身份、路径、收件顺序和原子准入 | 扩展 `src/agent/subagents/collaboration/tasks.py` 的任务类型、`TaskEvent` 与 `TaskRepository`，由 LangGraph lifespan 管理持久资源。 |
| Provider 输出项、同轮重判 | Agent Server `src/agent/models/factory.py`、新增 `responses_item_stream.py`；同轮重判由 `src/agent/middleware/runtime/model.py` 承接，从现有 middleware factory 挂载。 |
| 协作动作与会话生命周期 | 扩展 `src/agent/subagents/collaboration/` 的 `service.py`、`tools.py`、`mentions.py`，在 `src/agent/graphs/assembly.py` 及 `plugin_subagent.py` 接入现有授权与图组装。 |
| 审批、派发与恢复 | Agent 策略与回执归 `src/agent/approvals/`；提交与恢复归 `src/interfaces/langgraph/approval_resume.py`；角色与工具冻结归 `src/agent/plugins/run_scope.py`。 |
| 用户补充和可见活动 | 主轮输入归 `src/interfaces/langgraph/routes/thread_execution.py`，子会话读取归 `src/interfaces/langgraph/routes/subagents.py`。活动使用已有 `run_activity.py` 与子任务事件出口。Desktop 复用 `features/chat` 投影与 `features/plugins/agent-client.ts`，通过 `lib/backend/transport/http-transport.ts` 传输。 |
| 产品现状与验证 | `docs/status.md`、`docs/development/testing.md`、`apps/backend/docs/agent.md` 与 Desktop 架构。上线任务才更新可用状态。 |

## 实施任务

### 任务 0 — 重构基线复核

后端布局重构基线 `6ffc4b01` 的定向回归为 47 项通过，覆盖 LangGraph 配置、通用任务、角色和工具合同、执行门、Responses 传输、Agent 状态目录独占及 FastAPI 入口。Desktop 基线 `849d6c0a` 的 typecheck、11 套定向 Jest（204 项）与插件 HTTP、呈现、审批和原生传输契约检查通过。定向测试覆盖路由插槽、官方 Runtime、活动、子会话读取、委派审批及 HTTP transport。实施开始时复跑基线。

**后端入口**为 `apps/backend/langgraph.json`、`src/interfaces/langgraph/auth.py`、`app.py`、`lifespan.py`、`src/interfaces/api/main.py`、`tests/test_langgraph_config.py`、`tests/integration/agent/test_agent_server_owner_lock.py` 与 `tests/integration/api/test_backend_entrypoint.py`。

- [x] 在 `apps/backend` 运行 `uv lock --check` 和 `uv run --frozen python -m pytest -q tests/test_langgraph_config.py tests/integration/agent/test_agent_server_owner_lock.py tests/integration/api/test_backend_entrypoint.py`。核对现有 `agent`、`plugin_subagent`、`knowledge_subagent`、Auth 和 HTTP 注册，验证 Agent Server 的状态目录锁和 FastAPI 独立入口。
- [x] 在 `apps/backend` 运行 `uv run --frozen python -m scripts.export_plugin_runtime_openapi --check`，在 `apps/desktop` 运行 `pnpm run check:plugin-contracts` 和 `node scripts/generate-presentation-contracts.mjs --check`。生成入口使用统一后端目录，Agent HTTP 和呈现各有权威类型。
- [x] 核对基线仍是每父 Thread 限额与目标 Run 领取结果。保留 `tests/agent/test_async_plugin_tasks.py` 的当前行为证据，后续用新契约测试替换预期发生变化的断言。根图 `max_concurrency` 继续限制图执行器，团队容量由任务 2 独立承担。
- [x] 复跑前端 typecheck、聊天路由和 `features/chat` 定向 Jest。检查 `pnpm run check:approval-contracts`、`pnpm run check:agent-http-contracts`，核对 Rust 传输 schema 与后端业务 HTTP schema 的输出路径和 owner。
- [x] 记录后端 `6ffc4b01` 和 Desktop `849d6c0a` 基线、验证命令与结果；原生两进程启动、恢复和知识回归在任务 8 再验收。

执行基线 83e728d8。后端 17 项、Desktop 11 套 204 项通过，依赖锁、typecheck、Agent HTTP 导出与四类前端生成契约检查通过。实施期 Codex 源码核对固定在 8c04e2529c7793ab55d4d29457f2aef3fbdb4125。

### 任务 1 — 规范路径与协作身份

**文件**为 `src/agent/subagents/collaboration/tasks.py`、`tests/agent/test_collaboration_contract.py`。

**输出**为 `AgentPath.parse(value: str) -> AgentPath`、`AgentPath.resolve(target: str) -> AgentPath`、`AgentPath.is_prefix_of(other: AgentPath) -> bool`，以及冻结值类型 `AgentId(team_id, thread_id, path)`、`TurnKey(thread_id, logical_turn_id)`、`SampleKey(turn, generation)`、`MessageKind`、`WaitOutcome`。路径只负责语法与段匹配，团队认证由任务 2 和 3 所有。

- [x] 先写 `test_agent_path_absolute_and_relative_addresses`、`test_agent_path_rejects_invalid_segments`、`test_agent_path_prefix_compares_whole_segments` 和 `test_logical_turn_and_sampling_identity_are_independent`。覆盖 `/root`、`/root/reviewer`、`/root/reviewer/reader`、`review` 与 `reviewer`、大小写、空段、尾斜线及保留段。两个采样可共享原逻辑轮，两个轮共享同一 Thread。
- [x] 运行 `uv run --frozen python -m pytest -q tests/agent/test_collaboration_contract.py`，先观察到缺少新契约，再实现并复跑。按样例严格区分 UUID 与路径，路径解析不得自行授权或查找团队。
- [x] 运行后端全量 pytest，提交 `Define collaboration identities and agent paths`，推送并确认远端。

验证记录。[上游路径与测试](https://github.com/openai/codex/blob/8c04e2529c7793ab55d4d29457f2aef3fbdb4125/codex-rs/protocol/src/agent_path.rs#L125-L236) 与 Spec 的 /root 规则一致。定向 22 项通过。后端全量首跑 2116 通过、478 跳过、1 次重启断言失败（权限配置读回默认值）；失败用例在当前代码和改动前提交的源码快照上分别复跑通过。该首跑结果保留在验证记录。

### 任务 2 — 团队登记、收件与准入事务

**文件**为 `src/agent/subagents/collaboration/tasks.py`、`tests/agent/test_collaboration_journal.py`。在现有 `TaskRepository` 上消费任务 1 值类型，以方法 `reserve_spawn`、`commit_spawn`、`release_spawn`、`enqueue`、`reserve_turn`、`assign_pending`、`ack_checkpoint`、`admit_tool`、`finalize_turn` 表达事务。返回带明确状态的冻结记录，调用方无需解析异常文本。

- [x] 用临时数据库和两个独立连接写 RED。并发同名只占一个地址，同角色可开不同地址。根及不同层合计最多占 4 个执行名额，活动轮续派和普通入队无需新名额。发布失败释放未提交预留，重复意图返回原 Thread。记录消息单调顺序，去重使用来源与稳定发送 ID。批量触发保留首条身份、共同的有效父轮及最后一条可变选项，验证省略选项。测试名为 `test_spawn_reservation_converges`、`test_tree_budget_reuses_active_turn`、`test_mail_batch_preserves_attribution`、`test_checkpoint_replay_preserves_message_identity`。
- [x] 写 `test_dispatch_and_mail_have_one_order`、`test_distinct_call_id_cannot_repeat_unknown_effect`。固定来信先入队、调用先占位、并行批次部分占位及提交确认丢失。允许的结果由事务提交顺序确定。已接纳但未知的等价动作按同一授权目标和标准化动作归并，稳定记录用于回执核对。
- [x] 运行 focused RED 后实现。用仓库方法内的短 SQLite 事务承担唯一约束和顺序，事务内无网络 I/O。发布切换后，新的通用任务由该仓库统一维护团队、队列和相关顺序。持续区分已入队、已分配与 checkpoint 已确认。等价保护应用于执行结果未知的有副作用动作，重复读取或有独立授权且结果已确定的后续动作按策略处理。
- [x] 运行 journal 定向、后端全量回归及重启失败项复核，提交 `Persist collaboration mailbox and turn admission` 并推送。

验证记录。journal 9 项通过。后端全量首跑 2125 通过、478 跳过，任务 1 的权限配置重启断言再次失败。测试夹具改为确认 LangGraph dev Store 刷盘后再停止进程，并复跑该用例和权限配置文件。后续全量回归纳入修正后的夹具。

### 任务 3 — 派遣、续派、等待、结果和中断

**文件**为 `src/agent/subagents/collaboration/service.py`、`src/agent/graphs/plugin_subagent.py`、`src/agent/subagents/collaboration/tools.py`、`src/agent/graphs/assembly.py`、`src/interfaces/langgraph/auth.py`、`tests/agent/test_collaboration_service.py` 和 `tests/integration/agent/test_collaboration_lifecycle.py`。消费任务 1、2 的记录与事务，向主图及有权限的子图提供 `spawn_agent`、`send_message`、`followup_task`、`wait_agent`、`list_agents`、`interrupt_agent` 的官方 typed tool；工作接线在任务 8 生效。

- [x] 用 SDK 记录替身写 RED，再以真实 dev Server 验证。覆盖默认分叉和 `none`、相对／绝对／ID 权限、同角色并行、显式关闭派遣、未获授权的地址、空白消息和未知参数。失去首次启动响应时按原 Thread 与幂等 key 对账，起始指令只出现一次。工具复用角色固定值优先的模型选择，并按调用方已冻结目录与签名角色声明求交集。
- [x] 覆盖活动轮接收、队列型邮件零额外 Run、空闲目标续派和容量不足。冷实例保留路径和历史。中断 ACK 返回先前状态，终态取 SDK Run；同级轮保持独立。最终回答之后的接收边界由任务 4 验证，进程重启恢复由任务 6 验证。
- [x] 实现先订阅再核对的等待，返回 `mailbox`、`steered` 或 `timed_out`。等待只报告唤醒原因。终态结果按原直接父会话路由。发起方完成活动的服务端发布和读取由任务 6 接续。
- [x] 运行生命周期与子图定向及后端全量，修正冷连接器回归并复跑，提交 `Implement native collaboration tools and child lifecycle` 并推送。

验证记录。全量首跑 2136 通过、478 跳过、1 项子图配置失败。子图组装改为直接使用已认证的逻辑轮身份，修正后生命周期、路径容量、旧子任务和子图定向共 42 项通过。第 2 项的 Windows 权限配置重启用例在本轮全量首跑通过。

### 任务 4 — GPT Responses 项边界与同一逻辑轮重新采样

**文件**为 `src/agent/models/responses_item_stream.py`、`factory.py`、`src/agent/middleware/runtime/model.py`、`src/agent/middleware/factory.py`、`tests/agent/test_collaboration_responses.py`、`tests/integration/agent/test_collaboration_sampling.py`。GPT Responses 适配器产出带 response ID、item ID／index、phase 和 done 状态的 `OutputItemBoundary`；`CollaborationSamplingMiddleware` 用公开 `awrap_model_call`、`ExtendedModelResponse` 和官方消息 reducer 接续同一个模型节点。未加入协作的模型路径继续使用各自现有传输。

- [x] 在 mock SSE fixture 单独控制 item done、响应终态及流收尾。写 `test_item_done_replans_before_response_end`、`test_drain_omitted_item_id_preserves_identity`、`test_final_retained_defers_queue_only_mail`、`test_retryable_and_terminal_provider_outcomes`。在 reasoning、commentary、partial answer 的完整项后接收邮件；delta、工具参数片段、空或显式 final 走 Spec 规则。断开、无确认、内容过滤、终止错误与重试耗尽按各自状态结算。
- [x] 用真实 LangChain graph 验证 `test_same_run_contains_followup_and_no_stale_dispatch`、最终回答后的普通来信顺延、终止错误的 checkpoint 和未消费来信。旧响应的未接纳工具为 0 次实际执行。已接纳工具回执和用户 steer 的端到端竞态分别在任务 5、6 验证。
- [x] 通过 OpenAI SDK 的公开 Responses 流对象接收 GPT 原始事件。请求工具 schema 和调用身份沿官方 LangChain binding 转换。用有时限的 SSE 收尾保留完整项，沿任务 2 的消息 ID 对账。对已完成工具项写匹配的终止结果，未完成项从派发候选中移除。
- [x] 运行 Responses 定向回归和后端全量，提交 `Steer active sampling at completed response items` 并推送。

验证记录。后端全量 2151 通过、478 跳过。补充保留无加密载荷的完整推理项后，Responses、LangChain 图和子图定向共 35 项通过。另用实际 OpenAI GPT-6 Luna 独立调用同一采样中间件，观察到 2 个 Responses 响应、推理项结束、1 条确认来信，以及来自重判后的预期最终答复。该探针使用临时收件库和图，Windows Desktop 及真实 MCP 审批验收见任务 8。

### 任务 5 — 工具派发仲裁与审批替代

**文件**为 `src/agent/approvals/gate.py`、`middleware.py`、`src/interfaces/langgraph/approval_resume.py`、`src/agent/subagents/collaboration/service.py`、`tests/integration/agent/test_collaboration_approval.py`。消费 `admit_tool`、采样世代、真实 interrupt 身份和官方 LangGraph resume。服务端在同一 journal 事务确定 `superseded` 状态及唯一恢复作业。

- [ ] 用真实 HITL interrupt 写 RED。直属父方发出 `followup_task` 后旧卡终止，滞后用户决定不执行旧工具，原逻辑轮消费新指令后提出新调用并再次审批。普通入队消息、同级发送和终态结果不会替代审批。
- [ ] 验证竞态。用户批准先于来信且调用未被接纳时仍为 0 次。先接纳则沿已有 `ExecutionAttempt` 回执结算。并行半批、重复点击、其他客户旧世代恢复和两个发送方同时推进分别测试。新调用 ID 重提未知的等价动作时先对账。
- [ ] 将采样水位与准入排序放在工具派发点。受许可约束的工具继续由 ExecutionGate 验证 permit、原子排序和记录回执；未受许可约束的调用在工具执行 wrapper 校验采样。受信接续通过官方 `Command(resume=...)` 进入原 checkpoint，使用当前暂停点的专用替代标记使过时提议生成拒绝执行的配对记录。在携带旧许可的路径执行前再次核对持久状态。
- [ ] 运行 `uv run --frozen python -m pytest -q tests/integration/agent/test_collaboration_approval.py tests/agent/test_approval_gate.py tests/agent/test_approval_hitl_integration.py tests/agent/test_approval_resume_boundary.py` 和后端完整套件，提交 `Order tool admission and supersede stale approvals` 并推送。

### 任务 6 — 受控恢复、用户 steer 与活动投影

**文件**为 `src/interfaces/langgraph/lifespan.py`、`src/interfaces/langgraph/routes/thread_execution.py`、`src/interfaces/langgraph/routes/subagents.py`、`src/interfaces/langgraph/thread_execution_contract.py`、`src/agent/middleware/run_activity.py`、`src/agent/plugins/run_scope.py`、`src/interfaces/langgraph/auth.py`、`scripts/export_presentation_contracts.py`、`scripts/export_plugin_runtime_openapi.py`、`tests/integration/agent/test_collaboration_restart.py`、`tests/integration/agent/test_collaboration_http.py`。输出权威子任务活动记录、`SteerRequest`、`SteerReceipt` 和可辨识错误。窄 Agent HTTP 为 `POST /threads/{thread_id}/execution/steer`，请求包含稳定消息 ID 和预期逻辑轮，当前轮可接收时回复已确认；空闲发新线程消息仍用现有官方 Runtime 提交。

- [ ] RED 覆盖非空闲根输入、预期逻辑轮更新、不可 steer 的独立任务、重复发送、直接子 Thread 写入拒绝。同一活动关联发送者、目标、逻辑轮及提交和消费。Refresh 读取服务端投影，不触发模型。
- [ ] 用真实 Agent 进程和同一临时状态目录重启，注入入队后未消费、checkpoint 确认丢失、子轮终态未完成投递、审批替代未接续、工具回执未知。验证已确认来信只进入一次，未知工具不重放，失效项目或签名配置明确拒绝。按可验证冻结的授权快照重建原 scope，持久事实只保留标识、版本和可信摘要。重建失败返回准确状态。
- [ ] 在现有 Agent lifespan 中初始化和关闭任务仓库及其恢复作业。恢复作业从任务仓库读取待续接与待投递记录。用官方 Read/Run SDK 核对实际 Thread、Run 和 checkpoint。从任务仓库的确认事实派生现有子会话 HTTP 详情和官方 UI 活动。把 Python typed source 导出给 Desktop；原生 `commands` 仍承担官方 run.start 与 resume。
- [ ] 运行 `uv run --frozen python -m pytest -q tests/integration/agent/test_collaboration_restart.py tests/integration/agent/test_collaboration_http.py tests/integration/agent/test_workspace_thread_authorization.py` 和后端完整套件，提交 `Recover collaboration turns and publish authoritative activity` 并推送。

### 任务 7 — Desktop 主会话续写、审批与子会话呈现

**文件**为 Desktop `src/features/chat/MyAssistant.tsx`、`src/components/assistant-ui/elements/thread.aui.tsx`、`src/features/chat/components/{task-presentation,run-activity-presentation,approval-presentation}.tsx`、`src/features/chat/components/sidepanel/{sidepanel-context,sidepanel-content}.tsx`、`src/features/plugins/agent-client.ts`、对应生成契约与就近 Jest。新增 `tests/e2e/collaboration.spec.ts`。消费任务 6 的 `POST /threads/{thread_id}/execution/steer`、官方 UI 事件、子会话详情和审批身份。

- [ ] 测试主 Composer 的提交。活动根轮经现有客户端只提交一次 steer，使用权威逻辑轮 ID；空闲根轮仍由官方 Composer 开新轮，即使子轮在后台运行。委派审批可见且根轮允许新输入时，主 Composer 仍能提交指令。根轮已变化、当前无法接收、连接切换或响应迟到时，保留原草稿。服务端确认后只清理已提交的草稿版本，保留发送期间新增的输入。键盘 Enter 与按钮使用同一提交判断，沿用 Workspace send gate 和 IME 行为。
- [ ] 从 `MyAssistant` 的现有 Runtime 和服务端活动读取实际远端 Thread、当前逻辑轮及连接。把运行中提交接到原 `thread.aui.tsx` 的主 Composer，保持编辑历史消息与停止动作各自的官方入口。文本、附件和引用按现有输入契约处理，无法完整提交时保留草稿并显示原因。运行中补充只走受控 Agent HTTP，沿现有连接级 fetch；停止目标和补充指令采用不同动作。
- [ ] 测试并实现事件及审批对账。子任务选择由 `SidePanelProvider` 按连接和父 Thread 绑定，通用子会话详情匹配稳定实例、逻辑轮和服务端事件 ID。根审批从官方 interrupt 读取，子审批沿 `DelegatedApprovals` 的授权详情及提交入口。调整待审组合以保留符合资格的主轮输入，审批和补充各自提交。旧审批失效只取服务端确认，迟到结果、读取失败与历史重放不误改其他审批和会话。侧栏复用 `ScopedTaskMessages` 和只读 transcript。
- [ ] 增加 Playwright 用例覆盖主聊天普通发送和运行中补充、待审批替代、切换主 Thread／子实例、断线刷新、可见侧栏回到正确实例及静态插槽回退。以同源合同 fixture 驱动确定性事件，在浏览器记录 console、窄窗与键盘交互。Windows WebView 的 GPT 链路在任务 8 验收。
- [ ] 从 `apps/desktop` 运行定向 Jest（`thread.aui.test.tsx`、`MyAssistant.test.tsx`、`task-presentation.test.tsx`、`run-activity-presentation.test.tsx`、`approval-presentation.test.tsx`、`scoped-task-read.test.tsx` 和 HTTP client／transport）、`pnpm run typecheck`、`pnpm test`、`pnpm run lint`、`pnpm run format:check`、`pnpm run build`、`pnpm exec playwright test tests/e2e/collaboration.spec.ts` 及 `pnpm run test:compatibility:approval`。提交 `Present live collaboration in the desktop chat` 并推送。

### 任务 8 — 单一契约切换和真实验收

**文件**为 Agent `src/agent/runtime/run_config.py`、`src/agent/graphs/main.py`、`src/agent/graphs/assembly.py`、`src/agent/graphs/knowledge_subagent.py`、`src/agent/graphs/system_prompt/prompt.py`、`src/agent/subagents/collaboration/mentions.py` 及旧通用 control route 的使用方，Desktop 原协作视图接线、生成合约、根 `docs/status.md`、`docs/development/testing.md`、`apps/backend/docs/agent.md` 与 `apps/desktop/docs/architecture.md`。锁定的角色包、知识交付和连接器契约有独立 owner。

- [ ] RED 证明旧通用工具入口和旧 schema 的 pending 无法调度，旧审批和许可无法进入新图；已接纳的外部调用可以按原回执复核。进入发布切换前先结束旧会话在途调度。用新 graph schema metadata 承接新会话，通过官方 Auth 拒绝旧通用轮写入。移除旧通用模型工具、旧写入 API 和仅供旧格式的 UI 适配。当前知识任务的等待与交付还引用部分同名旧工具，切换时逐条核对调用方并接回其专用链路。核对新位置的 `isDelegationTool`、运行活动分组、委派审批和旧 pause／continue 入口依赖，运行知识交付和只读侧栏回归。
- [ ] 从 `apps/backend` 运行后端 focused/full（含 `tests/integration/agent/test_knowledge_task_roundtrip.py` 和 `tests/integration/api/test_backend_entrypoint.py`）；运行 Desktop 全量检查、`pnpm run test:e2e`、官方审批兼容、四类生成契约检查和 `pnpm run test:native:agent-http`。原生 transport fixture 独立验证连接切换、SSE 与请求取消。实际启动 Windows Tauri，使用独立 Agent 状态目录与测试业务环境，验证 FastAPI 和 LangGraph 各自的 readiness，以及子会话定位、刷新、运行中补充、原轮续办、审批替代、中断及终态。在 Composer 显式选择 OpenAI GPT，使用有效模型为 GPT 的验收角色。对真实主轮与子轮核对实际模型 ID、Responses 项结束事件、同轮重判和人工审批。使用临时 SDK 脚本和隔离标准 MCP Server 记录无副作用调用、需要审批调用、代替后旧调用 0 次及新回执身份。
- [ ] 逐项核对下表。各部署验证分别记录命令、环境和结果。真实 gate 如被权限或凭据阻塞，该项保留未通过，保持新入口发布开关关闭。统一更新长期文档和生成合同，执行文档门禁与最终 diff 审查。
- [ ] 提交 `Cut over to the V2 collaboration contract`，推送并核对远端。

## Spec 验收追踪

| Spec 验收 | 主任务 |
| --- | --- |
| A1/A11 派遣、寻址、分叉和角色权限 | 1、2、3 |
| A2/A3/A15/A19 同轮边界、收尾与 GPT Responses | 4；真实验证 8 |
| A4/A21 准入顺序与未知结果 | 2、5 |
| A5/A6 审批替代和提交竞争 | 5、7 |
| A7/A8/A9/A14/A16 等待、终态、续派与中断 | 2、3、4 |
| A12/A13 启动半途故障、容量与卸载 | 2、3、6 |
| A17 存储故障与恢复 | 2、5、6 |
| A18 官方 Runtime、主轮提交、侧栏身份与审批 | 6、7、8 |
| A10/A20 跨层验证与发布切换 | 7、8 |
| A22 统一后端的双进程入口与隔离 | 0、8 |
