# 主智能体上下文统计、工具预算与 Search/Fetch 实施计划

> **执行方式：** 使用 `superpowers:executing-plans`，在当前会话逐项执行。复选框跟踪每个任务的实施和验证。

**目标：** 按实际模型统计输入、分配工具预算和触发压缩，完整保存可续读的工具结果，并在 Windows 客户端显示主智能体用量。

**架构：** Agent Server 负责模型容量、请求计数、结果预算、会话快照与压缩。Desktop 通过现有 LangGraph 和 assistant-ui Runtime 消费生成契约，继续使用现有工具与来源呈现。

**技术栈：** 项目锁定的 LangChain、Deep Agents、LangGraph、Pydantic、HTTPX、assistant-ui、Jest、Windows Tauri MCP。

**设计依据：** [本次独立 spec](../specs/2026-11-11-context-token-budget-design.md)。按 §1.2 处理与旧文档的差异。

## 通用约束

- 在当前 `005-desktop-agent-product` 分支和共享工作区执行。当前会话实施，逐任务只暂存本任务文件，验证后独立提交并推送。保留并行改动，不做全量测试，不另建分支、工作区或运行时。
- Search 默认 **8**，严格整数 **1–50**，固定 `need_content=false`。Fetch 和续读沿用本 spec 的会话快照语义。取消旧固定响应及正文上限，保留总截止、取消、校验和现有外发审批。
- 预算公式、模型官方容量和 **85%** 阈值以 spec 为准。Search 的长摘要归模型，短摘要归来源卡片。Ring 只展示主智能体，保留三项中文明细及 85% 细竖线，切换模型后以发送为更新时点。
- 后端命令在 `apps/backend/agent-server` 执行，前端命令在 `apps/desktop` 执行。文档检查在仓库根运行 `pwsh -NoProfile -File scripts/check-docs.ps1`。每个任务提交前核对 `git status --short`、任务文件的 `git diff --check` 和暂存差异，再执行普通推送至 `origin/005-desktop-agent-product`。遇到并行冲突只协调涉及的文件，不强推。

## 文件与任务对应

| 任务 | 代码 owner | 验证入口 |
| --- | --- | --- |
| 1. 实际模型容量与四分类计数 | Agent Server 现有 `params/model/`、`params/middleware/` | 模型单测与正式调用捕获 |
| 2. 工具结果预算与快照续读 | Agent Server 现有 `params/middleware/`、`params/tools/` 和 `params/backend/` | 并行结果、权限、续读与 checkpoint |
| 3. Search/Fetch 官方契约 | Agent Server 现有联网工具、审批、提示词与生成契约 | Search/Fetch 定向后端测试及契约对账 |
| 4. 压缩与用量发布 | Agent Server 摘要包装、活动与展示契约 | 85% 边界、用量关联、恢复 |
| 5. Desktop Ring 与工具呈现 | Desktop Composer、活动和已有网页工具组件 | 就近 Jest、生成契约与设计系统 |
| 6. Tauri MCP 验收与长期文档 | Windows 原生客户端、已有验收清单及长期文档 | Windows 实际交互和证据记录 |

## 审查重点

- 大模型切小模型后首次发送，摘要触发和正式请求使用同一实际容量（任务 1、4）。
- 并行工具返回、模型调用失败或重试后，完整内容仍可读，模型只收到共享额度内的投影（任务 2、4）。
- 旧暂停审批和缺省可选字段不会放行参数已变化的外发动作（任务 3）。
- 厂商用量回报乱序、分支切换或子智能体事件不会覆盖主聊天的有效 Ring（任务 4、5）。
- 后端固定数据通过与真实 Windows WebView 验收分别记录，短摘要、长正文和压缩摘要的滚动、复制分别操作（任务 5、6）。

### 任务 1：实际模型容量与四分类计数

**文件：** 修改 `app/agent/params/model/catalog.py`、`factory.py`、`app/agent/params/middleware/runtime/model.py`。在现有 `params/middleware/` 新增 `context_tokens.py`，测试为 `tests/agent/test_models.py` 和新 `tests/agent/test_context_tokens.py`。

**接口：** `resolve_input_limit(model_id, output_reserve) -> int | None` 返回有效输入上限。 `estimate_input_tokens(request: ModelRequest) -> int` 返回后台预算用的整份输入近似量。Ring 读取主模型最新一次官方用量。

- [ ] 写失败测试 `test_configured_model_limits_and_output_reserve`，断言四个模型官方窗口和最大输出，覆盖显式输出预留、未知时回退、独立输入上限和未知容量。写 `test_context_estimate_classifies_each_sent_block_once`，覆盖动态系统指令、摘要、同一 AI 消息中的正文和工具调用、媒体、MCP Schema、独立结构化输出及未发送的 artifact。
- [ ] 运行 `uv run python -m pytest -q tests/agent/test_models.py tests/agent/test_context_tokens.py`，确认新断言因缺少容量配置或计数能力而失败。
- [ ] 在目录登记 DeepSeek 两款 `1048576/393216`、OpenAI 两款 `1050000/128000`，按实际请求预留计算。使用现有 Provider 适配和 LangChain 计数，显式补计 OpenAI 计数器略过的工具定义。分类只计一次，降级值带精度标记。
- [ ] 复跑同一命令，要求通过。只提交并推送本任务，提交信息 `feat(agent): resolve model context capacity and estimate usage`。

### 任务 2：统一预算、完整结果和安全续读

**文件：** 在现有 `app/agent/params/middleware/` 新增 `tool_result_budget.py`，在现有 `app/agent/params/tools/` 新增 `result_read.py`。修改 `params/assembly.py`、`params/backend/factory.py`、`params/tools/factory.py` 和必要的内置工具权限接线。新增 `tests/agent/test_tool_result_budget.py`。

**接口：** `tool_batch_budget(limit: int, used: int) -> int`。会话内读取输入为受服务端验证的 `result_ref` 和 `position`，结果包含本段内容、位置、下一位置和 EOF。正文与结构化搜索快照均按 Unicode 码点定位，使单条超长搜索结果也能继续读。优先复用官方 Backend 和读取能力，窄读取入口负责已有读取能力无法表达的结果位置。

- [ ] 写 `test_parallel_results_share_budget_and_keep_full_snapshots`，覆盖并行内置和 MCP 工具的合计额度、稳定顺序和状态字段。写 `test_snapshot_read_after_model_switch_and_reject_cross_thread`，验证同一会话续读、跨会话拒绝、错误引用、EOF 和零额外网络调用。写 `test_result_survives_model_failure_without_dangling_reference`，验证失败重试与持久化。
- [ ] 运行 `uv run python -m pytest -q tests/agent/test_tool_result_budget.py`，确认新行为断言失败。
- [ ] 在正式模型调用前投影已完成的一批结果。应用 spec 的 5% 或 1024 安全余量、10% 容量、25% 剩余量与 20,000 Token 整批内联上限。通过官方 Backend 使用当前 Thread 范围保存完整结果，确认可读后发引用。结果落地与模型输入投影分开，失败重试时复用同一结果身份。保留工具调用配对、审批、错误和工程状态，避免旧固定卸载策略重复处理。续读仍经过当前会话读取权限和同一预算。
- [ ] 复跑同一命令，要求通过。只提交并推送本任务，提交信息 `feat(agent): budget and retain tool results per thread`。

### 任务 3：Search/Fetch 官方参数、审批和结果契约

**文件：** 修改 `app/agent/params/tools/{schemas,web,client,environment}.py`、`app/agent/params/middleware/approval/{normalizer,presentation,web_dispatch}.py`、`app/agent/params/system_prompt/prompt.py`、`scripts/export_web_tool_contract.py`。前端同步 `src/lib/agent-server/web-tool-contract.ts` 及生成的 `web-tool-artifact.{ts,schema.json}`，沿用 `scripts/generate-web-tool-contracts.mjs`。

**接口：** `WebSearchInput(query, count=8, ori_question=None, localization=None)`，`WebFetchInput(url)`，继续读取使用任务 2 的会话入口。沿用标准 `ToolMessage.content` 和网页 artifact，后端 Schema 是权威。

- [ ] 更新 `test_web_tool_contracts.py`、`test_web_tool_client.py`、`test_web_tool_limits.py`、`test_web_tools.py`、`test_web_approval.py`、`test_web_dispatch.py`、`tests/integration/test_web_tools_roundtrip.py`。断言默认请求为 8 且关闭正文、50 合法、0/51/bool/字符串失败、原问题和公共 IPv4/IPv6 的边界、空可选字段省略、查询操作符原样传递、十字段完整、长摘要超过 1,500 字符、大响应完整保留、不同参数无法复用批准、暂停审批恢复、联网关闭时零请求。Fetch 覆盖普通网页及超过 20,000 字符的内容。
- [ ] 运行 `uv run python -m pytest -q tests/agent/test_web_tool_contracts.py tests/agent/test_web_tool_client.py tests/agent/test_web_tool_limits.py tests/agent/test_web_tools.py tests/agent/test_web_approval.py tests/agent/test_web_dispatch.py tests/integration/test_web_tools_roundtrip.py`，确认新契约断言失败。
- [ ] 更新请求校验和授权绑定，固定 Search HTTP 参数 `need_content=false`。在注册描述加入 spec §4 的全部搜索语法、选源和放宽查询策略，评分参考 1.5、权威参考 3，保留其他结果。保留十个官方字段及 URL 校验，短摘要和长摘要分别解析。移除固定字节与字符截断，保持请求总截止、取消和错误分类。Fetch 首次存完整快照，续读不再走网络调度。审批仍绑定全部实际外发参数。
- [ ] 从 Desktop 执行 `pnpm run generate:web-tool-contracts`、`pnpm run check:web-tool-contracts` 和 `pnpm test src/lib/agent-server/__tests__/web-tool-contract.test.ts`，确认生成契约和解析一致。同步实际受影响的网页组件调用点，保证本提交可运行。
- [ ] 复跑本任务后端命令并核对定向前端检查。只提交并推送本任务，提交信息 `feat(web): complete DeepSeek contracts and snapshot continuation`。

### 任务 4：85% 自动压缩与主请求统计发布

**文件：** 修改 `app/agent/params/assembly.py`、`params/middleware/factory.py`、`params/middleware/context_tokens.py`、`params/middleware/run_activity.py`、`params/subagents/knowledge_researcher/dependencies.py` 的现有摘要包装、`scripts/export_presentation_contracts.py`。同步 Desktop `scripts/generate-presentation-contracts.mjs` 及生成的 `presentation-contract.{ts,schema.json}`。扩展 `tests/agent/test_context_tokens.py` 和 `test_run_activity.py`。

**接口：** 类型化 `context_usage` 保存 `threadId`、`runId`、分支标识、请求序号、实际模型、标称窗口、压缩触发值和厂商报告的输入、输出及总 Token。现有活动通道发布请求结束后的用量和压缩事件，压缩事件包含状态及成功时实际用于后续请求的摘要。

- [ ] 写 `test_actual_model_compacts_at_eighty_five_percent`，覆盖 84.99%、85%、高于 85%、换小模型、工具返回触发、失败与原历史保留。写 `test_context_usage_tracks_latest_root_request_and_reported_total`，验证只使用最近一次主模型的官方数据、子图和摘要模型不覆盖主模型统计、checkpoint 恢复及分支隔离。
- [ ] 运行 `uv run python -m pytest -q tests/agent/test_context_tokens.py tests/agent/test_run_activity.py tests/agent/test_tool_result_budget.py`，确认新行为断言失败。
- [ ] 调整现有摘要流程与模型绑定顺序，达到未取整的 85% 后执行一次适用压缩，再重新核对输入。保留知识库保护及消息配对。在正式主模型返回后读取官方用量，并用 `ExtendedModelResponse` 与 `Command` 保存同一次请求的实际回报。维护已有错误路径，避免失败时显示虚假的成功压缩活动。
- [ ] 在 Desktop 执行 `node scripts/generate-presentation-contracts.mjs` 和同命令加 `--check`。复跑任务后端命令，要求通过。只提交并推送本任务，提交信息 `feat(agent): compact and publish main context usage`。

### 任务 5：Desktop Ring、压缩记录和网页呈现回归

**文件：** 通过现有 registry 导入 Context Display，在 `src/components/assistant-ui/elements/` 放置业务接入组件 `context-usage.tsx` 并修改 `thread.aui.tsx`。修改 `src/components/chat/run-activity-presentation.tsx` 与现有工具正文呈现。按契约变更调整 `sources.aui.tsx`、`markdown-text.tsx` 和 `tool-ui/web-read-tool-ui.tsx`，测试就近保存。

**接口：** Ring 从现有 LangChain Runtime 的 `useLangChainState` 和已接入的活动通道读取任务 4 的记录。当前会话、分支和请求身份决定更新顺序，前端只负责呈现。

- [ ] 写 `context-usage.test.tsx` 和扩展 `run-activity-presentation.test.tsx`、`web-read-tool-ui.test.tsx`。断言初始空态、独立位于模型左边、输入和输出两行、压缩阈值竖线、无说明页脚、悬停和键盘聚焦。覆盖只换模型保持、发送后刷新、迟到事件不回退、会话切换、刷新恢复、只展示主 Agent。断言压缩记录显示实际摘要、内部滚动和复制完整内容。网页回归覆盖 URL 完整复制、图标和标题回退、短摘要 64px、正文格式标签、范围以及外链。
- [ ] 运行 `pnpm test context-usage.test.tsx run-activity-presentation.test.tsx web-read-tool-ui.test.tsx`，确认新增行为断言失败。
- [ ] 按确认截图接入 Ring 与单色进度条。顶部显示百分比及已用/上限，输入和输出两行后结束。压缩活动使用专属收拢图标、现有工具折叠和 `min(280px, 35vh)` 内部滚动，复制完整摘要。保持已有联网开关、来源 Ghost 样式、网页行布局、运行闪光及 Tauri 默认浏览器入口。
- [ ] 复跑本任务 Jest，再运行 `pnpm test composer-web-access.test.tsx web-tool-contract.test.ts`、`pnpm run check:design-system`，以及本次相关前端类型检查 `pnpm run typecheck`。如果并行修改导致类型检查报错，记录对应路径并核对是否由本任务引起。只提交并推送本任务，提交信息 `feat(desktop): present main context usage and compaction`。

### 任务 6：Windows Tauri MCP 验收与文档

**文件：** 更新既有 `apps/desktop/tests/e2e/web-search-tauri-checklist.md`、`apps/backend/agent-server/docs/architecture.md`、`apps/desktop/docs/{architecture,frontend-engineering}.md`、`docs/architecture/adr/0018-use-gated-model-independent-web-tools.md`、`docs/development/testing.md` 和 `docs/status.md` 的相关段落。若同一文件被并行任务改动，只纳入本任务独立段落。

- [ ] 在 Windows 启动本次构建的客户端，使用 Tauri MCP 的 `driver_session` 连到实际窗口，用 `webview_dom_snapshot` 确认目标，再用 `webview_interact`、`webview_keyboard`、`webview_screenshot` 完成下述验收。记录所用提交、构建和数据来源。使用模拟模型触发精确边界，仍在实际 Tauri 客户端操作。
- [ ] **上下文场景：** 检查 Ring 位置、压缩阈值竖线、输入和输出明细、弹窗结束位置、浅深主题和窄窗口。执行仅换模型、换模型后发送、实际压缩、刷新和切换会话。展开「压缩上下文」长摘要并滚到末尾，复制到可检查的文本输入，核对完整内容。确认子任务不出现独立用量。
- [ ] **联网场景：** 在 Tauri 中验证关闭、请求批准、自动审查和完全访问。以两个不同站点的普通网页验证正文，再读取超过 20,000 字符的文档至 EOF，核对字符范围、同一快照及续读时 HTTP 请求计数。检查搜索行、短摘要限高、复制网址和正文、系统默认浏览器打开及主窗口仍留在聊天页。记录实际站点与模拟响应的证据；真实 Provider 未执行时如实记录，不能用模拟结果声称真实网页抓取通过。
- [ ] 将 Tauri MCP 操作、截图和逐项结果写入既有验收清单。长期文档按实际完成范围更新。运行文档检查、相关路径 `git diff --check`，实际代码修改后在仓库根运行 `graphify update .`。只提交并推送本任务，提交信息 `docs: record context and web tool Tauri acceptance`。

最终汇报列出各任务的提交、相关测试结果、Windows Tauri MCP 证据和仍未验证的项目。
