# Desktop Host 文档

最后文档复核：2026-11-04（核对设计系统三层、source/config/test 入口和实际右侧栏路径；完整产品验收状态分别记录）

`apps/desktop` 是 OpenDesign 的 Windows Desktop Host。Next.js App Router Frontend 静态导出到 `out/`，由 Tauri v2 加载；Tauri 拥有窗口权限、开发态 Agent/API lifecycle 和插件 Host lifecycle。

## 从哪里开始理解前端

前端把用户的意图变成页面和控件，再把操作提交给实际负责的运行单元。例如“新建项目”先由界面收集名称和目录选择意图，由 API 创建 Workspace；界面显示返回结果。工程软件操作由 Agent 与 Provider 执行，界面负责呈现过程、收集审批和显示证据。

| 组成       | 在 OpenDesign 中做什么                                    | 阅读入口                                                        |
| ---------- | --------------------------------------------------------- | --------------------------------------------------------------- |
| 页面与布局 | Next.js 决定进入哪个页面、哪些区域共同显示                | [当前架构](architecture.md#app-router-组合)                     |
| 组件       | React 将按钮、项目树、对话等组合成可复用界面              | [Frontend 工程规范](frontend-engineering.md)                    |
| 视觉规则   | Tailwind 与 shadcn 统一颜色、字号、间距和控件状态         | [Design System](design-system.md)                               |
| 聊天呈现   | assistant-ui 管理当前会话、草稿和消息展示                 | [Runtime 与错误](frontend-engineering.md#runtime生命周期与错误) |
| 本机能力   | typed adapter 经 Tauri 使用窗口、原生选择器和 Host        | [所有权](architecture.md#所有权)                                |
| 验收       | 自动测试检查行为，截图检查视觉，真实 WebView 检查原生边界 | [测试](../../../docs/development/testing.md#前端视觉与交互验收) |

建议先读本页，再读 Design System 的[界面状态](design-system.md#界面状态与反馈)与[设计工作流](design-system.md#设计到实现的工作流)，最后按[前端改进路线](../../../docs/roadmap.md#desktop-前端设计与工程改进)理解实施顺序。工程规范供实现时查阅，不需要先记住所有框架 API。

## 当前入口

- [Desktop README](../README.md)：启动、结构和常用命令。
- [当前架构](architecture.md)：Root Layout、nested layout、Parallel Route、assistant-ui 与 runtime owner。
- [Frontend 工程规范](frontend-engineering.md)：目录、依赖方向、Client Component 和验证门禁。
- [Design System](design-system.md)：Tailwind、shadcn、assistant-ui、主题与组件来源。
- [设计系统 Foundations](design-system-foundations.md)：ADS 基础准则、同源全量 token 参考与独立基础代码；组件层和页面采用的接通状态分别记录。
- [设计系统 Components](design-system-components.md)：ADS 组件准则、共享 shadcn 基础组件的样式、状态、公共目录和验证范围。
- [Tauri 工程规范](tauri-engineering.md)：Rust command、权限、process 和 IPC 边界。
- [仓库当前架构](../../../docs/architecture/overview.md)：跨 Desktop、Agent Server、Provider 的所有权。

## 代码入口

```text
src/app/layout.tsx                         # 唯一 Root Layout
src/app/(chat)/layout.tsx                  # children + @sidepanel named slot
src/app/(chat)/page.tsx                    # `/` 对话页面
src/app/(chat)/@sidepanel/page.tsx          # 按需只读子会话页面
src/app/(chat)/@sidepanel/default.tsx       # 未命中右侧栏时的回退
src/app/knowledge/layout.tsx               # 知识库布局
src/app/knowledge/page.tsx                 # `/knowledge` 知识库
src/app/plugins/{layout,page}.tsx         # `/plugins` 插件目录
src/app/plugins/skills/page.tsx           # `/plugins/skills` 技能目录
src/components/app-title-bar.tsx           # 全局标题栏 UI
src/components/app-sidebar.tsx             # shadcn 主侧边栏与 Thread List
src/features/chat/MyAssistant.tsx             # 唯一 assistant-ui runtime/provider + Thread
src/lib/backend/lifecycle/api-server-provider.tsx     # Workspace/Knowledge 共用 API lifecycle
src/features/plugins/components/plugins/plugin-runtime-provider.tsx # 插件 Host 状态投影
src/features/chat/components/                       # chat/sidepanel route 组件
src/features/knowledge/components/                  # 知识库产品组合
src/features/plugins/components/                    # 插件与技能产品组合
src/lib/backend/lifecycle/use-agent-server-lifecycle.ts     # lifecycle presentation hook
src/lib/desktop/window.ts                    # Tauri 窗口能力适配层
src/lib/backend/                             # 连接状态与传输
src/features/                                # 功能客户端、契约、界面和就近测试
src-tauri/src/lib.rs                         # Tauri command composition root
```

## 运行与验证

```powershell
cd apps\desktop
pnpm install --frozen-lockfile
pnpm run tauri dev
pnpm run typecheck
pnpm test
pnpm run lint
pnpm run format:check
pnpm run build
pnpm run test:e2e
```

Tauri development 会启动 Next dev；Desktop application setup 启动并在进程生命周期内持有开发态 API/Agent Server，React 只观察状态并提交显式 retry。production `next build` 生成 `out/`，Tauri `frontendDist` 指向 `../out`。deterministic E2E 不等同于真实 model、Tauri WebView、credential、RFEM 或 installer smoke。

## 当前限制

- 当前页面为 `/`、`/knowledge`、`/plugins`、`/plugins/skills`；Settings 和独立工程产物视图仍缺失。
- Thread List、项目编辑、工具活动和 Approval Card 已有产品接线；附件、插件和技能的逐项成熟度及原生限制见[当前状态](../../../docs/status.md)。本页不把已有测试文件视为本轮测试通过。
- 官方 Composer 引用菜单的读屏关联、大规模列表和原生输入兼容限制仍需按[工程规范](frontend-engineering.md#composer-引用组合与兼容边界)验收。
- production packaging 与生产持久化不能由静态构建、浏览器 fixture 或受控重启替代。
- static export 不支持依赖 Next Node server 的服务器能力。
