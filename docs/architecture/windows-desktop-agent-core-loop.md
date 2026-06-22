# Windows 桌面智能体核心闭环

本文档描述当前第一版可运行闭环，以及后续添加新能力时应该遵守的目录边界。桌面智能体以 Tauri Desktop Host、LangGraph Agent Server、Deep Agents、LangChain tools / middleware、MCP server 和 assistant-ui 为核心。

## 设计依据

当前结构基于以下官方边界：

- LangGraph 本地 Agent Server 由 `langgraph dev` 启动，并在本地暴露线程、运行、流式等 API。
- LangGraph 应用通过 `langgraph.json` 声明依赖、graph id、graph factory 和环境变量。
- assistant-ui 的 LangGraph runtime 直接连接 LangGraph SDK，负责前端线程、流式消息、interrupt 和取消。
- MCP Streamable HTTP server 是独立进程，适合桌面端工具提供者；本地 MCP server 应绑定 `127.0.0.1`，并在后续加入鉴权和 Origin 校验。

参考资料：

- [LangGraph Run a local server](https://docs.langchain.com/oss/python/langgraph/local-server)
- [LangGraph Application structure](https://docs.langchain.com/oss/python/langgraph/application-structure)
- [LangGraph Agent Server](https://docs.langchain.com/langsmith/agent-server)
- [assistant-ui LangGraph UI Runtime](https://www.assistant-ui.com/docs/runtimes/langgraph/overview)
- [MCP Streamable HTTP transports](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports)
- [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk)

## 分层结论

```txt
apps/desktop-host
  Tauri + assistant-ui 桌面宿主
  负责 UI、用户按钮、进程启动、权限配置、Tool Registry 写入

apps/agent-server
  LangGraph Agent Server 应用
  负责 graph factory、Deep Agents harness、LangChain model/tools/middleware
  只读取 Tool Registry，不管理桌面进程

packages/mcp-servers/<provider>
  第一方 MCP server
  负责把某个桌面软件、系统能力或本地服务暴露为 MCP tools

packages/tool-contracts
  跨层契约
  负责 MCP manifest、Tool Registry snapshot、permission policy 的 schema
```

## 核心流程

```mermaid
sequenceDiagram
    participant User as "用户"
    participant UI as "assistant-ui / Tauri"
    participant Host as "Desktop Host Commands"
    participant Registry as "Tool Registry Snapshot"
    participant Agent as "LangGraph Agent Server"
    participant Deep as "Deep Agents"
    participant MCP as "RFEM HTTP MCP Server"

    User->>UI: 点击启动 Agent Server
    UI->>Host: start_agent_server()
    Host->>Agent: .venvs/agent-server/Scripts/langgraph.exe dev --host 127.0.0.1 --port 2024

    User->>UI: 点击启动 RFEM MCP server
    UI->>Host: start_mcp_server("dlubal-rfem-mcp_server")
    Host->>MCP: 启动本地 Streamable HTTP MCP server
    Host->>Registry: 写入 provider、endpoint、tools、permission policy

    User->>UI: 发送任务
    UI->>Agent: LangGraph stream run
    Agent->>Registry: run 开始时读取 current.json
    Agent->>Deep: create_deep_agent(model, tools, interrupt_on)
    Deep->>MCP: 调用已启用 MCP tools
    Deep-->>UI: read 工具直接返回，execute 工具触发 interrupt
    UI->>Agent: resume approve / reject
```

## 当前目录职责

### `apps/desktop-host`

桌面宿主是本地事实来源，负责所有和用户设备相关的状态：

- 启动、停止和后续健康检查 Agent Server。
- 启动、停止和后续健康检查第一方 MCP server。
- 写入 `%APPDATA%/OpenDesign/tool-registry/current.json`。
- 暴露 Tauri commands 给 React 前端。
- 使用 assistant-ui 渲染聊天、工具状态、审批卡片和设置页。

桌面宿主不应该实现 agent 推理逻辑，不应该直接调用模型，也不应该直接绕过 Tool Registry 把工具塞给 Agent Server。

### `apps/agent-server`

Agent Server 是 LangGraph 应用边界。当前 graph id 是 `agent`，由 `apps/agent-server/langgraph.json` 指向 `app/agent/agent.py:make_agent`。

它负责：

- 在 run 开始时读取 Tool Registry snapshot。
- 把 registry 中启用的 MCP provider 转换为 LangChain / MCP tools。
- 基于 registry 中的 interrupt policy 构造 Deep Agents 的 `interrupt_on`。
- 创建 Deep Agents 顶层 harness。
- 放置后续 LangChain 原生 tools、middleware、RAG retriever tool、memory 和 observability。

它不负责启动 MCP server，不负责管理用户桌面软件进程，也不保存桌面端安装状态。

### `packages/mcp-servers`

这里放第一方 MCP server。每个 server 是一个独立工具提供者，例如：

```txt
packages/mcp-servers/
      dlubal-rfem/
        server.py
        manifest.json
        dlubal_rfem_mcp_server/
```

规则：

- 控制外部桌面软件的能力优先做成 MCP server。
- MCP server 内部可以调用 COM、SDK、HTTP、本地进程或文件系统。
- MCP server 对 Agent 暴露的是稳定工具协议，不暴露具体软件 SDK 细节。
- 每个 MCP server 必须有 manifest，并由 Desktop Host 注册进 Tool Registry。

### `packages/tool-contracts`

这里是跨层契约，不属于业务实现：

- MCP server manifest schema。
- Tool Registry snapshot schema。
- Permission policy schema。
- 示例 registry snapshot。

后续 Tauri、Agent Server、MCP server、插件系统都应该依赖这些契约，而不是相互读取对方内部代码。

## Tool Registry 是能力入口

Tool Registry 是 Agent 可见工具的唯一入口。当前路径：

```txt
%APPDATA%/OpenDesign/tool-registry/current.json
```

registry snapshot 至少表达四类事实：

- provider：工具来自哪个 MCP/native/frontend provider。
- endpoint：Agent Server 应该连接哪个本地 MCP endpoint。
- tools：哪些工具当前启用。
- interrupt：哪些工具需要人工审批，以及允许哪些决策。

这意味着后续不要再做一个 `CapabilityCatalog.select()` 一类的二次筛选层。工具选择应该发生在两个位置：

- Desktop Host / 用户设置：决定哪些 provider 和 tools 被启用。
- Agent runtime：由模型在当前已启用工具中选择要调用的工具。

Agent Server 可以做安全校验和转换，但不应该拥有另一套独立的产品适配或工具分类事实来源。

## MCP 应该放在哪里

MCP 不是单一目录，而是一组职责：

```txt
MCP server 实现
  packages/mcp-servers/<provider>

MCP server 启停和本地配置
  apps/desktop-host/src-tauri

MCP endpoint / tool 可见性事实
  %APPDATA%/OpenDesign/tool-registry/current.json
  packages/tool-contracts/schemas

MCP client adapter
  apps/agent-server/app/mcp

MCP tools 加载
  apps/agent-server/app/agent/tool_loader.py
```

因此，像 RFEM 这种“由我们提供、用户本机启动、控制桌面软件”的 server，不应该放到泛化的 `integrations` 目录。它是一个第一方工具提供者，应该在 `packages/mcp-servers/dlubal-rfem`。

第三方云 API 集成如果只是服务端业务 API，可以叫 integration；但被 Agent 作为工具调用的能力，必须先进入 Tool Registry 或 MCP server 边界。

## HITL 审批边界

危险工具不靠目录名判断，而靠 registry policy 判断。

当前示例：

```json
{
  "name": "dlubal_rfem_run_calculation",
  "risk": "execute",
  "interrupt": {
    "required": true,
    "allowedDecisions": ["approve", "reject"],
    "description": "Run RFEM calculation on the active RFEM model."
  }
}
```

Agent Server 将该策略转换为 Deep Agents 的 interrupt policy。assistant-ui 负责渲染审批卡片，用户选择后通过 LangGraph resume 继续 run。

后续高风险能力，例如写文件、导出、运行计算、发送网络请求、修改模型、执行脚本，都应该先进入 registry policy，而不是在工具函数内部临时弹窗。

## 后续扩展怎么加

### 新增一个控制桌面软件的能力

例如新增 AutoCAD、Revit、Excel 或 RFEM 真实 SDK 接入：

1. 新建 `packages/mcp-servers/<software-id>`。
2. 在该 server 内封装具体 SDK / COM / API。
3. 提供 `manifest.json`，声明 tools、risk、transport。
4. 在 Desktop Host 加启动按钮、健康检查和 registry 写入。
5. Agent Server 无需知道软件 SDK，只读取 registry 并加载 MCP tools。

### 新增 RAG 知识库

RAG 不需要推翻当前体系。建议按能力形态选择位置：

- 如果是 Agent 自己的知识检索能力，放在 `apps/agent-server/app/tools/rag` 或后续独立 `packages/rag`，并作为 LangChain retriever tool 注册。
- 如果是独立知识服务，或者希望其他客户端也能复用，可以做成 `packages/mcp-servers/knowledge-base`。
- 向 Agent 暴露时仍进入 Tool Registry，工具风险通常是 `read`，但导入、删除、重建索引属于 `write` 或 `destructive`。

### 新增语音输入、截图、剪贴板

这些能力首先是桌面宿主能力：

- 语音录制、系统权限、设备选择放在 `apps/desktop-host`。
- 如果只是把语音转成用户消息，前端处理后发给 assistant-ui runtime。
- 如果需要 Agent 主动调用“录音、截图、读取剪贴板”，则把它注册为 native tool 或本地 MCP server，并进入 Tool Registry。

### 新增普通 LangChain middleware

模型选择、系统提示补充、审计、错误恢复、结构化输出、短期记忆等属于 Agent Server：

```txt
apps/agent-server/app/agent/
  middleware/
  prompts/
  model.py
  permissions.py
```

middleware 只处理 agent runtime 行为，不应该启动桌面进程或读写桌面安装状态。

## 当前 MVP 边界

当前闭环已经覆盖：

- Tauri Desktop Host 骨架。
- assistant-ui 聊天界面和 LangGraph runtime。
- 本地 LangGraph Agent Server。
- Deep Agents graph factory。
- Tool Registry snapshot 契约和读写。
- 第一方 `dlubal-rfem-mcp_server` HTTP MCP server。
- RFEM MCP server 由 Tauri 子进程管理。
- Manifest 驱动的 18 个 RFEM 工具注册。
- 单工具禁用和 Agent Server 二次过滤。
- Composer 下方固定 MCP 工具栏和详情 Sheet。
- 最近工具调用脱敏历史。
- 基于 registry 的危险工具 interrupt policy。
- 前端通过 assistant-ui LangGraph runtime 发送 Deep Agents decisions。
- smoke script 验证核心链路。

当前闭环尚未覆盖：

- Agent Server 生产级持久化。
- MCP server 鉴权、Origin 校验和完整健康检查。
- RAG、长期记忆、OCR、截图、语音输入。
- 完整安装包、自动更新和插件市场。

这些能力都可以在现有边界下继续添加。
