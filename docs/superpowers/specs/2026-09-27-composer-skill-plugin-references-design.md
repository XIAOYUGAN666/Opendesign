# Composer 技能 Slash commands 与插件 Mentions 设计

状态：采用官方 Runtime 示例、registry 组件、adapter 与默认 formatter；后端复用 Deep Agents SkillsMiddleware/read_file、现有 MCPAdapter 工具链和 LangGraph 持久化。2026-09-27 根据已确认的官方路线收简：只保留 directive 解析、可信目录解析和用户意图提示所需的最小应用接入，不预设自定义 API、接线文件、目录 Provider、缓存层、编辑器插件或引用专属运行状态。官方未覆盖的附加要求集中在第 3.5 节，不能据此默认开发替代实现。本文是待实现 spec，不代表功能已接通或验收通过。

日期：2026-09-27。范围：Desktop Frontend、Agent Server、documentation/testing。Tauri Core 与 MCP Provider 保持现有目录、生命周期和工具协议。本设计衔接[插件与技能目录设计](2026-09-26-plugin-skill-catalog-design.md)，其中的目录管理能力已有代码落地；本文件只设计聊天输入与运行引用。

## 1. 已确认的用户行为

| 场景 | 目标行为 |
| --- | --- |
| 输入 `/` | 展开技能菜单，搜索当前可用技能；选中后在光标处插入技能引用胶囊，保留草稿与输入焦点，等待用户补充任务并自行发送。 |
| 输入 `@` | 展开插件菜单，搜索当前可用的 OpenDesign 插件；选中后插入插件引用胶囊，等待用户补充任务并自行发送。这里的插件是 OpenDesign Host/Agent 管理的 RFEM、Rhino 等 package，不是 Codex Desktop 的插件目录。 |
| 编辑草稿 | 胶囊作为一个整体删除、撤销；用户可在前后继续输入文字，可在同一消息中引用多个技能和插件。应用接入按 `(type, id)` 保留首次出现顺序生成选择提示；同 ID 的技能和插件分别保留。这不限制官方 Agent 后续读取文件的次数。 |
| 发送 | 技能引用是本次任务的明确技能选择；插件引用表示优先使用该插件，其他已授权能力仍可使用。选中菜单项本身绝不启动 Agent run。 |
| 只有引用 | 允许用户主动发送只有胶囊的消息。Agent 按所选技能中明确的任务指引继续；缺少任务信息时询问用户。插件引用本身不提供工程操作参数，也不等于已执行工具。 |
| 指令示例与引用材料 | 附件、工具结果和助手消息不作为本轮显式选择来源。代码块、行内代码、Markdown 引用块及转义 directive 的完整隔离仍是未解决的附加要求，见第 3.5 节；官方后端解析示例不保证这些范围的材料保护。普通正文中的合法 directive 与菜单插入格式相同，不依据粘贴来源推断授权。 |
| 暂不可用 | 菜单只列当前可用项。加载失败与真正无匹配分开显示；已插入的引用后来失效时保留胶囊，并在发送边界得到明确错误，不静默删除或替换。 |

“调用技能”指将选择传达为明确指令，由 Deep Agents 通过官方技能目录与 `read_file` 读取并遵循技能；这不是首次模型调用前的确定性全文加载。“调用插件”指在已有可用 MCP 工具中表达所选插件的使用偏好，实际工具选择由 Agent 完成。Frontend 只表达用户意图，不读取 `SKILL.md` 原文、执行技能、直接调用 Provider 或放宽权限。

## 2. 当前事实与待补能力

- `src/components/MyAssistant.tsx` 使用唯一 `useStreamRuntime`、`AssistantRuntimeProvider` 和 LangGraph thread-list adapter；`src/components/assistant-ui/elements/thread.aui.tsx` 的主 Composer 当前使用 `ComposerPrimitive.Input` textarea，空/非空 Thread 共享该组件，另有独立的消息编辑 Composer。`src/components/assistant-ui/elements/composer.tsx` 的 `useSlashMatches`、`useMentionMatches` 和独立 `ComposerMenu` 没有接入主 Composer。
- `src/hooks/use-skill-catalog.ts` 已组合 Tauri Host 技能目录与 Agent 激活状态，目录项提供稳定 `id`、名称、说明、安装/同步/启用事实；`PluginRuntimeProvider` 已在 Root Layout 提供插件 Host 状态。`src/lib/plugins/agent-client.ts` 已能查询已附加 connector 的工具与 `enabled`/`approval`。插件展示契约包含 `presentation.iconKey`，当前插件目录项仍以相同 Box 图标显示 RFEM、Rhino。
- Desktop 使用 Next.js App Router（`next` 依赖为 `^16.3.3`）与 `src/` 源码目录，`next.config.mjs` 设置 `output: "export"`、`images.unoptimized: true`；Tauri 的 `frontendDist` 指向 `../out`。2026-09-27 已将两份官方 SVG 下载到 `apps/desktop/public/plugin-icons/`，分别为 `rhino.svg` 和 `dlubal-rfem.svg`；仅完成素材落盘，尚未接入 Composer。现有 `src-tauri/icons/icon.ico` 是应用图标，`src-tauri/resources/` 放 Host 的插件/技能资源。
- Agent Server 当前锁定 Deep Agents `0.7.18`、LangChain `1.4.2`、LangGraph `1.2.11`。`composition.py` 通过现有参数装配调用官方 `create_deep_agent`，`params/skills/factory.py` 提供 `/skills/`。`SkillRuntimeRegistry` 为新 run 生成已启用技能的只读快照；`RefreshingSkillsMiddleware` 是项目已有的 `SkillsMiddleware` 子类，用于刷新技能元数据，并非官方同名类。`plugin_runtime/discovery.py` 已使用官方 `langchain.mcp.MCPAdapter` 和 FastMCP `ClientGroup`；`plugin_run_scope` 构造本次运行合格的 MCP 工具目录。现有偏好、审批和执行门禁仍是权威。当前没有把 Composer 引用解析成技能选择或插件优先意图的代码；本功能不顺带重构这些既有 owner。
- 2026-09-27 核对的锁文件包含 `@assistant-ui/react` 0.15.17、`@assistant-ui/core` 0.3.16，未安装 `@assistant-ui/react-lexical`。所需 Trigger primitives 与 flat mention adapter 在已安装源码中存在；官方指南的手动安装示例使用 React 包 `^0.15.22`。本轮查询的候选 `react-lexical@0.2.15` 要求 Core `^0.3.21`、Store `^0.3.15` 和各 Lexical peer `>=0.51.0`；这些是调查证据，不是已验证的最终依赖组合。
- 官方 registry 的 `ComposerTriggerPopover` 没有 children、标题、条目 renderer 或虚拟列表插槽，默认条目上下排列；`DirectiveText` 的图标按 directive type 映射。候选 Lexical 公开 `directiveChip` 和 children 插件入口，但不能据此宣称其附件粘贴、实际 editable 元素的 ARIA、格式保护和现有 Send gate 已接通。

上述是设计时观察，不把浏览器 fixture、目标架构或旧 spec 当作真实 Tauri/Agent 成功证据。实施前仍须复核工作树和当前代码。

## 3. 方案选择与官方组件

### 3.0 官方能力与项目接线的边界

核心流程使用官方已有实现。官方指南中的 Custom Items 是向官方 hook 传入业务数据，不意味着自行实现 adapter、菜单状态或编辑器。以下为明确分工：

| 职责 | 采用的官方方式 | 项目实际需要提供的内容 |
| --- | --- | --- |
| 技能/插件候选与筛选 | `unstable_useMentionAdapter({ items, includeModelContextTools: false })` | 从现有目录读取可用项，映射为 `id/type/label/description/icon`。不手写 `categories/search/categoryItems` 替代内置 adapter。 |
| `/` 与 `@` 触发、键盘选择、插入引用 | `ComposerTriggerPopover` + Root + `.Directive` | 两个 `char`、各自 items、文案和图标。`/` 采用官方 Directive 组合以满足“选择后再发送”。 |
| 胶囊、整体删除/撤销与文本同步 | `@assistant-ui/react-lexical` 的 `LexicalComposerInput` | 接入现有 Composer；需要图标时使用包提供的展示 prop，不开发节点或编辑器插件作为基础方案。 |
| 前端引用序列化/解析 | `unstable_defaultDirectiveFormatter` | 使用官方默认格式；不复制前端 parser。Python 后端按官方指南做最小格式接入，并验证与锁定 formatter 的兼容性；官方未提供 OpenDesign 的跨语言业务处理器。 |
| 已发送消息展示 | 官方 `DirectiveText` / `createDirectiveText` | `MessagePrimitive.Parts.components.Text` 配置及图标配置。 |
| 引用对应什么技能/插件、是否可运行 | 官方指南要求应用在后端处理收到的 directive | 提取 type/ID、解析现有可信目录，并表达技能选择和插件偏好；这是必要的应用接入，不称作官方安装产物。 |
| 技能读取、插件调用与恢复 | 官方 SkillsMiddleware/read_file、现有 MCPAdapter、LangGraph checkpoint | 使用既有 `create_deep_agent` 装配与权限链，不新增技能执行器、插件路由器或引用持久化系统。 |

不新增 `composer-references.tsx`；该名称并非官方 registry 文件。按官方文档在 `src/components/assistant-ui/elements/thread.aui.tsx` 中组合 Root、输入与触发器，类似示例中的 `MentionTrigger` 小函数留在同一文件。现有 `MyAssistant.tsx` 读取项目目录并传入 items/加载状态，Thread 内调用官方 hook、渲染官方 Element。新增接线属于本项目对现有组合文件的修改，不把它标作 CLI 原生生成内容，也不新增独立接线层。

| 方案 | 结果与代价 |
| --- | --- |
| 保留 textarea，使用独立菜单 | 草稿显示原始序列化文本，无法提供已确认的原子胶囊。 |
| 自建富文本编辑器和两个弹层 | 可达到视觉效果，但需自行维护输入法、光标、键盘、焦点和 WAI-ARIA combobox。 |
| **官方 Trigger Popover + Lexical** | 满足胶囊和键盘语义；需要替换主/编辑 Composer 输入框、安装兼容依赖并验证现有发送链。采用此方案。 |

### 3.1 Trigger composition 与作用域

主 Composer 与每个 EditComposer **各自拥有一个** `ComposerPrimitive.Unstable_TriggerPopoverRoot`，Root 位于对应 composer runtime scope 内并包围该输入框与菜单。一个 Root 内各注册一个 `char="/"`、`char="@"` 的 `Unstable_TriggerPopover`；两个输入框共享目录投影和组件定义，各自持有查询、焦点、高亮与选择状态。禁止在一个 Root 下重复注册两组 `/`、`@`，或把编辑框的选择写入主草稿。

两个触发器均使用 `unstable_useMentionAdapter({ items, includeModelContextTools: false })` 返回的 `{ adapter, directive }`，均注册且仅注册 `.Directive` 行为。使用 hook 默认的 `unstable_defaultDirectiveFormatter`。技能 item 的 `type` 为 `skill`，插件 item 的 `type` 为 `plugin`；`type` 属于 item，不是 TriggerPopover prop。列表使用 flat items，不提供 categories；目录搜索和空查询行为由官方 adapter 处理。`/` 在本产品中是技能引用的触发字符；不接入会在选择时执行的 `.Action`、`execute` 或选中后自动发送回调。

两个菜单直接复用 CLI 安装的 `ComposerTriggerPopover`，文件保持在 `src/components/assistant-ui/elements/composer-trigger-popover.aui.tsx`。现有 `thread.aui.tsx` 中的触发器组合接收目录 items、图标配置和文案，并各渲染一个官方 Element；使用官方默认 matcher，不另建接线文件或 `composer-reference-popover.tsx`。触发注册、查询、高亮、选择和键盘路由继续由 Element 内的官方 primitives 管理。

截图样式在已安装 Element 内调整 CSS 与展示 JSX：宽高通过既有 `className` 配置，行布局改为图标/名称/说明同排，列表容器内部滚动。面板标题取调用处已传入的 `aria-label` 并在展示 JSX 中显示，保留 listbox/option 语义；这项 JSX 是项目样式修改，不是官方原版自带标题。只使用已有的 `iconMap`、labels、`isLoading` 与原生属性，不预设 header、renderItem、status slot 或虚拟列表等新 API。保留原导出、behavior 分支、官方 `item`、全量列表 `index`、ID 与 `data-highlighted`，不重写选择逻辑。记录这处样式 diff 以供 registry 更新时核对。大列表要求的冲突见第 3.5 节。

### 3.2 Lexical 输入、消息显示与图标

主/编辑输入直接使用从 `@assistant-ui/react-lexical` 导入的 `LexicalComposerInput`，在现有 `thread.aui.tsx` 中组合；它是 npm 包组件，不是要复制到本地的 registry 文件，也不自建 `composer-reference-input.tsx`。输入自动发现 Root 内的 Directive，使用官方默认 formatter；前后端尚未覆盖的材料保护要求见第 3.5 节。官方 DirectiveNode 负责原子选择、删除、撤销与运行时文本同步。用户消息通过已安装 `directive-text.aui.tsx` 的 `createDirectiveText(unstable_defaultDirectiveFormatter, options)` 接入 `MessagePrimitive.Parts.components.Text`，不另建完整的 `user-reference-text.tsx` renderer；普通文字保持原样，不改变助手 Markdown renderer。

| 展示位置 | 接入方式 | 身份与图标来源 |
| --- | --- | --- |
| 菜单条目 | 官方 `ComposerTriggerPopover.iconMap`，由 mention item 的 `icon` 转为 `metadata.icon` 查找 | 技能直接使用 `lucide-react` 的 `Boxes`；Rhino 与 Dlubal RFEM 分别直接引用 `/plugin-icons/rhino.svg`、`/plugin-icons/dlubal-rfem.svg`。 |
| 输入框胶囊 | 官方 Lexical 默认原子节点；如需技能图标，仅用包已提供的 `directiveChip` 展示 prop | 保留官方 label/ID 语义；菜单选项的 metadata 不被假定会随文本保存。逐插件图标的附加要求见第 3.5 节。 |
| 已发送消息 | 官方 `createDirectiveText` + 默认 formatter + 既有 `iconMap`/`fallbackIcon` | 技能可配置 `iconMap.skill = Boxes`；插件按官方 type 级 fallback 展示。按 ID 区分每个插件图标不在该 API 的支持范围内，见第 3.5 节。 |

取消此前给 `CreateDirectiveTextOptions` 增加 segment 图标回调的设计，`directive-text.tsx` 与 `.aui.tsx` 保持官方 API。官方对特殊消息展示的指导是调用现有 `formatter.parse` 后映射自己的 markup；这是一条可选自定义渲染路线，并非现成按 ID 配置项，本次不预设实施。菜单的插件专属图标继续由官方 `ComposerTriggerPopover.iconMap` 正常支持：在使用处提供返回 `Image` 的小函数，直接引用两份 SVG。技能在需要处直接导入 `Boxes`，不新增图标模块。正常历史标签采用保存值，目录刷新不重写历史消息；异常名称的安全投影见第 5.1 节。

### 3.3 输入迁移必须保持的行为

| 能力 | 明确要求 |
| --- | --- |
| 尺寸与焦点 | textarea 的 `rows/maxRows` 改为 Lexical 外层/实际 editable 的 CSS 高度与内部滚动，保持主输入当前 1–12 行的可用范围；明确转发 placeholder、label 和 autoFocus。ref 按 div/editor API 处理，不继续按 textarea 读写 value/selection。 |
| 发送与编辑取消 | 显式配置提交模式并保持现有交互。按钮、键盘和编辑重发均经过同一 runtime 发送与 Project gate。菜单打开时 Enter/Tab 优先选择；Escape 首次只关闭菜单，菜单关闭后才允许既有编辑取消。 |
| 中文输入 | 组合输入期间不提交、不选项、不删除候选；组合结束后更新查询。覆盖 WebView 的 composition 与 Enter 实际事件顺序。 |
| 附件与语音 | 保留 Dropzone、上传按钮、附件状态和语音禁用输入行为；验证所选官方 Lexical 与现有附件 adapter 的粘贴行为。不预设新增插件；若无法保持已有能力，按第 3.5 节记录兼容差异，不声称迁移通过。 |
| 复制粘贴与撤销 | 有效胶囊的 text/plain 剪贴板内容保留序列化身份，应用内粘贴按官方 formatter 恢复；HTML 属性只提供展示线索，Agent 仍校验类型与 ID。覆盖跨输入框粘贴、整体删除、撤销/重做，保持前后文字。代码/引文的特殊呈现见第 3.5 节。 |
| 草稿生命周期 | 空/非空 Thread 使用同一输入实现；切换 Thread、开始/取消编辑、历史载入、发送清空和失败保留都由对应 Composer runtime 驱动。沿用当前草稿保留范围，不新增独立草稿持久化 store。 |
| 无障碍 | 验证官方组合在真正接受焦点的 contenteditable 上关联 listbox 与高亮 option，关闭时清理。检查键盘与读屏实际行为；把属性加到外层 div 不算通过。若所选版本存在缺口，记录上游问题和受影响行为，优先核查兼容官方版本，不预设自建 ARIA 插件。 |

### 3.4 依赖与公开扩展点门槛

实施时选择一套满足 peer ranges 且只解析到同一份兼容 Core/Store context 的 assistant-ui React/Core/Store/Lexical 组合；所有 `lexical`、`@lexical/react`、`@lexical/utils`、`@lexical/history`、`@lexical/plain-text` 固定为同一兼容版本。第 2 节的候选不能直接与现有 Core 0.3.16 视为兼容。

保持项目 `components.json` 的 `base-nova`、aliases 和 style-aware registry。按官方 Mentions Quick Start 安装下面两个 Element；实施前先执行项目要求的 `shadcn info`、registry `view`/`--dry-run`，审查传递依赖与现有文件差异。以下是实施命令，本次 spec 修改不执行安装：

```powershell
cd D:\AI\Opendesign\apps\desktop
pnpm dlx shadcn@latest add "@assistant-ui/composer-trigger-popover" "@assistant-ui/directive-text"
```

| 来源 | 本项目中的落点/用法 |
| --- | --- |
| CLI 直接安装 | `src/components/assistant-ui/elements/composer-trigger-popover.aui.tsx`、`directive-text.aui.tsx`。保留官方文件名、导出与基础行为。 |
| CLI 传递依赖 | `src/components/assistant-ui/elements/directive-text.tsx`、`src/components/ui/badge.tsx`，以及 registry 声明的依赖。已有文件先检查差异，不盲目覆盖。 |
| npm 包 | `@assistant-ui/react-lexical` 的 `LexicalComposerInput`；`@assistant-ui/react` 的 primitives、adapter 与 formatter 类型。直接 import，不复制包内源码到项目。 |
| 产品适配 | 可用目录 items、技能/插件语义、可信图标配置及 Agent 处理；附加格式保护的边界见第 3.5 节，文件归属见第 6 节。 |

官方 Slash commands 与 Mentions 页面是同一 Trigger Popover 的两种组合方式；不自行推导出两个独立待安装的 slash/mention 菜单文件。本产品的 `/` 同样使用 Directive 插入语义。Windows 若发生 shadcn 路径展平，按 Desktop AGENTS 的 registry target/type 与 aliases 规则归位，保留 CLI 生成内容和依赖，不留错误位置副本，不修改 aliases 绕过问题。先取得官方安装基线，再做第 3.1/3.2 节列明的有限定制；不能把自建文件移入 Elements 后称为官方安装产物。

**示例路径与安装产物分别核对：** `/elements/composer-mentions` 的 Runtime 示例确实以 `components/assistant-ui/elements/composer-mentions.tsx`、`composer-bar.tsx` 展示 hook 与组合代码；它们是官方给出的示例组织方式。该页 `@assistant-ui/elements-composer` 的 registry 实际生成 `composer.tsx` 及依赖，并不会自动生成上述两个示例文件。本项目已有 Thread/runtime，选择官方指南的 Trigger Popover + DirectiveText Quick Start，在现有 `thread.aui.tsx` 合并同样的 Runtime 组合，避免再建 ComposerBar。不得把示例文件说成 CLI 已安装，也不得把已存在的 standalone `useMentionMatches/applyMention` 与 Runtime draft 同时驱动一个输入框。

先用选定锁文件验证原版两个 Directive、官方默认 formatter、胶囊、剪贴板、附件粘贴、实际 ARIA 和 Send gate，再验证必要的展示定制。不要先假设上游缺失并创建兼容插件。官方支持自定义 formatter 与 Lexical children 插件，只说明存在扩展点，不意味着本项目必须实现它们。

### 3.5 官方默认行为与附加要求的差异

以下要求曾在讨论中加入，但不是接入 Slash/Mentions 的前提，也不能称为官方开箱即用能力。保留为明确差异，不通过预设自建文件掩盖；需要扩展的部分须在取得实际证据、说明与“优先官方”要求的取舍后确定，不能据本 spec 自动开工自研。

- **完整 Markdown 材料保护：** 默认 formatter 和官方后端解析示例均不承诺识别 fenced/缩进代码、行内代码、blockquote 或转义。官方 Lexical 的恢复还会回退默认 parser，单纯换 formatter 也不能证明全文保护成立。这是前后端共同的未解决差异：基础路线不预设 CommonMark AST/source-position 解析器、代码范围保护插件或第二套 formatter。应记录代码/引文样例的实际表现，不能把 UI 胶囊或模型理解当作确定性隔离证据；若要求完全保护，需另行讨论官方缺口和必要扩展，不能据本 spec 自动实现。
- **非默认查询规则：** 官方默认遇空白结束查询；多词名称查询属于官方可选 matcher 扩展。基础接入沿用默认，不预设跨 TextNode 的全文 matcher。用户仍可通过名称片段选择带空格的候选。
- **既有输入能力兼容：** 附件粘贴、语音、无障碍与 Send gate 必须在官方组合中验证。尚未验证不等于已确认需要自建插件，也不等于可以删除既有能力。
- **展示与胶囊图标：** 用户要求的菜单单行项、固定尺寸/内部滚动、标题，通过安装文件中的样式/展示 JSX 实现。菜单逐插件图标直接用已有 `iconMap`。此前 spec 进一步要求输入与历史胶囊也逐插件显示品牌图标；历史 `DirectiveText` 只有 type 级 `iconMap`，严格保持现成官方 API 无法保证三处图标相同。该附加要求保留为未解决差异，基础路线使用官方胶囊；不改 wire type 来迁就图标，不偷偷新增 API 或另写 renderer。
- **大列表：** 仓库 Frontend 规则要求超过 50 项虚拟化，而此次官方 Element 用普通列表渲染，没有虚拟化示例或配置项。固定高度与内部滚动仍可直接实现；虚拟化不再预设为本功能基础实现。若实际候选超过 50 项，需明确解决仓库规则与原版行为的冲突；不能截断目录、忽略规则或宣称原版已虚拟化。
- **按键边界：** 空候选时额外消费 Enter/Tab、重置高亮、手工补空格等不作为额外实现要求。直接采用官方选择/关闭/插入行为；验收记录空候选与编辑取消的实际表现，发现与已确认发送行为冲突时明确处理，不增加第二套 onKeyDown 路由。

因此基础实现清单不包含 `composer-reference-plugins.tsx` 或 `reference-format.ts`。如果附加要求最终需要这些自定义扩展，须明确承认并重新评估，不以“官方允许扩展”为由称作官方已实现。

本轮同时收回新建 `SkillCatalogProvider`、`use-available-plugin-references.ts` 和专用缓存框架的预设。官方同步 adapter 可直接读取应用已加载数据；复用现有目录 hook、Provider 和 client 即可。数据加载和错误归属仍在业务 owner；目录重用不能被描述为 assistant-ui 自带 OpenDesign 目录服务。后端采用第 5 节的最小接入；技能读取、工具执行、审批和恢复沿用现有官方框架链路，不规划自创目录、三层 middleware、引用专属 checkpoint 字段或运行记录。

### 3.6 官方路线复核结论

| 复核项 | 本 spec 的实施约束 |
| --- | --- |
| 官方安装源码 | 按 registry 的 files、dependencies 与项目 aliases 落盘，保留文件名；不把示例文件名、产品文件或 npm 源码当作安装产物。 |
| Runtime 与 standalone | 沿用当前唯一 runtime，只采用官方 Runtime 路线；不增加另一份 text state 或 standalone Composer。 |
| Adapter、formatter、输入 | 使用官方 hook、默认 formatter 和包内 Lexical，不开发同职责模块。 |
| API 与键盘 | 使用官方已有 props 和键盘处理；收回新增图标 resolver、渲染 slots 与按键拦截器。 |
| 目录与文件结构 | 数据由现有 `MyAssistant.tsx`/目录 owner 提供，UI 组合在现有 `thread.aui.tsx`；不预设新的 Provider、接线层或图标文件。 |
| 截图视觉 | 仅菜单 CSS/展示 JSX 需要应用定制，并记录真实 diff；未覆盖的胶囊图标和虚拟化要求不冒充官方能力。 |
| 后端调用 | directive 解析与目录映射是应用接入；SkillsMiddleware/read_file、MCPAdapter 和 LangGraph 提供已有运行机制。不新增技能全文预加载、偏好工具筛选器或引用恢复体系。 |

## 4. 弹层视觉与交互规格

- `/` 标题为“技能”，`@` 标题为“插件”；面板锚定所属 Composer shell 上方，间距 `8px`、宽度 `100%`。主 Composer shell 当前最大宽度 `48rem`，编辑框对齐自身 shell，窄窗口随可用宽度收窄。标准总高度为 `320px`（包括标题）；高度不足时上限取 shell 顶部至可视区顶部留白后的空间，随窗口/输入高度变化更新。该裁切纳入安装后 Element 的通用展示定制，不假设官方原版绝对定位组件具备自动碰撞处理。不得遮住输入框或丢失高亮项。
- 面板圆角、描边、浅色/深色 surface 与现有语义 token 一致。标题固定在顶端，只有条目区域纵向滚动。每行显示约 16–20px 图标、名称、单行截断的说明；悬停/键盘高亮使用参考图中的浅灰背景。无技能来源列、来源标签、分类折叠和插件工具子菜单。
- 技能图标统一直接使用 `lucide-react` 的 `Boxes`，需要图标的使用处直接导入，不创建专门图标文件。菜单中两个插件直接使用 `/plugin-icons/rhino.svg` 和 `/plugin-icons/dlubal-rfem.svg`；在现有组件内按可信插件 ID 或已有 `presentation.iconKey` 选择这两个固定路径即可。胶囊图标遵守第 3.2/3.5 节的官方能力边界。名称与说明来自 Host 的 `displayName`、`presentation.summary`；不新增图标管理层，不接收后端任意图片 URL。
- 只显示技能 `installed + synced + enabled` 的交集；插件只显示 Host 已附加、Agent 工具查询成功，且至少有一个 `enabled` 且审批偏好不是 `block` 的工具。菜单打开时刷新可用性；Host/Agent 状态变更后使缓存失效。adapter 仅同步读取已经加载的目录快照，普通打字在本地筛选，不为每个字符发网络请求。按 connection、connector ID、generation 与目录 revision 隔离请求结果，丢弃失效或旧作用域响应。
- 菜单状态通过官方 `isLoading`、`loadingLabel`、`emptyItemsLabel` 区分“正在加载”“暂无可用技能/插件”“没有匹配项”。目录加载失败及重试使用现有业务错误展示，不给 Element 增加新 error/status slot；首次加载或已失效快照不提供可选旧条目，部分失败只传入其他已确认可用项。状态投影属于应用接入，不维护新的目录缓存框架。
- 查询匹配稳定 ID、名称和说明，沿用官方 adapter 的大小写不敏感筛选。选中项与滚动由官方 primitives 管理；大于 50 项时的仓库规则冲突见第 3.5 节，不自行替换成虚拟列表或截断候选。
- 引用胶囊使用官方标签与原子编辑行为；已发送消息显示同一引用身份。未知或已卸载的历史引用保留保存标签及官方 fallback，不据此宣称当前可用。菜单与胶囊图标不强行超出官方各自 API 的能力，未满足的品牌图标要求明确列在第 3.5 节。引用只有在用户主动发送后才参与 Agent 运行。

触发与查询终止采用官方默认 matcher，空白结束当前查询，不另写路径、邮箱或多词查询识别器。验证行首、空白之后、邮箱、URL、路径和非折叠选区的官方实际行为并记录版本差异；代码/引用区间禁止触发等附加行为按第 3.5 节处理，不能宣称默认支持。目录名称含空格不影响展示与选择，可输入连续名称片段搜索。

| 按键/操作 | 行为 |
| --- | --- |
| 上/下键 | 使用官方循环导航和高亮处理；不自行保存 highlightedIndex 或覆盖目录变化后的选择策略。 |
| Enter / Tab | 使用官方选择处理，存在有效高亮项时插入引用；加载/失败/无匹配时的表现按所选包验证，不额外实现空候选拦截器。 |
| Shift+Enter / Shift+Tab | 分别保持换行和原生反向焦点移动，不选择条目。 |
| Escape | 关闭菜单，保留查询文本与草稿；不在同一次按键中取消历史编辑。再次有效编辑查询可重新触发。 |
| 鼠标选择 | 调用官方 Item 的选择行为，由官方负责替换范围、光标和空格；不再用 applyMention 或手动字符串拼接执行第二次插入。 |

菜单标题关联可访问名称；保留官方 option ID、index 和高亮属性。错误、加载和辅助操作不伪装成正常候选。虚拟化尚未确定，不能以手工挂载选项或修改 active descendant 的方式假称使用官方默认行为。

图标素材已按用户要求于 2026-09-27 从官方来源下载，保留原 SVG 内容，只使用项目文件名：

| 插件 | 本地文件 | 官方来源 |
| --- | --- | --- |
| Rhino | `apps/desktop/public/plugin-icons/rhino.svg` | [McNeel 图形页](https://www.rhino3d.com/reseller/graphics/)提供的 [Rhino 8 SVG](https://www.rhino3d.com/reseller/graphics/Rhino8-Icon_20260720.svg)，viewBox 为 `0 0 1200 1200`。 |
| Dlubal RFEM | `apps/desktop/public/plugin-icons/dlubal-rfem.svg` | [RFEM 6 产品页](https://www.dlubal.com/en/products/rfem-fea-software/rfem/what-is-rfem)使用的 [RFEM 6 SVG](https://www.dlubal.com/en/webimage/054249/4224076/Group_3610.svg?mw=80&hash=6b8e70bd1c77f990c7771d0d7f17b954c69a55af)，viewBox 为 `0 0 68 68`。 |

组件直接使用 Next.js `public` 路径 `/plugin-icons/rhino.svg`、`/plugin-icons/dlubal-rfem.svg`，在现有 TSX 中用 `next/image` 指定宽高并保持纵横比；旁边已有插件名称时使用 `alt=""` 避免重复朗读。技能直接 `import { Boxes } from "lucide-react"`，不下载或生成技能图片。`next build` 的静态导出进入 `apps/desktop/out/`，Tauri 随 `frontendDist` 打包；不增加 `bundle.resources` 配置，不放进 `src-tauri/icons/`，不拼接 `assetPrefix`。本轮已检查两份 SVG 可解析且无脚本/外部资源引用；实际菜单浅/深色显示随 UI 实施验证。

## 5. 发送契约与 Agent 处理

### 5.1 官方格式与最小应用接入

选中条目只改变 assistant-ui 所属 Composer 的草稿；发送沿用 `useStreamRuntime` 与 LangGraph SDK。Frontend 直接使用官方 `unstable_defaultDirectiveFormatter`，wire 为 `:type[label]{name=id}`，不增加自定义 formatter、另一聊天 transport、Tauri IPC 或隐式工具调用。

**确认的传输链路：**

```text
官方 Directive + Lexical 胶囊
  → 默认 formatter 写入 Composer 文本
  → ComposerPrimitive.Send
  → 现有 useStreamRuntime（@assistant-ui/react-langchain）
  → useStream().submit({ messages: [{ type: "human", content, id }] }, options)
  → LangGraph SDK / Agent Server
  → graph state.messages 中的 HumanMessage
  → 官方模型调用 middleware 读取对应用户消息、关联可信目录
  → 在本次 ModelRequest 上追加选择上下文
  → Deep Agents read_file / 现有 MCP tools
```

2026-09-27 已核对本地官方包 `useStreamRuntime.ts` 的 `onNew`、`converter.ts` 的 `getMessageContent`，以及项目 `MyAssistant.tsx`：项目没有重设 `messagesKey`，因此使用默认 `messages`。以下为纯文本新消息提交的核心 input 示例，省略框架生成的消息 ID、thread/run options 和其他标准字段；这是 SDK 的输入，不是需要应用手写的新 HTTP 请求：

```json
{
  "messages": [
    {
      "type": "human",
      "content": ":skill[方案审查]{name=design-review} :plugin[Rhino]{name=rhino} 请检查当前模型。"
    }
  ]
}
```

`/`、`@` 是前端触发字符；发送时胶囊已转为 directive 文本。插件图标、description、完整技能内容不随引用发送。引用的传输位置就是 `messages[].content`，不额外增加 `selectedSkills/selectedPlugins` 字段，不另存到 thread metadata、`config.configurable` 或 Runtime Context。现有模型等 runConfig 仍走原通道，与引用正文分开。

后端由官方消息机制得到 `HumanMessage`；模型 middleware 可以访问 `request.state["messages"]` 和 `request.messages`。接入须定位当前分支对应的用户任务消息，工具循环中不能直接假设列表最后一项仍是用户消息；新提交、编辑、重试和 resume 继续使用第 5.4 节既有语义。只读取目标消息的正文，不将整个消息历史重新解释为本次选择。

**多模态边界：** 官方 converter 在只有一个 text block 时传字符串，否则传 content blocks，并会把附件内容合入同一 message。因此不能假定 `HumanMessage.content` 永远是字符串，也不能把所有 text blocks 拼接后当作 Composer 正文。文件/图片块不解析为引用；如果某个 attachment adapter 将文本附件转成缺少来源标记的普通 text block，官方传输不能自动证明正文与材料隔离。这一来源歧义需实测并按第 3.5 节记录，不为消除它默认增加私有协议。

assistant-ui 官方指南明确要求应用在后端解析 directive，再用于提示、上下文或工具使用。官方示例不是 Python SDK 的 OpenDesign 引用处理器；本项目仍需在现有 Agent 接入位置完成三件事：

1. 从本次提交的用户正文提取受支持的 type 与 ID，按 `(type, id)` 保留首次出现顺序形成提示；不扫描全部历史、附件、工具结果或助手消息来生成本轮新选择。
2. 用现有可信技能目录和插件连接信息确认对应项；用户提供的 label 只用于展示，不承担授权。ID 不被转换为任意文件路径、工具名或连接地址。
3. 将已确认的选择表达为任务提示：技能明确指定，插件优先使用。授权仍由既有 owner 判断。

| 输入形态 | 基础语义 |
| --- | --- |
| `:skill[方案审查]{name=design-review}` | 提取技能 ID `design-review`，从既有已启用目录取得实际技能身份与 `SKILL.md` 路径。 |
| `:skill[design-review]` | 按官方省略属性示例将 label 作为 ID；仍通过权威目录确认，不按展示名模糊授权。 |
| `:plugin[Rhino]{name=rhino}` | 提取插件 package ID，从已验证的 Host/Agent 连接信息关联本轮工具目录；不能从工具名称猜 package。 |
| 重复引用 | 提示中合并重复的 `(type, id)`，原消息保持不变；不承诺 Agent 只读取一次文件。 |
| 未知 type | 不映射为技能或插件选择；UI 的 fallback 按官方实际行为记录。 |
| 已识别但不可用的 ID | 明确告知引用失效，沿用现有错误与编辑重发路径，不伪造目录项或替换为同名能力。 |

前端 items 使用现有稳定 ID，并用锁定 formatter 的实际输出验证名称与 ID 的格式兼容性；异常展示名称可投影或退回稳定 ID，原目录记录不改写。后端参考官方解析示例，测试基础格式、缺失属性、特殊字符和残缺输入，不把示例正则说成完整语法校验或材料保护器。解析不明确的内容不能据此获得工具权限；不预设完整 CommonMark AST、有界解析框架或引用专属错误 schema。

第 3.5 节列明的 Markdown 材料保护仍未解决。前后端必须分别记录其实际表现，不能宣称代码块/引用块内的样例已被可靠排除。只要这一附加要求仍未满足，验收就必须保留该限制。

跨端测试使用官方 formatter 生成的基础样例核对 Python 接入，不共享运行时模块。消息中的引用只承载 type、ID、label，不携带技能正文、私有路径、凭据或工程执行参数。

### 5.2 技能：官方渐进式加载

复用现有 `create_deep_agent(skills=["/skills/"], backend=...)` 参数装配、已启用技能只读快照和官方 `SkillsMiddleware`。框架提供技能名称、说明和路径，由 Agent 调用官方 `read_file` 读取相应 `SKILL.md`，再按需读取 `references/`、`assets/` 等材料。技能脚本继续经既有执行工具和权限规则运行。

选中技能被表达为明确用户指令，例如：“用户明确指定该技能；请先读取目录中对应的 SKILL.md，并遵循其中适用的步骤。”这段提示由可信目录信息构造。多个技能按用户选择顺序表达；冲突、缺少任务信息等由模型结合用户任务说明或询问，不新建技能调度器。

**能力边界：** 这是指令层面的明确选择，技能读取由模型发起；官方 SDK 不保证在首次模型调用前预加载全部选中全文，也不提供本项目可直接调用的 `selected_skills` 或 `invoke_skill(id)` 接口。读取成功必须由真实工具轨迹证明，不能以提示存在或模型自述替代。

Deep Agents Code 的 `/skill:名称`、`--skill` 属于终端应用的技能注入功能，不是 `create_deep_agent` 的公共调用参数。本项目继续使用 SDK，不通过发送 CLI 字符串或引入终端应用实现选择。

取消本功能额外规划的全文注入器、技能专属 token 计数器，以及 32 处引用、64/256 KiB、8192 tokens 等新限额。沿用已有技能同步、输入、模型上下文和工具调用限制；不修改既有有效限制，也不声称官方会整批原子加载所有技能。

### 5.3 插件：现有 MCP 工具与提示偏好

复用 `plugin_runtime/discovery.py` 中官方 `langchain.mcp.MCPAdapter`、FastMCP `ClientGroup` 和现有工具目录，继续将本轮合格 tools 交给 `create_deep_agent`。插件引用只表达“优先使用所选插件的已授权工具，任务需要时仍可使用其他已授权能力”。

接入层从已验证 descriptor/现有目录解析 package → connector → tools 的关系；当前 `PluginToolEntry` 未携带 package ID，不因此预设给每个工具增加新字段或修改 `catalog.py`。实施时先使用已有权威信息，在确有缺口时说明最小接入点；不得复制目录、依靠展示名猜测关联或重命名 MCP 工具。

本功能不新增工具筛选器、插件路由器或 `tool_choice="required"` 约束。既有运行范围与工具选择逻辑继续生效；本次偏好不会另行删掉其他已授权工具。插件启用状态、审批偏好、权限 profile、执行时 generation/revision 和外部软件错误仍由原有 Agent/Provider 门禁处理，提及插件不等于执行插件。

### 5.4 提示、持久化与错误归属

现有 `params/system_prompt/` 提供基础指令。本功能采用 LangChain 官方 Custom middleware 的 Dynamic prompt 示例：使用 `@wrap_model_call`，读取当前请求的 `system_message.content_blocks`，追加由已确认技能/插件构造的选择上下文，再以 `request.override(system_message=...)` 调用 handler。沿用项目异步运行方式，保留原有系统指令、Deep Agents 技能目录、权限要求和其他 middleware 添加的内容。项目已有 `current_user_time.py` 采用相同的官方追加方式；复用接法，不将引用逻辑塞入时间职责。

这是对单次模型请求的临时修改，不向持久化 `state.messages` 追加 SystemMessage，也不改写用户原消息；在工具循环后续模型请求中按同一任务重新构造所需上下文，不能依赖一次追加永久生效。正文仍保留原 directive，以便历史显示与编辑恢复。提示只解释已解析且由可信目录确认的选择，不把任意用户文本整体升级为系统指令。

前版泛指的 `@dynamic_prompt` 也是官方扩展点，但它将返回值设置为整个系统消息，不会自动追加到现有内容。本项目明确采用上面的保留 content blocks 的 `@wrap_model_call` 示例，避免用仅含选择内容的新字符串覆盖已有指令。decorator、ModelRequest 和 override 是官方 API；提取本轮输入、目录映射和生成选择说明仍是必要的应用代码，不称为官方预置选择 middleware。

本 spec 不预设新的选择 state schema、`run_context` 字段或持久化选择对象。先在现有提交/模型请求边界取到对应用户输入，完成最小解析与提示接入；具体挂载位置以锁定版本公开 API 和现有装配为准，不另起一套 graph。

| 场景 | 采用的既有机制与限制 |
| --- | --- |
| 新消息 | 本轮选择来自本次提交；没有新引用时不生成新的明确选择提示。 |
| 工具循环 | 使用同一运行的用户任务、官方模型请求和工具消息；不能把最近一条 tool message 当作新选择来源。 |
| 编辑/主动重试 | 沿用官方消息、分支和重试入口，以对应用户输入为依据，按当前目录确认可用性；验证实际源消息定位，不扫描所有旧引用拼成新选择。 |
| 审批恢复 | 沿用既有 LangGraph checkpoint、interrupt/resume 和执行门禁，不把 resume 作为新用户提交；不新增引用内容摘要或快照匹配恢复协议。 |
| 完成/取消/失败 | 沿用线程历史与现有运行资源生命周期，不创建引用审查库或另一套 checkpointer。 |

Agent Server 已管理持久化；既有技能快照、工具目录、授权与恢复检查继续按当前实现执行，本功能不重构这些机制。历史消息和技能读取结果可能留在上下文中，所以“本轮没有新选择”不等于“历史技能影响完全清空”。不得承诺官方会自动清除技能内容，或为实现这一承诺建立自定义历史清理系统。

目录解析失败由现有 Agent 接入边界报告；文件读取、工具调用、权限与 Provider 错误保留各自 owner 和既有处理。用现有 LangGraph SDK/HTTP 与 run/tool error 展示反馈，沿用编辑重发、重试及审批恢复，不新增私有 stream event、引用错误协议或自动重发。提交前未被接收时保留草稿，Agent 已接收后保留用户消息；不得因读取或执行失败声称引用已完成调用。

取消“任一选择异常都必须在首个模型调用前整次失败”的统一预检设计。能在目录解析时发现的问题及时说明；后续 `read_file` 或工具失败按现有运行机制处理。确定性目录/权限校验与模型决定何时读取、采用哪个工具应分别验收，不能将提示遵从性描述为框架硬保证。

## 6. 代码结构与所有权

下面列出前端官方安装产物与现有接入 owner。后端依赖关系另表说明，不将项目现有路径列成必须改动的文件清单；官方不会生成 OpenDesign 的业务文件。

```text
apps/desktop/
  package.json, pnpm-lock.yaml                    # 经验证的 assistant-ui 与同版本 Lexical peers
  src/components/MyAssistant.tsx                 # 现有文件：读取目录并向 Thread 传入 items/加载状态
  src/components/assistant-ui/elements/
    composer-trigger-popover.aui.tsx              # 官方 CLI 安装；两种触发共用；有限展示定制
    directive-text.aui.tsx                        # 官方 CLI 安装；使用 createDirectiveText
    directive-text.tsx                            # 官方传递依赖；保持原有 options 与 API
    thread.aui.tsx                                # 现有官方组合；集中组合 Lexical、两个触发器和消息 Text
    __tests__/                                    # 接线、展示定制与官方格式/行为兼容性
  src/components/ui/badge.tsx                    # 官方传递依赖；已有则复用并检查 CLI 差异
  src/components/plugins/plugins/plugin-runtime-provider.tsx # 复用已存在的插件状态 owner
  public/plugin-icons/                            # 已下载；组件直接引用 public URL
    rhino.svg                                     # Rhino 官方图标
    dlubal-rfem.svg                                # Dlubal RFEM 官方图标
  src/hooks/use-skill-catalog.ts                  # 复用现有 Host+Agent 投影与 refresh
  src/lib/skills/, src/lib/plugins/               # 继续使用现有 typed clients/contracts
  tests/e2e/composer-references.spec.ts           # 浏览器交互与视觉尺寸
```

后端继续从已锁定依赖直接 import 官方 API，不复制 SDK 源码到项目，也不在前端 Elements 目录放置后端接入代码。

| 既有后端位置（相对 `apps/backend/agent-server/`） | 与本功能的关系 |
| --- | --- |
| `app/agent/composition.py`、`params/assembly.py` | 现有 `create_deep_agent` 及参数装配入口，复用单图结构。 |
| `app/agent/params/skills/` | 复用 `/skills/`、既有快照与 SkillsMiddleware 接入，不新增全文预加载器；现有 RefreshingSkillsMiddleware 是项目代码。 |
| `app/agent/plugin_runtime/discovery.py`、`catalog.py`、`run_scope.py` | 复用 MCPAdapter、合格工具目录和执行门禁；插件提示偏好不构成必须修改这些文件的理由。 |
| `app/agent/params/system_prompt/`、`params/middleware/` | 基础提示与官方 middleware 的现有装配位置；通过官方 `@wrap_model_call` 追加上下文示例接入最小解析、目录确认和提示。只改实际拥有该职责的位置，不预设新文件或分层包。 |
| `app/agent/agent.py`、`run_context.py` | 既有运行入口与上下文依赖，不预设新增引用字段或改造恢复链。 |
| `tests/agent/` | 在对应 owner 的既有测试组织中验证格式接入、提示内容和权限回归；测试需要时保存锁定 formatter 的兼容样例，不预建 fixtures 目录体系。 |

最小接入代码仍由 Agent Server 拥有，不迁移执行职责给 Desktop。具体改动文件须以公开 API 接入验证结果收敛，不能从本表推导出各层都要增加逻辑。只有目录关联或现有挂载点确有缺口时才提出必要改动，不新建技能执行器、插件调度器或引用状态管理层。

`thread.aui.tsx` 的主 Composer 与 EditComposer 在各自 runtime scope 内建立独立 Root，直接组合 npm 包的 `LexicalComposerInput` 和同文件内的两种触发器函数；各函数调用 `unstable_useMentionAdapter` 并返回官方 `ComposerTriggerPopover`。同文件配置 `createDirectiveText` 返回的 Text 组件，接入 `MessagePrimitive.Parts.components.Text`。`MyAssistant.tsx` 仅通过 Thread 的 typed props 传入技能/插件 items、加载/错误展示状态和刷新回调；items 类型复用官方导出，不另建 adapter schema。所需 props 是本项目对现有 Thread 的窄组合修改，须记录差异，不宣称是上游既有 API。取消此前为了跨文件注入规划的 `ComposerReferenceTriggers`、`UserReferenceText` slots，不增加替换整个输入框的 `ComposerInput` slot。Lexical 保持默认 formatter，图标通过公开 directiveChip 展示配置；尺寸、主/编辑模式和现有 gate 留在对应 Composer，textarea 特有的 rows/ref 操作不泄漏到 Lexical。

`MyAssistant.tsx` 继续拥有唯一 runtime，`ComposerPrimitive` 管理 draft/send/cancel。在已受现有 Provider 覆盖的 `MyAssistant` 组件中读取 `useSkillCatalog` 与 `usePluginRuntime`，通过现有 Agent client 读取可用工具并形成官方 items；同一份已加载结果供主/编辑 Composer 使用。不要在创建 `MyAssistantProvider` 前调用依赖它的 hook。复用现有 refresh、请求状态和生命周期；异步结果必须防止旧 connection/generation 覆盖，但不为此新建全局 Provider、Root Layout 层级或专用缓存系统。管理页继续使用原有 owner。

第 3.4 节两个官方 Element 及传递依赖是明确采用的安装清单，并实际进入菜单和用户消息渲染链。不再规划独立的 `composer-references.tsx`、`composer-reference-popover.tsx`、`composer-reference-input.tsx`、`user-reference-text.tsx`、`reference-chip.tsx`、`composer-reference-plugins.tsx` 或 `reference-format.ts`。现有 `MyAssistant.tsx` 与 `thread.aui.tsx` 完成目录 props 到官方组件的连接，不重新实现 adapter 算法、matcher、formatter、编辑器或键盘状态。Agent 复用既有目录类型、输入限制和安全错误表示，不增加引用专属 schema/常量体系。官方明确要求后端处理 directive，因此仍需最小解析、可信目录关联和提示接入；技能读取、MCP 调用与持久化采用已有框架功能。测试样例跨端复核不构成运行时 cross-project import。

实施时同步更新 `apps/desktop/docs/design-system.md`、`frontend-engineering.md`，记录官方安装来源、Thread 的 items 数据传入，以及 Popover 的 CSS/展示 JSX 修改。`DirectiveText` 保持官方 API，不扩展 options。菜单源码不查询业务目录，Thread 中只有官方组件组合；项目目录查询仍在现有业务 owner。registry 更新需核对布局差异。无新 Tauri Core 命令、Business API 或 MCP Provider 协议；不复制整个 Thread、Agent state 或 trigger/runtime。

## 7. 验收与完成证据

1. **官方安装、依赖与扩展点：** 保存 CLI 安装输出、实际锁文件、peer 检查和 registry `view`/`--dry-run` 结果；核对第 3.4 节文件路径、传递依赖、实际 imports、Windows 无展平副本，并记录安装基线与有限定制差异。确认菜单消费 `ComposerTriggerPopover`、候选使用 `unstable_useMentionAdapter`、格式使用 `unstable_defaultDirectiveFormatter`、消息消费官方 `createDirectiveText`、输入直接消费包内 `LexicalComposerInput`。运行类型检查；验证 Root 隔离、两种 Directive、胶囊和实际 editable ARIA。主输入与历史编辑同时存在时无重复字符注册、串草稿或焦点抢占。第 3.5 节差异逐项记录，不以创建自定义 formatter/插件来默认消除。此门槛通过前，不能宣称完整 Lexical 路线已验证。
2. **文本契约：** 以锁定官方 formatter 生成的样例验证 ID/type、有无 name、特殊名称、重复引用及复制/恢复，核对 Python 最小接入的兼容性。验证未知 type 不转为选择、ID 由可信目录解析，附件/工具/助手消息不作为本轮新选择。残缺语法和 Markdown 代码/引文/转义分别记录前后端的实际结果；覆盖 content 字符串/数组两种形式及附件来源边界；第 3.5 节保护差异未解决时不得报告“材料完全隔离”或全部要求通过，不为通过用例默认实现自定义 parser。
3. **前端交互：** 覆盖两触发器、空查询全目录、官方空白终止、换行/Tab、邮箱/路径、代码区、光标/非折叠选择和中文组合输入，区分官方实际行为与第 3.5 节附加要求。覆盖加载/旧响应/部分失败、空候选按键、Escape 与编辑取消、鼠标选择后继续输入、跨输入复制、整体删除与撤销/重做。验证 320px 总高度、shell 等宽、短/窄窗口、固定标题、内部滚动与有效 active descendant；检查菜单 `Boxes` 和两份插件 SVG 的浅/深色效果。超过 50 项的虚拟化和三处相同品牌图标仍是未解决项，不计为基础官方路线已通过。
4. **发送和迁移回归：** 选中零次 run，主动发送一次只创建一次提交；只有胶囊可发送，模型可执行明确任务或询问所需信息。按钮、键盘和编辑发送经过同一 gate。附件粘贴/拖放、Dictate、模型选择、输入高度、线程草稿切换和取消编辑保持正常；提交前拒绝保留草稿，接收后失败保留用户消息并可按既有路径修正重发。
5. **Agent focused：** 分别验证确定性接入与模型行为。接入测试覆盖当前用户输入定位、type/ID 提取与提示去重、未知/停用/未附加项、可信目录关联、技能明确指令和插件偏好提示；确认追加选择上下文保留全部原有系统 content blocks、不改写 checkpoint 消息，偏好不额外缩减其他已授权工具，既有权限/审批持续生效。集成轨迹确认模型通过官方 `read_file` 读取指定技能，并按任务使用相应插件工具；一次成功不构成必然加载或工具选择保证。重试/编辑使用正确用户输入，审批 resume 沿用既有 checkpoint，下一条无引用消息不被标为新的明确选择；同时如实记录历史技能内容仍可能存在。不验收已取消的全文预加载、额外预算、引用摘要快照、历史清空或整批模型前原子失败机制。
6. **完整验证与真实路径：** Desktop 运行 focused Jest/Playwright，以及作用域要求的 `pnpm run typecheck`、`pnpm test`、`pnpm run lint`、`pnpm run format:check`、`pnpm run build`、`pnpm run test:e2e`；Agent 按当前作用域说明运行 focused/full pytest。核对素材进入 `out/plugin-icons/`。浏览器 fixture 只证明交互/协议；真实 Tauri WebView + Agent 分别用已启用技能、已附加 RFEM/Rhino 验证目录、图标、一次发送、技能读取和插件选择。真实工程软件调用、原生输入法和 approval resume 证据分别记录。
7. **文档：** 实施后更新 `docs/status.md`、Desktop/Agent 当前架构和用户可见行为文档。仅修改本 spec 时执行仓库根目录 `pwsh -NoProfile -File scripts/check-docs.ps1` 和受影响路径 `git diff --check`；未跟踪文件另检查空白。只报告实际执行结果，依赖兼容、Lexical/Agent 集成和原生路径在取得证据前均保持未验证状态。

## 8. 设计依据

- [assistant-ui Slash commands](https://www.assistant-ui.com/elements/composer-slash-commands)：`/` 触发与 `.Action` 的即时执行语义，以及 `Unstable_` 稳定性边界。
- [assistant-ui Mentions](https://www.assistant-ui.com/elements/composer-mentions)与[Composer trigger popover](https://www.assistant-ui.com/elements/composer-trigger-popover)：显式 items、`.Directive`、两个字符共用 Root、flat adapter、键盘与无障碍语义。
- [assistant-ui Mentions in Chat](https://www.assistant-ui.com/docs/guides/mentions)与[Directive text](https://www.assistant-ui.com/elements/directive-text)：Lexical 原子胶囊、序列化、消息渲染和后端解析。
- [官方 Trigger Popover registry source](https://r.assistant-ui.com/base/files/composer-trigger-popover/components/assistant-ui/elements/composer-trigger-popover.aui.tsx)、[LexicalComposerInput](https://github.com/assistant-ui/assistant-ui/blob/main/packages/react-lexical/src/LexicalComposerInput.tsx)、[DirectiveNode](https://github.com/assistant-ui/assistant-ui/blob/main/packages/react-lexical/src/nodes/DirectiveNode.tsx)与[SyncPlugin](https://github.com/assistant-ui/assistant-ui/blob/main/packages/react-lexical/src/plugins/SyncPlugin.tsx)：现成组件边界、`directiveChip`、公开插件入口、节点恢复与默认 parser 回退。链接源码会变化，实施证据须绑定实际采用的包版本。
- [官方 defaultDirectiveFormatter](https://github.com/assistant-ui/assistant-ui/blob/main/packages/core/src/adapters/directive-formatter.ts)：默认格式、省略 name 的语义及可表示性限制；[官方后端处理说明](https://www.assistant-ui.com/docs/guides/mentions#processing-mentions-on-the-backend)要求应用解析 directive，没有提供 OpenDesign 目录映射或完整 Markdown 材料保护。
- [Deep Agents Skills](https://docs.langchain.com/oss/python/deepagents/skills)与[SkillsMiddleware API](https://reference.langchain.com/python/deepagents/middleware/skills/SkillsMiddleware)：技能目录与渐进式读取；没有本 spec 旧版规划的模型前选中全文预加载契约。
- [Deep Agents Code 技能调用](https://docs.langchain.com/oss/deepagents/code/memory-and-skills#invoke-a-skill-mid-session)：`/skill:` 属于终端应用，不作为 SDK 接口使用。
- [LangChain MCP 工具](https://docs.langchain.com/oss/python/langchain/mcp/tools)与[MCP 连接](https://docs.langchain.com/oss/python/langchain/mcp/connections)：官方 MCPAdapter、ClientGroup 和工具调用；本项目已采用，不新增替代链路。
- [assistant-ui LangChain Runtime](https://www.assistant-ui.com/docs/runtimes/langchain)：现有 `useStreamRuntime`、默认 `messagesKey` 与官方 useStream 提交；[LangChain Messages](https://docs.langchain.com/oss/python/langchain/messages)说明 HumanMessage 与 content blocks。
- [LangChain Dynamic prompt 追加示例](https://docs.langchain.com/oss/python/langchain/middleware/custom#dynamic-prompt)与[上下文工程](https://docs.langchain.com/oss/python/langchain/context-engineering)：采用 `@wrap_model_call`、保留 system_message 的 content blocks 并 override 本次请求；区别于替换系统消息的 `@dynamic_prompt`。项目相关提示与目录解析仍需应用提供。
- [LangGraph 持久化](https://docs.langchain.com/oss/python/langgraph/persistence)：线程、checkpoint 和恢复；Agent Server 管理持久化，本功能不建立独立引用记录或 checkpointer。
- [Next.js public 目录](https://nextjs.org/docs/app/api-reference/file-conventions/public-folder)、[静态导出](https://nextjs.org/docs/app/guides/static-exports)、[Image](https://nextjs.org/docs/app/api-reference/components/image)与[Tauri Next.js 集成](https://v2.tauri.app/start/frontend/nextjs/)：前端静态资源的项目根目录、引用路径、导出目录和打包关系；[Tauri 额外资源](https://v2.tauri.app/develop/resources/)用于前端目录之外的文件。
- [OpenDesign 当前架构](../../architecture/overview.md)、[Desktop 当前架构](../../../apps/desktop/docs/architecture.md)、[Agent Server 当前架构](../../../apps/backend/agent-server/docs/architecture.md)：现有 state、协议、审批与 Provider 边界；代码和新近测试继续是实现事实源。

## 实施验证后的已确认兼容限制（2026-09-27）

50 条候选实测发现官方高亮不会自动滚入视野；用户批准在已安装的 `composer-trigger-popover.aui.tsx` 内增加最小展示滚动：订阅已有 scope 的高亮与 items，使用 DOM `scrollIntoView` 的 nearest 对齐。列表包装层添加 flex 高度约束，保证滚动发生在菜单内部。官方触发、方向键、索引、选择和 formatter 继续保持原样；此项为明确批准的展示定制。

用户确认继续使用官方 react-lexical 0.2.15 原版行为：从输入框复制胶囊再粘贴时，完整 `:type[label]{name=id}` 文本及身份保留，但不会自动重建原子胶囊。验收以保留身份和正确发送为准；粘贴后的胶囊外观／原子删除列为待上游修复，不新增本地 Lexical 插件。菜单选中、历史编辑恢复仍使用官方胶囊。

已安装版本的 ContentEditable 只有输入标签等已公开透传项，未自动关联菜单 controls/active-descendant；菜单自身保留官方 listbox/option/highlight 语义。完整读屏关联、原生 IME 和超过 50 项虚拟化仍未验收，不将基础输入标签与浏览器 composition 测试等同于这些能力。
