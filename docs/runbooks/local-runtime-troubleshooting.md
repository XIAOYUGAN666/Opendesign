# Runbook: 本地 LangGraph Agent Server 排障

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-01
Review Due: 2026-06-15
Scope: cross-cutting

## 1. 触发条件

本地开发中出现 Agent Server 启动失败、前端无法提交、streaming 不生效、Dlubal 知识库不可用、RFEM MCP 不可用、404 或端口冲突。

## 2. 影响范围

- 前端无法连接 Agent Server。
- `useStream` 无法创建 thread 或启动 run。
- 消息不流式更新。
- 工具调用状态无法显示。
- Dlubal 开关无法启用。
- RFEM 工具调用无法加载或审批无法继续。
- Admin workbench 无法加载知识库/MCP 状态。

## 3. 快速诊断

1. Agent Server 文档页：`http://127.0.0.1:2024/docs`
2. 前端页面：`http://127.0.0.1:1420/`
3. 管理入口：`http://127.0.0.1:1420/admin`
4. 确认 `openapi.json` 中存在：
   - `/threads/{thread_id}/stream/events`
   - `/threads/{thread_id}/commands`
   - `/api/admin/knowledge/status`
   - `/api/threads/{thread_id}/capabilities`
5. 浏览器网络面板确认聊天请求路径是：
   - `POST /threads/.../commands`
   - `POST /threads/.../stream/events`

## 4. 常见问题与处理

### 4.1 `/stream/events` 或 `/commands` 返回 404

原因：前端是 `@langchain/react` v1 v2-native client，但后端没有启用 v2 event streaming，或后端 runtime 版本不匹配。

处理：

```powershell
npm run agent:deps
npm run agent:dev
```

确认：

```powershell
backend\.venv\Scripts\python.exe -m pip show langgraph-api
npm run agent:check
```

### 4.2 pip 安装依赖冲突

典型错误：

```text
Cannot install langgraph-api==0.9.0rc1 and langgraph-cli[inmem]==0.4.26
```

原因：`langgraph-cli[inmem]==0.4.26` 依赖 `langgraph-api<0.9.0`。

处理：不要安装 `langgraph-cli[inmem]`，使用项目脚本：

```powershell
npm run agent:deps
```

`agent:deps` 会先安装 `backend/requirements.txt`，再用 no-deps 覆盖到 `langgraph-runtime-inmem==0.29.0.dev3`。

### 4.3 Windows 启动时报 GBK 解码错误

典型错误：

```text
UnicodeDecodeError: 'gbk' codec can't decode byte ...
```

处理：使用 `npm run agent:dev`，或手动设置：

```powershell
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"
```

### 4.4 端口冲突

检查端口：

```powershell
Get-NetTCPConnection -LocalPort 2024 -State Listen
Get-NetTCPConnection -LocalPort 1420 -State Listen
```

结束占用进程：

```powershell
Stop-Process -Id <PID> -Force
```

然后重新启动：

```powershell
npm run agent:dev
npm run dev
```

### 4.5 Agent Server 反复 `change detected`

原因：`langgraph dev` 热重载监听到 `.langgraph_api` 运行态文件变化。

处理：使用 `npm run agent:dev`。项目脚本带 `--no-reload`。

### 4.6 旧 thread 404

现象：

```text
GET /threads/{thread_id}/state 404
```

处理：

1. 点击“新聊天”。
2. 或在浏览器控制台执行：

```js
localStorage.removeItem("opendesign.langgraph.thread_id");
location.reload();
```

当前前端也会自动清理 stale thread。

### 4.7 thread state 返回 500，日志提示 `Blocking call to os.mkdir`

原因：LangGraph dev runtime 会检测 ASGI event loop 里的同步阻塞调用。

处理：确认 checkpoint/store 初始化使用 `asyncio.to_thread(...)` 后重启 `npm run agent:dev`。

### 4.8 前端还是请求 `/runs/stream`

原因：前端依赖或 Vite 缓存仍是旧协议。

处理：

```powershell
npm install
npm run build
npm run dev
```

### 4.9 回答突然整段出现，不是 token streaming

`useStream` 会实时合并 `messages` channel 和 `values` snapshot。如果后端只发 `values` 更新，前端会看到完整消息一次性出现。

处理：

1. 确认浏览器网络请求已使用 v2 `/stream/events`。
2. 检查模型供应商是否支持 token streaming。
3. 检查 Agent Server 事件中是否有 `messages` channel 增量。

### 4.10 Web search 不生效

检查：

1. `TAVILY_API_KEY` 是否存在且不是占位值。
2. 当前 thread 是否开启“联网搜索”。
3. 用户最新消息是否有最新、当前、官网、来源、引用、搜索、文档等 intent。

说明：Tool Registry 会同时检查 state flag 和 intent；普通问答即使开启联网搜索，也不会主动暴露 web 工具。

### 4.11 Dlubal 知识库开关显示“索引不可用”

检查：

```powershell
Invoke-RestMethod http://127.0.0.1:2024/api/admin/knowledge/status
```

常见状态：

- `no_sources`：还没有知识来源。
- `no_index`：有来源但没有可用向量索引。
- `indexing`：索引任务正在运行。
- `stale`：来源变更后索引已过期。
- `failed`：索引失败。
- `ready`：可启用。

处理：

1. 进入 `/admin/knowledge`。
2. 添加 PDF、URL、目录或 `.txt` 链接清单。
3. 点击“重建索引”。
4. 等状态变为 `ready` 后回到聊天页启用 Dlubal 知识库。

### 4.12 Dlubal 检索返回 `no_index` 或 `no_hits`

原因：

- Chroma 目录不存在或没有 `chroma.sqlite3`。
- admin 状态不是 `ready`。
- 检索结果 score 超过阈值。

处理：

1. 确认 `DLUBAL_VECTORSTORE_PATH`。
2. 确认 `OPENAI_API_KEY` 可用于 embedding。
3. 重建索引。
4. 使用更具体的问题，例如构件类型、荷载/组合设置、RFEM/RSTAB 版本。

### 4.13 RFEM MCP 工具未生效

检查：

1. `backend/mcp.json` 是否存在。
2. `rfem` server 是否 `enabled=true`，或聊天 thread 是否开启“连接 RFEM”后触发强制加载。
3. `RFEM_MCP_URL` 是否可访问。
4. `/admin/mcp` 的“测试连接”是否成功。

如果 RFEM 工具是高风险操作，前端应出现“RFEM 高风险确认”卡片。

## 5. 验证恢复

1. `http://127.0.0.1:2024/docs` 返回 200。
2. `openapi.json` 中存在 `/stream/events` 与 `/commands`。
3. `GET /health` 返回 `{"status":"ok"}`。
4. 前端可提交消息。
5. 浏览器网络面板显示 v2 endpoints 返回 200。
6. `/admin/knowledge` 能加载知识状态。
7. `/admin/mcp` 能加载 RFEM 配置。

## 6. 回滚步骤

当前项目明确采用 v2 event streaming。若必须回滚 stable 协议，需要同时回滚：

- `@langchain/react`
- `langgraph-api`
- `ChatLayout.tsx` 的 `useStream` 接法
- `package.json` 启动脚本
- 相关文档和 runbook

不要只回滚一侧。

## 7. 关联文档

- 快速上手：`../tutorials/local-web-agent-quickstart.md`
- 配置参考：`../reference/configuration.md`
- API 参考：`../reference/api-chat-runtime.md`
- 后端架构：`../architecture/backend.md`
