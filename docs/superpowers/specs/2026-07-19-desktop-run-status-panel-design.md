# Desktop Cowork 式任务状态栏设计

- Owner: OpenDesign Team
- Status: Approved
- Date: 2026-07-19
- Scope: `apps/desktop-host`

## 1. 摘要

OpenDesign Desktop Host 在聊天工作区右侧增加一个可折叠的任务状态栏。它高保真借鉴 Claude Cowork 的宽屏布局与卡片折叠逻辑，但继续使用 OpenDesign 已采用的官方 assistant-ui、`@assistant-ui/react-langchain`、LangGraph 和 Deep Agents 架构。

状态栏的第一个模块是“任务进度”，对应 Cowork 的 Progress 卡片。它直接投影 Deep Agents 官方 `todos` state，不在前端复制计划、不解析 `write_todos` 工具参数，也不引入自定义 Agent 状态机。未来可以在同一状态栏中增加其他同级模块，但 Working folders、Context、Sources、Usage 等不属于本期范围。

右侧状态栏和现有左侧栏使用一致的推动式宽度过渡。点击开关时，右栏平滑进入或退出 flex 布局，主线程同步让位或回收空间；窗口变窄到阈值时，右栏自动平滑折叠，不转换为 overlay、drawer 或 modal。

## 2. 背景与当前实现

当前实现位于：

- `apps/desktop-host/src/assistant/AssistantShell.tsx`：在聊天工作区中组合 `ThreadView`、右上角开关和 `RunStatusPanel`，并协调推动式布局与响应式自动收起。
- `apps/desktop-host/src/assistant/runStatus/DeepAgentProgressSection.tsx`：使用 `useLangChainState<DeepAgentTodo[]>("todos", [])` 直接读取 Deep Agents Todo。
- `apps/desktop-host/src/assistant/runStatus/RunStatusPanel.tsx` 和 `RunStatusSection.tsx`：分别封装整栏的宽度/焦点语义与基于 Base UI 的卡片折叠语义。
- `apps/desktop-host/src/shell/WindowTitleBar.tsx`：只保留左侧栏、导航和 Windows 窗口控制；右侧状态栏开关不属于窗口标题栏。

这条数据和界面路径继续遵循官方方向：LangGraph state 是 Todo 事实源，右栏与卡片折叠均为 renderer UI 状态。

## 3. 设计依据

### 3.1 Claude Cowork 交互参考

Claude Cowork 的公开产品说明强调：复杂任务会先形成计划、拆成子任务，并在执行期间持续提供步骤和进度可见性，使用户可以监控或干预工作。用户提供的 Cowork 截图进一步确定本设计的视觉事实：

- 宽屏时状态区是聊天工作区右侧的固定栏，而不是浮层。
- 顶部存在独立的 Progress 卡片。
- Progress、Working folders、Context 等是同级、可独立折叠的长卡片。
- 右上角图标控制整条右栏。
- 窗口宽度不足时，右栏整栏折叠，主内容回收宽度。

本设计只借鉴上述布局、密度和交互逻辑，不复制 Anthropic 商标、插画或其他品牌资产，也不声称复刻其内部实现。

### 3.2 Deep Agents Todo 契约

Deep Agents 内置 `todos` state。每项状态按 `pending -> in_progress -> completed` 变化，前端应直接响应状态更新。官方 Todo 前端模式同时建议显著展示计划进度、弱化已完成事项，并处理计划尚未生成时的空状态或加载状态。

### 3.3 assistant-ui LangChain Runtime 契约

OpenDesign 使用的 `@assistant-ui/react-langchain` 基于 External Store Runtime，LangGraph state 是事实源。`useLangChainState<T>(key, defaultValue)` 用于直接读取 `todos`、files、plans 等自定义 state key，避免从不完整的 tool-call 参数重建状态。

因此本功能属于 Desktop Host 的 Run State Display：前端只负责投影和界面状态，不改变 Agent Server、Deep Agents TodoListMiddleware、LangGraph state schema、Tauri 或 MCP provider。

## 4. 目标与非目标

### 4.1 目标

- 增加一个 Claude Cowork 式、可扩展的右侧任务状态栏。
- 让用户通过 chat 主页面右上角按钮平滑展开或折叠整条右栏。
- 在宽度不足时自动平滑折叠右栏，保证主线程可用。
- 将现有 Deep Agents Todo 展示升级为状态栏顶部的 Progress 模块。
- 保持 LangGraph `todos` 为唯一计划事实源。
- 提供明确的空状态、计划生成状态、三种 Todo 状态和任务切换行为。
- 覆盖深浅主题、键盘、焦点、reduced motion 和最小窗口。
- 为后续同级状态模块提供稳定而小的界面接口。

### 4.2 非目标

- 不实现 Working folders、Context、Sources、Usage 或其他后续模块。
- 不允许用户在前端新增、删除、完成或重新排序 Todo。
- 不实现可拖拽改变右栏宽度。
- 不实现 overlay、drawer、sheet 或 modal 形式的状态栏。
- 不跨应用重启保存右栏开关或模块折叠状态。
- 不新增前端 Agent store、自定义流事件、自定义消息协议或第二条后端连接。
- 不修改 Agent Server、Tauri、Deep Agents state schema 或 MCP provider。
- 不把状态栏演变为工具执行器、workflow router 或 Agent 状态机。

## 5. 信息架构

```text
AssistantShell
├── WindowTitleBar
└── Chat Workspace
    ├── Thread area
    │   ├── ThreadView
    │   └── Run status panel toggle (top right)
    └── RunStatusPanel
        └── DeepAgentProgressSection
            └── RunStatusSection
```

右栏只出现在 `chat` surface。进入连接器页面时不渲染状态栏及其开关；返回聊天页面后恢复当前 renderer 会话内的整栏开关状态。

状态栏内部按垂直顺序排列同级状态模块。本期只有 `DeepAgentProgressSection`，并固定为第一项。未来模块不得绕过 `RunStatusSection` 自建另一套卡片标题、折叠或间距规则。

## 6. 模块、界面与 seam

### 6.1 `AssistantShell`

职责：

- 保存当前 renderer 会话内的 `statusPanelOpen: boolean`。
- 组合 `ThreadView` 和 `RunStatusPanel`。
- 在相对定位的 Thread 容器右上角渲染受控开关，并持有该按钮 ref。
- 提供用于测量“聊天工作区总可用宽度”的容器 ref。

它不读取或保存 Todo，不知道 Progress 的渲染细节，也不把开关写入 navigation surface、Thread metadata 或 runtime context。

### 6.2 Chat workspace 状态栏开关

职责：

- 位于 chat 主页面的右上角，不位于最上方的 `WindowTitleBar` 或 Windows 窗口控制区。
- 只表达用户的展开/折叠意图，不管理面板宽度、动画、响应式或 Todo。
- 由 `AssistantShell` 渲染在相对定位的 Thread 区域内；右栏推动 Thread 缩小时，按钮随 Thread 的右边缘向左平滑移动到分隔线旁。

`WindowTitleBar` 继续只负责左侧栏、导航和 Windows 窗口控制，不接收状态栏 props，也不接触 Progress 或 Todo 细节。

### 6.3 `RunStatusPanel`

职责：

- 隐藏整栏的展开/折叠布局、宽度过渡、滚动、`aria-hidden`、`inert` 和 pointer-events 细节。
- 提供固定宽度的内部内容区，避免宽度动画期间卡片文字不断重排。
- 按顺序容纳状态模块。

建议外部界面保持很小：

```ts
type RunStatusPanelProps = {
  open: boolean;
  returnFocusRef: RefObject<HTMLButtonElement | null>;
  children: ReactNode;
};
```

响应式“何时关闭”由 `AssistantShell` 的工作区协调逻辑决定，面板本身只忠实呈现 `open`。`AssistantShell` 持有 chat 主页面状态栏开关 ref，并传给 `RunStatusPanel`；面板从打开变为关闭时，若 `document.activeElement` 位于面板内，则通过该 ref 把焦点送回开关。这样焦点修复不会泄漏到 Progress 模块，也不会要求用全局 DOM 查询耦合聊天区和状态栏。

### 6.4 `RunStatusSection`

职责：

- 提供 Cowork 式长卡片、标题、chevron、标题按钮、展开内容和统一动画。
- 统一 `aria-expanded`、键盘操作、边框、圆角和内容间距。

建议界面：

```ts
type RunStatusSectionProps = {
  title: ReactNode;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  children: ReactNode;
};
```

不为单一 Progress 模块引入 type registry、manifest 或动态模块协议。一个状态模块和测试适配器不足以证明需要更宽的 seam。

### 6.5 `DeepAgentProgressSection`

职责：

- 使用 `useLangChainState<DeepAgentTodo[]>("todos", [])` 读取当前 Thread 的 Todo。
- 使用 assistant-ui Thread state 判断 Thread 加载和 Run 状态。
- 在 render 中派生完成数量、当前步骤和状态样式。
- 管理当前 Thread 内 Progress 卡片的 UI-only 展开状态及用户手动覆盖。

它不修改 Todo，不调用 runtime submit，不解析 `write_todos` 工具参数，也不向其他模块暴露 Todo store。

## 7. 整栏布局与动画

### 7.1 宽度

- 状态栏目标宽度：`320px`。
- 建议定义语义 CSS 变量 `--run-status-panel-width: 320px`。
- 外层是 chat workspace flex row 的 `shrink-0` 子项。
- 内层保持固定 `320px`，外层只在 `0` 与 `320px` 之间改变宽度并裁切溢出。

### 7.2 推动式过渡

展开和折叠复用现有左侧栏契约：

```text
duration: 220ms
easing: cubic-bezier(0.22, 1, 0.36, 1)
property: width
```

行为要求：

- 打开时右栏从右侧平滑获得宽度，`ThreadView` 同步缩小。
- 关闭时右栏平滑归零，`ThreadView` 同步扩张。
- 不通过条件挂载导致闪切。
- 不使用 `transform` 把面板覆盖在 Thread 上。
- 左右栏同时变化时使用相同 duration/easing，避免节奏冲突。
- `prefers-reduced-motion: reduce` 时取消宽度和卡片内容过渡。

关闭态要求：

- 外层 `width: 0`、`overflow: hidden`、`pointer-events: none`。
- 设置 `aria-hidden="true"` 和 `inert`。
- 内部卡片状态保留，不因整栏折叠卸载。

### 7.3 主页面右上角开关

- 使用 Lucide `PanelRight` 系列图标，与现有左栏开关属于同一视觉语言。
- 位于 chat 主页面 Thread 区域的右上角，不位于 `WindowTitleBar` 或 Windows 窗口控制之前。
- 通过相对定位的 Thread 容器配合 `top-3 right-3` 放置；右栏展开时，flex 推动 Thread，按钮随其右边缘平滑左移而不闪切。
- 关闭时 accessible name 为“展开任务状态栏”。
- 打开时 accessible name 为“折叠任务状态栏”。
- 暴露 `aria-controls` 和 `aria-expanded` 或语义等价状态。
- `Enter` 和 `Space` 可操作，focus ring 使用现有 Button 语义。

## 8. 响应式自动折叠

### 8.1 测量对象与阈值

响应式判断测量 chat surface 的总可用宽度，即同时容纳 `ThreadView` 和 `RunStatusPanel` 的稳定父容器；不得测量会随右栏开关改变的 Thread 内容宽度，以免形成反馈循环。

阈值固定为：

```text
chat workspace < 920px => compact
chat workspace >= 920px => wide
```

该阈值为约 `320px` 右栏保留约 `600px` 主线程空间。实施不得根据 Todo 长度、消息内容或显示器物理尺寸动态改变阈值。

### 8.2 状态转换

```text
wide -> compact:
  如果右栏打开，则 setOpen(false)，并使用正常 220ms 过渡

compact -> wide:
  不自动打开

compact 内用户点击开关:
  允许用户显式重新打开或关闭
```

自动关闭只在进入 compact 的边沿触发一次。这样右上角开关在窄布局中仍然有用，同时不会在每次 ResizeObserver 回调中立即撤销用户的显式选择。

左侧栏打开使 chat workspace 跨过阈值时，应用同一规则。应用初始就在 compact 宽度时，右栏默认关闭。

## 9. Progress 卡片

### 9.1 卡片层级

Progress 是状态栏顶部的一整张 `RunStatusSection`：

展开态：

```text
┌──────────────────────────────┐
│ 任务进度                  ﹀ │
├──────────────────────────────┤
│ ● 当前执行步骤               │
│ ✓ 已完成步骤                 │
│ ○ 待处理步骤                 │
└──────────────────────────────┘
```

折叠态：

```text
┌──────────────────────────────┐
│ 任务进度                  › │
└──────────────────────────────┘
```

Todo 的 `pending`、`in_progress`、`completed` 是卡片内部的事项状态，不是三个外层状态模块。

### 9.2 视觉

- 状态栏使用 OpenDesign `bg-chrome` 或语义等价背景。
- 卡片使用 `bg-background`、`border-border`、`rounded-xl` 和轻量阴影或无阴影。
- 卡片之间使用约 `8-12px` 的垂直间距。
- 标题行高和内边距保持紧凑，chevron 位于最右侧。
- 所有图标使用 Lucide 或纯 CSS 形状，不使用 emoji 或 Anthropic 资产。
- 浅色和深色主题只使用当前语义 token，不硬编码 Claude 色值。

### 9.3 空、加载与数据状态

1. **空状态**：当前 Thread 没有 Todo 且没有运行。卡片仍可展开，内部使用 OpenDesign 自有的三节点进度示意和文案“较长任务的执行计划将在这里显示。”不伪造 Todo。
2. **创建计划**：Thread 正在运行但 Todo 仍为空。显示轻量 spinner 和“正在创建计划…”。
3. **已有计划**：按 LangGraph state 提供的原始数组顺序渲染 Todo，不在前端重新排序或按状态分组。
4. **Thread 加载**：切换任务且新 Thread state 尚未就绪时显示轻量骨架，不短暂显示上一 Thread 的 Todo。

### 9.4 Todo 行

- `in_progress`：使用主色活动图标；只有数组中第一条 `in_progress` 事项显示动画。
- `completed`：使用勾选图标、降低文字权重并显示删除线。
- `pending`：使用中性空心圆或 1-based 步骤序号。
- 图标之外必须使用文字样式表达状态，不能只靠颜色。
- 长内容允许自然换行，不产生水平滚动。
- key 不包含 `status`，避免单纯状态更新导致事项不必要地重新挂载。若后端未来提供稳定 Todo id，优先使用 id；当前使用稳定的内容与位置组合。
- 未知状态使用中性图标和原始内容降级展示，不使整个状态栏崩溃。

### 9.5 模块展开规则

- Progress 的展开状态与整条状态栏相互独立。
- 当前 Thread 首次出现非空 Todo 时，Progress 默认展开。
- 用户手动折叠后，后续流式 Todo 更新不得强制重开。
- 切换 Thread 时清除上一 Thread 的手动展开覆盖，并依据新 Thread 状态重新建立默认值。
- Run 完成后保持当前展开状态，不自动收起。
- 整条右栏关闭期间 Todo 继续通过 runtime 更新，但不得强制打开右栏。

## 10. 状态与数据流

```text
Deep Agents TodoListMiddleware
        |
        v
LangGraph state.todos + Checkpointer
        |
        v
@assistant-ui/react-langchain useStreamRuntime
        |
        +--> assistant-ui Thread / Run state
        |
        +--> useLangChainState("todos", [])
                 |
                 v
        DeepAgentProgressSection
```

数据分为两类：

### 10.1 Agent 事实

- Todo 内容与状态来自 `LangGraph state.todos`。
- Thread、Run、loading 和 error 来自现有 assistant-ui/runtime。
- checkpoint persistence 继续由 LangGraph Agent Server 提供。

前端不得复制、编辑或持久化这些事实。

### 10.2 UI-only 状态

- `statusPanelOpen`：当前 renderer 会话内的整栏开关。
- `compact`：由 chat workspace 宽度派生。
- `progressSectionOpen` 和用户手动覆盖：当前 Thread 内的卡片折叠状态。

这些字段不得进入 LangGraph state、Thread `custom` metadata、runtime context、Tauri process state、Agent Server config 或 MCP config。

## 11. 焦点、键盘与可访问性

- 整栏是 `<aside aria-label="任务状态">` 或语义等价区域。
- 每张状态卡使用原生 button 作为折叠 trigger。
- trigger 暴露准确的 `aria-expanded`，视觉顺序与 Tab 顺序一致。
- 若整栏关闭时焦点位于栏内，将焦点移回 chat 主页面状态栏开关，避免焦点留在 inert subtree。
- 自动响应式关闭同样执行上述焦点修复。
- 整栏不是 modal，不使用遮罩、焦点陷阱、`aria-modal` 或 Escape-to-close 契约。
- 状态栏内容独立纵向滚动，标题栏和 Composer 不被其内容顶出视口。
- hover 不使用导致布局位移的缩放；focus 状态在深浅主题中均清晰可见。
- `prefers-reduced-motion` 下取消所有非必要动画，包括 spinner，并用静态活动图标和文字继续表达运行状态。

## 12. 错误与恢复

| 场景 | 行为 |
|---|---|
| `todos` 缺失或为空 | 显示空状态；运行中则显示“正在创建计划…” |
| Thread state 正在切换 | 显示骨架，不显示上一 Thread 内容 |
| 未知 Todo status | 中性样式降级展示该事项 |
| Stream / Agent Server 错误 | 继续由现有 Thread/runtime 错误界面负责 |
| 状态栏关闭 | 不取消 Run、不暂停订阅、不改变 checkpoint |
| ResizeObserver 不可用 | 保留手动开关；不伪造 compact 状态 |
| 自动关闭时焦点在栏内 | 焦点返回 chat 主页面状态栏开关 |

Progress 不建立第二套 toast、重试按钮或连接状态系统。用户恢复 Agent Server 后，现有 runtime 更新会自然重新投影 Todo。

## 13. 预期代码归属

```text
apps/desktop-host/src/
├── assistant/
│   ├── AssistantShell.tsx
│   └── runStatus/
│       ├── RunStatusPanel.tsx
│       ├── RunStatusSection.tsx
│       └── DeepAgentProgressSection.tsx
├── shell/
│   └── WindowTitleBar.tsx
└── test/
    ├── RunStatusPanel.test.tsx
    ├── DeepAgentProgressSection.test.tsx
    ├── AssistantShell.test.tsx
    └── WindowTitleBar.test.tsx
```

实施时由 `DeepAgentProgressSection` 替代现有 `assistant/todoList/DeepAgentTodoList.tsx`，不得保留两套 Todo 展示路径。文件名可以在实施计划中按仓库风格微调，但职责和 seam 不得重新混合。

## 14. 测试与验证

### 14.1 `RunStatusPanel` 测试

- 默认关闭且不占宽度。
- 打开/关闭切换 `data-state`、宽度 class、`aria-hidden`、`inert` 和 pointer events。
- 关闭时 DOM 保留，内部模块不被卸载。
- width transition 使用与左栏相同的 220ms duration/easing。
- reduced motion 取消过渡。
- 内容过长时只产生纵向滚动。

### 14.2 `DeepAgentProgressSection` 测试

- 空闲空状态。
- Run 已开始但 Todo 尚未出现时的创建计划状态。
- `pending`、`in_progress`、`completed` 三种视觉与可访问文本。
- 只动画第一条 `in_progress`。
- 保持原始顺序并正确换行长内容。
- 首次收到 Todo 自动展开。
- 用户手动折叠后，stream 更新不重新展开。
- Thread 切换时不泄漏上一 Thread 的内容或折叠覆盖。
- 未知状态降级而不崩溃。

### 14.3 `AssistantShell` 与 `WindowTitleBar` 测试

- 开关只在 chat surface 可用。
- 开关位于 chat 主页面 Thread 区域右上角，而非 `WindowTitleBar`。
- accessible name、`aria-expanded` 和 toggle 行为正确。
- 手动开关推动 Thread 与右栏，不条件闪切。
- chat workspace 从 wide 跨入 compact 时自动关闭一次。
- compact 内用户可以重新打开。
- compact 回到 wide 时不会自动弹回。
- 左栏展开导致跨阈值时同样关闭右栏。
- 关闭时若焦点在右栏内，焦点返回开关。
- 进入 connectors 后隐藏，返回 chat 后恢复 renderer 会话开关。

### 14.4 视觉检查

至少覆盖：

- `1280x840`：左右栏展开、仅左栏、仅右栏、两栏关闭。
- chat workspace 阈值上下各一个宽度：验证自动折叠、无闪切和用户重开。
- `820x620`：最小窗口无横向滚动、Composer 和消息仍可用。
- 空 Todo、正在创建计划、长 Todo、多个进行中 Todo、全部完成。
- 浅色、深色和 reduced-motion。

### 14.5 验证命令

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- RunStatusPanel DeepAgentProgressSection AssistantShell WindowTitleBar
npm test
npm run build
```

本功能只修改 Desktop renderer。若实施未触及 Tauri、Agent Server 或 MCP provider，不要求为本功能重复运行其专项测试；完整主线 smoke 仍可作为发布前验证。

## 15. 验收标准

- [ ] 初始状态不占用右侧宽度。
- [ ] 点击 chat 主页面右上角开关后，右栏和主线程在 220ms 内同步移动，开关随 Thread 右边缘移动。
- [ ] 关闭时平滑回收宽度，不闪切、不覆盖聊天内容。
- [ ] 左右两栏使用同一缓动节奏，没有抖动或中间空白。
- [ ] chat workspace 从宽布局进入 `<920px` 时，右栏自动平滑关闭。
- [ ] 重新变宽不自动弹回；窄布局仍允许用户手动打开。
- [ ] Progress 是右栏第一张完整卡片，可独立展开和折叠。
- [ ] 空状态、创建计划状态和三种 Todo 状态正确展示。
- [ ] Todo 流式更新保持 Agent 原始顺序，不强制重开用户折叠的卡片。
- [ ] 切换 Thread 不显示上一任务的 Todo。
- [ ] 状态栏关闭不影响 Run、stream、checkpoint 或 Todo 更新。
- [ ] 深色和浅色主题只使用现有语义 token。
- [ ] 键盘、焦点恢复、accessible name 和 reduced-motion 行为有效。
- [ ] `820x620` 最小窗口无横向滚动或不可用输入区域。
- [ ] 前端没有新增 Todo store、工具参数重建或私有 Agent 状态机。

## 16. 文档更新

实施时同步更新：

- `docs/architecture/desktop-host-frontend-architecture.md`：状态栏模块和 `useLangChainState` 投影位置。
- `docs/architecture/windows-desktop-agent-core-loop.md`：Run State Display 的右栏行为与 UI-only 状态边界。
- `docs/current-architecture.md`：只在功能实际完成后记录为已完成能力。
- `apps/desktop-host/CONTEXT.md`：补充任务状态栏语言与 avoid 约束。
- `docs/DEVELOPMENT_TESTING.md`：记录实际执行的 Desktop 测试、build 和视觉检查。

文档必须继续区分本期已完成的 Progress 模块与未完成的 Working folders、Context、Sources、Usage 等后续模块。

## 17. 官方参考

- Claude Cowork 官方帮助：<https://support.claude.com/en/articles/13345190-get-started-with-claude-cowork>
- Claude Cowork 产品说明：<https://claude.com/product/cowork>
- Deep Agents Todo list：<https://docs.langchain.com/oss/python/deepagents/frontend/todo-list>
- assistant-ui LangChain React Runtime：<https://www.assistant-ui.com/docs/runtimes/langchain>
- Base UI Collapsible：<https://base-ui.com/react/components/collapsible>

## 18. 已关闭问题

本设计没有待用户决定的开放问题：

- 采用通用 `RunStatusPanel` 外壳，而不是继续扩张 Todo 专用侧栏。
- Progress 是一个完整状态模块，Todo 状态只存在其内容内部。
- 视觉和交互高保真参考 Claude Cowork，底层保持 OpenDesign 官方架构。
- 左右栏均以推动页面的宽度动画切换，不闪切。
- 窄布局自动整栏折叠，不使用 overlay。
- 初始关闭、renderer 会话内保留、应用重启不持久化。
- 本期只实现 Progress，不预实现其他状态模块。
