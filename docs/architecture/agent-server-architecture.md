# Agent Server 架构说明

Owner: OpenDesign Team  
Status: Active  
Last Updated: 2026-06-22  
Scope: `apps/agent-server`

本文档描述 OpenDesign Agent Server 的工具架构、Registry 边界、MCP 会话、frontend headless tools 和内置 Deep Agents skills。Agent Server 是 LangGraph / Deep Agents runtime 层，不负责启动桌面进程，也不保存用户桌面软件运行状态。

## 架构定位

`apps/agent-server` 的 graph id 为 `agent`，由 `langgraph.json` 指向：

```txt
app/agent/agent.py:make_agent
```

它负责：

- 读取 Tool Registry snapshot；
- 将 native / MCP / frontend 工具转换为 LangChain tools；
- 将 Registry interrupt policy 转换为 Deep Agents `interrupt_on`；
- 使用 LangChain middleware 做工具动态过滤和执行前 guard；
- 使用官方 MCP adapter 连接 MCP provider；
- 加载 OpenDesign 封闭内置 Deep Agents skills；
- 装配模型、系统提示词、工具列表和 Deep Agents graph。

它不负责：

- 启动或停止 Tauri、MCP server、RFEM 或其它本地软件进程；
- 写入 Tool Registry；
- 读取用户本地 `.agents/skills`；
- 自研工具执行框架；
- 执行任意前端 JS 或任意 Tauri command。

## 当前模块结构

```txt
apps/agent-server/app/
  agent/
    agent.py                 # graph factory
    model_routing.py          # 动态模型路由 middleware
    permissions.py            # Registry interrupt -> Deep Agents interrupt_on
    skill_loader.py           # 包内 skills loader
    tool_filtering.py         # wrap_model_call / wrap_tool_call guard
    tool_loader.py            # native + MCP + frontend tools 装配门面
    tool_observability.py     # tool call logging middleware
    prompts/system.md
    skills/
      rfem_modeling/SKILL.md
  tools/
    catalog.py
    native/web_search.py
    frontend/registry.py
  mcp/
    client.py
    session_manager.py
  tool_registry/
    reader.py
    schema.py
```

## Tool Registry 边界

Tool Registry 是 OpenDesign 产品层工具策略快照。它记录：

- provider 状态；
- endpoint；
- 工具 enabled 状态；
- 风险等级；
- 审批策略；
- UI 展示元数据；
- MCP session mode。

它不记录：

- 工具 handler；
- MCP session 对象；
- API key / token；
- 任意执行命令；
- 前端函数实现；
- Deep Agents skills 内容。

执行边界：

```txt
Tool Registry
  -> Agent Server adapter
  -> LangChain tools / Deep Agents interrupt_on / middleware
  -> LangChain / Deep Agents 官方运行机制
```

## 工具分类

### Native tools

位置：

```txt
app/tools/native/
```

当前工具：

```txt
provider id: opendesign-agent-native
tool name:   web_search
execution:   server
```

`web_search` 使用 Tavily 实现，但 Tavily 是实现细节。Registry 中展示的工具名统一为 `web_search`。

规则：

- Agent 启动时注册轻量 `web_search` tool schema/handler；
- Registry 未启用 `web_search` 时，`wrap_model_call` 在模型调用前隐藏该工具；
- Tavily client 只在 `web_search` 实际执行时构造；
- `TAVILY_API_KEY` 不再是 Agent Server 启动必填；
- 只有调用 `web_search` 时才懒校验 `TAVILY_API_KEY`。

### MCP tools

位置：

```txt
app/mcp/
```

MCP provider 由 Desktop Host 启动和写入 Registry。Agent Server 只读取 running provider 并加载 LangChain MCP tools。

默认：

- RFEM MCP provider 使用 `sessionMode: "stateful"`；
- 其他 MCP provider 使用 `sessionMode: "stateless"`。

### Frontend headless tools

位置：

```txt
app/tools/frontend/
```

这类工具由 Agent Server 注册 schema，实际执行交给前端。当前模板工具：

```txt
frontend_get_selection
```

调用流程：

```txt
model calls frontend_get_selection
  -> backend tool interrupt(payload)
  -> frontend HeadlessToolRunner 执行白名单工具
  -> frontend resume graph
```

payload 形态：

```json
{
  "type": "tool",
  "tool_call": {
    "id": "call_123",
    "name": "frontend_get_selection",
    "args": {}
  }
}
```

## MCP session manager

`app/mcp/session_manager.py` 负责区分 stateless 和 stateful MCP provider。

stateless provider：

```txt
MultiServerMCPClient(...).get_tools()
```

stateful provider：

```txt
client.session(provider_id)
load_mcp_tools(session)
```

stateful session 生命周期由 `AsyncExitStack` 持有，避免工具加载后 session 被提前关闭。

关闭条件：

- provider 不再 active；
- endpoint 改变；
- graph rebuild；
- session manager close；
- session 调用失败。

Registry 不保存 session 对象。Desktop Host 不打开 MCP session。

## 动态工具过滤

`app/agent/tool_filtering.py` 使用 LangChain middleware：

- `wrap_model_call`：模型调用前读取 Registry，隐藏 disabled 或 provider 非 running 的工具；
- `wrap_tool_call`：工具执行前再次读取 Registry，如果工具已经被关闭则拒绝执行。

这保证前端工具开关在下一次模型调用生效，并且 pending tool call 在执行前仍受 Registry 约束。

结构性变化仍需要 graph rebuild：

- 新增/删除 provider；
- endpoint 改变；
- MCP tool schema 改变；
- `sessionMode` 改变；
- interrupt 策略改变；
- skills 改变。

## Deep Agents skills

OpenDesign 产品内置 skills 只从以下位置读取：

```txt
apps/agent-server/app/agent/skills/
```

当前模板：

```txt
app/agent/skills/rfem_modeling/SKILL.md
```

明确禁止读取：

```txt
.agents/skills
%USERPROFILE%/.codex/skills
%USERPROFILE%/.agents/skills
用户自定义 skills 路径
```

`skill_loader.py` 校验每个 skill 必须包含 `SKILL.md`，并且 frontmatter 必须包含 `name` 和 `description`。Agent 创建时通过：

```python
create_deep_agent(
    backend=...,
    skills=["/skills/"],
)
```

让 Deep Agents 使用 progressive disclosure 加载内置技能。

## Graph factory 流程

```txt
make_agent()
  -> load_settings()
  -> configure_observability()
  -> create_model_catalog()
  -> read_tool_registry()
  -> load_tool_inventory()
       -> load_native_tool_inventory()
       -> load_mcp_tools_for_providers()
       -> load_frontend_tool_inventory()
  -> build_interrupt_policy(registry.tools)
  -> create_model_router()
  -> create_tool_filtering()
  -> create_tool_observability()
  -> create_skills_backend()
  -> create_deep_agent(...)
```

## Desktop Host 协作

Desktop Host 负责写 Tool Registry：

- `opendesign-agent-native / web_search` 内置 provider/tool；
- MCP manifest 注册；
- provider status；
- endpoint；
- tool enabled。

工具启用命令是通用接口：

```txt
set_tool_enabled(provider_id, tool_name, enabled)
```

旧接口 `set_mcp_tool_enabled` 已删除。

## 测试入口

Agent Server：

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest -q
```

Desktop Host 前端：

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test
npm run build
```

Desktop Host Rust：

```powershell
cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo test --lib
```

## 扩展规则

新增工具必须明确：

1. provider id；
2. `kind`；
3. `execution`；
4. `domain`；
5. `capability`；
6. 默认 enabled；
7. risk；
8. interrupt；
9. UI placement；
10. reload 策略。

默认策略：

- 外部网络工具默认 disabled；
- 写入/执行/导出/破坏性工具默认需要审批；
- MCP provider 默认 stateless；
- RFEM MCP 默认 stateful；
- frontend tools 必须白名单实现，不允许任意代码执行。
