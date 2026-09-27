# Composer Skill / Plugin References Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking. 当前执行方式为在本会话逐项实施；未经用户要求，不启用 subagent、不创建 worktree、不 stage/commit。

**Goal:** 在主/编辑 Composer 中以 `/` 选择技能、`@` 选择插件，插入官方原子胶囊；用户发送后由现有 Agent 按明确技能选择和插件偏好处理。

**Architecture:** Frontend 使用官方 Trigger Popover、mention adapter、默认 formatter、Lexical 和 DirectiveText，组合集中在现有 Thread。引用通过唯一 `useStreamRuntime` 的 `messages[].content` 发送；Agent 使用官方 `@wrap_model_call` 追加经目录确认的选择上下文，复用 SkillsMiddleware/read_file、MCPAdapter 和 LangGraph 持久化。只新增必要的应用接线与测试，不建立新的引用 runtime、目录或协议。

**Tech Stack:** Next.js static export、React、assistant-ui、Lexical、shadcn/base-nova、lucide-react；Deep Agents 0.7.18、LangChain 1.4.2、LangGraph 1.2.11；Jest、Playwright、pytest。

**Spec:** [Composer 技能与插件引用设计](../specs/2026-09-27-composer-skill-plugin-references-design.md)。执行前阅读完整 spec；本计划不授权实现其未解决的附加要求。

状态：2026-09-27 编写并自审；任务均未实施，命令是未来验证步骤，不是通过记录。文件路径相对仓库根 `D:/AI/Opendesign`；命令按各任务指定工作目录执行。

## Global Constraints

- 范围为 Desktop Frontend、Agent Server、documentation/testing；Tauri Core、Business API、Provider 协议保持现有边界。
- 官方安装文件在 `apps/desktop/src/components/assistant-ui/elements/`；`LexicalComposerInput` 从 npm 包直接 import。保留 `components.json` 的 `base-nova`、aliases、style-aware registry。
- 默认 wire 为 `:type[label]{name=id}`。`/` 和 `@` 均使用 `.Directive`，选中零次 run，主动发送一次提交；不使用 `.Action` 或第二个发送监听器。
- 使用 `unstable_useMentionAdapter({ items, includeModelContextTools: false })` 与默认 formatter；无分类、无来源列、无自写 matcher/formatter/键盘状态机。
- 面板标准总高度 `320px`、shell 宽度 `100%`、上方间距 `8px`；主 shell 最大 `48rem`。标题固定、列表内部滚动；窄/矮窗口不超出可用空间。
- 技能图标直接 `import { Boxes } from "lucide-react"`；插件引用已有 `/plugin-icons/rhino.svg`、`/plugin-icons/dlubal-rfem.svg`，不新建图标模块。
- 主/编辑 Composer 各有独立 Trigger Root；保留原 draft、Send gate、model runConfig、附件、Dictate、取消与历史编辑能力。
- 技能仅展示 `installed + synced + enabled`；插件仅展示 attached、工具查询成功、至少一个 `enabled` 且 approval 非 `block` 的条目。
- 唯一 runtime、权威 Agent state 与原消息保持原 owner。无 `selectedSkills/selectedPlugins` 传输字段，无引用 metadata/config/context 协议、selection Store 或 checkpoint schema。
- 模型指令层面明确指定技能、优先插件；不保证首个模型调用前全文加载，不额外缩减已授权 tools，不使用 `tool_choice="required"`。
- 不新增 32 处引用、64/256 KiB、8192 tokens 等限额；不重写既有技能快照、权限、审批、连接 generation 或恢复逻辑。
- 本工作树存在其他任务的权限/恢复变更，尤其 `agent.py`、`run_context.py`、approval、package.json、架构文档。实施前核对差异，只修改本功能片段；不覆盖、清理或全仓 format。
- 依赖升级限定在官方组件所需的兼容集合。React/Core/Store 不能重复解析；所有 Lexical peers 使用同一兼容版本。spec 中版本是候选，Task 1 取得实际锁文件后才成为实施基线。

## Review Focus

1. **旧目录异步响应覆盖新连接：** 换 connection/generation 后旧响应不可重新提供候选；Task 2 使用可控 Promise 验证。
2. **编辑框与主输入同时存在、中文 composition：** 不串草稿、不重复插入或提交；Task 3/6 分别做组件及真实浏览器事件验证，原生输入法留待 Task 7。
3. **正文与附件共用 HumanMessage：** 字符串和 content blocks 均可接收；file/image 不解析，来源不明的文本附件不宣称已隔离；Task 1/4/6 固定其实际表现。
4. **resume、重试与历史无引用新消息：** 定位当前分支用户任务，保留原系统 blocks 与历史；Task 4/5 覆盖，无新增引用恢复记录。
5. **菜单打开期间技能停用／插件失去 generation：** 可见状态刷新、发送时目录确认和执行门禁分别验证；Task 2/4/5 不允许同名替换或权限放宽。

## 已知差异与实施条件

| spec 中的差异 | 计划中的处理 |
| --- | --- |
| 完整 Markdown 代码/引文/转义保护 | Task 1/4/6 记录官方实际解析结果；基础接入不编写 CommonMark AST 或保护插件。不得报告材料完全隔离。 |
| 文本附件缺少来源标记 | Task 1 验证实际 adapter/transport；若无法区分，不猜测正文来源，记录受影响输入。新增协议或保护扩展需单独讨论。 |
| 每个插件在输入与历史胶囊上都有品牌图标 | 菜单满足；胶囊采用官方公开能力和 fallback，不改 type、options 或自行 renderer。 |
| 超过 50 项必须虚拟化的仓库规则 | Task 1 核对实际数量和官方能力。超过阈值且官方仍无支持时，暂停该大列表交付并报告规则冲突，不截断目录或新增虚拟化实现。 |
| Lexical 附件、语音、ARIA、Send gate 兼容 | 现有实际启用功能必须通过回归；若官方组合存在阻断缺口，停止该迁移的交付，保留草稿/现有能力，提交具体证据与取舍。 |

以上差异不阻止独立的安装核查、数据接线或后端测试，但未满足项不得被算作完成。计划不将“记录限制”改写为“全部产品要求通过”。

## 文件归属

| 文件/目录 | 动作与职责 |
| --- | --- |
| `apps/desktop/package.json`、`pnpm-lock.yaml` | 仅兼容官方组件所需的依赖变化。 |
| `apps/desktop/src/components/assistant-ui/elements/composer-trigger-popover.aui.tsx` | 官方 CLI 安装；限定的布局 CSS/展示 JSX 改动。 |
| 同目录 `directive-text.aui.tsx`、`directive-text.tsx`；`apps/desktop/src/components/ui/badge.tsx` | 官方直接/传递安装；已有则审查差异，保持官方 API。 |
| `apps/desktop/src/components/MyAssistant.tsx` | 读取现有目录、查询工具并向 Thread 传 items/状态/refresh。 |
| `apps/desktop/src/hooks/use-skill-catalog.ts` | 复用当前 hook；修正本功能可证明的 stale response 问题，不新建 Provider。 |
| `apps/desktop/src/components/assistant-ui/elements/thread.aui.tsx` | props 下传、官方触发组合、主/编辑 Lexical、用户消息 DirectiveText。 |
| `apps/backend/agent-server/app/agent/params/middleware/factory.py` | 在既有装配中定义并注册最小引用 middleware；helper 留在本文件。 |
| `apps/backend/agent-server/app/agent/plugin_runtime/registry.py`、`catalog.py`、`params/skills/registry.py` | 只读复用来源，不预设修改；现有公开信息足够时不添加字段。 |
| `apps/desktop/src/components/assistant-ui/elements/__tests__/composer-references.test.tsx` | 新建官方组合、格式兼容测试；同目录现有 `thread.aui.test.tsx` 做迁移回归。 |
| `apps/desktop/src/components/__tests__/MyAssistant-references.test.tsx`；`apps/desktop/src/hooks/__tests__/use-skill-catalog.test.tsx` | 新建接线测试与 hook 竞态测试。 |
| `apps/backend/agent-server/tests/agent/test_composer_references.py`、`tests/fixtures/composer-directives.json` | 新建最小后端接入测试与官方 formatter 导出的基础样例。JSON 仅测试消费。 |
| `apps/desktop/tests/e2e/composer-references.spec.ts`、既有 `chat.spec.ts` | 新增交互/传输测试；只调整 textarea 特有断言，不削弱 gate 验收。 |
| Desktop `docs/design-system.md`、`docs/frontend-engineering.md`、`docs/architecture.md`；Agent `docs/architecture.md`；`docs/status.md` | 随实际实施同步长期说明与证据。 |

不新增 `composer-references.tsx`、图标包装文件、目录缓存服务、独立 parser 包、技能执行器或插件路由器。测试文件不属于官方生成文件；后端 factory 中的解析/映射也明确属于应用接入。

## Task 1：取得官方安装基线和兼容性证据

**Files:** 上表依赖与官方安装文件；新建 `composer-references.test.tsx`、`tests/fixtures/composer-directives.json`；更新本计划本节的结果。

**Interfaces:** 消费 spec §3.4 的安装清单；产出锁定依赖、官方组件实际导出、`Unstable_Mention`/formatter 类型及基础格式样例。后续任务不复制包内实现。

- [x] **Step 1 — 只读预检。** 核对 dirty diff、适用 AGENTS、最近架构、Frontend 规范与官方技能。桌面目录执行 `pnpm exec shadcn info --json`、`pnpm exec shadcn view "@assistant-ui/composer-trigger-popover" "@assistant-ui/directive-text"`、`pnpm exec shadcn add "@assistant-ui/composer-trigger-popover" "@assistant-ui/directive-text" --dry-run`；确认 registry files/dependencies，保留现有 aliases。
- [x] **Step 2 — 核查版本再安装。** 执行 `pnpm view @assistant-ui/react-lexical@0.2.15 peerDependencies --json` 和候选 React 包依赖查询，检查 spec 的候选是否仍匹配 registry。按官方命令 `pnpm dlx shadcn@latest add "@assistant-ui/composer-trigger-popover" "@assistant-ui/directive-text"` 安装，再用 `pnpm add --save-exact` 安装已核实的一组 Lexical/React 依赖；不得使用 `--force` 掩盖 peer 冲突。版本变化时先更新本节的具体选择依据。
- [x] **Step 3 — 检查安装差异。** Windows 如展平，逐文件根据 registry target/type 归位，先验证绝对目标位于 Desktop 内；不留副本。执行 `pnpm why @assistant-ui/core @assistant-ui/store lexical`、`pnpm run typecheck`；通过条件是单一兼容 context、无 peer/type 错误。已有 registry 文件不因安装被盲目覆盖。
- [x] **Step 4 — 验证原版组合。** 在 `composer-references.test.tsx` 增加 `official_directives_round_trip`、`selection_changes_draft_without_run`，使用真实 formatter/hook/primitives，不 mock 掉被测官方行为。断言两种 type、中文 label、ID、省略 name、重复项往返；选择后 run 次数为 0。用与生产相同 runtime provider 的测试 harness，避免另造运行协议。
- [x] **Step 5 — 导出跨语言样例。** 同一 Jest 文件仅在 `UPDATE_COMPOSER_DIRECTIVES=1` 时写入上述 JSON，结构为 `{packages, cases:[{item, serialized, parsed}]}`，数据由实际 formatter 生成。普通测试只比较，不改 fixture。桌面目录执行 `$env:UPDATE_COMPOSER_DIRECTIVES='1'` 后 `pnpm test -- --runTestsByPath src/components/assistant-ui/elements/__tests__/composer-references.test.tsx`，在 `finally` 清除该变量；再次普通执行应只读通过。
- [x] **Step 6 — 填写兼容结果。** 核对公开 props、实际 contenteditable ARIA、附件/Dictate capability、默认 matcher、Markdown 样例、空候选键盘和 >50 项能力。每项记录“满足/实际差异/未验证”，不写自定义插件补洞；现有功能回归失败则阻断依赖它的 Task 3 交付。

## Task 2：现有目录转为官方 items

**Files:** Modify `apps/desktop/src/components/MyAssistant.tsx`、`src/hooks/use-skill-catalog.ts`；Create `src/components/__tests__/MyAssistant-references.test.tsx`、`src/hooks/__tests__/use-skill-catalog.test.tsx`。路径前缀均为 `apps/desktop/`。

**Interfaces:** 消费 `useSkillCatalog()` 的 `entries/phase/agentPhase/refresh`，`usePluginRuntime()` 的 `state/refresh`，`createPluginAgentClient(connection).getTools(plugin)` 的既有类型。产出传给 Thread 的 `skillItems`、`pluginItems`（官方 `Unstable_Mention[]`）、`skillsLoading/pluginsLoading: boolean`、`skillsError/pluginsError: string | undefined` 和 `onRefreshReferences: () => Promise<void>`；这些是本项目 Thread props，不称作上游 API。

- [x] **Step 1 — 写失败测试。** `only_currently_usable_items_are_offered` 断言技能三条件交集、插件 attached 且至少一个启用非 block 工具；`late_old_generation_result_is_discarded` 用 A/B 两个 Promise 逆序完成，最终不得出现 A 候选；`typing_does_not_fetch_catalog` 断言逐字输入不增加目录请求；`one_plugin_failure_preserves_other_usable_items` 区分部分失败与无匹配。
- [x] **Step 2 — 执行红灯。** `pnpm test -- --runTestsByPath src/components/__tests__/MyAssistant-references.test.tsx src/hooks/__tests__/use-skill-catalog.test.tsx`；失败应来自缺失接线/旧响应处理，不是环境错误。
- [x] **Step 3 — 在现有 owner 接线。** 只在已处于 runtime Provider 下的 `MyAssistant` 调用 hooks，复用 Host 和 Agent typed clients。`getTools` 结果按 connection、connector、generation/revision 绑定；连接变更立即撤销旧候选，异步完成前核查作用域。hook 的 refresh 增加同样的过期响应保护，沿用原返回接口。
- [x] **Step 4 — 映射数据。** ID 来自现有权威 ID；技能 `type='skill'`、插件 `type='plugin'`，名称/说明来自目录。技能 icon 使用 `Boxes` 对应键，插件 icon 使用两个固定品牌键；图标 JSX 留给 Task 3。仅做 formatter 可表示性检查和必要 label 投影，不更改原目录。错误在现有业务展示中呈现，提供 refresh，Element 只接收加载/空文案。
- [x] **Step 5 — 复跑上述测试与 `pnpm run typecheck`。** 验证没有新增 Provider、通用缓存、额外轮询或前端权威技能状态。

## Task 3：主/编辑输入迁移与截图菜单

**Files:** Modify `thread.aui.tsx`、`composer-trigger-popover.aui.tsx`；Test `composer-references.test.tsx`、`thread.aui.test.tsx`；Read 已下载 SVG。均位于上表路径。

**Interfaces:** Thread 接受 Task 2 的 props，并显式传递 `Thread → ThreadRoot → Composer`、`ThreadRoot → ThreadMessage → EditComposer`；类型用 `Pick<ThreadProps, ...>` 复用。同文件内 `SkillMentionTrigger`、`PluginMentionTrigger` 调用官方 adapter 并返回官方 Popover；不创建 slots、Provider 或新文件。

- [x] **Step 1 — 写失败测试。** `main_and_edit_composers_are_isolated` 断言编辑框选技能不改变主草稿；`send_gate_applies_to_keyboard_button_and_edit` 覆盖三条提交路径；`escape_closes_menu_before_cancel` 第一次只关菜单；`user_directive_text_keeps_identity` 断言历史显示与编辑恢复同一 ID。保留 Thread 原有回归断言。
- [x] **Step 2 — 执行红灯。** `pnpm test -- --runTestsByPath src/components/assistant-ui/elements/__tests__/composer-references.test.tsx src/components/assistant-ui/elements/__tests__/thread.aui.test.tsx`。
- [x] **Step 3 — 接官方组合。** 每个 Composer runtime 内建立自己的 Root，每个 Root 仅各一个 `/`、`@`。直接使用包内 Lexical；传入现有 placeholder、label、autoFocus、提交设置，textarea rows/maxRows 改为 1–12 行相应 CSS 高度。保留 attachments、Dictate、modelSelection/runConfig 和取消行为；Send gate 同时作用于键盘、主/编辑发送，必须使用 Task 1 验证的官方入口，不能只禁用按钮或另造 keydown 路由。
- [x] **Step 4 — 配置用户消息。** 在现有 `UserMessage` 的 `MessagePrimitive.Parts.components.Text` 接官方 `createDirectiveText`，配置 `skill: Boxes` 和现有 fallback；不改助手 Markdown renderer、不扩展 DirectiveText API。官方 formatter 继续拥有序列化、复制恢复与原子节点。
- [x] **Step 5 — 调整菜单展示。** 原安装 Popover 内只改布局 CSS/展示 JSX：标题取已有 `aria-label`，总高 320px、标题不滚动，图标/名称/单行截断说明同排；使用原 item/index/ID/data-highlighted。宽度跟随本 Composer shell，上方 8px；用 shell 和可视区测量计算可用 max-height，resize/输入增高时更新，保留官方定位/选择行为。只读展示测量属于 spec 批准的有限定制，不能扩成新定位框架。
- [x] **Step 6 — 接现成图标与刷新。** 在同文件直接导入 `Boxes` 和 `next/image`，两个插件 Image 指定宽高、`alt=""`、保持比例。通过官方公开 trigger scope 的打开状态调用父层 refresh，仅在打开转换触发，不由查询字符触发；不向 Popover 增加业务查询或新 status slot。
- [x] **Step 7 — 复跑测试与类型检查。** Task 6 再验收真实几何尺寸/IME。记录 registry 展示 diff，确认没有改 matcher、formatter、导出名或键盘实现。

## Task 4：官方模型请求中的最小引用接入

**Files:** Modify `apps/backend/agent-server/app/agent/params/middleware/factory.py`；Create `tests/agent/test_composer_references.py`；Read Task 1 JSON、既有 `plugin_runtime/registry.py`、`catalog.py`、`params/skills/registry.py` 与 `tests/agent/test_current_user_time.py`。

**Interfaces:** 在 factory 本文件定义 `create_composer_reference_middleware(*, plugin_catalog: PluginToolCatalog) -> AgentMiddleware`，由已有 `create_middleware_param` 注册。内部仅保留 `_parse_composer_references(text: str) -> list[tuple[str, str]]` 和 `_composer_task_texts(messages: Sequence[BaseMessage]) -> tuple[str, ...]` 等必要小函数；后者保留独立 text block 边界，无目标任务时返回空 tuple。type/ID 为内部值，不新增公共 schema。

- [x] **Step 1 — 写失败测试。** `official_formatter_cases_are_understood` 读取 JSON 验证 type/ID、属性省略和去重；`unknown_type_is_not_a_selection`；`nonhuman_and_file_parts_do_not_select`；`text_blocks_do_not_join_into_a_directive`。读取当前分支最后一个对应任务 HumanMessage，工具循环允许其后有 AI/Tool；没有新引用的下一条 HumanMessage 不回溯更早选择。附件来源不明的 text block 按 Task 1 的差异记录，测试不得冒称可靠隔离。
以下断言固定 Task 4 helper 的接口（仅测试代码，完整 graph 验证见 Task 5）：

```python
def test_parse_keeps_type_and_deduplicates():
    assert _parse_composer_references(
        ":skill[审查]{name=review} :plugin[Rhino]{name=rhino} :skill[review]"
    ) == [("skill", "review"), ("plugin", "rhino")]


def test_task_texts_do_not_join_blocks():
    messages = [HumanMessage(content=[
        {"type": "text", "text": ":skill[review"},
        {"type": "text", "text": "]"},
    ])]
    assert _composer_task_texts(messages) == (":skill[review", "]")
    assert all(not _parse_composer_references(text)
               for text in _composer_task_texts(messages))


def test_new_plain_task_does_not_reuse_previous_reference():
    messages = [HumanMessage(content=":skill[review]"),
                AIMessage(content="done"), HumanMessage(content="你好")]
    assert _composer_task_texts(messages) == ("你好",)
```

- [x] **Step 2 — 执行红灯。** Agent 目录运行 `uv run python -m pytest -q tests/agent/test_composer_references.py`。
- [x] **Step 3 — 实现官方格式接入。** 参考 assistant-ui 官方后端解析示例，消费 string 或独立 text blocks；不拼接不同 part 构造新 directive。保留官方基本格式、省略属性与顺序，未知 type 不映射。对无法可靠识别的语法记录限制，不新建 CommonMark/转义解析系统。
- [x] **Step 4 — 用现成目录关联身份。** 技能从本轮 `request.state` 中官方 `skills_metadata` 的可信 `path/name/description` 关联 `/skills/<已存在的 id>/SKILL.md`；ID 取既有快照目录段，不能按显示名匹配或拿用户路径直接读取。测试覆盖 frontmatter name 与 package ID 不同。插件调用现有 `get_plugin_runtime_composition().registry.eligible()`，以 descriptor 的 `packageId/connectorInstanceId/generation` 与捕获的本轮 `PluginToolCatalog` 交集关联；剔除 approval 为 block 的条目。不改 catalog schema、不重新 discovery、不读取全局私有 attachment 字典。
- [x] **Step 5 — 采用官方追加示例。** async `@wrap_model_call` 生成已确认选择说明，保留 `system_message.content_blocks`，用 `request.override(system_message=...)` 后 `await handler(...)`。无引用直接透传。只引用可信名称/路径/工具身份，不注入用户 label 任意正文、私有主机路径或 descriptor secret。目录不存在/失效返回安全、可操作的既有 run error；工具执行错误继续走原 owner，不新增 stream event。
- [x] **Step 6 — 固定有意义的断言。** `keeps_all_existing_system_blocks`（包含 cache metadata）、`does_not_mutate_saved_messages_or_tools`、`resolves_skill_by_catalog_path_not_frontmatter_name`、`stale_connector_cannot_be_substituted`、`no_reference_bypasses_registry_lookup`。确认 SDK error 展示接得上安全说明；若现有机制缺口需明确提出，不退回自建协议。
- [x] **Step 7 — 复跑 focused。** `uv run python -m pytest -q tests/agent/test_composer_references.py tests/agent/test_current_user_time.py tests/agent/test_params.py tests/agent/test_params_package_boundaries.py`。保持原 create_deep_agent 参数聚合和 middleware 组合；不顺带重构 RefreshingSkillsMiddleware。

## Task 5：验证 Deep Agents 读取、工具偏好与恢复

**Files:** Modify `tests/agent/test_composer_references.py`；Test 既有 `test_skill_run_reload.py`、`test_runtime_tool_selection.py`、`test_plugin_execution_gate.py`、`test_approval_resume_boundary.py`。不预设改 runtime 源文件。

**Interfaces:** 消费 Task 4 的 middleware 工厂与已有 graph assembly；复用 `test_skill_run_reload.py` 中绑定官方 tools 的 fake model 模式和临时只读技能 root。所有 registry、checkpoint、连接 fixture 使用测试隔离实例。

- [x] **Step 1 — 写 graph 集成测试。** `selected_skill_uses_official_read_file` 使用确定性模型先调用真实已装配 `read_file` 再回答，断言 ToolMessage 出现临时技能内容；没有提前全文 system 注入。`plugin_preference_keeps_other_authorized_tools` 检查传入模型的 tools 并未因引用减少；区分模型按脚本调用和真实模型遵从性。
- [x] **Step 2 — 写生命周期测试。** `new_turn_without_reference_has_no_new_selection_block` 保留历史但无新增选择提示；`edit_and_retry_resolve_the_source_human_message` 使用官方 message ID/分支更新；`resume_retains_task_and_permission_gate` 从官方 interrupt/resume 继续，同一选择上下文仍可形成、授权重新经过现有门禁。增加 compaction/裁剪后的源任务定位用例；官方状态无法证明时记录限制，不臆造旧选择或新增 checkpoint 字段。
- [x] **Step 3 — 跑测试定位缺口。** `uv run python -m pytest -q tests/agent/test_composer_references.py tests/agent/test_skill_run_reload.py tests/agent/test_runtime_tool_selection.py tests/agent/test_plugin_execution_gate.py tests/agent/test_approval_resume_boundary.py`。若 Task 4 接线错误，只修 factory 的输入定位/公开调用顺序；若需要新的恢复体系，停止该范围并回报与 spec 的冲突。
- [x] **Step 4 — 核查信息边界。** 提示和安全错误不含 bearer、连接对象或宿主路径；未知/失效 ID 不生成工具授权；测试不触及日常 `.langgraph_api`、真实工程模型或外部计费资源。

## Task 6：浏览器交互、视觉和真实 SDK 输入验收

**Files:** Create `apps/desktop/tests/e2e/composer-references.spec.ts`；Modify 既有 `chat.spec.ts` 的输入语义断言，以及 `apps/desktop/src/lib/skills/host-client.ts` 内已有环境变量保护的 `skillFixture`、`apps/desktop/src/lib/plugins/e2e-client.ts` 中必要的测试数据。复用 `browser-fixture.ts` 的 typed 基线，无生产目录数据伪造。Test Task 1/2/3 Jest 文件。

**Interfaces:** 消费真实 Thread/runtime 和现有 Playwright project preflight fixture。Host 数据使用上述现成 fixture：技能通过测试安装操作改变 fixture 安装状态，不更改管理页初始“未安装”的基线；Agent status/tools 的 HTTP 响应用 Playwright `page.route` 提供，`page.on('request')` 观察官方 SDK `input.messages`。每个测试页独立初始化，fixture 不能证明真实 Agent 调用。

- [x] **Step 1 — 写失败流程。** `select_only_does_not_run_send_once_carries_directives`：选择后 run 请求数为 0；点击发送后只有 1 次新提交，消息 ID/正文包含两个 directive；没有额外 selected 字段，既有 model configurable 保留。只有胶囊也可主动发送。
- [ ] **Step 2 — 覆盖输入与生命周期。** 方向键、Enter/Tab、Shift+Enter/Shift+Tab、Escape、鼠标、删除、undo/redo、复制粘贴、主/编辑隔离、线程切换和取消编辑；中文 composition 中 Enter 不选择/发送。当前真实开启的附件、Dictate、model selector、Project gate 回归，未启用 capability 不伪称已验证。
- [ ] **Step 3 — 覆盖尺寸与目录竞态。** 正常视口中 `abs(menu.height - 320) <= 1`，`abs(menu.width - shell.width) <= 1`，间距 `8±1px`；50 个候选验证内部滚动、固定标题、键盘高亮可见。窄/矮窗口上界不越界，切换浅/深色检查 Boxes/两份 SVG。>50 项执行差异核查，不绕过虚拟化规则。打开中失效、加载失败、无匹配分别可辨。
- [x] **Step 4 — 跑 focused。** Desktop 运行 `pnpm run test:e2e -- tests/e2e/composer-references.spec.ts tests/e2e/chat.spec.ts`，再运行 Task 2/3 Jest。现有 `chat.spec.ts` 的 `.toHaveValue()` 等 textarea 断言改为实际 editable 文本语义，保持原尺寸、一次发送、历史和取消要求。
- [x] **Step 5 — 核查差异。** Markdown 保护、文本附件来源、胶囊品牌图标分别保存实际表现和受影响场景；不以截图或 fixture PASS 声称后端/native 已接通。

## Task 7：全量门禁、真实路径与长期文档

**Files:** 上表长期文档；本计划验收记录。只在代码实施后按当前证据更新状态。

**Interfaces:** 消费 Task 1–6 的锁文件、测试结果及未解决项；产出分层验收结论，不增加实现文件。

- [x] **Step 1 — Desktop 全量。** 在 `apps/desktop` 依次执行 `pnpm run typecheck`、`pnpm test`、`pnpm run lint`、`pnpm run format:check`、`pnpm run build`、`pnpm run test:e2e`。区分已有失败与新增失败，禁止顺手修复其他任务文件。核查 `out/plugin-icons/rhino.svg`、`dlubal-rfem.svg` 随静态导出存在。
- [x] **Step 2 — Agent 全量。** 在 `apps/backend/agent-server` 执行 `uv run python -m pytest -q tests/agent tests/test_langgraph_config.py tests/settings` 与 `uv run python -m pytest -q`；使用现有隔离 fixture 和测试配置。skip 不算通过；不借本功能修改日常数据库、启动计费 live suite 或清理旧状态。
- [ ] **Step 3 — 真实 Tauri + Agent。** 按现有原生验收说明启动隔离测试环境，用真实可用技能、已附加 Rhino/RFEM 逐项验证目录、选择、一次发送与 read_file 轨迹。模型真实选择插件用只读查询验证；审批恢复沿用已有测试路径，不对用户工程模型执行破坏操作。记录 native IME、menu 几何及断开后的错误；缺少工程软件或可用连接则明确待验收，不制造条目绕过。
- [x] **Step 4 — 更新长期事实。** Desktop 文档记官方安装来源、依赖、Thread 窄 props、Popover 展示 diff 与输入限制；Agent 架构记 wire/官方 middleware、实际源消息定位和运行边界；`docs/status.md` 按证据区分已接通/部分/待验证。不要将本文执行步骤复制成长期流水账。
- [x] **Step 5 — 根目录验证。** 代码改动后运行 `graphify update .`；执行 `pwsh -NoProfile -File scripts/check-docs.ps1`、`git diff --check -- apps/desktop apps/backend/agent-server docs`，未跟踪文件另检尾随空白。检查 `git status --short`，不 stage/commit。
- [ ] **Step 6 — 交付结果。** 分别报告官方安装/应用接线、确定性测试、完整门禁、真实 Tauri/Agent/Provider，以及 spec 未解决项；只有各自取得证据才勾选对应任务。没有真实模型轨迹时不声称“技能必然被使用”或“插件已执行”。

## 自审与执行顺序

### 实施记录（2026-09-27，当前分支）

按用户指示在当前会话／分支实施，无子智能体、worktree、stage 或 commit。Task 1–5 的官方安装、目录投影、主／编辑接线及后端 middleware 已实现。实际锁定 react 0.15.22、react-langchain 0.0.33、core 0.3.21、store 0.3.15、react-lexical 0.2.15、Lexical 0.51.0；已有 React 包保留 manifest 的兼容版本范围。组件安装位置遵照 registry target；未创建 composer-references、图标或自定义 Lexical 插件文件。

- 目录测试沿用 `MyAssistant.test.tsx`，未重复新建 harness；真实 formatter 用 Node ESM 导出跨语言 fixture，键盘／选择行为由 Playwright 实测。
- lint 实际退出后发现新的双向 import：`MyAssistant → useSkillCatalog → MyAssistant`。已将现有 hook 改为接收 `AgentServerConnection` 参数；`MyAssistant` 与既有 `skills-page.tsx` 从当前 runtime 传入。没有拆出额外 Provider／context 文件，hook 返回接口不变。复核不能把仍在运行且只有命令标题的 lint 日志当作通过。
- Task 5 使用真实 Deep Agents `read_file` 加确定性模型、checkpoint/message ID 更新和 interrupt/resume；不声称真实模型一定遵从技能或插件偏好。源任务被 compaction 移除后不恢复旧选择。
- 用户确认官方复制／粘贴行为：完整 directive 与 ID 保留，但不会自动恢复胶囊；修改验收标准，不增加补丁插件。
- 用户批准高亮项滚动：在已安装 Popover 内依照官方 scope 的 `highlightedIndex/items` 对高亮行执行 nearest `scrollIntoView`；只增加展示滚动，不改键盘／选择逻辑。实测失败先复现，再补充此定制与 flex 高度约束。
- Desktop Jest：93 suites、429 tests passed。Agent 引用、技能、工具选择、权限／恢复 focused：59 passed。Typecheck 与隔离 static export 通过；两份插件 SVG 在 `.next/build-check/plugin-icons/` 验证存在。
- Agent scoped：562 passed、1 failed；full：616 passed、16 failed、15 errors、46 skipped。失败涉及 Windows 子进程／生命周期 fixture，独立重跑子进程超时仍失败；未修改该 owner 或放宽超时。
- Playwright 全量首轮 29 passed、7 failed，其中复制粘贴已按用户裁决调整；项目执行选择器及字体同源断言已修正并复跑通过。另四项为当前状态页已有的产物、复制按钮、工具时间线失败，未修改无关行为。
- 最终引用专项 Playwright 四项全部通过：含复制粘贴身份、undo/redo、composition Enter、技能与 Rhino 选择后零运行／发送一次、编辑隔离、320px 与窄视口、50 条内部滚动及高亮可见。截图已人工检查。全量 format check 剩余 9 个未改动文件失败。
- 连接参数修正后再次执行 Jest 93／429、typecheck 与引用＋技能管理页 Playwright 5 项，均通过。全量 lint 首轮为 17 errors（包含上述本次修正的循环依赖两项、测试 require 一项以及原有 14 项）；后续重复扫描因耗时中止，不标为通过。仓库 eslint 规则未修改。
- 定向 lint 的 `ignoreExternal`、`disableScc` CLI 重试也未完成，已停止；未把这些尝试作为通过证据。修正后的 hook 不再 import MyAssistant，静态代码复核、类型检查与功能回归通过，但完整 lint 重新确认仍开放。
- 测试使用独立前端 3100 与 `.next/e2e`，保留用户正在使用的 3000 服务。50 条目录仅由现有 E2E fixture 开关提供，不进入生产目录。
- Tauri driver 在 localhost／127.0.0.1:9223 无可连接应用；Task 7 原生目录、IME、真实模型读取及 Rhino/RFEM 执行仍待验收。浏览器与确定性 Agent 测试不替代该证据。

复核日志保留于 gitignored `.superpowers/sdd/2026-09-27-composer-skill-plugin-references/`。本记录中“已执行”不等于全量门禁通过；未取得证据的验收项保持开放。

Task 6 的完整组合矩阵尚未逐项验收（特别是两份品牌图标的深浅色组合、Shift+Tab、读屏及真实原生输入）；当前四项专项通过不能替代这些开放项。官方输入的 ARIA 关联和 >50 条虚拟化缺口保持原版并记录，未实现隐藏的补充插件。

- 执行顺序：Task 1 → Task 2 → Task 3 → Task 4 → Task 5 → Task 6 → Task 7；存在阻断时可先完成无依赖的测试/核查，不能跳过阻断对交付的影响。
- spec §1/4 对应 Task 2/3/6；§2/3 对应 Task 1/3；§5 对应 Task 4/5/6；§6 对应文件表；§7 对应 Task 5/6/7；§3.5 全部进入差异表，无自动自研补全步骤。
- 五项 Review Focus 均有具体任务和断言；无新增 runtime transport、selection state、图标文件或前端目录 Provider。
- 所有生产新函数限定在现有 owner 内，明确为必要应用接入。Task 4 的 registry 关联使用已存在的公开 `eligible()` 和本轮 catalog，故不要求 `catalog.py`、`run_context.py` 或 `agent.py` 新增引用字段。
- 执行前由用户审阅本计划；写 plan 不等于开始安装或实现。遵循已知的本会话实施偏好，不默认启动多代理或 Git 工作流。

## 官方依据

- [assistant-ui Mentions](https://www.assistant-ui.com/docs/guides/mentions)：官方安装、Custom Items、formatter 与后端解析示例。
- [assistant-ui LangChain Runtime](https://www.assistant-ui.com/docs/runtimes/langchain)：`useStreamRuntime`、`messagesKey` 与已有 SDK 发送链。
- [LangChain Dynamic prompt 示例](https://docs.langchain.com/oss/python/langchain/middleware/custom#dynamic-prompt)：保留 system content blocks 的 `@wrap_model_call` 追加方式。
- [Deep Agents Skills](https://docs.langchain.com/oss/python/deepagents/skills)：目录、渐进式读取与官方 read_file；完整前端/后端引用依据见 spec §8。
