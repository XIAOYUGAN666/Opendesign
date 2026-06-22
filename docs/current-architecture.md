# OpenDesign 当前架构

Owner: OpenDesign Team  
Status: Active  
Last Updated: 2026-06-22  
Scope: Desktop Host、Agent Server、MCP、Native Tools、Frontend Headless Tools、Deep Agents Skills

本文档记录当前已经落地的主线架构事实。旧 RFEM 专用工具接口不再保留兼容；RFEM 现在只是 Tool Registry 下的一个第一方 MCP provider。

## 总体边界

```mermaid
flowchart LR
    UI["React / assistant-ui"] --> Tauri["Tauri commands"]
    UI --> Runtime["useLangGraphRuntime"]
    Runtime --> Agent["LangGraph Agent Server :2024"]
    Tauri --> Registry["Tool Registry current.json"]
    Tauri --> History["Tool History recent.json"]
    Tauri --> Supervisor["MCP process supervisor"]
    Supervisor --> RFEMMCP["dlubal-rfem-mcp_server"]
    Agent --> Registry
    Agent --> Native["Native tools"]
    Agent --> MCPClient["MCP session manager"]
    Agent --> FrontendTools["Frontend headless tools"]
    Agent --> Skills["app/agent/skills"]
    MCPClient --> RFEMMCP
```

- Desktop Host 是本地控制面，负责进程、路径、registry 写入和插件安装/启动。
- Agent Server 是工具加载、模型路由、MCP 会话、审批和 Deep Agents harness 的运行面。
- React 前端只通过 Tauri command 表达本地控制意图，通过 LangGraph runtime 连接 Agent Server。
- Tool Registry 是 OpenDesign 产品层的工具策略来源：是否启用、风险等级、审批策略、UI 位置、provider 类型和执行位置都从 registry snapshot 读取。
- MCP provider 固定由 OpenDesign 管理，当前不提供用户自定义 MCP server 入口。

## Tool Registry

Registry 路径：

```txt
%APPDATA%/OpenDesign/tool-registry/current.json
```

Registry 中保存：

- provider：`id`、`kind`、`status`、`endpoint`、`sessionMode`、`reloadPolicy`、`ui`、错误摘要等。
- tool：`name`、`displayName`、`domain`、`capability`、`origin`、`execution`、`risk`、`enabled`、`interrupt`、`requirements`、`ui` 等。

当前 provider 类型：

- `native`：Agent Server 本地工具，例如 `web_search`。
- `mcp`：通过 MCP provider 暴露的工具，例如 RFEM。
- `frontend`：由浏览器执行的 headless tool，例如读取当前选择。

当前 tool 执行位置：

- `server`：Agent Server 执行。
- `mcp`：MCP provider 执行。
- `client`：前端浏览器执行。

安全约束：

- API key、工具参数、RFEM 脚本、模型输出和工具结果不写入 registry。
- Desktop Host 是 registry 主要写入方；Agent Server 是读取方。
- Agent Server 在 graph 构造和工具调用前都会根据最新 registry 过滤工具，禁用工具不会继续执行。

## 当前内置工具

### Native provider

固定 provider：

```txt
opendesign-agent-native
```

当前工具：

```txt
web_search
```

`web_search` 默认禁用。前端 Composer 输入框右侧工具栏提供“搜索”按钮，可单独开关该工具。执行时由 Agent Server 读取 `TAVILY_API_KEY`，未配置时不会在启动阶段阻塞 Agent Server。

### MCP provider

当前第一方 MCP provider：

```txt
dlubal-rfem-mcp_server
```

实现位置：

```txt
packages/mcp-servers/dlubal-rfem
```

该 provider 从 manifest 注册 RFEM 工具。运行状态、endpoint、工具开关和审批策略写入 Tool Registry。RFEM provider 使用 stateful MCP session，由 Agent Server 的 session manager 维护生命周期。

### Frontend headless tools

前端 headless tools 是 Agent 请求、浏览器执行、再把结果 resume 给 Agent 的工具协议模板。当前白名单在前端维护，后端只暴露受控工具名。

当前模板工具：

```txt
frontend_get_selection
```

它用于后续读取用户当前选择、画布上下文等浏览器态信息。当前实现是协议骨架，实际业务工具应继续通过白名单扩展，不允许 Agent 任意调用浏览器能力。

## 环境与密钥

开发环境统一复用 Agent Server 环境文件：

```txt
apps/agent-server/.env
```

常用变量：

```dotenv
DEEPSEEK_API_KEY=
OPENAI_API_KEY=
TAVILY_API_KEY=
DLUBAL_RFEM_API_KEY=
DLUBAL_RFEM_API_KEY_NAME=default
DLUBAL_RFEM_API_URL=localhost
DLUBAL_RFEM_HISTORY_LIMIT=100
```

`TAVILY_API_KEY` 是搜索工具运行时依赖；`DLUBAL_RFEM_API_KEY` 是 RFEM MCP provider 启动前依赖。密钥不写入命令行、Tool Registry、工具历史、普通日志或 UI payload。

## Tauri 控制面

Tauri 负责：

- 启动本地 Agent Server。
- 从 manifest 安装第一方 MCP provider。
- 启动、停止和健康检查 MCP 子进程。
- 写入 Tool Registry snapshot。
- 读取工具历史。
- 持久化任意 provider/tool 的启用状态。

当前前端可调用命令包括：

```txt
start_agent_server
list_plugins
install_plugin
list_mcp_servers
start_mcp_server
stop_mcp_server
refresh_mcp_health
get_tool_registry
set_tool_enabled
list_recent_tool_calls
```

旧 `set_mcp_tool_enabled` 已删除。

## Agent Server

Agent Server 位于：

```txt
apps/agent-server
```

当前 graph factory：

```txt
app/agent/agent.py:make_agent
```

它负责：

- 读取 Tool Registry snapshot。
- 加载 enabled native tools。
- 通过 MCP session manager 加载 enabled/running MCP provider 的工具。
- 加载 frontend headless tools 模板。
- 将 registry interrupt policy 转换为 Deep Agents `interrupt_on`。
- 装配模型路由、动态工具过滤、工具观测 middleware 和 Deep Agents harness。
- 加载 `app/agent/skills` 下的 OpenDesign 封闭 skills。

它不负责启动 MCP server、停止本地进程、写 registry 或管理桌面插件安装。

## Deep Agents Skills

OpenDesign 的 Deep Agents skills 只从包内目录读取：

```txt
apps/agent-server/app/agent/skills
```

Deep Agents virtual filesystem 挂载为：

```txt
/skills/
```

不会读取工作区或用户目录下的 `.agents/skills`。当前模板：

```txt
rfem_modeling/SKILL.md
```

后续新增封闭 skill 时，直接在 `app/agent/skills/<skill_name>/SKILL.md` 添加，并保证 frontmatter 包含 `name` 和 `description`。

## 前端工具入口

Composer 输入框右侧工具栏顺序：

```txt
+  搜索  MCP 工具
```

- “搜索”按钮控制 `opendesign-agent-native/web_search`。
- “MCP 工具”菜单按 provider 分组展示 MCP tools，并允许逐个启用/禁用。
- 插件详情页继续展示 provider 状态、启动/停止、endpoint、工具列表和最近调用历史。

## 工具历史

工具历史路径：

```txt
%APPDATA%/OpenDesign/tool-history/recent.json
```

默认保留最近 100 条，可由 `DLUBAL_RFEM_HISTORY_LIMIT` 覆盖。历史记录只保存：

- `id`
- `providerId`
- `toolName`
- `status`
- `startedAt`
- `durationMs`
- `risk`
- 脱敏错误摘要

历史中不保存工具参数、RFEM 脚本、返回结果或 API key。

## 长期扩展规则

新增工具时按 provider 类型和执行位置归类：

1. OpenDesign 自己实现且在 Agent Server 执行的能力放到 native tools。
2. 外部服务或本地软件协议放到 MCP provider。
3. 需要浏览器/画布上下文的能力放到 frontend headless tools。
4. 长期行为知识、工作流和领域约束放到 `app/agent/skills`，不要塞进工具注册表。

新增字段时必须同步：

- `packages/tool-contracts/schemas/tool-registry.schema.json`
- `apps/agent-server/app/tool_registry/schema.py`
- `apps/desktop-host/src/lib/toolRegistry.ts`
- `apps/desktop-host/src-tauri/src/domain/tool_manifest.rs`

## 验证入口

常用自动化验证：

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest -q

cd D:\AI\Opendesign\apps\desktop-host
npm test
npm run build

cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo test --lib
```
