# Domain docs

本仓库使用 multi-context domain-doc 布局。工程技能在探索代码前，应先读取根目录 `CONTEXT-MAP.md`（如果存在），再按任务涉及的代码区域读取对应的 `CONTEXT.md`。

## 上下文路由

- 涉及 `apps/desktop-host`：读取 `apps/desktop-host/CONTEXT.md`。该上下文对应 Tauri + assistant-ui 桌面宿主，包括用户界面、线程/消息展示、模型选择、MCP 状态展示、本地 MCP 生命周期控制和本地进程状态。
- 涉及 `apps/agent-server`：读取 `apps/agent-server/CONTEXT.md`。该上下文对应 LangGraph Agent Server、Deep Agents / LangChain 官方组装、MCP adapter 工具、checkpoint、interrupt/resume 和模型调用边界。
- 涉及 `apps/mcp-providers`：读取 `apps/mcp-providers/CONTEXT.md`。该上下文对应第一方 MCP providers，每个 provider 应是独立 FastMCP 包，schema 来自类型标注、Pydantic 和 docstring。
- 涉及跨层架构边界：读取所有相关 context，并优先遵守根目录 `AGENTS.md` 指定的当前架构事实源。

## ADR 路径

- 系统级架构决策：`docs/adr/`
- context 级架构决策：`apps/<context>/docs/adr/`

如果上述文件或目录尚不存在，工程技能应静默继续，不应仅因为缺少这些文件而中断任务。`domain-modeling`、`grill-with-docs`、`improve-codebase-architecture` 等技能可以在确实沉淀出术语或决策时再补充这些文档。

## 当前事实源

在 `CONTEXT-MAP.md`、各 context `CONTEXT.md` 或 `docs/adr/` 尚未创建或尚不完整时，当前架构事实源仍以根目录 `AGENTS.md` 的项目说明为准，并优先读取其中列出的文档：

- `docs/architecture/windows-desktop-agent-core-loop.md`
- `docs/current-architecture.md`
- `docs/architecture/*.md`
- `docs/DEVELOPMENT_TESTING.md`
- `docs/development/python-environments.md`

`docs/adr/` 记录系统级架构决策。`docs/superpowers/specs`、`docs/superpowers/plans` 和历史 changelog 可作为背景，但不得优先于当前代码、当前架构文档和 ADR。

## 术语使用

当输出 issue 标题、重构建议、测试名称、诊断假设或架构说明时，应使用相关 `CONTEXT.md` 中定义的项目术语。若缺少必要术语，记录为 domain-modeling 候选事项，而不是自行发明一套长期词汇。

## ADR 冲突

如果输出内容与已有 ADR 或当前架构事实源冲突，应明确指出冲突点和原因，不要静默覆盖既有决策。
