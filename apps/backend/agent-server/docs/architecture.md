最后核实：2026-08-29

# Agent Server 架构

作用域：apps/backend/agent-server

## 组装与 lifecycle

langgraph.json 从 app/agent/agent.py 导出 graph agent。import 该 module 会加载固定 model environment、同步组装支持的 kwargs，并调用一次 create_deep_agent(...)；所得 compiled graph 由 Agent Server process 复用。

app/agent/params/ 是官方 create_deep_agent(...) parameter 的 adapter。assembly.py 是唯一 kwargs aggregation point；每个 active parameter package 由 factory.py 提供唯一构造入口。只有 10 个 active parameter 拥有物理目录，omitted_default 与 runtime_owned 参数仅登记在 coverage.py。复杂实现最多增加一层 feature package，最大路径为 params/<parameter>/<feature>/<module>.py；不设置横跨参数的 common、shared、utils 或 services layer。它不是 product workflow router、connector framework 或独立 Agent runtime。

assembly 传入 model、tools、system_prompt、middleware、subagents、skills、memory、permissions、backend、context_schema；不传顶层 interrupt_on。checkpointer 与 store 也不传：production provisioning 属于 LangGraph Agent Server runtime。CompositeBackend 对普通 Agent file 使用 StateBackend，对 skill/memory 使用只读 FilesystemBackend mount。

## Runtime Context 与 model

AgentRuntimeContext 是 strict 且禁止 extra field，字段如下：

| 字段 | 类型与默认值 | 效果 |
| --- | --- | --- |
| model | allowed model ID 或 None | 每次 model call 选择；None 解析为 deepseek:deepseek-v4-flash。 |
| reasoning_effort | supported effort 或 None | 按 selected model 校验，再绑定 provider-specific argument。 |
| web_search_enabled | bool，默认 false | 为该 runtime 暴露可选 native web_search tool。 |
| user_time_zone | 有效 IANA zone 或 None | middleware 添加用户本地时间 context。 |
| approval_mode | manual、auto、skip 或 None | 存在时覆盖 active run 的 approval mode。 |

model catalog 当前允许 deepseek:deepseek-v4-flash、deepseek:deepseek-v4-pro、openai:gpt-5.6-luna 和 openai:gpt-5.4-nano。unknown model 与 unsupported reasoning effort 会 validation failure，不作 silent fallback。graph module load 时 OPENAI_API_KEY 与 DEEPSEEK_API_KEY 均必需。

## Tool、skill、memory 与 subagent

startup tools= 仅含 native LangChain tool；tools/environment.py 只读取 Tavily/native-tool 配置，当前为在 TAVILY_API_KEY 已配置时的 web_search，且 runtime middleware 会在 web_search_enabled=true 前隐藏它。模型凭据由 model/environment.py 拥有，Neo4j 配置由 subagents/knowledge_graph/config.py 拥有；不存在跨边界的 app/settings.py。runtime MCP tool 单独发现，永不复制到 startup tool list。

Deep Agents skill 是挂载于 /skills/ 的 instruction resource，不是 callable tool；memory source 是 /memories/AGENTS.md。filesystem permission 禁止 Agent 写入 /skills/** 和 /memories/**。

已注册一个 knowledge-graph-researcher subagent，用于有边界、只读的 evidence research。其 config、schema、query、retrieval、tool、middleware 与 definition 分别位于 subagents/knowledge_graph/ 的职责模块中，对外 façade 只导出构造入口和三个 response schema。它隔离 Neo4j retrieval/graph-query context，返回 structured ResearchResult，并有自己的 call/retry/deadline limit。注册不等于 Neo4j 可用；live use 仍依赖本地 Neo4j service 与 provider credential。

## Runtime MCP、approval 与测试

middleware/runtime/mcp_config.py 读取忽略的 .mcp.json 并校验官方 mcpServers object。server key 必须是稳定 ci_ connector instance ID 加 32 位小写 hexadecimal；dlubal_rfem 是 logged legacy migration key。仅接受 http://127.0.0.1 或 http://localhost 的 http/sse connection，拒绝 command、args、env、headers、auth、oauth、allowedTools 与 disabledTools。

middleware/runtime/mcp.py 用 MultiServerMCPClient 和 prefixed tool name 发现可见 tool，记录 native/adapter identity 与 Provider annotation，为 model call 注入 tool，并只对本 run registry 中的 tool 覆盖 execution。middleware/runtime/__init__.py 是 runtime middleware 的稳定 façade，factory.py 只从该 façade 导入并保持固定顺序。connector failure 隔离；prefix/name collision 显式失败；外部 tool call 前刷新 registry。Agent Server 不知 Provider command、cwd、PID、host 分配的 port 或 environment secret。

ApprovalPolicyMiddleware 针对 runtime-discovered MCP call 和可信 Agent reserved action 评估 policy。manual/auto/skip 与 stored policy 选择确定 route；auto 允许带 read-only annotation 的 call，其他 MCP call 进入 review。每个 model batch 使用新的官方 HumanInTheLoopMiddleware config；仅有 approve/reject，混合 batch 只产生一个 interrupt，resume 前不执行任何 call。恢复后 final gate 校验 call ID、connector identity、tool name、registry、policy 与精确 approval resolution。

tests/agent 中的 export、params、schema、runtime MCP 与 approval HITL test 分别覆盖上述边界；运行完整 suite 的命令见[测试](../../../../docs/development/testing.md)。
