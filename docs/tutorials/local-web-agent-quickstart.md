# Tutorial: 本地 LangGraph Agent Server 快速上手

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-05
Review Due: 2026-06-15
Scope: cross-cutting

## 1. 前置条件

- Windows 10/11
- Node.js 20+
- Python 3.11+
- 已创建 `backend/.venv`

## 2. 目标结果

完成本地最小闭环：

1. LangGraph Agent Server 在 `127.0.0.1:2024` 启动。
2. Agent Server `/docs` 可访问，并暴露 v2 event streaming endpoints。
3. 前端在 `127.0.0.1:1420` 启动。
4. 聊天页可提交消息。
5. 管理页可查看知识库状态。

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

使用 OpenAI：

```env
OPENAI_API_KEY=你的真实 OpenAI Key
DEFAULT_MODEL=openai:<model-name>
MODEL_POLICY_JSON={}
MODEL_AUTO_FALLBACK=false
```

使用 DeepSeek：

```env
DEEPSEEK_API_KEY=你的真实 DeepSeek Key
DEFAULT_MODEL=deepseek:<model-name>
```

如需 Dlubal 知识库：

```env
OPENAI_API_KEY=你的真实 OpenAI Key
DLUBAL_KNOWLEDGE_ROOT=D:\AI\Dlubal\知识库合集
DLUBAL_EMBEDDING_MODEL=text-embedding-3-large
```

如需 MCP tools，复制：

```powershell
Copy-Item backend\mcp.example.json backend\mcp.json
```

然后按本机 MCP server 修改 `backend/mcp.json`。OpenDesign 不再自动注入 RFEM/RSTAB 默认 server。

## 5. 启动 Agent Server

在仓库根目录执行：

```powershell
npm run agent:dev
```

该脚本会设置：

- `FF_V2_EVENT_STREAMING=true`
- `PYTHONUTF8=1`
- `PYTHONIOENCODING=utf-8`
- `--no-reload`

启动后访问：

- API 文档：http://127.0.0.1:2024/docs
- 健康检查：http://127.0.0.1:2024/health

在 `/docs` 或 `openapi.json` 中确认存在：

- `POST /threads/{thread_id}/stream/events`
- `POST /threads/{thread_id}/commands`
- `GET /api/admin/knowledge/status`
- `PUT /api/threads/{thread_id}/capabilities`

## 6. 启动前端

另开一个终端，在仓库根目录执行：

```powershell
npm run dev
```

该脚本会固定启动 Vite 到 `127.0.0.1:1420`。

前端默认配置：

- `VITE_LANGGRAPH_API_URL=http://127.0.0.1:2024`
- `VITE_LANGGRAPH_ASSISTANT_ID=agent`
- `VITE_LANGGRAPH_USER_ID=local-user`

## 7. 聊天验证

1. 打开 `http://127.0.0.1:1420/`。
2. 输入：`只回复 OK`。
3. 打开浏览器网络面板，确认请求包含：
   - `POST http://127.0.0.1:2024/threads/.../commands`
   - `POST http://127.0.0.1:2024/threads/.../stream/events`
4. 确认状态码为 200。
5. 点击“新聊天”，确认 thread id 变化。
6. 点击历史会话刷新，确认不会报错。

## 8. Dlubal 知识库验证

1. 在浏览器控制台设置 admin role：

```js
localStorage.setItem("app_role", "admin");
location.href = "/admin/knowledge";
```

2. 在 `/admin/knowledge` 添加 PDF、URL、目录或 `.txt` 链接清单。
3. 点击“重建索引”。
4. 等 `GET /api/admin/knowledge/status` 返回 `ready`。
5. 回到 `/`，启用“Dlubal 知识库”。
6. 提问包含 `RFEM`、`RSTAB` 或 `Dlubal` 的问题。
7. 右侧 tool timeline 应显示 `search_dlubal_knowledge`，并在结果中展示 sources。

## 9. MCP 验证

1. 确认 `backend/mcp.json` 中已配置目标 server。
2. 启动对应外部 MCP server。
3. 回到聊天页，请求 agent 先调用 `mcp_connect` 连接该 server。
4. 连接后，动态发现的工具会以 `mcp__server__tool` 形式暴露给模型。
5. 读操作应直接执行；高风险操作应出现“工具调用确认”卡片。

## 10. CLI 验证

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
backend\.venv\Scripts\python.exe -m pytest backend -q
```

## 11. 常见误区

1. 不要访问 `http://127.0.0.1:2024/docs` 当作聊天前端。

`/docs` 是 API 文档；聊天前端是 `http://127.0.0.1:1420/`。

2. 不要给 `npm run dev` 追加 host 参数。

正确命令是：

```powershell
npm run dev
```

3. 不要改回 `langgraph-cli[inmem]`。

该 extra 会导致 `langgraph-api<0.9.0`。

4. Dlubal 开关不是“只要点击就可用”。

它依赖 admin 知识库状态 `ready`。

5. 高风险工具不是普通 tool call。

它会触发 LangGraph interrupt，需要前端批准或拒绝。

## 12. 相关文档

- 故障排查：`../runbooks/local-runtime-troubleshooting.md`
- 配置参考：`../reference/configuration.md`
- API 参考：`../reference/api-chat-runtime.md`
- 后端架构：`../architecture/backend.md`
