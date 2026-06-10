# 配置参考

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-05
Review Due: 2026-06-15
Scope: cross-cutting

## 1. Agent Server 启动配置

推荐从仓库根目录启动：

```powershell
npm run agent:dev
```

脚本当前做三件事：

1. 执行 `npm run agent:check`，确认 v2 event streaming runtime 能力存在。
2. 设置环境变量：
   - `FF_V2_EVENT_STREAMING=true`
   - `PYTHONUTF8=1`
   - `PYTHONIOENCODING=utf-8`
3. 启动：
   - `backend\.venv\Scripts\langgraph.exe dev --no-reload --no-browser --host 127.0.0.1 --port 2024 --config langgraph.json`

手动启动时需等价设置。

## 2. LangGraph 配置

配置文件：[langgraph.json](../../langgraph.json)

关键字段：

- `graphs.agent`：`./backend/app/agent/graph.py:make_graph`
- `http.app`：`./backend/main.py:app`
- `env`：`./backend/.env`
- `python_version`：`3.11`
- `http.cors.allow_origins`：允许 `http://localhost:1420` 与 `http://127.0.0.1:1420`

## 3. 后端环境变量

后端环境由 `backend/.env` 和进程环境提供，读取入口为 [backend/app/runtime/config.py](../../backend/app/runtime/config.py)。

### 3.1 模型

- `DEFAULT_MODEL`
  - 默认：`mock:assistant`
  - 格式：`provider:model`
  - 支持：`openai:<model>`、`deepseek:<model>`、`mock:assistant`
- `OPENAI_API_KEY`
- `DEEPSEEK_API_KEY`

### 3.2 模型策略

- `MODEL_POLICY_JSON`
  - JSON object。
  - 支持字段：`default_model`、`complex_model`、`fallback_models`、`complexity`、`model_params`。
  - `complexity.input_chars_threshold` 默认 120。
- `MODEL_AUTO_FALLBACK`
  - 默认：`false`
  - 为 true 时，`candidate_model_names(...)` 会按 `fallback_models` 尝试回退。
- `MODEL_RETRY_MAX_RETRIES`
- `MODEL_RETRY_INITIAL_DELAY_SECONDS`
- `MODEL_RETRY_BACKOFF_FACTOR`
- `MODEL_RETRY_MAX_DELAY_SECONDS`
  - 用于模型瞬态错误重试；运行时会优先尊重 provider `Retry-After`，否则使用指数退避 + jitter。
- `CONTEXT_POLICY_JSON`
  - JSON object。
  - 控制 context compaction 阈值、tool result 落盘目录、transcript 目录和 reactive compact 次数。
  - 默认 tool result 目录：`.langgraph_api/context/tool-results`。
  - 默认 transcript 目录：`.langgraph_api/context/transcripts`。

示例：

```json
{
  "max_messages": 50,
  "keep_head_messages": 3,
  "tool_result_budget_chars": 200000,
  "large_tool_result_threshold_chars": 30000,
  "persisted_preview_chars": 2000,
  "keep_recent_tool_results": 3,
  "compact_tool_result_min_chars": 120,
  "reactive_tail_messages": 5,
  "max_reactive_compactions": 1,
  "auto_compact_chars": 120000
}
```

### 3.3 LangGraph 持久化

- `LANGGRAPH_CHECKPOINT_DB`
  - 默认：`.langgraph_api/opendesign-checkpoints.sqlite`
  - 用于 thread graph state。
- `LANGGRAPH_MEMORY_STORE_DB`
  - 默认：`.langgraph_api/opendesign-memory.sqlite`
  - 用于结构化长期记忆 Store，按 `context.user_id` 保存 `user`、`feedback`、`project`、`reference` 记录。
- `OPENDESIGN_ADMIN_DB`
  - 默认：`.langgraph_api/opendesign-admin.sqlite`
  - 用于知识来源、索引任务、thread capabilities 和工具审计表。
- `OPENDESIGN_TASK_SYSTEM_DB`
  - 默认：`.langgraph_api/opendesign-tasks.sqlite`
  - 用于 Persistent Task System 的 `agent_tasks` 表，保存跨会话任务、owner 与 `blocked_by` 依赖。
- `OPENDESIGN_BACKGROUND_TASK_DB`
  - 默认：`.langgraph_api/opendesign-background-tasks.sqlite`
  - 用于后台任务 runtime 的 `background_tasks` 表，保存 `task(run_in_background=true)` 的运行状态、完成输出和通知消费状态。
- `OPENDESIGN_TEAM_DB`
  - 默认：`.langgraph_api/opendesign-teams.sqlite`
  - 用于 Agent Teams runtime 的 `team_members`、`team_messages` 与 `team_protocol_requests` 表，保存队友注册、消息、inbox 消费状态和请求-响应协议状态。

### 3.4 Skill loading

- `OPENDESIGN_SKILLS_DIR`
  - 默认：`backend/skills`
  - 用于后端运行时 skill catalog 与 `load_skill`。
  - 可使用绝对路径，或相对 `backend/` 的路径。
  - 必须解析到 `backend/` 内部；不允许指向用户目录、仓库根部开发助手 skills 或外部路径。

### 3.5 Dlubal 知识库

- `DLUBAL_KNOWLEDGE_ROOT`
  - 默认：`D:\AI\Dlubal\知识库合集`
  - `POST /api/admin/knowledge/sources/scan` 的扫描根目录。
- `DLUBAL_VECTORSTORE_PATH`
  - 默认：`.langgraph_api/knowledge/dlubal`
  - Chroma persist directory。
- `DLUBAL_EMBEDDING_MODEL`
  - 默认：`text-embedding-3-large`
  - 由 `OpenAIEmbeddings` 使用。

### 3.6 Web Search

- `TAVILY_API_KEY`
  - 缺失或为 `YOUR_TAVILY_API_KEY` 时，`build_web_search_tools()` 返回空列表。
  - 即使配置了 key，也只有 thread 开启 `web_search_enabled` 且本轮有 web/search/latest/source intent 时才暴露给模型。

### 3.7 MCP Servers

- `backend/mcp.json`
  - MCP server 配置唯一文件入口；不会自动注入任何 RFEM/RSTAB 默认 server。
  - 支持 `mcpServers` 顶层结构，也兼容直接 server map。
- `backend/mcp.example.json`
  - 配置模板。

MCP server 支持控制字段：

- `enabled`
- `retries`
- `timeout_seconds`
- `backoff_seconds`
- `tool`
- `tool_args`
- `default_args`

这些字段不会传给 `MultiServerMCPClient`；其他非空字段作为 MCP client server config。

示例：

```json
{
  "mcpServers": {
    "docs": {
      "transport": "http",
      "url": "http://127.0.0.1:18000/mcp",
      "enabled": false,
      "retries": 2,
      "timeout_seconds": 20.0,
      "backoff_seconds": 0.2
    }
  }
}
```

### 3.8 MCP Runtime Paths

新的 connector runtime 使用 `backend/app/mcp_runtime`，不再依赖旧版 connector/extension 模块。默认运行时目录位于仓库根目录 `.run/mcp-runtime`：

- Runtime DB：`.run/mcp-runtime/runtime.sqlite`
  - 保存 thread 级 MCP connector/profile/tool 设置。
- Audit DB：`.run/mcp-runtime/audit.sqlite`
  - 保存 MCP 工具调用开始、成功、失败、参数摘要、审批状态和耗时。
- Secrets：`.run/mcp-runtime/secrets`
  - 按 connector/key 分文件保存本机 secret，响应和审计中只返回 masked value。
- Logs：`.run/mcp-runtime/logs/{connector_id}/server.log` 和 `runtime.log`
  - 本地 HTTP connector 进程输出和 runtime 事件日志。

当前前端使用：

- `GET /api/mcp/connectors`
- `GET /api/mcp/connectors/{connector_id}/capabilities`
- `POST /api/mcp/connectors/{connector_id}/start`
- `POST /api/mcp/connectors/{connector_id}/stop`
- `POST /api/mcp/connectors/{connector_id}/discover`
- `GET /api/mcp/connectors/{connector_id}/logs`
- `GET /api/threads/{thread_id}/mcp`
- `PUT /api/threads/{thread_id}/mcp`

### 3.9 RFEM Connector Secrets

RFEM connector 把 Dlubal API key 写入 MCP Runtime secret store，key 名为 `dlubal_api_key`。启动 RFEM FastMCP 进程时，runtime 会生成或读取 `internal_token`，并向进程环境注入：

- `RFEM_API_KEY`
- `RFEM_API_KEY_NAME`
- `RFEM_MCP_INTERNAL_TOKEN`

Agent 侧访问 RFEM MCP server 时使用内部 bearer token；前端和模型不会直接看到 Dlubal API key。RFEM 当前按“一个 RFEM 软件实例对应一个 MCP 控制连接”设计，服务端用全局 lock 串行化 RFEM API 调用，不做并发控制同一个 RFEM 实例。

## 4. 前端环境变量

- `VITE_LANGGRAPH_API_URL`
  - 默认：`http://127.0.0.1:2024`
- `VITE_LANGGRAPH_ASSISTANT_ID`
  - 默认：`agent`
- `VITE_LANGGRAPH_USER_ID`
  - 默认：`local-user`
  - 提交时进入 `context.user_id`，用于长期记忆命名空间。
- `VITE_OPENDESIGN_ADMIN_API_URL`
  - 可选，用于覆盖 admin API base URL。
  - 缺省时使用 `VITE_LANGGRAPH_API_URL`。

旧配置不再作为主链路：

- `VITE_CHAT_API_KEY`
- `VITE_CHAT_TENANT_ID`
- `VITE_CHAT_CLIENT_ID`
- `VITE_CHAT_USER_ID`

## 5. 依赖版本约束

当前 v2 event streaming 栈：

- `@langchain/react==1.0.4`
- `langgraph-api==0.9.0rc1`
- `langgraph>=1.2.0,<1.3.0`
- `langchain>=1.3.1,<1.4.0`
- `langchain-core>=1.4.0,<2.0.0`
- `langgraph-checkpoint-sqlite>=3.0.0`
- `langgraph-cli==0.4.26`
- `langgraph-runtime-inmem==0.29.0.dev3`（由 `agent:deps` no-deps 覆盖）
- `langgraph-sdk==0.3.14`

不要安装 `langgraph-cli[inmem]`，该 extra 会强制 `langgraph-api<0.9.0`。

## 6. 变更规则

1. 新增配置必须补充默认值、作用范围和风险。
2. 配置变更必须更新 runbook 和 tutorial。
3. 涉及 v2 event streaming 的依赖升级，必须验证 `/docs` 中存在 `/stream/events` 与 `/commands`。
4. 涉及工具暴露或权限的变更，必须更新 AI 策略与评测标准。
5. 涉及 Dlubal 索引的变更，必须验证 `/api/admin/knowledge/status` 与 `search_dlubal_knowledge`。

## 7. 回滚原则

- 回滚 Agent Server 协议时必须同时回滚前端 `@langchain/react` 接入方式。
- 回滚 Tool Registry 或 capability flags 时必须同步修改 `ChatLayout` 输入状态。
- 回滚 Dlubal RAG 时必须保留普通 agent/tool loop 可用。
