# 配置参考

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-03-30
Review Due: 2026-04-15
Scope: cross-cutting

## 1. 后端关键配置（.env）

### 鉴权与租户

- `CHAT_API_KEY`：服务接口鉴权密钥
- `CHAT_ALLOWED_TENANT`：允许的租户标识
- `CHAT_ALLOWED_CLIENT`：允许的客户端标识
- `CHAT_QPS_LIMIT_TENANT`：租户维度每秒请求上限
- `CHAT_QPS_LIMIT_CLIENT`：客户端维度每秒请求上限

### 模型与路由

- `OPENAI_API_KEY` / `DEEPSEEK_API_KEY`：模型供应商密钥，只在后端运行环境注入，不能写入前端资产或仓库。
- `DEFAULT_MODEL`：默认模型标识
- `MODEL_POLICY_JSON`：模型策略 JSON，支持 `complex_model`、`fallback_models`、`complexity` 与 `model_params`
- `MODEL_AUTO_FALLBACK`：是否启用 LangChain `ModelFallbackMiddleware` 自动模型回退；生产默认关闭
- `AGENT_STRUCTURED_OUTPUT_ENABLED`：是否启用 LangChain `response_format` 结构化输出

### Chat Runtime（Spec 005）

- `CHAT_RUN_INLINE`：chat v1 运行是否内联执行（`1` 内联，`0` 异步任务）
- `MCP_SERVERS_JSON`：MCP 服务 JSON；包含 server 条目时优先级最高，适合部署平台注入配置；空值或 `{}` 会继续读取 `mcp.json`
- `MCP_CONFIG_PATH`：可选 MCP 配置文件路径；未设置时依次查找 `backend/mcp.json` 与仓库根目录 `mcp.json`
- `mcp.json`：推荐的本地 MCP 配置文件，支持 `mcpServers` 顶层结构、`${ENV_VAR}` 环境变量占位符、`stdio` 与 `http` transport
- `EVENT_STREAM_WINDOW_SIZE`：chat 事件窗口大小（默认 300）

MCP 配置优先级：

1. 包含 server 条目的 `MCP_SERVERS_JSON`
2. `MCP_CONFIG_PATH` 指向的文件，或默认 `backend/mcp.json` / `mcp.json`

`mcp.json` 示例：

```json
{
  "mcpServers": {
    "web_research": {
      "transport": "http",
      "url": "https://mcp.tavily.com/mcp/?tavilyApiKey=${TAVILY_API_KEY}",
      "tool": "tavily_search"
    },
    "local_docs": {
      "command": "python",
      "args": ["server.py"]
    }
  }
}
```

### 超时相关

- `OPENAI_TIMEOUT_SECONDS`
- `OPENAI_COMPLEX_TIMEOUT_SECONDS`
- `OPENAI_GPT5_MIN_TIMEOUT_SECONDS`
- `DEEPSEEK_TIMEOUT_SECONDS`
- `MODEL_RETRY_MAX_RETRIES`
- `MODEL_RETRY_INITIAL_DELAY_SECONDS`
- `MODEL_RETRY_BACKOFF_FACTOR`
- `MODEL_RETRY_MAX_DELAY_SECONDS`

### 状态与检查点持久化

- `RUN_STATE_BACKEND`：`memory` 或 `sqlite`
- `RUN_STATE_SQLITE_PATH`：运行态 sqlite 路径
- `CHECKPOINTER_BACKEND`：LangGraph checkpointer 后端（`memory` 或 `sqlite`）
- `CHECKPOINTER_SQLITE_PATH`：checkpointer sqlite 路径
- `THREAD_CHECKPOINT_BACKEND`：thread 维度 checkpoint 仓储后端
- `THREAD_CHECKPOINT_SQLITE_PATH`：thread checkpoint sqlite 路径
- `AUDIT_BACKEND`：审计存储后端（`memory` 或 `sqlite`）
- `AUDIT_SQLITE_PATH`：审计 sqlite 路径

### 附件策略

- `ATTACHMENT_DYNAMIC_CLIP_ENABLED`
- `ATTACHMENT_SCAN_REQUIRED`
- `ATTACHMENT_CLIP_MAX_INPUT_CHARS`
- `ATTACHMENT_CLIP_MAX_FILE_BYTES`

## 2. 前端关键配置（VITE_）

- `VITE_CHAT_API_KEY`
- `VITE_CHAT_TENANT_ID`
- `VITE_CHAT_CLIENT_ID`
- `VITE_CHAT_USER_ID`

用于本地开发时覆盖默认请求头。

## 3. 变更规则

1. 新增配置必须补充默认值与风险说明。
2. 配置变更必须更新运行手册与回滚说明。
3. 涉及生产风险的配置应先灰度验证。
4. 影响新会话配置生效范围的变更需记录配置版本与审计轨迹。

## 4. 回滚原则

- 出现明显故障时，优先回滚最近配置改动。
- 回滚后执行健康检查与关键路径验证。
