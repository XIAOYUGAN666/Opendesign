# 桌面端字体偏好设计

负责人：OpenDesign Team
状态：设计已确认；待书面审阅
日期：2026-07-18
范围：`apps/desktop-host` 的外观设置与渲染器排版

## 1. 目标

在 Desktop Host 的“外观”页面增加两个可持久化的字体选择器：

- UI 字体：跟随系统、Noto Sans SC、微软雅黑 UI、等线。
- 代码字体：跟随系统、Cascadia Mono、Consolas、JetBrains Mono。

选择须立即作用于整个渲染器，并在应用重启后保留。Noto Sans SC 和 JetBrains Mono 随应用打包，因此任意安装环境中的对应选项均保持一致。

## 2. 产品与架构边界

字体偏好属于 Desktop Host 的本地展示状态，不得进入 LangGraph runtime context、消息、checkpoint、MCP 配置、Tauri 生命周期状态或 Agent Server 状态。

实现限定在 `apps/desktop-host`：

- React 负责渲染选择器和持有进程内偏好 Context。
- 浏览器 `localStorage` 在本机持久化两个偏好。
- 文档属性与 CSS 变量将排版规则应用到渲染器。
- Vite 解析随包字体资源，并将其包含在 Tauri 应用中。

不新增 Tauri Command 或后端改动。

## 3. 已确认交互

外观页面保留现有主题卡片，在其下增加“字体”分组，并呈现与参考图一致的两条紧凑设置行：

1. 左侧为“UI 字体”，右侧为下拉框。
2. 左侧为“代码字体”，右侧为下拉框。

下拉框采用样式化的原生 HTML `select`，并满足：

- 有可见标签和原生键盘操作；
- 收起时显示当前选择；
- 选择后立即应用，不关闭设置页；
- 使用与既有卡片风格一致的紧凑圆角控件；
- 在既有设置页响应式宽度中保持可用。

选项及持久化值固定如下：

| 偏好 | 界面标签 | 持久化值 |
|---|---|---|
| UI | 跟随系统 | `system` |
| UI | Noto Sans SC | `noto-sans-sc` |
| UI | 微软雅黑 UI | `microsoft-yahei-ui` |
| UI | 等线 | `dengxian` |
| 代码 | 跟随系统 | `system` |
| 代码 | Cascadia Mono | `cascadia-mono` |
| 代码 | Consolas | `consolas` |
| 代码 | JetBrains Mono | `jetbrains-mono` |

## 4. 状态与持久化设计

新增独立的字体偏好模块，不扩展 `ThemeProvider`，也不由 `SettingsView` 直接读写全局状态。这样可保持主题与字体职责独立，并让首屏初始化和单元测试可复用。

模块提供：

- 字符串联合类型 `UiFontPreference` 和 `CodeFontPreference`；
- 仅接受已批准持久化值的解析函数；
- `opendesign.uiFont` 与 `opendesign.codeFont` 的读写辅助函数；
- 文档 DOM 应用辅助函数；
- React 渲染前调用的 `initializeFonts()`；
- 面向 React 使用方的 `FontProvider` 与 `useFonts()`。

`FontProvider` 用 React state 保存两项已选值。Setter 更新 state、应用对应文档属性，并尝试持久化；存储失败不阻止当前会话内的选择生效。

`initializeFonts()` 与 `initializeTheme()` 一起在 React 渲染前执行。它读取两项已存偏好，并向 `document.documentElement` 应用：

- `data-ui-font="<已存值>"`
- `data-code-font="<已存值>"`

缺失、未知或无法读取的值均解析为 `system`。

## 5. 排版应用

全局 CSS 定义两个语义变量：

- `--font-ui`
- `--font-code`

文档属性选择对应字体栈：

| 值 | CSS 字体栈 |
|---|---|
| UI `system` | `ui-sans-serif, system-ui, sans-serif`，并保留现有 emoji 回退 |
| UI `noto-sans-sc` | `"Noto Sans SC Variable", "Microsoft YaHei UI", sans-serif` |
| UI `microsoft-yahei-ui` | `"Microsoft YaHei UI", "Microsoft YaHei", sans-serif` |
| UI `dengxian` | `DengXian, "Microsoft YaHei UI", sans-serif` |
| 代码 `system` | `ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace` |
| 代码 `cascadia-mono` | `"Cascadia Mono", Consolas, monospace` |
| 代码 `consolas` | `Consolas, "Cascadia Mono", monospace` |
| 代码 `jetbrains-mono` | `"JetBrains Mono Variable", "Cascadia Mono", Consolas, monospace` |

`--font-ui` 应用于普通渲染器文字。`--font-code` 同时成为 Tailwind 的 `font-mono` 字体族，并覆盖语义元素 `code`、`kbd`、`samp`、`pre`。因此，现有显式 `font-mono` 的组件无需逐一修改即可跟随代码字体选择。

当机器未安装 Cascadia Mono、Consolas、微软雅黑 UI 或等线时，CSS 字体栈会回退至安全的系统字体；持久化选择本身不改变。随包的 Noto Sans SC 和 JetBrains Mono 不依赖系统安装。

## 6. 字体资源

使用 Fontsource 的可变字体包：

- `@fontsource-variable/noto-sans-sc`
- `@fontsource-variable/jetbrains-mono`

两者均使用 SIL Open Font License 1.1。其 CSS 与 WOFF2 资源由 Vite 在本地打包；桌面应用不得从 CDN 在运行时获取字体。

仅增加已确认的两个随包字体族。Cascadia Mono、Consolas、微软雅黑 UI 和等线仍是带显式回退链的系统字体选项。

## 7. 错误与边界行为

- 无效持久化值解析为 `system`。
- `localStorage` 读取抛错时，受影响偏好初始化为 `system`。
- `localStorage` 写入抛错时，当前会话选择仍生效，但重启后不承诺保留。
- 缺失系统字体时按声明的 CSS 栈回退。
- 字体变更不修改主题模式，也不响应主题媒体查询变化。
- 主题变更不重置任一字体偏好。
- 代码字体变更不影响普通 UI 文字，UI 字体变更不覆盖等宽内容。

## 8. 验证策略

测试覆盖：

1. 四个 UI 值和四个代码字体值的精确解析。
2. 无效值与存储异常的安全回退。
3. 两个固定 `localStorage` 键的读写。
4. 对文档根节点应用两个 `data-*` 属性。
5. React 渲染前从已存偏好完成初始化。
6. Provider 的恢复、即时更新与持久化。
7. 外观页下拉框标签、精确选项数量、当前值和用户选择。
8. UI、语义代码元素与 Tailwind `font-mono` 的 CSS 接线。
9. Desktop Host 单元测试与生产构建。

实现必须保留工作区中无关的脏改动；完成代码变更后运行 `graphify update .` 更新知识图谱。

## 9. 非目标

- 不提供任意字体名文本输入。
- 不枚举操作系统字体。
- 不提供字号、行高、字重、连字或字距设置。
- 不提供按任务、消息或连接器区分的字体偏好。
- 不修改 Tauri、Agent Server、LangGraph、MCP 或模型运行时。

## 10. 验收标准

- 外观页恰有一个 UI 字体下拉框和一个代码字体下拉框。
- 每个下拉框恰有四个已批准选项。
- 选择无需刷新即可可见生效，并在重新挂载或重启后保留。
- Noto Sans SC 与 JetBrains Mono 无需系统安装或网络访问即可渲染。
- 普通界面文字与等宽/代码文字可以独立变更。
- 无效持久化值和存储失败不破坏应用启动。
- 在 `apps/desktop-host` 中执行 `npm test` 与 `npm run build` 均通过。
