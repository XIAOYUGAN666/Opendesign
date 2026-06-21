# Dlubal RFEM MCP 与 Composer 工具 UI 实施计划

> 执行要求：按任务顺序实施；每项任务先写失败测试，再完成最小实现并运行验证。执行本计划时使用 `superpowers:subagent-driven-development`，跨会话执行时使用 `superpowers:executing-plans`。

**目标：** 将现有 RFEM mock provider 替换为真实的 `dlubal-rfem-mcp_server`，由 Tauri 管理进程生命周期，由 Agent Server 只加载运行中且启用的工具，并在 assistant-ui 输入框下方提供固定 provider 的状态、工具开关、审批和最近 100 次调用记录。

**架构：** Python MCP server 负责 RFEM 连接、结构化操作、脚本执行和脱敏历史；Tauri 负责 MCP 子进程、manifest、工具开关及桌面命令；LangGraph Agent Server 负责加载工具和 Deep Agents 审批策略；React 前端继续使用 `useLangGraphRuntime`，在 assistant-ui Composer 下组合自定义 MCP 工具栏。

**技术栈：** Python 3.12、FastMCP 2.x、Dlubal RFEM 6.14 Python API、pytest、Rust/Tauri 2、Tokio、serde、React、TypeScript、assistant-ui 0.14、shadcn/Base UI、Vitest、Testing Library。

**执行状态（2026-06-22）：** 任务 1-14 已实现并通过自动化测试；任务 15 的自动化验证已执行。真实 RFEM 桌面流程需要本机填写 `apps/agent-server/.env` 中的 `DLUBAL_RFEM_API_KEY` 后再人工确认启动、审批和工具调用行为。

---

## 已确认基线

- Provider ID 固定为 `dlubal-rfem-mcp_server`，不保留 `dlubal-rfem` 运行时别名。
- Python 包名固定为 `dlubal_rfem_mcp_server`。
- 后端 provider 固定，前端用户不能添加或删除 MCP，只能查看、启动、停止和禁用单个工具。
- `start_rfem` 不需要审批。
- 脚本、计算、写入、更新、删除和关闭模型需要审批。
- 默认保留最近 100 次工具调用，可由 `DLUBAL_RFEM_HISTORY_LIMIT` 覆盖。
- 历史文件为 `%APPDATA%/OpenDesign/tool-history/recent.json`。
- 历史中不保存工具参数、脚本文本、返回结果或 API key。
- 开发环境密钥统一放在 Git 忽略的 `apps/agent-server/.env`，不创建 RFEM 专用 `config.ini`。
- Tauri 通过 `OPENDESIGN_ENV_FILE` 把 `.env` 绝对路径传给 MCP 子进程；真实进程环境中的 `DLUBAL_RFEM_*` 优先于 `.env`。
- 使用 OpenDesign Python 3.12，并通过 `PYTHONPATH` 加载 RFEM 6.14 `site-packages`；不直接启动 RFEM 内置 Python。
- UI 复用 assistant-ui 的 `ComposerPrimitive`、`AuiIf`、`useAuiState`、`ToolFallback`、`useLangGraphInterruptState` 和 `useLangGraphSend`。
- 固定 provider UI 使用项目已有的 `Popover`、`Command`、`Sheet` 等组件，不使用面向终端用户自定义服务器的 `@assistant-ui/react-mcp` 管理界面。

## 环境变量约定

`apps/agent-server/.env.example` 和本地 `.env` 预留：

```dotenv
DLUBAL_RFEM_API_KEY=
DLUBAL_RFEM_API_KEY_NAME=default
DLUBAL_RFEM_API_URL=localhost
DLUBAL_RFEM_HISTORY_LIMIT=100
```

配置优先级：

1. MCP 子进程的真实环境变量。
2. `OPENDESIGN_ENV_FILE` 指向的 `apps/agent-server/.env`。
3. 代码中的非敏感默认值。

`DLUBAL_RFEM_API_KEY` 没有默认值。缺失或为空时 provider 必须进入 `error`，UI 显示变量名、配置文件路径和修复动作。API key 使用 `SecretStr`，只允许在创建 RFEM API 客户端时调用 `get_secret_value()`。

## 工具与审批矩阵

| 工具 | 风险 | 审批 |
|---|---|---|
| `dlubal_rfem.start_rfem` | `external_effect` | 否 |
| `dlubal_rfem.health_check` | `read` | 否 |
| `dlubal_rfem.get_active_model_info` | `read` | 否 |
| `dlubal_rfem.get_object_list` | `read` | 否 |
| `dlubal_rfem.get_object_id_list` | `read` | 否 |
| `dlubal_rfem.get_object` | `read` | 否 |
| `dlubal_rfem.list_dlubal_api_files` | `read` | 否 |
| `dlubal_rfem.get_pydantic_schema` | `read` | 否 |
| `dlubal_rfem.run_calculation` | `execute` | 是 |
| `dlubal_rfem.run_rfem_script` | `execute` | 是 |
| `dlubal_rfem.create_model` | `write` | 是 |
| `dlubal_rfem.update_object_list` | `write` | 是 |
| `dlubal_rfem.update_object` | `write` | 是 |
| `dlubal_rfem.create_object_list` | `write` | 是 |
| `dlubal_rfem.create_object` | `write` | 是 |
| `dlubal_rfem.delete_object_list` | `destructive` | 是 |
| `dlubal_rfem.delete_object` | `destructive` | 是 |
| `dlubal_rfem.close_all_models` | `destructive` | 是 |

---

### 任务 1：锁定 Provider 契约和环境配置

**文件：**

- 新建 `packages/mcp-servers/dlubal-rfem/dlubal_rfem_mcp_server/__init__.py`
- 新建 `packages/mcp-servers/dlubal-rfem/dlubal_rfem_mcp_server/config.py`
- 新建 `packages/mcp-servers/dlubal-rfem/tests/test_config.py`
- 修改 `packages/mcp-servers/dlubal-rfem/manifest.json`
- 修改 `packages/mcp-servers/dlubal-rfem/pyproject.toml`
- 修改 `apps/agent-server/.env.example`

- [x] **步骤 1：先写失败测试**

覆盖以下行为：

- 从临时 `.env` 读取 `DLUBAL_RFEM_API_KEY` 和 `DLUBAL_RFEM_HISTORY_LIMIT`。
- 真实进程环境覆盖 `.env` 中的同名值。
- key 缺失和空字符串都返回可操作错误，错误中不得包含任何其他 secret。
- `repr(settings)` 和序列化结果不出现 API key 明文。
- manifest ID 为 `dlubal-rfem-mcp_server`，`command.envFileEnv` 为 `OPENDESIGN_ENV_FILE`，工具数为 18。

- [x] **步骤 2：运行失败测试**

```powershell
cd D:\AI\Opendesign\packages\mcp-servers\dlubal-rfem
D:\AI\Opendesign\.venv\Scripts\python.exe -m pytest tests\test_config.py -v
```

预期：因新包和配置类尚不存在而失败。

- [x] **步骤 3：实现最小配置层**

使用 `pydantic-settings`：

- `SettingsConfigDict(env_prefix="DLUBAL_RFEM_", extra="ignore", frozen=True)`。
- `api_key: SecretStr` 必填，并拒绝空白值。
- `api_key_name="default"`、`api_url="localhost"`、`history_limit=100`。
- `history_limit` 限制为 1 到 1000。
- `history_path` 默认指向 `%APPDATA%/OpenDesign/tool-history/recent.json`，允许 `OPENDESIGN_TOOL_HISTORY_PATH` 覆盖。
- `Settings.load()` 从显式参数或 `OPENDESIGN_ENV_FILE` 读取 dotenv；文件不存在时返回可操作错误。
- 保留 `DLUBAL_RFEM_EXE_PATH` 环境覆盖，代码中只提供非敏感默认路径。

更新 `pyproject.toml`，声明 `fastmcp`、`pydantic`、`pydantic-settings`、`protobuf` 和测试依赖。manifest 中每个工具必须包含 `name`、`displayName`、`category`、`risk`、`enabledByDefault`、`description` 和 `interrupt`。

- [x] **步骤 4：验证通过**

```powershell
D:\AI\Opendesign\.venv\Scripts\python.exe -m pytest tests\test_config.py -v
```

预期：全部通过。

### 任务 2：实现有界且脱敏的工具调用历史

**文件：**

- 新建 `packages/mcp-servers/dlubal-rfem/dlubal_rfem_mcp_server/history.py`
- 新建 `packages/mcp-servers/dlubal-rfem/tests/test_history.py`

- [x] **步骤 1：写失败测试**

验证记录字段仅包括 `id`、`providerId`、`toolName`、`status`、`startedAt`、`durationMs`、`risk` 和脱敏错误摘要；验证数量截断、并发写入、临时文件原子替换和损坏 JSON 恢复。

- [x] **步骤 2：实现 `ToolHistoryStore`**

使用进程内锁保护读改写；写入同目录临时文件后原子替换。统一通过 `track(...)` 上下文管理器记录 `running`、`complete`、`error`，禁止接收或保存 args/result/script/API key。

- [x] **步骤 3：验证**

```powershell
D:\AI\Opendesign\.venv\Scripts\python.exe -m pytest tests\test_history.py -v
```

### 任务 3：实现可自愈 RFEM Session 和生命周期工具

**文件：**

- 新建 `packages/mcp-servers/dlubal-rfem/dlubal_rfem_mcp_server/session.py`
- 新建 `packages/mcp-servers/dlubal-rfem/dlubal_rfem_mcp_server/lifecycle.py`
- 新建 `packages/mcp-servers/dlubal-rfem/tests/test_session.py`

- [x] **步骤 1：写失败测试**

覆盖懒连接、复用活动连接、失效后重连、连接锁、`start_rfem` 幂等、启动超时和 RFEM 可执行文件不存在。

- [x] **步骤 2：实现**

`RfemSession` 持有单一 `Application`，调用前做轻量健康检查，失效后只重试连接一次。`start_rfem` 使用无 shell 参数启动 RFEM，轮询 API 就绪；不得记录 API key。

- [x] **步骤 3：验证**

```powershell
D:\AI\Opendesign\.venv\Scripts\python.exe -m pytest tests\test_session.py -v
```

### 任务 4：迁移并测试 RFEM 脚本执行器

**文件：**

- 新建 `packages/mcp-servers/dlubal-rfem/dlubal_rfem_mcp_server/script_runner.py`
- 新建 `packages/mcp-servers/dlubal-rfem/tests/test_script_runner.py`

- [x] **步骤 1：写失败测试**

覆盖允许的 `app`、`rfem`、`math` 使用；拒绝 import、文件、网络、子进程、动态属性逃逸和危险内建；验证超时、stdout 截断和异常脱敏。

- [x] **步骤 2：实现**

用 AST 白名单验证脚本，并在独立受控执行单元中运行。限制执行时间和输出大小。脚本文本只存在于当前调用内存，不进入历史和普通日志。

- [x] **步骤 3：验证**

```powershell
D:\AI\Opendesign\.venv\Scripts\python.exe -m pytest tests\test_script_runner.py -v
```

### 任务 5：迁移 Schema 解析和结构化 RFEM 操作

**文件：**

- 新建 `packages/mcp-servers/dlubal-rfem/dlubal_rfem_mcp_server/schema_catalog.py`
- 新建 `packages/mcp-servers/dlubal-rfem/dlubal_rfem_mcp_server/object_service.py`
- 新建 `packages/mcp-servers/dlubal-rfem/tests/test_object_service.py`

- [x] **步骤 1：写失败测试**

覆盖 schema 文件列举、路径限制、Pydantic schema 加载，以及模型创建、查询、创建、更新、删除、计算和关闭模型的参数转换。

- [x] **步骤 2：实现**

优先复用 RFEM 6.14 官方包的 schema/protobuf 解析，吸收 6.13 中包装工具的稳定操作接口。所有用户路径必须限制在 Dlubal API schema 根目录；结构化数据通过 Pydantic/protobuf 转换，不做字符串拼接。

- [x] **步骤 3：验证**

```powershell
D:\AI\Opendesign\.venv\Scripts\python.exe -m pytest tests\test_object_service.py -v
```

### 任务 6：注册 18 个 FastMCP 工具并增加 CLI

**文件：**

- 新建 `packages/mcp-servers/dlubal-rfem/dlubal_rfem_mcp_server/app.py`
- 修改 `packages/mcp-servers/dlubal-rfem/server.py`
- 新建 `packages/mcp-servers/dlubal-rfem/tests/test_app.py`
- 删除旧 mock 包及其过期测试

- [x] **步骤 1：写失败测试**

断言 18 个工具名称完整且唯一；每个工具委托到正确 service；每次调用产生脱敏历史；配置缺失时 server 启动失败并给出可操作错误。

- [x] **步骤 2：实现 `create_app()`**

显式使用 `@mcp.tool(name="dlubal_rfem.<name>")` 注册工具。`server.py` 只负责解析 host、port、transport，加载 `Settings` 并启动 FastMCP，不包含业务逻辑。

- [x] **步骤 3：验证包和 RFEM API 导入**

```powershell
cd D:\AI\Opendesign\packages\mcp-servers\dlubal-rfem
$env:PYTHONPATH='D:\APP\Dlubal\Dlubal\RFEM 6.14\bin\Lib\site-packages'
D:\AI\Opendesign\.venv\Scripts\python.exe -m pytest -v
D:\AI\Opendesign\.venv\Scripts\python.exe -c "from fastmcp import FastMCP; from dlubal.api.rfem.application import Application; from dlubal_rfem_mcp_server.app import create_app; print('rfem-mcp-runtime-ok')"
```

### 任务 7：让 Tauri 工具注册表由 Manifest 驱动并支持单工具开关

**文件：**

- 新建 `apps/desktop-host/src-tauri/src/domain/mcp_manifest.rs`
- 修改 `apps/desktop-host/src-tauri/src/domain/tool_manifest.rs`
- 修改 `apps/desktop-host/src-tauri/src/services/tool_registry_store.rs`
- 扩展 `apps/desktop-host/src-tauri/tests/tool_registry_store_tests.rs`

- [x] **步骤 1：写失败测试**

覆盖 manifest 注册、Provider ID 迁移、默认开关、禁用单个工具后的持久化、重启保持和未知工具拒绝。

- [x] **步骤 2：实现**

manifest 是工具静态元数据唯一来源；注册表只保存运行状态、健康信息、错误和用户开关。写入 `%APPDATA%/OpenDesign/tool-registry/current.json` 时原子替换，绝不写入环境变量值。

- [x] **步骤 3：验证**

```powershell
cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo test --test tool_registry_store_tests -- --nocapture
```

### 任务 8：实现 RFEM Runtime 发现和真实 MCP 进程生命周期

**文件：**

- 修改 `apps/desktop-host/src-tauri/src/services/config_store.rs`
- 新建 `apps/desktop-host/src-tauri/src/services/rfem_runtime.rs`
- 修改 `apps/desktop-host/src-tauri/src/services/process_supervisor.rs`
- 修改 `apps/desktop-host/src-tauri/src/services/health_check.rs`
- 新建 `apps/desktop-host/src-tauri/tests/rfem_runtime_tests.rs`

- [x] **步骤 1：写失败测试**

覆盖 Python、RFEM `site-packages`、MCP 包目录和 Agent Server `.env` 发现；缺失路径的错误；重复启动；停止并等待子进程；TCP 就绪超时。

- [x] **步骤 2：实现路径解析**

优先读取以下覆盖：

```txt
OPENDESIGN_PYTHON
OPENDESIGN_RFEM_SITE_PACKAGES
OPENDESIGN_RFEM_PACKAGE_DIR
OPENDESIGN_ENV_FILE
```

开发默认候选：

```txt
D:/AI/Opendesign/.venv/Scripts/python.exe
D:/APP/Dlubal/Dlubal/RFEM 6.14/bin/Lib/site-packages
D:/AI/Opendesign/packages/mcp-servers/dlubal-rfem
D:/AI/Opendesign/apps/agent-server/.env
```

- [x] **步骤 3：实现子进程管理**

启动前执行 Python import preflight。启动 `server.py --host 127.0.0.1 --port <port> --transport streamable-http` 时只传递：

```txt
PYTHONPATH=<RFEM site-packages>
OPENDESIGN_ENV_FILE=<Agent Server .env absolute path>
OPENDESIGN_TOOL_HISTORY_PATH=<OpenDesign history path>
OPENDESIGN_RFEM_MCP_PORT=<port>
```

不得把 `DLUBAL_RFEM_API_KEY` 展开为命令行参数。以 Provider ID 跟踪 child，停止时 kill 后 wait，启动后执行有界 TCP readiness 检查。

- [x] **步骤 4：验证**

```powershell
cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo test --test rfem_runtime_tests -- --nocapture
```

### 任务 9：暴露 MCP 生命周期、工具开关、健康和历史命令

**文件：**

- 修改 `apps/desktop-host/src-tauri/src/commands/mcp_servers.rs`
- 修改 `apps/desktop-host/src-tauri/src/commands/tool_registry.rs`
- 新建 `apps/desktop-host/src-tauri/src/services/tool_history_store.rs`
- 修改 `apps/desktop-host/src-tauri/src/lib.rs`
- 新建相应 Rust 测试

- [x] **步骤 1：写失败测试**

覆盖 `list_mcp_servers`、`start_mcp_server`、`stop_mcp_server`、`refresh_mcp_health`、`set_mcp_tool_enabled` 和 `list_recent_tool_calls`。

- [x] **步骤 2：实现命令**

命令统一返回最新 provider snapshot。配置错误要映射为 `status="error"` 和用户可操作的 `lastError`，不将错误中的 secret 或环境快照返回 UI。历史读取限制最大数量并容忍损坏文件。

- [x] **步骤 3：验证**

```powershell
cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo test --all-targets -- --nocapture
```

### 任务 10：过滤禁用工具并完成 RFEM 审批策略

**文件：**

- 修改 `apps/agent-server/app/tool_registry/schema.py`
- 修改 `apps/agent-server/app/agent/tool_loader.py`
- 修改 `apps/agent-server/tests/agent/test_tool_loader.py`
- 修改 `apps/agent-server/tests/agent/test_permissions.py`
- 修改 `apps/agent-server/tests/tool_registry/test_reader.py`

- [x] **步骤 1：写失败测试**

覆盖只连接 `running/healthy` provider，只加载 `enabled=true` 工具；`run_rfem_script` 被禁用后不出现在下一次工具加载；完整审批矩阵与上表一致。

- [x] **步骤 2：实现**

Agent Server 从 `OPENDESIGN_TOOL_REGISTRY_PATH` 读取 snapshot。先按 provider 状态过滤，再按工具开关过滤，然后构造 MCP client。Deep Agents HITL 只针对需要审批的工具生成 interrupt。

- [x] **步骤 3：验证**

```powershell
cd D:\AI\Opendesign\apps\agent-server
D:\AI\Opendesign\.venv\Scripts\python.exe -m pytest tests\agent\test_tool_loader.py tests\agent\test_permissions.py tests\tool_registry\test_reader.py -v
```

### 任务 11：增加前端注册表契约和状态 Provider

**文件：**

- 修改 `apps/desktop-host/src/lib/toolRegistry.ts`
- 修改 `apps/desktop-host/src/lib/commands.ts`
- 新建 `apps/desktop-host/src/mcp/ToolRegistryProvider.tsx`
- 新建 `apps/desktop-host/src/test/ToolRegistryProvider.test.tsx`
- 修改 `apps/desktop-host/src/App.tsx`

- [x] **步骤 1：写失败测试**

覆盖初始加载、启动、停止、健康刷新、单工具开关、最近历史刷新、命令失败和竞态请求处理。

- [x] **步骤 2：实现**

`ToolRegistryProvider` 是固定 MCP UI 的唯一状态入口，提供 provider、tools、history、loading 和 actions。开关使用乐观更新，但失败必须回滚并展示错误。

- [x] **步骤 3：验证**

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- ToolRegistryProvider
```

### 任务 12：构建 Composer 下方的 MCP Popover

**文件：**

- 新建 `apps/desktop-host/src/mcp/McpStatusBadge.tsx`
- 新建 `apps/desktop-host/src/mcp/McpToolList.tsx`
- 新建 `apps/desktop-host/src/mcp/ComposerMcpToolbar.tsx`
- 新建 `apps/desktop-host/src/test/ComposerMcpToolbar.test.tsx`

- [x] **步骤 1：写失败测试**

覆盖输入框下方入口、`未运行/启动中/运行中/错误` 状态、启用工具数量、启动/停止动作、工具搜索、单工具开关和键盘导航。

- [x] **步骤 2：实现 UI**

入口放在 `ComposerPrimitive.Root` 内、输入区域下方的工具栏。触发器使用插件/插头图标、`MCP` 标签、状态点和 `已启用/总数`。Popover 顶部显示固定 `Dlubal RFEM`，中部显示搜索和工具开关，底部提供“进入详情”。

使用 assistant-ui 的 Composer 状态禁用不适用动作，并复用项目 `Popover`、`Command`、`Switch`、`Tooltip`。不提供“添加服务器”、URL、OAuth 或删除 provider。

- [x] **步骤 3：验证**

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- ComposerMcpToolbar
```

### 任务 13：增加 Provider 详情、历史和 Composer 集成

**文件：**

- 新建 `apps/desktop-host/src/mcp/McpProviderSheet.tsx`
- 修改 `apps/desktop-host/src/components/assistant-ui/thread.tsx`
- 修改 `apps/desktop-host/src/assistant/AssistantShell.tsx`
- 删除 `apps/desktop-host/src/mcp/McpServerList.tsx`
- 新建 `apps/desktop-host/src/test/McpProviderSheet.test.tsx`
- 修改 `apps/desktop-host/src/test/AssistantShell.test.tsx`

- [x] **步骤 1：写失败测试**

覆盖详情 Sheet 的连接信息、版本、endpoint、工具分类、开关、最近调用状态和可操作错误；验证左侧旧 MCP 面板已移除，Composer 工具栏可打开详情。

- [x] **步骤 2：实现**

Sheet 使用紧凑分区，不嵌套卡片：顶部 provider 状态和动作；中部完整工具列表；底部最近 N 次调用。错误区只显示安全摘要，例如“在 `apps/agent-server/.env` 设置 `DLUBAL_RFEM_API_KEY` 后重试”。

- [x] **步骤 3：验证**

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- McpProviderSheet AssistantShell
npm run build
```

### 任务 14：把 assistant-ui LangGraph Interrupt 适配为 Deep Agents Decisions

**文件：**

- 新建 `apps/desktop-host/src/assistant/interrupts/DeepAgentApprovalPanel.tsx`
- 新建 `apps/desktop-host/src/test/DeepAgentApproval.test.tsx`
- 删除旧 `ApprovalCard.tsx` 和 `interruptPayload.ts`
- 修改 tool-call 渲染注册位置

- [x] **步骤 1：写失败测试**

覆盖单个和多个 action request；批准和拒绝顺序保持一致；发送 `{ decisions: [...] }`；处理中按钮禁用；`start_rfem` 不出现审批卡；工具结果继续由 `ToolFallback` 渲染。

- [x] **步骤 2：实现适配器**

用 `useLangGraphInterruptState` 读取 interrupt，以 `allowed_decisions` 约束按钮；用 `useLangGraphSend` 恢复线程。批准映射为 `{ type: "approve" }`，拒绝映射为 `{ type: "reject", message }`，最终发送 Deep Agents 要求的 decisions 数组。

- [x] **步骤 3：验证**

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- DeepAgentApproval
```

### 任务 15：端到端验证并更新架构文档

**文件：**

- 修改 `docs/current-architecture.md`
- 修改本实施计划执行状态

- [x] **步骤 1：运行完整自动化验证**

```powershell
cd D:\AI\Opendesign\packages\mcp-servers\dlubal-rfem
$env:PYTHONPATH='D:\APP\Dlubal\Dlubal\RFEM 6.14\bin\Lib\site-packages'
D:\AI\Opendesign\.venv\Scripts\python.exe -m pytest -v

cd D:\AI\Opendesign\apps\agent-server
D:\AI\Opendesign\.venv\Scripts\python.exe -m pytest -v

cd D:\AI\Opendesign\apps\desktop-host
npm test
npm run build

cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo test --all-targets -- --nocapture
```

- [ ] **步骤 2：准备本地密钥**

在 Git 忽略的 `D:\AI\Opendesign\apps\agent-server\.env` 中填写：

```dotenv
DLUBAL_RFEM_API_KEY=<本机 RFEM API key>
DLUBAL_RFEM_API_KEY_NAME=default
DLUBAL_RFEM_API_URL=localhost
DLUBAL_RFEM_HISTORY_LIMIT=100
```

确认 `git status --short` 不显示 `.env`，并确认任何测试输出、registry JSON 和 history JSON 都不包含 key。

- [ ] **步骤 3：执行真实桌面流程**

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm run tauri dev
```

人工验证：

1. Composer 下方显示 MCP 状态入口，左侧不再显示 MCP 面板。
2. 未配置 key 时 provider 进入 `error`，UI 给出变量名和 `.env` 路径，不泄露环境内容。
3. 配置 key 后点击启动，状态依次变为启动中和运行中。
4. `start_rfem` 可直接执行，不出现审批。
5. `run_rfem_script`、计算、写入和删除操作出现 Deep Agents 审批。
6. 禁用 `dlubal_rfem.run_rfem_script` 后，计数立即更新，下一次 Agent 工具加载不再包含它。
7. 最近调用最多保留配置数量，重启桌面端后仍存在。
8. 停止 provider 后进程退出，Agent Server 不再加载其工具。

- [x] **步骤 4：更新文档**

`docs/current-architecture.md` 必须说明：固定 provider、共享 `.env`、Tauri 子进程边界、注册表过滤、Deep Agents 审批协议和 Composer MCP UI。删除所有将 `config.ini`、`CONFIG_INI_PATH` 或 `OPENDESIGN_RFEM_CONFIG_PATH` 作为现行方案的描述。

---

## 实施检查点

1. 完成任务 1-6 后，先审查 Python 包边界、安全策略和 18 个工具契约。
2. 完成任务 7-10 后，审查 Tauri 生命周期、registry 持久化、`.env` 跨进程传递和审批矩阵。
3. 完成任务 11-14 后，审查 Composer 交互、可访问性、错误状态和 LangGraph interrupt 恢复。
4. 任务 15 的自动化与真实 RFEM 流程全部通过后，才能宣告第一版完成。

## 完成标准

- Provider ID 全链路只有 `dlubal-rfem-mcp_server`。
- MCP server 能同时提供脚本工具和结构化 RFEM 操作工具。
- 用户能在 Composer 下查看状态、启动/停止、搜索工具、禁用单个工具并查看最近历史。
- `start_rfem` 无审批，其余高风险工具按矩阵审批。
- `.env` 为开发环境唯一 RFEM 密钥文件，进程环境可覆盖；无 `config.ini` 回退。
- API key 不出现在命令行、tool registry、历史、普通日志、错误详情和 UI payload 中。
- 配置缺失、RFEM 未安装、API 不可达和 MCP 启动失败都有可操作错误。
- Python、Agent Server、React 和 Rust 测试全部通过，桌面端真实流程完成验证。
