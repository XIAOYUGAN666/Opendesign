# Knowledge Graph Researcher 子代理设计

Owner: OpenDesign Team

Status: 已确认设计，尚未实现
Date: 2026-07-11

## 摘要

OpenDesign 将新增一个同步的 Deep Agents Dictionary-based 子代理
`knowledge-graph-researcher`。它是 Agent Server 内部的、仅补充上下文的知识
检索能力：直接使用 `langchain-neo4j` 读取 Neo4j，并把简洁的内部研究结论返回给
主 Agent。它不使用 MCP，不管理或重建知识图谱，不执行 Neo4j 写入，也不阻断主任务。

用户请求涉及领域事实、规范、建模约束或知识图谱内容时，主 Agent 应主动通过
`task` 委派该子代理。主 Agent 独自决定如何使用返回内容，以及是否继续调用 RFEM
等外部 MCP 工具。知识检索过程、Cypher、来源、分数和“已查询知识库”的事实均不得
出现在用户可见的最终回复中。

本设计使用 Deep Agents 的 Dictionary-based `SubAgent` 形式：
<https://docs.langchain.com/oss/python/deepagents/subagents#subagent-dictionary-based>。
Neo4j 集成使用官方 `langchain-neo4j`：
<https://reference.langchain.com/python/integrations/langchain_neo4j/>。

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
5. 把新子代理的全部生产实现与 Dictionary 构造配置收敛至一个模块文件；主 Agent
   参数装配层只负责注册它。
6. 让知识检索成为尽力而为的内部补充：Neo4j 无结果、不可用或某类 index 不可用时，
   主任务继续执行。

## 非目标

- 不实现知识图谱导入、PDF 处理、chunking、embedding 写入或 index 创建/重建。
- 不使用或封装 `D:\AI\llm-graph-builder`。
- 不提供任意 Neo4j 写入、schema/admin 写入、APOC 写过程或消息历史写入。
- 不新建 Neo4j MCP / FastMCP provider，不把 Neo4j 写入 `.mcp.json`。
- 不增加前端知识库开关、检索 UI、来源面板或用户可见引用。
- 不将知识检索设为 RFEM、HITL 或任何主 Agent 行为的门禁。
- 不为子代理配置独立模型、模型路由或第二套 API key。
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
- `Neo4jGraph`、`Neo4jVector` 和 `OpenAIEmbeddings("text-embedding-3-small")`
  的内部构造；
- runtime schema 与可读 index 发现；
- 只读 Cypher 校验、参数处理、超时和结果限制；
- 唯一的 LangChain 知识图谱 tool；
- 子代理 system prompt、description、filesystem permission 及完整的
  Dictionary-based `SubAgent` 构造函数。

`factory.py` 只导入 `create_knowledge_graph_researcher()` 并将返回的字典加入
`create_subagents_param()` 的列表。它不得保存 Neo4j 配置、prompt、tool 列表或
任何该子代理的 constructor 参数。`assembly.py` 保持只负责汇总官方
`create_deep_agent(...)` 参数，不承载 Neo4j 实现。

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
    K->>N: schema / vector / full-text / 只读 Cypher
    N-->>K: 检索结果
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
- 不传入 `model` 字段，继承主 Agent 当前运行时选择的模型。
- `tools` 仅包含本模块定义的知识图谱 tool；不授予 Web Search、RFEM MCP 或其他
  原生业务 tool。
- 不传入自定义 `response_format`。父 Agent 接收 Deep Agents 默认的最终文本消息，
  而不是领域绑定的 Pydantic artifact。
- 通过子代理 permission 禁止所有 filesystem write，避免其内置文件工具产生副作用。

子代理是无状态的。因此主 Agent 发出的 `task` 描述必须包含用户目标、已知参数、
目标软件和需要补充的知识问题；不能期待下一次子代理调用记住前一次结果。

## 知识图谱 Tool

模块仅定义一个 LangChain tool：`knowledge_graph_query`。它向子代理提供操作型接口，
而不是向主 Agent 或用户暴露多组数据库工具。tool 支持以下只读操作：

| 操作 | 目的 |
| --- | --- |
| `schema` | 返回经大小限制的结构化 schema 与可读取 index 元数据。 |
| `vector` | 使用 `Neo4jVector` 连接现有 vector index，并进行语义检索。 |
| `fulltext` | 当数据库暴露可读全文/混合检索 index 时检索相关节点。 |
| `cypher` | 执行根据 runtime schema 生成且通过只读校验的参数化 Cypher。 |

tool 在一次研究任务内允许多次调用。例如子代理可以先读取 schema，使用向量检索取得
候选证据，再用只读 Cypher 沿关系回溯文档、章节、实体、公式或其他图节点。

### Vector 检索契约

所有接入的 Neo4j vector index 必须使用 `text-embedding-3-small`。本模块始终用：

```python
OpenAIEmbeddings(model="text-embedding-3-small")
```

生成查询向量。它只通过 `Neo4jVector` 连接已经存在的 index；不负责创建、删除、
更新 embedding 或改变 index 配置。运行时发现 schema 和 index 元数据，不能假设
任何外部构建工具的标签、属性或 index 名称。

### 只读 Cypher 边界

`cypher` 操作必须在代码中执行防御，而非依赖 prompt：

1. 只允许单条查询，并只接受 `MATCH`、`OPTIONAL MATCH`、`WHERE`、`WITH`、
   `UNWIND`、`RETURN`、`ORDER BY`、`SKIP`、`LIMIT`，以及经过显式允许的只读
   Neo4j index 查询过程和 schema/index 读取语句。
2. 拒绝 `CREATE`、`MERGE`、`SET`、`DELETE`、`DETACH`、`REMOVE`、`DROP`、
   `ALTER`、`GRANT`、`DENY`、`REVOKE`、`LOAD CSV`，以及未在 allowlist 中的
   procedure 调用。
3. 只接受结构化参数；不得把参数值拼接到 Cypher 文本。
4. 强制每次查询的事务超时和最大返回条数；请求的 `LIMIT` 不得越过模块上限。
5. Neo4j 数据库凭据必须拥有只读角色。代码校验和数据库角色共同构成边界。

同步 Neo4j 构造和查询不得阻塞 LangGraph 的事件循环。模块应延迟建立连接，并在
异步 tool 路径中把同步驱动工作移至 worker thread；不得在 `make_agent` 或
`create_deep_agent` graph factory 中进行同步数据库 I/O。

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
```

`OPENAI_API_KEY` 复用 Agent Server 现有的 OpenAI provider 配置，不建立第二套
embedding 密钥来源。实现应向 `apps/agent-server/pyproject.toml` 添加经过测试的
`langchain-neo4j` 依赖，并更新 `uv.lock`。

## 测试要求

实现以测试先行，并至少覆盖：

1. `create_knowledge_graph_researcher()` 返回正确名称、主动委派 description、唯一
   知识图谱 tool、无显式 `model`、无 `response_format` 和禁止 write 的 permissions。
2. `factory.py` 保留现有 `context-researcher`，并注册新子代理，但不保存新子代理的
   配置。
3. 环境配置缺失、连接失败、无结果、无 vector index 与单个检索操作失败均只产生内部
   补充不足，不改变主任务控制流。
4. `schema`、`vector`、`fulltext` 和 `cypher` 操作在 mock 的只读 Neo4j adapter 上
   使用正确的参数、超时和结果上限。
5. 每一个写入、管理或非 allowlist procedure 的 Cypher 都在数据库调用之前被拒绝。
6. 参数值通过 Cypher 参数传递而非字符串拼接。
7. 模块不导入或引用 `D:\AI\llm-graph-builder`，不调用 MCP，也不把 Neo4j 加入
   `.mcp.json`。
8. 主 Agent prompt 和子代理 description 明确要求对领域知识任务主动委派；用户可见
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
2. 子代理只能通过本模块的只读知识图谱 tool 访问 Neo4j，且继承主 Agent 运行时模型。
3. tool 可以发现 schema、使用已有 vector/full-text index，并对实时 schema 生成的
   Cypher 执行代码级只读校验。
4. 所有查询 embedding 使用 `text-embedding-3-small`，且不需要重建图谱或创建 index。
5. Neo4j 的不可用或无匹配不会阻断主任务。
6. 用户界面与最终回答没有新的知识检索、来源、Cypher 或数据库状态展示。
7. RFEM 等外部执行能力继续走既有 MCP/HITL 边界。

## 后续工作

以下事项需要单独设计：

- 多个 embedding 模型或不同向量空间的知识图谱。
- 知识图谱构建、导入、重建与 index 生命周期。
- 用户可见的知识来源、检索可解释性或知识库管理界面。
- 知识检索质量评估、数据集和自动化评测。
- 把知识检索升级为主任务门禁、合规验证或结构设计审批。
