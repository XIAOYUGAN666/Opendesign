# OpenDesign Agent 工具架构重构设计

日期：2026-06-22  
状态：待用户审查确认  
范围：`apps/agent-server`、`apps/desktop-host`、`docs/architecture`  

## 1. 背景与目标

当前 OpenDesign 的工具架构还处在开发期形态，主要问题是：

- Agent Server 内置搜索工具 Tavily 被硬编码在 `apps/agent-server/app/agent/tool_loader.py` 中，绕过 Tool Registry；
- Tool Registry schema 只覆盖了早期 MCP/RFEM 场景，无法表达 native tool、frontend headless tool、session 模式、UI 展示位置、热加载策略等长期增长需要；
- Desktop Host 的 registry writer 和前端 Provider 仍强绑定 RFEM/MCP，存在 `RFEM_PROVIDER_ID`、`set_mcp_tool_enabled`、单 provider 假设；
- 前端输入框只暴露 MCP 工具入口，不能单独控制搜索工具；
- MCP 工具使用 `MultiServerMCPClient.get_tools()` 的 stateless 默认模式，无法稳定支持需要跨调用保留上下文的桌面软件 MCP；
- Deep Agents skills 尚未接入，且不能读取开发环境的 `.agents/skills`；
- 架构文档过于简单，无法指导后续工具数量长期增长。

本次重构目标是一次性删除旧 MCP/RFEM 兼容接口，以开发期最优结构为目标，建立长期可增长的工具架构：

1. Tool Registry 作为 OpenDesign 产品层的工具策略快照：启用、风险、审批、展示、provider 状态从 Registry 读取。
2. 工具执行、MCP 通信、HITL 审批、动态工具过滤尽量使用 LangChain / Deep Agents 官方机制，不自研 Agent 执行框架。
3. Native web search、MCP tools、frontend headless tools、Deep Agents skills 分别落在清晰边界内。
4. 前端可以单独控制搜索工具和每个 MCP 工具的启用状态。
5. RFEM MCP 默认使用 stateful session；其他 MCP 默认 stateless。
6. OpenDesign 产品内置 skills 只从 Agent Server 包内 `app/agent/skills` 读取，不读取 `.agents/skills`。

官方依据：

- LangChain MCP stateful sessions：`MultiServerMCPClient` 默认 stateless；需要跨工具调用保留上下文时使用 `client.session("server_name")` 和 `load_mcp_tools(session)`。  
  https://docs.langchain.com/oss/python/langchain/mcp#stateful-sessions
- LangChain frontend headless tools：后端定义 schema-only tool，通过 interrupt 把执行交给前端，前端执行后 resume graph。  
  https://docs.langchain.com/oss/python/langchain/frontend/headless-tools
- Deep Agents skills：每个 skill 是包含 `SKILL.md` 的目录；启动时读取 frontmatter，相关任务时按需读取完整内容。  
  https://docs.langchain.com/oss/python/deepagents/skills

## 2. 非目标

本次不做以下事情：

- 不保留旧 MCP/RFEM 专用接口兼容层；
- 不实现用户自定义 skills 目录；
- 不把 Deep Agents skills 暴露到前端工具开关 UI；
- 不把 Registry 做成自研工具执行框架；
- 不做任意 JS eval 或任意 Tauri command 形式的 frontend tool；
- 不支持运行时发现全新工具 schema 后无重建立即可用；结构性变化仍需要 graph rebuild；
- 不实现完整插件市场，只保留未来可扩展字段。

## 3. 总体架构

```txt
Desktop Host / Frontend
  ├─ 写入 Tool Registry：provider 状态、工具启用、UI 元数据
  ├─ 展示工具 UI：搜索按钮、MCP 工具菜单、provider 分组
  └─ 执行 frontend headless tools：浏览器/桌面端动作

Tool Registry JSON
  ├─ providers：mcp / native / frontend
  ├─ tools：enabled、risk、interrupt、domain、capability、execution、ui
  └─ revision / updatedAt

Agent Server
  ├─ app/tools：OpenDesign native tools 与 frontend headless tool schema
  ├─ app/mcp：MCP client 与 session manager
  ├─ app/agent/skills：OpenDesign 产品内置 Deep Agents skills
  ├─ tool_loader：Registry -> LangChain tools
  ├─ middleware：动态工具过滤与执行前 guard
  └─ create_deep_agent：官方 tools / interrupt_on / skills / backend

LangChain / Deep Agents
  ├─ LangChain tools：native + MCP + headless schema
  ├─ MCP adapters：MultiServerMCPClient
  ├─ HITL：interrupt_on / interrupt / resume
  ├─ dynamic tools：wrap_model_call / wrap_tool_call
  └─ skills：progressive disclosure
```

核心边界：

- Registry 决定产品策略：是否启用、风险等级、审批策略、展示位置、provider 状态。
- LangChain / Deep Agents 决定运行机制：工具 schema、工具调用、MCP 通信、interrupt/resume、middleware 过滤。
- Desktop Host 负责本地 provider 生命周期与 Registry 写入，不执行 Agent Server 工具。
- 前端只执行明确注册的 frontend headless tools，不执行 arbitrary code。
- Skills 是内置产品知识和任务流程，不是工具，不进入 Registry。

## 4. 代码结构

推荐目标结构：

```txt
apps/agent-server/app/
  agent/
    agent.py
    tool_loader.py
    tool_filtering.py
    skill_loader.py
    skills/
      rfem_modeling/
        SKILL.md
        references/
        templates/
      design_review/
        SKILL.md
  tools/
    __init__.py
    catalog.py
    native/
      __init__.py
      web_search.py
    frontend/
      __init__.py
      registry.py
      get_selection.py
  mcp/
    client.py
    session_manager.py
  tool_registry/
    schema.py
    reader.py

apps/desktop-host/src/
  tools/
    ToolRegistryProvider.tsx
    ComposerToolBar.tsx
    SearchToolButton.tsx
    ToolMenu.tsx
    HeadlessToolRunner.tsx
  mcp/
    McpStatusBadge.tsx
    McpToolList.tsx
  lib/
    toolRegistry.ts
    commands.ts

apps/desktop-host/src-tauri/src/
  domain/
    tool_manifest.rs
  commands/
    tool_registry.rs
  services/
    tool_registry_store.rs
```

需要删除或替换的旧结构：

- 前端不再从 `src/mcp/ToolRegistryProvider.tsx` 暴露 RFEM 专用上下文；
- 删除 `RFEM_PROVIDER_ID` 作为 UI/Registry 核心假设；
- 删除 `setMcpToolEnabled` / `set_mcp_tool_enabled`；
- MCP provider 启停命令可以保留为 provider 生命周期命令，但工具启用必须走通用 `setToolEnabled(providerId, toolName, enabled)`。

## 5. Tool Registry schema 扩展

Registry 是 OpenDesign 产品层工具策略来源，但必须保持“薄”。它记录策略和状态，不保存工具 handler、session 对象、API key、token、任意命令或执行代码。

### Provider 字段

现有字段继续保留：`id`、`kind`、`displayName`、`description`、`status`、`endpoint`、`version`、`lastError`。

新增可选字段：

```ts
type ProviderSessionMode = "stateless" | "stateful";
type ProviderReloadPolicy = "graph_rebuild" | "dynamic_filter";

type ProviderUi = {
  icon?: string;
  order?: number;
  group?: string;
};
```

语义：

- `sessionMode`：仅对 MCP provider 有效。默认 `stateless`；RFEM provider 默认 `stateful`。
- `reloadPolicy`：provider 级结构变化的 reload 策略。默认 `graph_rebuild`。
- `ui`：只用于前端展示，不影响执行。

### Tool 字段

现有字段继续保留：`provider`、`name`、`displayName`、`description`、`kind`、`enabled`、`risk`、`interrupt`。

新增可选字段：

```ts
type ToolDomain =
  | "web"
  | "rfem"
  | "knowledge"
  | "workspace"
  | "frontend"
  | "system";

type ToolCapability =
  | "search"
  | "read"
  | "create"
  | "update"
  | "delete"
  | "execute"
  | "export";

type ToolOrigin = "framework" | "builtin" | "plugin" | "manifest";
type ToolExecution = "server" | "mcp" | "client";

type ToolRequirements = {
  env?: string[];
};

type ToolUi = {
  icon?: string;
  order?: number;
  placement?: "composer" | "tool_menu" | "mcp_menu" | "hidden";
  group?: string;
};
```

语义：

- `domain`：工具面向的业务域。
- `capability`：工具能力类型。
- `origin`：工具来源。`builtin` 表示 OpenDesign 内置；`manifest` 表示来自 MCP manifest；`framework` 表示 Deep Agents/LangChain 框架工具，仅用于文档或只读展示，默认不进入 Registry。
- `execution`：实际执行端。`server` 为 Agent Server，`mcp` 为 MCP server，`client` 为前端。
- `requirements.env`：工具启用时需要的环境变量。只记录变量名，不记录值。
- `ui.placement`：前端展示位置。

### Native web_search 示例

```json
{
  "id": "opendesign-agent-native",
  "kind": "native",
  "displayName": "OpenDesign 内置工具",
  "description": "OpenDesign Agent Server 内置服务端工具",
  "status": "running",
  "reloadPolicy": "dynamic_filter",
  "ui": { "group": "builtin", "order": 10 }
}
```

```json
{
  "provider": "opendesign-agent-native",
  "name": "web_search",
  "displayName": "网页搜索",
  "description": "使用 Tavily 进行外部网页搜索",
  "kind": "native",
  "enabled": false,
  "risk": "external_effect",
  "domain": "web",
  "capability": "search",
  "origin": "builtin",
  "execution": "server",
  "requirements": { "env": ["TAVILY_API_KEY"] },
  "ui": {
    "icon": "search",
    "order": 20,
    "placement": "composer",
    "group": "builtin"
  }
}
```

`web_search.enabled` 默认建议为 `false`。用户在输入框搜索按钮或工具设置中显式开启后，下次模型调用可见。

## 6. Desktop Host registry writer

Desktop Host registry writer 是桌面端负责写入 Tool Registry JSON 的模块。它不是工具执行器；它只把本地 provider 状态、manifest、用户开关写入 Registry，让 Agent Server 和 UI 读取同一份产品快照。

目标改造：

1. 同步 Rust / TypeScript / Python 三端 schema。
2. `ToolRegistryStore` 支持 native、mcp、frontend 三类 provider/tool。
3. 新增 `ensure_builtin_tools()`，写入 `opendesign-agent-native` 和 `web_search`。
4. `register_manifest()` 保持 MCP manifest 注册职责，但写入新 metadata：
   - `origin: "manifest"`
   - `execution: "mcp"`
   - `domain` / `capability` 可从 manifest 推断或默认；
   - RFEM provider 的 `sessionMode` 默认写为 `stateful`。
5. `set_tool_enabled(provider_id, tool_name, enabled)` 改为通用函数，支持 native/mcp/frontend。
6. 每次写入都更新 `revision` 和 `updatedAt`。
7. preserve 用户开关：同一 `provider + tool.name` 重写时保留原 `enabled`。
8. 删除 `LEGACY_RFEM_PROVIDER_ID` 迁移逻辑、`set_mcp_tool_enabled`、前端 `setMcpToolEnabled`。

开发期不保留旧接口兼容，避免污染新结构。

## 7. Agent Server 工具装配

`tool_loader.py` 只做工具装配门面：

```txt
Registry snapshot
  -> native tool catalog
  -> MCP session manager / MCP tools
  -> frontend headless tool schema
  -> enabled filtering
  -> create_deep_agent(tools=[...])
```

Native 工具放在 `app/tools/native`。首个 native 工具是 `web_search`：

- 工具名统一为 `web_search`，不暴露 `tavily_search`；
- Tavily 是实现细节；
- Agent 启动时注册轻量 `web_search` tool schema/handler，确保可被动态过滤重新暴露；
- `TAVILY_API_KEY` 从启动必填改为调用时懒校验；
- Registry 未启用 `web_search` 时，`wrap_model_call` 隐藏该工具；Tavily client 只在工具实际执行时构造。

MCP 工具放在 `app/mcp`：

- MCP client 只负责从 MCP provider 载入 LangChain tools；
- 不把 Tavily、frontend 或 RAG 逻辑塞入 `app/mcp`；
- provider failure 继续写回 Registry 状态。

Frontend headless tools 放在 `app/tools/frontend`：

- Agent Server 注册 schema-only tools；
- 调用时通过 interrupt 把执行请求交给前端；
- 前端执行后 resume graph。

## 8. 动态工具热加载

采用官方 middleware 思路，不自研 runtime tool framework。

动态工具分两层：

- Tool Inventory：Agent graph 创建时注册所有结构上已知的工具 schema/handler。
- Tool Policy：Registry 的 `enabled`、provider `status`、审批策略和 UI 状态在每次调用路径动态读取。

对于 `web_search`、OpenDesign 内置 native tools、frontend headless tools 这类 schema 已知的工具，必须使用 LangChain 官方 “filtering pre-registered tools” 模式：启动时预注册，运行时过滤。对于运行时新发现的 MCP schema 或 provider 结构变化，必须 rebuild graph；只有在真正采用 “runtime tool registration” 时，才同时用 `wrap_model_call` 添加工具并用 `wrap_tool_call` 指派执行 handler。

规则：

| 变化 | 策略 |
|---|---|
| 单个 tool enabled 开/关 | `wrap_model_call` 动态过滤，下次模型调用生效 |
| 搜索按钮开/关 | `wrap_model_call` 动态过滤，下次模型调用生效 |
| 执行前工具被关闭 | `wrap_tool_call` guard 拒绝执行，返回清晰错误 |
| provider status 从 running 变 stopped/error | `wrap_model_call` 隐藏该 provider 工具，`wrap_tool_call` 拒绝执行 |
| provider endpoint 改变 | graph rebuild |
| 新增/删除 provider | graph rebuild |
| MCP tool schema/description 改变 | graph rebuild |
| `sessionMode` 改变 | graph rebuild |
| `interrupt` 策略改变 | graph rebuild |
| skills 变化 | graph rebuild |

不做文件 watcher。Agent Server 在模型调用和工具调用路径读取最新 Registry snapshot 或轻量 cache；当前 run 不被中断。pending approval resume 前必须重新检查工具状态。

## 9. Frontend 工具 UI

输入框工具区域改为：

```txt
[+] [搜索] [MCP 工具]
```

行为：

- `+` 保留现有附件/扩展入口；
- `搜索` 控制 `opendesign-agent-native / web_search.enabled`，不直接执行搜索；
- `MCP 工具` 打开 provider 分组菜单，可单独控制每个 MCP 工具；
- 搜索开关和 MCP 工具开关都调用同一个通用命令：

```ts
setToolEnabled(providerId: string, toolName: string, enabled: boolean)
```

前端 Provider 改造：

- `src/mcp/ToolRegistryProvider.tsx` 移到 `src/tools/ToolRegistryProvider.tsx`；
- 删除 `RFEM_PROVIDER_ID` 的核心依赖；
- context 暴露：
  - `registry`
  - `providers`
  - `tools`
  - `toolsByProvider(providerId)`
  - `setToolEnabled(providerId, toolName, enabled)`
  - `refreshRegistry()`
  - provider lifecycle 方法。

UI 分组依据：

- provider.kind
- tool.execution
- tool.ui.placement
- tool.capability
- tool.ui.order

## 10. Frontend headless tools 协议

Headless tools 是“模型可调用、前端实际执行”的工具。它解决浏览器/桌面端能力无法直接在 Agent Server 执行的问题，例如读取当前选区、复制到剪贴板、显示桌面提示。

新增 provider：

```json
{
  "id": "opendesign-frontend",
  "kind": "frontend",
  "displayName": "OpenDesign 前端工具",
  "status": "running"
}
```

工具示例：

```json
{
  "provider": "opendesign-frontend",
  "name": "frontend_get_selection",
  "displayName": "读取当前选择",
  "kind": "frontend",
  "enabled": true,
  "risk": "read",
  "domain": "frontend",
  "capability": "read",
  "origin": "builtin",
  "execution": "client",
  "ui": { "placement": "hidden" }
}
```

协议 payload：

```json
{
  "type": "tool",
  "tool_call": {
    "id": "call_xxx",
    "name": "frontend_get_selection",
    "args": {}
  }
}
```

Agent Server：

- 注册 schema-only LangChain tool；
- 工具执行时 `interrupt(payload)`；
- resume 后读取前端返回结果。

Frontend：

- `HeadlessToolRunner` 监听 graph interrupt；
- 校验 `payload.type === "tool"`；
- 查找本地白名单实现；
- 执行后 resume graph；
- 找不到实现或执行失败时返回结构化错误。

第一阶段只接入模板和一个安全只读工具 `frontend_get_selection`。不做 `web_search` headless；搜索继续是 server native tool。

## 11. MCP stateful session

当前 `app/mcp/client.py` 使用 `MultiServerMCPClient(...).get_tools()`，属于 stateless 默认行为。对 RFEM 这类桌面软件 MCP，stateless 容易丢失当前模型、选区、初始化状态或授权上下文。

改造方案：

- 新增 `app/mcp/session_manager.py`；
- `provider.sessionMode == "stateful"` 时使用官方：

```python
async with client.session(provider_id) as session:
    tools = await load_mcp_tools(session)
```

- session manager 使用 `AsyncExitStack` 保持 stateful session 生命周期与 graph/tool inventory 一致；
- stateless provider 继续使用 `client.get_tools()`；
- RFEM provider 默认 `sessionMode: "stateful"`；
- 其他 MCP provider 默认 `stateless`。

关闭 session 的条件：

- provider stopped/error；
- endpoint 改变；
- sessionMode 改变；
- graph rebuild；
- Agent Server shutdown；
- MCP tool call 报 session closed。

Registry 不保存 session 对象。Desktop Host 不打开 MCP session，只负责启动 provider、健康检查和写入 endpoint/status。

## 12. Deep Agents skills

OpenDesign 的 Deep Agents skills 是封闭内置产品能力，只针对 OpenDesign Agent 使用。

唯一读取位置：

```txt
apps/agent-server/app/agent/skills/
```

明确禁止读取：

```txt
D:\AI\Opendesign\.agents\skills
%USERPROFILE%\.codex\skills
%USERPROFILE%\.agents\skills
任意用户自定义 skills 路径
```

目录示例：

```txt
apps/agent-server/app/agent/skills/
  rfem_modeling/
    SKILL.md
    references/
    templates/
  design_review/
    SKILL.md
```

运行时方式：

- `skill_loader.py` 从 Python package resources 读取 `app.agent.skills`；
- 校验每个 skill 目录包含 `SKILL.md`；
- 校验 frontmatter 包含 `name` 和 `description`；
- 将内置 skills 映射到 Deep Agents backend 的 `/skills/`；
- `create_deep_agent(..., skills=["/skills/"])`；
- `/skills/` 对 Agent 只读。

第一阶段只提供模板 skill，不做技能 UI，不做用户安装，不做动态热加载。

Skills 与 Registry 的边界：

- `web_search` 是否启用：Registry；
- `rfem_create_member` 是否审批：Registry；
- “RFEM 建模前先读取模型状态”：Skill；
- “设计审查报告格式”：Skill。

## 13. 审批策略

Registry 保存审批配置输入：

```json
{
  "interrupt": {
    "required": true,
    "allowedDecisions": ["approve", "reject"]
  }
}
```

Agent Server 将其转换为 Deep Agents 官方 `interrupt_on`。不实现自研审批执行器。

执行前 guard 必须检查：

- tool 是否仍 enabled；
- provider 是否仍 running；
- tool 风险是否要求审批；
- pending approval resume 时工具是否已被禁用。

如果用户在审批期间关闭工具，resume 时拒绝执行并返回明确原因。

## 14. 长期维护规则

新增工具必须回答以下问题：

1. provider 是谁？
2. `kind` 是 `native`、`mcp` 还是 `frontend`？
3. `execution` 是 `server`、`mcp` 还是 `client`？
4. `domain` 和 `capability` 是什么？
5. 默认是否 enabled？
6. 风险等级是什么？
7. 是否需要审批？
8. UI 放在哪里？
9. 是否需要 stateful session？
10. 变更是 dynamic filter 还是 graph rebuild？

推荐默认：

- 只读工具默认可启用，但可被 UI 关闭；
- 写入/执行/导出/破坏性工具默认需要审批；
- 外部网络工具默认 `enabled: false`；
- client 端工具默认 hidden，除非需要用户显式控制；
- MCP provider 默认 stateless，RFEM 默认 stateful。

## 15. 测试要求

必须覆盖：

- Registry schema 新字段在 Python/Rust/TypeScript 三端可读写；
- `web_search` 未启用时仍注册轻量 tool schema，但模型调用前被动态过滤隐藏；
- `web_search` 执行时才构造 Tavily；
- `web_search` 调用时缺少 `TAVILY_API_KEY` 时抛出清晰错误；
- `TAVILY_API_KEY` 不再是 Agent Server 启动必填；
- Desktop Host writer 会写入 native `web_search`；
- 通用 `setToolEnabled` 支持 native/mcp/frontend；
- 旧 `set_mcp_tool_enabled` / `setMcpToolEnabled` 已删除；
- 前端搜索按钮切换的是 Registry 中的 `web_search.enabled`；
- MCP 工具菜单按 provider 分组；
- dynamic filter 根据 Registry 隐藏 disabled tools；
- tool guard 在执行前拒绝已禁用工具；
- RFEM provider 使用 stateful session；
- stateless MCP provider 保持当前行为；
- frontend headless tool interrupt payload 和 resume 流程可测试；
- Agent Server 只从 `app/agent/skills` 加载 skills，不读取 `.agents/skills`。

## 16. 用户审查点

请重点审查以下最终决策：

1. Tool Registry schema 按本文扩展。
2. Desktop Host writer 一次性删除旧 MCP/RFEM 兼容接口。
3. 前端工具 UI 使用 `[+] [搜索] [MCP 工具]`。
4. `web_search` 是 native server tool，不是 headless tool。
5. 动态工具开关使用 `wrap_model_call` / `wrap_tool_call`，结构性变化 graph rebuild。
6. RFEM MCP 默认 stateful，其他 MCP 默认 stateless。
7. Deep Agents skills 唯一内置位置为 `apps/agent-server/app/agent/skills/`。

你确认文档后，才进入代码实现。
