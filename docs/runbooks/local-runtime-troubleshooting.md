# Runbook: 本地 LangGraph Agent Server 排障

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-05-19
Review Due: 2026-06-15
Scope: cross-cutting

## 1. 触发条件

本地开发中出现 Agent Server 启动失败、前端无法提交、streaming 不生效、404 或端口冲突。

## 2. 影响范围

- 前端无法连接 Agent Server
- `useStream` 无法创建 thread 或启动 run
- 消息不流式更新
- 工具调用状态无法显示

## 3. 快速诊断

1. Agent Server 文档页：`http://127.0.0.1:2024/docs`
2. 前端页面：`http://127.0.0.1:1420/`
3. 确认 `openapi.json` 中存在：
   - `/threads/{thread_id}/stream/events`
   - `/threads/{thread_id}/commands`
4. 浏览器网络面板确认请求路径是：
   - `POST /threads/.../commands`
   - `POST /threads/.../stream/events`

## 4. 常见问题与处理

### 4.1 `/stream/events` 或 `/commands` 返回 404

原因：前端是 `@langchain/react` v1 v2-native client，但后端没有启用 v2 event streaming，或后端仍是 stable `langgraph-api==0.8.x`。

处理：

```powershell
npm run agent:deps
npm run agent:dev
```

确认：

```powershell
python -m pip show langgraph-api
```

应显示：

```text
Version: 0.9.0rc1
```

### 4.2 pip 安装依赖冲突

典型错误：

```text
Cannot install langgraph-api==0.9.0rc1 and langgraph-cli[inmem]==0.4.26
```

原因：`langgraph-cli[inmem]==0.4.26` 依赖 `langgraph-api<0.9.0`。

处理：不要安装 `langgraph-cli[inmem]`，使用项目脚本安装当前 v2 栈：

```powershell
npm run agent:deps
```

`agent:deps` 会先安装 [backend/requirements.txt](../../backend/requirements.txt)，再用 no-deps 覆盖到 `langgraph-runtime-inmem==0.29.0.dev3` 和 `langgraph-sdk==0.3.14`。这是因为 `langgraph-api==0.9.0rc1` 的包元数据尚未声明该 runtime 预发布版本，但 v2 event streaming 需要其中的 `Threads.Stream.join_event_streaming`。

### 4.3 Windows 启动时报 GBK 解码错误

典型错误：

```text
UnicodeDecodeError: 'gbk' codec can't decode byte ...
```

原因：RC 包读取 OpenAPI 资源时使用了系统默认编码，Windows 默认 GBK 可能失败。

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

现象：

```text
1 change detected [watchfiles.main]
13 changes detected [watchfiles.main]
```

原因：`langgraph dev` 默认启用热重载；本地运行态文件会写入 `.langgraph_api`，如果该目录被 watcher 监听，会持续触发重载，表现为后端启动后不稳定或像是一直启动不了。

处理：使用 `npm run agent:dev`。项目脚本会带上 `--no-reload`，避免监听运行态文件。

### 4.6 旧 thread 404

现象：

```text
GET /threads/{thread_id}/state 404
```

原因：图状态已改用 SQLite checkpoint，长期记忆已改用 SQLite Store，但 Agent Server thread 元数据仍可能因为本地清理、迁移或手动删除而不存在；浏览器 localStorage 保存的旧 `thread_id` 会指向失效 thread。

处理：

1. 点击“新聊天”。
2. 或在浏览器控制台执行：

```js
localStorage.removeItem("opendesign.langgraph.thread_id");
location.reload();
```

当前前端也会在识别 404/not found 后自动清理 stale thread。

### 4.7 thread state 返回 500，日志提示 `Blocking call to os.mkdir`

现象：

```text
GET /threads/{thread_id}/state 500
blockbuster.blockbuster.BlockingError: Blocking call to os.mkdir
```

原因：LangGraph dev runtime 会检测 ASGI event loop 里的同步阻塞调用。图初始化、checkpoint 或 store 初始化中如果直接执行同步文件系统操作，会被本地 dev server 拦截。

处理：确认使用的代码已将目录创建等同步文件系统操作放入 `asyncio.to_thread(...)`，然后重启 `npm run agent:dev`。项目使用 `--no-reload`，所以修改后必须重启后端进程。

### 4.8 前端还是请求 `/runs/stream`

原因：前端依赖不是 `@langchain/react@1.x`，或 Vite dev server 仍在使用旧依赖缓存。

处理：

```powershell
npm install
npm run build
```

重启 Vite：

```powershell
npm run dev -- --host 127.0.0.1
```

### 4.9 回答突然整段出现，不是 token streaming

`useStream` 会实时合并 `messages` channel 和 `values` snapshot。如果后端只发 `values` 更新，前端会看到完整消息一次性出现。

处理：

1. 确认浏览器网络请求已使用 v2 `/stream/events`。
2. 检查模型供应商是否支持 token streaming。
3. 检查 Agent Server 事件中是否有 `messages` channel 增量。

### 4.10 MCP 工具未生效

原因：未配置 `backend/mcp.json`，或外部工具服务配置不正确。

处理：

1. 复制 `backend/mcp.example.json` 为 `backend/mcp.json`。
2. 在 `backend/mcp.json` 中填写真实工具服务 URL、headers 或命令参数。
3. 重启 Agent Server，确认工具服务本身可访问。

## 5. 验证恢复

1. Agent Server 启动日志包含：

```text
langgraph_api_version=0.9.0rc1
```

2. `http://127.0.0.1:2024/docs` 返回 200。
3. `openapi.json` 中存在 `/stream/events` 与 `/commands`。
4. 前端可提交消息。
5. 浏览器网络面板显示 v2 endpoints 返回 200。

## 6. 回滚步骤

当前项目明确采用 v2 event streaming。若必须回滚 stable 协议，需要同时回滚：

- `@langchain/react`
- `langgraph-api`
- `ChatLayout.tsx` 的 `useStream` 接法
- `package.json` 启动脚本

不要只回滚一侧。

## 7. 关联文档

- 快速上手：`../tutorials/local-web-agent-quickstart.md`
- 配置参考：`../reference/configuration.md`
- API 参考：`../reference/api-chat-runtime.md`
- v2 streaming ADR：`../decisions/20260519-006-langgraph-agent-server-v2-streaming.md`


