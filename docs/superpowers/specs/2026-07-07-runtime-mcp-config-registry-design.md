# 运行时 MCP 配置与注册表设计

Owner: OpenDesign Team
Status: 已确认设计
Date: 2026-07-07
Supersedes: `docs/superpowers/specs/2026-07-01-runtime-mcp-tool-registration-design.md` 中关于 Agent Server 运行时 MCP 配置和工具归属的设计。

## 摘要

Agent Server 不再把运行时 MCP 工具当成 RFEM 专用的硬编码路径处理。新的设计是：Agent Server 从 `apps/agent-server/.mcp.json` 读取本地、官方形态的 MCP 配置；在每个 Agent run 的边界从配置中的本地 MCP endpoint 发现工具；构建 run 级别的 MCP 工具注册表；最后只把“已发现且被允许”的工具注入到模型请求中。

运行时注册表是 `awrap_tool_call` 判断某个工具是否属于 MCP 工具的唯一依据。如果某个 tool call 名称不在当前 run 的注册表里，中间件必须直接透传给正常的 LangChain / Deep Agents 工具处理器。这样可以移除当前对 `health_check`、`inspect_rfem_api`、`run_rfem_script` 这类固定工具名的依赖，并避免 `glob`、`grep`、`ls`、`read_file` 等原生工具被误判为 MCP 工具。

本设计只覆盖 Agent Server。Desktop/Tauri 继续负责本地 MCP server 生命周期、健康检查、端口、进程状态、日志和现有插件页工具可见性 UI。本 spec 不增加 Desktop/Tauri 的 `.mcp.json` 编辑器。

## 官方依据

- LangChain MCP adapters 通过 `MultiServerMCPClient` 从一个或多个 MCP server 加载工具，并通过 `get_tools()` 返回 LangChain 兼容工具：https://docs.langchain.com/oss/python/langchain/mcp
- `MultiServerMCPClient` 的默认值是 `tool_name_prefix=False`；加前缀是官方 adapter 用来避免重名的选项，但本设计保留官方默认值，并依赖人工审核过的配置。
- Deep Agents Code 文档把 `.mcp.json` 作为官方 MCP 配置形态，包含 `mcpServers`、`allowedTools`、`disabledTools`：https://docs.langchain.com/oss/python/deepagents/code/mcp-tools
- Deep Agents Code 也说明了项目级 `.mcp.json` 的 trust 风险；本设计第一版通过禁止 `stdio`、远程 host、auth headers 和用户级配置发现来规避这些风险。

## 目标

1. 用通用的 Agent Server `.mcp.json` 配置源替换 RFEM 专用运行时 MCP 配置。
2. 从中间件逻辑里移除硬编码 MCP 工具名。
3. MCP 工具 schema、annotations、tags 和工具可见性继续只来自 MCP 协议与 FastMCP server。
4. 保持 Desktop/Tauri 是唯一的本地 MCP 进程生命周期控制面。
5. 以后接入新的第一方本地 MCP provider 时，只需要审核并编辑 `apps/agent-server/.mcp.json`。
6. MCP 发现失败不得影响 LangChain / Deep Agents 原生工具。
7. 所有运行时 MCP 工具继续使用 annotations-driven HITL 审批。

## 非目标

- 不发现用户级 `~/.deepagents/.mcp.json`。
- 不发现仓库根目录 `.mcp.json`。
- 不增加 Desktop/Tauri 的 `.mcp.json` 编辑 UI。
- 第一版不支持 `stdio` MCP。
- 第一版不支持远程 MCP endpoint。
- 不支持 OAuth、API key、header interpolation 或带 secret 的 MCP 配置。
- 不处理重复工具名冲突，工具名唯一性依赖审核过的配置。
- 第一版不新增 `list_runtime_mcp_tools` 或其他诊断工具。
- 不做长生命周期或跨 run 的 MCP 工具注册表缓存。
- 不实现 per-session Desktop/Tauri MCP 可见性模型。

## 配置来源

Agent Server 只从以下位置读取 MCP 配置：

```text
D:\AI\Opendesign\apps\agent-server\.mcp.json
```

提交到仓库的示例文件为：

```text
D:\AI\Opendesign\apps\agent-server\.mcp.example.json
```

`.mcp.example.json` 提交到 git。`.mcp.json` 是本机私有配置，不得提交。

如果 `.mcp.json` 不存在，Agent Server 正常启动，运行时没有 MCP 工具，并记录 info 日志。缺少 MCP 配置不是应用启动错误。

## 配置形态

文件使用官方 MCP config 的 `mcpServers` 形态：

```json
{
  "mcpServers": {
    "dlubal_rfem": {
      "type": "http",
      "url": "http://127.0.0.1:8765/mcp",
      "allowedTools": [
        "health_check",
        "inspect_rfem_api",
        "run_rfem_script"
      ]
    }
  }
}
```

实现时可以把 `type` 归一化为 `langchain-mcp-adapters` 期望的 `transport` 字段。示例文件优先使用 `type`，因为这是 Deep Agents Code 文档中的 `.mcp.json` 字段。

### 支持的 Server 字段

第一版支持：

- `type`: `"http"` 或 `"sse"`。
- `transport`: 当字段存在时，作为 `type` 的别名接受。
- `url`: 必填，只允许 loopback URL。
- `allowedTools`: 可选，非空列表，元素可以是字面量工具名或 `fnmatch` pattern。
- `disabledTools`: 可选，非空列表，元素可以是字面量工具名或 `fnmatch` pattern。

第一版拒绝或跳过会把生命周期或 trust 边界带入 Agent Server 的字段：

- `command`
- `args`
- `env`
- `headers`
- `auth`
- `oauth`
- 非 loopback 远程 URL
- 除 `http` / `sse` 之外的 transport

同一个 server 不能同时设置 `allowedTools` 和 `disabledTools`。空数组无效。无效 server entry 会被跳过并记录日志；它不能影响原生工具运行。

## URL 信任边界

第一版只允许本机 loopback MCP endpoint：

- `http://127.0.0.1:<port>/...`
- `http://localhost:<port>/...`

远程 MCP server、任意局域网 host、`0.0.0.0` 和带 secret 的 headers 都不在第一版范围内。HTTPS 也不在第一版范围内，因为当前已确认的范围是 Desktop/Tauri 启动的本地 MCP provider。

访问本地 HTTP/SSE MCP 时，Agent Server 必须继续使用不读取环境变量和系统代理设置的 HTTP client。这保留了 `trust_env=False` 修复，避免 Windows 系统代理把 `127.0.0.1` MCP 请求转发到外部代理并导致失败。

## 工具命名

Agent Server 不设置 `tool_name_prefix`，保持 LangChain adapter 官方默认值：

```python
tool_name_prefix=False
```

模型看到的是 MCP server 在过滤后暴露的裸工具名。第一版不处理重复工具名，因为 `.mcp.json` 由人工审核。运行时注册表只记录已发现工具的归属，用于中间件作用域判断；它不重命名工具，也不强制执行冲突策略。

审核配置时必须同时避免 MCP 工具之间重名，以及 MCP 工具和原生工具重名，例如 `glob`、`grep`、`ls`、`read_file`、`write_file`、`edit_file`。

如果未来 provider 数量增加导致重名风险变高，需要单独 spec 决定是否启用 LangChain 官方的 `tool_name_prefix=True`，或增加显式冲突校验。本设计不包含这部分。

## 交集过滤模型

最终有效工具是 server 侧可见性和 Agent Server 配置过滤的交集：

```text
FastMCP server 全量工具
 -> Desktop/Tauri server-side visibility
 -> MCP tools/list response
 -> Agent Server .mcp.json allowedTools/disabledTools
 -> run-scoped runtime MCP registry
 -> model injection and MCP tool execution
```

这意味着：

- Desktop/Tauri 禁用的工具不会出现在 Agent Server，因为它们不会出现在 MCP `tools/list` 中。
- `.mcp.json` 可以进一步收窄 server 当前已经 advertised 的工具。
- 一个工具必须同时通过两层过滤，才会被注入给模型。
- `allowedTools` 中没有匹配到当前 advertised tool 的条目只记录 warning 或 info，不作为 fatal error。
- `.mcp.json` 不负责启动、停止、启用或禁用 MCP server 内部工具；它只控制 Agent Server 消费哪些工具。

## 运行时发现

每个 Agent run 开始时，中间件检查 `apps/agent-server/.mcp.json` 的修改时间。如果文件相对上次加载快照发生变化，Agent Server 会在发现工具前重新加载并校验配置。

运行时 MCP 发现是 run-scoped：

1. 加载当前已校验的配置快照。
2. 从每个已配置 MCP server 发现工具。
3. 对该 server 的已发现工具应用 `allowedTools` 或 `disabledTools`。
4. 构建以最终裸工具名为 key 的注册表。
5. 在同一个 run 内，模型调用注入和后续 MCP 工具调用处理复用同一个注册表。

同一个 Agent run 中工具集合不得变化。`.mcp.json` 或 Desktop/Tauri visibility 的变更在下一次用户消息 run 边界生效。

每个 server 的发现应相互隔离。某个 MCP server 不可用，不应压制其他已配置且可用 server 的工具。发现失败必须记录 server name 和 endpoint。失败 server 不向当前注册表贡献工具。

## 运行时注册表

run-scoped 注册表至少记录：

- 最终工具名
- `.mcp.json` 中的源 MCP server name
- transport
- URL
- MCP adapter 返回的 LangChain `BaseTool` 对象
- tool metadata 和 annotations
- 派生出的 HITL review policy

注册表是单个 run 内部的 Agent Server 状态。它不持久化，不作为诊断工具暴露给模型，也不写入 Desktop/Tauri runtime state。

## 中间件行为

### `awrap_model_call`

`awrap_model_call` 构建或获取 run-scoped 注册表，然后把注册表中的工具合并到 `request.tools`。

已有原生工具保持不变。如果某个 MCP 工具和已有原生工具同名，第一版依赖审核过的配置，不增加特殊冲突处理。

如果配置加载或工具发现失败，中间件记录错误，并用原始原生工具调用下游 handler。

### `awrap_tool_call`

`awrap_tool_call` 不得再先调用 MCP discovery，然后用硬编码名称推断 RFEM 工具归属。新的行为是：

1. 读取当前 run-scoped 注册表。
2. 查找 `request.tool_call["name"]`。
3. 如果名称不在注册表中，原样调用下游 handler。
4. 如果名称在注册表中，应用运行时 MCP HITL policy，并使用注册表中的 MCP `BaseTool` 执行。

这是修复 false positive 的关键。`glob`、`grep`、`ls`、`read_file`、`write_file`、`edit_file` 等原生工具不在注册表中，因此完全绕过运行时 MCP 处理。

## HITL 策略

所有运行时 MCP 工具使用现有 annotations-driven review policy，并从 RFEM 专用提升为所有 MCP provider 通用：

| MCP metadata | 行为 | Decisions |
| --- | --- | --- |
| `readOnlyHint == True` | 不 interrupt，直接执行 | none |
| `readOnlyHint != True` 且 `destructiveHint == False` | 执行前 interrupt | `approve`, `edit`, `reject` |
| `destructiveHint == True` | 执行前 interrupt | `approve`, `reject` |
| metadata 缺失或无法解析 | 按高风险处理并 interrupt | `approve`, `reject` |

`edit` 可以修改工具参数，但不得修改工具名。不支持的 resume decision 继续作为错误处理。

`write_file`、`edit_file` 等静态 Deep Agents 工具继续使用静态 `interrupt_on` 配置。运行时 MCP 工具不加入静态 `interrupt_on`。

## 错误处理

第一版保持模型工具面干净：

- 缺少 `.mcp.json`：记录 info，不提供运行时 MCP 工具。
- JSON 无效：记录 error，不提供运行时 MCP 工具。
- server entry 无效：跳过该 server 并记录校验细节。
- transport 不支持或 URL 不是 loopback：跳过该 server 并记录校验细节。
- 某个 server 的 MCP discovery 失败：记录失败，该 server 不向当前 run 提供工具。
- MCP server 返回的工具执行错误：依赖 `langchain-mcp-adapters` 的 `handle_tool_errors=True` 默认行为，把执行错误转换为模型可以读取的 tool message。
- 执行时的 transport、session、content-conversion failure 可以沿正常 LangChain 路径抛出，并应在日志或 trace 中可见。

中间件不得再对非 RFEM 或原生工具返回 RFEM 专用错误消息。

## Desktop/Tauri 边界

Desktop/Tauri 继续负责：

- 安装第一方本地 MCP packages
- 启动和停止本地 MCP server 进程
- health checks
- port/process ownership
- stdout/stderr/lifecycle logs
- 通过 FastMCP custom routes 控制现有 provider tool visibility toggles

Desktop/Tauri 不负责：

- 执行模型工具
- 向 Agent Server 注入工具 schema
- 在本 spec 中编辑 `apps/agent-server/.mcp.json`
- 把 process id、command、cwd、env 或私有 lifecycle state 传给 Agent Server

Agent Server 只消费本地 `.mcp.json` 配置，以及已经运行的本地 MCP server 通过官方 MCP 协议暴露的内容。

## 第一方配置示例

`apps/agent-server/.mcp.example.json` 应记录 RFEM 本地 provider：

```json
{
  "mcpServers": {
    "dlubal_rfem": {
      "type": "http",
      "url": "http://127.0.0.1:8765/mcp",
      "allowedTools": [
        "health_check",
        "inspect_rfem_api",
        "run_rfem_script"
      ]
    }
  }
}
```

用户可以把该文件复制为 `.mcp.json` 并在本机编辑。未来的本地 provider 经审核后，可以作为新的 `mcpServers` entry 加入。

## 从当前 RFEM 路径迁移

实现时应把当前 RFEM-only 常量和 helper 替换为通用的配置驱动等价实现：

- 移除 `RFEM_MCP_ENDPOINT` 作为运行时事实源。
- 移除 `RFEM_MCP_TOOL_NAMES`。
- 用 Agent Server MCP config loader 替换 `build_rfem_mcp_server_config()`。
- 用基于已校验 `.mcp.json` entries 的通用 `MultiServerMCPClient` factory 替换 `create_rfem_mcp_client()`。
- 保留 loopback HTTP/SSE 连接使用的 local no-proxy HTTP client factory。
- 把 RFEM 专用日志和 HITL 错误文案改为通用 MCP 表述。
- 更新断言 RFEM 专用工具名的测试。

当前 RFEM provider 仍然是第一方 MCP server，但 Agent Server middleware 不再为它保留特殊代码路径。

## 测试要求

Agent Server 测试应覆盖：

- 缺少 `.mcp.json` 时没有 MCP 工具，且不影响原生工具。
- 有效 RFEM 示例 `.mcp.json` 能构建预期 MCP client config。
- 接受 `http` 和 `sse` loopback URL。
- 拒绝或跳过 `stdio`、远程 URL、headers、env、command、args。
- `allowedTools` 能过滤字面量工具名和 `fnmatch` pattern。
- `disabledTools` 能过滤字面量工具名和 `fnmatch` pattern。
- 同时设置 `allowedTools` 和 `disabledTools` 无效。
- 空 `allowedTools` 或 `disabledTools` 无效。
- Desktop/Tauri visibility 和 `.mcp.json` 过滤按交集模型组合，也就是只过滤 MCP discovery 返回的工具。
- 配置 mtime 变化在下一次 run 边界触发 reload。
- 同一个 run 使用同一个 registry 完成模型注入和 MCP 工具执行。
- MCP server 失败不会导致原生工具被误判。
- 某个 MCP server 失败不会压制其他已成功发现的 server 工具。
- `awrap_tool_call` 对非 registry 工具原样透传。
- 运行时 MCP HITL policy 继续按 annotations 区分 read-only、非破坏写入、破坏性和 metadata 缺失场景。
- Local MCP HTTP client 继续保持 `trust_env=False`。

重点验证命令：

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest tests/agent/test_runtime_mcp_middleware.py tests/agent/test_mcp.py -q
uv run python -m pytest -q
```

如果实现时更新了架构文档或代码图谱元数据，还应运行 `docs/architecture/windows-desktop-agent-core-loop.md` 中记录的相关项目验证命令。

## 验收标准

1. 将已审核的本地 MCP server 加入 `apps/agent-server/.mcp.json` 后，只要 server 已运行且通过 MCP `tools/list` 可见，它已发现且被允许的工具会在下一次 run 中对模型可用。
2. 删除或修改 `.mcp.json` 会在下一次 run 边界生效。
3. 原生工具绝不会因为 MCP discovery 失败而被阻断。
4. 运行时 MCP middleware 不再包含硬编码 RFEM 工具名 allowlist。
5. RFEM 通过示例配置继续可用，不需要 Agent Server 特殊代码路径。
6. Desktop/Tauri lifecycle 和 visibility controls 继续独立于 `.mcp.json` 工作。
7. 所有运行时 MCP 写入或破坏性工具仍然使用 annotations-driven HITL 审批。

## 后续工作

以下事项需要单独设计后再实现：

- 用户自管理 MCP 配置 UI。
- 用户级或仓库根目录 `.mcp.json` 发现。
- `stdio` MCP 支持和 trust prompts。
- 远程 MCP endpoints、auth、headers、OAuth 和 secret handling。
- 重复工具名冲突策略或 `tool_name_prefix=True`。
- Per-session Desktop/Tauri tool visibility。
- Agent 可见的 MCP 诊断工具。
