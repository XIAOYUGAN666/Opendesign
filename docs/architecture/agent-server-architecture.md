# Agent Server 架构说明

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-28
Scope: `apps/agent-server`

Agent Server 是 OpenDesign 的 LangGraph 应用边界。当前主线只导出 `agent`，入口为 `apps/agent-server/app/agent/mainline/agent.py:make_agent`，并通过 LangChain OSS / Deep Agents 官方参数组装。

## 职责

Agent Server 负责：

- 读取 `.env` 中的 model、LangSmith 和 MCP config 路径设置。
- 校验 model allowlist，把运行时选择写入 `context.model` / `context.reasoning_effort`，并把非 `none` 的 OpenAI reasoning effort 绑定到 LangChain 模型调用。
- 通过 `create_deep_agent(...)` 装配 model、tools、MCP adapter tools、skills、subagents、backend、HITL policy 和 structured artifact schema。
- 读取 official MCP server config，并交给 LangChain MCP client 创建 tools。
- 读取 `context.enabled_mcp_servers`，当请求的 MCP server 不在 official config 中时，先发出 `missing_mcp_server_config` interrupt，由 Desktop Host 完成本地 lifecycle 或授权后再恢复。
- 执行 trace/eval canary，验证主线不会回退到旧控制面。

Agent Server 不负责：

- 安装、启动、停止或健康检查本地 MCP server。
- 保存本地进程、端口、命令、cwd 或 env。
- 从 desktop-host 的私有 runtime state 推断工具授权。
- 加载用户本机任意 skills 作为产品内置能力。

## 关键模块

```txt
apps/agent-server/app/
  agent/mainline/
    agent.py
    artifact_schema.py
    context.py
    mcp.py
    models.py
    runtime.py
    skills.py
    tools.py
  evals/
    runner.py
    cases.yaml
```

`apps/agent-server/langgraph.json` 是本地 Agent Server graph 配置，`agent` 必须保持指向 mainline factory。

## MCP Config

Agent Server 只消费 official MCP config：

```json
{
  "servers": {
    "dlubal-rfem-mcp_server": {
      "transport": "http",
      "url": "http://127.0.0.1:8765/mcp"
    }
  }
}
```

本地 server 的启动命令、工作目录、环境变量、端口分配和进程 id 只存在 Desktop Host 私有 runtime 内。

如果 runtime context 请求启用某个 server，但 official config 没有对应条目，Agent Server 不会猜测端口或启动进程。`MissingMcpServerConfigMiddleware` 会在 agent 执行前中断，interrupt value 包含 server 名称、所需动作和 official MCP HTTP URL 模板，供 Desktop Host 安装、启动、授权或写入 official config 后恢复。

## HITL

HITL 通过 Deep Agents / LangGraph interrupt-resume 语义执行。前端提交 `Command({ resume })`，后端根据 `interrupt_on` 配置和工具调用上下文决定是否继续执行。

## Trace And Eval

`app/evals/runner.py` 使用 mainline canary case 验证输出结构和禁止项。LangSmith dataset 名称为 `opendesign-mainline-local-canaries`。

## 验证

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run pytest -q
```
