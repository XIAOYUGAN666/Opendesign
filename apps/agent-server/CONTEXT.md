# Agent Server

Agent Server 是 OpenDesign 的 LangGraph 应用边界。它只导出 `agent` graph，并通过官方框架参数组装 Deep Agents / LangChain 主线。

## Language

**Agent Server**:
本地 LangGraph 应用边界，负责 Agent construction、model calls、runtime context、tool policy、checkpoint participation 和 streamed run behavior。
_Avoid_: Desktop process manager、MCP lifecycle controller

**LangGraph `agent`**:
Agent Server 当前唯一导出的 graph，也是 Desktop Host 使用的 runtime entry point。
_Avoid_: Legacy graph、title graph、route classifier

**Deep Agents Mainline**:
通过 `create_deep_agent(...)` 和官方 LangChain / Deep Agents 扩展点组装的主 Agent。
_Avoid_: Custom agent runtime、workflow router、domain selector

**Agent Parameter Adapter**:
`apps/agent-server/app/agent/params/` 这一层，把项目 settings 适配为官方 `create_deep_agent(...)` 参数。
_Avoid_: 配置框架、connector framework、业务 workflow layer

**Runtime Context**:
通过 LangGraph runtime configuration 传入的严格 per-run context：`model`、`reasoning_effort`、`web_search_enabled`、可选 IANA `user_time_zone` 和可选 `approval_mode`。
_Avoid_: Frontend local state dump、model memory

**Native LangChain Tool**:
由 Agent Server 拥有，并通过官方 `tools=` 参数传入的工具。
_Avoid_: MCP tool、browser tool、Deep Agents skill

**Runtime MCP Tool**:
在 model/tool-call runtime 通过官方 MCP adapter 路径从 MCP server 发现的工具。
_Avoid_: Startup-registered RFEM tool、static manifest tool

**Deep Agents Skill**:
暴露到 Deep Agents `/skills/` 的 filesystem instruction resource。它指导行为，但不是 callable model tool。
_Avoid_: Tool、connector、workflow

**HITL Policy**:
后端审批策略：以稳定 connector instance ID + native tool name、Store policy、模式、annotations、任务 grant 与独立 reviewer 决定 tool call 是否自动允许、必须 review 或必须拒绝；每批人工 review 委托给新的官方 `HumanInTheLoopMiddleware`，最终执行前再次门禁。
_Avoid_: Frontend approval logic、UI-only permission check

**Structured Artifact Output**:
面向下游消费者的显式 structured response channel。当前只有在存在具体产品或 eval 消费者后才应启用。
_Avoid_: 已完成 artifact pipeline、默认 Agent 输出

## Boundary Rules

- Agent Server 不安装、启动、停止、健康检查或监督本地 MCP server 进程。
- Agent Server 不读取 Desktop Host 私有 lifecycle state，例如 command、cwd、env、process id、port allocation metadata 或 local process supervisor state。
- Runtime MCP tools 通过 `.mcp.json` 和 MCP adapter 路径在运行时发现和执行，不作为启动期 `tools=` 预注册。
- 审批实现只位于 `params/middleware/approval/` 内部深模块；它通过 middleware `state_schema` 贡献审批 State，使用 Agent Server runtime Store 保存默认模式及每工具策略。`params/` 顶层不新增 approval 参数包，`assembly.py` 不传 `store`、`checkpointer`、顶层 `state_schema` 或静态 `interrupt_on`。
- 每批 `human_required` 调用只产生一个新的官方 HITL middleware 实例，Resume 只接受 `approve` / `reject` decision。最终工具门禁必须重新核验 Store 的 `block`、稳定身份、evaluation 与 exact-ID human resolution；Desktop/Tauri visibility 不是唯一门禁。
- Reviewer 固定独立初始化 `deepseek-v4-flash`；初始化失败或审查故障不回退任务模型，必须转为人工审批。Store 不可用时策略 fail-closed。
- Runtime Context 不包含日期、Locale、身份、项目/工作区、Provider 生命周期、feature flags、活动文档、选择摘要、具体工具策略、grant 或 reviewer 结果；时区缺失时不猜测。
- `Current User Time` middleware 每次主 Agent model call 才根据冻结的时区和当前服务器时钟生成瞬时文本；它不进入 Message、State、Checkpoint、Memory、Store 或 trace metadata。
- Adapter 生成 `<provider>_<tool>` MCP 身份；与 native/Deep Agents tool 或另一 MCP provider 的同名冲突必须失败，不能静默覆盖。
- 普通 StateBackend 路径可供 Deep Agents 内部文件工具使用；`/skills/**` 与 `/memories/**` 写入仍由官方 `FilesystemPermission` 拒绝，不配置静态 `interrupt_on` 文件审批。
- `apps/agent-server/app/agent/params/` 必须保持为薄的官方参数适配层，不得演变成自定义框架或产品 workflow router。
- Knowledge/RAG、自动长期记忆、用户自管理任意 MCP servers、remote MCP endpoints 和 structured artifacts 等预留能力，除非当前代码和架构文档证明已完成，否则不得描述为已完成。
- LangSmith 仅用官方自动 tracing；默认关闭远程 tracing 并隐藏 I/O/metadata。真实 trace shape 未被受控 key 验证前，不实现或声称已完成 dataset、evaluator、experiment。

## RFEM MCP boundary regression

- Agent Server 继续只消费 `.mcp.json` 的 loopback `type` + `url`，拒绝 headers、auth、command、env 与 provider visibility/token state。
- RFEM MCP annotations 只参与风险分类；Claude 对齐 policy middleware 依据模式、Store 策略和 reviewer 生成官方 HITL approve/reject。MCP error 作为正常 error `ToolMessage` 透传，不增加 RFEM 专用 parser。

## Implemented Knowledge Research

- `knowledge-graph-researcher` 已作为同步 Dictionary-based 子代理注册。它以固定 `deepseek-v4-flash`、`text-embedding-3-small` 和三个只读知识图谱 tools 直接读取内部 Neo4j；结果作为主 Agent 的补充知识。它只用于已索引的领域事实，不能用于问候、一般产品问题或 connector/application/model/device 的实时状态。每个 tool 都返回有界 JSON evidence envelope（`status`、`operation`、`fingerprint`、`data`、`error`、`truncated`、`counts`）：缺少连接配置或请求不合法时以安全的 `unavailable` / `invalid_request` 返回，意外程序错误仍向上抛出。Cypher 仅允许只读查询，并以只读路由执行；不得序列化凭据、API key、环境变量或数据库连接对象。
- 主 Agent 使用官方 `ToolCallLimitMiddleware` 限制每次 run 只委托一个 `task` 子代理，并使用官方 `ModelCallLimitMiddleware` 在 24 次 model call 后结束该 run。这两个边界用于让 transient provider failure 收束为已完成的 LangGraph stream，而不是重复委托或无限推理；它们不是前端状态机或自定义 workflow。
