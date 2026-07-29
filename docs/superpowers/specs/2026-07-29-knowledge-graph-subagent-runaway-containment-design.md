# Knowledge Graph 子代理失控调用遏制设计

Owner: OpenDesign Team
Status: 设计已批准；尚未实施
Date: 2026-07-29
Process: Superpowers brainstorming

## 1. 决策摘要

本设计修复 `knowledge-graph-researcher` 在错误条件下持续调用模型和图谱工具、重复回放
超大上下文并在根运行结束后继续消耗资源的问题。

已确认采用“**保留现有 Dictionary-based 单文件子代理，在官方 middleware 扩展点内增加
多层硬边界**”方案：

- 保留 Dictionary-based `knowledge-graph-researcher`、三个现有工具、固定 DeepSeek 模型、
  同步 `task` 委派方式和单文件生产实现。
- 不升级为 `CompiledSubAgent`，不采用 preview 状态的 Async Subagents，不移动模块边界。
- 主 Agent 现有 `task` 委派上限和模型调用上限继续保留，但不再将其误认为子代理的安全
  边界。
- 子代理单独配置每次运行最多 6 次模型调用、3 次全部 child tool 调用，其中
  `query_knowledge_graph` 最多 2 次；因此三个图谱工具的总调用也不会超过 3 次。
- 子代理总 deadline 为 180 秒；单次模型请求最多 60 秒，Neo4j 查询继续最多 30 秒。
- DeepSeek 客户端从最多重试 2 次收紧为最多重试 1 次，只有明确的瞬态错误可以重试。
- 允许一次可修复查询错误修正和一次无证据替代检索；不可修复错误立即禁止新的外部调用。
- 失败不拖垮主任务。子代理通过 Deep Agents 官方 `response_format` 返回显式、结构化的
  部分结果，主 Agent 继续工作并披露知识图谱证据缺口。
- LangSmith 可观测性、告警配置说明和失控回归测试是本次修复的必需验收项。

本文是
`docs/superpowers/specs/2026-07-19-knowledge-graph-researcher-hardening-design.md`
的运行安全补充。两者冲突时，以本文的子代理预算、deadline、错误终止、降级、追踪和
验收要求为准；原设计的产品定位、只读边界、三个工具和 Neo4j 兼容要求继续有效。

## 2. 事故事实与根因

### 2.1 事故标识

- LangSmith thread：
  `75285f4c-92de-4d7c-87d7-ed6c1afb2b3e`
- root trace：
  `019f7d14-ca25-79d2-94ac-ff07460d59e4`
- LangSmith UI 用户可见总量：
  `346,385,521 tokens / $1.1734444344`
- root run 可见耗时：
  `531.99s`

UI 聚合值作为本事故的用户可见事实。离线 run 查询得到的 token/cost 汇总略低，原因包括
查询时仍有 pending runs 以及 LangSmith 聚合更新时间不同；修复不得把该差异解释成
“没有真实消耗”。

### 2.2 运行轨迹

离线审查确认：

- 全 trace 约有 23,798 个 runs，其中约 3,081 个是 LLM runs。
- prompt tokens 约 334,268,253，completion tokens 约 235,124；约 99.7% 的 token
  来自输入上下文重复回放。
- 失控子代理分支产生约 2,892 次模型调用、327,972,729 tokens 和 1,497 次图谱工具
  调用。
- 1,497 次图谱工具调用中约有 1,471 次 `query_knowledge_graph`。
- 约 1,530 个 GraphCypherQAChain runs 中有 1,435 个 error、78 个 success 和
  17 个 pending。
- 主 Agent 尝试了 11 次 `task` 委派，其中 10 次被主 Agent 的 `task` limit 正确拦截；
  已经启动的第一个子代理没有被该限制约束。
- root run 结束后，失控子代理后代仍继续运行约 119 分钟，最终出现 DeepSeek
  `402 Insufficient Balance`。

### 2.3 根因链

1. **直接根因：子代理没有自己的 middleware。**
   Deep Agents Dictionary-based 子代理不会继承主 Agent middleware。当前主 Agent 的
   `ModelCallLimitMiddleware` 和 `ToolCallLimitMiddleware(tool_name="task")` 只能限制
   主 Agent，无法限制已启动子代理的 ReAct 循环。
2. **错误循环放大：预期错误被包装成普通工具结果。**
   图谱不可用、非法请求和查询失败返回 JSON envelope 后，模型仍可把它理解为
   “换一种方式继续尝试”，没有代码级终止状态。
3. **上下文成本放大：每轮重新携带完整工具历史。**
   大量错误工具结果进入 messages，使后续每次模型调用重复消费越来越大的 prompt。
4. **生命周期放大：阻塞链通过 `asyncio.to_thread(...)` 执行。**
   取消等待协程不会保证强制终止已经在线程池中运行的同步函数。缺少子代理预算时，
   根运行结束并不等于所有后代工作已经停止。
5. **测试盲区：现有测试把缺少 child middleware 当作契约。**
   测试只验证 factory 形状和正常返回，没有模拟持续工具请求、错误恢复、超时、取消或
   根运行结束后的后代调用。
6. **观测盲区：LangSmith 主要用于事后发现。**
   现有 trace 足以定位问题，但没有按子代理标识、终止原因和异常成本配置可操作告警。

一个最小复现实验已验证直接因果关系：父 Agent 同时设置任务和模型上限时，没有
middleware 的 Dictionary-based 子代理仍完成了 5 次工具调用；给该子代理增加官方
`ToolCallLimitMiddleware` 和 `ModelCallLimitMiddleware` 后，实际工具调用被限制为
2 次。

## 3. 官方指导与设计依据

本设计采用以下官方机制，不新增私有 Agent runtime：

1. Deep Agents Dictionary-based 子代理的 `middleware` 不继承主 Agent，需要在子代理
   spec 中显式配置。
2. Deep Agents fault tolerance 指南要求对 excessive calls 同时设置模型调用和工具
   调用上限。
3. LangChain built-in middleware 提供 run-scoped `ModelCallLimitMiddleware` 和
   `ToolCallLimitMiddleware`；工具可以配置全局上限和 named-tool 上限。
4. 重试只应用于明确的瞬态错误。鉴权、余额、非法参数、配置缺失和程序错误不得进入
   通用重试循环。
5. Deep Agents 的摘要和 filesystem offload 用于上下文工程，不能替代调用预算或
   deadline。
6. Async Subagents 适用于长时后台工作、中途 steering 和取消，但当前仍为 preview，
   且会引入独立线程和部署拓扑；本次明确不采用。
7. LangSmith cost tracking、metadata、alerts 和 rules 用于发现、筛选和通知异常；
   它们不是运行中的 kill switch。
8. Python `asyncio` 取消只能取消等待协程；已经在线程池中运行的 Future 通常不能被
   强制取消。因此本设计承诺“禁止启动后续工作，并通过单次调用超时收敛当前工作”，
   不承诺杀死任意阻塞线程。

当前环境使用 `deepagents==0.6.10`，已具备 Dictionary-based subagent `middleware` 和
`response_format` 能力；本设计不要求升级框架依赖。

官方参考：

- <https://docs.langchain.com/oss/python/deepagents/subagents>
- <https://docs.langchain.com/oss/python/deepagents/fault-tolerance>
- <https://docs.langchain.com/oss/python/deepagents/context-engineering>
- <https://docs.langchain.com/oss/python/deepagents/async-subagents>
- <https://docs.langchain.com/oss/python/langchain/middleware/built-in>
- <https://docs.langchain.com/langsmith/cost-tracking>
- <https://docs.langchain.com/langsmith/alerts>
- <https://docs.langchain.com/langsmith/rules>
- <https://docs.python.org/3.12/library/asyncio-task.html>
- <https://docs.python.org/3.12/library/concurrent.futures.html>

## 4. 目标与非目标

### 4.1 目标

1. 任何单次 `knowledge-graph-researcher` 运行都拥有独立、可测试的模型、工具、
   named-tool 和时间预算。
2. 在提高图谱回答成功率的前提下，允许一次可修复错误修正和一次替代检索，但任何恢复
   路径都不能绕过硬预算。
3. 不可修复错误、预算耗尽、deadline、取消和最终模型失败都产生确定的终止原因。
4. 知识图谱失败不会使主任务整体失败；主 Agent 必须明确披露证据缺口。
5. root 取消或子代理进入终止状态后，不再启动新的模型、Neo4j、embedding 或其他外部
   调用。
6. LangSmith 可以按子代理筛选运行，并看到预算、实际计数、耗时、错误分类和终止原因。
7. 用确定性回归测试证明失控循环被限制，而不是只检查 middleware 对象是否存在。

### 4.2 非目标

- 不改为 `CompiledSubAgent`、Async Subagent 或直接主 Agent 工具。
- 不拆分 `knowledge_graph_researcher.py`，不移动 `params/` 模块边界。
- 不新增自研配置框架、workflow router、后台任务管理器或私有 Agent 协议。
- 不修改 Desktop Host、Tauri MCP 控制面、assistant-ui stream 协议或 MCP Provider。
- 不改变 Neo4j 只读安全策略，不增加写能力。
- 不重建知识图谱，不建立新的 RAG 质量数据集或自动 evaluator。
- 不把 LangSmith 告警当作代码级预算的替代品。
- 不承诺强制终止任意已进入同步线程或远端服务的调用。

## 5. 保持不变的架构

公开运行路径保持为：

```text
主 Agent
  -> Deep Agents task
  -> Dictionary-based knowledge-graph-researcher
  -> inspect_knowledge_graph | search_knowledge_graph | query_knowledge_graph
  -> Neo4j / embedding / DeepSeek 只读研究路径
```

保持以下公开行为：

- `create_knowledge_graph_researcher() -> dict[str, object]` 仍是唯一公开 constructor。
- 子代理名称、description、三个 tool 名称、固定模型和 filesystem write deny
  permissions 保持兼容。
- constructor 和模块 import 继续是零 Neo4j I/O；连接保持延迟初始化。
- 主 Agent 仍通过官方 `task` 工具同步取得子代理结果。
- 主 Agent 的 `task` run limit 继续为 1，主 Agent model run limit 继续为 24。

允许的内部变化：

- constructor 返回值新增官方支持的 `middleware` 和 `response_format`。
- 模型客户端重试参数从 2 调整为 1。
- 单文件内新增私有预算常量、错误分类、运行守卫 middleware 和结构化结果类型。
- system prompt 从“建议最多调用”改为解释恢复策略和结果契约；真正的限制由代码执行。
- 现有错误 envelope 增加机器可判定的错误类别和终止提示。

## 6. 子代理预算

### 6.1 固定预算

每个子代理 run 使用以下成功率优先预算：

| 预算 | 上限 | 执行机制 |
| --- | ---: | --- |
| 模型调用 | 6 | child `ModelCallLimitMiddleware` |
| 所有 child tool 调用 | 3 | child global `ToolCallLimitMiddleware` |
| `query_knowledge_graph` | 2 | child named `ToolCallLimitMiddleware` |
| 子代理总 deadline | 180 秒 | run-local deadline guard |
| 单次模型请求 | 60 秒 | `ChatDeepSeek(timeout=...)` |
| 单次 Neo4j 查询 | 30 秒 | Neo4j `Query(timeout=...)` |
| 模型内部重试 | 1 次 | `ChatDeepSeek(max_retries=1)` |

“最多重试 1 次”表示初始请求失败后只允许再请求一次；provider/client 内部请求同样属于
真实外部消耗，不能通过内部重试绕过总体 deadline。

### 6.2 计数规则

- built-in middleware 的 run-scoped 计数是执行上限的事实源。
- 模型调用计数包括选择工具、错误恢复和最终总结所需的模型调用。
- global tool count 包括 child 暴露的全部工具，而不仅是 inspect、search、query。
  即使请求在进入工具实现前因终止状态被拒绝，也必须在 trace 中可见为 blocked attempt。
- system prompt 明确禁止使用与知识图谱研究无关的 built-in 工具，避免无关工具消耗
  成功率优先预算；真正的全局上限仍由 middleware 执行。
- named query count 限制实际 `query_knowledge_graph` 调用不超过 2 次。
- 同一个工具的 provider 内部重试不得被描述成新的“代理尝试”；追踪中应同时保留
  agent attempt 和 provider attempt 两种计数，避免低估真实外部请求。
- summarization、cache hit 或 prompt token 减少不能增加调用次数预算。

### 6.3 deadline 语义

180 秒是子代理的统一 admission deadline：

- 每次准备启动模型、工具、Neo4j、embedding 或其他外部操作前检查剩余时间。
- 新调用的超时不得超过 `min(该调用固定上限, deadline 剩余时间)`。
- 剩余时间小于等于零时，禁止启动新外部工作并进入 `timeout` 终止状态。
- 如果阻塞调用不能被 Python 强制杀死，等待方可以超时退出；底层调用仍必须受其自身
  60/30 秒超时约束。
- root cancellation 与 deadline 使用相同的 admission gate：两者都必须阻止后续调用。

## 7. 恢复与终止状态机

本次不引入 LangGraph 自定义工作流，但在现有 Agent middleware 和工具边界中维护
run-local guard 状态。

### 7.1 错误分类

| 分类 | 示例 | 恢复策略 |
| --- | --- | --- |
| `recoverable_query` | 可定位的 Cypher 语法、参数或 schema 使用错误 | 允许修正 1 次 |
| `no_evidence` | 合法查询无匹配、证据不足 | 允许替代检索 1 次 |
| `transient` | 明确的临时网络、限流或短暂服务错误 | 同一调用最多重试 1 次 |
| `fatal_auth` | 鉴权失败、权限失败 | 立即终止外部调用 |
| `fatal_quota` | 余额不足、配额耗尽 | 立即终止外部调用 |
| `fatal_config` | 必需配置缺失或非法 | 立即终止外部调用 |
| `fatal_backend` | 数据库不可达或确认不可用 | 立即终止外部调用 |
| `unexpected` | 未分类程序错误、不变量破坏 | 记录并向上暴露，不伪装成无证据 |
| `budget_exhausted` | 模型、工具或 query 达到上限 | 立即终止外部调用 |
| `timeout` | 总 deadline 或单次调用超时 | 立即终止外部调用 |
| `cancelled` | root 或子代理取消 | 清理后传播取消，不吞掉取消异常 |

### 7.2 成功率优先恢复

- 首次 `recoverable_query` 可以触发一次修正后的 query。
- 首次 `no_evidence` 可以使用剩余预算执行一次不同检索策略。
- 恢复必须基于工具返回中的可操作信息，不允许无变化地重复同一请求。
- 第二次同类失败后进入终止状态。
- 恢复、总结和替代检索全部共享 6/3/2/180 的同一预算。

### 7.3 终止门

进入 fatal、budget、timeout 或 cancelled 状态后：

- 不再实际访问 DeepSeek、Neo4j、embedding 或其他外部服务。
- 模型若再次请求工具，middleware 只返回已终止的机器可判定结果，不调用工具 handler。
- 除 cancelled 和 unexpected 外，保留至多一次最终总结机会。
- cancelled 必须在完成必要清理后重新抛出 `CancelledError`，不得转换成普通成功结果。
- unexpected 程序错误必须保留 error trace 并向上冒泡；主 Agent 的任务工具可以显示
  子代理失败，但不得伪造知识图谱结论。

## 8. 结果契约与主 Agent 行为

除 `cancelled` 和未处理的 `unexpected` 外，子代理通过 Deep Agents Dictionary
subagent 官方 `response_format` 向主 Agent 返回以下结构：

```json
{
  "status": "success | partial | no_evidence | unavailable | budget_exhausted | timeout",
  "summary": "基于实际证据生成的简洁结论",
  "evidence": [],
  "limitations": [],
  "termination_reason": "completed | ...",
  "attempts": {
    "model_calls": 0,
    "tool_calls": 0,
    "query_calls": 0,
    "provider_retries": 0
  },
  "elapsed_ms": 0
}
```

约束：

- `response_format` 使用模块内明确声明的 Pydantic 或等价强类型 schema；不得只依赖
  system prompt 要求模型输出 JSON。
- 结构化输出所需的模型调用仍计入 6 次总模型预算，不得拥有隐藏的额外调用额度。
- `success` 只能在有可引用图谱证据时使用。
- `partial` 必须同时包含已确认事实和明确 limitations。
- `no_evidence` 不得改写成“图谱证明不存在”。
- `unavailable` 必须区分 auth、quota、config 和 backend 类别，但不得泄漏密钥、完整连接串
  或敏感 provider 响应。
- `budget_exhausted` 和 `timeout` 必须保留已经取得的证据，不丢弃部分成果。
- `summary` 不得声称工具没有返回的事实。
- 大体量原始数据继续留在有界工具结果或 filesystem；最终返回保持简洁，避免把完整工具
  历史再次复制给主 Agent。

优先由最后一次模型调用生成该结果。若最终模型调用本身失败，run guard 使用已有工具结果和
终止状态生成确定性的降级结果；降级路径不得再调用模型。

主 Agent 收到非 success 状态后：

- 继续完成用户的整体任务。
- 明确说明知识图谱证据不完整、不可用或已达到预算。
- 可以使用本次任务中已有的其他证据，但不得把其他来源冒充为知识图谱证据。
- 不得再次委派同一个知识图谱子代理；主 Agent 的 `task` run limit 继续提供第二道保护。

## 9. Middleware 与工具职责

### 9.1 child built-in middleware

`create_knowledge_graph_researcher()` 返回的 `middleware` 至少包含：

- run-scoped `ToolCallLimitMiddleware`：所有 child tools 合计最多 3 次；
- named `ToolCallLimitMiddleware`：`query_knowledge_graph` 最多 2 次；
- run-scoped `ModelCallLimitMiddleware`：模型最多 6 次。

具体 `exit_behavior` 必须满足：

- 工具上限触发后不再执行真实工具，但允许模型生成一次最终部分结果；
- 模型上限触发后结束子代理，不继续请求模型；
- 并行 tool calls 不得使实际外部调用超过全局或 named 上限。

### 9.2 私有 run guard middleware

允许在同一个 `knowledge_graph_researcher.py` 中新增一个窄职责私有 middleware，且只能：

- 初始化 monotonic deadline；
- 维护错误分类、终止原因和 observability 计数；
- 在模型/工具调用前执行 admission check；
- 在终止状态下阻止真实外部调用；
- 在最终模型失败时生成确定性降级结果；
- 为当前 trace 添加脱敏 metadata。

它不得：

- 重新实现 Agent 循环、tool router、checkpoint、线程系统或任务队列；
- 替代 built-in model/tool call limit；
- 读取 Desktop Host/Tauri 生命周期状态；
- 管理本地 MCP 进程；
- 把运行状态存入模块级可变全局变量。

所有 guard 状态必须是 run-local，多个并发子代理运行之间不得共享预算、deadline 或终止
状态。实现应使用 LangChain 官方 middleware state/runtime 扩展点。

### 9.3 工具实现

- 三个现有工具继续负责只读校验、输入校验、结果裁剪和安全错误 envelope。
- 工具不得自行递归调用模型或其他图谱工具。
- 工具必须把错误映射到第 7.1 节的稳定类别。
- 不得捕获 `CancelledError` 并转换为普通 JSON。
- 只捕获已经明确理解并可以安全降级的异常；未知异常继续冒泡。
- 对 `asyncio.to_thread(...)` 的调用必须在进入前通过 admission check，并受剩余 deadline
  约束。实现不能宣称协程取消会杀死已经运行的线程。

## 10. LangSmith 可观测性与告警

### 10.1 Trace metadata

每个知识图谱子代理 run 至少记录：

- `lc_agent_name=knowledge-graph-researcher`；
- `budget_profile=kg-success-priority-v1`；
- 固定预算：model/tool/query/deadline；
- 实际 model/tool/query/provider retry 计数；
- elapsed time；
- final status 和 termination reason；
- error category；
- 是否使用了恢复查询、替代检索或确定性 fallback。

不得记录：

- API key、密码、完整连接串；
- 未裁剪的 prompt、数据库全文或用户秘密；
- provider 原始响应中可能含有的敏感 header。

### 10.2 Alerts 与 rules

项目运维文档必须说明如何创建以下 LangSmith project-scoped 监控：

- 知识图谱子代理 error/budget/timeout 终止告警；
- 接近或超过 180 秒的长延迟告警；
- 异常单 trace 成本告警；
- 按 `lc_agent_name` 和 termination reason 查询异常 runs 的保存查询或 automation rule。

阈值必须基于修复后的基线 trace 校准。部署初期至少使用本事故健康预算的保守上界，
不得等到再次出现数亿 token 才触发。外部 LangSmith 告警配置需要账户权限时，仓库提交
可复现配置步骤和验证证据，不提交凭据，也不伪装成已经自动配置成功。

## 11. 测试设计与验收标准

### 11.1 契约测试

更新现有错误契约：

- 删除“生产子代理不得有 middleware”的断言。
- 明确断言 child middleware 含 6 次模型、3 次全局 child tools 和 2 次 query 上限。
- 明确断言 constructor 使用官方 `response_format`，并验证 success/partial/error
  payload 都通过 schema 校验。
- 断言 DeepSeek `timeout=60.0`、`max_retries=1`。
- 保持三个工具、模型名、permissions 和 constructor 零 I/O 契约。

### 11.2 失控与恢复测试

使用确定性 fake model/tool，不调用真实外部服务：

1. **无限工具请求**
   - fake model 永远请求图谱工具；
   - 实际模型调用不超过 6；
   - 实际 child tool 调用不超过 3，因此图谱工具调用也不超过 3；
   - 实际 query 不超过 2；
   - 最终状态为 `budget_exhausted` 或合法 partial fallback。
2. **首次查询错误后恢复**
   - 第一次返回可修复查询错误；
   - 第二次修正调用成功；
   - 最终为 success，且没有第三次 query。
3. **无证据替代检索**
   - 第一次无证据；
   - 只允许一次不同策略；
   - 再次无证据后返回 `no_evidence`。
4. **致命错误**
   - auth、quota、config、backend 各至少一个参数化案例；
   - 致命结果出现后，外部调用计数不再增长；
   - 返回脱敏的 unavailable/partial 结果。
5. **最终模型失败**
   - 工具已有部分证据；
   - 最终模型抛出允许降级的 provider error；
   - 代码不再调用模型并返回合法 fallback。

### 11.3 deadline 与取消测试

- 使用可控 clock 验证 180 秒后不再启动新模型或工具调用。
- 验证每次调用收到的 timeout 不大于剩余 deadline。
- 取消 root/subagent 后，后续外部调用计数保持不变。
- 验证 `CancelledError` 在清理后继续传播。
- 使用阻塞 fake 验证规范只承诺“不再启动新工作”；测试不得依赖 Python 强杀线程。
- 追踪夹具验证 root 结束后不会出现新的子代理模型/tool spans。

### 11.4 可观测性测试

- fake trace 中包含预算、实际计数、elapsed、status、termination reason 和 error category。
- metadata 不包含 API key、密码或完整 URI。
- 正常 success、恢复 success、fatal、budget、timeout 和 fallback 都有稳定终止原因。

### 11.5 回归与可选 E2E

必跑：

```powershell
cd apps\agent-server
uv run python -m pytest -q
```

至少单独记录新增安全测试的执行结果。真实 Neo4j/DeepSeek 验证只在本机凭据和服务都可用
时运行，属于有条件 E2E：

- 证明正常图谱问题可以在 6/3/2/180 预算内成功；
- 证明一次可修复错误仍能恢复；
- 记录脱敏 trace ID、实际调用数、token、成本和耗时；
- 缺少凭据或服务时必须明确标记为 blocked/skipped，不得以 mock 冒充真实验收。

## 12. 文件改动范围

预计修改：

- `apps/agent-server/app/agent/params/subagents/knowledge_graph_researcher.py`
- `apps/agent-server/tests/agent/test_knowledge_graph_researcher_contract.py`
- `apps/agent-server/tests/agent/test_subagent_stream.py`
- `apps/agent-server/tests/agent/test_execution_limits.py`
- 按测试组织需要新增一个聚焦知识图谱预算/取消的测试文件
- `docs/architecture/windows-desktop-agent-core-loop.md`
- `docs/DEVELOPMENT_TESTING.md`

只有实现证明现有测试文件无法清晰承载 deadline、取消和 fallback 场景时才新增测试文件。
不修改 Desktop Host、Tauri、MCP providers 或共享 MCP 配置。

## 13. 实施顺序

1. 先把事故复现固化为失败测试，证明 parent limit 不约束 child。
2. 增加 child built-in model/tool/query limits，使无限循环测试转绿。
3. 增加 run-local deadline/termination guard 和错误分类测试。
4. 收紧 provider retry，并实现成功率优先的一次修正和一次替代检索。
5. 实现结构化结果与最终模型失败的确定性 fallback。
6. 添加 LangSmith metadata，验证脱敏和终止原因。
7. 更新架构、开发测试和告警配置说明。
8. 运行 Agent Server 全量测试。
9. 条件允许时执行真实 Neo4j/DeepSeek E2E，并记录脱敏证据。

实现应遵循 TDD；每一步先产生能证明事故或边界的失败测试，再做最小生产改动。

## 14. 完成定义

只有同时满足以下条件，才能宣称修复完成：

- 子代理自身的 6/3/2 硬限制在真实 Deep Agents 组装路径中生效。
- 无限工具请求测试无法突破模型、工具和 query 上限。
- 180 秒 deadline 和取消都能阻止后续外部调用。
- 可修复错误和无证据路径各保留一次恢复机会。
- fatal、budget、timeout 和最终模型失败均产生合法、脱敏的部分结果。
- 主 Agent 能继续完成任务并披露知识图谱证据缺口。
- LangSmith trace 可按子代理筛选并包含完整预算/终止 metadata。
- Agent Server 全量测试通过。
- 架构和开发测试文档与实际行为一致。
- 真实 E2E 若未执行，交付说明明确记录阻塞条件，不把能力描述为已验证。

## 15. 已知残余风险

- Dictionary-based ReAct 仍由模型决定具体工具顺序；硬预算限制最坏成本，但不保证每次都
  选择最佳恢复策略。
- 同步 `to_thread` 工作不能被 Python 可靠强杀；单次 provider/Neo4j timeout 是最后一道
  收敛边界。
- LangSmith alerts 受项目配置、采样、聚合延迟和账户权限影响，不能替代代码限制。
- 6/3/2/180 是成功率优先的初始配置，需要根据修复后的真实 trace 评估；任何放宽都必须
  更新 spec、测试和告警阈值，不能只改提示词。
- 当前不建立知识图谱质量数据集，因此本次验收证明“有界、可恢复、可观测”，不证明所有
  图谱问题的答案质量达到产品化标准。
