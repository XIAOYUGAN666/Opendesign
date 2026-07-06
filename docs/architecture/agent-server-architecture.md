# Agent Server 架构说明

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-07-03
Scope: `apps/agent-server`

Agent Server 是 OpenDesign 的 LangGraph 应用边界。当前主线只导出 `agent`，入口为 `apps/agent-server/app/agent/agent.py:make_agent`，并通过 LangChain OSS / Deep Agents 官方参数组装。

## 职责

Agent Server 负责：

- 读取 `.env` 中的 model 和 LangSmith 设置。
- 校验 model allowlist，从 LangGraph v1 runtime context 读取 `request.runtime.context.model` / `reasoning_effort`，并把非 `none` 的 OpenAI reasoning effort 绑定到 LangChain 模型调用。
- 通过 `create_deep_agent(...)` 装配 model、native tools、runtime MCP discovery/execution middleware、skills、subagents、backend、HITL policy 和 runtime context schema。
- 对第一方 `dlubal-rfem` provider，使用固定 `http://127.0.0.1:8765/mcp` 端点，并在模型调用/工具调用运行时通过 `langchain-mcp-adapters` 发现和执行 MCP tools。
- 根据 FastMCP tool annotations/tags 生成 RFEM MCP runtime HITL review policy。
- 执行 trace/eval canary，验证主线不会回退到旧控制面。

Agent Server 不负责：

- 安装、启动、停止或健康检查本地 MCP server。
- 保存本地进程、端口、命令、cwd 或 env。
- 从 desktop-host 的私有 runtime state 推断工具授权。
- 读取 `%APPDATA%/OpenDesign/mcp-server-config/current.json` 或接受 RFEM endpoint 环境变量覆盖。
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

- `agent.py` 只负责加载 settings、配置 observability、组装参数并调用 `create_deep_agent(**params)`。
- `params/` 是 `create_deep_agent` 参数适配包，不是配置框架。`params/assembly.py` 组装 `model`、`tools`、`system_prompt`、`middleware`、`subagents`、`backend`、`skills`、filesystem `permissions`、`interrupt_on` 和 `context_schema`。根目录只保留官方 18 个参数目录；参数目录内部可以拆分服务该参数的实现文件。
- `params/coverage.py` 固定官方 `create_deep_agent` 完整参数清单，并标记 `memory`、`state_schema`、`debug`、`name`、`cache` 等依赖官方默认，`checkpointer`、`store` 由 LangGraph Agent Server runtime 或后续官方 Store 集成负责。
- `params/model/` 固定五个主线 model id，并默认只启用 `openai:gpt-5.4-mini-2026-03-17`；DeepSeek 只有设置 `OPENDESIGN_ENABLE_DEEPSEEK` 和 `OPENDESIGN_ENABLED_MODEL_IDS` 后才会进入运行。DeepSeek V4 thinking mode 兼容策略在 `DeepSeekReasoningChatModel` 内处理：保留 `tools` 和 assistant `reasoning_content` 回传，但从请求 payload 中移除 DeepSeek API 不支持的 `tool_choice`。
- `params/middleware/runtime_mcp.py` 固定第一方 RFEM HTTP `/mcp` endpoint，并通过 LangChain middleware 的 `awrap_model_call` / `awrap_tool_call` 完成 runtime tool discovery、tool execution 和 annotations-driven HITL。
- `params/context_schema/` 定义 `AgentRuntimeContext`；`params/response_format/` 当前为空 facade，`response_format` 不传给主 Agent。结构化输出需等存在明确前端或评估消费者后，再按 Deep Agents 官方 `response_format` 路径单独启用。
- `params/tools/` 是 `tools=` 参数 owner，当前只包含 native LangChain tools：read-only context status tool、未配置知识库时的 retriever 占位 tool，以及需要 `TAVILY_API_KEY` 的 `web_search` tool。
- Deep Agents 磁盘 skills 的物理入口是 `apps/agent-server/skills/<skill-name>/SKILL.md`。当前已提供 `skills/agent/SKILL.md`，并由 `CompositeBackend(default=StateBackend(), routes={"/skills/": FilesystemBackend(...)})` 挂载到 Deep Agents 虚拟路径 `/skills/`。
- `params/permissions/` 通过 `FilesystemPermission(operations=["write"], paths=["/skills/**"], mode="deny")` 禁止 agent 写入内置 skills。`app/agent/skills` 不再作为入口。

未完成或预留：

- 更多产品/领域 Deep Agents skills 尚未落地；新增时只能使用 `apps/agent-server/skills/<skill-name>/SKILL.md`，不能放回 Python package 内的 `app/agent/skills`。
- 结构化 artifact 输出当前未启用；主 Agent 不产出 `structured_response`，后续如需要证据面板、风险列表或评估字段，应先设计具体消费者和 provider/model 能力策略。
- 用户自管理任意 MCP server、remote MCP endpoints 和 per-session FastMCP visibility 尚未落地；当前只支持第一方 RFEM 固定本地 endpoint 的 runtime discovery。
- 真实 RFEM E2E 仍需本机 RFEM 安装/授权和人工证据，自动化测试只覆盖 middleware、FastMCP app 和 mock 行为。
- 长期 memory/store、项目级 skill namespace 和 production auth/authorization 仍待后续计划。

## Runtime RFEM MCP

对第一方 `dlubal-rfem` provider，Agent Server 使用固定本地端点：

```txt
http://127.0.0.1:8765/mcp
```

该 endpoint 由 `params/middleware/runtime_mcp.py` 内部构造为 LangChain MCP client config，并传给 `MultiServerMCPClient`。Agent Server 不读取 `%APPDATA%/OpenDesign/mcp-server-config/current.json`，不接受 `OPENDESIGN_MCP_SERVER_CONFIG_PATH` 或 `RFEM_MCP_ENDPOINT` 作为运行时覆盖，也不预注册 RFEM MCP tools 到启动期 `tools=`。

本地 server 的启动命令、工作目录、环境变量、端口分配和进程 id 只存在 Desktop Host 私有 runtime 内。Desktop/Tauri 通过 FastMCP custom route 控制 server-level tool visibility；Agent Server 只消费 MCP 协议暴露出来的当前可见工具。

## HITL

HITL 通过 Deep Agents / LangGraph interrupt-resume 语义执行。前端提交 `Command({ resume })`，后端根据静态 `interrupt_on`、RFEM FastMCP annotations/tags 和当前 tool call 决定是否继续执行。RFEM read-only tools 不中断；非破坏性写入允许 approve/edit/reject；破坏性或未知风险 tools 允许 approve/reject。

## Trace And Eval

`app/evals/runner.py` 使用 mainline canary case 验证输出结构和禁止项。LangSmith dataset 名称为 `opendesign-mainline-local-canaries`。

## 验证

2026-07-03 本次变更已执行：

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest -q

cd D:\AI\Opendesign
graphify update .
```
