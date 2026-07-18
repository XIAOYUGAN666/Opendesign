# OpenDesign Desktop 三态主题与设置浮层设计

日期：2026-07-18
状态：设计已批准；尚未实施

## 1. 文档权威性与范围

本文定义 OpenDesign Desktop Host 的系统/浅色/深色三态主题、左下角固定设置入口和 Claude
桌面版风格设置浮层的目标行为、视觉层级、职责边界、测试与验收标准。

事实优先级如下：

1. `docs/PRODUCT_POSITIONING.md` 是产品方向事实源；
2. `docs/architecture/windows-desktop-agent-core-loop.md` 是当前架构事实源；
3. 用户提供的 Claude Desktop 设置截图和 Codex Desktop 浅色截图是本功能的视觉参考；
4. 当前 Desktop Host 代码、样式 token 和测试证明本地实际行为；
5. 本文描述已批准的目标设计，不是完成声明。

本文只覆盖：

- Desktop Host 全局主题选择、解析和本地持久化；
- Windows 系统主题变化的实时跟随；
- 主侧栏底部固定设置按钮；
- Claude Desktop 风格的居中双栏设置浮层；
- 当前唯一的“外观”设置页；
- 浅色与深色模式下工作区、对话区、侧栏、标题栏和浮层的视觉层级；
- 对应的 React 测试、构建验证、视觉验收和架构文档更新。

本文不改变 assistant-ui runtime、LangGraph thread、Tauri MCP 生命周期、Agent Server、模型配置、
消息协议或工具策略。

## 2. 摘要与核心决策

采用“Desktop Host 全局主题状态 + 语义颜色 token + 模态设置外壳”方案：

```text
localStorage theme mode ─┐
                        ├─> resolve system/light/dark ─> <html class="dark">
Windows matchMedia ─────┘                                  │
                                                           ├─> semantic CSS tokens
PrimarySidebar Settings button ─> SettingsDialog ──────────┘
```

核心决策：

1. 主题模式固定为 `system | light | dark`，默认值为 `system`；
2. 用户选择写入 Desktop Host 的 `localStorage`，不写入 Tauri 私有状态或 Agent Server config；
3. `system` 模式实时监听 `prefers-color-scheme`，`light` 和 `dark` 忽略后续系统主题变化；
4. 渲染前同步解析并应用主题，避免先亮后暗或先暗后亮的可见闪烁；
5. 浅色模式中，工作区和对话区保持纯白，主侧栏和顶部栏使用只带轻微冷色倾向的近白灰；
6. 深色模式中，所有界面区域转为 Codex 风格的中性深灰黑，主内容面略亮于侧栏和顶部栏；
7. 左侧栏底部只增加一个真实可用的“设置”按钮，不恢复“用户资料”等预留入口；
8. 设置使用居中模态浮层，不加入应用前进/后退导航历史，也不替换当前聊天或插件工作区；
9. 浮层左侧是固定设置导航，当前只有“外观”；右侧渲染对应内容并可独立滚动；
10. 使用现有 Base UI Dialog 与 Lucide 图标，不自建焦点陷阱、遮罩协议或图标资产；
11. 对话主内容面与侧栏/标题栏交界处使用 16px 左上圆角，其余三个主内容角保持直角；顶部与左侧分界线由主内容自身的圆角外边缘绘制，不得再以侧栏直线切过圆弧；
12. 第一版不新增其他设置、账号页、搜索、快捷键、云同步或 Tauri 原生主题命令。

## 3. 当前事实与问题定义

### 3.1 当前主题行为

`apps/desktop-host/src/index.css` 已定义一套浅色 CSS 变量，并通过
`@media (prefers-color-scheme: dark)` 自动覆盖为深色变量。当前行为只有“跟随系统”，没有：

- 用户可选择的浅色或深色覆盖；
- 主题模式状态；
- 本地持久化；
- `matchMedia` 变化监听；
- 渲染前主题初始化；
- 明确区分主内容与桌面 chrome 的语义颜色。

直接保留现有媒体查询会导致“深色系统 + 用户选择浅色”仍使用深色 token，因此实施时必须把深色
变量改为显式 `.dark` 选择器控制。

### 3.2 当前设置入口与浮层能力

- `apps/desktop-host/src/settings/SettingsView.tsx` 只是未接线的占位文本；
- 当前 `AppNavigation` 只有 `chat` 和 `plugins` surface；
- 主侧栏底部原有“用户资料/设置”预留按钮正在工作区改动中被移除；
- `apps/desktop-host/src/components/ui/dialog.tsx` 已提供 Base UI Dialog、Backdrop、Popup、Close、
  Title 和 Description，可复用其焦点管理、关闭语义和 portal；
- `AssistantShell` 是设置浮层合适的挂载边界，因为它能够覆盖聊天与插件工作区，同时不进入
  assistant-ui Thread 组件树。

本功能会在当前移除预留项的基础上只加入一个真实设置按钮，并更新对应测试；不会恢复无功能按钮。

### 3.3 用户可见目标

用户在任何主侧栏状态页都能从左下角打开设置。打开后，原工作区留在背景中并被柔和遮罩弱化；
用户在右侧“外观”页选择主题后，整个 Desktop Host 立即切换且下次启动保持选择。

## 4. 职责边界

### 4.1 Desktop Host React

负责：

- 读取、验证和保存主题偏好；
- 解析系统主题；
- 给 `<html>` 应用最终主题 class/data attribute；
- 渲染设置入口、设置浮层和外观控件；
- 通过 CSS 语义 token 控制全部 Desktop Host 颜色；
- 测试主题状态、系统事件和用户交互。

### 4.2 assistant-ui

继续负责线程、消息、composer、工具 UI 和运行状态。主题通过继承的 CSS token 影响其视觉，不向
assistant-ui runtime 写入主题状态，不使用消息或 thread metadata 持久化主题。

### 4.3 Tauri

不新增 command、event、process state 或配置文件。自绘标题栏属于 React DOM，会随主题 token
变化；第一版不调用 Tauri `setTheme` 或 `set_app_theme`。

### 4.4 Agent Server 与 MCP

不读取、不接收、不记录主题偏好。主题不会进入 `runConfig.custom`、LangGraph runtime context、
checkpoint、LangSmith trace、MCP config 或 tool schema。

## 5. 主题状态设计

### 5.1 状态模型

```ts
type ThemeMode = "system" | "light" | "dark";
type ResolvedTheme = "light" | "dark";
```

对外主题接口只暴露：

- `mode`：用户选择；
- `resolvedTheme`：实际应用的浅色或深色；
- `setMode(mode)`：更新选择并持久化。

存储 key 固定为 `opendesign.theme`。只有严格等于 `system`、`light` 或 `dark` 的字符串有效；缺失、
非法值、读取异常或浏览器存储不可用时都回退 `system`。

### 5.2 解析与系统监听

解析规则：

| 用户模式 | 系统为浅色 | 系统为深色 |
| --- | --- | --- |
| `system` | `light` | `dark` |
| `light` | `light` | `light` |
| `dark` | `dark` | `dark` |

主题 Provider 监听 `window.matchMedia("(prefers-color-scheme: dark)")` 的 `change` 事件。该事件始终
可以更新内部系统快照，但只有 `mode === "system"` 时会改变 `resolvedTheme`。卸载时移除 listener。

不支持 `matchMedia` 的测试或降级环境按浅色系统处理；这不会改变已保存的显式 `dark` 选择。

### 5.3 DOM 应用与首次渲染

最终主题应用到 `document.documentElement`：

- 深色：添加 `dark` class，并设置 `data-theme="dark"`；
- 浅色：移除 `dark` class，并设置 `data-theme="light"`。

在 React `createRoot(...).render(...)` 之前执行同一套纯函数初始化，读取存储并同步设置 DOM。Provider
复用相同的验证和解析函数，避免启动逻辑与运行时逻辑发生分叉。

设置切换必须在同一交互周期立即更新 DOM；不等待 Tauri、网络、Agent Server 或页面刷新。

### 5.4 持久化异常

`localStorage.getItem` 或 `setItem` 抛错时：

- 界面仍按当前内存状态切换；
- 不展示阻塞式错误、toast 或对话框；
- 下次启动可能回退 `system`；
- 不把错误写入 Agent 消息或 runtime state。

## 6. 语义颜色与主题层级

### 6.1 颜色角色

现有 `background`、`foreground`、`card`、`popover`、`muted`、`accent`、`border` 等 token 继续保留。
新增桌面 chrome 语义角色：

- `chrome`：主侧栏与顶部标题栏；
- `chrome-foreground`：chrome 主文本；
- `chrome-muted`：chrome 次要文本和轻交互背景。

不得在具体组件中散落固定十六进制背景色。组件只消费语义 token；具体 OKLCH 值集中在
`index.css` 的浅色根变量和 `.dark` 覆盖中。

### 6.2 浅色模式

视觉关系固定为：

```text
主工作区 / 对话区 / 设置右侧内容  = 纯白，最高亮度
设置浮层左侧导航                  = 轻微冷色倾向的近白灰
主侧栏 / 顶部标题栏               = 比主内容略深的近白冷灰
边框                               = 低对比冷灰细线
```

目标颜色以参考截图的 Codex 浅色层级为准：

- `background/card/popover`：接近 `#FFFFFF`；
- `chrome`：`oklch(0.982 0.005 248)`，接近白色且只保留克制的冷色倾向；
- `chrome-muted`：`oklch(0.945 0.006 248)`，用于维持选中态和次级层级；
- `foreground`：接近 `#20242A`；
- `muted-foreground`：不得浅于满足普通正文 4.5:1 对比度的冷灰；
- `border`：接近 `#DDE3EB`。

最终实现允许为 WCAG 对比度和 WebView 实际显示做小幅 OKLCH 调整，但不得改变“主内容纯白、chrome
近白且略深”的关系。

主内容外壳在标题栏下方、主侧栏右侧保留 `16px` 左上圆角。圆弧外露区域继续使用 `chrome`，
主内容仍使用 `background`；顶部和左侧边界由该主内容外壳的圆角 `border` 连续绘制，侧栏不得保留会切过圆弧的直线分隔；右上、左下和右下角不得随之圆角化。

### 6.3 深色模式

视觉关系固定为：

```text
主工作区 / 对话区 / 设置右侧内容  = 中性深灰黑，略亮
设置浮层左侧导航                  = 更深一层
主侧栏 / 顶部标题栏               = 最深 chrome 层
边框                               = 低透明浅灰细线
```

目标范围：

- `background/card`：约 `#1E2025` 至 `#23262B`；
- `chrome`：约 `#17191D` 至 `#1B1D22`；
- `popover`：与主内容等亮或略亮；
- `foreground`：接近 `#F3F4F6`；
- `muted-foreground`：接近 `#A8AFBA`；
- `border`：白色约 10%–14% alpha。

不使用纯黑大面积背景、霓虹强调色、金色 CTA 或 OLED 发光效果。现有主色和交互密度保持
OpenDesign/Codex 的克制风格。

### 6.4 状态与运动

- hover 只改变背景或前景色，不缩放控件、不造成布局位移；
- 颜色过渡为 150–200ms；
- 主题整体切换不做大面积淡入淡出，避免文字闪烁；
- `prefers-reduced-motion: reduce` 时关闭浮层缩放和非必要过渡；
- 所有焦点环在浅色和深色下均清晰可见。

## 7. 设置入口与浮层设计

### 7.1 左下角设置入口

主侧栏保持纵向 flex 布局。设置按钮位于滚动历史记录之外的独立 footer，始终贴在侧栏底部：

```text
┌ 主侧栏 ────────────────┐
│ New chat               │
│ 插件                    │
│ 历史记录（可滚动）      │
│                        │
├────────────────────────┤
│ ⚙ 设置                 │
└────────────────────────┘
```

按钮规则：

- 使用 Lucide `SettingsIcon` 和文字“设置”；
- 高度、左右 padding、圆角、字体和现有 `New chat`/“插件”按钮一致；
- 具有 hover、active、visible focus 状态；
- accessible name 为“设置”；
- 打开浮层时可使用 `aria-expanded="true"`；
- 主侧栏被折叠时按钮随侧栏隐藏，用户通过现有顶部“展开侧栏”按钮恢复入口；第一版不增加第二个
  全局设置入口或快捷键。

### 7.2 浮层外壳

设置浮层复用现有 Base UI Dialog，目标桌面尺寸为：

- 宽度：`min(960px, calc(100vw - 48px))`；
- 高度：`min(700px, calc(100vh - 48px))`；
- 最小可用宽度下改为 `calc(100vw - 24px)`；
- 圆角：16px；
- 1px 语义边框与柔和阴影；
- 居中显示，z-index 高于标题栏、主侧栏、插件侧栏和 todo panel。

Backdrop 使用中性黑色半透明遮罩和轻微 backdrop blur。浅色和深色模式均需让背景工作区可辨认，
但不能与设置内容争夺视觉焦点。

浮层打开/关闭规则：

- 设置按钮打开；
- 右上角关闭按钮关闭；
- `Escape` 关闭；
- 点击 backdrop 关闭；
- 关闭后焦点回到触发设置按钮；
- Base UI Dialog 负责焦点限制和 portal，不编写自定义 document keydown/focus trap；
- 浮层开关不改变 `AppNavigation` location、back/forward history、thread 或 plugin selection。

### 7.3 双栏布局

```text
┌──────────────────────────────────────────────────────┐
│ 左侧设置导航 220px │ 右侧内容（flex-1，可滚动）  × │
│                    │                                  │
│ 设置               │ 外观                             │
│ ┌──────────────┐   │                                  │
│ │ ◉ 外观       │   │ 主题                             │
│ └──────────────┘   │ [跟随系统] [浅色] [深色]         │
│                    │                                  │
└──────────────────────────────────────────────────────┘
```

- 左栏宽度固定 220px，使用 `chrome`/近白冷灰背景和右边框；
- 左栏标题为“设置”，当前只有“外观”导航项；
- “外观”项使用 Palette 或 Sun/Moon 体系内的单一 Lucide 图标；
- 选中项同时通过背景、图标和 `aria-current="page"` 表达，不只依赖颜色；
- 右栏使用 `background`，顶部标题“外观”，内容区最大阅读宽度 680px；
- 右栏内容独立滚动，左栏和关闭按钮保持固定；
- 第一版不显示无功能的搜索框、账号、隐私、插件或开发者导航项。

窄窗口低于 640px 时，浮层改为单列：设置导航成为顶部横向区域，右侧内容位于下方；仍不新增页面
路由或抽屉。

### 7.4 外观设置控件

外观页只包含一个“主题”设置行。三个选择以语义 radio group/segmented control 表达：

| 选项 | 图标 | 行为 |
| --- | --- | --- |
| 跟随系统 | Monitor | 使用当前 Windows 主题并监听后续变化 |
| 浅色 | Sun | 强制浅色，不受系统变化影响 |
| 深色 | Moon | 强制深色，不受系统变化影响 |

控件要求：

- group 有可访问名称“主题”；
- 每项有可见中文标签，不使用只有图标的不可辨认按钮；
- 当前项使用 `aria-checked` 或原生 radio 的 checked 语义；
- 当前项同时显示边框/背景和 check 状态，不只依赖颜色；
- 鼠标点击、Tab、方向键和 Space/Enter 可完成选择；
- 选择即时生效且无需保存按钮；
- 切换主题不关闭浮层，方便用户直接比较；
- 控件顺序固定为“跟随系统、浅色、深色”。

## 8. 组件与数据流

计划组件边界：

```text
main.tsx
  └─ initializeTheme()
App
  └─ ThemeProvider
      └─ AssistantShell
          ├─ PrimarySidebar(onOpenSettings)
          ├─ current chat/plugin workspace
          └─ SettingsDialog(open, onOpenChange)
              ├─ SettingsSidebar
              └─ AppearanceSettings
                  └─ useTheme()
```

建议文件职责：

- `src/theme/theme.ts`：类型、存储验证、系统解析、DOM 应用等纯函数；
- `src/theme/ThemeProvider.tsx`：React context、系统 listener、持久化和 `useTheme`；
- `src/settings/SettingsDialog.tsx`：Dialog 外壳、双栏结构、开关行为；
- `src/settings/SettingsView.tsx`：外观页内容；现有占位实现替换为真实设置页；
- `src/shell/PrimarySidebar.tsx`：只渲染入口并调用 `onOpenSettings`；不拥有主题状态；
- `src/assistant/AssistantShell.tsx`：拥有浮层 open state，协调 trigger 与 dialog；
- `src/index.css`：语义 token、浅/深色变量、chrome 层级和响应式样式。

若实施时现有 Base UI Dialog 的受控 open API 能直接让 Trigger 与 Content 组合，则允许由
`SettingsDialog` 内部拥有 open state；但以下合同不变：浮层状态不进入 `AppNavigation`，主题状态不
进入 `AssistantShell`，`PrimarySidebar` 不持有设置内容。

## 9. 测试设计

实现采用 TDD，先写失败测试，再修改生产代码。

### 9.1 主题纯函数与 Provider 测试

至少覆盖：

1. 无存储值默认 `system`；
2. 合法的三种存储值可恢复；
3. 非法值回退 `system`；
4. `system` 按 `matchMedia.matches` 解析浅/深色；
5. 显式 `light`/`dark` 覆盖系统状态；
6. 设置模式后更新 localStorage 和 `<html>` class/data attribute；
7. 系统 change 事件只在 `system` 模式改变最终主题；
8. Provider 卸载时移除 matchMedia listener；
9. localStorage 读写抛错时界面仍可切换；
10. 缺少 `matchMedia` 时 `system` 稳定回退浅色；
11. 首次渲染初始化与 Provider 使用同一解析合同。

### 9.2 设置浮层与侧栏测试

至少覆盖：

1. 主侧栏底部存在唯一“设置”按钮，不存在“用户资料”占位；
2. 点击设置打开 role=`dialog` 的“设置”浮层；
3. 当前只有“外观”导航项并具有选中语义；
4. 右侧显示“主题”radio group 和三个有名称的选项；
5. 当前主题项具有 checked 语义；
6. 选择三种模式分别调用主题接口并保持浮层打开；
7. 关闭按钮与 Escape 可以关闭，关闭后焦点回到设置触发器；
8. 浮层打开/关闭不改变当前 chat/plugin surface 和导航历史；
9. 折叠主侧栏时设置入口随侧栏隐藏，重新展开后恢复；
10. 浮层不存在账号、隐私、搜索等无功能控件。

测试优先使用 role、accessible name、`aria-current`、checked、focus 和 DOM 状态，不做脆弱的完整
Tailwind class 快照。

### 9.3 视觉与构建验证

实现后至少执行：

```powershell
cd apps\desktop-host
npm test
npm run build
```

视觉验收使用与参考图相近的桌面尺寸，并分别检查：

1. 浅色聊天页：主内容纯白，侧栏/标题栏为近白冷灰；
2. 浅色设置浮层：双栏结构、遮罩、间距、圆角、边框和关闭按钮；
3. 深色聊天页：全部区域转深色，主内容略亮于 chrome；
4. 深色设置浮层：文本、边框、选中状态和遮罩对比度；
5. 系统模式：切换 Windows 浅/深色后界面跟随；
6. 显式浅色/深色：Windows 主题变化不覆盖用户选择；
7. 640px 以下窄窗口：单列设置布局无横向溢出；
8. 键盘：打开、切换、关闭、焦点返回完整可用；
9. reduced motion：没有缩放或大面积颜色动画；
10. 现有聊天、插件、线程列表、todo panel、composer 和窗口控制没有布局回归。

视觉 QA 必须把用户参考图和实现截图并排比较；单张实现截图不能作为一致性结论。若当前环境无法
运行 Tauri 或获取可比截图，需记录阻塞条件，不得把 DOM 测试描述为视觉验收。

## 10. 文档更新

实现完成后同步更新：

- `docs/architecture/windows-desktop-agent-core-loop.md`：记录 Desktop Host 三态主题与设置浮层是纯
  展示层能力，主题不进入 runtime context；
- `docs/DEVELOPMENT_TESTING.md`：记录实际执行的主题/设置测试、build 和视觉验收方式或阻塞条件。

只有实际完成并验证的行为可以写为“已完成”。未执行的 Windows 系统主题联动或 Tauri 视觉检查
必须明确标为未验证。

## 11. 明确禁止与非目标

禁止：

- 把主题写入 LangGraph thread/custom metadata、runtime context、checkpoint 或模型消息；
- 在 Tauri 中复制 React 主题状态或新增自定义主题 command；
- 为设置浮层增加第三种应用导航 surface；
- 自建 focus trap、keydown 关闭协议或 portal；
- 通过大面积组件级硬编码颜色绕过语义 token；
- 保留 `@media (prefers-color-scheme: dark)` 对显式浅色选择的无条件覆盖；
- 恢复“用户资料”等无功能占位按钮；
- 添加 Claude/Codex 商标、logo 或非现有图标库资产；
- 为了“像 Claude”复制其账号、隐私、计费、插件等未请求设置。

非目标：

- 账号、隐私、插件、模型、语言、字体、动效强度等其他设置；
- 设置搜索；
- 云同步和多设备偏好；
- 系统托盘、Windows 注册表或本地配置文件持久化；
- 全局快捷键或菜单栏设置入口；
- 允许不同 thread 或 workspace 使用不同主题；
- 改造 assistant-ui 消息组件、composer 或 runtime。

## 12. 验收标准

1. 用户可从展开的主侧栏左下角唯一“设置”按钮打开居中设置浮层。
2. 设置浮层采用左侧固定导航、右侧内容的 Claude Desktop 风格双栏布局，当前只有“外观”。
3. 外观页提供“跟随系统、浅色、深色”三个有可见标签和 checked 语义的选项。
4. 主题选择即时生效并写入 `opendesign.theme`，重启后恢复。
5. `system` 实时响应 Windows 主题变化；显式浅色/深色不被系统变化覆盖。
6. 浅色模式主工作区和对话区保持白色，主侧栏和顶部栏为略深且只带轻微冷色倾向的近白灰。
7. 深色模式整个界面转为 Codex 风格深灰黑，主内容、chrome 和浮层保持清晰层级。
8. 设置浮层支持关闭按钮、Escape、backdrop 关闭、焦点限制和关闭后焦点返回。
9. 打开或关闭设置不改变聊天/插件位置、导航历史、thread、模型或运行状态。
10. 主侧栏折叠时设置入口随其隐藏，重新展开后恢复；不存在第二个设置入口。
11. 不存在“用户资料”、设置搜索或其他无功能占位控件。
12. 主题状态只存在 Desktop Host，不进入 Tauri、Agent Server、assistant-ui runtime 或 MCP。
13. 浅色、深色和窄窗口均无横向溢出，文字与控件满足可访问对比度和键盘操作要求。
14. `npm test` 和 `npm run build` 通过；视觉验收已执行，或明确记录无法执行的外部阻塞。
15. 对话主内容面左上角为 16px 圆弧，圆弧后露出 chrome，顶部/左侧分界线沿主内容外边缘连续绘制，右上与底部两角仍为直角。
