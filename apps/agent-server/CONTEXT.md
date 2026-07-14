# Agent Server

Agent Server 是 OpenDesign 的 LangGraph 应用边界。它只导出 `agent` graph，并通过官方框架参数组装 Deep Agents / LangChain 主线。

## Language

**Agent Server**:
本地 LangGraph 应用边界，负责 Agent construction、model calls、runtime context、tool policy、checkpoint participation 和 streamed run behavior。
_Avoid_: Desktop process manager、MCP lifecycle controller

**LangGraph `agent`**:
Agent Server 当前唯一导出的 graph，也是 Desktop Host 使用的 runtime entry point。
_Avoid_: Legacy graph、title graph、route classifier

**Deep Agents Mainline**:
通过 `create_deep_agent(...)` 和官方 LangChain / Deep Agents 扩展点组装的主 Agent。
_Avoid_: Custom agent runtime、workflow router、domain selector

**Agent Parameter Adapter**:
`apps/agent-server/app/agent/params/` 这一层，把项目 settings 适配为官方 `create_deep_agent(...)` 参数。
_Avoid_: 配置框架、connector framework、业务 workflow layer

**Runtime Context**:
通过 LangGraph runtime configuration 传入的 per-run context，包括 model choice、reasoning effort、日期时间、environment、locale、identity fields、enabled server hints 和 feature flags。
_Avoid_: Frontend local state dump、model memory

**Native LangChain Tool**:
由 Agent Server 拥有，并通过官方 `tools=` 参数传入的工具。
_Avoid_: MCP tool、browser tool、Deep Agents skill

**Runtime MCP Tool**:
在 model/tool-call runtime 通过官方 MCP adapter 路径从 MCP server 发现的工具。
_Avoid_: Startup-registered RFEM tool、static manifest tool

**Deep Agents Skill**:
暴露到 Deep Agents `/skills/` 的 filesystem instruction resource。它指导行为，但不是 callable model tool。
_Avoid_: Tool、connector、workflow

**HITL Policy**:
后端策略，用 static interrupt configuration 和 MCP annotations 判断 tool call 是否可继续、必须 review 或必须拒绝。
_Avoid_: Frontend approval logic、UI-only permission check

**Structured Artifact Output**:
面向下游消费者的显式 structured response channel。当前只有在存在具体产品或 eval 消费者后才应启用。
_Avoid_: 已完成 artifact pipeline、默认 Agent 输出

## Boundary Rules

- Agent Server 不安装、启动、停止、健康检查或监督本地 MCP server 进程。
- Agent Server 不读取 Desktop Host 私有 lifecycle state，例如 command、cwd、env、process id、port allocation metadata 或 local process supervisor state。
- Runtime MCP tools 通过 `.mcp.json` 和 MCP adapter 路径在运行时发现和执行，不作为启动期 `tools=` 预注册。
- `apps/agent-server/app/agent/params/` 必须保持为薄的官方参数适配层，不得演变成自定义框架或产品 workflow router。
- Knowledge/RAG、自动长期记忆、用户自管理任意 MCP servers、remote MCP endpoints 和 structured artifacts 等预留能力，除非当前代码和架构文档证明已完成，否则不得描述为已完成。

## RFEM MCP boundary regression

- Agent Server 继续只消费 `.mcp.json` 的 loopback `type` + `url`，拒绝 headers、auth、command、env 与 provider visibility/token state。
- RFEM destructive behavior仍由发现到的 MCP annotations 转为官方 HITL approve/reject；MCP error 作为正常 error `ToolMessage` 透传，不增加 RFEM 专用 parser。

## Implemented Knowledge Research

- `knowledge-graph-researcher` 已作为同步 Dictionary-based 子代理注册。它以固定 `deepseek-v4-flash`、`text-embedding-3-small` 和三个只读知识图谱 tools 直接读取内部 Neo4j；结果作为主 Agent 的补充知识。Agent Server 通过既有 LangGraph stream 暴露标准子代理/工具运行数据，但不得序列化凭据、API key、环境变量或数据库连接对象。
