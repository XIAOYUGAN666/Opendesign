# Responses API 与 MCP 图片接通实施计划

执行记录：用户已授权在当前 checkout 按本计划实施并推送；不创建分支、不使用子 Agent。执行时保留起始工作树内与本计划无关的修改，只暂存本任务文件/本任务 hunks。

**Goal:** 主 Agent 与适用子 Agent 经 Responses 原生接收 MCP 图片，Desktop 展示图片和持久工具错误，单个失败不强制结束任务。

**Architecture:** LangGraph 继续拥有运行、会话及 checkpoint；官方 MCP Adapter 生成标准 ToolMessage，官方模型适配器负责 Responses 编解码。供应商兼容与媒体判定位于 Agent Server；Desktop 在现有 ToolFallback/Image 组合点消费标准结果，不接入供应商 SSE。审批复核不迁移。

**Tech Stack:** Agent Server 独立 Python/uv 环境、Deep Agents、LangChain、LangGraph、官方 `langchain-openai` Responses adapter；Desktop 使用 pnpm、React、assistant-ui、Jest、Playwright。实施后锁定版本记录在 Agent Server pyproject/uv.lock。

**Spec:** [已确认设计](../specs/2026-10-29-responses-mcp-images-design.md)。

## Global Constraints

- 审批复核完全排除：不修改其模型、接口、提示词、危险工具判定及审批流程。
- 不新增应用自定媒体大小、数量、像素或费用上限；移除当前 10 MiB 媒体阈值及其关联门禁。
- 只采用当前供应商、模型、endpoint 和输入方式的官方明确限制。未公布的限制表示未知，不推定支持无限输入，也不以经验值补设上限。
- 单个工具或图片交付失败属于可报告、可处理的结果，不因此强制取消任务、生成任务结束答案或将任务标记成功。
- 采用 Responses 原生工具图片输出，不将工具图片伪装成用户新指令。
- 不默默删除图片、压缩画质或将“图片未送达”当作模型已经看过图。
- 不修改 site-packages，不复制官方私有协议转换器，不引入新的 Agent runtime；API Server、Tauri 和 Connector 不承担模型协议适配。
- params 目录遵循现有 README 的深度与职责限制；不新增横向 shared/common/utils 层。
- 所有现有 tracked/untracked 改动视为用户工作。只编辑任务所有文件，重叠文件先核对并保留他人修改；不全仓格式化或自动提交。

## Review Focus

1. 连续/并行截图：同一批 tool_call_id 正确匹配，不把图片插成另一条用户指令。由任务 1、5 验证。
2. 工具错误后最终回答及刷新：工具 isError 仍显示，不因整体 turn complete 消失。由任务 6、7 验证。
3. 工具已产生副作用而模型网络失败：继续/恢复不能重放该工具。由任务 4、5 验证。
4. 旧会话与模型切换：供应商私有推理字段不跨供应商泄漏，历史图片及已有 artifact 不被新元数据覆盖。由任务 2、4、5 验证。
5. 超过旧 10 MiB、未知官方上限、图片损坏：前三者分别按照官方限制和真实格式处理，不静默省略或触发任务结束。由任务 3、4、7 验证。

## 执行顺序和工作区

仓库根目录为 `D:\AI\Opendesign`。下文路径均相对根目录；命令注明 cwd。按 0 → 1 → 2 → 3 → 4 → 5 → 6 → 7 → 8 执行。任务 6 可在任务 4 的 artifact 契约确定后独立实现；仍需任务 7 联验。

在当前用户指定的 checkout/分支依序执行，不新建 worktree/分支或子 Agent。不要清理、回退或提交与本计划无关的起始改动。每项记录实际修改和验证结果；用户已授权推送本任务实现，提交前只暂存本任务文件并核对 staged diff。

### 任务 0：固定基线与作用域

**读取：** 根 AGENTS.md；Agent Server、Desktop、Frontend 的 AGENTS.md 与当前架构；Frontend engineering/design system；`docs/development/testing.md`；`app/agent/params/README.md`。进入更近目录前检查其 AGENTS.md。

**修改文件：** 无业务文件；将执行证据写在本计划的复选框及最终验证记录中。

- [x] 记录 `git status --short`、当前分支和 HEAD；标出与本计划重叠的 run-activity-presentation 测试等文件，保留起点 diff。
- [x] 在 Agent Server 运行 `uv run python -m pytest -q tests/agent/test_models.py tests/agent/test_attachment_model_capabilities.py tests/agent/test_attachment_middleware.py tests/agent/test_attachment_framework_contract.py tests/agent/test_retry_middleware.py`；保存实际基线，失败不通过删除断言解决。
- [x] 在 Desktop 运行 `pnpm exec jest --runInBand --runTestsByPath src/components/chat/__tests__/run-activity-presentation.test.tsx src/components/chat/__tests__/task-presentation.test.tsx`；记录既有失败。

**完成条件：** 工作树来源和现有失败已区分；不声称基线已通过。

### 任务 1：官方 Responses adapter 兼容验证

**新增：** `apps/backend/agent-server/tests/agent/test_responses_transport_contract.py`；`tests/fixtures/responses/` 下合成、无敏感数据的 response/SSE 夹具。

**条件修改：** `apps/backend/agent-server/pyproject.toml`、`uv.lock`。当前依赖通过全部门禁则不升级。

**接口：** 通过官方 `ChatOpenAI` 的 `invoke/ainvoke/bind_tools` 消费 Responses；DeepSeek 使用 `disable_streaming=True`，由官方完整响应路径保留 Responses 项，不自写 DeepSeek SSE 转换器。

- [x] 先写失败契约：Luna/Flash 的 ToolMessage 含文字与图片时，请求的 `function_call_output.output` 为内容数组，包含 input_image；断言 call_id、图片 hash、混合内容顺序和并行结果配对。
- [x] 用本地 httpx MockTransport 驱动官方公开调用，验证 DeepSeek 完整 reasoning/tool item、usage、completed/incomplete/failed 与错误传播。不把不能使用的专有 reasoning stream parser 作为自定义实现目标，也不伪称 DeepSeek 有 token streaming。
- [x] 构造“推理 → 工具调用 → 工具输出 → 下一次请求”，断言 DeepSeek 在 store=false 下保留其要求的推理输入；GPT 保留官方要求的可移植/不透明续接信息。断言不用 previous_response_id/conversation。
- [x] 运行 `uv run python -m pytest -q tests/agent/test_responses_transport_contract.py`，记录当前版本真实通过/失败项。
- [x] 仅在兼容测试证明必要时，按官方发布版更新 Agent Server 依赖及 lock；不无差别升级整个栈，不修改 site-packages。
- [x] 记录经过验证的 DeepSeek 完整响应路径及其不提供增量 reasoning stream 的限制；不以产品兼容层复制私有转换协议。

**完成条件：** OpenAI/DeepSeek Responses 公共适配器与 stateless replay 契约测试通过后，允许进入模型目录切换。

### 任务 2：迁移主/子 Agent 的模型创建与推理绑定

**修改：** `apps/backend/agent-server/app/agent/params/model/catalog.py`、`factory.py`、`deepseek.py`；`app/agent/params/middleware/runtime/model.py`；`app/agent/params/subagents/knowledge_researcher/definition.py`（仅按统一 factory/配置需要调整）。

**测试：** `tests/agent/test_models.py`、`tests/agent/test_responses_transport_contract.py`；其中覆盖 checkpoint history/reasoning projection。

**接口：** 保留 `create_model(model_id, model_environment)`、`create_model_param(...)` 和现有 ModelId/ReasoningEffort；继续返回官方 BaseChatModel。`_reasoning_bind_kwargs(selection)` 对两家分别产生 Responses 支持的 reasoning 参数。

- [x] 更新测试先确认 Flash/Pro/Luna 都走 Responses，endpoint/凭据各归其供应商，模型名及 Composer 选择不变；DeepSeek 不再使用原工具内容字符串化逻辑。
- [x] 增加旧 checkpoint 中 reasoning_content、无 reasoning、供应商切换及官方不透明 reasoning 项测试；断言投影不修改原 AIMessage，私有字段不跨供应商回传。
- [x] 按任务 1 通过的官方方式调整 factory/catalog；DeepSeek 只绑定官方支持的 reasoning.effort，不套用 GPT summary 配置。按必要程度替换/移除 deepseek.py 中旧适配类，避免保留闲置兼容分支。
- [x] 用公开 profile 覆盖表达已证实的 image_inputs/image_tool_message 等能力，避免末端官方 FilesystemMiddleware 再次擦除合法图片。未证实能力维持明确不支持。
- [x] 知识研究模型仍使用固定 Luna 和原工具集合；核对它的推理强度行为，不改变业务范围。
- [x] 运行 `uv run python -m pytest -q tests/agent/test_models.py tests/agent/test_responses_transport_contract.py tests/agent/test_knowledge_subagent_fixture.py`。预期全部通过；审批复核目录及 init_chat_model 调用方式无 diff。

### 任务 3：官方媒体能力与限制，删除应用自定阈值

**修改：** `apps/backend/agent-server/app/attachments/model_capabilities.py`；`app/agent/params/backend/attachments.py`；`tests/agent/test_attachment_model_capabilities.py`、`test_attachment_backend.py`。

**新增：** `app/attachments/media_limits.py`、`tests/agent/test_media_limits.py`。

**接口：** `model_capabilities(model) -> MediaCapabilities` 保留 images/pdf/tool_images/tool_pdf，删除 encoded_budget。`media_limits(model) -> MediaLimits` 中各限制为可选值并含官方 source_url、核对日期及计量单位。`check_media_limits(blocks, *, limits: MediaLimits) -> tuple[MediaLimitViolation, ...]` 返回明确可归属的违反项；未知项不判超限。类型由本模块唯一维护。

- [x] 先写测试：未知限制不拒绝；Luna/Flash Responses 工具图能力开启；Pro 仅开启官方明确能力；RunnableBinding 解包及 endpoint 身份检查保持。
- [x] 从实施当日官方资料按供应商/模型/传输/输入方式填值和出处；没有资料的字段为 None，不填经验值、不计算供应商共同最小值。允许测试注入限制对象，边界测试使用 limit/limit+1，避免另造产品默认上限。
- [x] 按原始 bytes 检查公开的单图/图像数据总量、数量与尺寸；不把 Base64 长度或图片字节和冒充完整 Responses JSON 请求体。完整请求体上限只记录供应商公开值，由官方传输/Provider 对最终序列化请求响应；不引入应用侧估算预算。
- [x] 删除 backend 附件读取的旧 encoded_budget 判断及错误码，保持标准二进制读取与真实 I/O 错误。增加超过旧 10 MiB、符合已核对官方限制的合法图片夹具/生成器测试，不提交大二进制。
- [x] 运行 `uv run python -m pytest -q tests/agent/test_attachment_model_capabilities.py tests/agent/test_attachment_backend.py tests/agent/test_media_limits.py tests/agent/test_attachment_framework_contract.py`；搜索 app 中 encoded_budget/旧媒体错误码，确认没有残留关联门禁。

### 任务 4：图片交付错误进入工具结果，任务可继续

**新增：** `apps/backend/agent-server/app/agent/params/middleware/tool_media.py`、`app/attachments/media_results.py`、`tests/agent/test_tool_media_middleware.py`。

**修改：** `app/agent/params/middleware/attachments.py`、`tests/agent/test_attachment_middleware.py`。不修改危险工具判定、ExecutionGate 或结果未知规则。

**接口：** `ToolMediaMiddleware(AgentMiddleware)` 使用官方 awrap_tool_call 与 awrap_model_call；工具完成时进行可归属的结果检查，模型调用前处理历史媒体与当前选定模型。`project_tool_media(message: ToolMessage, *, model) -> ToolMessage` 产生新消息投影，不就地修改原始内容。媒体错误的 typed 数据与 artifact envelope 定义在 media_results.py；标准 content/status/tool_call_id 仍是模型可见契约。

- [x] 先写工具 A 返回错误、模型看到错误后调用 B 成功的真实 create_agent 测试；断言没有新 END/强制最终答案/取消分支。
- [x] 测试图片无效、官方明确超限、模型明确不支持图片，以及不支持的 PDF 文件块：返回带来源阶段的准确错误文字及 status=error，原始媒体/既有 artifact 保存在 artifact；文字与可用结果保留。记录“执行成功、交付失败”，不伪造 Connector 执行失败。
- [x] 在 media_results.py 定义 Pydantic `MediaDeliveryFailure(code, media_index, safe_message)`，code 为 unsupported_media/invalid_media/provider_limit，media_index 为原 content 索引；定义 `MediaDeliveryArtifactV1(kind="media-delivery", version=1, phase="tool_media_delivery", original_content, original_artifact, failures)`。original_content 保留标准内容列表，包括文本块和字符串块；original_artifact 为原值，failures 为上述非空错误列表。既有 artifact 完整嵌套保存，不展开合并或覆盖；任务 6 从此唯一类型生成 schema 校验。
- [x] 历史消息在请求阶段仅生成副本；当前工具完成阶段的交付结果可持久化为框架 ToolMessage。重复模型调用不累加 envelope，不创建重复工具结果。未知总请求失败保留模型错误，不能改写历史工具执行状态。
- [x] 删除 AttachmentMiddleware 的统一 budget 和笼统省略提示，将普通上传附件 claim/hydrate/Office 提取职责留在原 owner；图片格式与工具图处理交给媒体 owner，附件图片也按官方限制判断。保留既有文本提取边界，本功能不扩大上传/存储规则。
- [x] 因图片交付失败替代的内容必须明确告诉模型图片未送达；原始图可在 UI 查看，不宣称已保存到 /attachments/。不自动改变分辨率，不重复发送已知失败媒体。
- [x] 测试网络失败重试不重新执行已成功的有副作用工具；resultUnknown、审批 interrupt 保持原有语义。仅捕获已知媒体交付错误，禁止 catch-all 把所有异常变为普通失败。
- [x] 运行 `uv run python -m pytest -q tests/agent/test_tool_media_middleware.py tests/agent/test_attachment_middleware.py tests/agent/test_retry_middleware.py tests/agent/test_plugin_execution_gate.py`。预期内容/状态/原件持久性及继续执行断言全绿。

### 任务 5：主/子 Agent、MCP 与 checkpoint 集成

**修改：** `apps/backend/agent-server/app/agent/params/assembly.py`、`app/agent/params/subagents/factory.py`；`tests/agent/test_params.py`、`test_subagent_stream.py`、`test_knowledge_subagent_fixture.py`。

**新增：** `tests/integration/test_mcp_media_roundtrip.py`、`tests/agent/test_media_checkpoint.py`。复用 `tests/fixtures/plugin_mcp_probe.py`，不修改真实 Connector 工具 schema。

**接口：** 根与适用通用子 Agent 通过 middleware 参数挂载 ToolMediaMiddleware；根模型调用顺序为选定模型/Composer 引用 → 附件 hydrate → 媒体投影 → 官方 FilesystemMiddleware/模型传输。工具媒体处理不依赖附件 API 可用与否。

- [x] 编写无 attachment_middleware 仍能接收 MCP 图片的回归；真实官方 MCPAdapter 转换合成图片与混合内容，断言标准 ToolMessage 到原生 Responses 输出的 hash/call_id 不变。
- [x] 通用子 Agent 在其实际模型上获得同样媒体处理，固定知识子 Agent 使用原有模型和权限；不得为了图片给知识子 Agent 增加 MCP/文件工具。
- [x] 通过官方 checkpointer 保存/恢复成功图、交付错误和原 artifact；恢复后工具错误只一条、原图可读、没有工具重放。
- [x] 并行两个工具结果、其中一个失败后继续执行：每个工具各有结果，剩余图可送达，不串 call_id。
- [x] 核对原执行门禁对未知结果的语义，不以“普通工具失败继续”覆盖工程软件未知副作用。运行 focused params/Agent tests 后运行 `uv run python -m pytest -q tests/integration/test_mcp_media_roundtrip.py tests/agent/test_media_checkpoint.py tests/agent/test_subagent_stream.py tests/agent/test_knowledge_subagent_fixture.py tests/agent/test_params.py`。

### 任务 6：官方 ToolFallback 持久错误与图片预览

**修改：** `apps/desktop/src/components/assistant-ui/elements/tool-fallback.aui.tsx`、`task-card.aui.tsx`；`src/components/chat/run-activity-presentation.tsx`。

**新增：** `apps/desktop/src/components/assistant-ui/elements/__tests__/tool-fallback.aui.test.tsx`。修改现有 `src/components/chat/__tests__/run-activity-presentation.test.tsx`、`task-presentation.test.tsx`。

**契约文件：** Agent `scripts/export_media_result_schema.py` 调用 Pydantic `model_json_schema`；Desktop `scripts/generate-media-result-contracts.mjs` 从 Agent exporter 获取 JSON Schema，再用已安装的 json-schema-to-typescript 生成 `src/lib/agent-server/media-result-contract.generated.ts`，同时保存 `src/lib/agent-server/media-result.schema.generated.json`。用已安装 ajv 的 `ajv/dist/2020` 校验 Pydantic Draft 2020-12 schema，不增加验证依赖。Desktop package.json 提供 generate/check 两个脚本；check 仅比较、不写文件。两个项目之间只传生成产物，不做跨项目 runtime import。

**接口：** `ToolFallback.Error` 增加可选 isError/result，Error 文本从标准结果文字和已校验 artifact 提取；`ToolFallback.Result` 接收可选 artifact，标准结果与原件按来源渲染。直接复用 Image.Root/Preview/Zoom；无必要不修改 image.tsx。

- [x] 先写测试 `isError=true + status=complete` 仍显示实际错误；完整 turn 完成后及重新 mount 后保持。测试 status.error、cancelled 原有展示不回归。
- [x] 错误可与成功截图原件同时出现，图片数据不进入错误文本；根 fallback、RootToolFallback 和 task-card 的 showError 条件全部覆盖 isError，不修改官方 runtime status。
- [x] 识别标准 LangChain image/base64/mime_type 与 MCP image/data/mimeType；只在明确结果位置解析，不递归扫描任意 JSON，不把含 image 字段的业务对象当图片。
- [x] 将标准图片块转换为 data URL 后复用已有图片组件；保留文本/多图顺序、普通 JSON 与非图片块。交付错误 artifact 的原图经生成 schema 校验后展示，损坏/未知 artifact 不抛出整条消息渲染错误。
- [x] 测试 MIME/解码失败、空结果、混合结果、原始 artifact 非对象、普通工具失败与模型整体错误；页面中不出现完整 Base64，模型错误不伪装成工具失败。
- [x] 所有显式组合入口传递 part.isError、result、artifact；不把解析放到 thread.aui.tsx/MyAssistant.tsx，不新增错误 store。
- [x] 在 Desktop 运行 `pnpm run generate:media-result-contracts`，随后 `pnpm run check:media-result-contracts`；运行 `pnpm exec jest --runInBand --runTestsByPath src/components/assistant-ui/elements/__tests__/tool-fallback.aui.test.tsx src/components/chat/__tests__/run-activity-presentation.test.tsx src/components/chat/__tests__/task-presentation.test.tsx` 和 `pnpm run typecheck`。

### 任务 7：浏览器、真实模型与 Rhino 验收

**修改：** `apps/backend/agent-server/tests/fixtures/workspace_preflight_agent.py`（当前实际被该 E2E fixture 启动脚本使用）；`apps/desktop/tests/e2e/tool-activity.spec.ts`。

**新增：** `apps/backend/agent-server/tests/live/test_mcp_media_responses.py`；`apps/desktop/tests/e2e/mcp-media-tauri-checklist.md`。

- [x] fixture 提供“工具返回图”“工具失败后调用另一工具成功”“截图成功但交付失败”三个确定场景；不把应识别的颜色/形状答案写入工具说明或错误文字。
- [x] Playwright 验证主会话预览、点击与 Enter 放大、Escape 关闭及焦点恢复、刷新后原图可读、交付错误与后续工具仍显示；子任务工具错误/原图由 focused Jest 覆盖。本轮未验收主题/窄窗口完整矩阵。
- [x] 使用独立前端端口，顺序运行两个媒体场景的标准/browser-mode 配置，避免共享 fixture 冲突；记录每个配置 `2 passed`。
- [x] live 文件以 `RUN_MCP_MEDIA_RESPONSES_LIVE=1` 显式启用，默认 skip 且不写 key/图片正文日志。本轮仅以默认环境运行，实测 `3 skipped`；没有真实 Provider 结果。
- [ ] 在 Agent cwd 以 `RUN_MCP_MEDIA_RESPONSES_LIVE=1` 执行真实 OpenAI/DeepSeek gate：本轮未执行。
- [ ] 按 checklist 在真实 Windows Tauri/Rhino 中截图和验证：本轮未执行。
- [x] 将缺少真实 Provider 凭据/Tauri/Rhino 运行的项目如实标为未验收；fixture 通过不补写为 live 通过，不停止用户服务腾端口。

### 任务 8：全量门禁、文档与交付

**修改：** `apps/backend/agent-server/docs/architecture.md`、`apps/desktop/docs/architecture.md`、`docs/status.md`、`docs/development/testing.md`、`docs/CHANGELOG.md`；本计划和 checklist 更新实际证据。

- [x] 自查 Spec 1–9 节逐项对应任务；确认 approval/、Tauri、API Server、真实 Connector 无范围外修改。检查 no-replay、官方限制出处、工具错误与模型错误 owner。
- [x] Agent cwd 运行 `uv run python -m pytest -q`，覆盖 agent、settings、langgraph configuration 与 integration tests；具体完整结果及已有失败见本节记录。未停止 Agent 服务。
- [x] Desktop cwd 依次运行 `pnpm run typecheck`、`pnpm test`、`pnpm run lint`、`pnpm run format:check`、`pnpm run build`、`pnpm run test:e2e`。已跑过且无后续改动的同一门禁不无故重复；全量失败逐项记录，不修改无关配置掩盖失败。
- [x] 文档写明 GPT 已有 Responses、本次 DeepSeek 实际兼容版本、官方限制来源、工具失败后继续语义及已跑命令；状态按 offline/fixture/live/native 分开，不抄计划为实现能力。
- [x] 根目录运行 `graphify update .`、`pwsh -NoProfile -File scripts/check-docs.ps1`，然后在任务文件范围运行 `git diff --check`。graphify 更新只保留本次合理增量，避免覆盖并行图更新。
- [x] 最终记录实际修改文件、命令结果、skip/既有失败、依赖兼容门禁和真实验收结论。52 个本任务文件/任务 hunks 已逐项暂存并审阅；`git diff --cached --check` 通过。用户已授权当前分支提交和推送；不执行 git add .。

## 2026-10-29 实施结论

- 已按用户要求在当前分支实施，不创建分支/worktree，不使用子 Agent；提交前只纳入本任务所有者路径与明确任务 hunks。
- `langchain-deepseek` 与旧 `DeepSeekReasoningChatModel` 已删除，改用官方 `langchain-openai==1.7.3` / `langchain-core==1.7.0`。DeepSeek 使用官方 Responses 完整响应调用；GPT-6 Luna 以 `store=False` 和加密 reasoning include 支持本地 checkpoint replay。
- GPT-6 Luna 与 DeepSeek Flash 的工具图片能力接通；V4 Pro 没有已确认的图片能力。公开 limits 未知项不自设上限。图片交付失败写为标准工具错误和版本化 artifact，原图供 UI 查看且模型后续可继续。
- Desktop 共享 ToolFallback 使用标准 `isError`、结果图片和生成 schema；浏览器验证含失败后工具继续及图片键盘放大。默认 live Provider 测试为 opt-in；本轮真实 Provider、Windows Tauri WebView 与 Rhino 视图识图未执行。
- Agent Responses/媒体及 MCP 最终 focused pytest `60 passed, 1 warning`；`uv lock --check` 通过，live 默认测试 `3 skipped`。全量 Agent pytest 为 `1245 passed, 57 skipped, 11 failed`；其中两个精确依赖版本断言随后更新并通过 focused 重跑，`test_params.py` 的 `Path '/': path_not_found` 及其他既有失败未改写。
- Desktop focused Jest `4 suites / 43 tests`、typecheck、media contract check、build 通过；lint `0 errors / 4 warnings`；受影响代码/生成契约 Prettier 通过。全量 Jest `106 suites passed / 1 failed`；全量 Playwright `64 passed / 1 skipped / 7 failed`。标准和 browser-mode 媒体场景在最后代码变更后各 `2 passed`。全量 format check 有 12 个文件失败，未格式化无关/起始 dirty 文件。
- 最终 `graphify update .` 更新为 15,324 nodes / 40,940 edges / 805 communities；`pwsh -NoProfile -File scripts/check-docs.ps1` 与 `pnpm run check:media-result-contracts` 通过，文档检查仅提示两篇长文档人工复核；工作树和 staged diff 的 `git diff --check` 均通过。真实 Provider、Tauri 和 Rhino 清单保持未验收。

## 交付与完成标准

必须同时满足：官方适配依赖门禁通过；生产模型/媒体路径与前端接线完成；自动契约/组件/集成门禁通过；限制只来自官方且未知不自设上限；错误后继续及持久呈现通过。真实 GPT/Flash/Rhino/Tauri 验收按证据逐项列明，未跑时交付为“实现与确定性验证完成，外部验收待完成”，不能声称全部接通。

实现完成不等于真实 Provider/Tauri/Rhino 验收完成。确切通过、失败、跳过与未执行项以本计划末尾最新执行记录及长期文档为准。
