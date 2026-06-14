# RFEM MCP Runtime 重构设计

> Status note (2026-06-14): This file is a historical Superpowers plan/spec and is not the current implementation reference. Current runtime facts live in `docs/architecture/*`, `docs/reference/*`, and `docs/decisions/20260611-022-deep-agents-clean-core.md`.

日期：2026-06-10

## 背景

OpenDesign 当前已经具备 LangGraph 后端、动态 MCP 工具加载、工具审批、审计、thread settings、`@langchain/react` 前端流式运行等基础能力。现有 RFEM MCP server 位于 `backend/app/integrations/dlubal/rfem_mcp_server`，并且仓库中已有两套相近但职责重叠的模块：`mcp_connectors` 和 `mcp_extensions`。

本次重构目标不是只升级 RFEM 工具，而是建立一个可复用的软件 MCP runtime。RFEM 是第一个标准 adapter，后续其他工程软件 MCP 应能复用同一套 manifest、进程生命周期、discovery、profile、权限、审计、日志和 LangGraph 接入机制。

参考资料：

- FastMCP 官方文档：<https://gofastmcp.com/getting-started/welcome>
- FastMCP server / tools / resources / prompts / auth / deployment 文档：<https://gofastmcp.com/servers/server>
- LangChain MCP adapters 文档：<https://docs.langchain.com/oss/python/langchain/mcp>
- LangGraph / React streaming 文档：<https://docs.langchain.com/langgraph-platform/use-stream-react>
- MCP Streamable HTTP transport 规范：<https://modelcontextprotocol.io/specification/2025-06-18/basic/transports>
- MCP tools 规范：<https://modelcontextprotocol.io/specification/2025-06-18/server/tools>
- Dlubal RFEM Application API 文档：<https://apidocs.dlubal.com/source/rfem_application.html>

## 已确认的核心决策

采用“Runtime 优先 + RFEM 模块化同步推进”的方案。

1. 新建 `backend/app/mcp_runtime`，直接替换并删除旧 `backend/app/mcp_connectors` 与 `backend/app/mcp_extensions`，不保留兼容层。
2. 对外 API 使用产品化路径 `/api/mcp/connectors/...` 和 `/api/threads/{thread_id}/mcp`。
3. 第一版 runtime 支持 `local_http` 与 `remote_http`。RFEM 使用本地托管 Streamable HTTP；`stdio` 暂不作为一等能力。
4. RFEM connector 采用 profile + 工具级 override；所有高风险工具每次调用都必须审批。
5. RFEM MCP server 返回 FastMCP `ToolResult`，包含 human-readable content 与 `structured_content`。
6. RFEM 只允许一个 MCP server 控制一个 RFEM 软件连接。所有 RFEM API 调用全局串行，等待锁 15 秒后返回 `RFEM_BUSY`。
7. RFEM connector 手动启动；启动后自动 discovery，30 秒窗口内重试。
8. Dlubal API key 与 RFEM MCP 内部认证 token 统一由 `mcp_runtime` 管理。
9. RFEM server 第一版暴露 tools、resources、prompts。
10. RFEM skill 放入 `backend/skills/dlubal-rfem/SKILL.md`，按 profile 自动注入不同长度的使用规范。
11. 采用文件 + SQLite 混合存储：manifest 为文件，runtime/thread/audit 为 SQLite，secret 为 runtime secret store，日志写文件。
12. 测试策略采用后端单元测试 + FastMCP in-process 集成测试。

## 目标

- 建立可复用的 MCP runtime 层，服务未来多个软件 MCP。
- RFEM 作为第一个标准 adapter，实现本地进程启动、认证、discovery、profile、日志、审计和 LangGraph 动态工具接入。
- RFEM server 内部模块化，保留通用 CRUD，同时新增少量友好建模工具、基础计算/结果工具、resources、prompts。
- 前端通过 connector API 管理启动、日志、能力目录和 thread profile；`useStream` 继续负责 LangGraph run、tool lifecycle、interrupt 审批展示。
- 高风险 RFEM 操作严格审批、审计、结构化记录。

## 非目标

- 第一版不支持 `stdio` 作为一等 runtime。
- 第一版不做 RFEM 多 session、多 RFEM 实例并发或 thread 级模型租约。
- 第一版不把 `calculate_all` 等长耗时工具后台任务化；同步等待 RFEM 返回。
- 第一版不实现完整报告、导出、保存/打开模型工作流。
- 第一版不保留旧 `mcp_connectors` / `mcp_extensions` 的兼容 API。

## 总体架构

新增核心包：

```text
backend/app/mcp_runtime/
  __init__.py
  models.py
  manifest.py
  registry.py
  service.py
  adapters/
    base.py
    rfem.py
    remote_http.py
  process.py
  discovery.py
  catalog.py
  profiles.py
  thread_settings.py
  secrets.py
  audit.py
  logs.py
  tools.py
  manifests/
    rfem.yaml
```

职责边界：

- RFEM MCP server：负责作为标准 MCP server 暴露 RFEM tools/resources/prompts。
- `mcp_runtime`：负责 OpenDesign 如何发现、展示、授权、调用、审计这些 MCP 能力。
- LangGraph agent：只消费 `mcp_runtime` 解析后的 thread MCP snapshot 和动态工具。

对外 API：

```text
GET    /api/mcp/connectors
GET    /api/mcp/connectors/{id}
POST   /api/mcp/connectors/{id}/secrets
POST   /api/mcp/connectors/{id}/start
POST   /api/mcp/connectors/{id}/stop
POST   /api/mcp/connectors/{id}/restart
POST   /api/mcp/connectors/{id}/discover
GET    /api/mcp/connectors/{id}/capabilities
GET    /api/mcp/connectors/{id}/logs

GET    /api/threads/{thread_id}/mcp
PUT    /api/threads/{thread_id}/mcp
```

运行数据：

```text
.run/mcp-runtime/
  runtime.sqlite
  audit.sqlite
  secrets/
  logs/
    rfem/
      server.log
      runtime.log
```

## Runtime 模型

核心 manifest 模型：

```python
ConnectorManifest
  id: str
  display_name: str
  vendor: str
  runtime: RuntimeConfig
  auth: AuthConfig
  capabilities: CapabilityConfig
  profiles: dict[str, ProfileConfig]
  skill: SkillConfig | None
  display: dict
```

核心能力描述模型：

```python
CapabilityDescriptor
  type: tool | resource | prompt
  connector_id: str
  name: str
  canonical_name: str
  description: str
  input_schema: dict
  output_schema: dict
  annotations: dict
  risk_level: read | high
  requires_confirmation: bool
  enabled_by_default: bool
  disabled_by_default: bool
  profiles: list[str]
  display: dict
```

thread 设置模型：

```python
ThreadMcpSettings
  thread_id: str
  catalog_revision: str
  connectors: dict[str, ThreadConnectorSettings]

ThreadConnectorSettings
  enabled: bool
  profile: str
  enabled_tools: list[str]
  disabled_tools: list[str]
```

adapter 接口：

```python
class ConnectorAdapter(Protocol):
    def status(self, manifest, config) -> ConnectorStatus: ...
    def dependency_status(self, manifest, config) -> DependencyStatus: ...
    def build_client_config(self, manifest, config) -> dict: ...
    def start(self, manifest, config) -> ConnectorStatus: ...
    def stop(self, manifest, config) -> ConnectorStatus: ...
    def restart(self, manifest, config) -> ConnectorStatus: ...
    async def discover(self, manifest, config) -> DiscoveryResult: ...
    def write_secret(self, manifest, key, value) -> SecretStatus: ...
    def logs(self, manifest, lines: int) -> ConnectorLogs: ...
```

catalog revision 由 manifest version、discovered tools/resources/prompts、profile definitions、display/risk overrides 合并后计算 sha256 前 16 位。

风险推断优先级：

```text
manifest override
> MCP annotations/readOnlyHint/destructiveHint
> tool name heuristic
> 默认 high
```

## RFEM Adapter

`backend/app/mcp_runtime/manifests/rfem.yaml` 放声明式配置：display、runtime、profile、skill 注入层级、工具展示与风险 override。

`backend/app/mcp_runtime/adapters/rfem.py` 负责行为逻辑：

- 构造 `python -m app.integrations.dlubal.rfem_mcp_server` 启动命令。
- 注入 `RFEM_API_KEY`、`RFEM_API_KEY_NAME`、`RFEM_MCP_INTERNAL_TOKEN`。
- 绑定 `127.0.0.1:{port}/mcp`。
- 启动 RFEM MCP server 进程并写 `server.log` / `runtime.log`。
- 启动后 30 秒 discovery retry，间隔 1 秒。
- 生成 `langchain-mcp-adapters` HTTP client config，并自动携带认证 header。
- 检查 rfem-mcp venv python、`requirements-rfem.txt`、`dlubal.api`、`fastmcp`、RFEM executable path。

状态流转：

```text
stopped
-> starting
-> running_discovering
-> ready
```

discovery 失败：

```text
running_discovering
-> discovery_failed
```

进程保持运行，用户可手动重新 discovery 或 restart。

## RFEM MCP Server 模块化

RFEM server 继续放在：

```text
backend/app/integrations/dlubal/rfem_mcp_server
```

内部重构为：

```text
rfem_mcp_server/
  __init__.py
  __main__.py
  app_factory.py
  settings.py
  logging_config.py
  responses.py
  rfem/
    session.py
    locking.py
    schema_resolver.py
    object_codec.py
    application.py
  tools/
    lifecycle.py
    schemas.py
    objects.py
    modeling.py
    analysis.py
    script.py
  resources/
    status.py
    schemas.py
    model.py
  prompts/
    workflows.py
    safety.py
  security/
    auth.py
    script_sandbox.py
    rate_limit.py
```

`create_app(settings, application_cls=None)` 构建 FastMCP app，测试中可注入 fake RFEM application。

所有 RFEM API 调用通过一个全局锁串行执行。锁等待默认 15 秒，失败返回 `RFEM_BUSY`。RFEM session 内部持有单个 `Application` 连接，连接失效时自动重连。

RFEM 工具返回统一 `ToolResult`：

```python
ToolResult(
    content="已创建 2 个节点。",
    structured_content={
        "ok": True,
        "action": "create_nodes",
        "data": {"created": [1, 2]},
        "errors": [],
        "warnings": [],
    },
    meta={
        "connector_id": "rfem",
        "risk_level": "high",
    },
)
```

错误结构：

```python
ToolResult(
    content="RFEM 当前正在执行其他操作，请稍后重试。",
    structured_content={
        "ok": False,
        "action": "create_nodes",
        "error_code": "RFEM_BUSY",
        "errors": [
            {
                "code": "RFEM_BUSY",
                "message": "Could not acquire RFEM execution lock within 15 seconds."
            }
        ],
        "data": None,
    },
)
```

第一版错误码：

```text
RFEM_BUSY
RFEM_NOT_RUNNING
RFEM_API_UNAVAILABLE
RFEM_AUTH_FAILED
RFEM_SCHEMA_NOT_FOUND
RFEM_SCHEMA_VALIDATION_FAILED
RFEM_OBJECT_NOT_FOUND
RFEM_OPERATION_FAILED
RFEM_SCRIPT_REJECTED
RFEM_SCRIPT_TIMEOUT
RFEM_INTERNAL_ERROR
```

## RFEM 能力范围

第一版 tools：

```text
lifecycle:
  start_rfem
  health_check

schemas:
  list_dlubal_api_files
  get_pydantic_schema

generic objects:
  get_object_id_list
  get_object
  get_object_list
  create_object
  update_object
  delete_object
  create_object_list
  update_object_list
  delete_object_list

friendly modeling:
  create_material
  create_cross_section
  create_nodes
  create_lines
  create_members
  create_nodal_supports
  create_static_analysis_settings
  create_load_case
  create_member_loads

analysis/results:
  plausibility_check
  generate_mesh
  calculate_all
  has_results
  get_result_table

advanced:
  run_rfem_script
```

专用建模工具采用“友好字段 + `raw_overrides`”：

- 友好字段示例：`x/y/z`、`start_node/end_node`、`material_no`、`cross_section_no`、`member_nos`。
- `raw_overrides` 只允许 Dlubal schema 中真实存在的字段。
- `raw_overrides` 经过同一套 pydantic/protobuf 校验。
- `raw_overrides` 默认不能覆盖工具管理的核心字段，例如 `no`、核心引用字段，除非工具明确允许。
- 通用 CRUD 继续保留 `pathname + request` 的完整原始能力。

resources：

```text
rfem://status
rfem://schemas
rfem://schema/{path}
rfem://current-model
```

prompts：

```text
rfem_modeling_workflow
rfem_schema_first_workflow
rfem_safe_edit_checklist
rfem_script_generation_rules
```

schema resolver 使用进程内缓存：

- schema 文件列表缓存。
- pydantic JSON schema 缓存。
- resolved path 缓存。
- message class / pydantic class 缓存。
- `health_check` 暴露 cache size。

## Profiles 与 Skill

RFEM profiles 放在 runtime manifest 中。

```text
read_only
  health_check
  list_dlubal_api_files
  get_pydantic_schema
  get_object_id_list
  get_object
  get_object_list
  has_results
  get_result_table

model_editing
  包含 read_only
  start_rfem
  close_all_models
  create_model
  create/update/delete object
  create/update/delete object_list
  friendly modeling tools
  plausibility_check
  generate_mesh
  calculate_all

advanced_script
  包含 model_editing
  run_rfem_script
```

所有 `risk_level=high` 工具每次调用都必须 LangGraph interrupt 审批。只读工具免审批。`run_rfem_script` 在 catalog 中展示为默认禁用，必须启用 `advanced_script` 或通过工具 override 显式启用。

RFEM skill：

```text
backend/skills/dlubal-rfem/SKILL.md
```

按 profile 自动注入：

```text
read_only
  短摘要：schema-first、读对象、不要猜字段。

model_editing
  中等规则：先查 schema、写前读现状、批量建模规则、枚举/list 类型规范、写工具需审批。

advanced_script
  脚本安全规则：优先结构化工具，脚本仅 escape hatch，必须先说明计划，禁止危险代码路径。
```

完整 skill 仍可通过内置工具加载：

```text
load_skill("dlubal-rfem")
```

MCP prompts 与 skill 同源但职责不同：skill 约束 OpenDesign agent 行为，MCP prompts 是 MCP 协议中可发现的工作模板。

## LangGraph 与前端接入

thread MCP 设置进入 LangGraph state：

```json
{
  "mcp": {
    "catalog_revision": "abc123",
    "connectors": {
      "rfem": {
        "enabled": true,
        "profile": "model_editing",
        "status": "ready"
      }
    },
    "enabled_connectors": ["rfem"],
    "enabled_tools": [
      "mcp__rfem__health_check",
      "mcp__rfem__get_object",
      "mcp__rfem__create_nodes"
    ],
    "skill_injections": [
      {
        "name": "dlubal-rfem",
        "level": "medium"
      }
    ]
  }
}
```

`McpToolProvider` 改为从 `mcp_runtime` 获取 connector config 和 catalog，不再直接读取旧 `mcp.json`。

默认始终提供只读状态工具：

```text
mcp_list_connectors
mcp_get_connector_status
mcp_get_thread_settings
```

这些工具不启动/停止 connector，只帮助 agent 解释当前 MCP 环境。

如果 thread 启用了 RFEM profile，但 connector 未 ready：

- 注入 RFEM skill 摘要。
- 不暴露 RFEM MCP tools。
- agent 可通过只读状态工具说明需要用户启动或重新 discovery。

高风险审批流程：

```text
model emits high-risk MCP tool call
-> ToolHookRegistry detects requires_confirmation
-> LangGraph interrupt
-> frontend useStream displays approval card
-> user approve/reject/edit
-> resume run
-> execute MCP tool if approved
-> write audit record
```

审计字段：

```text
thread_id
run_id
connector_id
tool_name
canonical_name
profile
risk_level
approval_status
args_json
result_preview
status
error
duration_ms
created_at
```

后端以 thread settings store 为准，在 run 创建/更新前合并 MCP snapshot；前端负责保存配置，不需要每次手动拼 state。

## 分阶段迁移计划

### 阶段 1：建立 mcp_runtime 骨架

目标：

- 新增 `backend/app/mcp_runtime`。
- 新增 `/api/mcp/connectors` 与 `/api/threads/{thread_id}/mcp`。
- 实现 manifest loading、profile 解析、thread settings、secret store、audit/log store。
- 删除旧 `mcp_connectors` / `mcp_extensions` 的路由引用。

测试：

- manifest 加载 `rfem.yaml`。
- profile include/override 解析。
- thread settings 保存/读取。
- catalog revision 稳定变化。
- 只读 MCP 状态工具可用。
- 旧模块不再被 import。

### 阶段 2：RFEM MCP server 模块化

目标：

- 重构 `rfem_mcp_server` 内部目录。
- 保留现有通用 CRUD 工具。
- 新增 `ToolResult` 统一响应。
- 新增全局锁和 `RFEM_BUSY`。
- 新增 resources/prompts。
- 新增 schema resolver 缓存。
- 新增 friendly modeling tools。
- 新增基础分析/结果工具。
- `run_rfem_script` 默认禁用但可发现。

测试：

- `create_app(fake_application_cls)`。
- FastMCP tools/resources/prompts discovery。
- `ToolResult.structured_content`。
- schema cache hit。
- friendly fields 到 Dlubal request 的映射。
- `raw_overrides` validation。
- RFEM lock busy behavior。
- script tool gating。

### 阶段 3：RFEM adapter 与 discovery 接入

目标：

- 实现 `mcp_runtime.adapters.rfem`。
- 启动/停止/restart RFEM MCP server。
- 写 `server.log` / `runtime.log`。
- 启动后 30 秒 discovery retry。
- 合并 discovered capabilities、profiles、risk、display。
- 生成 `langchain-mcp-adapters` client config。

测试：

- RFEM adapter command/env/header 正确。
- process manager mock。
- discovery retry 成功/失败状态。
- tools/resources/prompts catalog merge。
- `run_rfem_script` catalog disabled。
- profile 到 enabled_tools 输出正确。
- logs API 返回最近 N 行。

### 阶段 4：LangGraph 动态工具、审批、审计接入

目标：

- `McpToolProvider` 使用 `mcp_runtime` catalog。
- `build_system_messages` 自动注入 RFEM skill 摘要。
- 高风险 MCP 工具进入现有 interrupt 审批。
- MCP audit 记录 profile、risk、approval、result。
- 前端 API 路径更新到 `/api/mcp/connectors` 与 `/api/threads/{id}/mcp`。

测试：

- `state.mcp` 到动态工具过滤。
- connector 未 ready 时注入 skill 但不暴露 RFEM tools。
- ready + profile 时暴露正确工具。
- high risk 工具 `requires_confirmation=True`。
- 审批通过后审计完成。
- 只读状态工具无需审批。

## Spec 自检

- 无未决 `TBD` 项。所有已讨论的核心选择均已落入设计。
- 架构边界一致：RFEM server 暴露 MCP 能力，`mcp_runtime` 管 OpenDesign 运行时语义，LangGraph 消费 snapshot 和 catalog。
- 范围适合单个实施计划：虽然是破坏式重构，但已按 4 个阶段拆解，每阶段有测试闭环。
- 已明确非目标，避免第一版扩展到 stdio、多 RFEM 并发、后台任务、完整报告导出等范围。
- 已明确旧模块直接删除，不保留兼容层。
