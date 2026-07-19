# Knowledge Graph Researcher 全面加固设计

Owner: OpenDesign Team
Status: 设计已批准；尚未实施
Date: 2026-07-19
Process: Superpowers brainstorming

## 1. 决策摘要

本设计采用“**保留官方集成架构，在现有单文件内全面加固**”方案，修复
`knowledge-graph-researcher` 与本机 Docker Neo4j 的真实连接、Neo4j 2026 兼容性、
工具返回契约和真实端到端验证缺口。

- 保留 Deep Agents Dictionary-based `knowledge-graph-researcher`、三个现有工具、固定
  DeepSeek 模型、OpenAI embedding 和 factory 注册方式。
- Neo4j 仍是 Agent Server 内部只读资源，不改造成 MCP Provider，不由 Tauri 管理。
- 生产实现继续集中在
  `apps/agent-server/app/agent/params/subagents/knowledge_graph_researcher.py`，只整理私有
  辅助结构，不新增 connector framework、workflow router 或独立 runtime 包。
- 三个工具统一返回不超过 40,000 字符的合法 JSON，明确区分 `ok`、
  `invalid_request` 和 `unavailable`。
- 修复 Neo4j 2026 LOOKUP index 可空字段、Map 文本序列化、full-text 查询和子查询作用域
  兼容性。
- 保留现有 assistant-ui / LangChain 官方 subagent stream；前端先通过确定性夹具和真实
  端到端联调验证，只有失败时才修改绑定或 renderer。
- 真实联调同时调用 DeepSeek、OpenAI embedding 和本机 Docker Neo4j，不以 mock 结果
  代替最终验收。
- 本机连接凭据写入被 Git 忽略的 Agent Server `.env`；仓库只提交无密码模板、校验逻辑
  和脱敏证据。

本文是
`docs/superpowers/specs/2026-07-11-knowledge-graph-researcher-design.md` 的加固补充。
两者冲突时，以本文的配置校验、返回契约、错误处理、Neo4j 2026 兼容和真实验收要求为准；
原设计的产品定位、三个工具、只读边界和官方前端集成继续有效。

## 2. 背景与已确认故障

实现已经具备完整的子代理、Neo4jGraph/Neo4jVector/GraphCypherQAChain 和 assistant-ui
展示骨架，但预实施诊断确认真实运行路径仍有以下问题：

1. `neo4j-opendesign` 容器运行且 Bolt 端口可达；使用容器现有认证做只读连接探测成功。
2. `apps/agent-server/.env` 和 `.env.example` 没有四个 `NEO4J_*` 变量。生产
   `inspect_knowledge_graph` 因此只返回泛化的不可用文本。
3. Neo4j 2026 的默认 LOOKUP index 会返回 `labelsOrTypes=null`、`properties=null`；
   `_index_capability` 直接迭代这些字段会抛出 `TypeError`。
4. `inspect()` 对已经序列化的 JSON 直接执行 `[:40000]`。真实 schema 超过限制时返回
   无法解析的半截 JSON。
5. full-text 查询使用 `toString(properties(node))`。Neo4j 2026 不接受将 Map 传给该函数，
   导致真实全文检索失败。
6. full-text/hybrid wrapper 仍可能产生无作用域 `CALL { ... }` 弃用警告；应使用 Neo4j
   2026 推荐的作用域形式。
7. 三个工具捕获的异常集合不一致；部分程序错误被伪装成“没有证据”，部分驱动错误直接
   泄漏到底层工具错误。
8. 现有 frontend 代码和测试符合官方 subagent streaming 结构，但诊断时 Agent Server
   2024 端口没有监听，因此尚无真实模型、真实 Neo4j 和真实浏览器串联证据。

这些问题说明当前状态是“架构接线基本正确，但真实后端能力不可用，真实 UI 联调未证实”，
不得在修复和验收完成前描述为完全可用。

## 3. 目标与非目标

### 3.1 目标

1. 使用本机忽略文件中的明确环境变量连接当前 Docker Neo4j。
2. 让三个现有工具在 Neo4j 2026 Community 上稳定工作。
3. 为模型和前端提供统一、合法、有界、可判定的工具返回契约。
4. 对预期的配置、数据库和模型失败做安全降级，同时让真实程序缺陷可见。
5. 保持所有动态 Cypher 的代码级只读保护、READ access、timeout、行数和路径深度限制。
6. 真实验证 full-text、vector/hybrid、Text2Cypher、主 Agent 委派和 assistant-ui 展示。
7. 保持 Agent Server、Desktop Host、Tauri 和 MCP Provider 的正式架构边界。

### 3.2 非目标

- 不导入、构建、重建或修改知识图谱。
- 不创建、删除或修改 Neo4j index、constraint、node、relationship、user 或 role。
- 不把 Neo4j 改造成 MCP/FastMCP Provider，也不修改 `.mcp.json`。
- 不让 Agent Server 读取 Docker container ID、进程、端口映射或生命周期状态。
- 不新增知识库管理界面、第二条 stream、私有子代理事件或前端 Agent 状态机。
- 不重写现有 GraphRAG 策略，不引入新的 retriever framework 或模型路由层。
- 不在本次建立检索质量数据集、自动 evaluator 或知识合规门禁。
- 不顺带修改当前工作树中与知识图谱无关的审批、Desktop 或测试改动。

## 4. 方案比较与选择

### 方案 A：现有单文件原位全面加固（已选择）

保持公开接口和官方框架接线，只修正内部配置、能力发现、查询兼容、序列化、错误边界和
测试。优点是风险和迁移成本最低，能直接解决已复现问题；缺点是单文件仍较大，需要通过
清晰的私有分区和小型数据结构维持可读性。

### 方案 B：拆成独立 Knowledge Graph 包（拒绝）

配置、连接、查询和序列化可以拥有更强模块边界，但会扩大本次改动面，并使
`params/subagents` 更接近业务 connector/runtime 框架，偏离当前薄参数适配层约束。

### 方案 C：改造成 Neo4j MCP Provider（拒绝）

协议边界明确，但会引入新的进程、配置和生命周期管理。Neo4j 当前是子智能体内部只读
资源，不是面向用户安装和管理的工程软件连接器；该方案复杂度过高且职责错位。

## 5. 架构与职责边界

公开运行路径保持为：

```text
主 Agent
  -> Deep Agents task
  -> knowledge-graph-researcher
  -> inspect_knowledge_graph | search_knowledge_graph | query_knowledge_graph
  -> Neo4j 内部只读资源
```

### 5.1 Agent Server

- `create_knowledge_graph_researcher() -> dict[str, object]` 是唯一公开 constructor。
- 子代理名称、description、system prompt、固定 `deepseek-v4-flash`、三个 tools、无
  `response_format` 和 filesystem write deny permissions 保持兼容。
- `factory.py` 只注册 constructor，不读取 Neo4j 配置、不建立连接、不传模型环境。
- Neo4j 连接继续延迟到首次工具调用；模块 import、constructor 和 Agent assembly 必须是
  零数据库 I/O。
- 单文件内部按以下私有职责排序，不要求拆出新文件：
  1. 常量、Pydantic inputs 与内部 dataclasses；
  2. Neo4j 配置加载和校验；
  3. Cypher 只读校验与安全 driver/graph wrapper；
  4. schema/index capability 与 cache；
  5. Document 标准化、预算和 JSON envelope；
  6. inspect/search/query runtime；
  7. tools 与子代理 constructor。

### 5.2 Desktop Host

- 继续使用 `useStreamRuntime` 和单一 `AssistantRuntimeProvider`。
- 继续通过 `useLangChainSubagents` 读取 discovery snapshot，以父 `task` tool-call ID 匹配
  `subagent.id`。
- 继续通过 `useMessages(stream, subagent)`、`useToolCalls(stream, subagent)`、
  `convertLangChainBaseMessage` 和 `ReadonlyThreadProvider` 渲染作用域 transcript。
- frontend 不查询 Neo4j、不持有凭据、不解释新的私有 payload，也不建立第二条连接。

### 5.3 Tauri 与 MCP Providers

Tauri 继续只管理第一方本地 MCP provider 生命周期；本次不增加 Neo4j command、sidecar、
health route 或 process state。现有 RFEM 等 MCP provider 不受影响。

## 6. 配置与秘密管理

Agent Server 使用以下环境变量：

```text
NEO4J_URI
NEO4J_USERNAME
NEO4J_PASSWORD
NEO4J_DATABASE
DEEPSEEK_API_KEY
OPENAI_API_KEY
```

### 6.1 本机配置

- 实施时从当前 Docker 容器的既有认证配置取得 Neo4j 值，并写入被 Git 忽略的
  `apps/agent-server/.env`。
- 不把密码复制到 spec、测试快照、日志、终端总结、截图或提交记录。
- `.env.example` 增加四个无秘密模板值；默认 URI 使用 loopback Bolt 地址，密码使用明显
  占位符。
- Agent Server 不自动调用 Docker CLI，也不从 Docker Desktop 状态推导运行配置。

### 6.2 启动与调用时机

- `DEEPSEEK_API_KEY` 和 `OPENAI_API_KEY` 继续满足 constructor 的现有固定模型初始化。
- `NEO4J_*` 在首次知识图谱工具调用时统一校验。缺失时返回
  `neo4j_configuration_missing`，只列出缺失变量名。
- URI、用户名、密码和 database 不进入 tool arguments、Document metadata、subagent
  messages 或 frontend stream。

### 6.3 数据库最小权限说明

所有应用查询仍使用 READ access 和代码级只读 wrapper。本次按已确认范围复用当前本机
Docker 认证，不创建或修改数据库用户/角色；因此“数据库账户级最小权限”不是本次已完成
能力。可提供专用只读账户的部署应优先使用该账户，但该部署工作不阻塞本机功能修复。

## 7. 能力发现与缓存

### 7.1 Index 标准化

`_index_capability` 必须对 Neo4j 返回值进行类型安全标准化：

- `labelsOrTypes is null` -> `()`；
- `properties is null` -> `()`；
- 缺失或非 Mapping 的 `options/indexConfig` -> 空配置；
- vector dimensions 和 similarity function 只有存在且可转换时才写入；
- LOOKUP index 可以出现在 inspect 结果中，但不能误参与 VECTOR/FULLTEXT 匹配。

单个异常 index record 不得产生半初始化对象。结构字段不可解释时，能力发现返回稳定的
`capability_discovery_failed`，而不是泄漏原始 record 或忽略程序错误。

### 7.2 Schema 与 fingerprint

- 保留 300 秒 schema/index TTL 和显式 `refresh`。
- fingerprint 继续基于完整标准化 schema 与 indexes，而不是基于预算后的展示子集。
- fingerprint 变化时清除 `Neo4jVector` cache 和 `GraphCypherQAChain` cache。
- cache 更新应在完整 capability snapshot 构造成功后原子替换；失败时不写入半成品。

## 8. 统一工具响应契约

三个工具均返回 JSON 字符串。顶层字段固定为：

```json
{
  "status": "ok",
  "operation": "inspect",
  "fingerprint": "sha256-or-null",
  "data": {},
  "error": null,
  "truncated": false,
  "counts": {}
}
```

约束：

- `status` 仅允许 `ok`、`invalid_request`、`unavailable`。
- `operation` 仅允许 `inspect`、`search`、`query`。
- `fingerprint` 在 capability 可用时为完整指纹，否则为 `null`。
- 成功时 `error=null`；失败时 `data=null`。
- 无匹配证据是 `status=ok` 且 document count 为零，不是服务不可用。
- `truncated` 只描述返回展示是否因预算省略数据；不能表示数据库查询本身失败。
- `counts` 使用 operation 对应的 `total`、`returned`、`omitted` 等整数统计。
- 输出必须小于或等于 `_MAX_EVIDENCE_CHARS = 40000`，并且始终能被标准 JSON parser
  完整解析。

### 8.1 Inspect data

`inspect` 的 `data` 包含：

- 标准化 indexes；
- 结构化 schema 的有界、确定性条目；
- schema/index 总数与返回数。

schema 先转换成稳定排序的完整条目，再逐项加入预算。不能对最终 `json.dumps()` 结果做
字符串切片。若单个条目本身超过剩余预算，该条目整体省略并计入 `omitted`。

### 8.2 Search/query data

`search` 和 `query` 的 `data.documents` 使用现有 `Document` 语义，至少包含：

- 有界 `content`；
- 已清理 `metadata`；
- strategy、fingerprint、稳定来源标识和可用分数。

Document 数、单文档字符数和总字符数继续受现有上限约束。去重、排序和截断必须是
确定性的；Map、list 和 tuple 值用合法 JSON 文本表示，不依赖 Python `repr`。

`query` 的 `data` 还包含经过 `_validate_cypher` 确认的实际 generated Cypher，供子代理和
frontend 审查执行轨迹。只返回最终执行的单条查询，不返回模型 reasoning、完整 prompt 或
未通过校验的候选文本。

### 8.3 预算算法

1. 先创建带空 data collection、完整统计和 envelope 的合法 JSON。
2. 按稳定顺序尝试加入一个完整条目并重新计算实际序列化长度。
3. 超出预算时不加入该条目，增加 `omitted` 并设置 `truncated=true`。
4. 所有条目处理完后执行一次最终序列化和断言；断言失败属于程序错误，不能降级为
   `unavailable`。

## 9. 三个工具的运行设计

### 9.1 `inspect_knowledge_graph`

- 不调用 DeepSeek 或 OpenAI。
- 懒连接 Neo4j，刷新或读取 capability cache。
- 返回合法、有界的 schema/index envelope。
- 配置、认证、连接和 capability discovery 失败按第 10 节返回安全错误。

### 9.2 `search_knowledge_graph`

保留 `similarity`、`mmr`、`fulltext`、`hybrid`、`vector_cypher` 和
`hybrid_cypher` 策略。

- full-text 直接使用真实 Neo4j index，不调用 embedding。
- full-text Cypher 返回 `properties(node|relationship) AS text` 和独立 metadata；Python
  将 Map 标准化为 JSON 文本，不再调用 `toString(Map)`。
- Neo4j 子查询使用显式作用域形式，例如 `CALL () { ... }`，消除 2026 弃用警告。
- vector/MMR/hybrid 使用真实 `OpenAIEmbeddings(text-embedding-3-small)`。
- 使用 vector index 前调用真实 query embedding 并核对维度。
- hybrid 继续要求 vector/full-text 的 entity type、label/type 和 indexed property 兼容。
- 自定义 `retrieval_query` 在传给 Neo4jVector 前经过同一只读 Cypher 校验。
- 只使用现有 index；禁止任何 index 创建、写 embedding 或 `add_*` API。

### 9.3 `query_knowledge_graph`

- 使用固定真实 `ChatDeepSeek(model="deepseek-v4-flash")` 和实时 schema 延迟创建
  `GraphCypherQAChain`。
- 保留 `validate_cypher=True`、`return_direct=True`、
  `return_intermediate_steps=True`、有界 `top_k`。
- `allow_dangerous_requests=True` 仅满足官方 chain 显式 opt-in，不放宽应用权限。
- chain 的 graph 始终是 `_ProtectedNeo4jGraph`；所有生成 Cypher 在 driver 调用前经过
  `_validate_cypher`。
- 从 `intermediate_steps` 提取实际执行的 Cypher，经再次校验后写入 `data.cypher`；不得把
  model reasoning 或 prompt 序列化到 tool output。
- chain 的 result 无论是 list、Mapping、标量还是空值，都先按明确规则标准化，再转换为
  `Document`；模型生成合法查询但无结果时返回成功空集合。

## 10. 错误、异常与脱敏

### 10.1 `invalid_request`

| 稳定 code | 场景 |
| --- | --- |
| `invalid_parameters` | k/fetch_k/lambda、问题文本或参数形态非法 |
| `index_unavailable` | 指定 index 不存在、非 ONLINE 或类型错误 |
| `index_incompatible` | hybrid index pair 不兼容 |
| `embedding_dimension_mismatch` | 查询 embedding 与 vector index 维度不一致 |
| `unsafe_query` | retrieval/generated Cypher 被只读规则拒绝 |

Pydantic 在工具调用边界产生的 schema validation error 仍由 LangChain 标准 tool error
处理；进入 runtime 后的领域校验使用上述 envelope。

### 10.2 `unavailable`

| 稳定 code | 场景 |
| --- | --- |
| `neo4j_configuration_missing` | 一个或多个 `NEO4J_*` 缺失 |
| `neo4j_unavailable` | 认证、连接、路由、超时或 driver 不可用 |
| `capability_discovery_failed` | schema/index discovery 无法完成 |
| `embedding_unavailable` | OpenAI embedding 调用失败 |
| `model_unavailable` | DeepSeek Text2Cypher 调用失败 |
| `query_execution_failed` | 已通过校验的只读查询在 Neo4j 执行失败 |

错误对象固定为：

```json
{
  "code": "neo4j_unavailable",
  "message": "Knowledge graph is temporarily unavailable.",
  "retryable": true
}
```

公开 message 不包含驱动堆栈、Cypher 内部异常全文、数据库地址、用户名、密码、API key、
认证头或环境变量值。内部日志可以保留异常类型和必要上下文，但必须经过统一 secret
redaction。

### 10.3 捕获边界

- 只捕获明确的配置、Neo4j driver/query、DeepSeek 和 OpenAI provider 异常。
- `TypeError`、`AssertionError`、不变量破坏和未知异常不再被解释为“没有证据”；它们向上
  抛出并进入 LangGraph/assistant-ui 标准工具错误展示。
- 不在本模块新增通用自动重试器。模型继续使用现有官方 client retry 配置；只读真实验收
  若遇外部瞬时故障，可以重新执行并如实记录。

## 11. 只读与资源安全

现有多层保护继续作为硬性要求：

1. `_validate_cypher` 拒绝写入、管理、多语句、非 allowlist procedure 和无界路径。
2. `_ReadOnlyDriver` 使用 Neo4j `READ_ACCESS`/read routing。
3. `_ProtectedNeo4jGraph` 是 GraphCypherQAChain 和 Neo4jVector 的唯一 graph/driver 入口。
4. 参数通过 driver parameters 绑定，不拼接用户值。
5. transaction timeout 30 秒，最大返回行 50，最大路径深度 6。
6. 最大 evidence documents 20，单文档 6,000 字符，总返回 40,000 字符。
7. full-text procedure allowlist 只含 node/relationship query procedures。
8. 不调用 Neo4j 写 API、APOC、GDS、自定义 procedure 或 schema/admin command。

真实联调前后记录 node count、relationship count 和 index fingerprint；三者必须保持不变。
这证明本次联调没有产生数据库写入，但不替代账户级最小权限。

## 12. assistant-ui 子代理展示

### 12.1 官方数据流

```text
LangGraph root stream
  -> SubagentDiscoverySnapshot keyed by parent task tool-call ID
  -> TaskSubagentToolUI
  -> useMessages(stream, subagent) / useToolCalls(stream, subagent)
  -> ReadonlyThreadProvider
  -> nested messages, reasoning and tool UIs
```

不得创建自定义 event parser、subagent API、第二个 stream 或前端持久化 store。

### 12.2 状态与交互验收

- `running`：默认展开并持续显示作用域消息和工具。
- `complete`：首次状态转换时自动折叠一次，之后尊重用户手动操作。
- `error`、`cancelled`：保持展开并显示真实原因。
- 多个 subagent 只按各自 tool-call ID 匹配，不串流、不重复卡片。
- 展开后可查看委派任务、子代理消息、三个知识图谱工具、参数、只读 Cypher、结果、证据、
  分数、错误和最终总结。
- 子代理作用域消息不混入根消息；折叠/展开不启动新连接或重复执行工具。
- 历史 hydration 继续由官方 checkpoint 和 runtime extras 恢复。

### 12.3 修改策略

当前 frontend 生产组件先保持不变。先增加官方形态的确定性测试并执行真实浏览器联调：

- 若全部通过，只提交测试和验证证据；
- 若失败，只修正 `task` tool-call ID 绑定、官方 selector 使用、消息转换或 card renderer；
- 不以真实模型输出偶然格式为由新增私有 protocol 或平行状态机。

## 13. 测试与真实验收

### 13.1 Agent Server 单元测试

至少覆盖：

1. 四个 Neo4j 环境变量的缺失集合与无秘密错误。
2. LOOKUP index 的 null fields、普通 RANGE/TEXT/FULLTEXT/VECTOR index 和 malformed record。
3. capability TTL、fingerprint、刷新和 cache invalidation。
4. inspect 大 schema 的稳定排序、统计、整条目省略、40,000 字符边界和合法 JSON。
5. Document Map/list/tuple 标准化、去重、单文档与总预算。
6. full-text node/relationship query 不含 `toString(properties(`，并使用兼容的作用域语法。
7. similarity、MMR、full-text、hybrid、VectorCypher、HybridCypher 和 Text2Cypher。
8. index 类型/状态/兼容性、embedding dimension 和 retrieval Cypher 校验。
9. `ok` 空证据与 `invalid_request`/`unavailable` 的稳定 envelope。
10. 所有公开错误和日志不包含 Neo4j password、API keys 或认证值。
11. 已知 provider/driver 异常安全映射；`TypeError`/`AssertionError` 等程序错误向上抛出。
12. constructor、三个 tool names、固定模型、permissions、factory 和 assembly 兼容。
13. module import、constructor 和 assembly 零 Neo4j I/O。

### 13.2 Docker + 外部模型真实集成

真实测试使用本机 `neo4j-opendesign`、`.env` 中现有凭据、真实 DeepSeek 和真实 OpenAI：

1. 连接性探测和 database 选择成功。
2. `inspect_knowledge_graph` 返回 `status=ok`、合法 JSON、在线 indexes 和 schema counts。
3. 使用现有 FULLTEXT index 返回至少一条真实证据。
4. `text-embedding-3-small` 实际维度与现有 VECTOR index 一致，并完成 similarity。
5. 使用 compatible indexes 完成 hybrid；若真实库没有兼容 pair，验收必须明确失败，不能以
   mock 代替。
6. DeepSeek 为一个确定的结构化问题生成 Cypher，并经保护 wrapper 返回真实记录。
7. 直接向 validator 提交写 Cypher，确认在 driver 调用前拒绝。
8. 测试前后 node、relationship 和 index fingerprint 不变。

该测试可使用显式 integration marker/命令与环境前置检查，避免在无外部服务的普通单元
测试中误消费 API；但本次发布验收必须实际运行，不能只保留为 skip。

### 13.3 主 Agent 与真实浏览器 E2E

1. 启动真实 LangGraph Agent Server 和 Desktop Host。
2. 发送明确要求主 Agent 委派 `knowledge-graph-researcher` 的只读任务。
3. 任务至少触发 inspect 和一种搜索，并包含一次真实 Text2Cypher；必要时分为两个稳定
   prompt，避免把所有策略强塞进单次自然语言决定。
4. 验证父 `task` 卡片只出现一次，运行中展开，完成后自动折叠。
5. 重新展开，确认 scoped messages、工具参数、Cypher、JSON 结果、证据和总结存在。
6. 运行一个可控失败场景，确认错误卡片保持展开且不泄漏秘密。
7. 在 1440x900 和 620x800 检查可读性、键盘展开和无内容遮挡，并保存脱敏截图。
8. 主 Agent 最终回答应基于真实图谱证据，不能声称执行了写入或未发生的检索。

### 13.4 回归命令

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest -q

cd D:\AI\Opendesign\apps\desktop-host
npm test
npm run build

cd D:\AI\Opendesign
.\scripts\smoke-mainline-local.ps1
graphify update .
```

实施计划必须补充精确的 live integration 命令和所需 marker；执行记录应注明外部模型、
Neo4j、浏览器和任何环境阻塞，不得把未运行步骤写成通过。

## 14. 预期代码与文档归属

### 14.1 必改

- Agent Server 的现有知识图谱单文件：配置校验、Neo4j 2026 兼容、统一 envelope、异常边界。
- Agent Server 对应单元和 integration tests。
- Agent Server `.env.example`；本机忽略的 `.env` 只写实际秘密，不提交。

### 14.2 按验证结果修改

- Desktop subagent tests 必须增加官方形态的确定性覆盖。
- Desktop 生产 renderer 仅在测试或真实 E2E 证明不符合第 12 节时修改。

### 14.3 实现完成后同步

- `apps/agent-server/CONTEXT.md`：真实配置、响应和验证入口。
- `apps/desktop-host/CONTEXT.md`：若用户可见行为或测试入口变化。
- `docs/architecture/windows-desktop-agent-core-loop.md`：只记录实际完成能力和正式边界。
- `docs/DEVELOPMENT_TESTING.md`：单元、Docker/model integration 和 browser E2E 命令。
- `docs/current-architecture.md`：仅当其现状描述需要同步时更新。

知识图谱导入、重建、embedding 写入、index 生命周期、独立知识管理 UI 和自动质量评测
继续明确标为未完成。

## 15. 完成标准

本修复只有同时满足以下条件才可称为完成：

1. 本机 Agent Server 能从忽略的 `.env` 连接当前 Docker Neo4j。
2. 三个公开工具保持兼容并返回统一、合法、有界 JSON。
3. inspect、真实 full-text、真实 OpenAI vector/hybrid 和真实 DeepSeek Text2Cypher 通过。
4. 所有查询保持只读，联调前后 node/relationship/index fingerprint 不变。
5. 主 Agent 真实委派子智能体并基于真实证据完成回答。
6. assistant-ui 卡片按 tool-call ID 正确展示 scoped stream、嵌套工具和所有终态。
7. Agent Server 全量测试、Desktop 全量测试和 production build 通过。
8. 文档只把实际验证过的能力标为完成，并记录未完成边界。
9. 日志、工具返回、截图、测试输出和 Git 历史中没有凭据或 API key。

若外部模型、Docker 或 Agent Server 无法运行，必须报告阻塞；不能以 mock-only 测试替代
上述真实完成标准。

## 16. 已关闭问题

本设计没有待决定的开放问题。已确认：

- 采用全面加固而非仅修后端或最小补丁；
- 生产实现保持单文件；
- 三个工具统一使用 JSON status envelope；
- 预期错误安全降级，程序错误继续抛出；
- 本机 `.env` 使用当前 Docker 凭据，仓库不提交秘密；
- 真实联调同时调用 Docker Neo4j、DeepSeek 和 OpenAI embedding；
- frontend 保留官方 assistant-ui/LangChain 架构，验证失败才修改生产 renderer；
- 不新增 Neo4j MCP Provider、Docker lifecycle coupling、私有 stream 或数据库写入能力。

## 17. 官方参考

- Deep Agents Dictionary-based subagents：
  <https://docs.langchain.com/oss/python/deepagents/subagents#subagent-dictionary-based>
- Deep Agents subagent streaming：
  <https://docs.langchain.com/oss/python/deepagents/frontend/subagent-streaming>
- assistant-ui LangChain runtime：
  <https://www.assistant-ui.com/docs/runtimes/langchain>
- assistant-ui multi-agent Tool UI：
  <https://www.assistant-ui.com/docs/tools/multi-agent>
- assistant-ui `ReadonlyThreadProvider`：
  <https://www.assistant-ui.com/docs/api-reference/providers/ReadonlyThreadProvider>
- LangChain Neo4j integrations：
  <https://python.langchain.com/docs/integrations/graphs/neo4j_cypher/>
- Neo4j Cypher `CALL` subqueries：
  <https://neo4j.com/docs/cypher-manual/current/subqueries/call-subquery/>
- Neo4j full-text indexes：
  <https://neo4j.com/docs/cypher-manual/current/indexes/semantic-indexes/full-text-indexes/>
