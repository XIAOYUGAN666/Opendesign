# OpenDesign Desktop Model Selector 官方组合设计

日期：2026-07-18
状态：设计已批准；尚未实施

## 目标

将 Desktop Host 的模型选择器与 assistant-ui 官方 **With search, provider filters + groups** 组合方式对齐，同时保留 OpenDesign 现有的 LangGraph `runConfig.custom` 集成。

五个后端允许模型及其各厂家专属的思考强度列表保持不变。新建任务默认选择 `DeepSeek V4 Flash + High`，确保触发器和首次运行配置从初始状态起就具有有效的思考强度。

## 用户体验

- 编辑器触发器使用官方 Model Selector 的触发器与取值组合，展示当前厂商 Logo、模型名称、有效思考强度和下拉箭头。
- 弹出层包含官方搜索输入框、可多选的厂商筛选标签、厂商标题、分组模型条目和 `Thinking` 行。
- 厂商只提供 `OpenAI` 和 `DeepSeek`；未选择任何厂商筛选项时同时展示两个分组。
- 模型搜索匹配模型 ID、名称和厂商关键词；厂商筛选与搜索条件共同生效。
- 每个模型条目只展示厂商 Logo 和模型名称，删除现有描述性副标题。
- 初始选择固定为 `DeepSeek V4 Flash + High`。
- 思考强度遵循 assistant-ui 官方 Sticky Selection 规则：当前模型不支持的强度仍保留在内部状态中，但不会写入当前运行配置；切回支持该强度的模型时自动恢复。用户明确选择强度后，选择器不得自行生成回退值。

## 组件设计

- 将本地 `model-selector.tsx` registry 组件同步至当前 assistant-ui 官方 Base UI 实现，包括焦点锚点、键盘导航、combobox 语义、radiogroup 强度控制、对齐 API 和可搜索内容行为。
- 仅在不改变官方 Model Selector 行为或无障碍语义的位置保留项目共享的按钮交互样式类，作为受控的本地样式适配。
- 新增本地厂商 Logo 组件：`OpenAILogo` 基于 assistant-ui 官方 `logos` registry 条目，DeepSeek 品牌 SVG 通过同一 `ReactNode` 图标合同提供。
- 在 `ThreadModelSelector` 中依照官方示例组合 `ModelSelector.Root`、`Trigger`、`Content`、`Search`、`List`、`Empty`、`Group`、`Item` 和 `Effort`。厂商筛选标签使用 Base UI `ToggleGroup` 与 `Toggle`，并采用官方的事件传播和焦点交接行为。
- `modelCatalog.ts` 继续作为后端允许模型和思考能力的事实来源。删除展示描述，但不修改模型 ID、名称、顺序或强度列表。

## 状态与数据流

- 将受控思考强度的初始状态设为 `high`；该值既受默认 DeepSeek 模型支持，也受所有允许的 OpenAI 模型支持。
- 写入 `reasoning_effort` 前，继续通过 assistant-ui 的 `resolveModelEffort` 解析当前受控强度。
- 继续通过 `composer.setRunConfig({ custom: ... })` 发送现有严格字段；不得切换到默认 Model Selector 包装器所描述、仅适用于 AI SDK 的 `config.modelName` 传输方式。
- 保留 `thread.custom.last_model` 模型持久化、Web Search 状态、操作系统 IANA 时区处理、新线程转正行为和运行配置冻结语义。
- 厂商筛选状态只用于界面展示，不得持久化到线程元数据，也不得发送给 Agent Server。

## 无障碍与交互

- 保留官方 combobox、listbox 和 radiogroup 语义，以及方向键、Enter、Escape、Tab、Home 和 End 的键盘行为。
- 厂商筛选标签拦截 Command 对 Enter、Home 和 End 的处理；垂直方向键将焦点交还给 Command 输入框，与官方示例一致。
- 搜索和筛选使用与所选官方参考一致的可访问英文标签；厂商分组名称和模型名称保持品牌原文。
- 弹出层必须在紧凑的编辑器布局中保持可用，并且不得遮挡发送控件。

## 验证方案

- 模型目录测试验证五个模型的 ID 和顺序保持不变、展示描述已删除、各厂家强度列表保持不变，以及初始模型仍为 DeepSeek。
- 线程模型选择器测试验证新的默认 `High` 可见并写入 `runConfig.custom`、历史线程模型仍能恢复、模型或强度变更仍保留 Web Search 和线程元数据，以及官方 Sticky Selection 解析会省略不支持的值。
- 组件交互测试验证搜索、空状态、OpenAI/DeepSeek 标签筛选、厂商分组、只含 Logo 与名称的模型条目、模型选择、`Thinking` 控件和键盘行为。
- 执行相关 Vitest 测试、完整 Desktop Host 测试套件和 `npm run build`。
- 在当前架构和开发测试文档中同步记录用户可见的选择器行为，以及实际执行的验证命令与结果。

## 非目标

- 不修改 Agent Server 模型目录、模型工厂、中间件或 Runtime Context schema。
- 不新增模型、厂商、描述、模型路由、厂商凭据或模型能力推断。
- 除 assistant-ui 的内存 Sticky Selection 外，不持久化思考强度或厂商筛选界面状态。
