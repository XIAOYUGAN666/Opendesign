# Agent Server 架构

## Workspace 身份

UI 的“项目”在 Agent 代码中统一为 Workspace。`app/workspaces/` 校验不可变 Thread binding 并调用 API；`app/workspace_runtime/` 拥有运行、恢复与 sandbox，文件同步位于其 `filesystem/`；`app/control_api/workspace_runtime.py` 注册 `/workspace-runtime`；`app/agent/params/middleware/workspace_session/` 与 `backend/lazy_workspace.py` 接入官方 middleware/backend 扩展点。Auth、Runtime Context、附件、授权和 Store 仅使用 `workspace_id` / `workspaceId`，不常驻兼容旧字段。

内部 Thread reader 接受 Auth 已写入的 `graph_schema_version` 元数据，保留严格未知字段拒绝与不可变 binding 校验；版本执行准入仍由原 Auth／`require_graph_schema_version()` 拥有，不在 Workspace DTO 复制版本策略。读取元数据成功不证明 Run、审批或工程执行成功。

Auth 的 Thread metadata、API runtime-binding 及 Workspace runtime 的 Thread/API 读取在既有 Agent app lifespan 内复用官方 `httpx.AsyncClient` 连接池；每次请求仍组装当前完整 URL、bearer、binding version 和原 timeout，执行原响应预算与校验，不缓存授权、绑定或响应。所有 loopback transport 禁用代理、重定向和 Cookie 持久化。recovery 经公开 `LangGraphClient(httpx_client)` 复用官方 SDK；连接 identity 改变时替换资源，旧资源等已有借用结束后关闭。生命周期由 `app/workspaces/http_client.py` 提供，shutdown 先停止 reconciler，再尝试关闭全部 HTTP/SDK 资源，最后释放 owner lock；无 lifespan、不同 event loop 或显式测试 transport 的调用继续拥有独立资源。此做法遵循 [HTTPX 的 client 复用与关闭接口](https://www.python-httpx.org/async/#opening-and-closing-clients)，避免逐请求同步加载证书。`app.workspace_runtime.read_timing` 的 DEBUG 日志只记录固定阶段名和耗时，不记录地址、凭据或业务内容；隔离、凭据新鲜度、构造次数和失败关闭由 `tests/agent/test_workspace_http_client_lifespan.py` 与 `tests/agent/test_workspace_runtime_http_pool.py` 验证。

官方 `Threads.get` 同时返回当前 graph values。内部绑定客户端对完整响应使用现有 checkpoint 的 8 MiB 有界预算，元数据仍单独限制 64 KiB 并严格验证；只向调用者返回 Thread 身份和绑定元数据，不复制聊天状态。聊天历史超过 64 KiB 不能被当作绑定或 sandbox 丢失；runtime bearer、精确 Thread URL 与原 Auth 范围保持不变。

开发态 checkpoint 继续由官方 Agent Server 拥有。锁定的 in-memory runtime 只在[开发安装步骤](../../../docs/development/setup.md#agent-本地开发运行库修补)接受两行、版本和源码摘要固定的写盘登记修补；应用运行时没有第二个 saver、flush loop 或历史重建逻辑。`tests/integration/agent/test_checkpoint_flush_registration.py` 覆盖空分片与临时 reader 登记，`test_agent_server_persistence.py` 通过官方 CLI 验证 state/history 读取后运行中落盘以及磁盘快照重启读回。测试使用独立目录和确定性 graph，不打开真实会话或工程软件，也不证明硬杀零丢失或桌面退出后恢复未完成任务。

这些测试复制自己的临时磁盘状态前，使用 `tests/support/agent_server_process.py` 的有界 barrier，等待当前 checkpoint、对应 channel values 和必要 pending writes 均写入各自分片；只发现 Thread ID 或 checkpoint header 不能证明整份快照可复制。该检查仅属于独立 fixture，不读取真实应用私有数据，也不替代重启后通过官方 state/history 接口验证完整 values、审批和授权。

项目列表可见性归 API 所有，Agent 不以 `isListed` 判断绑定或执行权限。隐藏入口不会改变 Thread metadata、checkpoint、binding version 或正在运行的任务。升级必须保持旧会话历史和授权范围；已结束的审计原始记录不全文替换。迁移流程与边界见[开发环境](../../../docs/development/setup.md#workspace-命名升级)。

## 聊天附件边界

`app/attachments` 通过 API HTTP 访问原件和提取状态；consumer models 从 API OpenAPI 生成。上传 route 从真实 LangGraph Thread 和 runtime-binding 解析 scope，不接受 UI 自报 Workspace。

`AttachmentMiddleware` claim 官方 opaque file ID，只对 model request 副本 hydrate；checkpoint 保留 ID。模型选择、Composer references 先执行，hydrate 后进入官方 FilesystemMiddleware；附件内容不成为显式技能/插件选择。直接附件文本提取仍合计限制为 32 KiB；图片不再使用应用自定的 10 MiB budget。`media_limits.py` 按供应商、模型、HTTPS endpoint 与输入方式记录公开限制来源，未公布的字段保持 `None`，预检不替供应商补设阈值。

主 Agent 与通用子 Agent 通过 `ToolMediaMiddleware` 检查 MCP/工具返回的图片，并只投影本轮模型请求副本。GPT 的标准 ToolMessage 混合文字/图片结果由官方 `langchain-openai` 编码，DeepSeek 由模型适配按官方 Responses 合同编码为 `function_call_output` 内容数组；checkpoint 仍保留 LangChain 消息、`tool_call_id` 与原 artifact，不依赖供应商 conversation 或 `previous_response_id`。GPT-6 Luna 与 GPT-6.1 Terra 使用 `store=False` 并包含加密 reasoning 内容，以支持从本地 checkpoint 重新构建请求。

GPT 使用官方 `ChatOpenAI` 流式 Responses，启用推理时请求 `reasoning.summary="detailed"`，显式 none 不请求摘要；知识子 Agent 也使用 Responses 的 `reasoning` 对象。DeepSeek Flash/V4 Pro 由 `deepseek_responses.py` 实现官方 `BaseChatModel` 扩展点，经官方 OpenAI SDK 的 `responses.create(stream=True)` 直接消费 DeepSeek 的 `reasoning_text`、文字、工具参数及终止事件，输出 LangChain 标准 reasoning/text/tool-call chunks。同步、异步与非流式调用方均走这一条流，不再缓冲完整响应；EOF 缺少终止事件报模型错误，关闭或取消时关闭 SDK 流。checkpoint 中的标准 reasoning 内容可直接交给 assistant-ui，下一次请求再编码为 DeepSeek 原生 reasoning item。没有私有解析器覆写、site-packages patch、旧 Chat Completions 分支或回退。

GPT Responses 的 MCP 工具定义显式关闭提供方的严格模式，让可选参数保留可省略语义。Agent Server 仍按发现的工具 Schema 校验派发参数，并沿用原有审批与契约指纹。

核对的官方 `langchain-deepseek==1.1.1` 仍处理 Chat Completions 消息和推理字段，不能直接满足 Responses 工具图片及推理流；`langchain-openai==1.7.3` 的推理流也只处理 OpenAI 摘要事件。Agent 显式依赖官方 OpenAI SDK，保留 `langchain-core==1.7.0`。

工具执行成功但图片无效、不受所选模型支持或超出已公开图片限制时，以及模型不支持的工具 PDF，middleware 把对应模型输入媒体替换为明确失败文字，将原始 `content` 与既有 `artifact` 包进版本化 `MediaDeliveryArtifactV1`，并设置标准 `ToolMessage.status="error"`。模型可根据真实错误决定后续操作；middleware 不取消 Run、不伪造最终答案，也不重新执行已完成工具。普通工具错误继续由原工具与 LangChain error status 表达。未知供应商限制留给实际模型响应处理。

`AttachmentBackend` 是只读 `BackendProtocol`，挂在 `/attachments/`，沿用官方文件工具；读取不启动 E2B。既有授权 execute 前才复制原件到当前 generation，复制失败不执行命令。输入副本不进入 `/workspace` ChangeSet。真实模型/E2B 合成探针与原生 UI 验收分别记录。

最后核实：2026-10-30

作用域：`apps/backend`。本文只记录当前 Agent Server 的 LangGraph 实现；目标系统形态见仓库级 [目标架构](../../../docs/architecture/target-architecture.md)。

## 插件管理与会话
Agent Server 通过 [管理 HTTP](../src/interfaces/langgraph/routes/plugin_management/__init__.py) 接受插件页面的安装、配置和授权请求。更新、卸载和选装版本直接启动。现有 Run 在派发前重新核对工具合同。

官方制品下载的临时文件归安装操作所有。手动继续和网络回退从实际文件长度请求后续字节。普通请求和直连都遇到可重试的网络故障时，Agent Server 按环境网络设置请求有界字节范围，并逐段核对范围、长度和制品总长。需要重下时，管理 HTTP 发布重新下载状态。退出操作移除临时文件，完整制品通过签名目录中的 SHA-256 校验后才解包并进入安装阶段。

## Composer 技能／插件引用

Frontend 通过现有 LangGraph SDK 原消息正文发送默认 directive，例如 `:skill[审查]{name=review}`、`:plugin[Rhino]{name=rhino}`。`params/middleware/factory.py` 内的 `create_composer_reference_middleware` 使用官方 async `@wrap_model_call`：读取有效 `request.messages` 中最后一条 HumanMessage 的字符串或各独立 text block；只识别 skill/plugin，不拼接不同 block、不解析 image/file part，也不回溯新一轮无引用消息之前的选择。

技能 ID 与官方本轮 `skills_metadata` 中 `/skills/<id>/SKILL.md` 的目录段关联，不按用户 label 或 frontmatter 显示名授权。模型收到读取该路径并遵循技能的指令，全文读取仍由 Deep Agents 官方 `read_file` 完成。插件 ID 经现有 registry 的 `eligible()` 与本轮不可变 `PluginToolCatalog` 的 connector/generation 交集确认，只提示本次 request 中可用且非 block 的工具；其余已授权工具不被过滤。失效引用返回安全、可操作的既有 run error，审批与执行身份检查不变。

随包技能可在签名 `SKILL.md` 的 `metadata.display-name` 声明显示名，插件详情和 `/` 菜单复用该名称。稳定技能 ID 与挂载路径仍取签名文件夹名。没有显示名的包使用原技能名。

随包角色由 `extensions.ai.opendesign.desktop.agents` 声明版本和签名 Markdown 清单。安装与运行均校验包内路径、摘要、角色字段和同包连接器引用。插件详情通过管理 HTTP 读取简介、模型策略、指令与工具声明，角色启停沿用插件偏好的版本控制。角色定义和资格随主 Run 装配，实际工具按安装身份、连接器和工具名与本轮目录取交集。

追加提示保留已有 SystemMessage content blocks，只覆盖当次模型请求；原消息、checkpoint schema、Runtime Context 均不增加选择字段。工具循环及官方 interrupt/resume 在源 HumanMessage 仍在有效上下文时继续解析；源消息经裁剪／compaction 移除后，不臆造旧选择。默认格式不是完整 Markdown 解析器，也不能隔离失去来源信息的文本附件。确定性 graph 测试证明读取、请求提示与恢复定位，不证明真实模型必然执行所选技能／插件。

## 责任与组装

Agent Server 拥有 LangGraph graph、model run、Runtime Context、thread、checkpoint、middleware、tool selection、interrupt/resume，以及 Phase 3–5 Thread-scoped offline/online E2B lifecycle、默认权限与后台 reconciliation。`langgraph.json` 从 `app/agent/agent.py:agent` 导出 graph；`app/agent/params/assembly.py` 是 `create_deep_agent(...)` 参数的唯一聚合入口。参数 package 按官方 extension point 组装 model、tools、system prompt、middleware、skills、memory、permissions、backend、context schema 和 subagents。

Agent Server 拥有市场、插件安装、设置、普通启用偏好和 Thread 生命周期内的 MCP；连接器拥有软件协议和工具合同。

## Phase 4 permission boundary（已接通）

[ADR 0012](../../../docs/architecture/adr/0012-gate-model-tools-with-action-bound-permits.md) 规定 Phase 4 的 Agent Server owner：application-global profile、每个运行冻结的 effective run context、normalized action identity、reviewer terminal result、Thread grant、single-use permit 与 execution-attempt claim。profile 只位于 `("application", "permission-profile")/current`；run-scoped effective context、pending approval、evaluation、permit、grant 与 review attempt 只位于 Thread checkpoint；execution-attempt claim 只位于 Agent Server Store。api-server 继续拥有 snapshot、lease、ChangeSet 和 apply journal，connector 继续拥有实际 tool schema 与外部 side effect。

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

## 主动提问

项目主会话可调用 `request_user_input` 等待下一步所需的回答。需要保留项目更改时先封存当前 Task draft，再用 LangGraph `interrupt` 发布题目。`input.respond` 绑定当前 interrupt、Thread 与原逻辑运行，并恢复已冻结的上下文。LangGraph 重新进入同一个等待工具返回答案，结果与原调用 ID 一起写入 checkpoint。同步答题使用独立问题契约和提交校验，权限审批继续使用原有 decisions 与 grants。 [工具入口](../src/agent/tools/user_input.py) · [恢复编排](../src/interfaces/langgraph/approval_resume.py)

支持同轮补充输入的 GPT 主会话也可以调用 `request_user_input_async`。工具用 LangGraph UI 状态发布题目后继续执行。答题经现有同轮提交入口绑定已发布的题目和当前逻辑运行。Agent Server 对提交去重，按运行采样边界接收答案，确认 LangGraph checkpoint 后移除待答卡片。 [同轮提交](../src/interfaces/langgraph/routes/thread_execution.py) · [Codex 异步工具参考](https://github.com/openai/codex/blob/936ac6dbe6139a0b41a2c99a9dbeb77210c5efb7/codex-rs/core/src/tools/handlers/request_user_input_async.rs)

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

主 Agent 可通过通用异步委派工具启动插件角色或内置知识研究员。子图独立持有 Thread 和 Run，当前实现按父 Thread 限制四个同时打开的任务，子图本身没有委派工具。Tauri 的开发 Agent Server 使用八个官方 worker，让父图等待时子图可以独立执行。知识研究预算仍由研究子图管理，配置见[知识检索](#知识检索与原文证据)。

通用委派沿用 [Codex 的按任务等待](https://github.com/openai/codex/blob/06f334aa4b053023c5b4199dde0ba9c004d64820/codex-rs/core/src/tools/handlers/multi_agents/wait.rs)思路。父图通过 [LangGraph SDK 的 `runs.join`](https://reference.langchain.com/python/langgraph-sdk/_async/runs/RunsClient/join) 在限定时间内等待指定子 Run 结束或暂停。等待不占用任务锁，超时后可以继续等同一个任务。返回前重新读取任务及实际 Run 状态。列举任务时同步开放任务的状态，领取交付仍通过检查或等待工具。明确选择多个角色时，主 Agent 分别给出委派范围，并按实际依赖安排顺序。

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

签名包声明本机 stdio 或远程 HTTPS Server。Agent Server 在后台准备每个 Thread 的连接，并按当前连接发布 MCP 目录。Run 冻结配置版本、允许参与的 Server 和 Skill 内容。模型每一步读取该范围内当前启用的工具；首步为仍在启动且无缓存的 Server 提供共享短宽限，显式 `@插件` 使本轮有界等待所选包中启用的 Server。

合格的本机连接可在 Agent Server 进程内复用最近成功发现的工具定义。缓存保留发现所需的描述和 schema，与 MCP 会话和审批分开；更新、授权变化和 `notifications/tools/list_changed` 会使相关目录失效。慢启动且无缓存时，模型可调用内部只读发现工具有界等待所选 Server，再在下一步获取实时工具。发现操作只使用初始化和 `tools/list`。

Rhino 与 Dlubal RFEM 的本机 stdio 工具调用可等待回执 120 秒，供原生软件读写文件或求解。MCP 会话和目录发现保留 30 秒读取期限。超过调用期限后按各连接器的回执和实际软件状态核对执行结果。

启动插件角色时，父图有界等待该角色声明的启用连接器，以实时发现结果冻结该子任务的工具名及契约指纹。子线程按这份清单启动和刷新 MCP 连接。父线程仍按本轮插件范围发现工具。工具派发和审批恢复继续按同一运行身份核验实际契约。

Agent Server 在生成审批前从实时连接确认模型选中的工具、参数合同和风险。每次调用单独固定安装身份、连接代次、目录版本、原始参数和审批身份。恢复与派发继续使用原调用；发现合同、连接或有效启停状态已变化时返回工具错误。主 Agent 与通用子 Agent 使用同一目录与审批机制。会话关闭后按订阅和 Run 生命周期回收连接；`/mcp` 查询当前 Thread 的实际状态。

签名包声明的普通设置由 Agent Server 校验和保存。启动本机 stdio 连接或运行插件连接诊断时，Agent Server 将当前设置投影为 `PLUGIN_CONFIGURATION` JSON。凭据继续由签名槽位通过独立入口提供。

保存普通插件配置后，Thread Session Pool 保留已建连的活动 Run 及审批所用连接。该 Run 结束后，后续运行才使用新配置创建连接。旧连接已经断开时不会切换到新配置继续原 Run。撤销凭据、禁用连接器或替换安装仍分别沿现有授权和安装检查即时生效。

MCP 失败的文本块和已声明的错误字段经脱敏后写入同一次调用的 `ToolMessage.artifact`。网络工具保留 HTTP 状态和可公开的响应说明，命令工具保留退出码和沙箱输出。模型侧 `content` 使用分类码，UI 从版本化 artifact 读取原文。已确认的工具错误可结算为失败，派发后断连或回执写入失败保留执行结果未知及已获诊断。

已安装的 RFEM 签名包使用 120 秒 MCP 工具调用预算，初始化仍使用独立的 15 秒预算。RFEM 执行错误保留已返回的状态和有效执行 UUID，供原执行查询。派发后超时沿用结果未知处理，并保留调用方已提供的有效执行 UUID 供查询。

主会话审批继续使用官方 interrupt/resume、执行 journal 和 checkpoint。进程内保持原 Run scope，重启后主会话原审批失效。结束任务通过 `/threads/{threadId}/execution/end` 查询或提交现有协调意图。
## 参数与扩展边界

Skills 作为官方签名插件包的一部分安装。Run 按准入时的启用偏好构造只读技能快照，关闭 Run 时释放。Agent Server 在启动时解析配置的绝对状态目录，进程锁与插件存储共享解析后的路径，避免启动器传入的父目录段占用 Windows 路径长度预算。

同名技能的显式引用按来源区分；捕获后源内容变化会使后续快照准入失败，已创建的 Run 快照保持原字节。Host runtime principal 可读取技能状态，以按 generation、revision、技能身份及摘要核对确认。旧资源与应用数据清理及真实 Tauri 验收的状态见 [当前状态](../../../docs/status.md)。

### 知识检索与原文证据

`knowledge-researcher` 通过 `start_knowledge_task` 启动独立 LangGraph 子线程。`wait_knowledge_task` 和 `check_knowledge_task` 读取结构化交付及分页，`cancel_knowledge_task` 取消本会话的指定知识任务。委派定义知识交付范围。本轮用户原话用于帮助调查和合成解析指代及约束范围。交付复核只读取委派、已交付内容及证据。外层研究节点打开发布快照，内层用 LangChain `create_agent` 注册正文、精确定位、编译产物导航和精读工具。每次任务查所有已发布知识库，兼容向量配置共用查询向量。调查模型按角色配置或父会话选择，候选筛选模型在可用时使用 GPT-6 Luna `high`。

知识子任务先走 [RAGFlow Chat 的正文检索与生成顺序](https://github.com/infiniflow/ragflow/blob/db1cd5929a7885a3074547791f5ecc4d2f891739/internal/service/chat_pipeline.go#L667-L764)。`before_agent` 在当前发布范围并行召回关键词和向量候选，批量精读已命中的原文，由无检索工具的模型生成带引用的候选交付。发布修订、引用、数值和委派覆盖全部核验后即可交付。首批原文不足时，原有 LangChain `create_agent` 按委派继续调查。编译产物可在调查中作为导航和查证工具。候选草稿及原文只在预取和核验时传给模型。

正文检索与知识界面诊断共用 Qdrant 官方 Python SDK。BM25 和语义召回默认以 Qdrant RRF 融合，独立重排由 `KNOWLEDGE_RERANK_MODEL` 显式启用。Agent Server 读取 `KNOWLEDGE_QDRANT_URL`、`KNOWLEDGE_QDRANT_READ_KEY` 和 `KNOWLEDGE_DASHSCOPE_API_KEY`，通过 Business API 的[生成契约](../src/agent/subagents/knowledge_researcher/contracts_generated.py)取得发布范围并回读同版原文。

表值引用优先展示包含数值的原始行。精读直接使用 Business API 在同一次正文返回中提供的原表范围与物理页。数值行唯一落在一个原表范围时，引用采用该表的原始块和页。整表交付及定位不唯一的引用沿用实际覆盖的分块位置。交付复核读取已校验正文，以免把短引用摘录误判为原文缺失。

按表号精读时先匹配原文件名。若缺少版次限定且精确定位未命中，关键词召回允许在当前发布范围内查找带版次的文件名，随后核对表号和候选文档。候选出现多版时保留定位缺口。

模型的正文搜索候选携带精读标识和位置标签，精读时取回区域坐标并校验同版来源。精读未解析出图注的 PDF 图块时，同版原页图像提供图块之外的题注和上下文。主任务可直接使用已核验的引用锚点。子图的 `knowledge_task_timing` 记录总耗时、调用次数和各阶段累计耗时，用于区分模型、检索与原文读取的成本。

正文工具默认返回每个查询的前三个候选供精读。扩大召回时保留前三个，其余候选按各自查询在一次工具调用内批量判断。相同发布快照、范围、参数和查询复用成功的召回，并行批次重叠的查询只执行一次。给出原页、条款或切块锚点的事项可以直接批量精读，图像与整页按同版引用交给视觉模型。只提供引句和起点时按引句长度形成核验范围，定位不符时回读同一切块。单条无效范围单独返回，其他同批原文继续处理。

调查模型读取完整引句、来源标识和位置标签。目录和搜索候选在模型侧保留章节、页范围和可精读锚点，同一请求中的重复候选只列标识，完整工具结果保留在会话中。重叠的精读核验发布状态后复用同版原文，模型请求内重复出现的切块以证据标识引用。图号按同页图块定位，图题和标注由原图核对。同版图块和整页都可读时，大图块按预算向模型提供上下重叠的原始像素局部，整页提供图题和上下文。仅返回文字的视觉请求明确标记 `text_only`。主模型的回传预算按实际交给它的事实、引句、位置标签、冲突、缺口和待取回事项计算。完整修订、原页区域和定位记录保存在原生任务中，供发布状态复核和侧栏打开原件使用。

给出文档和图号但未知图页时，先从同版中引用该图号的正文找候选页，再回读候选页的原图块。表号定位先查已发布定位字段，再在给定文档和原页的范围内按表名做词法召回并精读原文。查询时可在已知页号或条号的范围内解析省略扩展名的文档名。主模型收到证据标识、引用文字和出处。文档、修订及切块标识由原生任务保存，用于服务端复核与原件跳转。

调查最多 120 轮、50 万实际 token 和 15 分钟，最终交付最多再用 90 秒。同轮独立工具经原生 ToolNode 并行。同一证据可支持多项结论。结构化草稿通过来源校验后，对照原委派检查数值、条件、表格和其他交付缺项。缺项用 [RAGFlow Chat 的原文收尾路径](https://github.com/infiniflow/ragflow/blob/db1cd5929a7885a3074547791f5ecc4d2f891739/internal/agentic_rag/agent.go#L1215-L1243) 处理，由无检索工具的模型用已核验原文整理一次，并保留覆盖更好的结果。调查模型报错、耗尽预算或没有产出草稿时，也可用同一交付整理路径。完整原文事项可同时携带已核验数值和原文。结构化交付前再次复核发布状态并报告缺口。

研究 checkpoint 保留完整 `KnowledgeDelivery`，父 Agent 初次收到按预算投影的事实、引用和待取回事项。完整原文按内容登记一次，相关结论共用原文标识。父 Agent 可用 `check_knowledge_task` 对当前 Thread 的同一已完成知识任务按事项或偏移读取剩余结果，父模型请求按原任务关联和 Business API 当前发布状态核验每页引用，重复出现的原文沿用同一标识。任务记录保存委派和追加的输入消息、Run 标识以及子 Agent 交付复核摘要，按当前 dispatch 拦截迟到复核事件。父 Agent 首次领取一次运行的结果时记录领取时间和回答消息标识。只读子会话合并正式 checkpoint 和当轮消息进度，原件和块定位来自核验过的来源。引用复用沿用 [RAGFlow Chat 的证据登记](https://github.com/infiniflow/ragflow/blob/db1cd5929a7885a3074547791f5ecc4d2f891739/internal/agentic_rag/evidence_registry.go)，由现有 LangGraph 消息、Store、checkpoint 和证据复核接口实现。

父级 `KnowledgeVisualDeliveryMiddleware` 按原生 task 调用 ID 和当前 Thread 识别 `KnowledgeContext`。父子模型在调用前通过 Business API 验证授权和证据，再从受控端点读取有界 PNG。图片仅通过官方 `request.override` 进入本次模型请求副本，原工具消息和 checkpoint 保存引用。合成请求已验证 Responses 图像序列化，图像质量及桌面业务闭环另行验收。

知识派生消息记录实际使用的 task 调用 ID。模型输入、恢复后的派生工具执行以及生成结果发布都按这些依赖重新复核。同一工具批次中的并发调用共享尚在进行的同依赖复核，之后重新检查。定位批次的复核请求各有 25 秒上限，一次依赖检查的总上限为 30 秒。证据撤销和暂时无法复核都会阻止派生工具执行，并保留工具名及对应原因。知识相关模型输出在复核完成后发布，失效输入在模型投影中替换为保留调用配对的提示。Deep Agents 会话压缩仅接收去除受限证据的投影，原会话及 checkpoint 仍保留审计历史。资料撤销或无法复核的状态由生成的 presentation contract 提供给 Desktop。

根与子图使用同一个 `RunActivityMiddleware`。标准 task 的官方 tool middleware 用调用期 ContextVar 绑定真实 call ID，finally 恢复。child facts 携带 `taskToolCallId`，root facts 由根调用记录。官方 `ui` reducer 合并必要的 child facts，Frontend 按 Thread、当前分支和 call ID 筛选。知识图的句柄、证据集合与补查计数由外层研究图管理。

Auth 拒绝通过客户端写入 `ui`、`structured_response`、`full_knowledge_delivery` 和已退役字段 `verified_sources`，并保护 checkpoint/state-write 边界。历史消息与 checkpoint 保留原有内容。

执行只维护当前 `agent-chat-20261028`：新 Thread 由 Auth 写标记，客户端不得设置或修改；run/resume/state write 不匹配当前 schema 时拒绝。没有旧版恢复或数据迁移分支，普通 metadata 编辑不更新执行状态。展示契约 exporter 仅输出当前来源和运行事实 schemas；前端不再生成版本镜像常量。开发阶段旧运行兼容／切换验收明确不适用，不修改真实用户历史或 checkpoint。

## 验证

```powershell
cd apps\backend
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

集成 persistence test 位于 `tests/integration/agent/test_agent_server_persistence.py`。Phase 3 deterministic integration 另覆盖不同 Workspace 并发、同 Workspace race、冲突、取消/partial failure、Agent/API crash recovery、relink invalidation 与 credential/provider failure；Phase 5 deterministic/live tests 另覆盖 online creation、generation rotation、correlation discovery、版本化默认策略与 eager kill-confirm。Workspace binding、Auth、Desktop/Tauri、online E2B 与人工 native picker 边界见仓库 [测试](../../../docs/development/testing.md)。Approval Card/user resume 已由 Phase 6 接通；MCP/RFEM production execution 仍保留各自范围与证据边界。

### 通用协作运行契约

Agent Server 用 SQLite 协调库登记团队、规范路径、逻辑轮、消息与准入顺序。LangGraph Thread、Run 和 checkpoint 拥有模型和工具的执行及历史。OpenAI GPT 的 Responses 适配器在完整流式项结束时检查已接收消息，保留已确认项，处置未接纳的调用，并在原逻辑轮重新采样。审批替代先确认旧 interrupt 失效，再从原 checkpoint 恢复同一逻辑轮。工具继续通过现有审批策略和执行回执核对。子轮结果送直属父会话，发起方的完成活动可以独立投影。

子 Run 对账以最多四个并行检查处理，各子 Thread 仍单独持锁。一条慢查询时，其他子结果可独立送达父会话。回传到达而使尚未执行的 `wait_agent` 提前结束采样时，历史保留已确认的消息和实际活动。只有已经派发的等待会产生执行回执。

`spawn_agent` 的新上下文派发和 `followup_task` 支持选择 `include_latest_user_text`。Agent Server 从当前对话取最近一条用户文本，把原文和派发指令一起送入现有邮箱。长数据因此可以由服务端原样交付。角色的系统指令说明它负责当前派发的工作，并在写入状态未知时核对原回执和应用现状。完整会话继承仍由 `fork_turns` 选择。

在用户原文中，可用围栏代码块的 `tool-input:NAME` 标签命名一段数据，标签前可带语言名。模型可将 `{{tool-input:NAME}}` 作为 MCP 顶层字符串参数的完整值。Agent Server 原样绑定围栏内文本，包括末行换行，再执行签名工具校验、审批和回执核对。引用只读取当前用户或显式转交的用户原文，同名重复、缺失或单次调用总引用内容超过 256 KiB 会拒绝执行。

Agent Server 默认启用通用协作，并在应用生命周期中初始化协调库、运行恢复作业。新版 graph schema 限制旧 Thread 的写入，旧通用工具和 pause/continue 写入路由已经移除。旧 Thread 历史按授权读取。 [测试说明](../../../docs/development/testing.md#通用协作-v2-验收)

根 Composer 的手动暂停通过 `/threads/{thread_id}/execution/{logical_turn_id}/pause` 管理。服务端核对项目绑定、逻辑轮和活动 LangGraph Run，在模型的安全边界或当前工具批次完成后的下一模型步骤确认暂停。原 Run 在 Agent Server 内等待，点击继续释放同一 Run。接收可用补充指令时，补充入队与解除暂停在同一事务内完成。已派发的独立子任务保留自身生命周期。此暂停依附于活动 Run，受原 Run 超时和进程生命周期约束。

### 子智能体会话的持久展示投影

独立子线程由 `app/agent/plugin_runtime/subagents/` 负责。签名包角色入口冻结名称、安装版本及获准 Connector 工具身份，子图重新核对项目绑定、角色安装和工具版本。进程内 SDK 调用使用独立上下文，受限公开请求仍经过原有 Auth。父 Thread 的关联、任务状态及事件保存在官方 Store，详细对话由子 Thread 的 checkpoint 提供。知识调查运行中，内层模型及工具消息按子任务和 dispatch 写入只读展示投影，现有详情端点可在外层检查点提交前读出。终态由子 Run 确认，完成后从 checkpoint 读取完整会话及结构化引用，清理临时投影。审批提交按父项目与子 Thread、Run、interrupt 逐一绑定。

同一轮启动知识任务后，Agent Server 通过现有 `wait_knowledge_task` 收取交付。每次等待最多 120 秒，期间由运行时查询子 Run，父模型无需逐次推理来轮询。知识任务从运行中退出并回传证据或明确状态后，父模型继续当前轮。其他独立角色可在后台执行，完成时可由后续父 Run 收取结果。

Agent Server 恢复时保留现有 checkpoint 和任务记录，子图运行身份按进程世代校验。用户点击继续后，待审批的子线程回到同一审批。收到决定时，Agent Server 用检查点中的精确调用、冻结角色的工具范围和当前签名安装重建工具绑定。原规范化操作和重建结果相同才允许既有执行门禁继续处理。可能已派发的写操作保留原回执边界。公开关联、详情、审批和暂停/继续由 `app/control_api/subagents.py` 导出 typed contract。历史兼容展示投影仍复用下方的只读组件。

`params/middleware/task_sessions.py` 通过官方 `BaseStore` 保存按 Thread／logical run／tool-call ID 隔离的摘要和 native LangChain `AnyMessage` 会话。`RunActivityMiddleware` 的原生 task wrapper 记录实际开始与 complete/error/cancelled 确认时间；子图 hooks 保存任务输入、模型消息、工具调用和工具返回。GraphInterrupt 保持未确认，异常与取消原样传播。恢复时保留首次调用时间和已写消息。确认终态和历史引用共用原任务标识，部分交付计为完成。每个调用的展示写入串行，不改变原生调度、审批、checkpointer 或返回结果；展示写入失败只记录安全类别，不触发工具重放。

Store 读取通过现有 Auth hook 限定为可用绑定 Thread 的摘要搜索和指定会话读取，UI 不能写入、删除或列举整个 namespace。typed source 随 presentation contract 一起生成。前端实时展示沿用 assistant-ui 官方 discovery／scoped messages／ReadonlyThreadProvider。

`tests/integration/agent/test_subagent_process_restart.py` 真正启动、停止并重新启动本地 Agent Server，逐值验证成功、失败及取消的摘要和完整会话。测试等待一次本地 dev Store 的落盘后终止进程；它证明进程重启恢复，不证明断电 fsync 或生产 PostgreSQL。

## 内置联网读取

工具及私有配置归 tools 参数 owner，经官方 LangChain/Deep Agents 注册。冻结 web_access_enabled 与既有 web_read policy/permit/claim 独立判断；通过后才调用固定 DeepSeek Search/Fetch，不访问 Workspace、不创建 E2B，不扩大知识研究员权限。结果使用标准 ToolMessage artifact；无旧供应商 fallback。决定见 [ADR 0018](../../../docs/architecture/adr/0018-use-gated-model-independent-web-tools.md)。

Search 默认 8 条，关闭网页正文，保留官方十个字段。长摘要随模型结果，短摘要供来源卡片。Fetch 取得可提取正文后保留完整内容；超出模型预算的结果通过当前 Thread 的 Deep Agents StateBackend 路由续读，续读不重新抓取。

## 主智能体上下文统计

`params/model/catalog.py` 提供模型上下文规格，实际请求按模型身份和输出预留得到有效输入上限。`params/middleware/tool_result_budget.py` 按 Codex 的截断规则为模型请求中的纯文本工具结果分别保留约 10,000 token 的首尾文本，超限时在中间标明省略。会话历史和工具 artifact 保留原始结果。知识 `task` 按证据事项控制交付量，媒体保持结构化。长网页的指定内容可通过现有网页搜索按来源域名和关键词定位。 [Codex 工具输出截断](https://github.com/openai/codex/blob/main/codex-rs/utils/string/src/truncate.rs)

摘要中间件在实际模型下按 85% 触发。主模型调用返回后，`params/middleware/context_tokens.py` 读取同一条 LangChain `AIMessage.usage_metadata` 的输入、输出和总用量，经现有 LangGraph Thread 发布和恢复。压缩展示走已有活动通道。
