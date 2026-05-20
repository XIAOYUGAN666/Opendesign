# Tutorial: 本地 LangGraph Agent Server 快速上手

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-05-19
Review Due: 2026-06-15
Scope: cross-cutting

## 1. 前置条件

- Windows 10/11
- Node.js 20+（`@langchain/react` v1 依赖链要求 Node 20）
- Python 3.11+

## 2. 目标结果

完成本地最小闭环：

1. LangGraph Agent Server 在 `127.0.0.1:2024` 启动。
2. Agent Server `/docs` 可访问，并暴露 v2 event streaming endpoints。
3. 前端在 `127.0.0.1:1420` 启动。
4. 前端提交消息后，浏览器网络面板出现：
   - `POST /threads/{thread_id}/commands`
   - `POST /threads/{thread_id}/stream/events`

## 3. 一次性安装

在仓库根目录执行：

```powershell
npm install
```

安装 Python 依赖：

```powershell
npm run agent:deps
```

说明：当前使用 `langgraph-api==0.9.0rc1` 和 v2 event streaming。`agent:deps` 会先安装 `backend\requirements.txt`，再用 no-deps 覆盖到包含 `join_event_streaming` 的 `langgraph-runtime-inmem==0.29.0.dev3`。

## 4. 配置后端环境

在 `backend` 目录创建 `.env`。最小可运行配置可以使用 mock 模型：

```env
DEFAULT_MODEL=mock:assistant
MODEL_POLICY_JSON={}
MODEL_AUTO_FALLBACK=false
```

使用真实模型时配置：

```env
OPENAI_API_KEY=你的真实 OpenAI Key
DEFAULT_MODEL=openai:gpt-5.4-mini
MODEL_POLICY_JSON={}
MODEL_AUTO_FALLBACK=false
```

如需 DeepSeek：

```env
DEEPSEEK_API_KEY=你的真实 DeepSeek Key
DEFAULT_MODEL=deepseek:<model-name>
```

如需启用 MCP 工具，复制 `backend/mcp.example.json` 为 `backend/mcp.json`，并在该文件中填写真实工具服务配置。

## 5. 启动 Agent Server

在仓库根目录执行：

```powershell
npm run agent:dev
```

该脚本会设置：

- `FF_V2_EVENT_STREAMING=true`
- `PYTHONUTF8=1`
- `PYTHONIOENCODING=utf-8`
- `--no-reload`，避免 LangGraph dev server 监听 `.langgraph_api` 运行态文件后反复热重载

启动后访问：

- API 文档：http://127.0.0.1:2024/docs

在 `/docs` 或 `openapi.json` 中确认存在：

- `POST /threads/{thread_id}/stream/events`
- `POST /threads/{thread_id}/commands`

## 6. 启动前端

另开一个终端，在仓库根目录执行：

```powershell
npm run dev
```

该脚本会固定启动 Vite 到 `127.0.0.1:1420`。

前端默认配置：

- `VITE_LANGGRAPH_API_URL=http://127.0.0.1:2024`
- `VITE_LANGGRAPH_ASSISTANT_ID=agent`

## 7. 前端验证

1. 打开 `http://127.0.0.1:1420/`。
2. 输入：`只回复 OK`。
3. 打开浏览器网络面板，确认请求包含：
   - `POST http://127.0.0.1:2024/threads/.../commands`
   - `POST http://127.0.0.1:2024/threads/.../stream/events`
4. 确认状态码为 200。

## 8. CLI 验证

```powershell
langgraph validate --config langgraph.json
```

前端构建与测试：

```powershell
npm run build
npm run test
```

后端测试：

```powershell
python -m pytest backend\tests
```

## 9. 常见误区

1. 不要访问 `http://127.0.0.1:2024/docs` 当作聊天前端。

`/docs` 是 Agent Server API 文档；聊天前端是 `http://127.0.0.1:1420/`。

2. 不要给 `npm run dev` 追加 host 参数。

正确命令是：

```powershell
npm run dev
```

错误命令示例：

```powershell
npm run dev --host 127.0.0.1
npm run dev -- --host 127.0.0.1
npm run dev -- 127.0.0.1
```

如果 Vite 显示 `5173`、提示 `Could not auto-determine entry point`，或浏览器白屏，优先检查这里。正确输出应显示 `http://127.0.0.1:1420/`。

3. 不要改回 `langgraph-cli[inmem]`。

该 extra 会导致 `langgraph-api<0.9.0`，前端 v2 client 会请求后端不存在的 `/stream/events` 和 `/commands`。

4. 不要只升级前端或只升级后端。

v2 event streaming 必须前后端协议栈一起升级。

## 10. 相关文档

- 故障排查：`../runbooks/local-runtime-troubleshooting.md`
- 配置参考：`../reference/configuration.md`
- API 参考：`../reference/api-chat-runtime.md`
- v2 streaming ADR：`../decisions/20260519-006-langgraph-agent-server-v2-streaming.md`

