# MCP 扩展 Harness 设计

> Status note (2026-06-14): This file is a historical Superpowers plan/spec and is not the current implementation reference. Current runtime facts live in `docs/architecture/*`, `docs/reference/*`, and `docs/decisions/20260611-022-deep-agents-clean-core.md`.

日期：2026-06-09

## 摘要

OpenDesign 将替换当前 MCP 连接器相关前后端，实现一个模块化、可插拔的 MCP Extension Harness。MCP server 由开发人员在后端统一配置，不允许用户自定义 MCP URL；用户只在会话维度选择哪些已配置的连接器和工具可用于当前 thread。

MVP 采用端到端垂直切片：同时定义后端扩展契约、LangGraph 运行时工具选择、前端连接器控制、工具渲染、审批、审计和测试闭环。首批用 Mock MCP connector 作为稳定测试基准，用现有 RFEM/Dlubal 作为真实业务样板。

本设计参考 assistant-ui 的 MCP manager 和 tool renderer 思路，但不引入 assistant-ui 包。前端继续基于 `@langchain/react useStream`，后端继续基于 LangGraph。

## 目标

- 为 RFEM/Dlubal 以及未来 Revit、Rhino 等 connector 建立开发者维护的扩展系统。
- 用统一 manifest 和 adapter 契约支持本机进程型 connector 与远程 endpoint 型 connector。
- 将 tools、resources、prompts 纳入统一 connector capability catalog。
- 允许用户在每个 LangGraph thread 内启用 connector，并逐个启用或关闭 tool。
- MVP 中 resources/prompts 只做目录可见，不允许模型主动调用。
- MCP tool call 通过前端 renderer registry 渲染，未知工具走 descriptor-driven fallback。
- 高风险工具继续通过 LangGraph interrupt 做人工审批。
- 记录所有 MCP tool call 审计日志，并对参数和输出做脱敏摘要。
- 直接替换旧 `/api/mcp/connectors` API 形态，不维护新旧双轨。

## 非目标

- MVP 不支持用户添加自定义 MCP URL。
- MVP 不实现 OAuth，只在契约中预留 `oauth_reserved`。
- MVP 不让模型主动读取 MCP resources 或 prompts。
- MVP 不做聊天页右侧常驻 MCP 面板，先用轻量弹窗。
- MVP 不做 schema form、表格生成、文件/图片/CAD 模型预览等高级通用渲染。
- MVP 不实现 MCP Apps iframe 渲染。
- 旧 MCP connector API 不提供公开兼容保证。

## 当前项目上下文

现有代码已经有可以复用的基础：

- 前端聊天主容器在 `src/features/chat/ChatLayout.tsx`，使用 `useStream<AgentState>`。
- 工具调用渲染在 `src/features/chat/components/ToolTimeline.tsx`，已有 MCP、Web Search、Dlubal 的初步专属渲染和 fallback。
- 工具调用与消息分组逻辑在 `src/features/chat/lib/toolCallViews.ts`。
- 后端 MCP 相关代码分布在 `backend/app/agent/tools/mcp.py`、`backend/app/agent/tools/registry.py`、`backend/app/agent/tools/policy.py` 和 `backend/app/mcp_connectors`。
- LangGraph 动态工具加载在 `backend/app/agent/graph.py` 和 `backend/app/agent/nodes.py` 中已有雏形。

本次设计不推翻这些可用部分，而是把隐式约定升级成明确扩展边界。

## 总体架构

### 1. Developer Extension Layer

开发者通过两类文件接入 connector：

- JSON/YAML manifest：声明稳定配置。
- Python adapter：实现运行时特殊逻辑。

manifest 负责：

- connector id、展示名称、vendor、icon、category、description。
- runtime 类型：`local` 或 `remote`。
- transport 提示：`http`、`stdio` 或未来保留 transport。
- 支持能力：tools、resources、prompts。
- 认证模式：`none`、`local_secret`、`bearer`、`oauth_reserved`。
- 默认 connector 和 tool 策略。
- display hints 和 renderer key。

adapter 负责：

- 启动、停止、健康检查本机 MCP server。
- 检查 RFEM、Revit、Rhino 等本机软件依赖。
- 解析远程 MCP endpoint 配置。
- 通过 `SecretStore` 读取和写入 connector secrets。
- 发现 tools、resources、prompts。
- 规范化 connector 特有错误。

### 2. Backend Runtime Layer

后端负责 connector readiness、capability catalog、thread settings、SecretStore、audit logs 和 LangGraph snapshot。

SQLite 是 thread 级 MCP 设置的权威存储。LangGraph state 只保存当前运行快照，让模型节点和工具节点不需要重新查询前端状态，就能确定当前 thread 允许使用哪些工具。

所有 MCP capability descriptor 都由 MCP discovery 数据加 manifest override 生成。MCP server 返回的 schema 是输入契约事实来源；manifest 只覆盖产品化元数据，例如 display label、renderer key、默认启用、risk level、summary fields。

### 3. Frontend Experience Layer

前端提供两个 MCP 入口：

- Connectors 页面：全局 readiness、认证、本机进程状态、健康检查、tools/resources/prompts 目录、审计入口。
- Chat MCP dialog：当前 thread 的 connector/tool 选择。

工具调用通过 renderer registry 渲染。核心工具使用专属 renderer，未知或长尾工具使用 descriptor-driven fallback。

## 数据模型

### Connector Manifest

```ts
type ConnectorManifest = {
  connector_id: string;
  display_name: string;
  vendor: string;
  runtime_type: "local" | "remote";
  transport: "http" | "stdio";
  adapter_key: string;
  auth_modes: Array<"none" | "local_secret" | "bearer" | "oauth_reserved">;
  capabilities: {
    tools: boolean;
    resources: boolean;
    prompts: boolean;
  };
  display: {
    icon?: string;
    category?: string;
    description?: string;
  };
  defaults?: {
    enabled_in_new_threads?: boolean;
  };
};
```

### Capability Descriptor

```ts
type CapabilityDescriptor = {
  type: "tool" | "resource" | "prompt";
  connector_id: string;
  name: string;
  canonical_name: string;
  description?: string;
  input_schema?: Record<string, unknown>;
  risk_level?: "read" | "high";
  requires_confirmation?: boolean;
  enabled_by_default?: boolean;
  display?: {
    title?: string;
    icon?: string;
    renderer_key?: string;
    summary_fields?: string[];
    category?: string;
  };
};
```

工具名使用 canonical MCP name，例如：

```text
mcp__rfem__create_member
```

如果 manifest 对发现到的 tool 缺少策略配置，后端不能默认启用该工具。未知工具按高风险、默认关闭处理，避免漏配导致危险工具直接暴露。

### Thread MCP Settings

```ts
type ThreadMcpSettings = {
  thread_id: string;
  enabled_connectors: string[];
  enabled_tools: Record<string, string[]>;
  disabled_tools: Record<string, string[]>;
  updated_at: string;
};
```

### LangGraph AgentState Snapshot

```ts
type AgentStateMcpSnapshot = {
  enabled_connectors: string[];
  enabled_tools: string[];
  catalog_revision: string;
};
```

`AgentState` 增加：

```ts
type AgentState = {
  mcp?: AgentStateMcpSnapshot;
};
```

可以保留一个很小的兼容 shim：如果旧 thread 里只有 `mcp_enabled_servers`，后端读取时转换成 `mcp.enabled_connectors`。但新写入只使用结构化 `mcp` snapshot，旧 API 不保留。

## 后端 API

新的 MCP Extension API 直接替换旧 connector API。

### Connector Catalog

`GET /api/mcp/extensions/connectors`

返回所有开发者配置的 connector，包括 readiness、auth state、health、runtime type、capability counts。

### Capability Catalog

`GET /api/mcp/extensions/connectors/{connector_id}/capabilities`

返回某个 connector 的 tools、resources、prompts。tools 返回完整 normalized descriptor。resources 和 prompts 在 MVP 中只做目录可见。

### Connector Readiness

`POST /api/mcp/extensions/connectors/{connector_id}/enable`

配置或启动全局 connector readiness。这个接口不代表启用到某个 thread。

`POST /api/mcp/extensions/connectors/{connector_id}/disable`

禁用全局 readiness。

`POST /api/mcp/extensions/connectors/{connector_id}/start`

启动支持本机进程的 connector。

`POST /api/mcp/extensions/connectors/{connector_id}/stop`

停止支持本机进程的 connector。

### Secrets

`POST /api/mcp/extensions/connectors/{connector_id}/secrets`

通过 `SecretStore` 保存 local secret 或 bearer token。MVP 的 SecretStore 可以先使用本机配置文件，但调用方不能依赖这个存储细节。

API response 永远不返回 secret 明文。

### Thread Settings

`GET /api/mcp/extensions/threads/{thread_id}`

返回当前 thread 的 connector/tool 设置。

`PUT /api/mcp/extensions/threads/{thread_id}`

保存当前 thread 的 connector/tool 设置。

### Audit

`GET /api/mcp/extensions/audit`

支持按 thread、run、connector、tool、status、时间范围过滤。

## LangGraph 运行时

### 工具发现与选择

`McpToolProvider` 从按 server name 启用，改成按 connector id 和 canonical tool name 选择。

运行流程：

1. 用户在 Chat MCP dialog 保存 thread MCP settings。
2. 提交消息时 payload 带当前 MCP snapshot。
3. 模型节点从已启用 connector 加载候选 MCP tools。
4. 工具选择只保留 `state.mcp.enabled_tools` 中的工具。
5. 模型 bind tools 与 ToolNode 执行使用同一批 selected tools。

这样可以避免模型看到了某些工具但 ToolNode 不能执行，或 ToolNode 能执行模型未看到工具的错配。

### 权限与 Interrupt

`ToolDescriptor.requires_confirmation` 继续驱动 `PermissionPolicy`。

高风险 MCP tool 触发 LangGraph interrupt。前端 approval UI 支持：

- approve
- reject
- edit args，但不能修改 tool name

审批 payload 应包含 connector 和 display metadata，让用户看清楚哪个 connector 的哪个高风险工具将用哪些参数执行。

### 审计 Hook

在 tool execution 外层增加 MCP audit hook：

- pre-tool：记录 `started`、call id、connector id、canonical tool name、thread id、run id、参数摘要、时间戳。
- post-tool success：记录 `finished`、耗时、结果摘要。
- post-tool failure：记录 `error`、耗时、错误信息。
- approval：记录 approve、edit、reject 决策。

参数和输出必须做摘要、脱敏和长度限制。不要写入 API key、auth headers、大文件内容、二进制内容或原始模型大输出。

## 前端设计

### Connectors 页面

升级 `src/features/connectors` 为全局 MCP 控制台。

展示内容：

- connector 列表和状态。
- 本机进程 readiness 和 health。
- 依赖状态。
- secret 或 bearer 配置。
- tools/resources/prompts catalog tabs。
- tool risk、默认启用、审批策略、schema、display hints。
- audit 入口。

不展示自定义 MCP server URL 表单。

### Chat MCP Dialog

在聊天界面增加轻量 dialog，触发器使用 plug 图标按钮，位置可放在 composer 或顶部工具栏附近。

展示内容：

- 可用 connector 和 readiness。
- 当前 thread 的 connector 开关。
- 每个启用 connector 下的 tool 开关。
- tools/resources/prompts 数量。
- 保存状态和错误状态。

resources/prompts 在 MVP 中不在该 dialog 内完整浏览，只展示数量和状态。

### Tool Renderer Registry

把当前 `ToolTimeline.tsx` 里的局部注册表抽到独立工具 UI 模块。

建议结构：

```text
src/features/chat/tools/registry.ts
src/features/chat/tools/renderers/GenericMcpToolCard.tsx
src/features/chat/tools/renderers/RfemToolCards.tsx
src/features/chat/tools/renderers/WebSearchToolCard.tsx
```

匹配优先级：

1. `display.renderer_key`
2. canonical tool name
3. connector id + MCP tool name
4. display category
5. fallback

fallback card 展示：

- title 和 connector。
- risk 和 approval state。
- tool status。
- 参数摘要。
- 结果摘要。
- 可展开原始数据。

## Mock 与真实 Connector 策略

### Mock MCP Connector

Mock connector 是稳定测试基准，必须提供：

- 至少一个只读 tool。
- 至少一个高风险 tool。
- 至少一个会返回错误的 tool。
- 至少一个 resource。
- 至少一个 prompt。

Mock connector 不依赖任何外部工程软件。

### RFEM/Dlubal Connector

RFEM/Dlubal 用来验证真实本机进程路径：

- 依赖检查。
- secret 写入和认证状态。
- 本机进程 start/stop。
- HTTP MCP discovery。
- 真实 MCP tool schema。
- 高风险策略和审批。

## 测试策略

### 后端测试

- manifest loader 校验必填字段和默认安全行为。
- adapter registry 能解析 local 和 remote adapter。
- capability merge 遵循 MCP schema + manifest override。
- SecretStore 写入 secret 且只返回脱敏状态。
- Thread MCP settings 按 thread id 持久化。
- Audit repo 记录 started、finished、error、approval。
- MCP provider 按 enabled canonical tool names 过滤。
- PermissionPolicy 对高风险 MCP tool 触发 interrupt。

### 前端测试

- Connectors 页面渲染 readiness、auth、capability tabs。
- Chat MCP dialog 保存并恢复 thread settings。
- 切换 thread 时恢复不同 MCP tool 设置。
- Renderer registry 遵循匹配优先级。
- Generic fallback 渲染 descriptor display hints。
- Approval UI 展示 connector 和 tool metadata。

### 集成测试

- Mock connector 端到端：启用 connector、启用 tool、提交消息、工具流式显示、审计存在。
- 高风险 Mock tool：interrupt 出现，approve/edit/reject 后可恢复。
- RFEM/Dlubal smoke test：readiness、discovery、至少一个安全 tool call。

## 迁移策略

实现顺序建议：

1. 新增后端 MCP Extension domain 和 API。
2. 新增 manifest + adapter 系统。
3. 新增 Mock MCP connector。
4. 新增 thread settings 和 audit stores。
5. 重构 MCP provider 和 LangGraph state snapshot。
6. 更新前端 API types 和 Connectors 页面。
7. 新增 Chat MCP dialog。
8. 抽取 tool renderer registry 和 descriptor fallback。
9. 将 RFEM/Dlubal connector 迁入新 manifest + adapter 系统。
10. 删除旧 `/api/mcp/connectors` 调用方和旧前端类型。

旧 state 字段 `mcp_enabled_servers` 可以由短期后端 shim 读取，避免已有 thread 崩溃；但新写入只使用结构化 `mcp` snapshot。

## 风险

- Tool 默认策略需要谨慎评审，尤其是会修改 CAD/BIM 模型的工具。
- 本机桌面软件 connector 的 discovery 可能慢或不稳定，catalog 需要 cache、refresh 和错误状态。
- 全量 MCP tool call 审计可能增长很快，需要摘要、保留策略和过滤能力。
- 如果 RFEM/Revit/Rhino 关键工具缺少专属 renderer，通用 fallback 体验会偏弱。
- 直接替换旧 API 要求后端、前端和测试在同一实现序列内协同完成。

## 参考资料

- assistant-ui MCP guide: https://www.assistant-ui.com/docs/tools/mcp
- assistant-ui user-managed MCP guide: https://www.assistant-ui.com/docs/tools/user-managed-mcp
- assistant-ui MCP config dialog: https://www.assistant-ui.com/docs/ui/mcp-config
- assistant-ui tools API overview: https://www.assistant-ui.com/docs/api-reference/tools
- LangChain frontend overview: https://docs.langchain.com/oss/python/langchain/frontend/overview
- LangChain frontend tool calling: https://docs.langchain.com/oss/python/langchain/frontend/tool-calling
- LangChain frontend human-in-the-loop: https://docs.langchain.com/oss/javascript/langchain/frontend/human-in-the-loop
