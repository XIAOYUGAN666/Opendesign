# 官方 assistant-ui 运行过程与通用子智能体迁移 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.
>
> 用户已于 2026-10-11 授权在当前会话、当前分支逐项执行，不使用子智能体。完成项须有实际验证；不自动部署、不处理用户旧运行或修改历史 checkpoint。

**Goal:** 在唯一根 Runtime 下用官方 Run Activity、Reasoning、Tool Group/Fallback、Task Group/Card 和 TaskTray 替换重复展示/发现链，落实直接委派最大同时执行 3，以及多知识任务的安全来源与发布边界。

**Architecture:** 沿现有 LangGraph 兼容 Agent Server 和官方 Deep Agents 标准 task 执行，前端只消费官方原消息、native child messages/thread.tasks 及最小根注释。MyAssistant 负责装配，chat 下根运行、通用任务、可选来源三个模块分别负责展示；后端通用配置/注释与知识业务校验分开。替代链路验证后完整退役旧模块、符号与配套，不部署半完成的中间提交。

**Tech Stack:** Windows / PowerShell；Next.js / React / TypeScript / pnpm；assistant-ui registry + react-langchain；Python 3.12.10 / uv；Deep Agents 0.7.18、LangChain 1.4.2、LangGraph 1.2.11、langgraph-api 0.14.0；既有 Jest、pytest、Playwright、Pydantic 与 contract 生成工具。

**Spec:** [2026-10-09-official-assistant-ui-run-activity-design.md](../specs/2026-10-09-official-assistant-ui-run-activity-design.md)，以提交 `5e28e7d3af46c08c0dd79ea24742708b06756300` 的已修订正文为计划依据。执行前读 spec 与本计划；当前代码/config/test 高于历史文档。

## Global Constraints

- 主过程：Run Activity + Reasoning + Tool Group + Tool Fallback；委派：Task Group / Task Card；独立概览：折叠外 Runtime TaskTray 按钮＋弹出列表，范围是当前 Thread/分支。
- 保留唯一根 useStreamRuntime / AssistantRuntimeProvider，位置为 MyAssistant.tsx；没有 child stream、连接、可写 Runtime、transcript 副本、prompt 拼接或任务状态机。
- 顶层 RunnableConfig.max_concurrency=3；同一主运行直接委派、同名分别计数，普通图工具也可能占名额；不是累计次数、树级或跨 Thread 上限。不存在官方队列状态时不制造 UI 队列。
- 删除 task run_limit=1 与 once 提示；不新增 task 累计上限。保留根模型 24 次；知识 child 模型≤4、逻辑检索≤3/物理≤6、180 秒及必要 retry/成本保护。
- 采用 spec 9.1 的目录和 9.3 的职责归属；官方 source 在 assistant-ui/elements 和 utils，应用组合在 chat，真实检索/权限/校验在后端业务边界。
- 官方功能 → 官方配置 → 公开扩展点的最小组合 → 确无替代的最小业务实现；不复制私有 NestedMessage、converter、TaskLane/分组算法，不新增 scheduler、证据平台、registry manager 或 shared/utils 框架。
- 模型可见 content 包含引用键/安全摘录；artifact 留完整安全来源。校验替换实际 structured_response，父正式返回沿标准 task；不只改最后 AI 文本或另存 validated_result。
- 候选答案按一次模型调用在 awrap_model_call 发布前校验；不整轮阻塞知识过程，不新增答案模型调用/输出通道，不以 nostream 或前端隐藏代替全渠道证明。
- interrupt/GraphBubbleUp/取消按框架传播；已知业务失败与未知程序异常分开，不承诺任意 child 异常局部隔离或外部操作 exactly-once。
- 子会话用官方只读作用域；外部 ApprovalPresentation 保持唯一有效提交 owner。先验父官方 resume，不预先扩任意 namespace，不把所有根详情包成只读。
- 私有视觉保护、鉴权、tenant/snapshot/manifest/asset 校验持续生效。Frontend 不为任务状态/详情查询 FastAPI/Tauri，数据库/Qdrant owner 不迁移。
- 旧历史只读与旧 checkpoint 执行分开。无兼容证据时旧运行由原版本结束/取消后切换，新执行使用新 Thread/lineage；不删历史、不回填旧 checkpoint、不保留双执行链。
- 不重组无关 Workspace、Composer、附件、Todo、权限或知识管理页；不改品牌/identifier，不升级 Python 框架，不修改第三方包源码。
- 每项任务只 stage 自己的实际文件；无关改动属于用户。执行时才按选定方式决定隔离 worktree；本轮不建分支/worktree、不 push。
- 长期文档随 owning code 的实际变化更新；改文档的任务在提交前运行根文档检查与受影响 diff check。中间提交未部署，未切换消费者的新模块不得成为最终残留入口。

## Review Focus

1. SDK 的正常发送/编辑/取消会携带真实工具取消消息：防伪只拒绝服务端来源事实注入，不能一概禁止 ToolMessage；Task 4 测试。
2. 动态模型切换、重试或结构化输出失败可能泄露被拒绝候选：保护绑定不能被 request.override 丢掉，含 tool args/回执、model end 和最终 values；Task 4 测试。
3. 同名 child 同时 interrupt，另一个已完成：父恢复只能匹配本次 pending identity，成功 pending writes 不重复执行，取消只清自己的资源；Task 2/5/11 测试。
4. 合并消息/分支存在重复文字或重复局部 part ID：原 source/part scope 决定成员，不能按文本相等去重或串组；Task 8/9 测试。
5. 已完成旧会话也可能被编辑/重试触发执行：只读显示不是兼容恢复证明，缺失/旧版本 metadata 的所有续跑入口都要拒绝；Task 2/7/11 测试。

## 基线、任务依赖与文件职责

编写计划时 branch=`005-desktop-agent-product`，HEAD=`5e28e7d3af46c08c0dd79ea24742708b06756300`，工作区干净，当时只新增本文件。既有根/子 AGENTS、当前架构和 spec 的静态核查可用于定位，不能当执行测试通过。

此链路需要一份整体计划：任务 1 先核对官方依赖/API；2→3→4→5 解决执行与业务边界；6 接根注释与生成契约；7/8 分别完成可选来源和通用任务组合；9 统一装配/根过程；10 完整退役；11 做集成回归与切换准备。任务 7、8 在 1/6 后可独立验收，但执行顺序仍以接口一致性为准，不把多份计划拼成不同方案。

路径缩写：`F=apps/desktop/src/`，`B=apps/backend/agent-server/`，`D=apps/desktop/`。下列 **Create** 均为拟新增；每个任务的 Files 给出实际改动范围，spec 9.3 保持全量退役映射。

| 模块 | 最终入口/责任 | 不负责 |
| --- | --- | --- |
| F/components/MyAssistant.tsx | 唯一 Runtime、renderer/Thread 槽注册 | 投影算法、研究解析、长段任务 JSX |
| F/components/chat/run-activity-presentation.tsx | RootAssistantMessage、RunActivityHost；原 scope 过滤与 open 选择 | task lifecycle、来源业务、网络 |
| F/components/chat/task-presentation.tsx | TaskGroupPresentation、TaskCardPresentation；公开只读子会话组合 | 知识名称/结果、discovery/store、HTTP |
| F/components/chat/source-presentation.tsx | SourceTextPart、SourceDataUI；可选来源安全展示 | task 成败、后端最终判定、业务查询 |
| F/lib/agent-server/{run-activity,source}-contract.ts | 最小 wire 校验/关联，source 的私有 legacy reader | 官方消息 DTO、研究结果重判 |
| F/lib/agent-server/generated/presentation-contract.ts | 后端权威 schema 的生成类型 | 手写重复 schema、运行状态 |
| B/app/agent/run_config.py | 根 config 3、schema 版本规则 | HTTP、调度、知识业务 |
| B/app/agent/params/middleware/run_activity.py | run/source 注释 typed source、官方 hooks | child 状态、证据/审批副本 |
| B/app/security/run_requests.py | 既有公开运行请求 config/mode/版本接收边界 | 权限 claim、child scheduler |
| 原 knowledge_researcher 与 knowledge_citations | 工具/简洁结果、私有保护、child/根各自必要校验 | 通用任务 UI 与通用并发 |

已有少量 helper/局部 hook 就近放在对应文件；不为函数逐个建文件。官方组件及递归依赖的确切落盘按 registry closure 归入原目录。目标没有 src/stores、lib/assistant-ui 或 app/http 新框架。

## Task 1: 固定官方依赖与公开 API 验证

**Files:**
- Modify: D/package.json、D/pnpm-lock.yaml、D/pnpm-workspace.yaml；只改实际相关依赖及安装生成的精确 release-age 例外。
- Modify/Create: D/next.config.mjs、D/tsconfig.json、D/jest.config.ts、D/jest.environment.mjs（拟新增）；真实 runtime 测试所需的公开 ESM/Web API 环境，以及官方 findLast 的 ES2023 类型支持。
- Create: F/components/assistant-ui/elements/run-activity.tsx、task-card.tsx、task-card.aui.tsx、agent-status.tsx、agent-status.aui.tsx；utils/task.ts 及 registry 真实缺失依赖。
- Modify: 官方 reasoning.aui.tsx、tool-group.aui.tsx、tool-fallback.aui.tsx 及递归依赖，仅同源兼容必要差异，不覆盖 Thread 的产品组合。
- Create/Test: F/components/chat/__tests__/official-assistant-ui-compatibility.test.tsx。
- Modify/Test: F/components/assistant-ui/elements/__tests__/reasoning.test.tsx；保留公开 ghost variant 和流式行为验收，替换与已批准的用户展开选择规则矛盾的强制覆盖断言。

**Interfaces:** 消费 spec 第 3 节官方 registry；`96fd2a253a2b97e5c530f3487721a39d918b57dc` 是设计核对基线，正式安装以 2026-10-11 捕获的官方 registry 文件闭包与发布包为准。产出可编译的 RunActivityProps、Runtime TaskCard/TaskGroup、Runtime TaskTray、Task Card 基础组件、MessagePartPrimitive.Messages、MessagePrimitive.PartByIndex/GroupedParts 与 task utilities。不用不存在的 transcriptComponents/lane prop；GroupedParts 使用真实的 groupBy/render children API，不接受 components prop。

- [x] **Step 1: 核对并保存来源/依赖证据。** 在 Desktop 运行 `pnpm exec shadcn info --json`，view/dry-run 六个官方 items：`@assistant-ui/elements-run-activity`、`@assistant-ui/task-card`、`@assistant-ui/agent-status`、`@assistant-ui/reasoning`、`@assistant-ui/tool-group`、`@assistant-ui/tool-fallback`。核对帮助中的 dry-run 语法、完整文件闭包、共享文件差异与 exports；base-nova 不重新 init。HTTP 200 只证明可下载。
- [x] **Step 2: 先写 API/只读作用域兼容测试。** 测试文件使用公开 runtime 测试作用域和原 part：`nested_messages_keep_parent_tool_scope_and_are_readonly`、`public_task_slot_renders_original_indices_once`、`fallback_exports_support_runtime_task_card`；断言子消息可见、capabilities.answerToolCall=false、原索引/组件 props 编译、formatUnknownValue/offersInterruptAction 的真实 export 可用。测试 setup 只放本文件，fixture 不冒充生产并发证据。运行 `pnpm test -- --runTestsByPath src/components/chat/__tests__/official-assistant-ui-compatibility.test.tsx`，记录当前缺组件/类型或 scope 失败。
- [x] **Step 3: 执行最小官方安装。** 本次 registry 已要求 react ^0.15.27，目标直接包固定 `@assistant-ui/react@0.15.27` 与 `@assistant-ui/react-langchain@0.0.36`。react 该版依赖 core ^0.3.26/store ^0.3.19；同步直接 core/store 与相关 markdown/cloud/stream，定向更新传递依赖以保证唯一实例。adapter peers 接受现有 LangChain React 1.0.32/SDK 1.9.31，保留后二者；记录 lock 的实际解析值，不把 semver 范围当兼容证明。执行 Step 1 的官方 add；按 Windows AGENTS 归位扁平文件，保留来源；移除 CLI 错添且无消费者的 cn 包。不用 --overwrite 批量抹掉已有改动。
- [x] **Step 4: 验证安装闭包。** 运行兼容测试、`pnpm run typecheck`、`pnpm why @assistant-ui/react @assistant-ui/core @assistant-ui/store @assistant-ui/react-langchain`，确认共享 core/store 单实例且所有 imports 存在。UI main source 与 published 类型分别核对。若 registry 路径实际失败，才导入同固定 revision 的完整 closure；API/类型缺口不能私有 patch 或加第二 Runtime 解决，记录具体阻碍后停止依赖它的任务。
- [x] **Step 5: 定向审查并提交。** `git diff --check`；只 add Files 中实际变更与来源记录，提交 `chore: align official assistant-ui task components`。依赖复制按 CLI/类型/作用域核验，不为版本文本额外编造行为测试。

## Task 2: 服务端并发 3、执行准入与标准恢复

**Files:**
- Create: B/app/agent/run_config.py、B/app/security/run_requests.py。
- Modify: B/app/agent/composition.py、params/middleware/factory.py、params/system_prompt/prompt.py；B/app/security/auth.py、approval_resume.py；B/app/control_api/app.py；当前 Agent 架构文档。
- Modify（fixture依赖注入确有需要时）: B/app/agent/params/subagents/knowledge_researcher/definition.py；仍走同一生产定义。
- Modify: B/tests/fixtures/knowledge_subagent_agent.py、tests/agent/test_knowledge_subagent_fixture.py、test_approval_resume_boundary.py、test_workspace_approval_resume.py；保持真实标准 task/CompiledSubAgent 路线。
- Create/Test: B/tests/agent/test_run_config.py、test_run_requests.py、test_subagent_concurrency.py；tests/fixtures/subagent_concurrency_server.py（真实 Server 测量）。

**Interfaces:** run_config 提供 `ROOT_MAX_CONCURRENCY = 3`、`GRAPH_SCHEMA_VERSION = "agent-sources-20261012"`、`normalize_run_config(config: RunnableConfig | None) -> RunnableConfig`、`require_graph_schema_version(metadata: Mapping[str, object]) -> None`。2026-10-12 原生 SubAgent 装配替换后更新版本，旧 20261010 checkpoint 只读，不静默跨版本续跑。run_requests 提供 `RunRequestMiddleware`（标准 ASGI middleware）；拒绝不兼容执行用安全 category `GRAPH_SCHEMA_VERSION_UNSUPPORTED`，沿既有 HTTP 错误表示，不新增响应协议。编译图 default、HTTP 接收与官方 Auth create_run 的持久化 kwargs 复用同一规范函数；Auth 在同一 config 对象上原地规范，因为官方 Runs.put 在调用 hook 前已经取得该对象引用。

- [x] **Step 1: 写配置/准入失败测试。** `test_config_is_top_level_three_and_preserves_other_official_fields`：输入 max_concurrency=99 得到 3，tags/recursion_limit/configurable 保留，configurable 不新增该键；畸形 config 按原边界拒绝。`test_missing_old_unknown_schema_cannot_execute`：缺失/旧/未知 metadata 拒绝 run/resume/retry/fork；新 Thread 版本由服务器写入，客户端不能写/改版本键。覆盖已有 metadata/title/binding 操作不退化。
- [x] **Step 2: 写生产等价并发/恢复失败测试。** fixture 通过生产 child 定义及现有 middleware 装配构造 compiled child；若需注入确定性模型/client，在原 definition 的 keyword 参数加可选 `model: BaseChatModel | None` / `client: SearchClient | None`，默认生产行为不变，不建替代 factory。真实标准 child interrupt 已揭示 UntrackedValue 截止时间在恢复时丢失：仅该 PrivateStateAttr 截止值改为可持久化绝对时间，恢复沿原 180 秒截止值执行；私有视觉包装不重复转发完整继承 config，沿官方 ambient config 保留 callback、名称和 checkpoint。根一次发四个同名标准 task，后一波再发两个。测试唯一测量 wrapper 用公开 Runnable 包裹真实 child.ainvoke，finally 记出入区间，绝不调度/吞错；检索服务替身用 Event 控制完成顺序。断言：

  ```python
  assert probe.peak_active == 3
  assert all(sample.active <= 3 for sample in probe.samples)
  assert probe.fourth_started_after_a_slot_was_released
  assert probe.completed_parent_task_ids == set(all_six_task_ids)
  ```

  `test_parent_resume_preserves_successful_pending_writes` 用同版本真实 checkpointer 和标准 child interrupt；父 Command(resume=...) 继续，已完成分支调用计数不增。执行区间/活动测量按 task ID＋logical/transport 身份，不能用总耗时、卡片数或简单图代替。测试 helper/Probe 都只在 fixture/测试中。
- [x] **Step 3: 运行 red。** 从 Agent workspace 运行 `uv run python -m pytest -q tests/agent/test_run_config.py tests/agent/test_run_requests.py tests/agent/test_subagent_concurrency.py tests/agent/test_approval_resume_boundary.py tests/agent/test_workspace_approval_resume.py`，记录缺规范/单次限制/恢复丢 config 的实际失败。
- [x] **Step 4: 实现根参数与入口边界。** 删除 `_MAX_SUBAGENT_DELEGATIONS_PER_RUN=1` 与 task ToolCallLimitMiddleware，不改为 3；保持 24 次模型保护。去掉根/知识 once 文案。RunRequestMiddleware 放进现有 app，规范实际允许的 thread runs/wait/stream、api/event_streaming.py 提供的原生 protocol run.start/恢复最终 body；审批 rewrite 显式携带规范 config 并保持 durability=sync。枚举安装 Server 的 /runs、batch/stateless 等路径与 auth：允许的同图入口规范，现有拒绝者保持拒绝，不能仅测 thread 路径。HTTP 保存→worker→graph.astream/实际 child 的生效 config 都为 3；compiled graph.with_config 只是默认值。auth 新 Thread 创建在原 binding 校验后服务端写版本，metadata 更新拒绝该键，checkpoint update/bulk 沿已有 update hook 做相同版本准入；create_run在既有_bound_thread_metadata读取的真实metadata上调用版本准入，复用此权限读取而非另外查询/镜像一份；旧历史读取仍允许。版本/config检查不能省略审批claim或凭客户端metadata取信。
- [x] **Step 5: 运行 green 与真实流入口验证。** 重跑 Step 3，另让同装配经 Agent Server 异步 stream/wait、协议 start、direct/协议 resume 走真实 worker（测试临时 Thread/checkpoint）。运行区间峰值必须实际达到 3，第四个延后且完成，后续可继续；同名/乱序/普通工具影响/审批恢复值不串。中间更改只留未部署分支，不据单图测试声称服务端上限已落实。
- [x] **Step 6: 提交。** 定向检查官方 config 顶层、HTTP middleware 顺序与原审批权限；只 add 本任务文件及对应旧测试替身/期望与必要架构事实更新，`feat: enforce direct subagent concurrency and execution version`。

## Task 3: 最小知识结果、稳定来源与失败/state 边界

**Files:**
- Modify: B/app/agent/params/subagents/knowledge_researcher/{schemas,tools,client,middleware,definition,prompts}.py；必要 scope/correlation 字段在 scope.py。
- Delete: B/app/agent/params/subagents/knowledge_researcher/registry.py，在消费者迁移且测试通过后。
- Modify/Test: B/tests/agent/test_knowledge_researcher_{tool,client,result,evidence,limits,scope,definition,compatibility}.py；fixture 与 test_subagent_concurrency.py 的新结果适配。

**Interfaces:** 在原 schemas.py 定义 `source_id_for(snapshot_id: str, evidence_key: str) -> str`，固定确定性编码 `snapshot_id + ":" + evidence_key`，不是累计编号。必要业务类型为 `KnowledgeSource`（安全真实来源＋child search tool ID）、`KnowledgeSearchArtifact`（来源、snapshot、limits/真实后端预算）、`KnowledgeResearchDraft(summary, cited_source_ids, limitations)`、`KnowledgeResearchResult(outcome, summary, cited_source_ids, sources, limitations)`；outcome 为 `answered | no_evidence | failed` 的业务结果，不是任务状态。`validate_research_result(draft: KnowledgeResearchDraft, messages: Sequence[BaseMessage], *, inspected_visual_keys: Collection[str]) -> KnowledgeResearchResult` 只在 child 业务 middleware。

- [x] **Step 1: 写来源/字段失败测试。** 同一 snapshot/key 重放 ID 相同，不同 snapshot 不覆盖；两个 child 原局部 E1 的数据不串。只给模型 tool content 就能看到所有可引用键/安全摘录，artifact 无 bytes/path。草稿只有 summary/引用键/限制；实际 validated structured_response含匹配安全 sources，不含模型自报 evidence/预算/完整 transcript；标准 task content 实际来自该字段。
- [x] **Step 2: 写错误与 child 输出失败测试。** 无证据为正常业务结果；已知服务错误/重试耗尽为安全失败，预算继续有效。未处理 RuntimeError/程序 ValueError、GraphInterrupt/GraphBubbleUp、CancelledError 按框架传播。采样真实 child 返回及父 Command.update：父只收 task ToolMessage；structured_response、deadline/count/jump_to 留 child，不更新父同名字段；无意外 ui/files/todos/权限输出。确有旧共享字段则采用官方 reducer/output/private 边界，不做 last-write-wins。
- [x] **Step 3: 运行 red。** `uv run python -m pytest -q tests/agent/test_knowledge_researcher_tool.py tests/agent/test_knowledge_researcher_result.py tests/agent/test_knowledge_researcher_evidence.py tests/agent/test_knowledge_researcher_limits.py tests/agent/test_knowledge_researcher_client.py`；预期现有 E 编号、完整草稿/单任务假设或 catch 语义断言失败。
- [x] **Step 4: 替换唯一业务实现。** tools 返回官方 content_and_artifact，稳定键与 artifact 类型归 schemas；证据读取/冲突校验归 middleware，移除 EvidenceRegistry/build_registry/旧文件的消费者，不建 SourceRegistry 继任。修正 SafeCorrelation 的 child search ID 错名，不冒充父 task ID。HTTP client 留 authenticated 服务调用/安全错误职责；按 spec 7.2 比较现有 retriever/vector store 适用范围，无等价证据不迁库、不新包装 BaseRetriever、不改 Business API 算法。业务边界只捕获明确服务/校验错误，finally 管资源；不把任意异常变成正常返回，物理/逻辑预算字段后端保留。
- [x] **Step 5: 运行 green。** 重跑 Step 3，加 definition/scope/compatibility 与标准 task tests；验证返回的实际 structured_response而非旁置结果。未处理图异常恢复记录成功 pending writes 和真实服务调用计数；已处理失败允许其他分支正常完成，不能承诺所有未知异常隔离。最终发布安全尚须 Task 4 通过，本提交不可单独部署。
- [x] **Step 6: 提交。** 只 add 本任务实际文件及 registry 删除，`refactor: simplify knowledge results and stable sources`。

## Task 4: 调用级发布拦截与父级可信来源

**Files:**
- Modify: B/app/agent/params/subagents/knowledge_researcher/middleware.py；B/app/agent/params/middleware/knowledge_citations/{contract,middleware}.py；params/middleware/runtime/model.py、middleware/factory.py、params/assembly.py；B/app/security/auth.py。
- Modify/Test: B/tests/agent/test_knowledge_citations_{contract,middleware}.py、test_knowledge_researcher_result.py、test_knowledge_researcher_prompt_security.py；已有知识 fixture、live/evals 消费者随实际字段迁移；必要安全边界与架构事实同步。
- Create/Test: B/tests/agent/test_knowledge_publication.py、tests/fixtures/knowledge_publication_server.py；messages/updates/values/custom、原生 domain events、wait 与历史均验证。

**Interfaces:** `KnowledgeEvidenceValidationMiddleware.awrap_model_call(request: ModelRequest, handler: Callable[[ModelRequest], Awaitable[ModelResponse]]) -> ModelResponse` 更新实际 ModelResponse.result/structured_response。根 `KnowledgeCitationsMiddleware(*, knowledge_subagent_name: str)` 从 assembly 的真实 CompiledSubAgent 注册读取名称，提供官方 awrap_tool_call/awrap_model_call；业务名称是后端注册事实，不是前端分派或任意 JSON 的信任条件。contract 定义 `ValidatedSource`、`SourcePresentation`（final source_message_id、实际 sources 和父 task/child search 关联），`VERIFIED_SOURCES_ARTIFACT_KEY = "verified_sources"`；后端 schema 是唯一 wire 源。

- [x] **Step 1: 写可信返回/注入失败测试。** 标准 task handler 返回匹配真实 request.tool_call ID 的已注册知识结果，hook 才补 verified_sources artifact；其他 task 的同形 JSON/自报 validated 不可信。auth 从官方 create_run value.kwargs 的 input/command 检查客户端服务端事实注入：拒绝伪造 ui 与 verified_sources artifact，不吞合法 HumanMessage、官方工具取消 stub、原权限恢复 grants。来源 artifact只表达业务证据，不加任务状态。父正式返回仍由 Deep Agents 生成，hook 处理它而非手工另发 ToolMessage。
- [x] **Step 2: 写全公开渠道失败测试。** 确定性模型生成唯一被拒绝探针 `REJECTED_CANDIDATE_PROBE`；覆盖根/child、动态模型 override、重试、ToolStrategy 成功/解析失败。收集实际 messages（token/model end）、updates、values、custom/UI、snapshot/checkpoint、wait/final；包含结构化 tool args/回执。断言：

  ```python
  assert "REJECTED_CANDIDATE_PROBE" not in serialized_public_observations
  assert child_state["structured_response"].summary == safe_summary
  assert official_parent_task.content == serialized_validated_child_result
  assert final_source_message.id == source_presentation.source_message_id
  ```

  观察器在本测试文件内递归提取实际协议数据；不是新产品日志/流转发器。另断言普通搜索观察与无知识委派的根调用正常公开，受保护调用中的普通过程仅等该次响应结束，不整轮封锁。
- [x] **Step 3: 运行 red。** `uv run python -m pytest -q tests/agent/test_knowledge_publication.py tests/agent/test_knowledge_citations_middleware.py tests/agent/test_knowledge_citations_contract.py tests/agent/test_knowledge_researcher_prompt_security.py`；记录现有 after_agent 才校验造成的探针泄漏或字段残留，不以 nostream-only 测试替代。
- [x] **Step 4: 实现发布前唯一校验边界。** child 每次可能产生 ToolStrategy 草稿的调用依据后端注册配置暂缓；根仅当前轮已有真实来源型委派/返回时暂缓。根factory中动态模型选择的wrapper位于知识校验wrapper之前，保护绑定基于已选模型；用当前模型支持的 disable_streaming/stream=False 与调用级 nostream，重试保持它，不改共享模型实例。校验预算包含本次真实模型调用，不能使用尚未after_model更新的旧计数来放行超限。完整 ModelResponse 到达后：真实普通工具响应为过程；结构化候选及失败/无继续工具知识最终回答受校验。校验通过保留原 AI ID；缺 ID 后端入图前一次性分配。拒绝时替换 AI文本、结构化 args/回执与真实 structured_response 中的候选；ExtendedModelResponse 附加 Command 不替代该处理。根只校验实际引用与真实来源/页/版本，不重判 child 全研究结果；所有任务无证据/失败时只发布安全限制回答，不能让无引用知识事实直接通过。
- [x] **Step 5: 落实字段、信任和公开模式。** task hook 验证真实注册＋本次 handler/ID 后补 artifact；已知业务失败在此保持原正式ToolMessage身份并设官方status="error"，no_evidence仍为正常结果，未知异常/审批/取消不转换。来源 replacement 关联真实 final AI，source_id/snapshot/version/provenance 完整；引用文本沿原引用功能迁移为 `[<source_id>]`（实际写入键值），模型 content 明确给键，前端短编号不参与校验。auth 禁止来源事实注入，保留 SDK 合法取消/编辑输入。Task 2 的 HTTP 边界只允许客户端实际需要的官方 messages/updates/values/custom/UI 路径，拒绝对外原始 events/debug 绕路；内部存储 debug 不删除，不重建协议。不同 task snapshot可并存，同一检索 scope混 snapshot仍拒绝。
- [x] **Step 6: 运行 green 并提交。** 重跑 Step 3 和 Server 的实际 stream/wait/checkpoint 通道测试；通过/安全替换的 AI 和来源正常公开，探针在每条实际公开渠道均未提前出现，拒绝 schema只改受影响答案。代码/API不能保证时明确具体阻碍，不进入 UI 隐藏补救或新输出协议。Task 3/4 按执行 ledger 的接口裁定原子提交，避免新增临时双 schema 适配；两项各保留独立验证记录。定向提交 `refactor: validate stable knowledge sources before publication`。

## Task 5: 私有视觉路径的官方替代与取消隔离

**Files:**
- Modify or Delete（按验证结果缩减）: B/app/agent/params/subagents/knowledge_researcher/visuals.py。
- Modify: 原 tools.py、definition.py、middleware.py、scope.py、config.py、observability.py 中实际视觉消费者；保留页声明在 page_claims.py。
- Modify/Test: B/tests/agent/test_knowledge_researcher_visuals.py、test_knowledge_researcher_observability.py、test_knowledge_researcher_scope.py；test_subagent_concurrency.py 的私有视觉场景。

**Interfaces:** 使用官方 create_agent → CompiledSubAgent(native graph)，不在原生图外包 Runnable。2026-10-12 已验证锁定 SubAgent 字典会增加 filesystem 工具，而知识业务只允许 search_knowledge；故选择独立原生图，不另加工具过滤框架或保留字典知识链路。context、ModelRequest.override、multimodal 与 tracing 承担调用内保护；根已注册知识业务的 awrap_tool_call 进入 visuals.py 的字节 session 并 finally 清理，调用标准 handler，不管理子图执行或恢复。删除 private_visual_invocation、PrivateVisualRunnable、wrapped_graph、每定义 cache 注入和测试测量 Runnable；保留 EphemeralVisualCache 仅作 ContextVar 私有字节容器，不作为生命周期或消息框架，没有兼容 re-export。普通任务与前端展示不依赖该业务容器。

- [x] **Step 1: 写隐私/并发失败测试。** 三个同名任务使用不同合成图像 sentinel 和证据；取消 B 不影响 A/C。断言 B finally 清理、A/C仍可取自己的上下文；完成/失败/interrupt/取消后无悬挂资源。实际 checkpoint、traces、公开 stream 无 bytes；可公开文本/工具内容保持，未输出 reasoning不归咎于 renderer。测试 ContextVar 的实际内容/生命周期，不以存在 ContextVar 通过。
- [x] **Step 2: 运行资源基线及差异测试。** `uv run python -m pytest -q tests/agent/test_knowledge_researcher_visuals.py tests/agent/test_knowledge_researcher_observability.py tests/agent/test_knowledge_researcher_scope.py tests/agent/test_subagent_concurrency.py`，先记录现有保护、callbacks/tracing 清空导致的内容限制和实际隔离行为；已有正确行为不制造失败，新增缺口才执行 RED→GREEN。
- [x] **Step 3: 用官方边界替代可替代层。** 原安全 artifact只含安全记录，视觉 bytes仅在该模型调用的 override/context 中注入，不能写进 messages/state。官方 context保证隔离、middleware finally保证取消清理并通过测试时移除 wrapper/cache；如果官方能力不能覆盖实际私有资源生命周期，留唯一最小 guard并写明具体差异，不留第二条视觉链。不能为 reasoning显示重新打开私有 callbacks/tracing；过滤只作用知识视觉边界，不推广所有子类型。
- [x] **Step 4: 运行 green 并提交。** 重跑 Step 2，沿标准 CompiledSubAgent/Server流与恢复再验资源重取/释放、同名隔离和安全观察。删除被替代类/调用/专属配置与仅为它服务的测试断言；必要隐私/页声明测试仍在。提交 `refactor: minimize private visual invocation scope`。

## Task 6: 根运行注释、权威终态与生成契约

**Files:**
- Create: B/app/agent/params/middleware/run_activity.py；B/scripts/export_presentation_contracts.py；D/scripts/generate-presentation-contracts.mjs；F/lib/agent-server/generated/presentation-contract.ts、run-activity-contract.ts、source-contract.ts。
- Modify: B/app/agent/params/middleware/factory.py、composition.py、agent.py、run_context.py；原知识引用 contract/middleware；仅必要顺序修改原 params/middleware/workspace_session/middleware.py。
- Modify: B/app/agent/params/assembly.py，传递已有effective_run_context与实际注册知识child名称，不 import业务到run_config/run_activity。
- Create/Test: B/tests/agent/test_run_activity.py；F/lib/agent-server/__tests__/run-activity-contract.test.ts、source-contract.test.ts。
- Modify/Test: B/tests/agent/test_workspace_session_middleware.py；test_params.py、test_knowledge_publication.py 与其现有 Server fixture，以及来源 UI 名称的实际 fixture/eval/live 消费者；B/docs/architecture.md。

**Interfaces:** `RunActivityMiddleware` 使用官方 abefore_agent/awrap_model_call/aafter_agent 和 ui_message_reducer。Python `RunActivityRecord` 为 run/source discriminated union：schema version、record_kind、Thread/logical/transport 身份、实际 checkpoint/branch 引用；run 含已知 start/terminal/time，source 含真实 source_message_id 与 commentary/answer/attention 分类。UI name=`run_activity`；无文字/结果/证据/task 状态副本。来源 UI name=`sources`，payload=`SourcePresentation`；原 knowledge_citations 仅供历史只读解释。TypeScript 提供 `parseRunActivityRecord(value: unknown): RunActivityRecord | undefined`、`parseSourcePresentation(value: unknown): SourcePresentation | undefined`；generated 同时导出服务端 `GRAPH_SCHEMA_VERSION` 常量，不手写第二个版本值。

Python用snake_case、沿既有wire model的to_camel alias；UI序列化与schema导出均by_alias=True，前端使用schemaVersion/recordKind/threadId/logicalRunId/transportRunId/branchCheckpointId/sourceMessageId。run记录的startedAt/terminalAt为有时区时间，terminal只允许complete/error/cancelled或缺失。`RunActivityMiddleware(*, effective_run_context: EffectiveRunContext | None)`从既有装配参数获得身份；无可信身份不能伪造标记。assembly/composition/factory明确传递该同一参数。

- [x] **Step 1: 写源关联/终态 red tests。** `test_start_persists_before_first_ai`、`test_resume_keeps_logical_start_and_changes_transport_id`、`test_classification_follows_real_model_response`、`test_terminal_follows_workspace_finalization`、`test_runtime_complete_without_terminal_is_unconfirmed`。一个 run UI ID 与每 AI source 独立 ID，重放同 ID完整替换，不合并旧字段；首 token 前失败无假 AI、暂停不 complete、graph teardown/取消无法持久确认时不伪造 terminal。确认最终校验、来源发布、Workspace finish/finalize 与 terminal 的真实顺序。
- [x] **Step 2: 运行 red。** Agent：`uv run python -m pytest -q tests/agent/test_run_activity.py tests/agent/test_workspace_session_middleware.py`。Desktop 先写 wire 测试：错误版本/身份、未知 key/分类、source与snapshot错关联拒绝，legacy `[E1]` 只能原只读作用域解释；运行 `pnpm test -- --runTestsByPath src/lib/agent-server/__tests__/run-activity-contract.test.ts src/lib/agent-server/__tests__/source-contract.test.ts`。
- [x] **Step 3: 实现根注释与顺序。** 复用 EffectiveRunContext/logical ID，在模型开始前已完成的 abefore_agent step 写无 parent start。source 分类依据 Task 4 完成的真实 ModelResponse/图路由，answer 等发布校验完成并引用同一 AI ID。after_agent hooks 在安装 LangChain 中按列表逆序执行：RunActivityMiddleware 的收尾 hook 放在应用 middleware 的首位，使 WorkspaceSessionMiddleware、知识收尾先执行，加入顺序测试；不能仅看到模型结束就 terminal。对只有 finally 能观察的异常/取消，沿既有 root scope 使用官方持久化能力且验证 checkpoint/身份；不能安全写则保持未确认并显示真实 transport error，不另建 tracker或后台任务。记录何种结束已确认、何种只能 recovery。
- [x] **Step 4: 实现 canonical 生成/check 与最小解析。** Python exporter 导出实际 RunActivityRecord/SourcePresentation schemas 和 GRAPH_SCHEMA_VERSION；Node generator 复用现有 approval 的 json-schema-to-typescript/Prettier 模式，输出一个 generated 文件，支持 --check，不改审批生成。前端两个 contract 引用生成类型，只验证实际消费字段/身份/link。source-contract 内私有 legacy 解释不得导出 task outcome/parser，也不得允许旧执行。
- [x] **Step 5: 运行 green。** 执行 Step 2、`uv run python -m scripts.export_presentation_contracts`、从 Desktop 运行 `node scripts/generate-presentation-contracts.mjs` 后 `node scripts/generate-presentation-contracts.mjs --check`、`pnpm run typecheck`、既有 `pnpm run check:approval-contracts`。验证实际 live custom/state/hydrate converter 按 metadata.message_id 绑定；无 parent从同一公开 useLangChainState("ui")读取，UI数据不成为假卡片。Root普通错误、取消、恢复及 branch 不串 identity；首次 admitted node 的公开 ExecutionInfo.checkpoint_id 是稳定分支引用，不冒充调用方选定的 fork ancestor。官方 fork 继承 middleware 时，按真实公开执行 namespace 排除子图写根标记。
- [x] **Step 6: 提交。** 只 add 本任务实际变更/生成文件，`feat: add authoritative root activity annotations`。不能把类型生成成功当完整终态/发布验证。

## Task 7: 可选来源展示与窄旧历史解释

**Files:**
- Create: F/components/chat/source-presentation.tsx；__tests__/source-presentation.test.tsx。
- Modify: F/lib/agent-server/source-contract.ts 及其测试（仅真实 wire/link/legacy 差异）。
- Modify: apps/desktop/jest.config.ts（仅测试，允许现有 Next/SWC 转换官方 Markdown 的已发布 ESM 依赖，不改产品依赖）。
- 旧 knowledge-citation-text-part.tsx、knowledge-citation-text.tsx 暂不做转发；在 Task 9 切换消费者后 Task 10 删除。

**Interfaces:** `SourceTextPart(props: TextMessagePartProps & { historyReadOnly?: boolean }): ReactElement`、`SourceDataUI(props: { historyReadOnly?: boolean }): ReactElement`，historyReadOnly 默认 false；TextMessagePartProps 直接使用官方导出。MyAssistant 通过稳定的公开 renderer 注册传入该局部显示选项；只消费 Task 6 的 SourcePresentation 和当前官方 message/branch/source scope。来源 UI注册名 sources；SourceDataUI 仅在明确旧历史只读时注册 knowledge_citations 的安全展示 renderer。没有任务名/任务数或 KnowledgeResearchResult 输入。合并原安全节点链接/卡片/焦点 helper为本文件私有实现。

source-contract 提供唯一窄历史入口 `readLegacySourceDisplay(value: unknown, context: { historyReadOnly: boolean; sourceMessageId: string }): LegacySourceDisplay | undefined`，解析 helper 留在该文件私有范围。LegacySourceDisplay 只含 sourceMessageId、旧 taskToolCallId/snapshotId 和 citations 的 evidenceId、knowledgeBaseName、documentName、pageIndex、可选 pageRange、excerpt；沿原安全字段约束验证，historyReadOnly=false 必须返回 undefined。它只返回安全展示字段/原作用域锚点，不伪造旧记录缺少的evidence_key或已验证source_id，不混入新来源结果或父模型。新parseSourcePresentation只接受canonical wire，历史显示是独立的窄读取分支，不恢复旧task解析/执行链。

- [x] **Step 1: 写来源 UI red tests。** `source_links_use_stable_source_and_message_identity`：两 task 同局部 E1/不同snapshot不会互覆盖，完成顺序不改变含义；多 replacement不用parts.find取首份。`code_pre_and_existing_links_are_not_rewritten`、`citation_focus_targets_the_real_card`、`unknown_source_and_unsafe_url_are_not_actionable`。断言内部 data不作卡片、safe excerpt可见、无 raw path/虚构打开。旧无标记历史可读，但没有复活 task成败gate。
- [x] **Step 2: 运行 red。** `pnpm test -- --runTestsByPath src/components/chat/__tests__/source-presentation.test.tsx src/lib/agent-server/__tests__/source-contract.test.ts`。
- [x] **Step 3: 实现可选 renderer。** 只对当前 message 来源 replacement 的有效键做安全链接/卡片，文本引用使用 Task 4 的稳定键；显示短编号可以局部派生，不能作为真实身份。标准 Source/File/Image part存在时沿官方 renderer，不把 Document/artifact自动假定为Source part，不转换第二份消息。来源缺失时显示真实文本/安全缺失说明，不能判 task failed；完整后端最终研究判定不移前端。无知识业务 client或请求。
- [x] **Step 4: 运行 green 并提交。** Step 2及 `pnpm run typecheck`；测试卸下 SourceTextPart/SourceDataUI 后默认 Markdown/native任务仍可呈现。旧 frontend knowledge schema 不作为新模块依赖。提交 `refactor: isolate optional source presentation`。

## Task 8: 通用 Task Group/Card 与原生只读子会话

**Files:**
- Create: F/components/chat/task-presentation.tsx；__tests__/task-presentation.test.tsx。
- Test: Task 1 的 official-assistant-ui-compatibility.test.tsx；原 lib/agent-server/__tests__/knowledge-subagent-compatibility.test.tsx 中有效 native scope/history 断言迁入通用测试。
- 官方 Task Card文件只保持已核验 source，不把业务补进它。

**Interfaces:** 用官方类型推导 `PartComponents = NonNullable<ComponentProps<typeof MessagePrimitive.Parts>["components"]>`；`TaskGroupPresentation(props: { group: MessagePrimitive.GroupedParts.GroupPart; contentComponents?: PartComponents }): ReactElement`；`TaskCardPresentation` 接收 `ComponentProps<ToolCallMessagePartComponent>` 加可选 contentComponents。不包装消息/任务 DTO。通用 child message renderer为本文件私有，递归只走同一公开组合；MyAssistant注入可选 Text/Source/File/Image/data renderer，模块不 import 它们的业务实现。

- [x] **Step 1: 写分派/内容/scope red tests。** 普通工具不走任务卡；tool-call且 messages!==undefined、无注册toolUI/无ui://应用才按官方task条件分派。undefined与[]分开；同名/乱序/重复局部ID不串。reasoning/工具/真实source/file/image和原result可见；readonly child无编辑/发送/审批动作；相同文字的child原记录与校验后父正式结果都保留。断言：

  ```tsx
  expect(screen.getAllByTestId("original-part-call-a")).toHaveLength(1);
  expect(screen.queryByTestId("full-fallback-call-a")).not.toBeInTheDocument();
  expect(screen.getByTestId("task-result-call-a")).toHaveTextContent(validatedResult);
  ```

  test IDs只在测试 renderer中测挂载，不给生产附加任务状态标记。`without_source_enhancement_still_renders_native_transcript` 是模块隔离测试。
- [x] **Step 2: 运行 red。** `pnpm test -- --runTestsByPath src/components/chat/__tests__/task-presentation.test.tsx src/components/chat/__tests__/official-assistant-ui-compatibility.test.tsx`。
- [x] **Step 3: 实现唯一通用公开组合。** 完整Runtime组件能满足内容/动作时直接使用；固定封装缺renderer时按spec 5.3：原group.indices→PartByIndex的index/components→同一TaskCardContent。基础TaskCard读官方part的状态/args/result/timing；Task 11 的实测快任务边界改为同一根stream下官方scoped详情，调用公开消息转换与ReadonlyThreadProvider；其他adapter／既有只读记录继续使用Messages primitive。Parts显式提供真实叶子renderer，工具错误字段来自同一scoped values中对应ToolMessage。group派发后不渲染group.children第二次，不复制TaskLane分页/分组、私有NestedMessage、converter或完整消息存储。原子会话和正式task返回分别保留，不按文字相似隐藏。
- [x] **Step 4: 运行 green 并做依赖审查。** 重跑Step 2、typecheck；从本文件实际import/call查到叶子：只允许官方UI/公开接口/无业务的局部helper，不触达MyAssistant业务hooks、source-contract、KnowledgeClient/结果schema、Tauri/FastAPI。不新增task存储、phase、queue或discovery。TaskTray仍用官方Runtime版本，不为它建空壳模块。
- [x] **Step 5: 提交。** `feat: compose generic native task presentation`；旧发现/专用卡没有被改名搬入本文件。

## Task 9: 根 Run Activity、唯一装配和审批动作收口

**Files:**
- Create: F/components/chat/run-activity-presentation.tsx；__tests__/run-activity-presentation.test.tsx。
- Modify: F/components/MyAssistant.tsx、components/assistant-ui/elements/thread.aui.tsx、components/chat/approval-presentation.tsx（仅真实pending读取/动作唯一必要差异）。
- Modify/Test: F/components/__tests__/MyAssistant.test.tsx；elements/__tests__/thread.aui.test.tsx、thread-assistant-indicator.test.tsx；chat/__tests__/approval-presentation.test.tsx。

**Interfaces:** Task 8 的 PartComponents经装配传给两种组合；`RootAssistantMessage` 复用现有AssistantMessageShell；`RunActivityHost`接PropsWithChildren，放首AI前RunActivity/折叠外TaskTray与既有footer内容。`useRunActivityDisclosure()`在本文件拥有仅UI open选择，返回按Thread/branch/logicalRun键的读取/更新函数；由MyAssistant调用并经props传给Host/根renderer，不新增provider/store。原消息源由公开getExternalStoreMessages、ThreadPrimitive.MessageByIndex、PartByIndex/GroupedParts读取，不自造source converter。

具体UI接口：`RunActivityDisclosure`仅有`isOpen(identity: string): boolean`与`setOpen(identity: string, open: boolean): void`，初始false，key来自已验证Thread/branch/logicalRun身份；`RootAssistantMessage(props: {contentComponents?: PartComponents; disclosure: RunActivityDisclosure; historyReadOnly?: boolean}): ReactElement | null`；`RunActivityHost(props: PropsWithChildren<{disclosure: RunActivityDisclosure}>): ReactElement`。MyAssistant的稳定binding组件就近读取既有provider中的UI选择并传props，不在流式更新时重建槽component type、不让chat模块反importMyAssistant。新增ThreadProps.historyReadOnly与Shell可选actions节点只控制展示/动作，版本判断仍在装配层；正常根详情不包额外只读provider。

- [x] **Step 1: 写根投影/整轮提示 red tests。** `reasoning_commentary_tools_tasks_final_render_each_original_leaf_once`、`merged_sources_never_classify_by_equal_text`、`unclassified_can_move_to_history_after_authoritative_classification`、`first_ai_failure_has_no_fake_message`、`managed_missing_terminal_is_incomplete`。分段indicator=never；内部run/source data被omit；final/真实attention外部；移入不复制。用户open选择经过stream/terminal和host转移仍保持；历史无start/terminal不补耗时。
- [x] **Step 2: 写装配/审批/旧执行 red tests。** 单一Runtime/Provider；可选内容renderer显式注入；TaskTray按钮＋弹出列表在折叠外。`root_and_child_interrupt_have_one_submit_owner`先通过标准父官方resume，只读child不出现重复Allow/Deny/Continue，根工具不强套ReadonlyThreadProvider。`legacy_thread_actions_cannot_send_retry_edit_or_resume`覆盖旧已完成会话与审批会话；新Thread不误禁发，读取失败fail closed，切换后stale metadata不改变新会话。
- [x] **Step 3: 运行 red。** `pnpm test -- --runTestsByPath src/components/chat/__tests__/run-activity-presentation.test.tsx src/components/__tests__/MyAssistant.test.tsx src/components/chat/__tests__/approval-presentation.test.tsx src/components/assistant-ui/elements/__tests__/thread.aui.test.tsx src/components/assistant-ui/elements/__tests__/thread-assistant-indicator.test.tsx`。
- [x] **Step 4: 实现原 scope 根组合。** 成员只读投影就近，活动、answer/attention、未分类/内部data分开；GroupPart每个组在原message作用域过滤，非成员group-omit空fragment，不能用null触发fallback。同logicalRun仅一个RunActivity：首AI前Host承载，出现可关联AI后由最早关联的root message承载（该UI ID按当前原消息映射）；跨消息entry通过公开MessageByIndex的index/components建立原scope，它没有children回调。每entry以稳定source ID和稳定renderer配置memo化ScopedActivityEntry组件，组件内读取当次原parts/ui计算成员，不捕获旧indices/member数组或随token重建component type。其他root message不重新输出已入entry的叶子，final/attention保持原位置。合并用source集合，身份不确定内容保持外部；分段GroupedParts无slice API、无私有分组树。open存UI选择，不复制运行状态；真实根start/terminal映射官方elapsed utility，未知时间省略。TaskGroup接Task 8，普通工具接官方ToolGroup/Fallback。
- [x] **Step 5: 切换唯一装配/来源与执行门禁。** 移除MyAssistant旧WorkspaceToolCallPresentation/KnowledgeCitationTextPart/DataUI注册；配置RootAssistantMessage、TaskGroupPresentation和Task 7的可选SourceTextPart/SourceDataUI。现有ViewportFooterInteraction只做Host＋ApprovalPresentation的小组合；保留Composer/Workspace/附件/权限/分支功能位置。Root普通工具若有外部审批owner，使用公开fallback基础Root/Trigger/Args/Result/Error组合省略重复Approval；其他真实无外部owner的动作不误隐藏。不预扩namespace，实际缺口沿原approval owner最小接线。
- [x] **Step 6: 让旧执行兼容性在真实owner生效。** MyAssistant中就近的 `useThreadExecutionCompatibility(): "new" | "loading" | "compatible" | "readonly" | "error"`在根Runtime作用域读取同一公开LangChain stream.client的官方threads.get metadata，以Task 6生成GRAPH_SCHEMA_VERSION判断；不为此新开stream/业务API客户端。metadata读请求绑定真实external Thread ID并拒绝stale结果，作为server权限镜像，不持久化权威字段。装配把historyReadOnly传给Thread/Root/source增强，Thread只用通用props省略或禁用Composer、用户编辑/根retry/edit等写动作，Shell通过公开actions组合保留Copy/只读分支导航，ApprovalPresentation同样不能提交旧resume。来源旧reader只在该明确只读范围启用；正常根工具不强套ReadonlyThreadProvider。服务器Task 2仍最终拒绝，不能仅靠disabled UI。Root默认组件/槽保留现有无关布局，避免Thread→chat→Thread循环；Thread不反向导入应用组合。
- [x] **Step 7: 运行 green 并提交。** 重跑Step 3、Task 7/8 tests、typecheck；按真实part scope测唯一叶子/动作、源合并/branch、用户选择与整轮indicator。`feat: wire official activity and task presentation`。此时旧链已无新执行入口，Task 10必须马上完整退役，不留关闭flag或兼容export。

## Task 10: 旧文件/符号/配套完整退役与当前文档

**Files — Delete（本地已存在）:**
- F/components/assistant-ui/elements/chain-of-thought.aui.tsx、tool-call.tsx、tool-timeline.tsx、reasoning-panel.aui.tsx、reasoning-panel.tsx。
- F/components/chat/tool-call-presentation.tsx、knowledge-subagent-presentation.tsx、knowledge-citation-text-part.tsx、knowledge-citation-text.tsx。
- F/lib/agent-server/knowledge-subagent-discovery.ts、knowledge-research-contract.ts；B知识registry.py若Task 3已删除不重复处理。
- F/components/assistant-ui/elements/__tests__/chain-of-thought.aui.test.tsx、tool-timeline.test.tsx、reasoning-panel.aui.test.tsx、reasoning-panel.test.tsx，只有仍有效断言已移交后删除。
- F/components/chat/__tests__/tool-call-presentation.test.tsx、knowledge-subagent-presentation.test.tsx、knowledge-citation-text-part.test.tsx、knowledge-citation-text.test.tsx；F/lib/agent-server/__tests__/knowledge-research-contract.test.ts、knowledge-subagent-compatibility.test.tsx，同样先移交业务行为验收。

**Files — Modify/Test:** MyAssistant/Thread/审批中实际残留imports/mocks/selector；D/tests/e2e/{tool-activity,approval-presentation,knowledge-subagent}.spec.ts；B原knowledge fixture/测试；实际旧专属样式/配置消费者；docs/status.md、docs/development/testing.md、D/docs/{architecture,frontend-engineering,design-system}.md、B/docs/architecture.md、docs/CHANGELOG.md中实际对应位置。

**Interfaces:** 没有旧API兼容入口；后端真实knowledge_researcher/search_knowledge/KnowledgeSearchClient及业务测试名保留。仅Task 7私有历史reader解释旧知识来源数据；当前原生task/标准tool-call及官方内部group-chainOfThought不删除。

- [x] **Step 1: 核对旧行为验收已移交。** 按spec 9.4对应scope/history/安全引用/公开内容/失败/审批逐项指向Task 4–9的新测试。缺失者先补有效行为断言并验证当前替代链，再删独占旧UI测试；不删测试制造通过。
- [x] **Step 2: 删除完整旧应用链。** 清除WorkspaceToolCallPresentation、KnowledgeTaskPart、ScopedKnowledgeTaskPart、KnowledgeSubagentPresentation、findKnowledgeSubagent、旧KnowledgeTaskArgs/Outcome/AnswerGate、parseKnowledgeTaskArgs/Outcome、knowledgeAnswerGate、旧citation UI导出，以及ChainOfThoughtPhase/chainOfThoughtPresentation、ToolTimeline/StaticReasoningGroup/ReasoningPanel。toDisplayText/exceptionalLabel/WorkspaceToolStateDisclosure等只服务旧renderer者一起移除。没有GenericXxx改名、旧文件re-export、注释代码、new/v2/temp或关闭入口。
- [x] **Step 3: 做实际残留与依赖核对。** `rg -n 'WorkspaceToolCallPresentation|KnowledgeTaskPart|ScopedKnowledgeTaskPart|KnowledgeSubagentPresentation|findKnowledgeSubagent|chainOfThoughtPresentation|knowledgeAnswerGate' apps/desktop/src apps/desktop/tests apps/backend/agent-server/app`；应用活跃引用必须为零。另按旧文件名、imports/exports、aui_chain-of-thought及旧phase文案检查当前source/tests/styles/config；不能全仓删所有knowledge。逐项列出真实业务名称、私有legacy解析及历史文档引用理由，核查新通用模块的间接imports和调用，无KnowledgeClient/schema/name/Tauri绕路。typecheck/pytest确认无消费者导出/循环，手工引用检索足够，不加扫描平台。
- [x] **Step 4: 更新当前事实源。** 在上述长期文档准确写唯一Runtime、通用UI、TaskTray scope、Root标记/未确认终态、并发3范围、来源/审批唯一owner、版本切换；纠正旧ChainOfThought/Workspace fallback、StaticReasoningGroup、不存在TurnActivity已实现主张。官方文件来源记录actual registry文件/hash和固定revision对照，不能给变化的下载内容贴错revision。新plan/spec不替代当前已验证状态；历史spec/plan/Git/通过记录/消息/checkpoint不改写。
- [x] **Step 5: 运行验证与提交。** Desktop所有新/受影响focused tests与typecheck；Agent focused tests；根 `pwsh -NoProfile -File scripts/check-docs.ps1`、`git diff --check`。代码改变后执行 `graphify update .`（AST-only）；遵循ignored graph缓存策略不顺手提交它。只add实际退役/文档/测试文件，`refactor: retire specialized activity and knowledge task UI`。

## Task 11: 生产等价联合验收、回归与切换准备

**执行状态（2026-10-13 定向修复）：Task 11 未完成；浏览器问题已通过受支持的官方接口修复。原详情入口把自动附加的 part.messages 当唯一数据与打开门槛；同一消费者实测完整 values 后旧 replay 覆盖，以及快任务在首次读取前被 terminal 暂停。实际 UI 由 RootAssistantMessage/Segment 消费 TaskGroupContent，Card 展开后按官方 discovery 的真实 task ID 读取同一根 stream 的 useMessages/useValues，公开转换函数与只读 primitives 负责详情。官方 TaskTray/RunActivity、唯一 Runtime、原生 CompiledSubAgent、并发 3 和业务保护保留。无应用装配/观测的官方 ChatOpenAI + 标准 SubAgent 对照为 4 passed / 1 failed / 15 未运行；仅改官方 scoped 视图为 20 passed。无观测的生产等价完整 11 例各重复 5 次，串行两轮均 55 passed，后一轮覆盖最终小修订；标准 Desktop E2E 46 passed，browser E2E 24 passed。Agent focused 69、owner 654、full 737 passed / 49 skipped；Desktop focused 33、full 450 / 93 suites、typecheck/build 通过，lint 0 errors / 4 既有 warnings。无 SDK 改动、无消息补造；原生/live/旧运行切换及 format/无关生成检查限制见联合清单，不能用局部 green 替代。**

**Files:**
- Modify/Test: B/tests/fixtures/knowledge_subagent_agent.py、workspace_preflight_http_app.py、tests/agent/test_knowledge_subagent_fixture.py、test_subagent_concurrency.py、test_knowledge_publication.py、test_run_requests.py、test_run_activity.py；D/tests/e2e/{tool-activity,approval-presentation,knowledge-subagent}.spec.ts、jest.config.ts 的官方 ESM 测试接入。
- Modify: D/playwright.knowledge.config.ts/playwright.config.ts仅为同一标准fixture的实际接入；原知识fixture启动脚本仅必要参数，不创建通用服务管理器。
- Create: D/tests/e2e/official-assistant-ui-tauri-checklist.md，记录真实原生验收与旧版本切换证据清单，不是新执行框架。
- Modify: 对应当前status/testing/changelog的已验证结果与限制。

**Interfaces:** 标准真实root/CompiledSubAgent/task/Server stream/checkpoint；测试Probe只记录真实区间。新增非知识标准child只在原fixture/后端subagents定义和工具，不改frontend通信/识别/状态UI；可选source renderer卸下也可用。结果按fixture、浏览器、真实模型/Server、Windows Tauri四层分别报告。

- [x] **Step 1: 补齐联合 red 场景。** Server≥4同名直接委派实测峰值=3且从不>3；第4延后、后续波次继续。同名乱序/no_evidence/已处理失败/未处理图异常、取消、单/多interrupt父恢复、成功pending writes、source snapshot/ID隔离及私有清理一起走真实链。新增非知识child frontend零修改即有Card/Tray/transcript；真实公开reasoning/tools/source/file/image不丢，不要求制造保护内容或未来所有消息类型。浏览器折叠/焦点/主题/窄宽、final/attention、indicator/按钮唯一与旧只读入口覆盖。fixture不静态塞三张卡冒充并发。
- [x] **Step 2: 运行联合focused与green。** Agent：`uv run python -m pytest -q tests/agent/test_subagent_concurrency.py tests/agent/test_knowledge_publication.py tests/agent/test_run_requests.py tests/agent/test_run_activity.py tests/agent/test_knowledge_subagent_fixture.py`。Desktop：`pnpm exec playwright test --config playwright.browser.config.ts tool-activity.spec.ts approval-presentation.spec.ts`；知识真实Server fixture：`pnpm run test:e2e:knowledge`（现有脚本 KNOWLEDGE_E2E_FIXTURE=1→主config），必要单独dedicated config用 `pnpm exec playwright test --config playwright.knowledge.config.ts`；不并行抢同一端口，不重用用户服务，不伪称真实provider。2026-10-13：Agent 联合 focused 69 passed（另含 limits）；browser 全集 24 passed 覆盖本步两组；dedicated knowledge 最终 `--repeat-each=5 --max-failures=1` 为 55 passed。
- [ ] **Step 3: 完成owner回归。** Desktop依次运行 `node scripts/generate-presentation-contracts.mjs --check`、`pnpm run typecheck`、`pnpm test`、`pnpm run lint`、`pnpm run format:check`、`pnpm run build`、`pnpm run test:e2e`、`pnpm run test:e2e:browser`。Agent运行 `uv run python -m pytest -q tests/agent tests/test_langgraph_config.py tests/settings` 与 `uv run python -m pytest -q`。API本次若仅只读比较则无生产改动；如实际改了必要证据投影/检索接口，再按其AGENTS运行 unit/integration/full/ruff/mypy/uv lock --check，PG只用受控临时测试库，不写日常数据库。只重复新改动/失败所需测试。
- [ ] **Step 4: 做真实知识与原生验收。** 按现有live opt-in门禁、已有授权测试环境验证真实知识检索/Luna、私有图像及模型候选不泄漏；缺 credential/服务就报告未执行，不伪装通过。Windows `pnpm run tauri dev` 验证WebView真实渲染、console、折叠/keyboard/approval、切换/恢复、文件图片已有输出与根错误；测试合成数据与临时Thread，不改真实工程模型。build/browser不能替代该层。
- [ ] **Step 5: 准备可审查的版本切换。** 用现有Server查询列出旧active/待审批/失败待恢复及已完成Thread的schema/兼容状态，记录原版本结束/取消和私有资源清理方式。先在临时旧schema样本证明新版所有旧resume/approval/retry/edit入口阻断、旧历史可读、新Thread运行正常。实际旧运行处理与部署只在用户批准具体切换结果后执行：由原版本/原权限owner完成或取消，不在此计划的自动测试中取消用户任务。保留旧checkpoint为只读；没有证据时不静默跨版本续跑，不长期保留双链。版本代码/config切换与数据取消是不同操作。
- [ ] **Step 6: 文档/残留复查并提交验收。** 执行根doc checks与affected diff check，复核Task 10残留、全部新旧测试和current docs。真实通过/已知失败/跳过门禁分别记入现有status/testing与原生清单，`test: verify official activity and subagent migration`。存在发布安全、生产并发、原生task attachment、审批权限或旧版本准入缺口时不得称迁移完成；不给半成品放行部署。

## 完成判定、停止点与本轮验证

| Spec要求 | 本计划owner |
| --- | --- |
| §3官方registry/发布类型/Windows落盘 | Task 1，Task 8/9的真实公开组合 |
| §4/5唯一Runtime/native任务/TaskTray/内容 | Task 8/9，Task 11联合验收 |
| §5.4并发3/范围/预算、§5.5失败/state/恢复 | Task 2/3，Task 11真实区间与控制流 |
| §6根标记/来源/terminal/时长/分支 | Task 6/9，Task 11 |
| §7多来源/字段/发布、§7.4视觉保护 | Task 3/4/5/7 |
| §8审批owner与父官方恢复 | Task 2/9/11 |
| §9目录/依赖/旧名称和完整退役 | 全部Files/Interfaces，Task 10残留门禁 |
| §10/11验收/当前文档/旧版本切换 | Task 10/11 |

执行时真实门禁失败只停止依赖该能力的任务，保留可审查结果，指出公开API/权限/环境的具体缺口；不得自行改成新协议、scheduler、证据平台或平行Runtime。安装/类型、Server运行、fixture UI、真实provider和原生证据分别记载。无关已有失败不能用删断言/扩大重构解决。

编写计划时仅进行了代码/配置/源码/官方资料只读核查和文档检查，所有checkbox当时未执行；2026-10-11 已获实施授权，实际完成项按checkbox与执行验证记录判定。编写时核对的 react 0.15.26 只是候选；任务 1 已根据实际 registry 要求修正版本，不把此前 semver metadata 当兼容通过。公开MessageByIndex与Messages scope、LangChain after_agent逆序、SDK工具取消消息和Auth create_run kwargs均由本地source/type核对；具体生产接线仍按对应测试证明。

本轮实际检查：`pwsh -NoProfile -File scripts/check-docs.ps1` 通过，保留既有 status/testing 长文提示；本计划的 `git diff --cached --check` 通过。`pwsh -NoProfile -File scripts/tests/check-docs.ps1` 未通过，报 `Valid fixture exit code. Expected '0', got '1'.`；只读核查确认测试的 requiredDocuments 未包含 checker 已要求的 ADR0014/0015/0016，与 spec §12 已记录的问题一致，本轮不修改检查脚本。未运行计划中的产品类型、运行、UI 或并发测试；它们仍是待实施步骤。

## 核对资料与执行方式

官方资料：[LangChain Runtime](https://www.assistant-ui.com/docs/runtimes/langchain)、[Multi-Agent UI](https://www.assistant-ui.com/docs/tools/multi-agent)、[Run Activity](https://www.assistant-ui.com/elements/run-activity)、[Message primitives](https://www.assistant-ui.com/docs/api-reference/primitives/message)、[Deep Agents subagents](https://docs.langchain.com/oss/python/deepagents/subagents)、[HITL](https://docs.langchain.com/oss/python/deepagents/human-in-the-loop)、[LangGraph图API](https://docs.langchain.com/oss/python/langgraph/use-graph-api)、[middleware](https://docs.langchain.com/oss/python/langchain/middleware/custom)。版本敏感实现仍以spec固定source和本地/目标包类型为准，网页不替代执行证据。

已选择当前会话、当前分支逐项执行（Native / executing-plans），不使用子智能体。本链路的config、来源wire、模型发布、Scope与UI接口关联紧密；完工后由当前执行者另做整体验证/自审，不宣称存在独立 reviewer 的证据。
