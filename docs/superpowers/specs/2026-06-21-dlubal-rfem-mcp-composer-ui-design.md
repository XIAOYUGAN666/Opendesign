# Dlubal RFEM MCP 与 Composer 工具栏 UI 设计

日期：2026-06-21  
状态：已确认，待实现计划  
范围：`packages/mcp-providers/dlubal-rfem`、`apps/agent-server/app/mcp`、`apps/desktop-host`

## 目标

第一版接入真实 Dlubal RFEM MCP provider，并让用户在对话输入框下方像插件一样查看和使用 MCP 工具。

已确认的总体架构：

- Deep Agents 是顶层 agent harness。
- LangGraph Agent Server 是 runs、threads、streaming、interrupt/resume 协议层。
- LangChain 是 model、tool、middleware 和 MCP adapter 基础层。
- 前端使用 `useLangGraphRuntime` 和 `@assistant-ui/react-langgraph` 直连本地 LangGraph dev server：`http://127.0.0.1:2024`。
- MCP provider 由后端和桌面宿主固定管理；前端用户不添加任意 MCP server，只查看已安装 provider、连接状态和可用工具。
- RFEM MCP 第一版采用“后端固定 provider + 前端插件式查看/启停/使用”的模型。

## 非目标

本阶段不实现：

- 用户在前端添加自定义 MCP server URL。
- 用户在前端配置 OAuth、API key 或任意 MCP connector。
- 把 `@assistant-ui/react-mcp` 的 user-managed MCP 作为主数据流。
- 多 provider marketplace。
- 跨机器 MCP server。
- 前端直接调用 RFEM 或直接连接 RFEM MCP server。
- 完整权限系统、组织级策略或审计后台。
- 完整 RFEM 对象建模向导。

## 关键决策

1. RFEM provider 是后端固定 provider，而不是用户自管理 MCP。
2. 前端主入口放在 Composer 输入框下方，不放在左侧独立状态卡。
3. 第一版 RFEM MCP 同时包含脚本执行工具和结构化操作工具。
4. `run_rfem_script` 每次必须人工确认。
5. 结构化写入、删除、执行类工具默认需要人工确认。
6. 只读工具、健康检查、状态读取不需要人工确认。
7. MCP server 由桌面宿主启动、监听和注册，不要求用户手动启动外部进程。
8. `@assistant-ui/react-mcp` 只作为设计参考，不作为第一版交互主流程。
9. Provider ID 完全切换为 `dlubal-rfem-mcp_server`，不保留 `dlubal-rfem` 运行时别名。
10. `start_rfem` 不需要审批。
11. 第一版支持用户禁用或重新启用单个工具。
12. 第一版保存最近 100 次工具调用记录；保留数量可通过配置调整。

## RFEM MCP Server 目标形态

当前包位于：

```txt
D:/AI/Opendesign/packages/mcp-providers/dlubal-rfem
```

第一版要把它从 mock provider 演进为真实 provider。命名目标：

- Provider ID：`dlubal-rfem-mcp_server`
- UI 显示名：`Dlubal RFEM`
- 用户可见短名称：`RFEM`
- Python package：`dlubal_rfem_mcp_server`
- 当前已有 `dlubal-rfem` ID 在实现时全部迁移，不保留运行时别名。

### OpenDesign 环境配置

RFEM MCP 不再使用 Dlubal 安装目录、当前工作目录或独立 `config.ini` 保存 API key。开发环境统一复用 Agent Server 的 Git 忽略文件：

```txt
D:/AI/Opendesign/apps/agent-server/.env
```

保留以下 provider-scoped 配置，避免与模型供应商的通用 `API_KEY` 冲突：

```dotenv
DLUBAL_RFEM_API_KEY=
DLUBAL_RFEM_API_KEY_NAME=default
DLUBAL_RFEM_API_URL=localhost
DLUBAL_RFEM_HISTORY_LIMIT=100
```

要求：

- `langgraph.json` 继续通过 `"env": ".env"` 为 Agent Server 加载该文件。
- Tauri 启动独立 MCP server 时显式传入 `OPENDESIGN_ENV_FILE`，其值为 Agent Server `.env` 的绝对路径；不要把 API key 放入命令行参数。
- MCP server 使用 `pydantic-settings` 加载该文件，真实进程环境中的 `DLUBAL_RFEM_*` 始终优先于 `.env`，便于测试与诊断。
- `DLUBAL_RFEM_API_KEY` 缺失或为空时，provider 进入 `error` 状态，并向 UI 返回包含变量名和 `.env` 路径的可操作错误。
- API key 使用 `SecretStr` 或等价的脱敏类型，不写入 tool registry、工具调用历史、异常详情或普通日志。
- `.env.example` 只提交空占位和非敏感默认值；真实 `.env` 保持 Git 忽略。
- 第一版仍把历史文件保存在 `%APPDATA%/OpenDesign/tool-history/recent.json`，仅由 `DLUBAL_RFEM_HISTORY_LIMIT` 控制保留数量。

### 参考来源

官方 RFEM 6.14 MCP 包：

```txt
D:/APP/Dlubal/Dlubal/RFEM 6.14/bin/Lib/site-packages/rfem_mcp_server
```

应吸收的能力：

- `RFEMSession` 单例连接与自愈逻辑。
- `start_rfem`。
- `run_rfem_script`。
- `health_check`。
- streamable HTTP transport。
- CLI 参数：host、port、api key、key name、config path、transport、auth、CORS、log level、rate limit。
- 结构化日志、认证和限流代码。
- 脚本执行 AST sandbox 和安全 builtins。

已有 RFEM 6.13 工具包：

```txt
D:/AI/Dlubal/rfem_mcp_server/rfem_mcp_server_6.13.0008
```

应吸收的能力：

- `close_all_models`
- `create_model`
- `get_object_list`
- `get_object_id_list`
- `get_object`
- `update_object_list`
- `update_object`
- `delete_object_list`
- `delete_object`
- `create_object_list`
- `create_object`
- `list_dlubal_api_files`
- `get_pydantic_schema`

### 工具分组

| 分组 | 工具 | 风险 | 默认审批 |
| --- | --- | --- | --- |
| 状态 | `health_check`、`get_active_model_info` | `read` | 否 |
| 启动 | `start_rfem` | `external_effect` | 否，UI 需明确显示会启动 RFEM |
| Schema | `list_dlubal_api_files`、`get_pydantic_schema` | `read` | 否 |
| 读取对象 | `get_object_list`、`get_object_id_list`、`get_object` | `read` | 否 |
| 创建/更新 | `create_model`、`create_object_list`、`create_object`、`update_object_list`、`update_object` | `write` | 是 |
| 删除/关闭 | `delete_object_list`、`delete_object`、`close_all_models` | `destructive` | 是 |
| 计算/执行 | `run_calculation`、`run_rfem_script` | `execute` | 是；`run_rfem_script` 每次必须确认 |

## 后端与运行时边界

```mermaid
flowchart LR
    UI["desktop-host / assistant-ui"] --> Tauri["Tauri commands"]
    Tauri --> Registry["ToolRegistrySnapshot"]
    Tauri --> Supervisor["MCP process supervisor"]
    Supervisor --> RFEMMCP["dlubal-rfem-mcp_server"]
    AgentServer["LangGraph Agent Server :2024"] --> Loader["app.agent.tool_loader"]
    Loader --> Client["app.mcp.client / MultiServerMCPClient"]
    Client --> RFEMMCP
    AgentServer --> DeepAgent["Deep Agents graph"]
    DeepAgent --> HITL["interrupt_on / approval"]
    UI --> LangGraphRuntime["useLangGraphRuntime"]
    LangGraphRuntime --> AgentServer
```

### Tool Registry

前端不扫描 MCP server，也不直接读取 MCP protocol。

前端只读取桌面宿主和后端暴露的 `ToolRegistrySnapshot`：

```ts
type ToolRegistrySnapshot = {
  revision: number;
  updatedAt: string;
  providers: ToolProviderSnapshot[];
  tools: ToolSnapshot[];
};
```

第一版需要扩展 registry 表达力：

- provider `displayName`
- provider `version`
- provider `description`
- provider `lastHealthCheckAt`
- provider `toolCount`
- provider `runningToolCount`
- tool `displayName`
- tool `category`
- tool `lastUsedAt`
- tool `requiresApproval`
- tool `source`

现有字段 `risk`、`enabled`、`interrupt` 保留，作为 UI badge 和审批说明来源。

单工具启停通过桌面宿主命令更新 `ToolSnapshot.enabled`。Agent Server 加载 MCP tools 后必须按 registry 中的启用工具名再次过滤，不能只依赖 provider 的 running 状态。

### 最近工具调用记录

最近工具调用记录独立于 registry 保存：

```txt
%APPDATA%/OpenDesign/tool-history/recent.json
```

默认最多保存 100 条，写入第 101 条时删除最旧记录。每条记录包含：

- `id`
- `providerId`
- `toolName`
- `status`：`complete`、`error`
- `startedAt`
- `durationMs`
- `risk`
- `errorSummary`，仅错误时存在并限制长度

第一版不保存完整工具参数、脚本内容或工具结果，避免把敏感模型数据和 RFEM 脚本写入历史文件。

### MCP Client

`apps/agent-server/app/mcp/client.py` 继续使用 `langchain_mcp_adapters.client.MultiServerMCPClient`。

要求：

- 每个 provider 独立加载，单个 provider 失败不阻塞其他工具。
- 加载失败写入 registry 或运行日志，前端弹层显示错误状态。
- 只加载 registry 中 `status = running` 且 `enabled = true` 的 provider。
- MCP client 只存在后端，不放进浏览器前端。

### Approval

第一版审批策略：

- Deep Agents / LangChain 层用 interrupt policy 拦截高风险工具。
- LangGraph 层负责 run 暂停、resume 和状态恢复。
- 前端使用 `useLangGraphInterruptState` 读取 LangGraph interrupt，并使用 `useLangGraphSend` 发送恢复命令。
- 审批卡复用 `ToolFallback.Root`、`ToolFallback.Trigger`、`ToolFallback.Content` 和 `ToolFallback.Args` 的视觉部件。
- Deep Agents 恢复值必须适配为 `{ decisions: [{ type: "approve" | "reject" }] }`，不能直接使用通用 Tool UI 的 `{ approved: boolean }`。
- `createAgentLangGraphStream` 继续透传 `command` 和 checkpoint，恢复请求直接走 LangGraph run stream。
- 当前未挂载的 `ApprovalCard` 和空壳 Tauri `resume_interrupt` 不进入第一版主链路。

## 前端 UI 方案

用户已确认：不采用左侧 RFEM 简短状态卡作为主入口。

第一版采用 Composer 内部的单行操作栏。附件、RFEM、模型选择器和发送按钮必须位于同一个 flex 容器中，不再为 RFEM 单独创建下一行：

```txt
+--------------------------------------------------+
| Composer input                                   |
|                                                  |
| [attachment] [RFEM: running | 16 tools]  [model] [send]|
+--------------------------------------------------+
                 |
                 v
+--------------------------------------------------+
| RFEM MCP 工具弹层                                |
| 状态：运行中 / 未运行 / 错误                     |
| 操作：启动 / 停止 / 重新检查 / 进入详情          |
| 工具列表：读 / 写 / 执行 / 需要确认              |
+--------------------------------------------------+
```

### assistant-ui 组件匹配

| UI 需求 | 优先使用的 assistant-ui 组件 | 结论 |
| --- | --- | --- |
| 输入框和底部工具栏容器 | `ComposerPrimitive.Root`、`ComposerPrimitive.Input`、`ComposerPrimitive.Send`、`ComposerPrimitive.Cancel`、`ComposerPrimitive.Attachments`、`ComposerPrimitive.AddAttachment` | 适配。当前项目已经使用这些 primitive，应在现有 Composer 内插入工具栏。 |
| 模型选择器 | 项目已有 `ThreadModelSelector` / `ModelSelector` | 移入 Composer 操作栏，位于发送/取消按钮左侧；不再放在 thread 顶部 Header。 |
| 按 thread/composer 运行状态切换按钮 | `AuiIf`、`useAuiState` | 适配。可用于运行中禁用启动、显示工具调用状态。 |
| 工具调用消息展示 | `ToolGroup`、`ToolFallback`、toolkit `render` | 适配。普通工具先走 fallback，RFEM 关键工具再做 custom renderer。 |
| MCP server 管理弹层 | 无直接现成组件 | 使用项目已有 shadcn `Popover`、`Command`、`Button`、`Badge`、`ScrollArea` 实现。 |
| user-managed MCP 管理 | `@assistant-ui/react-mcp` 的 `McpConfigDialog`、`McpManagerPrimitive`、`McpServerPrimitive` | 不作为第一版主流程，因为它面向浏览器用户自行添加 MCP server。可参考视觉结构，不接入其数据流。 |
| `@` mentions 或 `/` commands | `ComposerPrimitive.Unstable_TriggerPopover` | 暂不使用。它适合 typed trigger，不适合 Claude Desktop 式点击工具状态菜单。 |

官方资料判断：

- Composer primitives 负责输入、发送、取消、附件和 dropzone，适合作为工具栏宿主。
- assistant-ui MCP 文档推荐 server-side MCP client，不应在 client component 中创建 MCP client。
- `@assistant-ui/react-mcp` 适合 end-user 添加和管理 MCP server，与当前“后端固定 provider”决策不一致。
- Tool UI primitives 适合渲染 tool call、结果、错误和 approval 状态。

参考：

- https://www.assistant-ui.com/docs/primitives/composer
- https://www.assistant-ui.com/docs/tools/mcp
- https://www.assistant-ui.com/docs/tools/user-managed-mcp
- https://www.assistant-ui.com/docs/tools/tool-ui

### 当前代码接入点

Composer：

```txt
apps/desktop-host/src/components/assistant-ui/thread.tsx
```

当前 `Composer` 已经使用：

- `ComposerPrimitive.Root`
- `ComposerPrimitive.AttachmentDropzone`
- `ComposerAttachments`
- `ComposerPrimitive.Input`
- `ComposerAction`

操作栏布局固定为：

```txt
[ComposerAddAttachment] [ComposerMcpToolbar]  [flex spacer]  [ThreadModelSelector] [Send/Cancel]
```

- `ComposerAction` 负责承载整行，并接收 RFEM toolbar 与模型选择器节点。
- 左侧组中，RFEM 紧跟附件加号；右侧组中，模型选择器紧邻发送/取消按钮左侧。
- `ThreadView` 顶部 Header 中的 `ThreadModelSelector` 移除，避免出现两个模型入口。
- 窄宽度下允许 RFEM 和模型按钮文本截断，但附件和发送/取消按钮保持可点击尺寸。

应新增：

- `ComposerMcpToolbar`
- `McpToolPopover`
- `McpToolList`
- `McpProviderStatusBadge`

Shell：

```txt
apps/desktop-host/src/assistant/AssistantShell.tsx
```

当前左侧 `toolsPanel` 不再作为 RFEM 主入口。实现时建议：

- 左侧只保留 thread list 和必要导航。
- MCP 主入口移动到 Composer。
- `toolsPanel` 可删除，或改成将来插件详情页导航入口。

旧 MCP list：

```txt
apps/desktop-host/src/mcp/McpServerList.tsx
```

应拆成纯展示组件：

- `McpProviderStatus`
- `McpProviderActions`
- `McpToolInventory`

这些组件由 Composer popover 和详情页复用。

Commands：

```txt
apps/desktop-host/src/lib/commands.ts
```

保留：

- `startAgentServer`
- `startMcpServer`
- `stopMcpServer`
- `getToolRegistry`
- `resumeInterrupt`

新增或扩展：

- `refreshToolRegistry`
- `checkMcpProviderHealth(serverId)`
- `openMcpProviderDetails(serverId)` 可由前端路由处理，不一定需要 Tauri command。

### Composer 工具栏状态

工具栏应显示：

- provider 短名称：`RFEM`
- 状态：`未运行`、`启动中`、`运行中`、`错误`
- 工具数量：`16 tools`
- 高风险工具数量：例如 `3 need approval`
- 最近错误摘要。

状态文案：

| 状态 | 文案 | 操作 |
| --- | --- | --- |
| `installed` / `stopped` | `RFEM 未运行` | `启动` |
| `starting` | `RFEM 启动中` | 禁用启动，显示 spinner |
| `running` | `RFEM 运行中` | `重新检查`、`进入详情` |
| `error` | `RFEM 连接错误` | `重试`、`查看错误` |

现有 `ProviderStatus` 没有 `starting`。实现时可选择：

- 在前端本地维护 transient `starting` 状态。
- 或扩展 registry 的 provider status。

第一版建议前端本地维护 `starting`，避免扩大后端状态机。

### 弹层内容

弹层结构：

1. Header：`Dlubal RFEM`、状态 badge、版本。
2. Connection：endpoint、last health check、error。
3. Actions：启动、停止、重新检查、进入详情。
4. Tool summary：总数、只读、写入、执行、需要确认。
5. Tool list：按分类折叠或用 Command 搜索。
6. Safety note：高风险工具会在执行前要求确认。

工具列表每项显示：

- display name。
- 原始 tool name。
- risk badge。
- enabled 状态。
- approval badge。
- description。

## 详情页

详情页用于比 Composer 弹层更完整地查看 provider。

建议位置：

```txt
apps/desktop-host/src/settings/SettingsView.tsx
```

第一版名称：

- `插件与工具`
- 或 `MCP 工具`

详情页内容：

- Provider 列表。
- RFEM provider 详情。
- 连接状态。
- 工具清单。
- 风险和审批策略。
- 最近错误。
- 启停按钮。

详情页仍不允许用户添加任意 MCP server。

## Visual Companion 记录

本次讨论的视觉参考页位于：

```txt
D:/AI/Opendesign/.superpowers/brainstorm/manual-13980-1782047311/content
```

其中最新结论页：

```txt
mcp-assistant-ui-component-map-cn.html
```

这些文件是讨论过程的视觉资料，不是生产代码。

## 实现顺序

1. RFEM MCP package 整理
   - 保留 workspace 包路径 `packages/mcp-providers/dlubal-rfem`。
   - 更新 manifest provider ID 为 `dlubal-rfem-mcp_server`。
   - 合并官方 6.14 的启动、健康检查、脚本执行、配置、日志和安全逻辑。
   - 合并 6.13 工具包的结构化对象操作工具。
   - 为危险工具声明 risk 和 interrupt policy。

2. 桌面宿主 MCP lifecycle
   - 更新 Tauri `start_mcp_server` 对新 provider ID 的支持。
   - 继续由 process supervisor 分配端口、启动 Python server、写入 registry。
   - 扩展 registry schema，保留旧字段兼容。
   - 增加 health check 或 refresh 命令。

3. Agent Server tool loading
   - 保持 `MultiServerMCPClient` server-side 加载。
   - 只加载 running provider。
   - 记录 provider failure，不让单个 MCP 失败拖垮 agent。
   - 校准 Deep Agents `interrupt_on` 策略。

4. Composer 工具栏
   - 在 `thread.tsx` 的 `Composer` 内新增 `ComposerMcpToolbar`。
   - 从 App 层或 context 向 Composer 提供 `ToolRegistrySnapshot`。
   - 使用 shadcn `Popover` 和 `Command` 实现弹层。
   - 复用 assistant-ui `AuiIf` / `useAuiState` 处理运行态。

5. 工具调用和审批 UI
   - 保留现有 `ToolGroup` / `ToolFallback`。
   - 为 RFEM 关键工具增加 custom tool renderer。
   - 使用 assistant-ui LangGraph interrupt hooks 和 `ToolFallback` 组合部件完成 Deep Agents 审批适配。

6. 单工具启停与调用历史
   - 增加更新 `ToolSnapshot.enabled` 的 Tauri command。
   - Agent Server 按 registry 过滤已禁用工具。
   - Agent middleware 写入最多 100 条脱敏调用记录。
   - Composer 弹层和详情视图显示最近调用。

7. 详情页
   - 在 settings 或 app shell 中增加 `MCP 工具` 页面。
   - 复用 Composer popover 中的 provider 和 tool list 组件。

8. 验证
   - MCP server 单元测试：manifest、tool registration、risk metadata。
   - Tauri command 测试：start/stop/registry 更新。
   - Agent Server 测试：provider failure isolation、tool loading。
   - 前端测试：Composer 工具栏显示、popover 状态、启动按钮、错误状态。
   - 浏览器视觉检查：桌面尺寸和窄屏尺寸下 Composer 不被遮挡。

## 第一版验收标准

- 启动桌面端后，Composer 输入框下方显示 RFEM MCP 工具入口。
- RFEM 未运行时，用户可以从工具入口启动 provider。
- 启动后 registry 显示 provider running，工具数量和风险分类正确。
- Agent Server 能加载 RFEM MCP tools。
- 用户可以查看 RFEM 工具清单，但不能添加任意 MCP server。
- 用户可以禁用和重新启用单个 RFEM 工具，后续 agent run 只加载启用工具。
- 调用 `run_rfem_script` 前必须出现人工确认。
- 结构化写入、删除、计算类工具调用前必须出现人工确认。
- `start_rfem` 不触发人工确认。
- 只读工具不触发人工确认。
- UI 可以查看最近 100 次脱敏工具调用记录。
- RFEM provider 失败时，对话 UI 仍可使用，弹层显示错误。
- 现有 thread、model selector、ToolFallback、ToolGroup 不被破坏。
