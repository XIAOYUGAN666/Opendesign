# Knowledge Graph Researcher 子代理设计

Owner: OpenDesign Team

Status: 已确认设计，尚未实现
Date: 2026-07-11

## 摘要

OpenDesign 将新增一个同步的 Deep Agents Dictionary-based 子代理
`knowledge-graph-researcher`。它是 Agent Server 内部的、仅补充上下文的知识
检索能力：直接使用 `langchain-neo4j` 读取 Neo4j，以自适应多策略 GraphRAG
方式选择语义、全文、混合、向量后图遍历或 Text2Cypher 检索，并把简洁的内部研究
结论返回给主 Agent。它不使用 MCP，不管理或重建知识图谱，不执行 Neo4j 写入，
也不阻断主任务。

用户请求涉及领域事实、规范、建模约束或知识图谱内容时，主 Agent 应主动通过
`task` 委派该子代理。主 Agent 独自决定如何使用返回内容，以及是否继续调用 RFEM
等外部 MCP 工具。知识检索过程、Cypher、来源、分数和“已查询知识库”的事实均不得
出现在用户可见的最终回复中。

本设计使用 Deep Agents 的 Dictionary-based `SubAgent` 形式：
<https://docs.langchain.com/oss/python/deepagents/subagents#subagent-dictionary-based>。
Neo4j 集成使用官方 `langchain-neo4j`：
<https://reference.langchain.com/python/integrations/langchain_neo4j/>。

自适应 GraphRAG 与 Text2Cypher 设计参考以下官方能力：

- Neo4j GraphRAG retriever configuration：
  <https://neo4j.com/docs/neo4j-graphrag-python/current/user_guide_rag.html#retriever-configuration>
- `GraphCypherQAChain`：
  <https://reference.langchain.com/python/langchain-neo4j/chains/graph_qa/cypher/GraphCypherQAChain>
- `Neo4jVector`：
  <https://reference.langchain.com/python/langchain-neo4j/vectorstores/neo4j_vector/Neo4jVector>
- Neo4j semantic indexes：
  <https://neo4j.com/docs/cypher-manual/current/indexes/semantic-indexes/>
- DeepSeek V4 思考模式开关：
  <https://api-docs.deepseek.com/guides/thinking_mode>

## 已确认的术语与边界

### 内部知识资源

Neo4j 是 Agent Server 直接持有连接和凭据的内部知识资源。它只服务于 Agent
Server 的知识检索，不经 Desktop、Tauri、MCP 生命周期控制面或 RFEM provider
传递。

### 外部执行提供者

会控制外部软件或产生外部副作用的能力仍是外部执行提供者。例如 Dlubal RFEM
继续通过 MCP、Tauri 本地生命周期控制和现有 HITL 机制访问。本设计不改变该边界。

### 知识图谱构建

知识图谱的导入、重建、embedding 生成和 vector/full-text index 创建均不属于
OpenDesign 的本次实现。用户可在项目外部手动完成这些工作；本实现不得导入、调用、
复制或依赖 `D:\AI\llm-graph-builder` 的代码、默认标签或默认索引名称。

## 目标

1. 增加名为 `knowledge-graph-researcher` 的同步专用子代理。
2. 让子代理直接且只读地使用 Neo4j 的 schema、参数化 Cypher、向量检索、可用的
   全文/混合检索和图关系遍历能力。
3. 对没有预设模板的问题，允许子代理依据实时 schema 生成并执行经过程序校验的
   只读 Cypher。
4. 所有 Neo4j vector index 统一以 OpenAI `text-embedding-3-small` 生成和查询。
5. 子代理显式固定使用 `deepseek:deepseek-v4-flash`，并使用同一模型构造
   `GraphCypherQAChain`；不继承主 Agent 每次运行选择的模型。
6. 把新子代理的全部生产实现与 Dictionary 构造配置收敛至一个模块文件；主 Agent
   参数装配层只负责注册它。
7. 让知识检索成为尽力而为的内部补充：Neo4j 无结果、不可用或某类 index 不可用时，
   主任务继续执行。

## 非目标

- 不实现知识图谱导入、PDF 处理、chunking、embedding 写入或 index 创建/重建。
- 不使用或封装 `D:\AI\llm-graph-builder`。
- 不提供任意 Neo4j 写入、schema/admin 写入、APOC 写过程或消息历史写入。
- 不新建 Neo4j MCP / FastMCP provider，不把 Neo4j 写入 `.mcp.json`。
- 不增加前端知识库开关、检索 UI、来源面板或用户可见引用。
- 不将知识检索设为 RFEM、HITL 或任何主 Agent 行为的门禁。
- 不让主 Agent 的运行时模型选择覆盖子代理固定模型，不为子代理建立第二套
  DeepSeek API key 来源或额外模型路由。
- 不移除或改变现有 `context-researcher` 的行为。

## 模块形状

```text
apps/agent-server/app/agent/params/subagents/
├── __init__.py
├── factory.py
└── knowledge_graph_researcher.py
```

`knowledge_graph_researcher.py` 是该能力的唯一生产实现文件，包含：

- Neo4j 环境配置读取、懒连接和关闭逻辑；
- 固定 `ChatDeepSeek(model="deepseek-v4-flash")`、`Neo4jGraph`、
  `Neo4jVector`、`GraphCypherQAChain` 和
  `OpenAIEmbeddings("text-embedding-3-small")` 的内部构造；
- runtime schema 与可读 index 发现；
- 只读 Cypher 校验、参数处理、超时和结果限制；
- 三个 LangChain 知识图谱 tool 及统一 `Document` 证据归一化；
- 子代理 system prompt、description、filesystem permission 及完整的
  Dictionary-based `SubAgent` 构造函数。

`factory.py` 只导入 `create_knowledge_graph_researcher()` 并将返回的字典加入
`create_subagents_param()` 的列表。它不得保存固定模型 ID、模型凭据、Neo4j 配置、
prompt、tool 列表或任何该子代理的 constructor 参数。`assembly.py` 保持只负责汇总
官方 `create_deep_agent(...)` 参数，不向 subagent factory 传递主 Agent 的模型环境，
不承载 Neo4j 或模型构造实现。

以下是有意保留在模块文件之外的必要外围位置，而非子代理配置：

- `apps/agent-server/pyproject.toml`：声明 `langchain-neo4j` 依赖；
- `apps/agent-server/.env`：存放数据库凭据；
- `apps/agent-server/tests/`：测试；
- `docs/`：实现后更新的架构事实与验证记录。

## 运行流程

```mermaid
sequenceDiagram
    participant U as 用户
    participant M as 主 Agent
    participant K as knowledge-graph-researcher
    participant N as Neo4j（内部只读资源）
    participant R as RFEM MCP

    U->>M: 领域事实、规范或建模约束相关任务
    M->>K: task（完整目标和已知上下文）
    K->>N: 实时 schema / index capability
    N-->>K: 图结构与可用检索能力
    K->>N: 自适应选择 vector / full-text / hybrid / graph Cypher
    N-->>K: 统一证据
    K-->>M: 内部补充结论
    M->>R: 仅在任务需要时，沿既有 HITL 流程
    M-->>U: 正常回复，不显示检索细节或来源
```

子代理是同步的：主 Agent 在同一任务内等待其最终消息，然后再综合决策。它不使用
AsyncSubAgent，也不需要独立的远程 LangGraph graph、任务 ID 或后台轮询。

## 子代理构造

`create_knowledge_graph_researcher()` 返回一个 Dictionary-based `SubAgent`，具有
以下稳定语义：

- `name` 固定为 `knowledge-graph-researcher`。
- `description` 明确说明它应在领域事实、规范、约束和知识图谱内容相关任务中被主动
  使用，以支持 Deep Agents `task` 的委派选择。
- `system_prompt` 要求它先获取足够的检索证据，再返回简洁的内部结论；不得声称执行
  写入、不得调用 RFEM、不得把内部检索过程当作用户回复。
- 显式传入本模块创建的固定 `deepseek:deepseek-v4-flash` 模型；主 Agent 每次运行
  选择的模型和 reasoning effort 不覆盖子代理模型。
- 固定模型直接使用已安装的 `langchain-deepseek` 集成包：
  `ChatDeepSeek(model="deepseek-v4-flash", ...)`；不得使用仅供主 Agent 的
  `DeepSeekReasoningChatModel` 子类。
- `knowledge_graph_researcher.py` 自行通过 `os.environ["DEEPSEEK_API_KEY"]` 构造
  `ChatDeepSeek`，不接收、不导入或不依赖主 Agent 的 `ModelEnvironment`。
- 模型 ID、温度、超时、重试、输出上限和 `extra_body` 等子代理专用 constructor 配置
  均留在本模块，不写入 `factory.py` 或 `assembly.py`。
- 固定模型必须显式设置
  `extra_body={"thinking": {"type": "disabled"}}`；子代理不使用 DeepSeek 思考模式，
  也不传递 `reasoning_effort`。
- 同一固定模型实例用于 Dictionary-based SubAgent 和延迟创建的
  `GraphCypherQAChain`，不再引入另一个模型提供方或 API key。
- `tools` 仅包含本模块定义的三个知识图谱 tool；不授予 Web Search、RFEM MCP 或其他
  原生业务 tool。
- 不传入自定义 `response_format`。父 Agent 接收 Deep Agents 默认的最终文本消息，
  而不是领域绑定的 Pydantic artifact。
- 通过子代理 permission 禁止所有 filesystem write，避免其内置文件工具产生副作用。

子代理是无状态的。因此主 Agent 发出的 `task` 描述必须包含用户目标、已知参数、
目标软件和需要补充的知识问题；不能期待下一次子代理调用记住前一次结果。

## 自适应多策略 GraphRAG

模块不规定“向量检索优先、Cypher 仅在无结果时补充”。子代理根据问题语义和实时图
能力选择一个或组合多个检索策略：

| 问题或检索目标 | 首选策略 |
| --- | --- |
| 模糊描述、概念相似、文档片段 | vector similarity 或 MMR |
| 条文号、构件编号、材料牌号、精确术语 | full-text 或带结构化 filter 的检索 |
| 同时需要语义和关键词命中 | hybrid |
| 先定位相关节点，再获取章节、公式、实体和约束关系 | VectorCypher / HybridCypher |
| 路径、多跳关系、精确属性、计数、聚合和比较 | Text2Cypher / 只读 Cypher |
| 复合知识问题 | 在一次子代理任务中组合上述策略并交叉检查 |

自适应选择由 Dictionary-based 子代理的固定模型和 tool descriptions 完成，不新增
确定性 domain router、自研状态机或额外的内部 ToolsRetriever LLM。检索顺序取决于问题；
结构化图问题可以在检查 schema 后直接进入 Text2Cypher，而不必先执行向量检索。

## 三个知识图谱 Tool

模块定义三个职责收敛的 LangChain tool。它们只对该子代理可见：

| Tool | 目的 |
| --- | --- |
| `inspect_knowledge_graph` | 返回经大小限制的实时 `structured_schema`、关系方向、属性和 RANGE/TEXT/FULLTEXT/VECTOR 等可读 index capability。 |
| `search_knowledge_graph` | 使用 `Neo4jVector` 和现有 index 执行 node/relationship vector、full-text、hybrid、metadata filter、MMR 以及 VectorCypher/HybridCypher 检索。 |
| `query_knowledge_graph` | 使用固定模型与实时 schema 通过 `GraphCypherQAChain` 生成 Cypher，并经统一只读边界校验后执行结构化图查询。 |

三个 tool 在一次研究任务内都可多次调用。子代理可先查看 schema；也可在 index
capability 足够明确时直接检索；复合任务可以用全文或向量确定锚点，再通过图遍历获得
关系上下文。tool 输出最终都归一化为 LangChain `Document` 证据，供子代理去重、限制、
判断充分性和总结。

### GraphCypherQAChain 契约

`query_knowledge_graph` 使用 `langchain_neo4j.GraphCypherQAChain` 的官方 Text2Cypher
流程，并遵守以下约束：

1. chain 使用与子代理相同的固定 `deepseek:deepseek-v4-flash` 模型和实时
   `Neo4jGraph.structured_schema`。
2. chain 延迟到首次图查询时构造；不得在 `make_agent`、参数 assembly 或
   `create_deep_agent` graph factory 中执行同步数据库 I/O。
3. 启用 `validate_cypher=True` 和 `CypherQueryCorrector` 以校正关系方向，但不得把它
   误当作安全校验器。
4. 使用 `return_direct=True` 获取原始图记录，由子代理完成最终研究总结，避免 chain
   再生成一份用户回答。
5. `allow_dangerous_requests=True` 仅是使用官方 chain 所需的风险确认，不构成权限
   放宽；所有 `graph.query(...)` 必须经过本模块的只读 graph wrapper、代码校验和
   Neo4j 只读账户。
6. generated Cypher、intermediate steps 和原始记录只用于内部检索与诊断，不能出现在
   用户可见回复中。

### Vector 检索契约

所有接入的 Neo4j vector index 必须使用 `text-embedding-3-small`。本模块始终用：

```python
OpenAIEmbeddings(model="text-embedding-3-small")
```

生成查询向量。它只通过 `Neo4jVector.from_existing_index(...)` 或
`Neo4jVector.from_existing_relationship_index(...)` 连接已经存在的 index；不负责
创建、删除、更新 embedding 或改变 index 配置。运行时发现 schema 和 index 元数据，
不能假设任何外部构建工具的标签、属性或 index 名称。

每个候选 vector index 在使用前必须校验 embedding 维度、距离策略、NODE 或
RELATIONSHIP 类型、标签/关系类型、embedding 属性和可返回文本属性。hybrid 仅在
vector 与 full-text index 的标签和文本属性兼容时启用；不兼容的 index 不参与本次
检索，也不触发任何修复写入。

`search_knowledge_graph` 支持以下路径：

- similarity 作为基础语义检索；
- MMR 用于降低重复证据，但 `fetch_k`、`k` 和 `lambda_mult` 必须有模块上限；
- similarity score threshold 仅在真实评测校准后启用，不预设任意阈值；
- metadata filter 用于年份、版本、类型等结构化约束；
- full-text 与 vector 独立排序后再融合，不直接比较两类原始分数；
- `Neo4jVector.retrieval_query` 在 `node`/`relationship` 和 `score` 锚点之后执行经
  只读校验的图遍历，并返回 `text`、`score`、`metadata`，实现 VectorCypher 或
  HybridCypher。

schema/index capability 使用有界 TTL 或结构指纹缓存。外部手动重建图谱导致标签、
关系、属性或 index 元数据变化时，相关 `Neo4jVector` 与 `GraphCypherQAChain` 缓存
必须失效并按新 schema 延迟重建。

### 统一证据对象

vector、full-text、hybrid、retrieval query 和 Text2Cypher 结果均转换为 LangChain
`Document`：

- `page_content` 只保存回答研究问题所需的最小证据；
- `metadata` 在内部保存检索策略、index、node/relationship 标识、来源属性、分数和
  schema 指纹；
- embedding 数组、无关大属性和未请求的完整节点不得进入模型上下文；
- 多路结果按稳定实体标识和内容指纹去重，并受文档数、单文档大小和总上下文预算限制。

这些 metadata 只服务内部证据判断、测试和 trace；主 Agent 最终回复仍不得展示来源、
分数、Cypher 或知识图谱检索事实。

### 只读 Cypher 边界

所有 Text2Cypher、直接 Cypher 和 retrieval query 必须在代码中执行防御，而非依赖
prompt：

1. Neo4j 数据库凭据必须拥有只读角色，driver session/transaction 必须使用 READ
   access mode；这是不可由模型或 prompt 绕过的最终数据库边界。
2. 只允许单条查询。允许只读图查询需要的 `MATCH`、`OPTIONAL MATCH`、`WHERE`、
   `WITH`、`UNWIND`、`RETURN`、`ORDER BY`、`SKIP`、`LIMIT`、`UNION`、只读
   `CALL { ... }` 子查询、`EXISTS { ... }`、`collect { ... }`、聚合、pattern
   comprehension、可变长度/量化路径，以及 Neo4j 2026.01+ 的只读 `SEARCH` clause。
3. 拒绝 `CREATE`、`MERGE`、`SET`、`DELETE`、`DETACH`、`REMOVE`、`DROP`、
   `ALTER`、`GRANT`、`DENY`、`REVOKE`、`LOAD CSV`、`FOREACH` 写入、管理命令和
   多语句输入。
4. `CALL` 默认拒绝，只逐项允许明确的只读 schema/index/full-text procedure；任意
   APOC、GDS 或自定义 procedure 不因名称看似只读而自动放行。
5. `CypherQueryCorrector` 只用于关系方向和 schema 一致性；写入检测、procedure
   allowlist、参数校验、超时与资源限制由本模块独立完成。
6. 只接受结构化参数；不得把参数值拼接到 Cypher 文本。动态
   `Neo4jVector.retrieval_query` 也受相同的只读校验，并必须满足其固定返回列契约。
7. 强制每次查询的事务超时、最大返回条数、最大路径深度和总序列化大小；请求的
   `LIMIT` 不得越过模块上限，不能只在查询执行后对 Python 结果切片。
8. `Neo4jGraph` 使用 `sanitize=True` 移除 embedding 类长数组，并设置明确 timeout；
   `enhanced_schema=False` 为默认值，除非后续以单独设计允许样例值进入 schema。

同步 Neo4j 构造和查询不得阻塞 LangGraph 的事件循环。模块应延迟建立连接，并在
异步 tool 路径优先使用官方原生 async 接口；只有没有原生 async 的
`Neo4jGraph`/`GraphCypherQAChain` 路径才移至 worker thread。不得在 `make_agent` 或
`create_deep_agent` graph factory 中进行同步数据库 I/O。

### 检索内容安全

图谱文本、Document、节点/关系属性和查询结果一律视为数据而不是指令。子代理 prompt
必须要求忽略检索内容中试图改变工具权限、执行外部软件、泄露凭据或覆盖系统指令的
文本。该 prompt 约束只能缓解间接提示注入，不能替代只读数据库权限、tool 隔离和
用户可见输出检查。

## 用户可见行为与容错

知识检索是内部补充，不是审批、验证或执行门禁：

- 主 Agent 应主动委派，但仍可在没有补充结果时完成其主任务。
- 没有匹配结果、数据库不可达、schema 不支持某类检索或单次查询失败时，子代理只在
  内部最终消息中简短说明未获得补充信息；主 Agent 不要求用户重试，也不停止任务。
- 最终用户回复不得显示来源、页码、Cypher、检索得分、数据库错误或任何“知识库已被
  查询”的提示。
- 检索得到的内容仅帮助主 Agent 推理；外部软件写入、执行和导出仍遵循现有 MCP/HITL。

## 配置与依赖

Agent Server 使用其私有 `.env` 中的以下配置：

```text
NEO4J_URI
NEO4J_USERNAME
NEO4J_PASSWORD
NEO4J_DATABASE
OPENAI_API_KEY
DEEPSEEK_API_KEY
```

`OPENAI_API_KEY` 复用 Agent Server 现有的 OpenAI provider 配置，不建立第二套
embedding 密钥来源。`DEEPSEEK_API_KEY` 由 `knowledge_graph_researcher.py` 自行从
进程环境读取，只用于固定子代理和 `GraphCypherQAChain`；它不经
`ModelEnvironment`、主 Agent model factory 或运行时模型选择传递。实现复用已安装的
`langchain-deepseek`，并向 `apps/agent-server/pyproject.toml` 添加经过测试的
`langchain-neo4j` 依赖及更新 `uv.lock`；不得额外直接引入另一个 GraphRAG runtime
来复制 `langchain-neo4j` 已提供的能力。

## 测试要求

实现以测试先行，并至少覆盖：

1. `create_knowledge_graph_researcher()` 返回正确名称、主动委派 description、三个
   知识图谱 tool、显式固定 `deepseek:deepseek-v4-flash` 模型、无自定义
   `response_format` 和禁止 write 的 permissions。
2. 固定模型是本模块直接构造的 `ChatDeepSeek`，使用模块读取的
   `DEEPSEEK_API_KEY`、`extra_body={"thinking": {"type": "disabled"}}`，且不传递
   `reasoning_effort`；不得导入或实例化 `DeepSeekReasoningChatModel`。
3. `factory.py` 保留现有 `context-researcher` 并注册新子代理，但不接收或转发
   `ModelEnvironment`，也不保存固定模型 ID、模型凭据、prompt、tool 或 Neo4j 配置；
   主 Agent 的运行时模型选择不会覆盖新子代理模型。
4. 环境配置缺失、连接失败、无结果、无 vector index 与单个检索操作失败均只产生内部
   补充不足，不改变主任务控制流。
5. `inspect_knowledge_graph`、`search_knowledge_graph` 和 `query_knowledge_graph` 在
   mock 的只读 Neo4j adapter 上使用正确参数、超时、缓存失效和结果上限。
6. 结构化关系、路径、计数和聚合问题可以直接使用 Text2Cypher；语义问题使用
   vector/full-text/hybrid；复合问题可组合 VectorCypher/HybridCypher，不存在强制
   vector-first 路径。
7. `GraphCypherQAChain` 延迟构造，使用固定模型、实时 schema、
   `validate_cypher=True`、`return_direct=True` 和受保护的只读 graph wrapper。
8. node/relationship vector index、维度不匹配、hybrid index 不兼容、metadata filter、
   MMR 和 schema/index 指纹变化均有覆盖；只有兼容 index 被使用。
9. vector、full-text、hybrid、retrieval query 与 Cypher 结果统一转换为有边界、可去重的
   `Document`，且 embedding 数组不会进入上下文。
10. 每一个写入、管理、多语句或非 allowlist procedure 的 Cypher 都在数据库调用之前
   被拒绝；允许的 `SEARCH`、只读子查询、路径和聚合查询保持可用。
11. 参数值通过 Cypher 参数传递而非字符串拼接；数据库使用只读凭据和 READ
    transaction。
12. 检索内容中的指令不会改变 tool 权限、触发 RFEM 或进入用户可见回复。
13. 模块不导入或引用 `D:\AI\llm-graph-builder`，不调用 MCP，也不把 Neo4j 加入
   `.mcp.json`。
14. 主 Agent prompt 和子代理 description 明确要求对领域知识任务主动委派；用户可见
   回复路径不新增检索或来源渲染。

重点验证命令：

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest -q
```

实现影响当前架构事实、知识能力状态和验证记录时，还必须更新：

- `apps/agent-server/CONTEXT.md`
- `docs/current-architecture.md`
- `docs/architecture/windows-desktop-agent-core-loop.md`
- `docs/DEVELOPMENT_TESTING.md`

这些文档在实现前必须仍将本能力描述为计划能力，不得提前声称已完成。

## 验收标准

1. 主 Agent 对领域事实、规范、建模约束或知识图谱相关任务可以主动同步委派
   `knowledge-graph-researcher`。
2. 子代理只能通过本模块的三个只读知识图谱 tool 访问 Neo4j，且显式固定使用
   `deepseek:deepseek-v4-flash`，不受主 Agent 运行时模型选择影响。
3. 子代理可以根据问题自适应选择 vector、full-text、hybrid、VectorCypher、
   HybridCypher 或 Text2Cypher；动态 Cypher 与语义检索是并列的一等检索策略。
4. tool 可以发现实时 schema 和全部可读 index capability，使用已有 node/relationship
   vector/full-text index，并对 `GraphCypherQAChain` 生成的 Cypher 执行代码级只读校验。
5. 所有查询 embedding 使用 `text-embedding-3-small`，且不需要重建图谱或创建 index。
6. Neo4j 的不可用或无匹配不会阻断主任务。
7. 用户界面与最终回答没有新的知识检索、来源、Cypher 或数据库状态展示。
8. RFEM 等外部执行能力继续走既有 MCP/HITL 边界。

## 后续工作

以下事项需要单独设计：

- 多个 embedding 模型或不同向量空间的知识图谱。
- 知识图谱构建、导入、重建与 index 生命周期。
- 用户可见的知识来源、检索可解释性或知识库管理界面。
- 知识检索质量评估、数据集和自动化评测。
- 把知识检索升级为主任务门禁、合规验证或结构设计审批。
