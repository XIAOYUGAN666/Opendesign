# 配置参考

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-05-20
Review Due: 2026-06-15
Scope: cross-cutting

## 1. Agent Server 启动配置

本地推荐通过仓库根目录脚本启动：

```powershell
npm run agent:dev
```

该脚本设置：

- `FF_V2_EVENT_STREAMING=true`：开启 Agent Server v2 event streaming endpoints。
- `PYTHONUTF8=1`：强制 Python 默认 UTF-8，避免 Windows GBK 解码 RC 包资源失败。
- `PYTHONIOENCODING=utf-8`：确保控制台输出为 UTF-8。

手动启动时需等价设置：

```powershell
$env:FF_V2_EVENT_STREAMING = "true"
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"
langgraph dev --no-browser --host 127.0.0.1 --port 2024 --config langgraph.json
```

## 2. LangGraph 配置

配置文件：[langgraph.json](../../langgraph.json)

关键字段：

- `graphs.agent`：`./backend/app/agent/graph.py:make_graph`
- `env`：`./backend/.env`
- `python_version`：`3.11`
- `http.cors.allow_origins`：允许 `http://localhost:1420` 与 `http://127.0.0.1:1420`

## 3. 后端关键配置（backend/.env）

### 模型与路由

- `DEFAULT_MODEL`：默认模型标识，默认 `mock:assistant`。
- `LANGGRAPH_CHECKPOINT_DB`：LangGraph SQLite checkpoint 文件路径，默认 `.langgraph_api/opendesign-checkpoints.sqlite`。
- `LANGGRAPH_MEMORY_STORE_DB`：LangGraph SQLite Store 文件路径，默认 `.langgraph_api/opendesign-memory.sqlite`。
- `MODEL_POLICY_JSON`：模型策略 JSON，支持 `complex_model`、`fallback_models`、`complexity` 与 `model_params`。
- `MODEL_AUTO_FALLBACK`：是否启用图节点内的自动模型回退；默认关闭。
- `MODEL_RETRY_MAX_RETRIES`
- `MODEL_RETRY_INITIAL_DELAY_SECONDS`
- `MODEL_RETRY_BACKOFF_FACTOR`
- `MODEL_RETRY_MAX_DELAY_SECONDS`

模型供应商密钥：

- `OPENAI_API_KEY`
- `DEEPSEEK_API_KEY`

模型标识使用 `provider:model`，当前支持：

- `openai:<model>`
- `deepseek:<model>`
- `mock:assistant`

### MCP 工具

- `backend/mcp.json`：唯一 MCP 配置文件，支持 `mcpServers` 顶层结构、`stdio` 与 `http` transport。
- `backend/mcp.example.json`：MCP 配置模板；复制为 `backend/mcp.json` 后填写真实工具服务信息。

MCP 配置不再从环境变量或仓库根目录读取。若 `backend/mcp.json` 不存在，后端会按无 MCP 工具启动。

`backend/mcp.json` 示例：

```json
{
  "mcpServers": {
    "web_research": {
      "transport": "http",
      "url": "https://mcp.tavily.com/mcp/?tavilyApiKey=YOUR_TAVILY_API_KEY",
      "tool": "tavily_search"
    },
    "local_docs": {
      "command": "python",
      "args": ["server.py"]
    }
  }
}
```

## 4. 前端关键配置（VITE_）

- `VITE_LANGGRAPH_API_URL`：Agent Server URL，默认 `http://127.0.0.1:2024`。
- `VITE_LANGGRAPH_ASSISTANT_ID`：Assistant/graph id，默认 `agent`。
- `VITE_LANGGRAPH_USER_ID`：本地用户 id，默认 `local-user`，用于后端长期记忆命名空间。

旧配置不再作为当前前端主链路使用：

- `VITE_CHAT_API_KEY`
- `VITE_CHAT_TENANT_ID`
- `VITE_CHAT_CLIENT_ID`
- `VITE_CHAT_USER_ID`

## 5. 依赖版本约束

当前 v2 event streaming 栈：

- `@langchain/react==1.0.4`
- `langgraph-api==0.9.0rc1`
- `langgraph>=1.2.0`
- `langchain-core>=1.4.0`
- `langgraph-checkpoint-sqlite>=3.0.0`
- `langgraph-cli==0.4.26`
- `langgraph-runtime-inmem==0.29.0.dev3`
- `langgraph-sdk==0.3.14`

注意：`langgraph-cli[inmem]==0.4.26` 会强制 `langgraph-api<0.9.0`，不能用于当前 v2 栈。

## 6. 变更规则

1. 新增配置必须补充默认值与风险说明。
2. 配置变更必须更新运行手册与回滚说明。
3. 涉及 RC 依赖升级时，必须验证 `/docs` 中存在 `/stream/events` 与 `/commands`。
4. 影响前端协议的变更必须做浏览器烟测，确认请求路径。

## 7. 回滚原则

- 若要回滚到 stable Agent Server，需要同时回滚 `@langchain/react` 到兼容 stable 的版本，并移除 v2 endpoints 依赖。
- 不允许只回滚后端或只回滚前端，否则会再次出现 `/stream/events` 404。

