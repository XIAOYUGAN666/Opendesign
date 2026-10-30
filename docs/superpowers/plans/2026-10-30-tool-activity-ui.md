# 工具活动 UI Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 按用户确认的图片和 Tool Detail Study 02 实现全部内置/MCP 工具的分类 UI、语义工具组、运行闪光与可回放的真实编辑 diff。

**Architecture:** Desktop 使用现有唯一 LangGraph runtime，通过官方 toolkit 注册已知 backend renderer，同类复用内容组件；未匹配调用由 router 分流到 MCPToolUI 或原 ToolFallback。Agent 仅补齐来自冻结 catalog 的 MCP 展示注释，以及已授权文件操作的受限前后像 artifact；消息、审批、执行、checkpoint 和 Workspace 写回仍由原 owner 管理。沿用官方 ToolGroup/ToolFallback parts、TerminalBlock、CodeDiff 及现有 Todo/Task owner。

**Tech Stack:** 当前仓库的 React 19、Next static export、TypeScript、assistant-ui/react 0.15.27 / core 0.3.26 / react-langchain 0.0.36、Base UI、Lucide、tw-shimmer、Jest/Playwright；Agent 独立 Python environment 中的 Deep Agents/LangChain/LangGraph、Pydantic、E2B SDK、pytest。实施时复核 lock，不因本功能整体升级 framework。

**Spec:** [工具活动 UI 设计](../specs/2026-10-30-tool-activity-ui-design.md)。必须连同本文阅读；视觉以用户已经确认的图片/交互预览及 spec 10.2、10.5 为验收基准。原步骤保留设计阶段的顺序；本次实施状态与实际证据见下方执行记录，未运行 gate 不计为通过。

## 执行记录（2026-10-31）

实施遵循用户后续指令：在 `005-desktop-agent-product` 当前会话执行，不使用子智能体、不创建隔离分支或 worktree。Tasks 1–9 的实现、测试入口和文档已经落地；下列记录区分通过的功能检查、全量失败和未运行的外部验收。主体步骤合并为集成提交 `24263c7b`，便于原子审阅生成契约和前后端接线；随后独立修复损坏可选 diff 事实下的原 artifact 回退，没有将工作区已有的模型、附件或其他修改混入提交。测试按行为合并在就近文件，未机械创建每个草案测试文件名。

| 任务 | 实际交付与证据 |
| --- | --- |
| 1 | 主/子图冻结 catalog 注释、兼容 source parser；`test_tool_display_metadata.py`、`run-activity-contract.test.ts` |
| 2 | Pydantic artifact authority、生成 schema/types、完整调用身份/字节界限校验及原 artifact 保留；`test_file_change_artifact.py`、`tool-artifact-contract.test.ts` |
| 3 | 原审批之后的 lazy backend 捕获、同 path 串行、执行一次、真实 SDK 安全读取与冲突降级；capture tests、真实 policy 允许/拒绝的 roundtrip、E2B live |
| 4–5 | 已确认的 15 类图标、统一 frame、分类内容、官方 TerminalBlock/SyntaxHighlighter；MCP 参数/结果双区及复制、媒体恢复 |
| 6 | 官方 CodeDiff、jsdiff 限时计算、真实统计、CRLF/尾换行/空文本/连续快照与 unavailable；真实前后像回放 |
| 7 | 唯一 provider 的官方 toolkit、原 Task/Todo/审批 owner、readonly toolkit 继承；真实 Runtime tests、3 项 readonly 浏览器测试 |
| 8 | 官方 ToolGroup、source 封口、稳定身份、手动优先、保留挂载、运行行/组 shimmer 与减少运动；runtime/group tests、浏览器验证 |
| 9 | 15 类产品截图、刷新/权限/媒体回归、独立真实 E2B gate、长期文档和原生清单；最终自查替代子智能体 review |

功能证据：工具活动集合曾完整 `10 passed`；最终状态补齐后的集合 `9 passed, 1 failed`，失败为 OpenAI 的 0.5 秒中间 reasoning 文本被合并，随后两种 Provider 独立复验 `2 passed`，保留原严格断言。最终独立工具 UI 浏览器专项 `8 passed`，包括待审批默认展开；两项 Responses 回归另行 `2 passed`。只读子会话曾完整 `3 passed`；最终回归 `2 passed, 1 failed`（并发 child 历史暂时为空），该项独立复验 `1 passed`；这些瞬态问题如实保留，不标成一次全绿。更新截图的分类专项 `1 passed`。真实 E2B gate `1 passed`，仅使用一次性 sandbox 合成文件，覆盖精确 CRLF、全部替换、连续编辑、外部写入冲突、符号链接与超限文件；门禁拒绝及 checkpoint 由独立 graph 集成测试证明。后端最终 focused `42 passed`。原有文件策略对项目内文件操作基线允许；真实 policy 拒绝场景验证网络/profile 不匹配时没有任何 session/read/mutation，不伪造“每次编辑都需人工审批”。

全量检查如实保留限制：Agent 首次全量 `1276 passed, 65 skipped, 9 failed`；其中本次新增 middleware 顺序的旧断言已修正并在最终 focused 通过，其余 8 项涉及退休的提示词/插件测试接口、general-purpose 子图旧预期及 runtime Store HTTP 500，没有改写这些断言来放行。该全量未重复运行，不能把定向通过换算成全量通过。Desktop 最近一次全量 Jest `735 passed, 1 failed`，失败是原会话 layout test 缺少 SidePanel provider；完整浏览器 `73 passed, 3 skipped, 3 failed`，失败分别等待已退役的“打开产物区域”、`First skill` 引用候选和插件安装取消反馈。它们没有作为本功能通过项。

Typecheck、ESLint（0 errors / 4 既有 warnings）、静态构建、生成 presentation/media 契约检查通过。循环检查跳过第三方依赖及其 SCC 预计算，仍对应用导入无深度上限检查；临时双模块循环已验证会被拒绝并已删除。全量 Prettier 检查仍报告未修改的历史格式问题；只格式化本次应用 renderer 和必要支持模块，保留已有未格式化片段。根文档检查和 diff whitespace 检查通过，执行 `graphify update .` 更新 AST 图（无 LLM 调用）。截图及完整日志保存在本会话 `.superpowers/sdd/2026-10-30-tool-activity-ui/`，不提交大量生成截图。

Windows Tauri 工具详情、缩放及真实 RFEM/Rhino 联合操作未执行；原生启动与历史加载的基础 smoke 见本文末尾，已在[原生清单](../../../apps/desktop/tests/e2e/tool-activity-tauri-checklist.md)明确记录。不存在由浏览器截图、合成 checkpoint 或 E2B 文件测试推导的工程软件/本机写回成功主张。执行期间发现并修复了 Pre 覆盖官方深浅主题类、`artifact:null` 被误当附加结果、source 到来覆盖手动开闭等实际边界；最终截图与测试使用修正后的代码。最终逐条对账另补齐失败/取消的中性摘要、全部待审批/取消计数、外部审批 owner 的只读等待投影，以及命令待批时不显示运行中的终端；真实 Runtime 和审批浏览器断言覆盖这些规则。MCP 可选注释与文件 artifact 都直接使用生成的 Pydantic schema 进行 runtime 校验，最后契约/Runtime 定向 `57 passed`；没有再维护一套注释字段验证表。

## Global Constraints

- 第一版覆盖全部已接入的内置工具及 MCP 插件工具，包括 RFEM、Rhino；后续新 MCP 工具自动获得相同的默认展示。
- 类型图标统一为 16px、`strokeWidth={1.75}`、单色线框、圆角端点、无底色圆片；左侧图标始终表示操作类型。
- 运行中的单次工具行标题与运行中的工具组摘要都使用官方 shimmer 闪光文字效果，保持类型图标不变。
- 工具组运行时自动展开，完成后自动收起；用户手动展开或收起后，该组保持用户选择。单次详情默认收起，原审批揭示行为保留。
- 类型图标固定：`ls=Folder`、`glob=FileSearch`、`grep=Search`、`read_file=FileText`、`write_file=FilePenLine`、`edit_file=Pencil`、`execute=SquareTerminal`、`web_search=Globe`、`search_knowledge=Database`、`/skills/=Boxes`、`/memories/=Brain`、`write_todos=ListTodo`、`task=Bot`、`MCP=Waypoints`、`unknown=Wrench`。
- MCP 使用 `title → annotations.title → native name`；同插件统一样式，不反解 adapter alias、哈希或手写 RFEM/Rhino 工具表。
- `elements/tool-ui/` 只放项目 renderer/注册/支持模块，renderer 文件为 `类别-tool-ui.tsx`；官方 `terminal-block.tsx`、`code-diff.tsx`、ToolGroup、ToolFallback 保留 `elements/` 路径。
- 普通 `defineToolkit` backend render-only 条目；`Tools({ toolkit })` / `AuiConfig` 安装在现有唯一 provider。无 frontend execute、重复 tool schema、`"use generative"` 编译器、Next route 或第二 runtime。
- 真实 `edit_file` diff 来自同次受授权操作的完整前后像；每像最多 256 KiB，新增 file-change 展示事实序列化最多 1 MiB，上下文前后各 3 行。原媒体/其他 artifact 不因新增限制被丢弃。
- 缺失/冲突/不支持证据时显示“此调用的差异不可用”及安全原因；不显示虚假总增删数、不重试已执行修改、不用当前文件回填历史。
- 现有审批、Todo、Task、只读子会话、媒体查看、SourceActivityRecord、ToolMessage.artifact 与 Workspace ChangeSet/apply owner 保留；不新增 Tauri/MCP Connector/Business API 职责。
- 预览导航、状态模拟、MCP 样本切换、评审控件、示例数据均不进入产品。输入与结果语义同时可见，辅助字段只能来自真实可验证数据。
- 执行时先记录 `git status --short`；当前已有并行工作修改模型、媒体、MyAssistant、Thread 和长期文档，均为用户所有。不得覆盖、全仓 format、stage 或 commit 无关内容；需要隔离时在执行阶段用 using-git-worktrees 技能。

## Review Focus

1. 同一次模型响应继续追加工具时，早先调用完成不能提前收组；source 封口、手动选择和 branch/task 身份共同确定开闭（Task 8）。
2. 注册 UI 绕过原 RootToolFallback 后，审批仍只在原 owner 显示；只读 child 无 approve/resume/execute 能力（Task 7）。
3. 文件在两次捕获间被 shell/其他调用改写或替换时，不归因给当前 edit；读流超限/失败也不能重放 mutation（Task 3）。
4. 新 file-change 与已有媒体/exit_code 共存、嵌套或损坏时，参数/原结果/原错误仍可读，旧历史不整段消失（Task 2、6）。
5. 断流后的旧 running、MCP 同名/哈希 alias、部分 JSON 与减少运动设置，均不产生持续假运行或错误成功状态（Task 1、4、8、9）。

---

## 文件地图与执行顺序

所有以下 repo-relative 路径以 `D:\AI\Opendesign\` 为根。新增类型和签名是计划决定；先核对 owning source，签名需要调整时同步更新后续任务，不能平行维护两套接口。

| 文件/范围 | 职责与 owning task |
| --- | --- |
| `apps/backend/agent-server/app/agent/params/middleware/run_activity.py` | Task 1：最小 MCP 展示注释、公开只读 task scope accessor；不承载 diff 快照 |
| `app/agent/params/middleware/factory.py`、`app/agent/params/subagents/factory.py`、`app/agent/params/assembly.py`（均在 Agent Server 下） | Task 1/3：只接冻结 catalog、effective context 与捕获 middleware；保留原执行顺序和能力 |
| `apps/backend/agent-server/app/agent/params/middleware/file_change.py`（新） | Task 2/3：权威 artifact 类型、调用局部捕获 scope、合并已验证 ToolMessage；不执行文件修改 |
| `apps/backend/agent-server/app/agent/params/backend/lazy_workspace.py` | Task 3：在既有 aedit/awrite 执行位置协调捕获，仍只调用官方 backend 一次 |
| `apps/backend/agent-server/app/workspace_runtime/filesystem/file_capture.py`（新） | Task 3：同 generation/path 的只读有界前后像、稳定身份及证据核对；不引入模型工具 |
| `apps/backend/agent-server/app/workspace_runtime/sandbox/e2b.py` | Task 3：仅为真实 SDK adapter 接入需要时改动，不替换 AsyncE2BSandbox |
| `apps/backend/agent-server/scripts/export_presentation_contracts.py` | Task 1/2：从 Python authority 导出注释和 file-change schema |
| `apps/desktop/scripts/generate-presentation-contracts.mjs` | Task 2：现有生成链扩展，产出 schema/type；不手工写 generated 文件 |
| `apps/desktop/src/lib/agent-server/generated/presentation-contract.ts`、新增同目录 `presentation-contract.schema.json` | Task 1/2：生成产物；供安全展示 parser/runtime validator 使用 |
| `apps/desktop/src/lib/agent-server/run-activity-contract.ts`、新增 `tool-artifact-contract.ts` | Task 1/2：兼容旧 source 并独立校验可选注释；解析 artifact、绑定 identity、保留原始内容 |
| `apps/desktop/src/components/assistant-ui/elements/tool-fallback.aui.tsx`、`tool-group.aui.tsx` | Task 4/8：最少展示 props 与通用 parts 扩展；无工具种类 switch、无反向 import 项目 renderer |
| 同目录拟安装 `terminal-block.tsx`、`code-diff.tsx`，以及实际需要的官方 dependencies | Task 5/6：官方 registry 内容组件，保留原名与单份 source |
| `apps/desktop/src/components/assistant-ui/elements/tool-ui/`（新） | Task 4–8：下列分类 renderer、toolkit、共享 frame/context/presentation；各有明确复用职责 |
| `apps/desktop/src/components/MyAssistant.tsx`、`components/chat/run-activity-presentation.tsx`、`task-presentation.tsx` | Task 7/8：唯一 provider 注册、窄展示 scope、原审批与主/子会话接线 |
| `apps/desktop/src/components/assistant-ui/elements/thread.aui.tsx`、`todo-list.tsx` | Task 7：仅公共渲染 seam/Todo owner 的必要适配，不迁走 composer、状态或 Todo 列表 |
| owner 就近的 `__tests__/`、Agent `tests/agent/` 与 `tests/integration/` | 各任务自己的行为/契约测试；不为每种图标写映射镜像测试 |
| `apps/backend/agent-server/tests/fixtures/workspace_preflight_agent.py`、新增 `tests/fixtures/tool_activity_cases.py` | Task 9：现有 LangGraph HTTP fixture 提供公开消息/artifact 的新样本，无生产 mock route |
| `apps/desktop/tests/e2e/tool-activity.spec.ts`、新增 `tool-activity-tauri-checklist.md` | Task 9：真实官方 Runtime 的浏览器流程、图片及独立 Windows 验收记录入口 |

这是一个跨前后端的同一展示 feature；分为 9 个有独立验收的任务，不拆成各自声称完成的子项目。依赖顺序：`1 → 2 → 3` 为事实与证据链，`4 → 5 → 6 → 7 → 8 → 9` 为展示与集成；Task 4 可消费 Task 1/2 的稳定接口，Task 6 必须在 Task 3 证明真实捕获后才算端到端完成。

## Task 1：按调用冻结 MCP 展示信息并保持 source 兼容

**Files:** 修改文件地图中的 RunActivity、middleware/subagent factory、assembly、presentation exporter、`run-activity-contract.ts`；测试 `tests/agent/test_run_activity.py`、`test_plugin_discovery.py`、`test_params.py`、`src/lib/agent-server/__tests__/run-activity-contract.test.ts`。

**Interfaces:**

- 新 `MCPToolDisplay`（Python authority，camelCase export）：`tool_call_id`、`adapter_tool_name`、安全 `package_id/source_identity`、`plugin_display_name`（可缺）、`native_tool_name`、`title`（可缺）。不携带 endpoint、generation bearer、schema、风险、参数、结果或状态。
- `SourceActivityRecord.tool_displays: tuple[MCPToolDisplay, ...] = ()`；`RunActivityMiddleware(..., plugin_catalog: PluginToolCatalog | None = None)`；`current_activity_task_id() -> str | None` 只读公开当前已有 `_TASK_SCOPE`。
- Frontend `readToolDisplay(source: SourceActivityRecord, toolCallId: string, toolName: string): MCPToolDisplay | undefined`；身份不匹配/重复冲突返回 undefined。原 `parseRunActivityRecord(value)` 签名不变。

- [x] **Step 1：在原 owning tests 添加失败用例。** 保留 root/parallel child 原用例；新增哈希 alias、同 native 名不同插件、title 优先级、审批前/工具失败前也已发布 source 描述、无 MCP child 不增 capability。Frontend 补以下兼容断言：

  ```ts
  expect(parseRunActivityRecord(legacySource)?.recordKind).toBe("source");
  expect(parseRunActivityRecord(sourceWithBadOptionalToolDisplay)?.recordKind).toBe("source");
  expect(readToolDisplay(validSource, "call-a", wrongAlias)).toBeUndefined();
  ```

  字段默认缺失为空；损坏的可选 tool display 独立剥离，不能让合法 classification/source seal 失效。其余结构错误仍按原规则拒绝。
- [x] **Step 2：跑红。** Agent cwd：`uv run python -m pytest -q tests/agent/test_run_activity.py tests/agent/test_plugin_discovery.py tests/agent/test_params.py`；Desktop cwd：`pnpm exec jest --runInBand --runTestsByPath src/lib/agent-server/__tests__/run-activity-contract.test.ts`。预期新注释/旧 source 容错断言失败；不要把导入或 fixture 错误当作预期红。
- [x] **Step 3：实现上述接口。** 从该次响应有效 tool calls 与冻结 `tools_by_adapter_name` 精确关联；使用 `metadata.mcp.tool` 的原 MCP title/annotations/native name；包显示名只有已有安全事实才使用，否则 package ID。不额外 discovery/health check。在 full model response 形成 source 时同路发布；给 general-purpose child 传同一 catalog，不改变 search-only child 工具集合。
- [x] **Step 4：重新生成并跑绿。** Desktop cwd：`node scripts/generate-presentation-contracts.mjs`，随后重跑 Step 2 和 `node scripts/generate-presentation-contracts.mjs --check`。检查序列化 JSON 不含 endpoint/token/原参数。预期 owning tests 和生成检查全通过。
- [x] **Step 5：提交这个切片。** 精确 stage 本任务 source/tests/generated 与必要架构说明；`git diff --cached --check` 后提交 `feat: snapshot safe MCP tool display metadata`。后续任务从这里取得 descriptor，不另查当前插件目录装饰历史。

## Task 2：定义 file-change artifact 与前端安全解析链

**Files:** 新 `middleware/file_change.py`、`src/lib/agent-server/tool-artifact-contract.ts`；修改 presentation exporter/generator、generated type/schema、ToolFallback 的 artifact 兼容入口；新 `tests/agent/test_file_change_artifact.py`、`src/lib/agent-server/__tests__/tool-artifact-contract.test.ts`；扩展原 `tool-fallback.aui.test.tsx`。

**Interfaces:**

- `FileCallIdentity`：thread/logical run/branch/task/source/tool-call 身份；`FileChangeIdentity` 在此基础上增加实际 sandbox generation。不使用 transport run 作为回放匹配条件；复用 ActivityIdentity 中适用字段，不另建 Run。前端校验调用身份而非“当前 sandbox generation”，历史不能因执行环境后来重建而失效。
- `FileChangeRecordV1`：`operation: "edit" | "write"`、安全 `/workspace` virtual path、identity、`evidence: "available" | "unavailable"`、成功的完整 UTF-8 `before_text/after_text`（仅确认新建可 before=null）、真实 `occurrences`（若存在）或安全 `reason`。available/unavailable 用 Pydantic 判别 union，unavailable 不保留残缺 snapshots。
- `FileChangeArtifactV1`：`kind="file-change"`、`version=1`、`file_change: FileChangeRecordV1`、`original_artifact: Any`；`attach_file_change(message: ToolMessage, record: FileChangeRecordV1) -> ToolMessage` 保留原 content/status/tool_call_id。
- `selectToolArtifact(artifact: unknown, expected: FileCallIdentity | undefined): { fileChange?: FileChangeRecordV1; originalArtifact: unknown }`。只解开已验证的 file-change/media-delivery envelope，最多 4 层；非法/过深时无 fileChange，不把任意对象当 envelope。原媒体恢复保持原规则。

- [x] **Step 1：写失败测试。** 覆盖完整 available、unavailable、原 `exit_code`、原媒体 envelope 内外两种组合、错误 result、损坏可选证据、identity 交叉污染和 JSON 序列化回放。

  ```python
  wrapped = attach_file_change(message, available_change)
  assert wrapped.content == message.content
  assert wrapped.status == message.status
  assert wrapped.artifact["originalArtifact"] == message.artifact
  assert "beforeText" not in str(wrapped.content)
  ```

  前端用真实官方 converter 验证 artifact 到 tool part 的保留；错误 artifact 不导致原 MCP 图片/文本消失。复用现有媒体 schema，不复制它的类型。
- [x] **Step 2：跑红。** Agent：`uv run python -m pytest -q tests/agent/test_file_change_artifact.py tests/agent/test_media_checkpoint.py`；Desktop：`pnpm exec jest --runInBand --runTestsByPath src/lib/agent-server/__tests__/tool-artifact-contract.test.ts src/components/assistant-ui/elements/__tests__/tool-fallback.aui.test.tsx`。
- [x] **Step 3：实现权威 schema 与解析。** `PresentationContract` 增加 `file_change_artifact: FileChangeArtifactV1`；generator 在现有 type export 外输出相同 Python schema 的 JSON，并导出上文 MCP/display、file-change/identity 的生成类型，validator 用仓库已有 Ajv2020。新增事实序列化以 UTF-8 bytes 限制 1 MiB；原 artifact 保持原样与原限制。ToolFallback 仅调用 lib parser 取得原 artifact 继续原媒体/错误展示，不 import `elements/tool-ui/`。
- [x] **Step 4：跑绿并核对契约。** `node scripts/generate-presentation-contracts.mjs`，重跑 Step 2、`node scripts/generate-presentation-contracts.mjs --check` 和 `pnpm run check:media-result-contracts`。确认模型 content、审批及媒体公开 contract 无新增快照字段。
- [x] **Step 5：提交。** 仅 stage 本任务文件；提交 `feat: add validated file change presentation artifacts`。此任务只证明契约可组合，不能报告真实 diff 已接通。

## Task 3：在实际已授权编辑位置捕获、验证并持久化前后像

**Files:** 实现新 `app/workspace_runtime/filesystem/file_capture.py` 与 Task 2 的 `file_change.py` middleware；修改 `lazy_workspace.py`、middleware/subagent factory、assembly（`sandbox/e2b.py` 仅确需 SDK adapter 时）；新 `tests/agent/test_file_change_capture.py`、`test_file_change_middleware.py`、`tests/integration/test_file_change_roundtrip.py`；扩展 `test_lazy_workspace_backend.py`、`test_approval_hitl_integration.py`。

**Interfaces:**

- `capture_file_snapshot(sandbox: AsyncSandbox, virtual_path: str, *, limit_bytes: int = 262144) -> FileSnapshot` 为 async；内部事实包含完整 bytes 或 missing/unavailable、规范路径、稳定文件身份和安全 reason，不整体传到 Frontend。
- `FileCaptureScope(identity: FileCallIdentity)` 为调用局部 ContextVar scope，result 在退出时清理；此时不要求/查询尚未创建的 sandbox generation。`FileChangeMiddleware.awrap_tool_call(request, handler)` 用标准 handler 关联该 tool call 的唯一 source，不从别名/数组位置猜 identity；后端被实际允许执行并惰性取得 session 后，才用真实 generation 形成 FileChangeIdentity。
- `capture_mutation(*, scope: FileCaptureScope, session, path: str, operation: Literal["edit", "write"], invoke: Callable[[], Awaitable[EditResult | WriteResult]], expected_input: Mapping[str, object]) -> EditResult | WriteResult` 为 async；返回原 backend result，证据写到该次 scope，不修改官方结果类型。

- [x] **Step 1：添加失败测试与可控 fake。** fake session/backend 记录 `read_before → invoke_once → read_after`；审批未允许、拒绝、local read-only mount、无匹配 source 或无 file permission 时不提前启动 Workspace/读文件。已实际写入后的捕获超时或序列化失败只降级证据，`backend.aedit` 计数仍为 1。

  ```python
  assert backend.edit_calls == 1
  assert result.content == original_success_content
  assert change.before_text == before_exact
  assert change.after_text == after_exact
  assert denied_session_factory.call_count == 0
  ```

  同时覆盖 replace_all、多次连续编辑、同路径并行/规范化别名、异文件并行、shell 混入/替换 inode、symlink/越界、二进制/非 UTF-8、空文件、零变化、LF/CRLF/尾换行、256 KiB 边界与 1 MiB JSON 膨胀；取消不标成功。
- [x] **Step 2：跑红。** Agent cwd：`uv run python -m pytest -q tests/agent/test_file_change_capture.py tests/agent/test_file_change_middleware.py tests/agent/test_lazy_workspace_backend.py tests/agent/test_approval_hitl_integration.py`。预期正常可捕获场景缺失证据而失败，不用全 unavailable 实现过关。
- [x] **Step 3：实现只读捕获 owner。** 在现有执行环境 owner 使用官方 E2B SDK，对该个文件执行固定、受限的只读捕获 helper；沿用 `filesystem/helper.py` 的 lstat/regular-file/stable-identity 思路。helper 校验 `/workspace` 及父目录、不跟 symlink/多 hardlink，读取最多 `limit_bytes+1`，比较读取前后身份，不通过分页 read_file 或无界 adownload 缓冲大文件。通过 SDK 结构化输入或编码参数传安全路径，不拼接用户 shell 文本、不使用私有 SDK/官方 edit helper、不新增模型工具或通用 process API。
- [x] **Step 4：将捕获连接到既有 aedit/awrite。** middleware 仅在与原 source 精确关联后建立调用局部 scope；真正读取仍在 LazyWorkspaceBackend 被许可/gate 调用之后。capture middleware 放在既有 approval middleware 外侧，建立 scope 时不做 Workspace I/O；合并在 ExecutionGate 确认返回之后，gate 失败/unknown 时丢弃成功证据。写入继续委托同一官方 backend 恰好一次，验证后像与原输入、真实 occurrences、官方当前换行语义一致；同 generation/规范路径互斥由现有执行 owner 持有并清理，root/具备同能力 child 共享。非 ToolMessage 的标准 Command 返回保持原样，不重写 framework 更新。缺失证据不改变工具执行结果，无法排除竞争时 reason=`evidence_conflict`。
- [x] **Step 5：通过标准 ToolMessage 回放验证跑绿。** 合并 artifact 并随原 checkpoint 持久化；不把证据加到 source 注释、模型 content、全局缓存或新 HTTP API。执行 Step 2 加 `uv run python -m pytest -q tests/integration/test_file_change_roundtrip.py tests/agent/test_media_checkpoint.py tests/agent/test_params.py`；使用编译后的真实官方 graph 检查 root/child/审批恢复/JSON checkpoint roundtrip 和捕获异常不重放动作。write_file 只有已验证缺失前像才能标新建，其他场景使用原内容/结果布局。
- [x] **Step 6：提交并同步 Agent 架构。** 更新 `apps/backend/agent-server/docs/architecture.md` 的捕获 owner、artifact、权限次序和本机写回区别；遵守已有并行改动，只提交本任务 hunks。提交 `feat: capture authorized file edits for replayable diffs`。真实 E2B gate 留到 Task 9，不以 fake filesystem 代替。

## Task 4：共享行头、类别/状态与 MCP/未知回退

**Files:** 新 `elements/tool-ui/tool-presentation.ts`、`tool-ui-context.tsx`、`tool-call-frame.tsx`、`mcp-tool-ui.tsx`、`tool-fallback-router.tsx`；最小修改原 `tool-fallback.aui.tsx`；新该子目录 `__tests__/tool-presentation.test.ts`、`tool-call-frame.test.tsx`、`mcp-tool-ui.test.tsx`。

**Interfaces:**

- `ToolUIScope` 只读包含适用 thread/logicalRun/branch/task/source identity、`liveRunning: boolean`、`readOnly: boolean`、原 `externallyOwnedApprovalIds` 与按实际 callId 查 MCP descriptor；无 messages/result/approval 副本。`ToolUIContextProvider` 是展示 context，不是第二 runtime。
- `presentTool(part: ToolCallMessagePartProps, scope: ToolUIScope): ToolPresentation`；结果包含 `category`、类型 `Icon`、安全 `title`、独立 `stateLabel`、`failed`、`liveRunning`、有序去重所需 `actionKind`/安全 MCP 身份。
- `ToolCallFrame({part, children}: {part: ToolCallMessagePartProps; children: ReactNode}): ReactElement`；组合官方 Root/Trigger/Content/Error/Approval；`MCPToolUI` 和 `ToolFallbackRouter` 都满足官方 `ToolCallMessagePartComponent`。

- [x] **Step 1：先写可见行为测试。** 不把 icon 名表再抄一遍做断言；验证左图标在 running/complete/isError/cancelled 间不变、文本和独立状态正确，MCP 未识别来源走 generic，损坏部分 argsText 可读，旧历史 running 且 scope 不 live 时无 shimmer。

  ```tsx
  expect(screen.getByTestId("tool-type-icon")).not.toHaveClass("animate-spin");
  expect(screen.getByTestId("tool-action-label")).toHaveClass("shimmer");
  // rerender 同 call 的 complete / historical running
  expect(screen.getByTestId("tool-action-label")).not.toHaveClass("shimmer");
  ```

  媒体 envelope、MCP JSON/文本/真实多媒体块、空结果、error 与未知 fallback 全部保留；禁止渲染预览假媒体和模拟状态按钮。
- [x] **Step 2：跑红。** Desktop：`pnpm exec jest --runInBand --runTestsByPath src/components/assistant-ui/elements/tool-ui/__tests__/tool-presentation.test.ts src/components/assistant-ui/elements/tool-ui/__tests__/tool-call-frame.test.tsx src/components/assistant-ui/elements/tool-ui/__tests__/mcp-tool-ui.test.tsx`。
- [x] **Step 3：实现共享接口与官方最小 props。** ToolFallback.Trigger 增可选 `icon?:` React SVG component、`title?: string`、`stateLabel?: string`、`liveRunning?: boolean` 展示 props，类型定义留在上级 owning source，旧调用不传仍兼容；Args/Result/媒体/审批内部实现沿用。分类仅在 `tool-presentation.ts`，上级官方文件不 import 子目录。标题匹配技能/记忆使用真实 mount 边界，`/skills-other` 仍是普通文件。MCP 描述只能通过 Task 1 resolver 获取。
- [x] **Step 4：使新测试与原 Fallback 测试通过。** tool row 标题复用 `shimmer motion-reduce:animate-none`，不得自建动画循环或闪烁频率。Root owner 已接管审批时 frame 省略该动作，只读 scope 不出现审批/重试按钮；Task 7 进一步做集成测试。
- [x] **Step 5：提交。** 同步 Desktop design-system 中已定行头/状态/闪光规范，提交 `feat: add shared semantic tool rows and MCP renderer`。不把 renderer 注册到 provider 前就声称完整调用已切换。

## Task 5：命令、文件、查询与搜索分类内容

**Files:** 官方 registry 安装 TerminalBlock 及按需代码/Web Search；新 `run-command-tool-ui.tsx`、`file-content-tool-ui.tsx`、`query-results-tool-ui.tsx`、`web-search-tool-ui.tsx`、`knowledge-search-tool-ui.tsx`；新 `__tests__/classified-tool-ui.test.tsx`。确需安全数据 shape 校验的 helper 留在各 owner，不新建 schema 仓库。

**Interfaces:** 依次导出 `RunCommandToolUI`、`ReadFileToolUI`、`WriteFileToolUI`、`QueryResultsToolUI`、`WebSearchToolUI`、`KnowledgeSearchToolUI`，均为官方 `ToolCallMessagePartComponent`；Read/Write 两个薄适配同文件复用一个内容视图。通过 Task 4 frame/context 和 Task 2 artifact selector 消费公开 part。

- [x] **Step 1：先写分类内容测试。** 命令参数与合并输出同面板，exit_code null/取消不得成功；文件带实际范围且文本不被当指令执行；write 成功不推断先前不存在；ls/glob/grep 结构未知时完整保留文本；web 只有真实安全 URL；知识只有已有证据。验证“参数+结果”的语义与空/失败/部分 JSON，不要求每类两块 JSON。
- [x] **Step 2：跑红。** `pnpm exec jest --runInBand --runTestsByPath src/components/assistant-ui/elements/tool-ui/__tests__/classified-tool-ui.test.tsx`。
- [x] **Step 3：通过官方 CLI 安装需要的内容组件。** 从 Desktop cwd 先 `pnpm dlx shadcn@latest view "@assistant-ui/elements-terminal-block"`，检查 `add ... --dry-run` 后 `pnpm dlx shadcn@latest add "@assistant-ui/elements-terminal-block"`；代码/Web Search 仅在现有能力不足且实际形状适配时同法安装。核对 registry path/target/type、当前 package exports 与 Windows 展平问题，用原生 Move-Item 归位单文件，不改 alias、不覆盖无关现有组件、不留下副本。依赖/lock 变化属于本任务，UI 字体和配色使用已有 tokens。
- [x] **Step 4：实现分类内容并跑绿。** 直接核对已安装 Deep Agents FilesystemMiddleware 的实际 model-facing content：不可把官方格式化文本强行 JSON.parse 成结构化查询，不为展示修改其 schema。TerminalBlock 若默认 exit0/演示逐行揭示会伪造事实，最小扩展官方 source 支持未知/未完成状态，结果仅随真实返回更新。用 spec 10.2、10.5 的 panel/header/footer、核心参数可见、12–16px 参考间距和滚动层级；安装组件的默认外观通过公开 className/props 适配确认图，不复制网站样例。
- [x] **Step 5：重跑 owning tests 与 typecheck 并提交。** 加原 `tool-fallback.aui.test.tsx` 确保媒体/审批未回归；执行 `pnpm run typecheck`。在 `apps/desktop/docs/frontend-engineering.md` 记录项目 renderer 与官方 source 的单向依赖及更新边界，提交 `feat: render classified command file and search details`。

## Task 6：真实 unified diff 与异常证据展示

**Files:** 官方安装 `elements/code-diff.tsx`；新 `elements/tool-ui/edit-file-tool-ui.tsx`、`file-change-view.ts` 及 `__tests__/file-change-view.test.ts`、`edit-file-tool-ui.test.tsx`；必要依赖只加入 Desktop package/lock。

**Interfaces:** `buildFileChangeView(record: FileChangeRecordV1): FileChangeView` 在 `file-change-view.ts` 导出；view 是 `kind: "diff" | "unchanged" | "unavailable"` 的判别 union，diff 分支为官方 `DiffLine[]`、真实 additions/deletions、只读安全 filename，unavailable 分支不含统计。原执行结果仍由 renderer 从原 part 读取。`EditFileToolUI: ToolCallMessagePartComponent`；Task 5 的 write 适配可复用该 view，限真实验证的创建/覆盖。

- [x] **Step 1：写差分与交互失败测试。** 使用两个真实完整文本构造 Task 2 record，验证 replace_all 多处、两次编辑各自快照、旧历史无 artifact、UTF-8/CRLF/LF/尾换行/空文件/零变化、不匹配 identity、unavailable/conflict。用精确简单差分锁定真实数量：

  ```ts
  expect(view.additions).toBe(1);
  expect(view.deletions).toBe(1);
  expect(unavailableView).not.toHaveProperty("additions");
  expect(screen.getByText("此调用的差异不可用")).toBeVisible();
  ```

  输入中的 old/new 本身不能触发“已应用”diff；failed/running/approval/cancelled 不显示成功 +/−；展开不读取文件或执行工具。另测大小未超 256 KiB 但差异密集的输入：计算超时使用 unavailable view，保留真实成功结果，不冻结页面或显示部分统计。
- [x] **Step 2：跑红并查看官方 CodeDiff。** `pnpm exec jest --runInBand --runTestsByPath src/components/assistant-ui/elements/tool-ui/__tests__/file-change-view.test.ts src/components/assistant-ui/elements/tool-ui/__tests__/edit-file-tool-ui.test.tsx`。按 Task 5 同法 view/dry-run/add `@assistant-ui/elements-code-diff`，原名放 elements 根层。
- [x] **Step 3：实现纯展示差分。** 采用成熟 [jsdiff](https://github.com/kpdecker/jsdiff) 的 `diff` 包与 `structuredPatch`，上下文 3；使用其公开 `timeout: 100` 毫秒计算界限，返回 undefined 时显示“此调用的差异不可用：展示计算超限”，不画半份统计。只添加 Desktop 必要依赖及其所需类型；从已验证完整文本产生官方 `DiffLine[]`，剔除 patch 元数据行，不把 `No newline at end of file` 当增删。保留真实字节换行差异的说明，LF/CRLF-only 变化不得写“无内容变化”；若官方 DiffLine 无公开行号 seam，不虚构行号。前后文本均相同才显示“无内容变化”。
- [x] **Step 4：实现 renderer 并跑绿。** 文件头 + `+N −N`、浅红/浅绿 unified 行、底部原替换结果与 replace_all、额外参数的小型 disclosure；低饱和深色和 `−/+` 标记对齐确认图。捕获状态 unavailable 显安全原因及原结果，原媒体/其他 artifact 继续显示。重跑 Step 2 与 `pnpm run typecheck`。
- [x] **Step 5：提交。** 同步 design-system 的只读 diff 与 unavailable 样式，提交 `feat: show verified per-call file diffs`。在 Task 9 的真实 E2B gate 前，只能报告 deterministic 验证。

## Task 7：官方 toolkit 与根/子会话的完整接线

**Files:** 新 `elements/tool-ui/toolkit.ts`、`__tests__/toolkit.test.tsx`；修改 `MyAssistant.tsx`、`chat/run-activity-presentation.tsx`、`task-presentation.tsx`、必要 Thread 公共 seam 与 Todo owner；扩展原 root/task tests 和 Todo owning tests。

**Interfaces:** `createToolUIToolkit({TaskToolUI, TodoToolUI}: {TaskToolUI: ToolCallMessagePartComponent; TodoToolUI: ToolCallMessagePartComponent})` 返回普通 `defineToolkit` 对象。原 `task-presentation.tsx` 导出 `TaskToolUI`（复用 DelegationTool/现有选择入口）；原 `todo-list.tsx` 导出 `TodoToolUI`（复用当前 owner，不复制计划）。`MyAssistant` 组合点注入稳定引用，toolkit 不反向 import MyAssistant/Task owner。

- [x] **Step 1：用真实官方 Runtime 写失败测试。** `useExternalStoreRuntime + AssistantRuntimeProvider + AuiConfig/Tools` 复用原 tests 的绑定方式。断言同类注册共享同一 renderer，root/readonly child 都生效，显式注册的第三方 `part.toolUI` 优先，未匹配动态 MCP 走 MCPToolUI，其余 generic。approval owned call 恰好 1 个原审批卡，registered UI 内无第二套允许/拒绝；child 无动作。计划/委派无重复列表且保留原侧栏导航。
- [x] **Step 2：跑红。** `pnpm exec jest --runInBand --runTestsByPath src/components/assistant-ui/elements/tool-ui/__tests__/toolkit.test.tsx src/components/chat/__tests__/run-activity-presentation.test.tsx src/components/chat/__tests__/task-presentation.test.tsx src/components/chat/__tests__/approval-presentation.test.tsx`。
- [x] **Step 3：注册并连接公开 seam。** 条目：execute→RunCommand，read_file→ReadFile，write_file→WriteFile，edit_file→EditFile，ls/glob/grep→QueryResults，web_search→WebSearch，search_knowledge→KnowledgeSearch，task/write_todos→注入的原 owner。仅 `type:"backend", render`，不复制参数 schema 或设置 execute。用 `AuiConfig({tools:Tools({toolkit})})` 配置现有唯一 AssistantRuntimeProvider；scope 中提供 Task 4 的只读投影。Fallback router 只接未注册部分，原 `part.toolUI ?? fallback` 优先级保持。
- [x] **Step 4：核对子会话实际 scope 并跑绿。** 现有 `ReadonlyThreadProvider` 内必须能解析同一 toolkit；若只读 scoped client 不继承工具资源，在该现有 scope 的官方配置/资源 seam 配相同 toolkit，不能另建 runtime。运行 Step 2、原 Todo test、`pnpm run typecheck`；校验目录不存在循环 import，原只读回放/审批焦点恢复测试通过。
- [x] **Step 5：提交并同步 Desktop 架构。** `apps/desktop/docs/architecture.md` 记录实际 toolkit/context/router 和 child 能力；提交 `feat: wire official tool renderers across chat scopes`。

## Task 8：工具组语义摘要、稳定开闭与组/行闪光

**Files:** 修改 `tool-presentation.ts`、`chat/run-activity-presentation.tsx`、必要 Task/Thread 原组合 seam、`elements/tool-group.aui.tsx`；新 `tool-ui/__tests__/tool-group-behavior.test.tsx`；扩展原 group/root tests。

**Interfaces:** 在共享 presentation 导出 `summarizeToolGroup(parts: readonly ToolCallMessagePartProps[], scope: ToolUIScope): GroupPresentation` 和 `toolGroupKey(identity: GroupIdentity): string`。GroupIdentity 精确包含 thread、logicalRun、branch checkpoint、task scope、sourceMessageId、firstToolCallId；结果含首类型 Icon、有序去重摘要、全部调用派生状态/异常数与 liveRunning。RunActivity 原 owner 内保存 `Map<groupKey, boolean>` 的本次挂载手动开闭选择，不做消息或状态缓存。

- [x] **Step 1：写时间顺序与身份失败测试。** source 尚未封口时第一条完成但后续 streaming 追加，组不提前关闭；封口且全部 terminal 才自动关闭。手动开/关都抵抗增量与审批恢复；换 branch/task/thread 不串组；unmount/reload 使用历史默认，外层 RunActivity 开闭不重置仍存活的组选择。isError 在非最后一条也计入；commentary/source 之间不合组。
- [x] **Step 2：增加新 shimmer 断言并跑红。** live call 标题和 live group 摘要都有 `shimmer`；收起运行组后摘要仍有；一条完成另一条仍 running 时仅后者及组有；terminal/approval/cancelled/disconnected/history 不持续闪光。`prefers-reduced-motion` 无动画但运行文字可见。跑 `pnpm exec jest --runInBand --runTestsByPath src/components/assistant-ui/elements/tool-ui/__tests__/tool-group-behavior.test.tsx src/components/chat/__tests__/run-activity-presentation.test.tsx`。
- [x] **Step 3：实现摘要与受控官方组件。** 用 source record 的 full-response 发布作为封口，不等整轮结束；legacy 使用可信原消息流结束/已载入历史信号保守处理。首类型稳定，按实际出现顺序去重，MCP 按安全插件身份汇总；错误/待审批计数来自全部 calls。ToolGroupTrigger 只增可选 Icon/摘要/独立状态/active 参数，不 import 产品分类逻辑；保留官方 Root/Content/动画/键盘。
- [x] **Step 4：实现开闭与闪光并跑绿。** `open = manualChoice ?? automaticDefault`；没有可靠身份时保留安全默认，不使用数组 index/count/transportRun 造 key。active 仅为真实 live running，内外标题统一现有 tw-shimmer；不使用 spinner 替换类型图标、不新建 timer。测试原官方折叠是否卸载内容，用其公开保留挂载 seam 或当前 owner 最少 UI 选择保存维持单次详情选择，避免重开组后全丢。重跑 Step 2 与 Task 4 title 测试。
- [x] **Step 5：提交。** 更新 design-system 的组摘要/闪光与手动优先规则，提交 `feat: add semantic tool groups and live shimmer`。

## Task 9：真实 Runtime 视觉、历史/权限链路与最终门禁

**Files:** 新 `tests/fixtures/tool_activity_cases.py`，由现有 `workspace_preflight_agent.py` 引用其公开样本；扩展 `tests/e2e/tool-activity.spec.ts`；新 `tests/e2e/tool-activity-tauri-checklist.md` 和 `tests/live/test_file_change_capture.py`；同步 spec 第 14 节列出的长期文档，不创建永久 feature 流水账。

**Interfaces:** fixture 使用真实 `AIMessage`/`ToolMessage`、Task 1 source annotations、Task 2 artifact 类型和标准 SDK HTTP/stream；不让 product renderer 识别 fixture 名或新增生产 route。live test 使用已有 E2B/Workspace fixture 与 `@pytest.mark.live`，独立显式开关 `RUN_FILE_CHANGE_CAPTURE_LIVE=1`，默认 skip、不自动读取并输出凭据。

- [x] **Step 1：为已确认样式新增浏览器失败场景。** 15 个类别逐类展开，核对核心输入与返回内容同时可见、主/子会话、MCP 同名来源、原媒体查看、真实 captured fixture diff 刷新后不变、取消/审批/断流/错误摘要。用 controlled fixture 分阶段 SSE 验证 source 封口与手动开闭，避免任意 sleep 证明状态。新增组收起后仍 shimmer、部分完成停止对应行、减少运动无动画的可见/样式断言。
- [x] **Step 2：在现有 config 跑红并补齐 fixture。** Desktop：`pnpm exec playwright test tests/e2e/tool-activity.spec.ts`。需要子会话独立 fixture 时沿用现有 `KNOWLEDGE_E2E_FIXTURE` 配置和 `subagent-sidebar.spec.ts`，不复用错误 server 或共享全局 fixture 并发。预期新增行为失败，其他已存在用例不改断言迎合新 UI。fixture snapshots 可合成，但不能据此声称 Task 3 实际捕获成功。
- [x] **Step 3：截图验收并跑绿。** 使用当前产品页面和官方 Runtime，按确认图核对行头、缩进、面板、间距、颜色、diff、MCP 双区与网页轻列表；浅/深主题、窄窗口、键盘、长内容/复制/媒体查看、console 均检查。截图保存在测试输出/会话产物目录，不提交预览评审控件或大量生成图片；Task 3 的集成测试另证明 artifact 来源。没有真实数据的耗时/行号/统计应省略。
- [x] **Step 4：添加并执行独立受控 live gate。** 新 live test 从真实已授权 Workspace 工具进入官方 edit backend，只编辑该测试 generation 的合成文件；验证正常 UTF-8 diff、replace_all、CRLF、连续编辑、并发冲突、checkpoint 回放，记录实际 execute 次数。仅在用户授权实际 E2B/可能费用后执行；未授权就清楚列为未运行，不把整任务声称为真实环境已验证。Windows Tauri 清单分别记录实际内置/MCP UI、只读/审批、缩放与主题；RFEM/Rhino 外部操作需要明确具体授权，不用破坏性修改测试 UI。
- [x] **Step 5：运行 owning scope 的最终检查。** 除新 focused 集合外，Agent cwd `uv run python -m pytest -q`；Desktop cwd `pnpm run typecheck`、`pnpm test`、`pnpm run lint`、`pnpm run format:check`、`pnpm run build`、`pnpm run test:e2e`、`node scripts/generate-presentation-contracts.mjs --check`、`pnpm run check:media-result-contracts`。不修复/format 并行任务无关失败；记录本次完整输出、归属及未执行限制，不能沿用历史通过数。
- [x] **Step 6：同步长期文档和收尾提交。** 更新 `docs/status.md`、`docs/CHANGELOG.md`、`docs/development/testing.md`、Desktop design-system/frontend-engineering/architecture、Agent architecture，按实际实现和检查证据写“已接通/部分实现/未验收”。代码修改后从根运行 `graphify update .`；根运行 `pwsh -NoProfile -File scripts/check-docs.ps1` 及受影响 path 的 `git diff --check`。只 stage 预期文件与 hunks，审阅 staged diff 后提交 `test: verify tool activity UI and document evidence`。任务完成报告列出剩余真实 E2B/原生 gate，未执行不得计为通过。

## 开始实施前与交付判断

本文自检覆盖：spec 1–6 的全类别/图标/官方 seam → Task 4–7；7–9 的摘要/身份/开闭 → Task 8；10 的分类内容和已确认视觉 → Task 5/6/9；11 的 MCP/文件事实与安全 → Task 1–3；12 的目录/注册 → 文件地图和 Task 4–7；13/14 的验收与文档 → 各 owning tests 和 Task 9。追加运行中工具/组 shimmer → Task 4/8/9。

执行阶段先确认 spec 与本 plan 的版本，再逐任务红/绿/提交；不得在写计划阶段安装组件或运行 live gate。整体架构、图标、15 类展开视觉、真实 diff 和 shimmer 是固定要求，具体源文件行号、官方安装产生的辅助文件、合理内部 helper 拆分与语义 theme token 可按实施时的真实版本调整。出现公开扩展点无法满足的实质缺口时，说明证据与影响，不以复制官方执行器或新增 runtime 绕过。

本次用户已明确选择当前会话直接执行，不使用子智能体或隔离分支。未执行的原生/工程软件验收按执行记录保留限制，不计为通过。

提交后补充回退验收：已识别的 v1 file-change envelope 即使其可选 diff 事实损坏，也继续解析并独立校验原媒体/原 artifact；无有效 evidence tag 时不能显示差异统计，缺省 originalArtifact 仍兼容。补充集合 `17 passed`，最后边界集合 `10 passed`，typecheck、构建和 lint 通过。

最终逐项审计：Tasks 1–3 的冻结来源、artifact 权威与执行后真实捕获；Tasks 4–7 的全部类别、官方组件/注册、原审批与只读 owner；Task 8 的封口/手动优先/闪光；Task 9 的浏览器、真实 E2B、全量检查、文档与提交均已对账。按 Task 9 Step 4/6 的条件门禁规则，未执行的原生工程联合验收保留限制，不伪称通过，也不为完成 UI 验收操作用户当前工程文档。

2026-10-31 补充原生基础 smoke：现有 Tauri debug 窗口加载当前前端与已有会话历史，确认原生上下文、1280×840 viewport、历史无持续 shimmer；未发起新模型或工程工具调用。此项仅替代“尚未启动原生窗口”的旧记录，不覆盖工具详情交互、系统缩放或 RFEM/Rhino 联合验收，详见原生清单。
