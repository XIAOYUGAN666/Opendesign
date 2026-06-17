# Tutorial: 本地 Web + Deep Agents 快速上手

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-17
Review Due: 2026-06-28
Scope: tutorial

本教程启动当前 OpenDesign 主线：React Web UI + LangGraph Agent Server + Deep Agents clean core。

## 1. 安装依赖

```powershell
npm install
npm run agent:deps
```

## 2. 验证 Agent Server 依赖

```powershell
npm run agent:check
```

通过后说明当前环境具备 v2 event streaming 能力。

## 3. 启动 Agent Server

```powershell
npm run agent:dev
```

默认地址：

```text
http://127.0.0.1:2024
```

可打开：

```text
http://127.0.0.1:2024/docs
```

## 4. 启动 Web UI

另开终端：

```powershell
npm run dev
```

默认地址：

```text
http://127.0.0.1:1420
```

## 5. 发送第一条消息

1. 打开 Web UI。
2. 输入消息并提交。
3. 前端通过 assistant-ui composer 提交消息，`@assistant-ui/react-langchain useStreamRuntime` 创建/复用 thread 并连接 LangGraph run stream。
4. 后端通过 `create_deep_agent` 返回官方 stream。

你应能看到：

- assistant message；
- Deep Agents todos data part；
- subagent activity data part；
- MCP snapshot data part；
- 后端 tool call fallback 卡片。

## 6. 附件

1. 在 composer 中选择文件。
2. assistant-ui `AttachmentAdapter` 会上传附件到 `/api/attachments`。
3. 上传结果会被 adapter 转为 assistant-ui `image` / `file` message parts。
4. Agent 只能通过 `/attachments/...` 虚拟路径读取附件。

## 7. MCP / RFEM

当前 MCP 不通过对话内 `mcp_connect` 启用。聊天 composer 中的 MCP 入口使用 assistant-ui storage bridge：

1. 打开 connector 管理 UI，或调用 `/api/mcp/connectors`。
2. 启动并 discover connector。
3. 在当前 thread 的 assistant-ui MCP storage 中把 server 标记为 `connected: true`。
4. 下一次 run context 仍需包含对应 `enabled_mcp_servers`。
5. 后端按 thread storage、run context 和 subagent allowlist 暴露动态 MCP tools。

没有 connected server 或没有启用 server id 表示本次 run 不暴露任何动态 MCP 工具。

## 8. HITL

RFEM 写操作和其他 high-risk tools 必须经过官方 interrupt。

如果触发高风险工具，前端应显示官方 interrupt/resume 相关状态。不要通过自定义 stream event 或旧审批协议处理。

## 9. 验证

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests -q
npm test
npm run build
npm run agent:check
```

Agent Server smoke：

```powershell
$env:OPENDESIGN_AGENT_E2E="1"
npx playwright test e2e/chat-runtime-e2e.spec.ts
```

## 10. 常见问题

- 看不到 stream：运行 `npm run agent:check`，确认 Agent Server 是当前进程。
- 看不到 MCP 工具：确认 thread MCP settings 中 enabled tools 非空。
- 高风险工具未审批：检查 `interrupt_on` policy 和 checkpointer。
- 附件不可读：确认 agent 使用 `/attachments/...` 虚拟路径。
