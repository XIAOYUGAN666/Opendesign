# Knowledge Graph 子代理官方 Agentic RAG 与失控调用遏制设计

Owner: OpenDesign Team
Status: 设计已批准；尚未实施
Date: 2026-07-29
Process: Superpowers brainstorming

## 1. 决策摘要

本设计同时解决 `knowledge-graph-researcher` 的两个已确认问题：

1. 子代理在错误条件下持续调用模型和图谱工具，单个 LangSmith thread 达到
   `346,385,521 tokens`。
2. 当前通用搜索工具要求模型选择底层 strategy、索引名、全文索引、过滤器和
   `retrieval_query`，并在代码中手写全文检索与结果融合，导致已经可连接的知识图谱仍
   无法稳定召回内容。

已批准的方案是：

- 保留 Deep Agents Dictionary-based 单文件子代理、同步 `task` 委派、固定模型和现有
  Agent Server 架构边界。
- 完整重写
  `apps/agent-server/app/agent/params/subagents/knowledge_graph_researcher.py` 的私有实现；
  不要求兼容当前三个工具的内部契约。
- 删除“一个通用搜索工具 + 模型选择 mode/strategy”的设计，改为五个职责单一、名称
  明确的固定工具。
- 向量、Hybrid 和图扩展全部使用 `langchain-neo4j` 的 `Neo4jVector`、
  `Neo4jGraph`、`GraphCypherQAChain` 以及 LangChain 官方 Retriever/Tool 接口。
- 使用已有索引，Agent Server 不创建索引、不补写 embedding、不修改图数据。
- 文档 GraphRAG 是默认检索；实体与 Community 检索始终注册并延迟初始化。当前数据为空
  时返回无证据，不阻塞模块 import、Agent assembly 或其他检索工具。
- 模型只能向每个工具传入自然语言查询，不得传入索引名、搜索类型、Cypher、
  `retrieval_query`、`k` 或融合参数。
- 删除手写全文检索、RRF/排名融合、自定义 Retriever、动态 capability router、模型可见
  inspect 工具、动态 Cypher 校验器和私有 driver/graph 协议层。
- 子代理使用官方 `ToolRetryMiddleware`、`ToolCallLimitMiddleware`、
  `ModelCallLimitMiddleware` 和 `response_format`；任何恢复路径都不能绕过硬预算。
- 检索质量、工具选择、groundedness、调用次数、token 和成本必须通过 LangSmith 数据集
  与回归评测验证，不能只以“工具没有报错”作为成功标准。

本文覆盖以下历史设计中与工具数量、工具参数、能力发现、动态查询、手写只读 wrapper、
JSON envelope 和 Retriever 实现有关的内容：

- `docs/superpowers/specs/2026-07-19-knowledge-graph-researcher-hardening-design.md`
- `docs/superpowers/specs/2026-07-11-knowledge-graph-researcher-design.md`

历史设计中的产品定位、Neo4j 只读边界、单文件范围、官方 assistant-ui subagent stream
和真实 E2E 要求继续有效；与本文冲突时以本文为准。

## 2. 事故事实与当前数据事实

### 2.1 失控 thread

- LangSmith thread：`75285f4c-92de-4d7c-87d7-ed6c1afb2b3e`
- root trace：`019f7d14-ca25-79d2-94ac-ff07460d59e4`
- LangSmith UI：`346,385,521 tokens / $1.1734444344`
- root run 可见耗时：`531.99s`
- 全 trace 约 23,798 个 runs，其中约 3,081 个 LLM runs。
- 失控分支约 2,892 次模型调用、327,972,729 tokens 和 1,497 次图谱工具调用。
- 约 1,471 次调用集中在 `query_knowledge_graph`。
- root run 结束后，子代理后代仍继续运行约 119 分钟。
- 约 99.7% 的 token 来自不断增长的历史上下文被重复回放，而不是有效输出。

UI 聚合值是本事故的用户可见事实。离线 run 汇总可能因 pending runs 和聚合时点不同而略
低，不能据此否定真实消耗。

### 2.2 当前本机 Neo4j

设计阶段只读检查确认：

- `Chunk` 节点共 2,515 个，均有文本和 1,536 维 embedding。
- `vector` Chunk vector index 在线。
- `keyword` Chunk full-text index 在线。
- 已完成文档共 5 个；所有 Chunk 均连接到已完成文档。
- `__Entity__` 节点共 11,586 个，其中 10,965 个有 description，但 embedding 数为 0。
- `entity_vector` 索引在线，但当前没有可检索的实体向量。
- `community_vector` 和 `community_keyword` 索引在线，但当前没有 `__Community__` 节点。
- 本机数据库没有可用 GDS functions，因此 Community 生成尚未完成。
- `D:/AI/llm-graph-builder/backend/.env` 当前设置 `ENTITY_EMBEDDING=false`。

因此 Chunk Hybrid/GraphRAG 已具备数据条件；Entity 和 Community 工具可以启用，但当前应
返回空结果。索引存在只表示 schema 能力存在，不表示索引中已经有可检索节点。

### 2.3 当前代码根因

当前 `knowledge_graph_researcher.py` 的主要问题不是 Neo4j 无法连接，而是职责倒置：

1. `_SearchInput` 要求模型选择 `strategy`、索引名、全文索引、filter、`retrieval_query`
   和搜索参数。
2. `retrieval_query` 由模型生成后再交给代码校验，模型被迫承担数据库客户端配置工作。
3. Hybrid 没有交给 `Neo4jVector(search_type="hybrid")`，而是分别执行向量查询和手写
   full-text procedure，再用 `_rank_fusion()` 自行融合。
4. 每次检索通过 `"dimension probe"` 调用 embedding 服务探测维度，产生无必要外部调用。
5. `inspect_knowledge_graph` 鼓励模型先探测 schema/index，再试探检索，扩大工具循环。
6. 自定义 capability fingerprint、driver wrapper、Cypher 词法分析和 40,000 字符 JSON
   envelope 使单文件演变成私有 Retriever/runtime，而不是 `create_deep_agent(...)`
   参数适配层。
7. 当前子代理没有自己的官方 middleware，主 Agent 的 `task` 和 model limits 无法限制已经
   启动的子代理 ReAct 循环。

## 3. 官方设计依据

### 3.1 Neo4j

Neo4j 数据库提供 Vector Index、Full-text Index、Hybrid Search 和 Cypher。它不定义
“实体模式”或“社区模式”；检索对象由索引建立在哪类节点上决定。

Neo4j GraphRAG 官方 Retriever 分类包括：

- `VectorRetriever`
- `VectorCypherRetriever`
- `HybridRetriever`
- `HybridCypherRetriever`
- `Text2CypherRetriever`
- `ToolsRetriever`

Neo4j LLM Graph Builder 的产品文档将用户路径概括为 Vector-only RAG 和 GraphRAG：
GraphRAG 先使用 Vector/Full-text 索引召回 Chunk，再通过 Retrieval Query 扩展实体关系，
最多两跳。

### 3.2 LangChain 与 `langchain-neo4j`

- `Neo4jVector.search_type` 只定义 `vector` 和 `hybrid`。
- `Neo4jVector.from_existing_index(...)` 连接已有索引，不插入新 embedding。
- `retrieval_query` 是命中节点后的官方图扩展点。
- `VectorStore.as_retriever(...)` 将 VectorStore 转换成标准 Retriever。
- LangChain Agentic RAG 推荐向 Agent 提供一个或多个外部知识工具，由 Agent 判断何时
  检索。
- `GraphCypherQAChain.from_llm(...)` 是 `langchain-neo4j` 的 Text-to-Cypher 路径。
- Deep Agents `SubAgent` 官方支持 `tools`、`model`、`middleware`、`permissions` 和
  `response_format`。
- LangChain 内置 `ToolRetryMiddleware`、`ToolCallLimitMiddleware` 和
  `ModelCallLimitMiddleware` 分别处理瞬态重试、工具调用上限和模型调用上限。
- LangChain 官方允许通过 `AgentMiddleware` hooks 实现项目级横切约束；本设计只在没有
  预置总 deadline 组件的地方使用这一官方扩展点，不自建 Agent runtime。

当前环境：

- `deepagents==0.6.10`
- `langchain==1.3.11`
- `langchain-neo4j==0.10.0`

上述版本已经具备本设计需要的 API，不要求为本次重写升级框架依赖。

### 3.3 llm-graph-builder 的借鉴边界

上游和本地 llm-graph-builder 暴露七种聊天模式：

- `vector`
- `fulltext`
- `graph_vector`
- `graph_vector_fulltext`
- `entity_vector`
- `global_vector`
- `graph`

其中 `fulltext` 的后端实际配置是 Hybrid，不是纯全文；默认模式是
`graph_vector_fulltext`。

本设计借鉴：

- 固定索引映射；
- Chunk Hybrid + 图扩展作为默认路径；
- Entity local retrieval query；
- Community global retrieval query；
- `k=5` 和 `effective_search_ratio=5` 作为待评测的初始值。

本设计不复制：

- 七个用户可选 mode；
- `from_existing_graph(...)` 的写入/建索引语义；
- 独立 query-rewrite LLM；
- Contextual Compression 的额外模型/embedding 阶段；
- 由模型动态传入底层检索配置；
- 任何自定义排名、融合或工作流路由器。

## 4. 目标与非目标

### 4.1 目标

1. 已完成文档中的 Chunk 能被稳定召回，并携带可引用来源。
2. 默认 GraphRAG 同时利用语义、词法和实体关系上下文。
3. 精确计数、过滤、路径和比较问题可以通过 Text-to-Cypher 回答。
4. Entity/Community 数据为空时，对应工具仍然存在且安全返回无证据。
5. 模型只选择语义明确的工具，不配置数据库或检索算法。
6. 单次子代理运行具有确定的模型、工具、query、重试和 deadline 上限。
7. 所有结果对父 Agent 使用稳定结构，并区分 success、no evidence 和 unavailable。
8. LangSmith 能评估检索命中、工具选择、groundedness、调用数、token、成本和终止原因。

### 4.2 非目标

- 不创建、删除或修改 Neo4j node、relationship、index、constraint、user 或 role。
- 不在 Agent Server 中生成 Entity embedding 或 Community。
- 不把 Neo4j 改造成 MCP Provider，也不让 Tauri 管理 Neo4j 生命周期。
- 不新增自研 Retriever、fusion algorithm、mode router、workflow engine 或私有 Agent
  runtime。
- 不修改 Desktop Host、assistant-ui stream 协议、Tauri 或第一方 MCP providers。
- 不把当前为空的 Entity/Community 能力描述为已经可产生答案。
- 不承诺没有评测数据时的 `k`、`effective_search_ratio` 或 prompt 是全局最优值。

## 5. 目标架构

```text
主 Agent
  -> Deep Agents task
  -> Dictionary-based knowledge-graph-researcher
       -> search_document_evidence
       -> search_graph_evidence             (default)
       -> search_entity_neighborhood
       -> search_community_evidence
       -> query_knowledge_graph
  -> structured ResearchResult
```

`create_knowledge_graph_researcher() -> dict[str, object]` 保持唯一公开 constructor。
`factory.py` 继续只注册 constructor。模块 import、constructor 和 Agent assembly 必须保持
零 Neo4j I/O；所有连接和 Retriever 延迟到首次相关工具调用。

不使用 `CompiledSubAgent`、Async Subagents、独立 LangGraph workflow 或新增包边界。

## 6. 官方组件与生命周期

### 6.1 共享对象

单文件内使用惰性、进程内缓存工厂：

- 一个 `OpenAIEmbeddings(model="text-embedding-3-small")`；
- 一个共享 `Neo4jGraph`；
- 四个 `Neo4jVector`/Retriever 配置；
- 一个 `GraphCypherQAChain`。

工厂可以使用官方文档示例中的 `functools.lru_cache(maxsize=1)` 模式。缓存只复用官方对象，
不得保存跨 run 的 Agent 预算、错误状态、用户问题或模型消息。

`Neo4jGraph` 固定配置：

```text
url / username / password / database = Agent Server 环境变量
timeout = 30 seconds
sanitize = true
refresh_schema = true
enhanced_schema = false
```

`sanitize=True` 避免 embedding 长数组进入查询结果。`enhanced_schema=True` 是官方可选项，
但它会在初始化阶段以 APOC 扫描全图来收集属性样例；既不是
`GraphCypherQAChain` 的前置条件，也会突破本子智能体的 30 秒 Neo4j 请求预算。因此使用
基础 schema：它仍由官方 `Neo4jGraph` 提供给 Cypher 工具，具体事实必须由受限的查询返回。

### 6.2 已有索引

所有 VectorStore 必须通过 `Neo4jVector.from_existing_index(...)` 创建：

- 传入共享 `graph`；
- 传入固定 `embedding_dimension=1536`，不得调用 embedding 模型探测维度；
- 只连接代码中声明的固定索引；
- 禁止 `pre_delete_collection`；
- 禁止 `from_existing_graph(...)`；
- 禁止运行时创建、修复或填充索引。

所有 `retrieval_query` 都是代码常量。模型不能读取、生成或修改这些 Cypher。

### 6.3 延迟初始化和空数据

五个工具始终注册。首次调用某个工具时才创建对应 Retriever/Chain：

- index 存在但没有可检索节点：返回 `no_evidence`；
- index 不存在或不兼容：返回 `unavailable`，不得在 Agent Server 中创建；
- 一个专用 Retriever 初始化失败：不得阻止其他 Retriever 或整个子代理 assembly；
- 空 Entity/Community 不是启动错误，也不得进入自动重试循环。

## 7. 五个固定工具

### 7.1 `search_document_evidence`

用途：查找原文、定义、条款和来源，不扩展实体图。

固定配置：

```text
vector index = vector
keyword index = keyword
Neo4jVector search_type = hybrid
retriever search_type = similarity
k = 5
effective_search_ratio = 5
```

固定 `retrieval_query` 必须：

- 只保留连接到 `status="Completed"` 且 `is_complete=true` 文档的 Chunk；
- 返回 `text`、`score`、`metadata`；
- metadata 至少包含 source、document ID/fileName、Chunk ID 和可用页码；
- 不返回 embedding。

### 7.2 `search_graph_evidence`

用途：默认 GraphRAG；查找 Chunk，并补充与命中 Chunk 关联的实体和关系。

初始召回使用与 `search_document_evidence` 相同的 Chunk Hybrid 索引。固定
`retrieval_query` 在命中 Chunk 后：

- 连接所属已完成 Document；
- 查找 `Chunk-[:HAS_ENTITY]->Entity`；
- 扩展相关 Entity 和 Relationship，最大深度为 2；
- 返回 Chunk 原文、实体名称/描述、关系对和来源 metadata；
- 对节点、关系和来源去重；
- 不返回 embedding、完整 node map 或无界 path。

这是普通知识库问题的默认工具。

### 7.3 `search_entity_neighborhood`

用途：以实体为中心查找相关 Chunk、邻居实体和关系。

固定配置：

```text
vector index = entity_vector
Neo4jVector search_type = vector
retriever search_type = similarity
k = 5
effective_search_ratio = 5
```

固定 `retrieval_query` 借鉴 llm-graph-builder 的 local entity/community 查询，返回：

- 命中 Entity 的 ID、类型和 description；
- 与命中 Entity 连接的高相关 Chunk；
- 一跳实体关系和受限的外部邻居；
- Community 摘要，如果存在；
- 可引用来源 metadata。

当前 Entity embedding 为 0 时应返回 `no_evidence`。

### 7.4 `search_community_evidence`

用途：跨文档主题、趋势和全局摘要。

固定配置：

```text
vector index = community_vector
keyword index = community_keyword
Neo4jVector search_type = hybrid
retriever search_type = similarity
k = 5
effective_search_ratio = 5
```

固定 `retrieval_query` 返回 Community summary、community ID、rank/weight（如果存在）和
来源 metadata。当前没有 Community 节点时应返回 `no_evidence`。

### 7.5 `query_knowledge_graph`

用途：结构化关系、路径、计数、聚合、排序、精确过滤和比较。

固定使用：

```text
GraphCypherQAChain.from_llm(
    cypher_llm = subagent model,
    qa_llm = subagent model,
    graph = shared Neo4jGraph,
    validate_cypher = true,
    return_direct = true,
    return_intermediate_steps = true,
    top_k = 8,
    allow_dangerous_requests = true,
    cypher_prompt = fixed project prompt and examples,
    include_types = [Document, Chunk, __Entity__, __Community__, PART_OF, HAS_ENTITY, IN_COMMUNITY],
)
```

要求：

- `return_direct=True`，Chain 只负责生成 Cypher 和返回 records，不再调用 QA LLM生成答案；
- 子代理对 records 统一综合，避免重复回答模型调用；
- `include_types` 使用 `GraphCypherQAChain.from_llm(...)` 的官方参数，固定为当前
  Document/Chunk/Entity/Community 模型及其三种关系。不得把数据库中无关标签和关系的完整
  schema 放进模型提示；
- `cypher_prompt` 使用这个经官方参数收缩后的实时 schema，并包含少量经过测试的项目级
  问题/Cypher 示例；
- `validate_cypher=True` 用于关系方向校正，不能被描述为写安全边界；
- `query_knowledge_graph` 每个子代理 run 最多实际执行一次；
- 只返回执行后的 Cypher、受限 records 和必要 metadata，不返回模型 reasoning。

## 8. 工具选择与恢复

### 8.1 选择规则

子代理不运行额外的分类或 query-rewrite LLM。当前模型直接根据工具名称、description 和
system prompt 选择：

| 问题特征 | 首选工具 |
| --- | --- |
| 计数、排序、精确过滤、明确属性和关系路径 | `query_knowledge_graph` |
| 一般知识问答、关系解释、术语和编号混合 | `search_graph_evidence` |
| 原文、定义、条款和引用 | `search_document_evidence` |
| 明确以实体和邻居为中心 | `search_entity_neighborhood` |
| 跨文档主题、趋势和全局总结 | `search_community_evidence` |

规则优先级：

1. 明确结构化问题可以直接使用 `query_knowledge_graph`。
2. 其他问题默认使用 `search_graph_evidence`。
3. 只有问题意图明确匹配时才使用 Entity/Community 专用工具。

### 8.2 恢复规则

- 首选工具有充分证据：立即综合，不再调用其他知识工具。
- Entity/Community 返回 `no_evidence`：允许一次
  `search_graph_evidence` 作为替代。
- `query_knowledge_graph` 产生可修复生成错误：不得再次调用 GraphCypherQAChain；如剩余
  预算允许，改用一次 `search_graph_evidence`。
- Document/Graph Retriever 返回空结果：直接返回 `no_evidence`，不得遍历其余 Retriever。
- auth、quota、configuration、permission、index incompatibility 和 unexpected program
  error 不得触发替代检索。
- 同一个问题、同一个工具和同一参数不得无变化重复调用。

任何路径最多两次知识库工具尝试；不允许探测全部工具。

## 9. 子代理预算、官方 middleware 与受控扩展

### 9.1 固定预算

| 边界 | 上限 | 实现机制 |
| --- | ---: | --- |
| 子代理模型调用 | 4 | `ModelCallLimitMiddleware(exit_behavior="error")` |
| 全部 child tool calls | 3 | global `ToolCallLimitMiddleware(exit_behavior="error")` |
| 四个检索工具各自 | 1 | named `ToolCallLimitMiddleware(exit_behavior="error")` |
| `query_knowledge_graph` | 1 | named `ToolCallLimitMiddleware(exit_behavior="error")` |
| 瞬态工具重试 | 1 | `ToolRetryMiddleware` |
| 子代理总 deadline | 180 秒 | 基于官方 `AgentMiddleware` hooks 的窄职责 guard |
| 单次模型请求 | 60 秒 | `ChatDeepSeek(timeout=...)` |
| 单次 Neo4j 查询 | 30 秒 | `Neo4jGraph(timeout=...)` |
| 模型 client retry | 1 | `ChatDeepSeek(max_retries=1)` |

全局 tool 上限设置为 3，是为了兼容 provider 通过 tool strategy 实现结构化输出时可能产生的
一次结构化输出调用。system prompt 只允许最多两次知识库工具尝试；每个知识工具的 named
上限为 1。无论结构化输出采用 provider-native 还是 tool strategy，最坏调用都被限制在
个位数。

所有 call-limit middleware 显式使用 `exit_behavior="error"`。不得使用默认
`continue`，因为默认行为会把“已超限”交回模型继续决策；也不使用 ToolCallLimit 的
`end`，因为并行待处理 tool calls 下官方实现可能拒绝该模式。超限异常由子代理边界统一
作为有界异常终止；不得触发新的模型调用或为了生成结构化结果再调用模型。当前
Dictionary-based `SubAgent` 没有公开的已编译 runnable 异常转换接口，因此不能在不引入
私有 runtime wrapper 的前提下保证异常会经过 `response_format` 最终化。父 `task` 调用和
LangSmith 通过异常类型、run status 和计数指标识别 `budget_exhausted`。

`GraphCypherQAChain` 内部 Cypher LLM 调用不会自动计入外层 Agent 的
`ModelCallLimitMiddleware`。因此 `query_knowledge_graph` 必须限制为一次，且
`return_direct=True`；单个 run 的外部 chat model 调用上界为 4 次子代理调用加 1 次
Cypher 生成调用。

### 9.2 重试

`ToolRetryMiddleware`：

- 只应用于已知瞬态 Neo4j/network/provider exception；
- `max_retries=1`；
- 使用官方 backoff；
- `no_evidence`、配置缺失、鉴权、权限、余额、索引不兼容、schema 错误和程序错误不重试；
- retry 仍受 180 秒 deadline 和 provider 单次 timeout 约束。

不得在工具实现、Retriever 或 GraphCypherQAChain 外再编写私有重试循环。

### 9.3 deadline 和取消

LangChain 当前没有可直接传给 Deep Agents `SubAgent` 的预置“整个子代理 wall-clock
deadline” middleware。因此允许在同一文件内基于官方 `AgentMiddleware` hooks 实现一个
窄职责 run-local guard，仅用于：

- 初始化 monotonic deadline；
- 在模型和工具调用前检查剩余时间；
- 阻止 deadline/cancellation 后的新外部调用；
- 写入脱敏 trace metadata；
- 最终模型失败时基于已有证据生成确定性降级状态。

它是官方 middleware 扩展点上的项目约束，不是新的运行时。它不得实现 Retriever、工具
路由、排名融合、Agent 循环、checkpoint、任务队列或后台线程系统。Python 取消不能可靠
强杀已经进入同步线程的工作，因此每次底层调用仍必须有自己的 60/30 秒 timeout。

## 10. 结构化结果契约

子代理使用 Deep Agents 官方 `response_format` 返回 Pydantic 结构：

```json
{
  "status": "success | partial | no_evidence | unavailable | budget_exhausted | timeout",
  "answer": "基于实际工具证据的简洁结论",
  "evidence": [
    {
      "source": "document name or URL",
      "chunk_ids": [],
      "entity_ids": [],
      "excerpt": "bounded supporting excerpt"
    }
  ],
  "tools_used": [],
  "limitations": [],
  "termination_reason": "completed | ...",
  "attempts": {
    "agent_model_calls": 0,
    "cypher_model_calls": 0,
    "tool_calls": 0,
    "provider_retries": null
  },
  "elapsed_ms": 0
}
```

约束：

- `success` 必须有可引用证据。
- `no_evidence` 不能表述为“知识图谱证明事实不存在”。
- `partial` 同时返回已确认事实和 limitations。
- `unavailable` 区分 config/auth/quota/permission/backend/index，但不得泄漏敏感值。
- `budget_exhausted` 和 `timeout` 保留已经取得的证据。
- hard call-limit error 是异常终止，不保证生成 `ResearchResult`；只有达到结构化输出
  最终化或 deadline guard 正常 `jump_to="end"` 的路径保证返回该结构。
- `attempts.provider_retries` 只在官方 provider client 或 trace 明确提供时填入整数；没有
  可观测值时为 `null`，不得伪装为精确的零。
- excerpt、Document 数和总返回字符数必须有界；不复制完整 embedding、完整 node map、
  完整工具历史或模型 reasoning。
- 最终模型失败时，确定性 fallback 不再调用任何模型。

主 Agent 收到非 success 状态后继续完成整体任务并披露知识图谱证据缺口；不得再次委派
同一知识图谱子代理。

## 11. 安全与错误边界

### 11.1 只读边界

- 生产 Neo4j 凭据必须是数据库层只读凭据。
- `allow_dangerous_requests=True` 只是 GraphCypherQAChain 的显式 opt-in，不是权限授权。
- `validate_cypher=True` 不提供写操作隔离。
- 不再维护自定义 Cypher token parser、procedure allowlist、`_ReadOnlyDriver` 或
  `_ProtectedNeo4jGraph`。
- 只读安全以 Neo4j 账户权限、查询 timeout、结果数量和固定 Retrieval Query 为事实源。
- 如果当前本机仍使用高权限账户，真实 E2E 只能证明功能，不能声称数据库最小权限已经
  完成；部署前必须补齐只读账号。

### 11.2 错误边界

- 工具仅捕获已知、可安全转换的配置、Neo4j、embedding 和 provider 异常。
- 未知异常继续冒泡并保留 error trace，不伪装成 `no_evidence`。
- `CancelledError` 清理后继续传播。
- 错误消息不得包含密码、API key、完整连接串、敏感 header 或未裁剪数据库内容。
- 空检索结果是合法 `no_evidence`，不是异常。

## 12. 当前代码的删除与替换

实现时从 `knowledge_graph_researcher.py` 删除：

- `_InspectInput` 和 `inspect_knowledge_graph`；
- 通用 `_SearchInput.strategy`；
- 模型输入的 `index_name`、`keyword_index_name`、`metadata_filter`、`retrieval_query`、
  `k`、`fetch_k` 和 `lambda_mult`；
- `_IndexCapability`、`_GraphCapabilities`、schema fingerprint 和模型可见 capability
  discovery；
- `_code_only`、`_validate_cypher`、procedure allowlist 和手写 write-token parser；
- `_ReadOnlyDriver`、`_ProtectedNeo4jGraph` 和直接 `GraphDatabase` 查询协议；
- `_fulltext_records`、`_rank_fusion` 和手写 Hybrid；
- `"dimension probe"`；
- 自定义 40,000 字符 JSON envelope 和动态策略 metadata；
- 与上述私有 runtime 绑定的测试契约。

保留或重建：

- 环境变量加载与脱敏错误；
- 固定模型和 embedding 初始化；
- 固定 Retrieval Query 常量；
- 官方对象的 lazy cached factory；
- 五个只接受 `query: str` 的工具；
- 有界证据格式化；
- 官方 middleware、response format、permissions 和 constructor。

目标是把当前约 1,100 行文件收敛到约 250–400 行。行数不是验收门槛；是否只承担官方参数
适配和项目 schema query 才是门槛。

## 13. 测试与质量评测

### 13.1 静态和契约测试

- constructor、module import 和 Agent assembly 零 Neo4j I/O。
- 子代理恰好暴露五个批准工具，所有工具只接受自然语言 query。
- 不再存在 `inspect_knowledge_graph`、动态 strategy/index/retrieval_query 参数。
- 不再导入 `neo4j.GraphDatabase` 或调用 `db.index.fulltext.queryNodes`。
- 不再存在 RRF、rank fusion 或自定义 Retriever。
- `Neo4jVector.from_existing_index` 的四组固定配置正确。
- Hybrid Retriever 使用官方 `search_type="hybrid"` 和正确 keyword index。
- `embedding_dimension=1536`，没有 dimension probe。
- `Neo4jGraph` 使用 `sanitize=True`、`refresh_schema=True` 和基础 schema；不启用会触发
  APOC 全图扫描的 `enhanced_schema=True`。
- GraphCypherQAChain 使用批准参数和 `return_direct=True`。
- middleware、`exit_behavior="error"`、response format、permissions 和模型配置正确。

### 13.2 Retriever 单元测试

使用 fake 官方 VectorStore/Retriever 边界，不调用真实外部服务：

- 每个工具只调用自己的固定 Retriever。
- metadata 中保留来源，移除 embedding。
- Document/Graph 工具只返回已完成文档。
- Entity/Community 空结果返回 `no_evidence`，不阻塞其他工具。
- 专用工具空结果只允许一次 Graph fallback。
- fatal/unexpected 错误不触发模式遍历。
- 同一工具不能重复调用。

### 13.3 失控与取消测试

- 无限工具请求不能突破 model/tool/named-tool 上限。
- GraphCypherQAChain 每个 run 最多调用一次。
- provider retry 不超过一次。
- deadline 后不启动新模型、Neo4j 或 embedding 调用。
- root/subagent 取消后外部调用计数不再增长。
- root 结束后 trace 不出现新的后代模型/tool spans。

### 13.4 真实 Neo4j 检索验证

在当前本机 Neo4j 上验证：

1. `search_document_evidence` 返回真实 Chunk、来源和分数。
2. `search_graph_evidence` 返回 Chunk、实体和关系。
3. `query_knowledge_graph` 至少覆盖关系、计数和属性过滤。
4. `search_entity_neighborhood` 当前返回 `no_evidence`，不报启动错误。
5. `search_community_evidence` 当前返回 `no_evidence`，不报启动错误。
6. 所有查询只访问已完成文档，不返回 embedding。

Entity embedding 或 Community 数据后续生成后，需要为对应工具补充成功 E2E；在此之前不得
将它们描述为“已验证可回答”。

### 13.5 LangSmith 质量数据集

必须建立小型、可扩展的真实问题集，至少覆盖：

- 文档原文/条款；
- Chunk + 实体关系；
- 精确计数/过滤；
- 实体邻域；
- 全局 Community；
- 无答案；
- 数据库不可用。

初始数据缺少 Entity/Community 成功案例时，这两类标记为 blocked，不伪造 reference
answer。记录以下指标：

- retrieval hit rate / context recall；
- source/citation 正确性；
- answer groundedness；
- Text-to-Cypher execution success；
- tool selection accuracy；
- no-evidence precision；
- agent model calls、Cypher model calls、tool calls、tokens、cost 和 latency。

`k=5`、`effective_search_ratio=5`、Cypher examples 和工具 description 只能依据评测结果
调整。任何调整都要保留对照 experiment，不能以单次手工体验替代。

### 13.6 回归命令

必跑：

```powershell
cd apps\agent-server
uv run python -m pytest -q
```

真实 Neo4j/DeepSeek/OpenAI/LangSmith 测试需要本机服务和凭据。缺少条件时明确标记
blocked/skipped，不以 mock 冒充 E2E。

## 14. LangSmith 可观测性

每个知识图谱子代理 run 至少记录：

- `lc_agent_name=knowledge-graph-researcher`
- `retrieval_profile=kg-official-agentic-rag-v1`
- 固定 budget 和实际 model/tool/query/retry 计数
- 首选工具、补充工具和是否发生 fallback
- Retriever 返回 Document 数
- final status、termination reason、error category
- token、cost 和 latency

不得记录凭据、完整连接串、未裁剪文档全文或敏感 provider 响应。

运维文档必须说明如何创建 project-scoped 成本、异常调用数、长延迟、budget、timeout 和
unavailable 告警。LangSmith 用于观测和告警，不是运行时 kill switch。

## 15. 文件改动范围

预计修改：

- `apps/agent-server/app/agent/params/subagents/knowledge_graph_researcher.py`
- `apps/agent-server/tests/agent/test_knowledge_graph_researcher_contract.py`
- `apps/agent-server/tests/agent/test_knowledge_graph_search.py`
- `apps/agent-server/tests/agent/test_knowledge_graph_query.py`
- `apps/agent-server/tests/agent/test_knowledge_graph_capabilities.py`（删除或替换）
- `apps/agent-server/tests/agent/test_knowledge_graph_evidence.py`
- `apps/agent-server/tests/agent/test_knowledge_graph_readonly.py`
- `apps/agent-server/tests/integration/test_knowledge_graph_live.py`
- 按测试职责需要新增 Retriever/tool-selection/evaluation 测试
- `docs/architecture/windows-desktop-agent-core-loop.md`
- `docs/DEVELOPMENT_TESTING.md`

不修改 Desktop Host、Tauri、MCP providers 或 `.mcp.json`。

## 16. 实施顺序

1. 先把当前“连接成功但检索不到”固化为失败的真实/集成测试。
2. 用契约测试删除通用 search/inspect API，固定五个工具。
3. 建立共享 `Neo4jGraph`、embeddings 和 lazy `from_existing_index` factories。
4. TDD 实现 Document Hybrid 和默认 GraphRAG Retrieval Query。
5. TDD 实现 Entity 和 Community Retriever 的空数据行为。
6. TDD 重建 GraphCypherQAChain，使用有界基础 schema 和 direct return。
7. 删除手写 full-text、fusion、capability router、driver wrapper 和 dimension probe。
8. 添加官方 retry/call-limit middleware、deadline guard 和 response format。
9. 建立 LangSmith 评测数据集和本地 deterministic evaluator。
10. 运行 Agent Server 全量测试。
11. 执行真实 Neo4j/模型 E2E，记录脱敏 trace、调用数、token、cost 和 latency。
12. 同步架构、开发测试和告警文档。

实现遵循 TDD：每一步先产生能证明当前缺陷或目标边界的失败测试，再做最小生产改动。

## 17. 完成定义

只有同时满足以下条件，才能宣称完成：

- 当前已完成文档问题能通过 Document/Graph Retriever 找到真实证据。
- 子代理只暴露五个固定工具，模型不能配置底层检索。
- Hybrid 完全由 `Neo4jVector(search_type="hybrid")` 执行。
- 所有图扩展只使用固定、受测的 `retrieval_query`。
- 手写全文检索、fusion、capability router 和私有 Neo4j 协议层已经删除。
- GraphCypherQAChain 使用基础 schema、direct return 和数据库只读凭据。
- Entity/Community 空数据不阻塞启动，并返回准确的 `no_evidence`。
- 单个子代理 run 无法突破官方 model/tool/query/retry 限制。
- deadline/cancellation 后不再启动新外部调用。
- 结构化输出和主 Agent 降级行为通过测试。
- LangSmith 数据集至少验证 Document、Graph、Cypher、no-evidence 和 unavailable 类别。
- Agent Server 全量测试通过。
- 真实 E2E 未执行或 Entity/Community 仍 blocked 时，交付说明如实记录。

## 18. 已知残余风险

- Entity embedding 和 Community 数据尚未生成，对应工具目前只能验证安全空结果。
- `k=5` 和 `effective_search_ratio=5` 是 llm-graph-builder 基线，不是已证明的最优值。
- GraphCypherQAChain 生成的 Cypher 仍可能失败；基础 schema、examples 和一次 Graph
  fallback 只能提高成功率，不能保证所有自然语言问题成功。
- Deep Agents 字典式 SubAgent 仍由模型选择工具；明确的工具职责和硬预算降低最坏成本，
  但工具选择准确率仍需 LangSmith 数据验证。
- 当前本机 Neo4j 账户若不是只读账户，功能测试不能替代生产最小权限配置。
- 同步 provider 调用不能被 Python 可靠强杀；单次 timeout 是最后一道收敛边界。
- `langchain-neo4j==0.10.0` 当前可能在新版 Neo4j 上触发内部 vector procedure deprecation
  warning。实现应继续使用官方包并跟踪上游兼容更新，不得因此改回手写 vector Cypher。

## 19. 官方参考

- LangChain Agentic RAG：
  <https://docs.langchain.com/oss/python/deepagents/retrieval#agentic-rag>
- LangChain Retriever：
  <https://docs.langchain.com/oss/python/langchain/knowledge-base#use-retrievers>
- LangChain `create_retriever_tool`：
  <https://reference.langchain.com/python/langchain-core/tools/retriever/create_retriever_tool>
- `Neo4jVector`：
  <https://reference.langchain.com/python/langchain-neo4j/vectorstores/neo4j_vector/Neo4jVector>
- `Neo4jVector.from_existing_index`：
  <https://reference.langchain.com/python/langchain-neo4j/vectorstores/neo4j_vector/Neo4jVector/from_existing_index>
- `Neo4jGraph`：
  <https://reference.langchain.com/python/langchain-neo4j/graphs/neo4j_graph/Neo4jGraph>
- `GraphCypherQAChain`：
  <https://reference.langchain.com/python/langchain-neo4j/chains/graph_qa/cypher/GraphCypherQAChain>
- Deep Agents SubAgent：
  <https://reference.langchain.com/python/deepagents/middleware/subagents/SubAgent>
- Deep Agents structured output：
  <https://docs.langchain.com/oss/python/deepagents/subagents#structured-output>
- `ToolRetryMiddleware`：
  <https://reference.langchain.com/python/langchain/agents/middleware/tool_retry/ToolRetryMiddleware>
- `ToolCallLimitMiddleware`：
  <https://reference.langchain.com/python/langchain/agents/middleware/tool_call_limit/ToolCallLimitMiddleware>
- `ModelCallLimitMiddleware`：
  <https://reference.langchain.com/python/langchain/agents/middleware/model_call_limit/ModelCallLimitMiddleware>
- LangChain custom middleware：
  <https://docs.langchain.com/oss/python/langchain/middleware/custom>
- Neo4j semantic indexes：
  <https://neo4j.com/docs/cypher-manual/current/indexes/semantic-indexes/>
- Neo4j GraphRAG retrievers：
  <https://neo4j.com/docs/neo4j-graphrag-python/current/user_guide_rag.html>
- Neo4j LLM Graph Builder features：
  <https://neo4j.com/developer/genai-ecosystem/llm-graph-builder-features/>
- llm-graph-builder：
  <https://github.com/neo4j-labs/llm-graph-builder>
