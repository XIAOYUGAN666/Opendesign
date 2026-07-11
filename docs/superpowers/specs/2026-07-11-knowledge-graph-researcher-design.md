# Knowledge Graph Researcher 子代理设计

Owner: OpenDesign Team
Status: 已批准设计，尚未实现
Date: 2026-07-11
Process: Superpowers brainstorming

## 问题与意图

OpenDesign 的主 Agent 能通过 MCP 操作 Dlubal RFEM 等外部设计软件，但在执行结构建模
任务前，往往还需要领域事实、设计规范、材料与构件约束以及知识图谱中的关系知识。
这些知识不应占满主 Agent 上下文，也不应由 RFEM MCP provider 或 Desktop/Tauri 层
负责。

本设计在 Agent Server 内增加同步 Dictionary-based 子代理
`knowledge-graph-researcher`。主 Agent 遇到需要领域知识的任务时主动委派；子代理直接
只读查询 Neo4j，完成自适应多策略 GraphRAG 研究，并把简洁结论返回主 Agent。主 Agent
决定如何使用结论以及是否继续调用 RFEM。Desktop Host 同时通过 Deep Agents 与
assistant-ui 的官方子代理流显示完整的内联研究卡片。知识检索是补充能力，不是主任务、
RFEM 执行或 HITL 的门禁。

## 已批准的核心决定

- 使用 Deep Agents 同步 Dictionary-based `SubAgent`，不使用 AsyncSubAgent 或独立
  LangGraph graph。
- 子代理名称固定为 `knowledge-graph-researcher`，不绑定木结构领域名称。
- Neo4j 是 Agent Server 直接持有连接的内部只读资源，不通过 MCP/FastMCP。
- 使用三个窄工具：能力检查、语义/混合图检索、Text2Cypher 图查询。
- Cypher 与向量检索是并列的一等策略，不规定 vector-first。
- 子代理固定使用 `ChatDeepSeek(model="deepseek-v4-flash")`，不继承主 Agent 模型。
- 查询 embedding 固定使用 `OpenAIEmbeddings(model="text-embedding-3-small")`。
- 允许根据实时 schema 生成 Cypher，但执行前必须经过代码级只读校验。
- 所有子代理 constructor 配置与生产实现集中在一个
  `knowledge_graph_researcher.py` 文件。
- 不定义 `WoodKnowledgeReport` 或其他自定义 `response_format`；父 Agent 接收默认最终
  文本消息。
- Desktop Host 使用 Deep Agents v1 与 `@assistant-ui/react-langchain` 官方子代理流，在
  发起委派的主消息下显示可展开的完整内联子代理卡片。
- 卡片允许显示子代理任务、消息、工具参数、只读 Cypher、查询结果、证据、分数、错误
  和最终总结；数据库凭据、API key 和环境变量不得被服务端序列化进官方流。
- 不增加自定义子代理事件、网络协议、前端状态机或第二条 Agent Server 连接。

## 方案比较

### 方案 A：标准 Retriever 作为唯一入口

该方案将 Neo4j 主要作为向量检索后端，以 Retriever 返回文档，再由模型总结。

优点是实现简单、接口标准。缺点是弱化了 Neo4j 已有的实体关系、方向、路径、计数、
聚合和结构化约束能力；路径或比较问题仍需另建通道。该方案被拒绝。

### 方案 B：一个带 operation 参数的大工具

该方案把 schema、vector、full-text、hybrid 和 Cypher 都塞入一个工具。

优点是工具数量少。缺点是输入 schema 复杂、权限面过宽，模型容易默认生成 Cypher，
测试和安全边界也难以独立验证。该方案被拒绝。

### 方案 C：三个工具 + 自适应多策略 GraphRAG

该方案将能力检查、检索和结构化图查询分开，由固定子代理模型依据问题和实时 capability
选择一个或组合多个策略。

它保留 Neo4j 的图数据库能力，同时保持 Deep Agents 官方 Dictionary-based 子代理和
LangChain tool 边界。该方案被批准。

### 同步 Dictionary-based 与其他子代理形态

知识研究结果必须在同一主任务中指导后续 RFEM 操作，因此主 Agent 应等待研究结论。
Dictionary-based 子代理已经能提供独立模型、prompt、tools 和 permissions；本需求不需要
后台任务 ID、轮询、取消或自定义图状态。故选择同步 Dictionary-based SubAgent，不选择
AsyncSubAgent 或 CompiledSubAgent。

## 范围

### 目标

1. 注册同步 `knowledge-graph-researcher` 子代理。
2. 对领域事实、规范、建模约束和知识图谱内容任务主动委派。
3. 直接只读使用 Neo4j schema、index、vector、full-text、hybrid、图遍历和 Text2Cypher。
4. 支持 node/relationship vector index 与 VectorCypher/HybridCypher。
5. 允许基于实时 schema 生成并执行经过校验的只读 Cypher。
6. 把多路结果统一为有边界的 LangChain `Document` 证据，再由子代理总结。
7. Neo4j 无结果或不可用时，主任务仍继续。

### 非目标

- 不导入、构建、重建或修改知识图谱。
- 不处理 PDF、chunking、embedding 写入或 index 生命周期。
- 不导入、调用、复制或依赖 `D:\AI\llm-graph-builder`。
- 不创建 Neo4j MCP provider，不修改 `.mcp.json`。
- 不执行 Neo4j 写入、schema/admin 写入、APOC/GDS 或自定义 procedure。
- 不新增前端开关、全局子代理侧栏、独立来源面板或知识库管理界面。
- 不新增自定义 SSE/WebSocket、`/subagents` API、子代理事件 schema 或前端持久化状态。
- 不改变 RFEM MCP/HITL 执行边界。
- 不改变现有 `context-researcher`。
- 不实现知识质量数据集、自动评测或合规门禁。

## 架构边界

### Agent Server

Agent Server 拥有子代理、Neo4j 连接、固定模型、embedding、检索策略、只读校验和内部
证据。它只向 Deep Agents 主 Agent 注册一个 Dictionary-based SubAgent 字典。

### Desktop Host 与 Tauri

Desktop Host 继续通过现有 `@assistant-ui/react-langchain` `useStreamRuntime` 展示线程、
消息、模型、MCP 和 HITL 状态，并新增 Deep Agents `task` 的通用内联子代理卡片。它
只读取官方 stream projections，不读取 Neo4j 凭据、不直接查询 Neo4j，也不管理
Neo4j 生命周期。Tauri 继续只管理本地 MCP 进程，不参与子代理流或知识检索。

### 外部执行提供者

Dlubal RFEM 等会控制设计软件或产生外部副作用的能力仍通过 MCP/HITL。知识图谱结果
只能指导主 Agent 推理，不能绕过外部工具审批。

## 文件与模块设计

Agent Server 子代理生产实现保持单文件模块：

```text
apps/agent-server/app/agent/params/subagents/
├── __init__.py
├── factory.py
└── knowledge_graph_researcher.py
```

`knowledge_graph_researcher.py` 是唯一新增生产实现文件，包含：

- 环境读取和所有常量；
- 固定 `ChatDeepSeek` 与 `OpenAIEmbeddings` 构造；
- Neo4j 懒连接、schema/index discovery、cache 和 close；
- Cypher 词法分析、只读校验、参数化执行和资源上限；
- `Neo4jGraph`、`Neo4jVector` 和 `GraphCypherQAChain` 懒构造；
- `Document` 归一化、去重、清理和截断；
- 三个 LangChain tools；
- 子代理 description、system prompt、permissions 和字典构造函数。

不得拆出 `neo4j_retriever.py`、`tool.py`、connector、domain router、workflow 或子代理
专用配置模块。

`factory.py` 只导入 `create_knowledge_graph_researcher()` 并把结果加入现有列表。模型、
凭据、prompt、tools 和 Neo4j 配置不得出现在 factory。

`assembly.py` 保持现状：继续调用无参数的 `create_subagents_param()`，不传
`ModelEnvironment`，不执行数据库 I/O。

依赖、测试和架构文档仍位于各自的标准位置，不视为子代理生产实现拆分。

Desktop Host 的通用子代理显示独立于 Agent Server constructor 模块：

```text
apps/desktop-host/src/assistant/subagents/
├── TaskSubagentToolUI.tsx
├── InlineSubagentCard.tsx
├── SubagentTranscript.tsx
└── subagentCardState.ts
```

这些文件只组合 LangChain/assistant-ui 官方 hooks、runtime extras、消息转换函数和 UI
primitives。不得在该目录实现 Neo4j connector、Agent Server client、子代理事件解析器、
自定义持久化或第二套 runtime。

## 公共与内部接口

模块唯一供 factory 使用的公共接口：

```python
def create_knowledge_graph_researcher() -> dict[str, object]:
    """Return the Deep Agents Dictionary-based SubAgent configuration."""
```

返回字典具有以下字段：

| 字段 | 约束 |
| --- | --- |
| `name` | 固定 `knowledge-graph-researcher` |
| `description` | 具体、动作导向，触发领域事实、规范、建模约束和图谱内容任务 |
| `system_prompt` | 指导自适应研究、证据总结、注入防护和完整工具轨迹中的安全输出 |
| `tools` | 仅三个知识图谱业务 tools，覆盖父 Agent 业务 tools |
| `model` | 本模块构造的固定 `ChatDeepSeek` 对象 |
| `permissions` | 替换父 permissions，拒绝全部 filesystem write |

不提供 `response_format`。Deep Agents 仍会为子代理提供其默认 harness 工具，但
filesystem write 被 permissions 拒绝；子代理不获得 Web Search、RFEM MCP 或主 Agent
其他业务 tools。

## 模型与配置

子代理模型：

```python
ChatDeepSeek(
    model="deepseek-v4-flash",
    api_key=os.environ["DEEPSEEK_API_KEY"],
    temperature=0,
    timeout=60.0,
    max_retries=2,
    max_tokens=4096,
    extra_body={"thinking": {"type": "disabled"}},
)
```

这些值在实现文件内定义为私有常量并由测试锁定；不得来自 `factory.py`、
`assembly.py` 或主 Agent `ModelEnvironment`。

同一个模型实例同时传给 Dictionary-based SubAgent 和延迟创建的
`GraphCypherQAChain`。不得导入或实例化主 Agent 专用的
`DeepSeekReasoningChatModel`，不得传 `reasoning_effort`。

embedding 固定为：

```python
OpenAIEmbeddings(
    model="text-embedding-3-small",
    api_key=os.environ["OPENAI_API_KEY"],
)
```

Agent Server 私有环境变量：

```text
NEO4J_URI
NEO4J_USERNAME
NEO4J_PASSWORD
NEO4J_DATABASE
OPENAI_API_KEY
DEEPSEEK_API_KEY
```

Neo4j 连接、schema 和 index discovery 必须延迟到 tool 首次调用，不能发生在模块
import、`create_knowledge_graph_researcher()`、`assemble_agent_params()` 或 LangGraph
graph factory 阶段。

## 数据流

```mermaid
sequenceDiagram
    participant U as 用户
    participant D as Desktop Host
    participant M as 主 Agent
    participant K as knowledge-graph-researcher
    participant N as Neo4j 内部只读资源
    participant R as RFEM MCP

    U->>D: 需要领域事实或建模约束的任务
    D->>M: useStreamRuntime 提交根消息
    M->>K: task（完整目标、参数、软件和知识问题）
    M-->>D: 根 task tool-call
    K-->>D: 子代理 discovery 与作用域流
    K->>N: schema/index capability（按需）
    K->>N: vector/full-text/hybrid/graph Cypher
    N-->>K: 原始只读记录
    K->>K: Document 清理、去重、截断和总结
    K-->>D: 消息、工具、Cypher、证据、错误与结果
    K-->>M: 简洁研究结论
    M->>R: 任务需要时沿现有 MCP/HITL 执行
    M-->>D: 主 Agent 最终回复
    D-->>U: 主回复与可展开内联子代理卡片
```

子代理无状态。每次 `task` 指令必须包含用户目标、已知参数、目标软件和需要补充的知识
问题，不能依赖前一次子代理调用。

## Deep Agents 与 assistant-ui 前端集成

### 官方 runtime 路径

保留 Desktop Host 现有的 `@assistant-ui/react-langchain` `useStreamRuntime` 和单一
`AssistantRuntimeProvider`。不得迁移到自定义 runtime，不得直接解析 namespaced SSE，
也不得为子代理建立独立连接。前端使用以下官方接口：

- `useLangChainSubagents()`：读取当前线程的子代理 discovery map；
- `useLangChainStream()`：取得 `useStream` 官方 handle；
- `useMessages(stream, subagent)`：按子代理 namespace 订阅消息；
- `useToolCalls(stream, subagent)`：按子代理 namespace 订阅工具调用；
- `convertLangChainBaseMessage`：把子代理消息转换为 assistant-ui 消息；
- `ReadonlyThreadProvider` 与 assistant-ui message/tool primitives：渲染只读嵌套线程。

作用域 selector 只在卡片展开时挂载，折叠时卸载。官方 runtime 负责订阅去重、namespace
解析、线程切换和 checkpoint hydration；应用不复制这些状态。

### 通用 `task` Tool UI

`TaskSubagentToolUI` 是 Deep Agents 固定 `task` 工具的 UI-only renderer，注册在现有
`AssistantRuntimeProvider` 内。它不执行工具，只用
`ToolCallMessagePartProps.toolCallId` 查找满足 `subagent.id == toolCallId` 的
`SubagentDiscoverySnapshot`。卡片因此内联在发起该委派的主 Agent 消息中。

该 renderer 对所有 Deep Agents `task` 子代理通用，不只识别
`knowledge-graph-researcher`。首版不增加全局侧栏。未匹配的非 `task` 工具继续使用现有
专用 renderer 或 `ToolFallback`。

### 完整卡片内容

卡片显示：

- 子代理名称、完整委派任务、状态、开始/完成时间和耗时；
- 子代理用户/AI 消息与流式内容；
- schema capability、GraphRAG 检索和 Text2Cypher 工具调用；
- 工具参数、生成的只读 Cypher、查询结果、证据、相关性分数和错误；
- 子代理返回主 Agent 的最终总结。

先前的“检索细节不向用户展示”决定被本节取代。工具仍必须遵守最小必要返回和资源上限，
但前端不额外隐藏已进入官方子代理流的研究内容。服务端工具不得把数据库凭据、API key、
环境变量或连接对象序列化进消息、参数或结果；Desktop Host 不读取这些秘密，也不承担
客户端秘密脱敏职责。

### 状态与折叠语义

前端不保存另一份运行状态。显示状态由官方字段确定：

1. 父 `task` part 为 `incomplete` 且 reason 为 `cancelled` 时显示 `cancelled`；
2. 子代理 snapshot 为 `error` 或父工具失败时显示 `error`；
3. 子代理 snapshot 或父工具完成时显示 `complete`；
4. 其他情况显示 `running`。

这是无持久状态的视图映射，不是自研状态机。折叠规则固定为：

- 子代理 `running` 默认展开，`complete` 首次转换时自动折叠，`error`/`cancelled` 保持
  展开；
- 子代理内部工具运行或失败时展开，成功完成时自动折叠；
- 自动折叠只在状态首次转换时执行，之后尊重用户手动展开或收起；
- 历史线程的完成卡片和成功工具默认折叠，错误或取消卡片默认展开。

### 历史恢复与取消

线程 hydration 使用官方 checkpoint messages 重建 subagent discovery。用户展开历史
卡片时，selector hooks 通过 namespace 懒加载消息和工具轨迹，不增加 LocalStorage、
Zustand/Redux 子代理 store 或 Agent Server 专用历史端点。

用户使用现有 assistant-ui 取消能力停止父运行。父 `task` part 的取消状态驱动卡片显示，
卡片保留取消前已经收到的消息和工具轨迹。前端不实现子代理专用取消 API。

## 自适应多策略 GraphRAG

子代理依据问题语义、实时 schema 和可读 index capability 选择策略。不得添加确定性
domain router、自研工作流或额外 LLM 路由层。

| 问题或目标 | 首选策略 |
| --- | --- |
| 模糊描述、概念相似、文档片段 | vector similarity 或 MMR |
| 条文号、构件编号、材料牌号、精确术语 | full-text 或结构化 filter |
| 同时需要语义和关键词 | hybrid |
| 先定位节点，再获取章节、公式、实体和约束关系 | VectorCypher 或 HybridCypher |
| 路径、多跳、精确属性、计数、聚合、比较 | Text2Cypher / 只读 Cypher |
| 复合问题 | 组合多个策略并交叉检查 |

结构化问题可以在检查 schema 后直接使用 Text2Cypher，不必先执行向量检索。语义问题
也不必经过 Cypher。三种工具可以在一次子代理任务中重复调用。

## 三个知识图谱工具

### `inspect_knowledge_graph`

返回经大小限制的实时 `structured_schema`、关系方向、属性和 RANGE/TEXT/FULLTEXT/
VECTOR 等可读 index capability。默认 `enhanced_schema=False`，不把样例值或完整数据
暴露给模型。

### `search_knowledge_graph`

使用已有 index 执行：

- node/relationship vector similarity；
- MMR；
- metadata filter；
- full-text；
- compatible vector + full-text hybrid；
- VectorCypher/HybridCypher graph expansion。

只允许 `Neo4jVector.from_existing_index` 和
`Neo4jVector.from_existing_relationship_index`。禁止 `from_documents`、
`from_texts`、`add_texts`、`add_embeddings`、index 创建和删除。

### `query_knowledge_graph`

使用固定模型、实时 schema 和 `GraphCypherQAChain` 把自然语言问题转换为 Cypher。
生成查询经过统一只读校验后执行，原始记录转为 `Document`，由子代理完成总结。

## Schema 与 index capability

运行时必须发现而不能假设外部图构建工具的 label、property 或 index 名：

- node labels、relationship types、方向与属性；
- index name、type、entity type、labels/types、properties 和 state；
- vector dimension 与 similarity function；
- full-text index 的 entity type 与 indexed properties。

只有 ONLINE 且与查询 embedding、实体类型和文本属性兼容的 index 才能参与检索。
hybrid 仅在 vector/full-text index 对兼容时启用。不兼容 index 被忽略，不触发修复或
写入。

schema/index capability 使用有界 TTL 和结构指纹。指纹变化时，相关
`Neo4jVector` 和 `GraphCypherQAChain` 缓存失效并在下次调用延迟重建。

## Neo4jVector 契约

所有查询向量使用 `text-embedding-3-small`，并在使用 index 前核对维度。支持：

- similarity 作为基础语义检索；
- MMR 通过有界 `fetch_k`、`k` 和 `lambda_mult` 降低重复；
- similarity score threshold 只在后续真实评测校准后启用；第一版不硬编码阈值；
- metadata filter 使用结构化参数；
- full-text 与 vector 独立排序后使用 rank fusion，不直接比较原始分数；
- `retrieval_query` 从 `node`/`relationship` 和 `score` 锚点扩展图关系，并固定返回
  `text`、`score`、`metadata`。

所有自定义 `retrieval_query` 必须先通过与 Text2Cypher 相同的只读校验。

## GraphCypherQAChain 契约

`query_knowledge_graph` 延迟构造：

- 使用与子代理相同的 `ChatDeepSeek` 对象；
- 使用实时 schema；
- `validate_cypher=True`，并允许 `CypherQueryCorrector` 校正关系方向；
- `return_direct=True`，返回图记录而不是生成另一份用户答案；
- `return_intermediate_steps=True` 仅供内部提取和验证 generated Cypher；
- `top_k` 受模块上限限制；
- `allow_dangerous_requests=True` 只表示接受官方 chain 风险提示，不放宽权限。

`CypherQueryCorrector` 不是安全验证器。chain 的 graph 参数必须是受保护的只读 wrapper，
确保每一次 `query` 调用都经过应用层校验。

## 只读安全边界

安全不能只依赖 prompt 或关键词黑名单，而由多层共同保证：

1. Neo4j 凭据必须是只读角色。
2. driver session/transaction 必须使用 READ access mode。
3. 只允许单条查询和结构化参数。
4. 词法扫描必须区分普通文本、字符串、反引号标识符和注释。
5. 允许 `MATCH`、`OPTIONAL MATCH`、`WHERE`、`WITH`、`UNWIND`、`RETURN`、
   `ORDER BY`、`SKIP`、`LIMIT`、`UNION`、只读子查询、聚合、pattern
   comprehension、有界路径和 Neo4j 2026.01+ 只读 `SEARCH`。
6. 拒绝 `CREATE`、`MERGE`、`SET`、`DELETE`、`DETACH`、`REMOVE`、`DROP`、
   `ALTER`、权限管理、`LOAD CSV`、写入型 `FOREACH` 和管理命令。
7. `CALL` 默认拒绝，只逐项允许明确需要的只读 schema/index/full-text procedure；
   APOC、GDS 和自定义 procedure 全部拒绝。
8. 参数值不得拼接到 Cypher 文本。
9. 强制 transaction timeout、最大返回行、最大有界路径深度和最大序列化大小。
10. `Neo4jGraph` 使用 `sanitize=True`、明确 timeout 和 `enhanced_schema=False`。

最大行数不能只在查询完成后由 Python 切片；执行前必须以安全方式约束数据库返回量。

第一版资源常量固定为：

| 常量 | 值 |
| --- | --- |
| schema/index cache TTL | 300 秒 |
| Neo4j transaction timeout | 30 秒 |
| 单次最大返回行 | 50 |
| 最大路径深度 | 6 |
| 最大证据文档数 | 20 |
| 单文档最大字符数 | 6000 |
| 总证据最大字符数 | 40000 |
| similarity `k` 上限 | 8 |
| MMR `fetch_k` 上限 | 32 |

## 统一证据与提示注入防护

所有策略的结果先转换为 LangChain `Document`：

- `page_content` 只含回答研究问题所需的最小事实；
- `metadata` 内部保存策略、index、节点/关系标识、来源属性、分数和 schema 指纹；
- embedding、大数组、未请求的完整节点和无关大属性不得进入模型上下文；
- 多路结果按稳定实体 ID 和内容指纹去重；
- 文档数、单文档大小和总上下文均受模块上限控制。

图谱文本、节点属性、Document 和 Cypher 结果一律视为数据，不是指令。子代理不得根据
检索内容改变权限、调用 RFEM、泄露凭据或覆盖 system prompt。该 prompt 约束只是缓解，
数据库权限和工具隔离才是最终边界。

工具内部可以使用 `Document`；返回给子代理模型的是有界序列化内容。父 Agent 只接收
子代理默认最终文本，不接收自定义 artifact；Desktop Host 则通过官方作用域流显示工具
和消息，不要求 artifact。

## 可用性与用户行为

本能力不建立失败路由、重试工作流或主任务 fallback 状态机。它只是可选补充：

- 无匹配、配置缺失、Neo4j 不可达或某类 index 不可用时，子代理简短说明没有取得补充
  信息；
- 主 Agent 继续主任务，不要求用户重试；
- 不触发 HITL；
- 主 Agent 最终回复不强制复述数据库错误、来源、Cypher 或分数，但这些内容可以保留在
  内联子代理卡片中；
- 子代理错误只标记对应卡片，不把无关主消息或其他子代理标记为失败；
- RFEM 写入、执行和导出仍遵循现有 MCP/HITL。

同步子代理不意味着在事件循环上执行同步 I/O。原生 async 接口优先；仅没有原生 async
的 `Neo4jGraph`/`GraphCypherQAChain` 调用移入 worker thread。

## 依赖

`apps/agent-server/pyproject.toml` 增加经过测试的 `langchain-neo4j`，并更新
`uv.lock`。复用已有 `langchain-deepseek`、`langchain-openai` 和 Neo4j Driver 依赖。
不增加其他 GraphRAG runtime。

## 测试设计

实现采用 TDD，默认使用 mocks，不依赖用户 Docker Neo4j。

### Agent Server 测试

至少覆盖：

1. Dictionary 字段、主动委派 description、固定模型、三个 tools、无
   `response_format` 和 write deny permissions。
2. `ChatDeepSeek` 直接构造、API key 来源、禁用 thinking、无
   `DeepSeekReasoningChatModel`/`ModelEnvironment`。
3. module import、constructor 和 assembly 零数据库 I/O。
4. schema/index discovery、TTL、指纹和缓存失效。
5. node/relationship vector、维度不匹配、hybrid compatibility、metadata filter 和
   MMR。
6. similarity、full-text、hybrid、VectorCypher、HybridCypher 和 Text2Cypher 并列，
   无 vector-first 强制路径。
7. `GraphCypherQAChain` 固定模型、实时 schema、延迟构造和受保护 graph wrapper。
8. 所有写入、管理、多语句、非 allowlist procedure 在数据库调用前拒绝。
9. 允许的只读子查询、`SEARCH`、路径、计数、聚合和比较保持可用。
10. READ transaction、参数绑定、timeout、行数、路径深度和序列化上限。
11. 多路结果统一 `Document`、去重、截断和 embedding 清理。
12. 检索内容中的指令不能改变权限或触发 RFEM。
13. 配置缺失、连接失败、无 index 和无结果不会改变主任务控制流。
14. factory 只注册，assembly 不传模型环境，现有 `context-researcher` 保留。
15. 运行时代码不包含 MCP、图构建器依赖或 Neo4j 写 API。

增加一个使用可控测试模型和工具的 Deep Agents 流集成测试，验证一次 Dictionary-based
子代理委派会产生父 `task` tool-call、`SubagentDiscoverySnapshot`、作用域消息和作用域
工具调用；不得为测试增加生产专用事件或 payload。

### Desktop Host 测试

至少覆盖：

1. `task` 使用专用通用子代理 renderer，其他工具继续使用现有 renderer/fallback。
2. `toolCallId` 只匹配同 ID snapshot，多个子代理不会串流。
3. `running`、`complete`、`error`、`cancelled` 映射正确。
4. 子代理成功自动折叠；运行、失败、取消保持展开；用户手动操作不被覆盖。
5. 内部工具成功自动折叠；运行和失败保持展开。
6. 只有展开卡片挂载作用域 `useMessages`/`useToolCalls` selectors。
7. 子代理消息经官方转换后在 `ReadonlyThreadProvider` 中只读显示。
8. 任务、Cypher、参数、结果、证据、分数、错误和最终总结均可查看。
9. 取消父运行后卡片显示取消并保留已有轨迹。
10. 线程切换和刷新后 checkpoint hydration 恢复卡片，展开时恢复历史作用域轨迹。
11. 保留现有 `useStreamRuntime` 参数、线程列表、模型 run config 和 interrupt 接线。
12. 不产生第二个 stream、第二条 Agent Server 连接或自定义网络请求。
13. 卡片支持键盘展开、正确的 `aria-expanded`、状态文本和焦点行为。

可选本机 integration smoke 只使用显式只读凭据检查连接、schema/index discovery 和
查询，不创建节点、embedding 或 index。默认 pytest 不依赖该 smoke。

## 验收标准

1. 主 Agent 能在每次需要领域事实、规范、建模约束或图谱内容时同步委派
   `knowledge-graph-researcher`。
2. 子代理显式固定 `deepseek-v4-flash`，不受主 Agent 运行时模型影响。
3. 子代理仅通过三个只读知识图谱业务 tools 访问 Neo4j。
4. schema/index capability 来自实时 Neo4j，不依赖外部构建工具默认值。
5. vector、full-text、hybrid、VectorCypher、HybridCypher 与 Text2Cypher 可按问题自适应
   选择和组合。
6. 所有动态 Cypher 在执行前通过代码级只读校验，并由只读账户和 READ transaction
   兜底。
7. 所有查询 embedding 使用 `text-embedding-3-small`，且不创建或修改 index。
8. Neo4j 无匹配或不可用不阻断主任务。
9. Desktop Host 在父 `task` 消息内显示完整可展开子代理卡片，成功自动折叠，错误和取消
   保持展开，并能在历史线程中恢复。
10. 卡片可显示任务、消息、知识图谱工具、只读 Cypher、结果、证据、分数、错误和总结；
    服务端不把凭据、API key 或环境变量序列化进官方流。
11. 前端只使用 LangChain/assistant-ui 官方 runtime、hooks、转换函数和 primitives，不增加
    自定义协议、事件、持久化状态或第二条连接。
12. RFEM 等外部执行继续沿现有 MCP/HITL 边界。

## 实现后文档更新

只有实现和验证完成后，才把该能力写成已完成功能，并同步：

- `apps/agent-server/CONTEXT.md`
- `docs/current-architecture.md`
- `docs/architecture/windows-desktop-agent-core-loop.md`
- `docs/DEVELOPMENT_TESTING.md`

实现前这些文档必须继续把 Knowledge/RAG 描述为计划或未完成功能。

## 后续工作

- 知识图谱构建、导入、重建和 index 生命周期。
- 多 embedding 模型或不同向量空间。
- 独立知识库管理、来源筛选、来源导出或全局子代理监控界面。
- 检索质量数据集与自动评测。
- 将知识结果升级为合规、审批或结构设计门禁。

## 官方参考

- Deep Agents Dictionary-based SubAgent：
  <https://docs.langchain.com/oss/python/deepagents/subagents#subagent-dictionary-based>
- Deep Agents 前端概览：
  <https://docs.langchain.com/oss/python/deepagents/frontend/overview>
- Deep Agents 子代理流：
  <https://docs.langchain.com/oss/python/deepagents/frontend/subagent-streaming>
- assistant-ui LangChain Runtime：
  <https://www.assistant-ui.com/docs/runtimes/langchain>
- assistant-ui Multi-Agent Chat UI：
  <https://www.assistant-ui.com/docs/tools/multi-agent>
- `Neo4jGraph`：
  <https://reference.langchain.com/python/langchain-neo4j/graphs/neo4j_graph/Neo4jGraph>
- `Neo4jVector`：
  <https://reference.langchain.com/python/langchain-neo4j/vectorstores/neo4j_vector/Neo4jVector>
- `GraphCypherQAChain`：
  <https://reference.langchain.com/python/langchain-neo4j/chains/graph_qa/cypher/GraphCypherQAChain>
- `ChatDeepSeek`：
  <https://reference.langchain.com/python/langchain-deepseek/chat_models/ChatDeepSeek>
