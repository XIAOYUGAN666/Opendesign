# Agent Server 架构

## Workspace 身份

UI 的“项目”在 Agent 代码中统一为 Workspace。`app/workspaces/` 校验不可变 Thread binding 并调用 API；`app/workspace_runtime/` 拥有运行、恢复与 sandbox，文件同步位于其 `filesystem/`；`app/control_api/workspace_runtime.py` 注册 `/workspace-runtime`；`app/agent/params/middleware/workspace_session/` 与 `backend/lazy_workspace.py` 接入官方 middleware/backend 扩展点。Auth、Runtime Context、附件、授权和 Store 仅使用 `workspace_id` / `workspaceId`，不常驻兼容旧字段。

内部 Thread reader 接受 Auth 已写入的 `graph_schema_version` 元数据，保留严格未知字段拒绝与不可变 binding 校验；版本执行准入仍由原 Auth／`require_graph_schema_version()` 拥有，不在 Workspace DTO 复制版本策略。读取元数据成功不证明 Run、审批或工程执行成功。

Auth 的 Thread metadata、API runtime-binding 及 Workspace runtime 的 Thread/API 读取在既有 Agent app lifespan 内复用官方 `httpx.AsyncClient` 连接池；每次请求仍组装当前完整 URL、bearer、binding version 和原 timeout，执行原响应预算与校验，不缓存授权、绑定或响应。所有 loopback transport 禁用代理、重定向和 Cookie 持久化。recovery 经公开 `LangGraphClient(httpx_client)` 复用官方 SDK；连接 identity 改变时替换资源，旧资源等已有借用结束后关闭。生命周期由 `app/workspaces/http_client.py` 提供，shutdown 先停止 reconciler，再尝试关闭全部 HTTP/SDK 资源，最后释放 owner lock；无 lifespan、不同 event loop 或显式测试 transport 的调用继续拥有独立资源。此做法遵循 [HTTPX 的 client 复用与关闭接口](https://www.python-httpx.org/async/#opening-and-closing-clients)，避免逐请求同步加载证书。`app.workspace_runtime.read_timing` 的 DEBUG 日志只记录固定阶段名和耗时，不记录地址、凭据或业务内容；隔离、凭据新鲜度、构造次数和失败关闭由 `tests/agent/test_workspace_http_client_lifespan.py` 与 `tests/agent/test_workspace_runtime_http_pool.py` 验证。

官方 `Threads.get` 同时返回当前 graph values。内部绑定客户端对完整响应使用现有 checkpoint 的 8 MiB 有界预算，元数据仍单独限制 64 KiB 并严格验证；只向调用者返回 Thread 身份和绑定元数据，不复制聊天状态。聊天历史超过 64 KiB 不能被当作绑定或 sandbox 丢失；runtime bearer、精确 Thread URL 与原 Auth 范围保持不变。

开发态 checkpoint 继续由官方 Agent Server 拥有。锁定的 in-memory runtime 只在[开发安装步骤](../../../../docs/development/setup.md#agent-本地开发运行库修补)接受两行、版本和源码摘要固定的写盘登记修补；应用运行时没有第二个 saver、flush loop 或历史重建逻辑。`tests/integration/test_checkpoint_flush_registration.py` 覆盖空分片与临时 reader 登记，`test_agent_server_persistence.py` 通过官方 CLI 验证 state/history 读取后运行中落盘以及磁盘快照重启读回。测试使用独立目录和确定性 graph，不打开真实会话或工程软件，也不证明硬杀零丢失或桌面退出后恢复未完成任务。

这些测试复制自己的临时磁盘状态前，使用 `tests/support/agent_server_process.py` 的有界 barrier，等待当前 checkpoint、对应 channel values 和必要 pending writes 均写入各自分片；只发现 Thread ID 或 checkpoint header 不能证明整份快照可复制。该检查仅属于独立 fixture，不读取真实应用私有数据，也不替代重启后通过官方 state/history 接口验证完整 values、审批和授权。

项目列表可见性归 API 所有，Agent 不以 `isListed` 判断绑定或执行权限。隐藏入口不会改变 Thread metadata、checkpoint、binding version 或正在运行的任务。升级必须保持旧会话历史和授权范围；已结束的审计原始记录不全文替换。迁移流程与边界见[开发环境](../../../../docs/development/setup.md#workspace-命名升级)。

## 聊天附件边界

`app/attachments` 通过 API HTTP 访问原件和提取状态；consumer models 从 API OpenAPI 生成。上传 route 从真实 LangGraph Thread 和 runtime-binding 解析 scope，不接受 UI 自报 Workspace。

`AttachmentMiddleware` claim 官方 opaque file ID，只对 model request 副本 hydrate；checkpoint 保留 ID。模型选择、Composer references 先执行，hydrate 后进入官方 FilesystemMiddleware；附件内容不成为显式技能/插件选择。直接附件文本提取仍合计限制为 32 KiB；图片不再使用应用自定的 10 MiB budget。`media_limits.py` 按供应商、模型、HTTPS endpoint 与输入方式记录公开限制来源，未公布的字段保持 `None`，预检不替供应商补设阈值。

主 Agent 与通用子 Agent 通过 `ToolMediaMiddleware` 检查 MCP/工具返回的图片，并只投影本轮模型请求副本。GPT 的标准 ToolMessage 混合文字/图片结果由官方 `langchain-openai` 编码，DeepSeek 由模型适配按官方 Responses 合同编码为 `function_call_output` 内容数组；checkpoint 仍保留 LangChain 消息、`tool_call_id` 与原 artifact，不依赖供应商 conversation 或 `previous_response_id`。GPT-6 Luna 与 GPT-6.1 Terra 使用 `store=False` 并包含加密 reasoning 内容，以支持从本地 checkpoint 重新构建请求。

GPT 使用官方 `ChatOpenAI` 流式 Responses，启用推理时请求 `reasoning.summary="detailed"`，显式 none 不请求摘要；知识子 Agent 也使用 Responses 的 `reasoning` 对象。DeepSeek Flash/V4 Pro 由 `deepseek_responses.py` 实现官方 `BaseChatModel` 扩展点，经官方 OpenAI SDK 的 `responses.create(stream=True)` 直接消费 DeepSeek 的 `reasoning_text`、文字、工具参数及终止事件，输出 LangChain 标准 reasoning/text/tool-call chunks。同步、异步与非流式调用方均走这一条流，不再缓冲完整响应；EOF 缺少终止事件报模型错误，关闭或取消时关闭 SDK 流。checkpoint 中的标准 reasoning 内容可直接交给 assistant-ui，下一次请求再编码为 DeepSeek 原生 reasoning item。没有私有解析器覆写、site-packages patch、旧 Chat Completions 分支或回退。

核对的官方 `langchain-deepseek==1.1.1` 仍处理 Chat Completions 消息和推理字段，不能直接满足 Responses 工具图片及推理流；`langchain-openai==1.7.3` 的推理流也只处理 OpenAI 摘要事件。Agent 显式依赖官方 OpenAI SDK，保留 `langchain-core==1.7.0`。

工具执行成功但图片无效、不受所选模型支持或超出已公开图片限制时，以及模型不支持的工具 PDF，middleware 把对应模型输入媒体替换为明确失败文字，将原始 `content` 与既有 `artifact` 包进版本化 `MediaDeliveryArtifactV1`，并设置标准 `ToolMessage.status="error"`。模型可根据真实错误决定后续操作；middleware 不取消 Run、不伪造最终答案，也不重新执行已完成工具。普通工具错误继续由原工具与 LangChain error status 表达。未知供应商限制留给实际模型响应处理。

`AttachmentBackend` 是只读 `BackendProtocol`，挂在 `/attachments/`，沿用官方文件工具；读取不启动 E2B。既有授权 execute 前才复制原件到当前 generation，复制失败不执行命令。输入副本不进入 `/workspace` ChangeSet。真实模型/E2B 合成探针与原生 UI 验收分别记录。

最后核实：2026-10-30

作用域：`apps/backend/agent-server`。本文只记录当前 Agent Server 的 LangGraph 实现；目标系统形态见仓库级 [目标架构](../../../../docs/architecture/target-architecture.md)。

## 插件维护的会话导航投影

逻辑 scope 的资源结算先经官方 SDK 排除 pending/running Run，再查既有 Store 的未结 ExecutionAttempt。已知未结 attempt 直接保留引用，不重复扫描历史和构建 checkpoint 读取图；空查询不证明可释放，仍须完整官方 Run／checkpoint 终态核验，并在其后再次检查 attempt，最后执行原有 admission／epoch／资源空闲校验。查询失败或结果未知继续保留，不通过重发工程动作核实。

UI 授权的 package tools 读接口返回最多64个排序去重的 `activeThreadIds`，与预览的完整插件身份在同一个 registry 锁内核对；计算复用现有 logical scope／插件 assets 的引用事实。已关闭插件的旧 scope、正在结算的引用实际释放前仍保留。它只为现有聊天导航提供安全提示，不是新的任务索引，也不授权维护：后台执行可能没有可定位 Thread，空列表不能证明 connector 空闲。工具偏好仍由原 Agent owner 保存；未知 publication 或身份不匹配继续拒绝，不回退到旧引用。

硬安全限制使用既有 Host-authenticated `drain` 撤销后续准入；这与普通插件关闭不同。registry 按当前 Host、connector 和 generation 精确查找当前连接、已知资源和旧 logical scope 保留的同一 Attachment，并按对象去重统计在途调用。drain 不释放 scope、不取消已经派发的调用、不制造终态；后续 `admit_scope` 拒绝，原调用仍沿 ExecutionGate 与资源观察结算。旧 Host、错误 generation 或 revision 不得命中当前资源；普通配置变化继续保留旧 Run 的冻结语义。

## Composer 技能／插件引用

Frontend 通过现有 LangGraph SDK 原消息正文发送默认 directive，例如 `:skill[审查]{name=review}`、`:plugin[Rhino]{name=rhino}`。`params/middleware/factory.py` 内的 `create_composer_reference_middleware` 使用官方 async `@wrap_model_call`：读取有效 `request.messages` 中最后一条 HumanMessage 的字符串或各独立 text block；只识别 skill/plugin，不拼接不同 block、不解析 image/file part，也不回溯新一轮无引用消息之前的选择。

技能 ID 与官方本轮 `skills_metadata` 中 `/skills/<id>/SKILL.md` 的目录段关联，不按用户 label 或 frontmatter 显示名授权。模型收到读取该路径并遵循技能的指令，全文读取仍由 Deep Agents 官方 `read_file` 完成。插件 ID 经现有 registry 的 `eligible()` 与本轮不可变 `PluginToolCatalog` 的 connector/generation 交集确认，只提示本次 request 中可用且非 block 的工具；其余已授权工具不被过滤。失效引用返回安全、可操作的既有 run error，审批与执行身份检查不变。

追加提示保留已有 SystemMessage content blocks，只覆盖当次模型请求；原消息、checkpoint schema、Runtime Context 均不增加选择字段。工具循环及官方 interrupt/resume 在源 HumanMessage 仍在有效上下文时继续解析；源消息经裁剪／compaction 移除后，不臆造旧选择。默认格式不是完整 Markdown 解析器，也不能隔离失去来源信息的文本附件。确定性 graph 测试证明读取、请求提示与恢复定位，不证明真实模型必然执行所选技能／插件。

## 责任与组装

Agent Server 拥有 LangGraph graph、model run、Runtime Context、thread、checkpoint、middleware、tool selection、interrupt/resume，以及 Phase 3–5 Thread-scoped offline/online E2B lifecycle、默认权限与后台 reconciliation。`langgraph.json` 从 `app/agent/agent.py:agent` 导出 graph；`app/agent/params/assembly.py` 是 `create_deep_agent(...)` 参数的唯一聚合入口。参数 package 按官方 extension point 组装 model、tools、system prompt、middleware、skills、memory、permissions、backend、context schema 和 subagents。

Agent Server 不拥有 connector 安装、进程或工程软件连接状态。Tauri Host 统一启动 connector 并管理唯一的软件连接状态；Agent 只通过受 runtime credential 保护的 Host snapshot 获得可用插件描述，再用官方 `langchain.mcp.MCPAdapter` 与 FastMCP 4 单连接 ClientGroup 消费经过核验的 loopback Streamable HTTP endpoint。MCP Connector 拥有工程工具契约、软件适配和外部软件错误；软件连接确认不调用 Agent diagnostic route，也不因 Run 或权限状态而改变。

## Phase 4 permission boundary（已接通）

[ADR 0012](../../../../docs/architecture/adr/0012-gate-model-tools-with-action-bound-permits.md) 规定 Phase 4 的 Agent Server owner：application-global profile、每个运行冻结的 effective run context、normalized action identity、reviewer terminal result、Thread grant、single-use permit 与 execution-attempt claim。profile 只位于 `("application", "permission-profile")/current`；run-scoped effective context、pending approval、evaluation、permit、grant 与 review attempt 只位于 Thread checkpoint；execution-attempt claim 只位于 Agent Server Store。api-server 继续拥有 snapshot、lease、ChangeSet 和 apply journal，connector 继续拥有实际 tool schema 与外部 side effect。

当前实现使每个 model-visible action 依次经过 normalization、hard deny、policy、human/automatic review、checkpointed permit 和 immediate execution gate；副作用会先写 execution-attempt claim。Tauri 只能以私有 control credential 代理固定 profile routes，Frontend 只能呈现同一 authority mirror；二者都不保存 profile、grant、permit 或 Store state。2026-09-12 的 full suite、real structured reviewer 与 real Tauri acceptance 是 schema-v2 Workspace-keyed lifecycle 的历史证据；当前 schema-v3 的真实 E2B 验收范围见下文，真实 Tauri 尚未复验。

自动审查由独立、无工具权限的 structured-output reviewer 在后台完成，保留既有允许、拒绝、超时和失败策略，不自动转人工审批。reviewer 使用官方 `disable_streaming=True` 与 `nostream` tag，阻止主 graph 的 messages channel 发布 token 以及结束时的完整内部 AIMessage，同时保留正常 tracing/callbacks。审查结果只进入既有服务端 evaluation/review-attempt/permit 流程，Desktop 不展示内部审查 JSON、推理或专用审查状态卡。真实 graph 的确定性回归覆盖允许与拒绝两条分支均无公开审查消息；不等同真实模型服务验收。

## 默认权限与 Thread 执行环境

`ApplicationPermissionProfileService` 只管理新运行的默认策略。单进程 writer lock 下读取和按 `expectedRevision` 保存 Store 中的版本记录；返回契约为 `{record}`。保存不扫描租约、不创建或清理 E2B，也不关闭全局运行入口。Store 写入响应不确定时，客户端重新读取权威记录；没有独立的 process-local transition/recovery 状态。当前 writer lock 不提供跨 worker CAS。

新运行在解析工作区前冻结 profile/revision/network mode；当前运行和已暂停的审批延续原 `EffectiveRunContext`。切换为 Full Access 不会自动批准旧动作，切回 Ask/Auto 也不立即撤销正在执行的联网操作。需要立即停止时须取消对应任务并确认其停止与环境回收；默认设置的保存成功不代表已完成撤销。

`app/workspace_runtime/sandbox/` 把 Ask/Auto 映射为 offline、Full Access 映射为 online。schema-v3 mapping 按 Workspace、Thread、binding、generation、network、profile revision 和 Template fingerprint 校验。环境只在访问工作区时按需取得；姿态改变在该 Thread 下次需要环境时处理，不清理其他 Thread。online generation 结算后 kill-confirm，offline 由后台 owner 按实测保留策略回收。单实例清理失败留在该实例的 disposing/quarantined 状态并后台重试，不阻止默认设置保存或其他 Thread 的纯回答。

未配置有效 `TASK_SANDBOX_RETENTION_POLICY_JSON` 时允许按需创建，但不启用空闲保留或应用侧并发上限；后台确认安全结算后回收。2026-09-24 的真实 E2B 证据覆盖 Thread task 创建、执行与 kill-confirm，不证明当前改动后的真实审批、PostgreSQL durability 或所有 native 路径。

## 官方 HITL 与审批恢复

每次 graph factory 解析 MCP catalog 后，`ApprovalPolicyMiddleware` 为 `execute` 和本次 MCP 工具配置官方 `HumanInTheLoopMiddleware`，用公开 `when` 条件只暂停 policy 选中的动作。官方中间件拥有 `interrupt()`、有序 `approve/reject` 决定和拒绝 ToolMessage。应用不实现第二套暂停/恢复协议。

官方 HITL 默认公开工具参数。为保持安全展示边界，应用经公开 `aafter_model` hook 向它提供 AIMessage 的安全展示副本；原始 tool call 保留在 checkpoint，批准后恢复原参数。禁止 `edit/respond`；不可安全展示的动作直接拒绝。公开 envelope 使用官方 `action_requests/review_configs`，其中 `args` 是严格安全摘要。后端直接引用安装依赖的 HITL typed source；`scripts/export_approval_contract.py` 与 Desktop `generate:approval-contracts` 生成前端类型，不手写第二份契约。

Frontend 经 assistant-ui interrupt/respond hooks 提交按原序的 `{decisions:[{type:"approve"|"reject"}]}`。本对话允许另带有界 `grant_requests`，只包含本次被批准的 tool-call ID。HTTP boundary 先验证 UI bearer，再读当前 checkpoint、完整 interrupt 集合与私有 pending action，核对 action hash、Thread/Workspace/binding/profile revision 和 descriptor；服务端生成精确 grant，通过官方 `Command(update=..., resume={interrupt_id: response})` 一并提交。用户不能提供 state update、permit、grant 内容或 `goto`。普通运行 input 只接受消息，权限状态通过官方 `OmitFromInput` 隐藏并在 HTTP 边界拒绝注入。

protocol-v2 `input.respond` 在 Agent boundary 内转成官方 runs contract 并固定 `durability="sync"`；直接 runs resume 也必须明确 interrupt ID，经过同一验证。旧 `approval_required`、`interrupt_id + tool_call_id/option_id` 响应和无版本 action/grant 读取已退役。单进程 request claim 拒绝重复提交；执行前再次规范化实际工具、检查硬性禁止、精确 permit 和持久 execution-attempt claim。外部副作用结果未知时不自动重放。

审批恢复只依赖同一 Thread 的冻结上下文、当前 binding 与可选 durable task/draft；默认权限变化不参与旧审批的授权判断。E2B 可按原冻结网络策略重建，保留实例不是恢复前提。决定 body 限制 64 KiB，内部 state response 限制 8 MiB；读取失败保持拒绝。

Task overlay stage 请求同时携带当前 session 的 `leaseId` 与原任务的 `logicalRunId`：API 以明确 lease 校验 Thread／Workspace／binding 和活动状态，并将 stage 锚定到该 lease；逻辑 ID 只保持审批／草稿的任务身份。lease 的 `run_id` 是物理 Server run ID，恢复请求可产生新的物理 run，不要求其与逻辑 ID 相等，也不把它重写成逻辑 ID。`DraftReference.logical_run_id` 保留原逻辑任务，不用 lease ID 或当前物理 run 替代。

以上审批恢复还要求原逻辑配置 scope 仍存在于当前 Agent 进程。页面刷新或重新打开 Thread 不销毁该 scope；关闭 Desktop／重启 Agent 后，即使 checkpoint 仍能读取，缺失的 opaque scope 也按当前合同拒绝恢复，不重新捕获最新配置代替原授权。早期 Phase 6 的受控重启记录是当时实现的历史证据，不能替代当前 scope 边界。同步 durability 也不能证明断电时文件已落盘；生产 PostgreSQL persistence、多 worker CAS 和未知外部软件结果的恢复仍是独立门禁。

## 根运行展示注释与工具证据

`params/middleware/run_activity.py` 的 RunActivityMiddleware 只发布根运行展示事实，复用 EffectiveRunContext 的 Thread/logical identity 与实际 transport run ID，不拥有子任务生命周期。官方 before_agent step 在首 AI 前持久化无 parent 的开始记录；每条真实模型响应完成且经过内层发布校验后，以原 AI ID 关联 commentary/answer。实际待审批事项由既有 ApprovalPresentation/官方 interrupt state 展示，不从模型包装的附加 Command 猜测。官方组合器保留该附加状态更新，根标记不替代它。

每个逻辑运行一个 summary UI ID、每个原 AI 一个 source UI ID，经官方 ui_message_reducer 完整替换，不复制文字/工具/任务状态。分支引用采用首次 admitted step 的公开 Runtime.execution_info.checkpoint_id，是实际存在的执行 checkpoint，不冒充调用方选定的 fork ancestor；恢复保留该引用和开始时间、更新 transport ID。新 fork 有自己的 logical identity 和 admission checkpoint。

根 summary 的可选 `userMessageId` 由 admission 时最新真实 HumanMessage 的 ID 提供，恢复保持原 ID，供 Frontend 固定本轮运行区的位置；不接受客户端注入此展示事实。旧 summary 缺少关联时不补写历史或制造消息。

RunActivityMiddleware 排在应用 middleware 首位，LangChain 的逆序 after_agent 链确保 Workspace finish/finalize 成功后才写 complete 与确认时间。审批暂停不写终态；异常、取消、收尾失败和无法可靠持久化的 teardown 保留未确认记录，以真实 transport error/recovery 展示，不把 Runtime 自动 complete 当根终态，也不另建 tracker。耗时使用确认的 admission/terminal 墙钟时间。

Python 是根注释及 `sources` 来源展示的唯一 typed source，`scripts/export_presentation_contracts.py` 与 Desktop 生成入口导出 schema/GRAPH_SCHEMA_VERSION；source UI 关联真实最终 AI。确定性 graph 测试已覆盖首 AI 前失败、取消、正常/失败收尾、恢复与 fork；开发态 Server 的实际 stream/wait/native SSE/state/history 已核验 source association 和完整根标记。原生 UI、生产 persistence 与真实 Provider 仍是独立门禁，当前后端提交不能单独部署。

### 按调用冻结的工具展示事实

`RunActivityMiddleware` 从当前 run 冻结的 `PluginToolCatalog` 精确匹配 adapter alias，将 call ID、插件来源身份、native name 和 `title → annotations.title → native name` 作为可选 `toolDisplays` 附在完整 source record。它不反解 alias、不改 MCP schema；旧历史没有该字段仍可读。主图和 general-purpose 子图共用该注释路径。

`FileChangeMiddleware` 在原审批门禁外建立调用局部身份，不提前打开 sandbox。门禁允许后，`LazyWorkspaceBackend` 的实际 `aedit/awrite` 在同 session/generation 内按 path 串行捕获有界完整前后像，原官方 mutation 只执行一次。只读 SDK helper 拒绝符号链接、硬链接、非 UTF-8/NUL 与超限文件，核对 inode 和实际替换结果；外部写入造成证据不一致时只降级 diff，不回滚、不重放、不改变原执行状态。每像上限 256 KiB，新增展示事实序列化上限 1 MiB。

证据经权威 Pydantic 模型包装在标准 `ToolMessage.artifact`，保留 original artifact/content/status，跟随 checkpoint 回放，不把快照放进 model-facing content。Desktop 使用同一生成 schema 并匹配 Thread、logical run、branch、task、source 和 call 身份。此证据仅描述沙箱操作，不替代 Workspace ChangeSet/apply 或本机写回回执。

## Runtime Context 与 model

`AgentRuntimeContext` 是 strict schema，字段为 `model`、`reasoning_effort`、`web_access_enabled` 和 `user_time_zone`。Desktop 将合并的 Composer `runConfig.custom` 经官方 transport 发送。服务端冻结联网意图；permission profile 不属于 client-controlled context。model catalog 与模型 credentials 仍归 `app/agent/params/model/`；搜索配置归 tools owner，可填同一官方 Key。unknown model/unsupported reasoning effort 明确失败，不 silent fallback。官方协议的传输标记与经核对的 Thread 身份在 admission 边界处理，不进入应用 Context。

## Thread、checkpoint 与持久化

`app/agent/run_config.py` 统一根图执行配置：顶层 `max_concurrency=3`，约束当前主图直接委派与同一执行器的普通工具，不是累计 task 调用预算，也不是跨 Thread 或嵌套执行树的总上限。`RunRequestMiddleware` 在官方 thread runs/wait/stream 和原生 `run.start` 保存请求前规范配置；Auth 的 create_run hook 在官方持久化 kwargs 上落实同一规则，覆盖其他允许的传输入口。审批恢复改写复用此规则，保留其他 config 字段及 `durability=sync`。根图提供同值默认配置，24 次模型调用熔断继续保留。

新 Thread 的 `graph_schema_version` 由 Auth 创建 hook 写入并由官方 metadata 保存；客户端不能提交或修改它。run/resume/retry 和 checkpoint 写入在既有绑定权限读取中拒绝缺失、旧值和未知值，返回 `GRAPH_SCHEMA_VERSION_UNSUPPORTED`；历史读取及 title/archive metadata 操作仍允许，不回填旧 checkpoint。当前锁定 `langgraph-api 0.14.0` 的 `api/event_streaming.py` 提供原生 `/commands` 和 `/stream/events`，由默认启用的 `FF_V2_EVENT_STREAMING` 控制；完整来源/UI 迁移尚在进行，中间提交不能独立部署。

知识子智能体的 180 秒截止时间属于 child 私有 state，可持久化以支持标准 interrupt/resume，不进入 child output 或父图。使用绝对时间保存，调用时计算剩余时间；恢复不重新分配整段预算。真实标准 task 并发、pending writes 恢复以及 Server worker 的配置证据见 `tests/agent/test_subagent_concurrency.py`；这不证明真实模型、检索服务或原生 UI 已验收。

thread、message、run、checkpoint 的权威 state 由 LangGraph Agent Server runtime 管理，Frontend 只经 `@langchain/langgraph-sdk`/HTTP 和 assistant-ui runtime 访问。集成测试实际启动标准 LangGraph CLI，在进程停止后用相同工作目录重新启动，并验证原 thread、user message 和 deterministic answer 仍存在；持久化目录是 server-owned `.langgraph_api`。Frontend 不复制该 state，也不将 message store 写进浏览器 storage。

Runtime conversation boundary 采用官方 `@assistant-ui/react-langchain` 的 `useStreamRuntime`，由 assistant-ui 负责 thread/message/run presentation；Retry 后由 authoritative Agent Server state hydration 恢复，不自动重新提交用户消息。deterministic multi-chunk/fault/release 流程仅属于 E2E fixture，不是生产 graph 的 streaming protocol 改造。

## Phase 2 Workspace-bound Thread

`app/workspaces/thread_binding.py` 定义 `workspace_id` 与 `workspace_binding_version` 的严格 metadata contract。`app/security/auth.py` 在官方 Auth hook 中要求 UI 只能创建、搜索、读取和更新已绑定且经 api-server 重新校验为 active/available 的 Thread；Workspace 与 binding version 不可重指派。Agent 通过 `agent-internal` API route 验证 Workspace runtime binding，不直接访问 Workspace database 或 workspace path。

Phase 2 的 immutable metadata 与 authorization 继续作为 Phase 3 的 run prerequisite；binding inactive/unavailable/stale 或 metadata mismatch 均在远程资源创建前拒绝。

## Phase 3 offline Workspace execution

`open_workspace_execution()` 在 graph factory 创建图时验证 Workspace/binding、permission profile 和当前 Thread，但不创建 E2B、WorkspaceTask 或 run lease。`WorkspaceRunScope` 向 `create_deep_agent(...)` 传入一个实现官方 Deep Agents `SandboxBackendProtocol` 的预构造 backend 实例；第一次访问 Workspace 目录的文件或 shell tool 才通过 `ensure_workspace()` 打开该 Thread 的 task/lease，并创建或连接它自己的 E2B generation。`/skills`、`/memories` 等 CompositeBackend 本地挂载读取不触发 E2B。纯回答与不需要文件环境的 MCP 工具也不等待 E2B。

新 generation mapping 以 Workspace、Thread、binding、permission revision、network posture 与 Template fingerprint 校验；同一 Thread 的后续消息可以复用匹配的热实例，不同 Thread 绝不连接对方的活实例。创建使用锁定的官方 `AsyncSandbox`；已配置有效 manifest 时使用版本化 E2B Template，否则使用 SDK 默认环境及固定内部映射标识。文件/命令仍委托给官方 `langchain_e2b.AsyncE2BSandbox`。安全姿态不兼容、binding/template 改变、credential 或 owner 缺失时 fail closed；测量 policy 缺失只关闭空闲保留和应用侧并发上限。

`WorkspaceSynchronizer` 将 api-server 的 snapshot 与 Thread overlay 增量同步到 `/workspace`，只接受受限相对路径及逐项 bytes/hash；Agent 永远不接收 canonical Windows root。完成时先停稳会写入 workspace 的命令，再将安全结果 seal 到私有 overlay，由 api-server 的 ChangeSet/journal 做路径级冲突校验和本机提交。跨 Thread 改动可以并行准备，不同文件可以提交；同路径冲突保留为可导出/恢复结果。

Agent state Store 中的 schema-v3 mapping 由单一 Agent 生命周期 owner 读取与更新；启动和周期 reconciler 按精确 mapping、Thread checkpoint 与 api-server lease 分类。活动任务、未决审批草稿、未知状态和安全姿态不匹配的实例不会被误杀。正常结束的 offline 实例进入 idle，有实测 policy 时达到对应 grace 后由后台 kill，否则在下一轮安全调和时 kill；online 实例不进入 idle 保留。清理失败只影响后台重试，不延迟已持久化的任务终态。运行时只接受 schema-v3 Thread-keyed mapping；schema-v1/v2 的 model、解析、回收和旧状态别名已退役，不保留兼容读取或自动迁移。旧数据须在停止唯一 Agent owner 后按精确范围清退；不得在线改写开发态 Store，亦不得将旧实例转交新 Thread。

审批 checkpoint 使用同一 logical run/interrupt identity 引用 api-server 私有草稿；恢复前重验 Thread、Workspace binding、权限和动作身份。冻结运行上下文只接受当前 schema-v2；需要保留未提交 Workspace 更改的审批通过持久 Task draft 恢复，只读或没有文件更改的运行可以没有草稿，纯工具审批可保持惰性上下文。依赖旧租约和驻留实例的审批恢复分支已删除。实例可被回收并从 Template 重建，但已 claim 的 MCP/工程软件副作用不自动重放。control API readiness 按所选 Thread 返回 binding 与 actionable workspace conflict/recovery；没有独立沙箱恢复或清理路由，provider 生命周期细节留在 Agent 内部修复。

## Todo 状态

`create_deep_agent(...)` 默认装配官方 `TodoListMiddleware`，无需在应用 middleware 列表重复添加。`write_todos` 整体替换 `state.todos`；官方 Todo 字段为 `content` 和 `status`（`pending/in_progress/completed`）。Todo 属于 thread/checkpoint state，出现在 graph 输出 schema 中，但不作为普通消息输入字段。

Desktop 通过现有 LangChain Runtime 的 `useLangChainState("todos")` 读取当前根 graph 的状态，不重建工具参数、不汇总 subagent 的独立计划，也不保存第二份 Todo。`tests/agent/test_todos.py` 用真实官方 middleware 和确定性 model 验证工具选择、流式状态、列表替换和 checkpoint；进程重启验证沿用 integration persistence test。确定性验证不证明真实模型一定会为每条请求创建计划。

## MCP 与 approval

`app/agent/plugin_runtime/` 拥有 process-local registry、30 秒 monotonic lease、Host revision/generation、drain/in-flight 和 immutable run catalog。旧文件发现与旧 middleware 已删除。Host routes 只接受严格的 `http://127.0.0.1:<port>/mcp` 与不序列化的 generation bearer；调用不使用环境 proxy 或 redirects。首次 attachment 使用 `cache_mode="refresh"` 校验完整工具摘要，实际 run 内用 `cache_mode="use"` 重新验证；每个 connector 单独失败、单独释放连接。Agent introspection 不探测工程软件连接。

同一 Host 暂时失去续租时，普通 renew 继续拒绝过期租约。只有完整 V2 snapshot 的更高 revision、原有未撤销且未 drain 的 attachment，以及精确相同的 transport／resource，才能重新建立当前租期；V1、旧 Host、旧 revision 和改变凭据／端口／资源的等代次连接仍拒绝。恢复复用原 attachment，保留 logical scope、维护许可、blocked／required observation 及未知执行保护；重复旧 idle 序号不会刷新观察期限。该控制面恢复不重发维护或工程调用，也不表示支持关闭桌面后恢复任务。

执行观察的序号来自 connector，Host 不因采样过期或传输证明失效而伪造新序号。同 generation、同序号的状态只允许保持原值或降为 `unverifiable`；后者撤回证明，不是新的执行状态帧，不能授予维护许可或延长原观察期限。恢复 idle 必须收到更高序号的新帧，序号回退及同序号改为其他状态仍拒绝。该规则由 `tests/integration/test_plugin_maintenance_race.py` 覆盖，保留 snapshot revision／receipt 原子校验及工程未知结果保护。

工具偏好由官方 SDK Store namespace `("plugin-runtime", "tool-preferences")` 保存，正常统一插件路径以 `sourceIdentity:packageId` 和逐工具 semantic fingerprint 绑定身份；UI 经受保护 custom route 使用 disabled／ask／allow、revision 校验、单进程写锁及权威读回，不读取或迁移旧偏好作为新权限。generation、完整目录摘要、参数和偏好 revision 进入既有 action digest；审批之后仍须通过 ExecutionGate，硬限制不被普通快照或 allow 覆盖。Agent 不提供用于确认 connector 与工程软件连接的诊断路由。请求／响应契约来自 Pydantic authority，由 `scripts/export_plugin_runtime_openapi.py` 生成。

Host-only 安装 publication 与 compact snapshot 分开登记；Agent 验证固定来源、身份、目录摘要、4 MiB 原始请求界限及安全配置元数据，工具声明沿官方 MCP Tool 与现有归一化规则，内部保存脱离可变输入的已验证预览。UI 无 live connector 或业务 Key 也可读取声明和 V2 偏好；该路径不调用 MCP、不启动 connector、不生成 callable，发行签名与安装可信性仍由 Host 验证。必需 password／writeOnly 字段名属于完整配置 schema 元数据，普通值、普通 schema 和工具元数据中不得注入密钥值；缺 Key 不使普通配置对象无效。MCP 注解仅是声明提示；只读审核与具体签名声明绑定，未审核工具保守默认 ask，Rhino 三个危险泛工具默认 disabled。预览／偏好读接口与工程 callable 是不同路径；安装或读取预览均不能证明凭据有效、工程连接就绪或工程动作完成。

更新／卸载维护仍由该 registry 的逻辑引用和实际执行观察共同裁决。原请求的 begin 重试重新检查当前 fresh idle 与 scope；finish 仅接受原 grant、精确身份和实际结算，最多保留128项当前进程完成回执供丢失响应的精确重试，不重新开放许可。更新可在从未启动的 generation/resource revision 均为0且没有历史引用或观察时结算，不伪造 idle；实际旧资源卸载允许普通配置和 secret revision 落后于当前 desired 值，但 effective resource 和发行身份不得变化。发布新发行后，原发行可信元数据只在原维护上下文中保留到结算；卸载完成才移除已结算的旧观察，避免误伤重新安装的同身份资源。元数据禁用不释放旧 Run 引用或隐藏未知执行事实；这些记录不是持久任务索引，也不提供桌面关闭后的恢复。

V2 callable 的基础接点保留官方 `MCPAdapter` 上下文，用公开 `ClientGroup.list_tools` 取得一次实际声明，经公开路由核原始名称、验证完整目录摘要，再由官方 `as_langchain_tool` 转换同一批 Tool；不得在验签后再获取另一批未经完整验证的声明。原始 title、input/output schema、annotations 和 `_meta` 随同其可信声明保留，模型名称独立映射为稳定 `namespace__native`，特殊字符／超长名称使用确定性语义词干及必要哈希，注册前拒绝冲突。V2 wrapper 复制冻结偏好，只调用原官方 coroutine；实时准入仍归 registry。本地 wrapper 仅在 MCP coroutine 开始之前的状态检查／准入 context enter 失败时产生内部 `PluginAdmissionError`，现有审批中间件将其转换为标准 error ToolMessage，原 attempt 记 completed／tool_error，不能误报工程结果未知。相同错误类别在实际调用或 context exit 之后出现仍保守保留 unknown；不根据字符串类别推断未执行，不改写旧 unknown 或绕过连接门。保守的 MCP 执行错误继续传播给既有 ExecutionGate，保留 unknown claim 及防重放；interrupt／cancel 控制异常正常传播。

这些接点当前有真实 in-process／process MCP 组件测试。V2 偏好身份沿官方 MCP `Tool.name` 接受原始 Unicode、标点和长名称，仍核可信目录成员及 semantic fingerprint；V1 保留原 ASCII／128 字符限制。模型可见名称使用上述安全别名，不能把别名重新当作原始工具身份。

V2 审批动作从原逻辑 scope 的冻结 publication、工具权限、普通配置及资源 revision 生成稳定 binding；相同可信发行的 transport 重连不改变动作摘要、permit 或 claim 身份。现有 NormalizedAction 同时保留真实 live ToolIdentity 用于连接检查与审计，不能用稳定摘要伪造连接实例。原 checkpoint 的 scope、Thread 和逻辑任务必须匹配，声明漂移、实际连接失效与硬限制仍即时拒绝。MCP 风险分类从官方 annotations typed model 的字段名派生，声明摘要继续使用原 wire annotations；只读 baseline 不因字段大小写变成 unknown。真实 registry、MCPAdapter 和官方 interrupt/resume 的组件验证覆盖同任务重连及 completed／unknown claim 防重发；这不替代真实工程软件验收。

生产 Auth 准入通过 `run_scope.capture_logical_scope` 捕获逻辑配置，冻结 publication、普通值及 revision、工具选择、权限和独立 Skills 引用。当前 registry 同时冻结已开启插件的普通配置及 revision、可信插件 Skills 来源；缺 Key、软件未就绪或工具全禁用时仍可捕获静态配置与 Skills，但不生成 callable、不借用旧连接资源。config 与 EffectiveRunContext checkpoint 仅保存 server-only opaque `plugin_scope_ref`／`pluginScopeRef`；完整配置留在当前进程的 scope，不复制到 Store、公开 Runtime Context 或模型消息。新消息捕获最新配置；官方恢复解析原 checkpoint 引用，拒绝缺失、已释放或不匹配的 scope，不重新读取 latest 代替旧任务。公开 config、context、state 与 command 更新不能注入这些权威字段。

`composition.capture_scope_inputs` 已接入同一 registry 的生产资源捕获：完整 V2 安装 inventory 与当前已验证 publication 一致才准入，零插件也须收到明确的完整空 inventory，不回退到 fixture 输入。普通关闭只阻止新 scope，旧 scope 保留其实际资源；新配置未准备时不借旧资源执行。物理 factory 使用 `borrow_logical_catalog` 按冻结 descriptor、selection 和 expected digest 重开官方 MCPAdapter，在同一任务中关闭其 client context；factory finally 不释放逻辑资源或 Skills。终结复用官方 runs.get、Thread checkpoint 和当前逻辑任务的未结 execution-attempt 读回，再核 registry epoch、引用及可信 Provider 状态；读回缺失、并发新准入、审批暂停或执行未知都保留引用。

只读 inspection 的编译拓扑由 `app/agent/inspection.py` 在进程内复用，并发读取共用一次编译，失败只传给当前等待者，后续调用可重试。既有 Agent lifespan 在 readiness 前预热；失败时释放 owner lock 并取消 reconciler。该图沿用执行图 middleware 与 state schema，以空 Skills 路径、惰性 Workspace 占位及无 client 的附件端口构建，模型参数使用非凭据占位值，不读取 Provider key、不调用模型，不捕获 scope、Skills 快照、Workspace session 或工程资源。缓存只随进程／代码重载失效，不保存 Thread、checkpoint、Store 或请求配置；官方 `langgraph_api.graph.get_graph` 为每次读取复制图并注入当次 Store／checkpointer。真实执行仍逐任务装配；确定性拓扑、并发、启动清理和官方读取隔离验证见 `tests/agent/test_graph_factory_access_context.py`、`test_inspection_graph_cache.py` 与 `test_inspection_graph_startup.py`。

Host V2 diagnostic role 已连接固定只读 application-info 接点，仅能借用同一资源上当前已授予的 configure／verify operation，并消费同一在途计数；普通工具和新 scope 不能借此绕过维护。固定验证不能据 getTools 或已保存 Key 推断连接成功；超时及模糊错误保持 storedUnverified／resultUnknown，不猜认证或配额原因，不自动结束未知操作或重放 SDK 请求。真实 SDK／工程软件及完整 Desktop 联验仍需独立验证，隔离 HTTP／Graph Factory／HITL 证明不能替代这些验收。

固定验证复用同一次官方 MCP discovery 的 ClientGroup 和真实 native tool route，以公开 `call_tool(..., raise_on_error=False)` 保留标准结构化错误；普通 Agent 工具仍由官方转换器构造。返回值先按实际发现的 outputSchema 离线验证，再投影有界安全状态，不下载外部 schema。明确的六类认证／软件错误作为已结算只读结果退出原准入；缺失、矛盾、传输失败及未知结果仍要求新的安全观察，不能借正常错误丢失在途结算，也不能把异常当连接成功。该 loopback MCP 与 registry 联验不证明真实 Dlubal Key 有效。

统一插件的新增 control 类型由 `plugin_runtime/types.py` 定义；安装 publication 与 compact Host snapshot 分开，前者包含可信工具声明和配置，后者只携带运行资源及安全配置引用。配置模型由既有 datamodel-code-generator 从 Host 的 `plugin-configuration.schema.json` 导入，普通值使用同源 ordinary Schema 校验；非空 snapshot 配置须有已验证 publication，同一资源及配置 revision 的有效值必须一致，空对象也不能覆盖已保存的非空值。generation bearer 仅由明确的私有传输序列化入口输出，默认 dump/repr 隐藏，业务 API Key 不进入 Agent。生成的 JSON Schema bundle 供 typify Rust consumer 使用；针对锁定生成器的 literal/title 限制，单一 exporter 自动将 const 转为等价 singleton enum 并移除 property Schema 的泛 title，原 Pydantic/OpenAPI 约束保留。Rust 与 Desktop 消费者不能手工维护第二套字段。

typify 的原始 Deserialize 不保证 owner 的全部数值边界。Tauri 的 `agent_contract_validation.rs` 用既有官方 JSON Schema validator 在私有 encode/decode 两侧校验同源 bundle，拒绝外部 schema 读取；模型与 Schema 名称由 exporter 生成的 sealed trait 绑定，调用者不能另选 Schema。请求大小来自 Python authority 导出的 `x-body-limit`，按实际 UTF-8 字节计算。Host 配置及 secret slot revision 的 JS 安全整数上界来自 Host typed source，生成到 Python、Rust 与 TypeScript；这种结构校验仍不能替代 Agent 的 publication 上下文及真实连接校验。

publication、完整 V2 snapshot、维护和暂停任务结束已有生产 handlers；Desktop typed client 与聊天暂停任务结束入口已接线。Agent 不提供 connector 软件连接诊断路由；连接状态归 Host 与 connector。确定性生产 App／官方 Runtime 浏览器闭环已验证，不能据此宣称原生 Host 或真实工程软件已验收。snapshot 携带每个已安装资源的真实 generation 和有界 execution observation；没有已验证 decoder、状态过期或后台结果未知时维护不授予。首次无历史资源的 R0 配置维护可在严格同身份、同 Host 的首次 Key 保存或首次 R1 准备后结算原请求；该例外不解除新 R1 的未知执行保护，不把正 generation 的历史资源当作首次安装。安全凭据值始终留在 Host，不进入这些 Agent 配置与控制结构。正 generation 冷资源的配置变更可让旧 resource 不再出现在 desired inventory 中；只有同 Host 的原维护 grant 与此前已接受的正 generation／sequence 观察精确锚定，且原 `0 < resourceRevision <= configurationRevision` 时，Agent 才接受该旧资源的后续结算观察。新帧不能自行建立锚，当前逻辑 scope、in-flight、generation、sequence 及 5 秒新鲜度要求保持生效；完成原 grant 后 fallback authority 立即失效。Host 租约恢复与执行观察刷新仍是不同事实，不新增 Run 恢复系统。

Host 的完整 snapshot PUT 可能已提交而响应丢失；同一路径的 Host-only POST 只核验精确 typed payload 的提交回执，不重放 PUT、MCP discovery 或 scope 清理，也不续租或刷新 execution observation。摘要在内存中绑定私有 transport bearer，普通序列化继续隐藏它。未提交回执在同一 registry 锁内放弃该 Host 的对应 revision 及更早请求，拒绝迟到的原 PUT；有界记录满时拒绝恢复而不遗忘已有保护。Host 只在精确回执确认后采用该 revision；过期回执仅确认身份、撤回 readiness，随后从真实资源重新采样并提交更高 revision。该控制回执不授予工具执行或维护权限，不提供跨进程恢复。

审批 Respond 的 claim 继续保留防重放；中间件只从官方 durable Run 创建响应的精确相对 `Content-Location` 绑定物理 Run UUID，不使用协议命令 ID。若该 Run 被官方 SDK 精确确认 `error`、没有 pending/running Run、当前 checkpoint 与完整 interrupt 集合不变，并且所有尚无结果的动作均成功读到不存在的 ExecutionGate attempt，则可在同一 Thread guard 内进入既有 EndTask 流程。已完成 sibling 必须有 completed attempt，保留原结果；读取失败、身份不符或可能已分发的动作继续冲突／保留，不重放 Respond。该绑定随既有过期 claim 清理，不提供跨进程恢复。

正常运行期间，暂停任务结束由既有 [ApprovalResumeCoordinator](../app/security/approval_resume.py) 与 Respond、新消息准入共享 Thread guard。UI 经 [固定 route](../app/control_api/plugin_runtime.py) 提交当前 Thread、精确 checkpoint、完整 interrupt 集合和 request ID；不能提供 state patch、`as_node` 或 `goto`。server-held intent、单次 ticket 和 [请求中间件](../app/security/run_requests.py) 将本次精确更新限定到当前 Thread／checkpoint／阶段／payload，Auth 的请求标记在 finally 清除；runtime principal 仍不能任意写 state 或 supersteps。查询物理 run 仅给 runtime 明确 UUID 绑定的单 Thread search，并保留 Workspace／binding／当前 graph schema 校验，不开放全局 search。

同一 `/end` 路径的 UI-only typed GET 在现有 Thread guard 内只读既有内存意图，不创建索引、更新图或自动推进结算。`ending` 返回原完整请求供用户主动继续；未知工程结果不提供 continuation。前端在远程 Thread hydration 后一次读回，隔离迟到响应；读取失败只允许显式重读，不轮询或自动重放。结束按钮点击时通过官方 stream client 读取当前 checkpoint 和完整 interrupt 群；只有 `ended` 才委托唯一 assistant-ui Runtime 的公开 `reloadMainThread()`，恢复 Composer 与同 Thread 下一条消息。`ending` 继续保护资源及新消息准入，`externalResultUnknown` 保留核实提示；普通 Respond／RespondAll 与运行中的 Stop 保持原官方路径。

coordinator 按最新 AI 工具群和现有 gate 身份核对当前动作，历史同名 tool-call ID 不作当前完成依据。只为已证明未 dispatch 的调用生成稳定 ID 的 error ToolMessage；已完成的并行结果以原消息 ID 保留，claim 与 grant 不改写。官方 `get_state` 可以投影尚未持久化的并行完成结果；首个 `update_state` 显式保留这些既有消息，再经官方 END 更新和两次读回确认。消息核验使用官方 LangChain 转换理解等价序列化，同时保留对真实内容、参数、状态和附加元数据的核验。半成功／丢失读回保持 ending，精确原请求可继续结算；工程结果未知时停止图并保留未知事实，不伪造“未执行”回执，不自动重放。

[WorkspaceExecutionSession](../app/workspace_runtime/session.py) 复用原环境 repository／lifecycle，核对原 generation、lease、profile 和 binding 后确认环境清理，并经 [typed API client](../app/workspace_runtime/api_server_client.py) 请求 Workspace owner 放弃精确草稿；没有跨项目 import 或直接访问数据库／blob。已经打开 Task 但只读取或没有文件更改、因而没有 DraftReference 的运行，改用现有 lease GET／abort／读回：核对原 logical run、Thread、Workspace、binding、lease 与 generation，仅结算精确 interrupted lease，已 aborted 的精确重试可读回确认；不伪造草稿、不改写 completed lease，也不删除先前 overlay／stage／文件。只有严格的 owner 清理回执与既有图、attempt、Provider observation 终结条件都满足，才能释放原插件 scope。图 END、物理 run success 或 finally 均不能单独证明安全结算；中途失败继续保护引用，其他 Thread 不受影响。对应正常流程与竞争测试位于 [task-end integration](../tests/integration/test_plugin_task_end.py)；它们不能替代真实工程软件和原生 UI 验收。

运行中聊天 Stop 仍使用官方 Run cancel 的 interrupt 行为。[Auth](../app/security/auth.py) 仅接受原 UI 请求绑定的 Thread／Run 和锁定 SDK 发出的内部取消形态；runtime、rollback、伪造 query／body、任意 state 写及跨 Thread Run 均不因此获得权限。暂停审批后的结束和应用关闭后的恢复是不同能力；本流程不新增任务运行时、持久索引或桌面退出恢复。

Agent 测试区分真实 in-process／loopback MCP 组件验证、deterministic 官方 Server 流程和外部工程软件验收。声明名称回归使用从已批准 Stable 预览生成、带公开 commit／摘要来源的本地测试 fixture，不导入或读取 Provider 源码，也不将 fixture 转成 callable。实际 Tauri、RFEM 建模／计算／读回、Rhino 工程后条件以及正式发行／安装分别由 T32–T35 证据支持，检查限制见[当前状态](../../../../docs/status.md)。

`ApprovalPolicyMiddleware` 对 Deep Agents built-in file/execute、application internal action 以及启用时的 runtime MCP tool 使用同一 normalizer。`("application", "permission-profile")/current` 是唯一 profile record；旧 `("approval", "settings")` 和 tool-wide policy/grant namespace 不被 runtime 读取。human decision 只接受 server-held action batch 的 官方 `approve/reject` 和独立 `grant_requests`，而 automatic reviewer 的 denied/failed/timed-out/aborted outcome 不会降级为人工批准。旧设置迁移脚本已删除；缺失记录由权限服务初始化 Ask，不再读取旧 namespace 或迁移旧 mode/tool-wide grant。

## 参数与扩展边界

skills 和 memories 是只读 instruction resources，不是 Python callable tools；filesystem backend 禁止 Agent 修改其挂载内容。Tauri Host 以私有 runtime principal 向固定 `/skill-runtime/host-snapshot` 发布包级开关筛选后的可信技能快照；Agent 校验 generation、revision、来源、摘要及有界内容，UI 与 Host 可读取 `/skill-runtime/status`。Agent 不再维护独立技能开关。每次新 run 捕获已确认内容的不可变 `/skills/` 根，同 Thread 后续 run 刷新元数据；旧 run 保留其旧快照。本机和官方包按来源与包身份隔离在 `.plugin-sources/<sourceId>/<skillId>/`，插件来源还绑定已验证的 repository、package 和 version。逻辑 scope 终结时先关闭 Skills 根，再释放 MCP 资源；清理失败保留原 scope 和重试句柄。Agent 重启后在 Host 新快照到达前不采用旧内容。本机导入需要 Host 显式信任；技能不扩大 Provider 的 tool/approval 权限。

同名技能的显式引用按来源区分；捕获后源内容变化会使后续快照准入失败，已创建的 Run 快照保持原字节。Host runtime principal 可读取技能状态，以按 generation、revision、技能身份及摘要核对确认。旧资源与应用数据清理及真实 Tauri 验收的状态见 [当前状态](../../../../docs/status.md)。

`knowledge-researcher` 由原生 `CompiledSubAgent` 承载。外层 LangGraph 固定研究句柄、调用内层官方 `create_agent`、校验证据，必要时执行一次有界补查。内层仅暴露检索、精读和遍历三个知识工具，固定使用 GPT-6 Luna `medium` 和 Responses API。工具客户端消费 Business API 的 [生成契约](../app/agent/params/subagents/knowledge_researcher/contracts_generated.py)，scope 和父消息附件引用由实际任务调用注入。标准 task 返回 `KnowledgeContext`，其中引文来自精读结果，引用和待续读的定位符绑定经过验证的资料版本。

检索服务的已知失败使用 `KnowledgeSearchClientError(ToolException)`，由 `search_knowledge.handle_tool_error` 返回安全内容；官方 BaseTool 生成带真实 call ID、`status="error"` 的 ToolMessage 并发出 `on_tool_end`。不在工具已经发出异常事件后再由外层 middleware 补服务失败返回。原物理重试预算保留，日志仅记录允许的业务类别；Deadline middleware 只负责其期限边界。未处理 RuntimeError、interrupt 和取消继续传播。该边界不保证浏览器 scoped transcript 的所有快照均已就绪；联合验收仍检查真实工具参数和返回。

父级 `KnowledgeVisualDeliveryMiddleware` 按原生 task 调用 ID 和当前 Thread 识别 `KnowledgeContext`。父子模型在调用前通过 Business API 验证授权和证据，再从受控端点读取有界 PNG。图片仅通过官方 `request.override` 进入本次模型请求副本，原工具消息和 checkpoint 保存引用。合成请求已验证 Responses 图像序列化，图像质量及桌面业务闭环另行验收。

知识派生消息记录实际使用的 task 调用 ID。模型输入、恢复后的派生工具执行以及生成结果发布都按这些依赖重新复核。知识相关模型输出在复核完成后发布，失效输入在模型投影中替换为保留调用配对的提示。Deep Agents 会话压缩仅接收去除受限证据的投影，原会话及 checkpoint 仍保留审计历史。资料撤销或无法复核的状态由生成的 presentation contract 提供给 Desktop。

根与子图使用同一个 `RunActivityMiddleware`。标准 task 的官方 tool middleware 用调用期 ContextVar 绑定真实 call ID，finally 恢复。child facts 携带 `taskToolCallId`，root facts 由根调用记录。官方 `ui` reducer 合并必要的 child facts，Frontend 按 Thread、当前分支和 call ID 筛选。知识图的句柄、证据集合与补查计数由外层研究图管理。

Auth 保持对 `ui`、`structured_response` 和已退役保留字段 `verified_sources` 的注入拒绝，以及 checkpoint/state-write 边界保护。移除发布协议不改变 Business API DTO、权限、snapshot 或检索 gold。历史消息与 checkpoint 不迁移。

执行只维护当前 `agent-chat-20261028`：新 Thread 由 Auth 写标记，客户端不得设置或修改；run/resume/state write 不匹配当前 schema 时拒绝。没有旧版恢复或数据迁移分支，普通 metadata 编辑不更新执行状态。展示契约 exporter 仅输出当前来源和运行事实 schemas；前端不再生成版本镜像常量。开发阶段旧运行兼容／切换验收明确不适用，不修改真实用户历史或 checkpoint。

## 验证

```powershell
cd apps\backend\agent-server
uv run python -m pytest -q tests/agent tests/test_langgraph_config.py tests/settings
uv run python -m pytest -q
$env:RUN_PERMISSION_REVIEWER_LIVE_TESTS = "1" # opt-in; requires a configured reviewer credential
uv run python -m pytest -q -m live_permission_reviewer tests/live/test_permission_reviewer.py
Remove-Item Env:RUN_PERMISSION_REVIEWER_LIVE_TESTS
$env:RUN_E2B_LIVE_TESTS = "1" # 仅在 E2B_API_KEY 已存在时；会产生 hosted compute 费用
$env:RUN_E2B_ONLINE_LIVE_TESTS = "1" # Phase 5 online generation；会产生 hosted compute 费用
uv run python -m pytest -q -m "live_e2b or live_e2b_online" tests/live/test_e2b_workspace_execution.py tests/live/test_e2b_permission_gate.py tests/live/test_e2b_online_generation.py tests/live/test_task_sandbox_lifecycle.py
Remove-Item Env:RUN_E2B_ONLINE_LIVE_TESTS
Remove-Item Env:RUN_E2B_LIVE_TESTS
```

集成 persistence test 位于 `tests/integration/test_agent_server_persistence.py`。Phase 3 deterministic integration 另覆盖不同 Workspace 并发、同 Workspace race、冲突、取消/partial failure、Agent/API crash recovery、relink invalidation 与 credential/provider failure；Phase 5 deterministic/live tests 另覆盖 online creation、generation rotation、correlation discovery、版本化默认策略与 eager kill-confirm。Workspace binding、Auth、Desktop/Tauri、online E2B 与人工 native picker 边界见仓库 [测试](../../../../docs/development/testing.md)。Approval Card/user resume 已由 Phase 6 接通；MCP/RFEM production execution 仍保留各自范围与证据边界。

### 子智能体会话的持久展示投影

`params/middleware/task_sessions.py` 通过官方 `BaseStore` 保存按 Thread／logical run／tool-call ID 隔离的摘要和 native LangChain `AnyMessage` 会话。`RunActivityMiddleware` 的原生 task wrapper 记录实际开始与 complete/error/cancelled 确认时间；子图 hooks 保存任务输入、模型消息、工具调用和工具返回。GraphInterrupt 保持未确认，不冒充结束；异常与取消原样传播。每个调用的展示写入串行，不改变原生调度、审批、checkpointer 或返回结果；展示写入失败只记录安全类别，不触发工具重放。

Store 读取通过现有 Auth hook 限定为可用绑定 Thread 的摘要搜索和指定会话读取，UI 不能写入、删除或列举整个 namespace。typed source 随 presentation contract 一起生成。前端实时展示沿用 assistant-ui 官方 discovery／scoped messages／ReadonlyThreadProvider。

`tests/integration/test_subagent_process_restart.py` 真正启动、停止并重新启动本地 Agent Server，逐值验证成功、失败及取消的摘要和完整会话。测试等待一次本地 dev Store 的落盘后终止进程；它证明进程重启恢复，不证明断电 fsync 或生产 PostgreSQL。

## 内置联网读取

工具及私有配置归 tools 参数 owner，经官方 LangChain/Deep Agents 注册。冻结 web_access_enabled 与既有 web_read policy/permit/claim 独立判断；通过后才调用固定 DeepSeek Search/Fetch，不访问 Workspace、不创建 E2B，不扩大知识研究员权限。结果使用标准 ToolMessage artifact；无旧供应商 fallback。决定见 [ADR 0018](../../../../docs/architecture/adr/0018-use-gated-model-independent-web-tools.md)。

Search 默认 8 条，关闭网页正文，保留官方十个字段。长摘要随模型结果，短摘要供来源卡片。Fetch 取得可提取正文后保留完整内容；超出模型预算的结果通过当前 Thread 的 Deep Agents StateBackend 路由续读，续读不重新抓取。

## 主智能体上下文统计

`params/model/catalog.py` 提供模型上下文规格，实际请求按模型身份和输出预留得到有效输入上限。`params/middleware/tool_result_budget.py` 在正式请求前分配并行结果额度，并将超出预算的内容投影为片段与会话引用。现有摘要中间件在实际模型下按 85% 触发，保留原始会话历史。请求前的近似计数只用于工具预算和摘要触发。主模型调用返回后，`params/middleware/context_tokens.py` 读取同一条 LangChain `AIMessage.usage_metadata` 的输入、输出和总用量，经现有 LangGraph Thread 发布和恢复。压缩展示走已有活动通道。
