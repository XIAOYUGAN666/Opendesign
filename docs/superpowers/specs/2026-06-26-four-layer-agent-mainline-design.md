# LangChain OSS Agent Mainline Design

日期：2026-06-26  
状态：待用户审查确认  
范围：`apps/agent-server`、`apps/desktop-host`、`packages/tool-contracts`、`docs/architecture`

## 1. 结论

主线不再定义为“Prompt 层、Context 层、Harness 层、Loop 层”四个物理模块，也不再定义为 `software_*`、`workspace_file`、RFEM、木结构或任何单一业务 workflow。

正确方向是：

```txt
通用生产 Agent 主线
  = Deep Agents agent harness
  + LangGraph production runtime
  + LangChain primitives
  + 可插拔 Domain Pack
```

四个 AI 工程支柱仍然必须满足，但它们是生产主线的工程关注点和验收维度，不是必须硬拆出来的四个目录：

- Prompt Engineering：任务是否被准确表达。
- Context Engineering：模型是否看到正确信息。
- Harness Engineering：模型是否能安全可靠地行动。
- Loop Engineering：系统是否能在反馈中收敛。

LangChain 开源栈已经提供这些能力的主体构建块。Opendesign 应该组合、配置和扩展这些构建块，而不是重新实现一套 agent loop、subagent 调度、HITL、checkpoint、memory、filesystem 或工具调用循环。

## 2. 官方构建块定位

基于 LangChain 官方文档，主线采用以下分工：

| 需求 | LangChain 开源栈构建块 | 在 Opendesign 中的职责 |
| --- | --- | --- |
| 可运行 agent harness | `deepagents.create_deep_agent` | 顶层生产 agent 主线，承接长任务、规划、工具、子智能体、文件系统、记忆和 HITL。 |
| 模型、prompt、tools、middleware | LangChain `create_agent` / tools / middleware / structured output | 提供模型调用、工具定义、结构化输出、动态提示词和中间件能力。 |
| 长任务运行时 | LangGraph | 提供 durable execution、streaming、checkpoint、thread state、HITL interrupt/resume、persistence。 |
| 澄清问题和人工介入 | LangGraph `interrupt()` / Deep Agents HITL | 主动向用户提问、等待审批、恢复执行；依赖 checkpointer 和同一个 `thread_id`。 |
| 上下文和领域知识 | Deep Agents skills、runtime context、filesystem backend、memory；LangChain retrieval | 通过渐进披露、检索、虚拟文件系统和长期记忆管理上下文。 |
| MCP 工具接入 | `langchain-mcp-adapters` + Deep Agents tools | 从 MCP server 加载工具后传入 `create_deep_agent`，不为每个工具重写接入层。 |
| 观察、评估、追踪 | LangGraph event stream；可选 LangSmith | 主线先保留开源运行事件和日志接口；LangSmith 可作为可选观测/eval 平台。 |

因此，本项目的职责不是发明“新四层框架”，而是定义：

- 如何选择和装配 Domain Pack；
- 如何把 Domain Pack 暴露为 skills、retrievers、tools、subagents、artifact schemas、eval cases；
- 如何设置权限、审批、运行预算、输出协议和日志；
- 如何让 UI/Agent Server 驱动 LangGraph interrupt/resume。

## 3. 不变的四个工程支柱

四个支柱必须覆盖，但不等于四个固定层级。

### 3.1 Prompt Engineering

Prompt Engineering 在主线中的对象是：

- system prompt；
- domain pack prompt fragments；
- skill `SKILL.md` 描述和完整指令；
- subagent instructions；
- output protocol / artifact schema；
- 约束、示例、风险声明、拒绝条件。

实现原则：

- 主线 prompt 必须领域无关，只描述 agent 的生产行为、澄清策略、权限边界和输出纪律。
- 领域知识不写死进主线 prompt，而由 Domain Pack 的 skills/prompts 提供。
- 输出要求优先使用 LangChain structured output 或明确的 artifact schema，而不是靠自然语言约定。

### 3.2 Context Engineering

Context Engineering 在主线中的对象是：

- Deep Agents input context：system prompt、skills、memory；
- Deep Agents runtime context：当前用户、项目、连接、工具配置、domain pack id；
- Deep Agents context compression：长任务自动摘要和上下文卸载；
- Deep Agents context isolation：通过 subagents 隔离重上下文工作；
- Deep Agents virtual filesystem / backend：保存中间产物、计划、草稿、引用；
- LangChain retrieval：document loaders、splitters、embeddings、vector stores、retrievers；
- LangGraph store：跨 thread 的长期记忆和用户/项目偏好。

实现原则：

- 不把所有业务资料一次性塞进 prompt。
- Domain Pack 提供 retriever 和 skill source，主线只按任务加载。
- 检索结果必须带来源、时间、适用范围和质量标记。
- 长任务中间产物进入虚拟文件系统或 store，而不是无限堆进消息历史。

### 3.3 Harness Engineering

Harness Engineering 在主线中的对象是：

- Deep Agents harness：工具调用循环、计划、子智能体、文件系统、HITL；
- LangChain tools：普通函数、LangChain Tool、MCP adapter tools；
- middleware：动态 prompt、工具可见性、错误处理、结构化输出、人类审批；
- permissions：`interrupt_on`、工具风险等级、文件系统权限、MCP tool allowlist；
- state：LangGraph checkpoint、thread state、runtime config；
- logs：tool events、stream events、interrupt payload、artifact metadata。

实现原则：

- 工具必须作为 LangChain/Deep Agents tools 进入 harness。
- MCP 是工具来源，不是主线架构。
- 业务系统、CAD、分析软件、文件、浏览器、数据库都只是 ToolProvider。
- side-effect 工具必须可被审批、拒绝或编辑。
- Opendesign 可以保留 capability registry / policy，但它们是工具元数据和权限配置，不是替代 Deep Agents 的自研 harness。

### 3.4 Loop Engineering

Loop Engineering 在主线中的对象是：

- Deep Agents task planning；
- 任务清单 / plan state；
- subagent delegation；
- LangGraph checkpoint 和 resume；
- interrupt-driven clarification / approval；
- retry budget；
- stop condition；
- verification tool / evaluator；
- final artifact synthesis。

实现原则：

- 主线不写自研无限 while loop。
- 长任务收敛依赖 Deep Agents 的计划、子智能体、上下文隔离和 LangGraph 的持久状态。
- 每次重试必须有原因、预算和终止条件。
- 模型不确定、上下文不足、工具风险过高时，优先 interrupt 询问用户，而不是继续猜。

## 4. 生产主线形态

主线是一条领域无关的 agent run，而不是固定业务 workflow。

```txt
User request
  -> select/load Domain Pack
  -> build Deep Agent config
  -> create_deep_agent(...)
  -> invoke/stream with thread_id
  -> plan / retrieve / use skills / delegate / call tools
  -> interrupt for clarification or approval when needed
  -> resume with Command(resume=...)
  -> verify / revise / stop
  -> return artifact + assumptions + citations + next actions
```

这里的“主线”由 LangChain 开源栈承担：

- Deep Agents 是主 harness。
- LangGraph 是主 runtime。
- LangChain primitives 是模型、工具、检索、middleware 和结构化输出的基础。
- Domain Pack 是业务扩展单元。

Opendesign 不再维护一堆顶层 workflow 分流来模拟 agent 行为。

## 5. Domain Pack 边界

主线必须可以换领域而不报废。木结构只是第一个 Domain Pack，不是主线本身。

Domain Pack 的抽象对象：

```txt
DomainPack
  id
  name
  description
  skills[]
  retrievers[]
  tools[]
  mcp_servers[]
  subagents[]
  permission_policy
  artifact_schemas[]
  eval_cases[]
  prompt_fragments[]
```

示例：

```txt
domains/
  wood_structure/
    skills/
    retrievers/
    tools/
    prompts/
    evals/
    artifacts/

  steel_structure/
    skills/
    retrievers/
    tools/
    prompts/
    evals/
    artifacts/

  architectural_design/
    skills/
    retrievers/
    tools/
    prompts/
    evals/
    artifacts/
```

主线只认识 `DomainPack`，不认识“木结构主线”。将来换成钢结构、建筑方案、幕墙、室内、施工组织或其他设计任务，只换 Domain Pack，不换 agent mainline。

## 6. 澄清问题不是自研架构

允许 agent 主动向用户澄清问题后再继续，是 LangChain 开源栈的运行时能力：

- LangGraph `interrupt()` 可以在任意节点动态暂停；
- checkpointer 保存当前 graph state；
- `thread_id` 指向同一个可恢复线程；
- `Command(resume=...)` 把用户答案传回暂停点；
- Deep Agents HITL/approval 可以在工具调用或关键决策前暂停。

在 Opendesign 中，澄清问题应作为一种 interrupt payload：

```txt
{
  "type": "clarification",
  "question": "...",
  "why_needed": "...",
  "options": [...],
  "free_text_allowed": true,
  "resume_contract": "answer updates runtime context and continues same thread"
}
```

UI/Agent Server 的职责是展示这个 payload、收集用户输入、用同一个 `thread_id` resume。不要为澄清问题另写独立 workflow。

## 7. 与现有代码的关系

### 7.1 保留的通用基础设施

现有这些模块可以保留，但只能服务于 LangChain 开源栈主线：

- Capability Registry：工具/能力元数据，不是主线 workflow 选择器。
- Tool Runtime State：工具可用性和连接状态，不是 agent state 的替代品。
- Harness Policy：权限配置，不是自研 harness。
- Deep Agent factory：应升级为 `create_deep_agent` 主线装配入口，而不是 fallback route。

`Workflow Profile` 这套旧抽象不应作为兼容层继续存在。若未来需要描述领域能力，应新建 `DomainPack` manifest/schema，不能复用旧 workflow profile 语义。

### 7.2 必须直接删除的旧分流

这些内容不做降级、不做 legacy、不作为 tool/domain pack 暂存，直接从主线清掉：

- `workflows/software_read.py`
- `workflows/software_write.py`
- `workflows/software_execute.py`
- `workflows/software_export.py`
- `workflows/software_common.py`
- `workflows/defaults.yaml` 中的 `software_*` 和 `workspace_file` 条目
- policy、schema、eval、test 中的 `software_*` task class
- policy、schema、eval、test 中的 `workspace_file` profile/task class
- RFEM MVP workflow、RFEM 专用 intent/classifier/capability detection、RFEM skill、RFEM MCP package、desktop RFEM runtime、RFEM examples/specs/plans/tests
- `__pycache__` 和 `.pyc` 残留

处理原则：

- 不允许把这些旧分流标记为 deprecated 后继续留在主线。
- 不允许把 `workspace_file` 改名后继续当默认能力。
- 不允许把 RFEM 作为内置工具、内置 MCP、内置 skill 或内置 domain pack 保留。
- 不允许用“兼容旧测试”为理由保留旧入口；测试必须改成验证旧入口已不存在。
- 将来如果需要类似能力，必须按 `DomainPack + LangChain tools/MCP adapter + permission policy` 重新设计，并由用户显式安装或加载，不从旧分流迁移。

## 8. 目标目录意图

这不是一次性强制重排目录，而是目标边界：

```txt
apps/agent-server/app/agent/
  mainline/
    agent.py              # create_deep_agent assembly
    runtime.py            # LangGraph config, thread_id, checkpointer, store
    domain_pack.py        # DomainPack loading and validation
    tools.py              # LangChain tools and MCP adapter tools
    permissions.py        # interrupt_on, allowlist, side-effect policy
    subagents.py          # subagent profiles from domain packs
    schemas.py            # artifact and structured output schemas

  domains/
    wood_structure/
      skills/
      retrievers/
      tools/
      prompts/
      evals/
      artifacts/
```

更重要的是运行边界，而不是目录名字：

- `mainline/` 装配 LangChain 开源栈；
- `domains/` 提供可替换业务能力；
- `workflows/` 不再承载生产主线；旧 `software_*`、`workspace_file`、RFEM 分流应从该目录删除。

## 9. 第一阶段 MVP

第一阶段只做“通用生产主线 + 一个木结构 Domain Pack”，不把木结构写死进主线。

必须完成：

1. 一个 `DomainPack` loader，可以加载 `wood_structure` pack。
2. 一个 `create_deep_agent` 主入口，传入模型、tools、skills、backend、checkpointer、system prompt。
3. 一个 LangGraph/Deep Agents 可恢复运行配置，支持 `thread_id`。
4. 一个澄清问题 interrupt 路径。
5. 一个 side-effect approval interrupt 路径。
6. 一个 retrieval/skill 路径，能按任务加载领域知识。
7. 一个 artifact schema，输出设计假设、依据、方案、风险、待确认项和下一步。
8. 一个简单 eval case，验证主线会澄清、检索、计划、输出，而不是直接臆造。

MVP 示例任务可以是：

```txt
帮我做一个小跨度木结构空间结构的初步概念方案。
```

合格行为：

- 先识别缺失条件，例如跨度、荷载、场地、规范、材料等级、输出深度；
- 必要时 interrupt 询问用户；
- 使用 `wood_structure` 的 skills/retrievers；
- 如需外部软件或文件写入，只能通过当前 Domain Pack 显式暴露的 LangChain/MCP tool，并先走审批；
- 输出 2-3 个概念方案、假设、引用、风险和下一步；
- 不把木结构逻辑泄漏回主线。

## 10. 明确不做

第一阶段不做：

- 自研 agent loop；
- 自研 subagent framework；
- 自研 memory/filesystem/checkpoint；
- 自研 HITL resume 协议；
- 按业务域硬编码主线；
- 保留或扩展 `software_*`；
- 保留或改名 `workspace_file`；
- 保留 RFEM 内置实现、RFEM MCP 包、RFEM skill、RFEM desktop runtime；
- 把木结构做成唯一主入口；
- 在主线里内置所有工具和 MCP server。

如果 LangChain 开源栈已有能力，优先使用官方构建块。只有 Domain Pack adapter、工具参数 schema、权限清单、领域 skill、检索索引、artifact schema 和 eval case 属于本项目需要写的薄层代码。

## 11. 验收标准

主线成立需要满足：

1. 同一条 mainline 能加载不同 Domain Pack。
2. 木结构 pack 被卸载后，mainline 仍然成立。
3. Agent 主入口是 `create_deep_agent` 或等价 Deep Agents 组合，不是自研 workflow dispatcher。
4. 长任务状态由 LangGraph checkpoint/thread 管理。
5. 主动澄清和审批使用 interrupt/resume。
6. 工具通过 LangChain tools 或 MCP adapter tools 接入。
7. skills/retrievers/memory/filesystem 用于上下文管理，而不是大 prompt 堆料。
8. subagents 用于上下文隔离和专业分工，不是业务分流文件。
9. loop 有预算、终止条件和可观察事件。
10. 输出 artifact 有结构化 schema 和引用/假设/风险。
11. `software_*`、`workspace_file`、RFEM 相关入口和实现已从主线删除，且 schema/eval/test 不再把它们列为合法默认路径。

## 12. 参考来源

- LangChain overview: https://docs.langchain.com/oss/python/langchain/overview
- LangChain agents: https://docs.langchain.com/oss/python/langchain/agents
- LangGraph overview: https://docs.langchain.com/oss/python/langgraph/overview
- LangGraph persistence: https://docs.langchain.com/oss/python/langgraph/persistence
- LangGraph interrupts: https://docs.langchain.com/oss/python/langgraph/interrupts
- Deep Agents overview: https://docs.langchain.com/oss/python/deepagents/overview
- Deep Agents context engineering: https://docs.langchain.com/oss/python/deepagents/context-engineering
- Deep Agents skills: https://docs.langchain.com/oss/python/deepagents/skills
- Deep Agents tools / MCP tools: https://docs.langchain.com/oss/python/deepagents/tools
- LangChain MCP: https://docs.langchain.com/oss/python/langchain/mcp
- LangChain retrieval: https://docs.langchain.com/oss/python/langchain/retrieval
- 本地参考 PDF：`D:\我爱小鱼干\桌面\智能设计-木结构\Prompt · Context · Harness · Loop 四大AI工程支柱（模智空间）.pdf`
