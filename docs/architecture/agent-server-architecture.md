# Agent Server 架构说明

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-28
Scope: `apps/agent-server`

Agent Server 是 OpenDesign 的 LangGraph 应用边界。当前主线只导出 `agent`，入口为 `apps/agent-server/app/agent/agent.py:make_agent`，并通过 LangChain OSS / Deep Agents 官方参数组装。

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
apps/agent-server/
  skills/
    agent/SKILL.md
  app/
    settings.py
    agent/
      agent.py
      params/
        __init__.py
        assembly.py
        coverage.py
        model/
        tools/
        system_prompt/
        middleware/
        subagents/
        skills/
        memory/
        permissions/
        backend/
        interrupt_on/
        response_format/
        state_schema/
        context_schema/
        checkpointer/
        store/
        debug/
        name/
        cache/
    title/
      graph.py
```

`apps/agent-server/langgraph.json` 是本地 Agent Server graph 配置，`agent` 必须保持指向 mainline factory。

## 当前实现状态

已实现：

- `agent.py` 只负责加载 settings、配置 observability、读取 official MCP config、组装参数并调用 `create_deep_agent(**params)`。
- `params/` 是 `create_deep_agent` 参数适配包，不是配置框架。`params/assembly.py` 组装 `model`、`tools`、`system_prompt`、`middleware`、`subagents`、`backend`、`skills`、filesystem `permissions`、`interrupt_on`、`response_format` 和 `context_schema`。根目录只保留官方 18 个参数目录；参数目录内部可以拆分服务该参数的实现文件。
- `params/coverage.py` 固定官方 `create_deep_agent` 完整参数清单，并标记 `memory`、`state_schema`、`debug`、`name`、`cache` 等依赖官方默认，`checkpointer`、`store` 由 LangGraph Agent Server runtime 或后续官方 Store 集成负责。
- `params/model/` 固定五个主线 model id，并默认只启用 `openai:gpt-5.4-mini-2026-03-17`；DeepSeek 只有设置 `OPENDESIGN_ENABLE_DEEPSEEK` 和 `OPENDESIGN_ENABLED_MODEL_IDS` 后才会进入运行。
- `params/tools/mcp.py` 只接受 official HTTP `/mcp` config，并拒绝 `command`、`cwd`、`env`、`port`、`process` 等本地进程字段。
- `params/context_schema/` 定义 `AgentRuntimeContext`；`params/response_format/` 定义 `AgentArtifact`，artifact 覆盖 known facts、missing facts、assumptions、citations、plan、risks、approval-required actions 和 next actions。
- `params/tools/` 是 `tools=` 参数 owner，当前包含 read-only context status tool、未配置知识库时的 retriever 占位 tool、需要 `TAVILY_API_KEY` 的 `web_search` tool，以及 MCP adapter tools 的加载入口。
- Deep Agents 磁盘 skills 的物理入口是 `apps/agent-server/skills/<skill-name>/SKILL.md`。当前已提供 `skills/agent/SKILL.md`，并由 `CompositeBackend(default=StateBackend(), routes={"/skills/": FilesystemBackend(...)})` 挂载到 Deep Agents 虚拟路径 `/skills/`。
- `params/permissions/` 通过 `FilesystemPermission(operations=["write"], paths=["/skills/**"], mode="deny")` 禁止 agent 写入内置 skills。`app/agent/skills` 不再作为入口。

未完成或预留：

- 更多产品/领域 Deep Agents skills 尚未落地；新增时只能使用 `apps/agent-server/skills/<skill-name>/SKILL.md`，不能放回 Python package 内的 `app/agent/skills`。
- MCP tools 的当前加载路径是 `app/agent/params/tools/mcp.py`，并且只能作为 `tools=` 参数来源；它不拥有本地进程 lifecycle、session store 或 endpoint registry。
- 长期 memory/store、项目级 skill namespace 和 production auth/authorization 仍待后续计划。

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
uv run python -m pytest -q
```
