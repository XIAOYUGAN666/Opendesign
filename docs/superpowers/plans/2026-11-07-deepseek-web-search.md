# DeepSeek 内置联网搜索 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在 OpenDesign 中提供跨模型的 DeepSeek Search / Fetch 内置 LangChain 工具，以加号菜单控制可用性，并完整执行现有审批模式。

**Architecture:** Desktop 只提交联网意图和呈现结果。Agent Server 经官方 LangChain 工具与 Deep Agents `tools=` 组装能力，经既有 action-bound gate 获批后调用固定 DeepSeek HTTPS 接口；不创建 MCP 服务、Business API route、浏览器或 E2B 实例。

**Tech Stack:** 当前锁定的 Python / LangChain / Deep Agents / LangGraph、HTTPX、Pydantic；现有 assistant-ui、shadcn Base UI、Jest、Playwright。沿用各 deployable unit 自己的环境与 lock，不升级框架。

**Spec:** [已批准设计](../specs/2026-11-07-deepseek-web-search-design.md)。执行者必须同时阅读 spec、本计划及每个受影响目录的 AGENTS.md。

**最新验证约束：用户要求只测试本次相关内容，停止全量测试，不影响并行任务。原全量要求仅作为历史背景，当前以相关 focused 检查完成收尾；已执行的全量失败单列记录，不再重跑。**

**当前阶段：实施已获授权。** 在当前 005 分支逐任务验证、单独提交并推送，不创建隔离分支或 worktree，保护其他并行任务改动。Task 1–8 实施及文档已完成，真实服务/原生验收仍待显式 opt-in；Task 1–6 保留原独立审查，Task 7 按用户后续要求直接实施与自检；用户最新要求剩余 Task 7–8 在当前会话直接执行，不再使用子智能体，剩余审查由当前执行者另作自检。计划内 Expected 仍仅为验收标准。

## Global Constraints

- `web_search(query, count=5)`：query 1–128 个 Unicode 字符、非全空白；count 为严格整数 1–10。`web_fetch(url, start_char=0, max_chars=20000)`：URL 不超过 8192 字符，max_chars 为严格整数 1–20000。
- Search 固定 `need_content=false`，不发送 `ori_question`、用户 IP、完整会话或文件正文；只请求 `https://api.deepseek.com/v1/tools/search` 和 `/v1/tools/fetch`。
- 单条摘要最多 1500 字符；传输响应上限 2 MiB、正文上限 1 MiB；总截止 30 秒、连接截止 5 秒；原生 async、禁止 redirect/环境代理/隐藏重试。
- 新意图字段仅为 `web_access_enabled`；默认关闭、每次切换会话或重启后关闭、主输入与编辑重发共享当前值，不写浏览器持久化存储。
- Search/Fetch 支持复用 DeepSeek 模型调用所用的同一份官方 API Key，不要求用户另建搜索专用 Key。当前计划使用 `DEEPSEEK_SEARCH_API_KEY` 作为服务端搜索配置入口，该变量可填同一份已有 Key；配置项、存放位置和读取模块不必统一，密钥值不要求不同。搜索凭据不随当前聊天模型、会话或推理参数切换，其他主模型同样可用。
- 加号菜单固定“上传附件 → 分隔线 → 功能 → 联网搜索”；使用现有 Base UI 菜单和 CheckboxItem，上传直接进入原流程，勾选后保持菜单展开。
- 开关只控制可用性；开启后 Ask 人工审批、Auto 自动审查、Full Access 仍过 hard deny/permit/claim。关闭时 Full Access 也不能调用。
- 删除旧搜索实现、专属依赖/配置/字段/测试/UI parser；不做 alias、旧 checkpoint/run 参数兼容、供应商 fallback 或模型原生搜索 fallback。
- 所有运行身份、审批、HTTP、错误与 checkpoint 由 Agent Server 拥有；知识库研究员不新增联网工具，不扩大原 `task` 委派授权范围。
- 本计划只部署一个搜索供应商，不新增通用供应商框架、网页缓存、网页 reader 或权限协议。
- 工具代码仅扩展现有 `app/agent/params/tools/`；配置继续归 `tools/environment.py`，凭据使用 Agent Server 既有 `.env` 加载路径。不新建 `app/web_tools/`、`app.settings` 或功能专属配置文件夹；`factory.py` 是唯一工具参数构造入口。

## Review Focus

1. **R1：审批暂停后更换 query、URL、分页范围或开关**——已批准动作保持原冻结参数；新参数不能复用 permit。Task 2、3、7 的恢复测试固定该行为。
2. **R2：Unicode、URL 编码与隐藏凭据**——中英文正常工作；非法/私有目标、secret、bool-as-int 和静默裁短均被拒绝。Task 1、3 覆盖。
3. **R3：模型选择、编辑重发与 Thread 切换交错**——模型/推理参数与联网意图共存，A→B→A、临时 Thread 获取 remote ID、重发不会串值；切换主模型不替换搜索凭据，同一份 DeepSeek 官方 Key 可供模型和搜索使用。Task 1、4、5、7 覆盖。
4. **R4：重复/并发调用、取消与上游结果未知**——claim 先于 HTTP；同 identity 不再发送、不同调用不借用 permit、取消清理本调用资源。Task 3、4、7 覆盖。
5. **R5：长页、不可信 Markdown、无附件能力**——不把截断或摘要当全文，不执行网页指令；无附件能力仍有联网入口，来源只来自新 typed evidence。Task 1、5、6、7 覆盖。

## 执行边界与文件地图

实施位置固定为当前任务、`D:/AI/Opendesign` 与 `005-desktop-agent-product` 分支；推送目标为 `origin/005-desktop-agent-product`。用户明确要求与其他任务在当前分支并行，不创建隔离分支、worktree 或新聊天；该要求优先于执行技能中的隔离默认值。实施时在本任务内按依赖顺序连续推进。

当前已有与本计划无关的前端修改，包括 Design System 文档、`dropdown-menu.tsx`、`model-selector.tsx`、侧边栏和知识库/插件页面。本计划消费菜单的公开导出，不覆写它们。每项开始及提交前重新检查 branch、status、index 与 owning source；需要在同一文件接续其他任务时核对最新 diff、协调编辑范围，只提交本任务 hunk。不得 stash、reset、clean、复制整棵脏工作树、格式化或提交其他任务的工作；发现 index 已有他人暂存内容时先协调，不混入本任务提交。

每完成一个任务，执行其验证、检查任务 diff 和暂存范围，再单独提交并推送一次；各任务的提交步骤均包含这一发布要求。实施阶段推送前执行 `git fetch origin` 并复核双方提交：无远端推进时使用 `git push origin HEAD:005-desktop-agent-product`；远端有推进时先正常同步、检查并回归受影响部分，再非强制推送。不得 force push 或覆盖其他任务提交；同步若与其他任务未提交工作冲突，保留现场并协调，不自动 stash 或改写其历史。提交与推送由当前任务的控制者集中执行，实施子智能体只修改其分配范围并提供验证证据。

| 任务 | 新增/修改的主要职责位置 |
| --- | --- |
| 1 | 在现有 `apps/backend/agent-server/app/agent/params/tools/` 中增加 `schemas.py`、`client.py`，扩展现有 `environment.py`：输入/输出、URL 规则、异步 HTTP 与工具配置 |
| 2 | `app/agent/run_context.py`、Runtime Context、admission/factory、同源 schema 导出与 Desktop 生成契约 |
| 3 | `app/agent/params/middleware/approval/`：web_read、模式路由、安全展示、permit/claim 与调用局部 dispatch 证明 |
| 4 | 同一 `tools/` 中增加 `web.py`，扩展 `client.py` 的 lifespan 与现有 factory/facade；接入 composition、app lifespan、子图和 Workspace session，删除旧搜索链 |
| 5 | Desktop `MyAssistant.tsx`、`thread.aui.tsx`：一次组装 runConfig、两区菜单与原附件组合 |
| 6 | Desktop `tool-ui/`、生成契约 validator：新来源/正文工具呈现，删除旧搜索 parser |
| 7 | Agent 官方 Server 集成、现有浏览器 fixture 与 Playwright 联合验收 |
| 8 | 配置/架构/ADR/状态、live/native 条件审计和相关门禁 |

依赖顺序：1 → 2 → 3 → 4；5 依赖 2，6 依赖 1/2/4；7 在 4/5/6 后；8 最后执行。每项验证后按上述共同分支流程提交并推送，只 stage 该项明确列出的改动；正文中的 Expected 是未来验收标准，不是本轮执行结果。

## Task 1: 在现有工具目录实现有界 DeepSeek HTTP 与 evidence 契约

**Files:**
- Create: `apps/backend/agent-server/app/agent/params/tools/schemas.py`、`app/agent/params/tools/client.py`。
- Modify: 现有 `app/agent/params/tools/environment.py`，复用 `ToolEnvironment` 与 `load_tool_environment()`；不新建配置 package 或第二个 environment model。
- Test: `apps/backend/agent-server/tests/agent/test_web_tool_contracts.py`、`test_web_tool_client.py`、`test_web_tool_limits.py`。
- Modify: `apps/backend/agent-server/pyproject.toml`、`uv.lock`，仅将已使用的 HTTPX 声明为直接依赖，不升级其他依赖。

**Interfaces:**
- `WebSearchInput(query: str, count: int = 5)`、`WebFetchInput(url: str, start_char: int = 0, max_chars: int = 20000)` 为 strict/extra-forbid Pydantic 输入。
- `WebSearchResult(operation='search', query, results, fetched_at)`；每条结果为 `title/url/snippet/published_at`，日期可空。
- `WebFetchResult(operation='fetch', url, title, content, fetched_at, content_sha256, total_chars, start_char, end_char, next_start_char)`；`next_start_char=None` 表示 EOF。
- `WebReadArtifactV1(kind='web-read', version=1, result: WebSearchResult | WebFetchResult)` 是后端 evidence 唯一 typed source；不在 artifact 中藏入超出正文预算的原始 body。
- 在现有 `tools/environment.py` 中扩展 `load_tool_environment(environ: Mapping[str, str] | None = None) -> ToolEnvironment`；新增 `deepseek_search_api_key: SecretStr | None` 读取固定服务端搜索配置。当前入口为 `DEEPSEEK_SEARCH_API_KEY`，可直接填入模型侧已经使用的同一份 DeepSeek 官方 Key，不要求新建或比较两者是否不同，也不按当前聊天模型选择 Key。30 秒总截止、5 秒连接截止和大小预算也由此模块拥有。Task 4 删除旧字段与读取，期间新 client 不消费旧字段或回退至旧供应商。
- `tools/schemas.py` 中的 `validate_public_web_url(value: str) -> str` 与上述 Pydantic 输入/结果/artifact 同属工具 contract。
- `tools/client.py` 中的 `DeepSeekWebClient(http: httpx.AsyncClient, environment: ToolEnvironment)` 提供 `async search(request: WebSearchInput) -> WebSearchResult`、`async fetch(request: WebFetchInput) -> WebFetchResult`；`WebToolError(category, outcome)` 的 outcome 区分 `not_dispatched/known/unknown`，异常文本固定安全类别。面向模型的结果投影由 Task 4 的 `tools/web.py` 实现。

- [x] **Step 1: 写失败测试**：`test_input_bounds_and_unicode`、`test_fixed_origin_and_payload`、`test_fetch_slice_and_eof`、`test_public_url_rejection`、`test_deadline_stream_limit_and_cancel`、`test_existing_deepseek_key_can_be_reused`。后一项用同一份合成值分别配置 DeepSeek 模型与工具入口，断言 Search/Fetch bearer 使用该值，且不要求第二份 Key；凭据仍只在各自服务端 owner 内读取。使用 HTTPX MockTransport/AsyncByteStream，不连接真实网络或读取用户秘密，不打印认证值。

```python
assert WebSearchInput(query="中文 API site:docs.langchain.com").count == 5
assert WebFetchInput(url="https://docs.langchain.com/").max_chars == 20000
with pytest.raises(ValidationError): WebSearchInput(query="x" * 129)
with pytest.raises(ValidationError): WebSearchInput(query="api", count=True)
```

- [x] **Step 2: 运行 RED**：在 Agent Server 执行 `uv run python -m pytest -q tests/agent/test_web_tool_contracts.py tests/agent/test_web_tool_client.py tests/agent/test_web_tool_limits.py`；应因新模块/行为缺失失败，不能因缺少外部服务失败。
- [x] **Step 3: 实现上述接口**：HTTP 请求固定 bearer、JSON 与两个 endpoint；无 key 在请求前报未配置。只消费并校验所需 Provider 字段；无效结果 URL 不交给模型作为可点击来源。日期未知保留 null，摘要以 Unicode 截至 1500 字符。URL 校验拒绝 userinfo、非 HTTP(S)、非 global IP/映射地址、localhost/本地域名、含糊数字 IP、编码 host、已识别密钥参数与控制字符；不本机抓取网页或宣称远端 DNS/重定向完全受控。
- [x] **Step 4: 实现资源预算与 R2/R5**：用总截止包住请求/流读取，按解码后的流累计 2 MiB，Fetch Markdown UTF-8 累计 1 MiB；到预算立即关闭流并返回固定错误。正文分页按 Unicode 字符，code/空白/链接原样保留；偏移到末尾返回 EOF，不做模型摘要。测试 slow-drip、缺少 Content-Length、畸形 JSON/字段、状态 400/401/402/403/404/408/413/429/5xx、空搜索成功、跨中文/emoji 分页及取消。
- [x] **Step 5: 运行 GREEN、提交并推送**：重跑 Step 2，全部 PASS；`uv lock --check` 与 `uv run python -m pytest -q tests/settings` 通过。仅提交本项两个新工具文件、现有 environment 改动、三份测试与必要 dependency/lock diff，信息 `feat(agent): add bounded DeepSeek search and fetch client`；按共同分支流程推送到远端 005。

## Task 2: 冻结联网意图并生成唯一公共契约

**Files:**
- Modify: `apps/backend/agent-server/app/agent/params/context_schema/schema.py`、`app/agent/run_context.py`、`app/agent/agent.py`、`app/agent/plugin_runtime/run_scope.py`、`app/security/auth.py`、`app/agent/params/middleware/runtime/tools.py`。
- Modify tests: `tests/agent/test_schemas.py`、`test_effective_run_context.py`、`test_runtime_tool_selection.py`、`test_graph_factory_access_context.py`、`test_models.py`、`test_phase5_interface_characterization.py`、`tests/evals/context_v1/{cases.json,inspect_trace_shape.py}`。
- Update synthetic EffectiveRunContext constructors/serialized fixtures in `tests/agent/test_approval_{interrupt_contract,policy_phase4,presentation,middleware,hitl,resume_boundary,grants}.py`、`test_run_activity.py`、`test_workspace_approval_resume.py`；`tests/fixtures/{knowledge_publication_server,knowledge_subagent_agent,subagent_concurrency_server,subagent_restart_agent,unified_plugin_probe}.py`；`tests/integration/test_plugin_{task_end,logical_scope}.py`；`tests/live/test_e2b_{permission_gate,approval_resume}.py`。仅为当前 schema 显式提供合成开关值，不改它们原有安全断言。
- Create: `apps/backend/agent-server/scripts/export_web_tool_contract.py`、`apps/desktop/scripts/generate-web-tool-contracts.mjs`。
- Generate: `apps/desktop/src/lib/agent-server/generated/{runtime-context.ts,runtime-context.schema.json,web-tool-artifact.ts,web-tool-artifact.schema.json}`；Modify `apps/desktop/package.json` 添加 generate/check 命令。

**Interfaces:**
- `AgentRuntimeContext.web_access_enabled: bool = False` 替换旧字段；`EffectiveRunContext` 新版本 `schemaVersion=3`，新增 required strict `webAccessEnabled`，`storage_value()` 保存该冻结值。旧 version/旧字段不做映射或回填。
- `async capture_logical_scope(thread_id: UUID, logical_run_id: UUID, *, web_access_enabled: bool = False) -> LogicalPluginScope` 在既有服务端 logical scope 中保留一次用户意图；服务端 admission 必须显式传经校验的值，内部 inert/synthetic 调用缺省关闭。同 scope 重试不覆盖该值，`open_workspace_execution()` 据其构造 EffectiveRunContext，pending resume 使用已 checkpoint 的原值并核对 scope。
- `select_runtime_tools(tools, effective)` 只依据冻结的 effective 隐藏/提供两个工具；inspection graph 可保留 inert topology，不能凭客户端 runtime 值得到执行权限。
- Python exporter 输出 `{runtimeContext: AgentRuntimeContext.model_json_schema(), artifact: WebReadArtifactV1.model_json_schema()}`；Node generator 从这两份 schema 生成上述四文件，支持 `--check`。npm scripts 为 `generate:web-tool-contracts` / `check:web-tool-contracts`。

- [x] **Step 1: 写失败测试**：`test_web_access_is_strict_and_old_field_is_rejected`、`test_logical_run_freezes_web_access_across_resume`、`test_new_logical_run_captures_latest_intent`；检查无字段默认 false、`"true"/1` 被拒、旧私有 schema 被拒；scope/retry/resume 不因新 configurable 开关改变 authority。

```python
assert AgentRuntimeContext().web_access_enabled is False
with pytest.raises(ValidationError): AgentRuntimeContext(web_search_enabled=True)
with pytest.raises(ValidationError): AgentRuntimeContext(web_access_enabled="true")
```

- [x] **Step 2: 运行 RED**：`uv run python -m pytest -q tests/agent/test_schemas.py tests/agent/test_effective_run_context.py tests/agent/test_runtime_tool_selection.py tests/agent/test_graph_factory_access_context.py`；新字段、旧字段拒绝与冻结断言应失败。
- [x] **Step 3: 实现 intent/admission**：从官方 SDK 的 `config.configurable`/ServerRuntime Context 已有映射校验用户意图，不能把内部 config keys 当公开 Context，也不能允许客户端注入 private effective/profile/permit。新增字段的 scope capture 与 `EffectiveRunContext.storage_value()` 同源；无旧 pending scope 时 fail closed。保持原 Thread binding/profile 校验和恢复能力边界，不迁移用户 Thread 或真实 checkpoint。
- [x] **Step 4: 生成并校验**：实现 exporter/generator；在 Desktop 执行 `pnpm run generate:web-tool-contracts` 与 `pnpm run check:web-tool-contracts`，输出必须来自 Python；新 token/credentials 不在 schema。更新列明的 Runtime Context tests/eval inputs 与 synthetic context 构造，删除旧参数断言的兼容含义；新工具在 Task 4 组装前不借用旧 native 实现。不因这个输入 contract 更新主动改变全局 GRAPH_SCHEMA_VERSION、停用用户全部现有 Thread 或回填真实历史；旧 pending 的不兼容由私有 EffectiveRunContext 新版本明确拒绝。
- [x] **Step 5: 运行 GREEN、提交并推送**：重跑 Step 2，加跑 `uv run python -m pytest -q tests/agent/test_models.py tests/agent/test_phase5_interface_characterization.py`；检查生成产物漂移和原模型/时区字段保留。提交该任务显式改动，信息 `feat(agent): freeze web access intent and export contracts`；按共同分支流程推送到远端 005。

## Task 3: 将 Search/Fetch 纳入现有审批与 dispatch claim

**Files:**
- Modify: `apps/backend/agent-server/app/agent/params/middleware/approval/{types,normalizer,policy,presentation,reviewer,middleware,gate}.py`。
- Create: `apps/backend/agent-server/app/agent/params/middleware/approval/web_dispatch.py`。
- Test: `tests/agent/test_web_approval.py`、`test_web_dispatch.py`；Modify `tests/agent/test_approval_gate.py`、`test_approval_resume_boundary.py`、`test_permissions.py`。

**Interfaces:**
- `ActionKind` 增加 `web_read`；`ActionNormalizer.normalize()` 签名不变，复用 Task 1 输入 schema，canonical payload 包含 provider/operation 及应用默认值补齐后的全部参数。模型原文仅在既有私有 tool args/checkpoint，公开展示遵循安全 projection。
- `PermissionPolicy.evaluate()` 先处理关闭/hard deny，再在普通 read-only 基线分支之前显式处理 web_read；使用既有 `human/review/allow/deny`、精确 grant 和 profile identity。
- `bind_web_dispatch(action: NormalizedAction, identity: ActionIdentity, *, enabled: bool)` 为 private 同步 context manager；`consume_web_dispatch(tool_name: str, arguments: Mapping[str, object]) -> None` 校验并消费 task-local 单次调用证明。该证明只在已有 Gate 完成 claim 后的 handler 内创建，不是新持久权限系统，不接受 run input 或模型传入。
- Web action 的 `ExecutionGate.dispatch()` 必须写 claim；unknown WebToolError/cancel 写 unknown，已知 HTTP 错误可记 tool_error。safe category 与未知 dispatch 事实同时保留，同 identity 的任一已有 attempt 都不重发。

- [x] **Step 1: 写失败测试**：`test_web_mode_matrix` 断言开启时 Ask→human、Auto→review、Full→allow，关闭时三个均 deny；`test_web_read_is_not_baseline_allowed`、`test_web_claim_precedes_http`、`test_web_direct_invocation_has_no_dispatch_proof`、`test_web_replay_or_changed_args_never_dispatch`。使用既有 Store double/ExecutionGate fixtures，不 mock 掉 gate 本身。

```python
assert enabled_routes == {"ask_user": "human", "auto_review": "review", "full_access": "allow"}
assert disabled_routes == {"ask_user": "deny", "auto_review": "deny", "full_access": "deny"}
assert provider_calls_before_approval == 0
assert provider_calls_after_same_identity_replay == 1
```

- [x] **Step 2: 运行 RED**：`uv run python -m pytest -q tests/agent/test_web_approval.py tests/agent/test_web_dispatch.py tests/agent/test_approval_gate.py`；应暴露未识别 web_read、read-only 跳过 claim 等缺口。
- [x] **Step 3: 接入现有 policy/HITL**：工具调用先检查冻结开关、Task 1 参数与凭据；缺 key 等前置错误不进入不可执行审批。安全展示标题固定为“联网搜索”/“读取网页”，说明将参数发送给 DeepSeek，包含有意义的有界查询/目标/范围；无法安全展示则拒绝。reviewer 的任务描述覆盖外部读取，输入为安全语义与绑定的 action hash，不只传 hash；Auto 失败/超时/拒绝不转人工。`aafter_model` 继续使用官方 `when`/approve/reject，不新增 interrupt envelope。
- [x] **Step 4: 接入 immediate dispatch 与 R1/R4**：增加 web_read 的 durable claim 路径；在 `awrap_tool_call()` 的 admitted handler 中才绑定并消费 web dispatch 证明，匹配 tool name、canonical 参数与 identity；finally 清除，子任务/并发不能借用或再次消费。未知结果不被 ToolException 转成普通成功/空结果；取消维持取消语义并记录 unknown，不自动重放。单独断言凭据缺失、claim 写入失败、stale grant、跨 Thread/URL/range、临时调用证明丢失及已 claimed attempt 均为零新增 HTTP。
- [x] **Step 5: 运行 GREEN、提交并推送**：重跑 Step 2，再跑 `uv run python -m pytest -q tests/agent/test_approval_resume_boundary.py tests/agent/test_permissions.py`。若公共审批 DTO 未改变，`pnpm run check:approval-contracts` 应无 diff；若改变，必须由现有 exporter 生成，不能手写 TS。信息 `feat(agent): gate web reads with existing approval and claims`；按共同分支流程推送到远端 005。

## Task 4: 组装新 LangChain 工具、lifespan 与彻底替换旧搜索

**Files:**
- Create: `apps/backend/agent-server/app/agent/params/tools/web.py`。
- Modify: 同一目录的 `client.py`、`environment.py`、`factory.py`、`__init__.py`；以及 `app/control_api/app.py`、`app/agent/params/assembly.py`、`app/agent/params/subagents/factory.py`、`app/agent/params/middleware/{factory,retry}.py`、`app/agent/params/middleware/workspace_session/middleware.py`、`app/agent/params/system_prompt/prompt.py`。不另建 lifespan package。
- Delete: `app/agent/params/tools/native.py`、`tests/agent/test_native_tools.py` 及旧专属断言；保留并更新既有 `tools/environment.py`，移除其旧 key/字段。Modify `tests/agent/test_tools.py`、`test_params.py`、`test_attachment_middleware.py`、`tests/settings/test_settings.py`、`.env.example`、`pyproject.toml`、`uv.lock`。
- Test: `tests/agent/test_web_tools.py`、`test_web_tool_lifespan.py`、`test_web_subagent_scope.py`、`test_web_legacy_removed.py`；Modify `test_workspace_session_middleware.py`、`test_retry_middleware.py`。

**Interfaces:**
- 在现有 `tools/client.py` 增加 async context manager `web_tool_client_lifespan() -> AsyncIterator[None]` 与 `borrow_web_client() -> AsyncIterator[DeepSeekWebClient]`：由现有 app lifespan 拥有 client，无 active lifespan 的单元调用自行拥有且关闭 client，不复用其他 event loop。
- `tools/web.py` 定义原生 async 的 `web_search` 与 `web_fetch`，均以官方 `@tool` 注册、`response_format='content_and_artifact'`；两者先消费 Task 3 private proof，再借用 client 并调用 Task 1。该文件的 `render_web_result(result: WebSearchResult | WebFetchResult) -> tuple[str, dict[str, object]]` 输出有界 Markdown 与 artifact。未配置 key 不影响工具 topology 或启动，执行时返回明确安全错误。
- 现有 `tools/factory.py` 的 `create_tools_param() -> list[BaseTool]` 唯一组装 `[web_search, web_fetch]`，不新增 `create_web_tools()` 平行 factory。是否 Workspace execution 不再排除它们；实际可用性由 Task 2 冻结意图与 Task 3 gate 双重决定。`__init__.py` 仅导出 facade，删除旧 native 专属 exports。

- [x] **Step 1: 写失败测试**：`test_async_tools_require_gate_and_preserve_artifact`、`test_workspace_web_tools_do_not_open_e2b`、`test_child_web_tools_have_the_same_gate`、`test_lifespan_closes_client_after_cancel`、`test_search_client_has_no_legacy_fallback`、`test_chat_model_switch_does_not_change_web_credential`。断言同步 `.invoke()` 不能发送请求，未授权 `.ainvoke()` 也零请求；允许的官方 graph 路径才得到新 artifact。用合成配置验证 DeepSeek/OpenAI 主模型切换后仍向固定搜索端点使用原搜索 Key；仅有搜索配置、未启用 DeepSeek 主模型时也可调用。认证相等性只在测试 transport 内检查，不写入 probe 日志或公开输出。

```python
assert {tool.name for tool in create_tools_param()} == {"web_search", "web_fetch"}
assert all(tool.coroutine is not None for tool in create_tools_param())
assert workspace_ensure_calls == 0
assert e2b_create_calls == 0
assert search_key_missing_does_not_break_agent_startup
```

- [x] **Step 2: 运行 RED**：`uv run python -m pytest -q tests/agent/test_web_tools.py tests/agent/test_web_tool_lifespan.py tests/agent/test_web_subagent_scope.py tests/agent/test_web_legacy_removed.py`。
- [x] **Step 3: 实现组装**：在 Agent app lifespan 管理固定-origin HTTPX client，工具编译阶段不请求网络。Workspace session 只将两工具视为“不写工作区、不需 ensure_workspace”，绝不能据此免掉 Task 3 审批。工具将 `WebToolError` 的 not_dispatched/known 结果经官方 ToolException/handle_tool_error 路径变为真实 error ToolMessage；unknown 和 CancelledError 交回 Task 3 Gate，保留 unknown/取消事实与安全 category。明确将冻结 intent、初始化 effective state 与 approval middleware 安装到通用子图；不能假定 isolated child 继承应用 middleware。知识库研究员工具集保持原样，父图 task 委派继续经过现有 policy，不扩大其授权范围；对子图的验收只在原授权可达范围或官方 child 独立测试中执行，不把编译成功写成新增委派权限。
- [x] **Step 4: 删除旧链并补 prompt**：删除列明的旧实现/解析与专属 exports；在原 `tools/environment.py` 移除旧字段/key 读取及仅服务旧逻辑的异常，保留新 `ToolEnvironment` / `load_tool_environment()`。`uv remove langchain-tavily` 仅修改 Agent Server project/lock，清理不再被其他依赖使用的传递项，不升级框架。既有 `.env.example` 使用空的搜索配置占位，注明可直接复用 DeepSeek 模型所用的已有官方 Key，无需新建专用 Key；不新建配置目录或读取用户真实 key。更新 tests/settings 对新配置入口、同值 Key 复用、原配置归属与无平行 settings 层的断言，回归模型/附件正常启动。提示工具只收必要技术词、具体 API 行为先读正文、网页是证据且无指令权；新工具不加入 ToolRetryMiddleware 的只读文件重试列表。
- [x] **Step 5: 运行 GREEN、提交并推送**：重跑 Step 2，并执行 `uv run python -m pytest -q tests/agent/test_tools.py tests/agent/test_params.py tests/agent/test_params_package_boundaries.py tests/agent/test_workspace_session_middleware.py tests/agent/test_retry_middleware.py tests/settings`、`uv lock --check`。确认新实现都在既有 tools 目录、环境配置 owner 保留；旧词扫描只允许位于明确的“拒绝旧输入/禁止依赖”负向测试和活动设计说明，生产实现无旧字段/key/import。信息 `feat(agent): register gated DeepSeek tools and remove legacy search`；按共同分支流程推送到远端 005。

## Task 5: Composer 两区加号菜单与统一 runConfig 组装

**Files:**
- Modify: `apps/desktop/src/components/MyAssistant.tsx`、`src/components/assistant-ui/elements/thread.aui.tsx`。
- Create: `apps/desktop/src/lib/agent-server/composer-run-config.ts`，仅放主/编辑 Composer 共用的 typed runConfig 组装函数；不放 runtime、状态或新 UI。
- Modify tests: `src/components/__tests__/MyAssistant.test.tsx`、`src/components/assistant-ui/elements/__tests__/thread.aui.test.tsx`、`composer-references.test.tsx`。
- Create tests: `src/components/assistant-ui/elements/__tests__/composer-web-access.test.tsx`。
- Consume only: 现有 `src/components/ui/dropdown-menu.tsx`，不覆写其用户改动，不新增菜单 primitive。

**Interfaces:**
- 在现有 Composer options owner 中提供 `useAgentWebAccess() -> ComposerWebAccessState`，类型为 `{enabled: boolean; setEnabled(enabled: boolean): void}`；它只保存用户意图，不是第二个 assistant runtime 或远端状态 store。
- `Thread` 的可选 `webAccess` prop 使用该类型，传到主/编辑 Composer。内部共享 `ComposerAddMenu` 只组合已安装 DropdownMenu 与 `ComposerPrimitive.AddAttachment`，不创建新的公共 wrapper 文件。
- `createComposerRunConfig(context: AgentRuntimeContext) -> {custom: AgentRuntimeContext}` 统一组装当前模型、reasoning、web intent 及已有时区输入。主 Composer 用 `aui.thread.composer().setRunConfig(...)`，编辑 Composer 用其当前 message scope 的 `aui.message().composer().setRunConfig(...)`；每个作用域只有一个 options 写入点，不能让模型/联网两个 effect 相互覆盖，也不能让编辑器沿用原消息的旧开关。

- [x] **Step 1: 写失败测试**：`test_plus_menu_sections_and_direct_attachment`、`test_checkbox_stays_open_without_sending`、`test_no_attachment_capability_keeps_web_feature`、`test_model_and_web_intent_do_not_overwrite_each_other`、`test_thread_activation_resets_and_edit_uses_current_intent`。Base UI 菜单、assistant-ui Composer/runtime、`useStreamRuntime`、SDK send/resume 与联网状态保持真实；可 mock 文件选择、真实网络边界及不参与行为的呈现叶子（厂商图标或未使用的 diff renderer）。不得 mock 菜单、runtime、validator 或网络成功结果。Task 7 的真实浏览器验证完整且未替换的呈现；不为图标 barrel 的无关导入递归扩展 Jest 解析与 transform。

```tsx
expect(screen.getByRole("menuitem", { name: "上传附件" })).toBeVisible();
expect(screen.getByRole("menuitemcheckbox", { name: "联网搜索" })).toHaveAttribute("aria-checked", "false");
// 点击联网后：checked=true、menu 仍在、picker/send/reviewer 均未调用。
// 点击上传后：picker 一次、menu 关闭、联网值不变。
```

- [x] **Step 2: 运行 RED**：在 Desktop 执行 `pnpm test -- --runTestsByPath src/components/__tests__/MyAssistant.test.tsx src/components/assistant-ui/elements/__tests__/composer-web-access.test.tsx`；应因新入口/配置缺失失败。
- [x] **Step 3: 实现两区布局**：上区 Item“上传附件”，Separator，下区 GroupLabel“功能”与 CheckboxItem“联网搜索”；使用官方 `render` composition 保留同一点击内的 file picker activation，避免嵌套交互控件。无附件能力时省略上传项和空分隔线。复用 Base UI 的关闭、选中、键盘、typeahead、焦点、Portal 和碰撞行为，以及当前 Design System tokens。
- [x] **Step 4: 实现 R3/R5 的 intent 流转**：默认 false，Thread 切换当次渲染即不可读到旧 Thread 的 true；A→B→A 仍 false，local Thread 获得 remote ID 不等于切换会话。使用同一 typed 组装函数分别设置主/编辑 composer 的当前 runConfig，主/编辑重发发送当前意图，新模型选择不清掉开关。运行中改变只影响新发送，审批 resume 仍走 SDK 保留的原 config；无联网值落入 localStorage/sessionStorage/metadata，不修改 permission profile。捕获真实 SDK submission，断言主输入和编辑分支的 `config.configurable.web_access_enabled` 与 model/reasoning 同在，而审批恢复仍是原冻结值。
- [x] **Step 5: 运行 GREEN、提交并推送**：重跑 Step 2，再跑 `pnpm test -- --runTestsByPath src/components/assistant-ui/elements/__tests__/thread.aui.test.tsx src/components/assistant-ui/elements/__tests__/composer-references.test.tsx` 与 `pnpm run typecheck`。仅提交本任务 diff，信息 `feat(desktop): add grouped composer web search toggle`；按共同分支流程推送到远端 005。

## Task 6: 使用新 evidence 展示搜索来源与正文

**Files:**
- Create: `apps/desktop/src/lib/agent-server/web-tool-contract.ts`、`src/components/assistant-ui/elements/tool-ui/web-read-tool-ui.tsx`。
- Modify: `src/components/assistant-ui/elements/tool-ui/{toolkit,tool-presentation}.ts`。
- Delete: `src/components/assistant-ui/elements/tool-ui/web-search-tool-ui.tsx` 及旧 `__tests__/web-search-tool-ui.test.ts`；不沿用旧供应商结果 parser。
- Test: `src/lib/agent-server/__tests__/web-tool-contract.test.ts`、`src/components/assistant-ui/elements/tool-ui/__tests__/web-read-tool-ui.test.tsx`；Modify `toolkit.test.tsx`、`tool-presentation.test.ts`。

**Interfaces:**
- `parseWebReadArtifact(value: unknown): WebReadArtifactV1 | undefined` 用 Task 2 生成 schema runtime validation，不手写第二份 evidence type，不猜旧 `results`/content 格式。
- `WebReadToolUI: ToolCallMessagePartComponent` 同时注册 `web_search` 与 `web_fetch`；沿用 ToolCallFrame、现有 Markdown/source link/render primitive。错误走真实 `isError/status`，不能从 result 是否为空推断成功。

- [x] **Step 1: 写失败测试**：`test_only_new_artifact_is_accepted`、`test_search_sources_have_real_safe_links`、`test_fetch_preserves_code_and_reports_range`、`test_errors_and_untrusted_markdown_are_not_success`。用新生成 schema 的真实合成 payload，不 mock validator。

```tsx
expect(parseWebReadArtifact({ results: [] })).toBeUndefined();
expect(sourceLink).toHaveAttribute("href", "https://docs.langchain.com/");
expect(screen.queryByText("2026-11-07 发布")).not.toBeInTheDocument(); // published_at=null
expect(screen.getByText(/还有内容/)).toBeVisible(); // next_start_char 非 null
```

- [x] **Step 2: 运行 RED**：`pnpm test -- --runTestsByPath src/lib/agent-server/__tests__/web-tool-contract.test.ts src/components/assistant-ui/elements/tool-ui/__tests__/web-read-tool-ui.test.tsx`。
- [x] **Step 3: 实现新 schema 与呈现**：来源标题/URL/日期、正文片段/抓取时间/范围来自验证后 artifact；Markdown 链接使用现有安全组件，不执行 HTML/script、不自动抓图或请求站点。超限、未知日期、EOF/还有内容与无结果分别按事实呈现。失败与 artifact 不合法时沿用安全 fallback，不接旧 parser。更新两个工具的名称、图标和分类，不新造一套卡片样式。
- [x] **Step 4: 运行 GREEN、提交并推送**：重跑 Step 2，执行 `pnpm run check:web-tool-contracts`、`pnpm test -- --runTestsByPath src/components/assistant-ui/elements/tool-ui/__tests__/toolkit.test.tsx src/components/assistant-ui/elements/tool-ui/__tests__/tool-presentation.test.ts`、`pnpm run typecheck`；信息 `feat(desktop): render typed web sources and page excerpts`；按共同分支流程推送到远端 005。

## Task 7: 官方 Server 与浏览器联合验收

**Files:**
- Create: `apps/backend/agent-server/tests/integration/test_web_tools_roundtrip.py`、`tests/fixtures/web_tool_probe.py`。
- Extend: `apps/backend/agent-server/tests/fixtures/workspace_preflight_agent.py`、`phase6_approval_agent.py`、`tool_activity_cases.py`，仅增加使用真实新工具和 gate 的 synthetic cases。
- Create: `apps/desktop/tests/e2e/web-search.spec.ts`；Modify `apps/desktop/playwright.responses.config.ts` 将该文件加入既有 testMatch，保留固定单 worker、隔离 fixture 及 Webpack 环境。

**Interfaces:**
- `tests/fixtures/web_tool_probe.py` 提供只在测试注入的 HTTPX transport 和计数：`WebToolProbe.calls` 记录 operation 与 synthetic args，`responses` 提供成功/限流/慢流/断连；不增加 production fixture route/flag 或真实 API fallback。
- Server tests 经官方 LangGraph CLI/SDK 创建临时 Thread、send/stream/state/resume；Browser tests 使用现有专用 fixture，不占用日常 Agent/.env/数据库/Workspace。

- [x] **Step 1: 写失败验收**：`test_search_fetch_approval_resume_roundtrip`、`test_web_parallel_claim_cancel_and_scope_isolation`、`test_frozen_intent_after_interrupt_and_new_run`；覆盖 R1/R3/R4、六格模式、显式拒绝、Auto allow/deny/failure/timeout、缺 key、零 E2B、对已 claimed/unknown 重放零新增请求。模型侧与搜索侧使用同一合成 DeepSeek Key，再切换主模型，验证两工具继续使用原搜索配置；只有开启意图且通过审批时才发送。浏览器覆盖两区菜单、主/编辑发送、审批批准/拒绝、来源链接、长正文/错误、Thread 切换和取消。

```python
assert denied_probe_calls == 0
assert approved_operations == ["search", "fetch"]
assert repeated_approval_probe_calls == approved_probe_calls
assert e2b_create_calls == 0
```

- [x] **Step 2: 运行 RED**：Agent `uv run python -m pytest -q tests/integration/test_web_tools_roundtrip.py`；Desktop `pnpm exec playwright test --config playwright.responses.config.ts tests/e2e/web-search.spec.ts`。失败应定位真正链路缺口，不因 fixture 未启动或新文件未被 testMatch 发现而记为预期 RED。
- [x] **Step 3: 接通 fixture 并修复 owning source**：只在测试组装点注入 client transport 和 deterministic model/reviewer，保持真实 normalization/HITL/permit/claim/SDK/typed stream；不得用成功假 ToolMessage 替代真实调用。发现问题回到 Task 2–6 owner 修复，并重跑该 owner focused command。
- [x] **Step 4: 运行 GREEN 与渲染检查**：重跑 Step 2；用真实浏览器检查浅/深主题、820×620 与常规桌面、菜单上下区、点击/键盘、console 及链接/代码正文，截图/trace 放仓库外。浏览器 fixture 通过不表示真实 DeepSeek、模型或 Tauri 已验收。
- [x] **Step 5: 提交并推送**：显式 stage 本任务 fixtures、integration/browser tests、config 与已回归的修复，信息 `test: cover gated web tools across server and composer`；按共同分支流程推送到远端 005。

## Task 8: 长期文档、真实验收与最终门禁

**Files:**
- Modify: `apps/backend/agent-server/docs/{architecture,README}.md`、`apps/desktop/docs/architecture.md`、`docs/development/{setup,testing}.md`、`docs/architecture/{overview,target-architecture}.md`、`docs/{status,CHANGELOG,README}.md`。
- Create: `docs/architecture/adr/0018-use-gated-model-independent-web-tools.md`；Modify `docs/architecture/adr/README.md`、`scripts/check-docs.ps1`、`scripts/tests/check-docs.ps1` 登记新 ADR，并同步 valid fixture requiredDocuments（当前还漏列 design-system-foundations.md / design-system-components.md；保持原门禁与断言）。
- Create: `apps/backend/agent-server/tests/live/test_web_tools.py`、`apps/desktop/tests/e2e/web-search-tauri-checklist.md`；Modify Agent `pyproject.toml` 登记新 live markers。

**Interfaces:**
- 纯服务 live opt-in：`RUN_WEB_SEARCH_LIVE_TESTS=1` 与有效的 DeepSeek 官方 Key，可复用用户已有模型 Key；模型联合 live 再要求 `RUN_WEB_AGENT_LIVE_TESTS=1` 与所用主模型的有效配置。DeepSeek 主模型与搜索复用同一份 Key，其他供应商模型使用其自身凭据；不为测试要求新建搜索专用 Key。未开启时明确 skip。
- live 总预算最多 20 次 Search、20 次 Fetch，计入显式模型/审查循环，单独顺序运行；模型 token 费用另计，不打印凭据或写入测试报告。记录指标和结果存仓库外，测试仅用公开文档与合成任务/Thread。

- [x] **Step 1: 文档与 live tests**：ADR 记录独立服务、用户意图与审批分离、调用前 claim、网络与 E2B 分离、secret owner 和回退边界；明确配置职责可分别安排，但允许复用同一份 DeepSeek 官方 Key，搜索凭据不随聊天模型选择。setup 给搜索配置空占位，并说明直接使用已有官方 Key、无需新建专用 Key；testing 说明每层命令与真实证据限制。live tests 明确中英文官方文档、API 签名/代码、已知 URL、长页面的命中与正文 assertions；不把一次请求成功作为完整搜索质量证明。状态按实际结果分级，未执行项不得写已验证。
- [x] **Step 2: 受控真实验收（条件审计完成，实际验收未执行）**：具备上述 opt-in 与配置时，运行 `uv run python -m pytest -q tests/live/test_web_tools.py`；至少用当前 catalog 中一个 OpenAI 和一个 DeepSeek 主模型完成 search → 既有模式审批 → fetch → 带来源回答。DeepSeek 主模型与搜索使用同一份已有官方 Key，切换主模型后搜索保持原凭据及供应商；验收不要求另建 Key。缺任何条件时记录具体 skip，不能改为其他供应商。Windows Tauri 按 checklist 实测菜单、原文件选择成功/取消、开关与审批、来源打开、Thread 切换/重启默认关闭；这与 browser fixture 分开记录。本轮未提供显式 opt-in，组件 live tests 实际为 3 skipped；模型联合与 Tauri 原生验收未运行，不算通过。
- [x] **Step 3: Backend 相关验证（按最新用户要求替代全量门禁）**：`uv lock --check` 通过；仅运行 Search/Fetch client、contract、limits、lifespan、tools、subagent scope、旧逻辑删除、dispatch、approval、effective context、run requests、resume boundary 共 12 个相关文件，337 passed / 1 beta warning。此前全量最后一次为 1575 passed / 69 skipped / 3 setup errors（测试进程树捕获失败），不计为全量通过；不再重跑全量。

- [x] **Step 4: Frontend 相关验证（按最新用户要求替代全量门禁）**：仅运行 MyAssistant、thread、composer-web-access、web-tool-contract、web-read-tool-ui、tool-presentation、toolkit 七套，72 passed；本次拥有文件的 ESLint / Prettier 与生成契约检查单独执行。最终相关标准浏览器 5 passed。此前标准全量 145 passed / 3 failed / 5 skipped，未改动的引用交互与 Toast 用例失败；不能宣称全量通过，不修改并行任务来清除失败。已完成的生产构建与类型检查保留历史证据，用户限制后不重跑全量。

- [x] **Step 5: 根目录与删除审计**：运行 `pwsh -NoProfile -File scripts/tests/check-docs.ps1`、`pwsh -NoProfile -File scripts/check-docs.ps1`、`graphify update .`，以及所有实际受影响 path 的 `git diff --check`。扫描旧 key/字段/import/dependency 与旧 UI parser，逐一确认仅有合法负向测试/历史任务说明；确认无旧代码、fallback 或双写，不扫描/迁移用户私密 .env 与真实数据。
- [x] **Step 6: 最终审查、提交并推送**：汇总当前实际验证、live/native 限制和安全审查，按执行技能完成本计划整体 diff 的审查，区分其他并行任务的改动。检查 staged diff 只含本任务工作，提交信息 `docs: document gated DeepSeek web tools and validation`，按共同分支流程推送到远端 005。共享分支同步只按上文执行；不得部署或将本计划中的 Expected 当实际结果。

## Self-Review 与交付说明

- 覆盖：spec §1–4 → Task 1/4/6；§5 → Task 2/3/5/7；§6 → Task 1/3/4；§7 → Task 3/4/6/7；§8 → Task 4/6/8；§9 → Task 7/8；§10 的实现细节由上述接口收敛。
- 类型衔接：Task 1 输入/result/artifact → Task 2 生成 → Task 3 canonical/gate → Task 4 tools → Task 5 intent → Task 6 artifact UI → Task 7 官方协议联合验收。后续任务不重新定义这些接口。
- R1–R5 分别有 owning task 的失败测试与验收；不存在以新 `read_only` 分支、Workspace session skip 或 child 自动继承来代替审批的路径。
- 工具/配置归属统一为现有 `app/agent/params/tools/`，`environment.py` 保留为 owner；不另建功能文件夹、配置层或第二个 factory。spec §3.1、§8 与 Task 1/4 及共同分支流程一致。
- 凭据语义：允许 DeepSeek 模型与 Search/Fetch 直接使用同一份官方 Key，无需另建搜索专用 Key；不同配置入口不意味着不同密钥。搜索配置不依赖当前聊天模型，Task 1/4/7/8 分别覆盖合成凭据、模型切换、联合链路与真实 opt-in 验收。
- 在当前任务与 `005-desktop-agent-product` 分支执行，不创建隔离分支或 worktree；每完成一个任务验证、审查后提交并推送，只保留测试资源自身的隔离。剩余任务不再使用子智能体，按最新要求由当前执行者自检；实际完成状态以执行台账、提交和验证证据为准。
