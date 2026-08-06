---
title: "OpenDesign 产品定位"
owner: "product-team"
status: "active"
ssot_level: "primary"
last_updated: "2026-07-16"
---

# OpenDesign 产品定位

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-07-16
Scope: Product direction, v1 boundaries, terminology, and development decision criteria

## 1. 文档目的与权威性

本文档是 OpenDesign 的正式产品定位事实源，用于回答：

- OpenDesign 是什么、为谁服务、解决什么问题；
- v1 的核心产品对象和用户体验是什么；
- 哪些能力属于产品主线，哪些不是；
- 新功能应该落入哪个官方技术生态；
- 当团队不知道下一步开发什么时，应该依据什么做判断。

本文档定义产品方向和目标边界，不代表其中列出的目标能力已经全部实现。当前代码、运行路径和完成状态仍以 `docs/architecture/windows-desktop-agent-core-loop.md`、`docs/current-architecture.md` 和实际代码为准。

当文档之间出现冲突时：

1. “应该开发什么、为什么开发”以本文档为准；
2. “当前已经实现什么、实际上如何运行”以当前架构事实源和代码为准；
3. 历史 Spec、Plan 和 Changelog 只能作为背景，不能覆盖本文档中的正式产品定位；
4. 如果当前实现偏离本文档，应明确记录差距并决定修正产品定位或修正实现，不能静默改变产品方向。

## 2. 一句话定位

> **OpenDesign 是面向建筑、结构和工程设计工作的跨软件 AI Cowork。用户描述完整工程目标，OpenDesign 在一个任务中使用经过审核的工程软件连接器，协调 RFEM、Rhino、Revit 等软件，执行、验证并交付跨软件结果。**

Claude Desktop/Cowork 是产品体验参考；Tauri、assistant-ui、LangGraph Agent Server、LangChain 开源栈、MCP 和 FastMCP 等官方生态是实现基础。

OpenDesign 不复制 Claude 的私有实现，也不为追求相似体验而自研一套与官方生态平行的 Agent、连接器或桌面运行框架。

## 3. 目标用户与核心问题

OpenDesign 面向需要在多个工程设计软件之间完成真实工作的专业人员，包括但不限于：

- 建筑师；
- 结构工程师；
- BIM 工程师；
- 参数化设计人员；
- 工程设计团队及其技术管理人员。

这些用户的真实工作通常跨越多个软件。例如：

1. 在 Rhino 中建立或整理几何；
2. 在 RFEM 中建立分析模型并计算；
3. 根据分析结果调整构件；
4. 将确定的设计信息同步到 Revit；
5. 检查结果并形成工程交付物。

传统软件助手通常只理解一个软件、一个命令或一次对话。OpenDesign 要解决的核心问题是：

> 用户只描述完整工程目标，AI 在同一个持续任务中协调多个工程软件完成工作，而不是要求用户自己编排每一步工具调用。

## 4. 核心产品体验

用户创建一个任务，并用自然语言描述目标，例如：

> 读取 Rhino 中的大厅几何，在 RFEM 中建立木结构分析模型并完成计算，再把确认后的构件尺寸同步到 Revit。

OpenDesign 应当能够：

1. 理解工程目标和约束；
2. 制定并持续更新任务计划；
3. 判断需要使用哪些已启用的工程软件连接器；
4. 通过连接器查询软件的真实状态；
5. 在同一个任务中跨软件执行操作；
6. 在危险、修改性或不可逆操作前请求用户确认；
7. 验证工具结果和软件中的实际结果；
8. 清楚说明成功、失败和部分成功；
9. 保留任务状态，允许用户稍后继续追加工作。

用户不需要：

- 创建本地工作区；
- 选择项目文件夹；
- 预先绑定某个软件、窗口或工程模型；
- 配置固定工作流；
- 了解 MCP、Provider、Tool Schema 或 LangGraph；
- 逐步指挥每一次工具调用。

## 5. 核心产品对象：任务

v1 面向用户的核心对象只有一个：**任务（Engineering Task）**。

任务是一项持续的工程工作容器，可以包含：

- 多轮用户与 Agent 对话；
- 多次 Agent 执行；
- 多个工程软件连接器的工具调用；
- 任务计划和中间结果；
- 用户审批；
- 错误、恢复和最终说明。

技术上，一个任务一对一映射到一个 LangGraph Thread：

```text
一个 Engineering Task
└── 一个 LangGraph Thread
    ├── 多轮消息
    ├── 多次 LangGraph Run
    ├── Deep Agents Todos
    ├── 多个 MCP Tool Calls
    ├── Checkpoints
    └── Interrupt / Resume
```

术语必须严格区分：

| 用户产品概念 | 官方技术概念 | 含义 |
|---|---|---|
| 任务 | LangGraph Thread | 持续保存一项工程工作的状态容器 |
| 一次执行 | LangGraph Run | 用户发送消息或恢复任务后的一次 Agent 执行 |
| 执行快照 | Checkpoint | LangGraph 保存的任务状态 |
| 等待确认 | Interrupt | Run 暂停并等待用户决定 |
| 继续执行 | Resume | 使用同一 Thread 和 Checkpoint 恢复 Run |

产品界面统一使用“任务”，不向普通用户使用“Task Thread”。

一次 Run 结束不代表任务永久完成。任务始终可以继续追加工作，直到用户归档或删除。v1 不建立永久性的“任务已完成”终态。

任务状态从官方状态推导：

- 运行中；
- 等待确认；
- 可继续；
- 上一次执行出错；
- 已归档。

不得为这些状态另外创建 OpenDesign Task Runtime 或私有任务状态机。

## 6. 跨软件，而不是单软件 Copilot

从 v1 开始，OpenDesign 的产品验收就要求一个任务能够跨多个软件。不能先把产品定位成单软件助手，再把“跨软件”仅作为遥远路线图。

跨软件执行的基本关系是：

```text
工程软件 A
    ↕ MCP Provider A
Deep Agent / LangGraph Thread
    ↕ MCP Provider B
工程软件 B
    ↕ MCP Provider C
工程软件 C
```

基本原则：

- 同一个主 Agent 可以使用多个 MCP Servers 的工具；
- Provider 之间不建立私有直接通信；
- 不开发跨软件 Workflow Router 或消息总线；
- 不强迫所有软件使用同一个内部模型、文档或对象 ID；
- 前一个软件的真实结构化结果可以影响后一个软件的工具调用；
- 具体软件对象如何识别，由相应 Provider 根据软件真实 API 处理；
- 目标存在歧义时，Provider 返回明确结果，由 Agent 询问用户，不能猜测。

## 7. 工程软件连接器、Provider 与 Skill

v1 统一使用以下术语：

### 工程软件连接器（Engineering Connector）

这是面向用户的产品概念，表示 OpenDesign 可以连接并使用某个工程软件。

用户可以浏览、安装、启用、停止和查看连接器状态。

### MCP Provider / MCP Server

这是连接器背后的技术实现。每个工程软件应拥有独立的 FastMCP Provider，例如：

```text
apps/backend/mcp-providers/
├── dlubal-rfem/
├── mcneel-rhino/
└── autodesk-revit/
```

Provider 负责适配软件真实 API，提供 Tools、Resources、Prompts、结构化结果、Schema、Annotations 和真实错误。

### Engineering Skill

Skill 教 Agent 怎样完成一类工程工作，例如木结构分析、Rhino 到 RFEM 的几何准备或 RFEM 到 Revit 的协同流程。

Skill 使用 Deep Agents 官方 `SKILL.md` 和 progressive disclosure 机制。Skill 不直接代替 Provider，不复制 MCP Tool Schema，也不是固定工作流引擎。

### Plugin

v1 不使用 `Plugin` 作为产品或架构术语，不开发 OpenDesign Plugin Runtime。

如果未来需要把多个连接器、Skills 和配置组合成一个可分发的行业解决方案，应另行设计，并优先使用当时官方生态已经提供的组合与分发能力。

## 8. v1 连接器边界

v1 只支持 OpenDesign 官方开发或审核通过的工程软件连接器。

这意味着：

- 用户只能从审核目录安装或启用 Provider；
- Provider 必须使用 MCP/FastMCP 官方能力；
- Provider 的工具、权限、风险说明和数据边界必须经过审核；
- Tauri 只启动被允许的本地进程和参数；
- Agent Server 只消费官方 MCP 配置和协议状态。

任意用户自管理 MCP Server、自定义远程 Endpoint、第三方认证与开放市场留到后续版本单独设计。

审核目录是产品治理和分发机制，不得演变为私有工具协议、重复 MCP Manifest 或 Plugin Runtime。

## 9. 多官方生态组合原则

OpenDesign 由多个官方生态组合而成。涉及哪个技术领域，就优先采用该生态的官方架构、组件、协议、API 和扩展点。

| 技术领域 | 官方技术生态 |
|---|---|
| Windows 桌面应用 | Tauri 官方 Command、Event、Plugin、Capability、Sidecar 和进程能力 |
| Agent 交互界面 | assistant-ui Runtime、Provider、Primitives、Thread List、Tool UI 和官方适配 |
| Agent Server | LangGraph Agent Server 的 graph export、Threads、Runs、Streaming、Checkpoint 和 Interrupt/Resume |
| Agent 与工作流 | LangChain、LangGraph、Deep Agents 的 Agent、Graph、Middleware、Tools、Skills、RAG 和 Persistence |
| 多 MCP Server 接入 | `langchain-mcp-adapters` 和官方 MCP 配置 |
| 工程软件服务 | MCP 规范和 FastMCP 的 Server、Tools、Resources、Prompts、Schema、Annotations、Transport 与 Lifespan |
| 模型接入 | LangChain 官方模型集成 |
| 追踪与评测 | LangSmith 官方 tracing、dataset 和 evaluator；是否启用由部署要求决定 |

该表不是封闭的组件白名单。以后各生态新增适合需求的官方能力时，可以采用。

执行原则：

1. 先查对应官方文档、参考实现和当前版本；
2. 使用官方推荐的职责边界和组合方式；
3. OpenDesign 只编写业务能力和必要薄适配；
4. 官方能力不足时，先记录缺口并形成明确架构决策；
5. 未经批准，不直接创建私有 Runtime、协议、状态机或通用框架。

判断一段代码是否合理时，应询问：

> 它是在官方扩展点上实现 OpenDesign 工程业务，还是在重复实现官方框架已经提供的运行时、状态或协议语义？

前者属于产品开发，后者原则上禁止。

## 10. 稳定职责边界

### Desktop Host

Tauri + assistant-ui 桌面宿主负责：

- 用户意图输入；
- 任务、消息、计划、工具调用和运行状态展示；
- 模型和连接器状态展示；
- HITL 决定提交；
- 本地 Provider 生命周期控制。

Desktop Host 不执行模型工具，不维护 Agent 状态机，不复制 LangGraph 消息和 Checkpoint。

### Tauri 本地控制面

负责：

- Provider 安装、启动、停止和健康检查；
- 端口、进程、日志和本地环境管理；
- Tauri Capability 和本地权限；
- 官方 MCP 配置写入。

它不负责推理、规划、工具选择、跨软件编排或 MCP Tool Schema。

### LangGraph Agent Server

是唯一 Agent 应用边界，负责：

- 导出官方 graph/agent；
- LangGraph Threads、Runs 和 Streaming；
- Checkpoint、durable execution 和 interrupt/resume；
- LangChain、LangGraph、Deep Agents 及官方 Middleware 的组合；
- 模型、工具、MCP Adapter 和运行时上下文。

它不管理本地 Provider 进程，也不建立额外 Task Runtime。

### FastMCP Provider

负责：

- 软件真实 API 适配；
- Tool/Resource/Prompt 定义；
- 输入与输出 Schema；
- 风险 Annotations；
- 结构化结果和真实错误；
- 软件对象歧义与生命周期处理。

Provider 不负责跨软件总体规划。

## 11. 分层上下文工程

OpenDesign 使用 LangChain 和 Deep Agents 官方上下文机制，不建立统一 `ui_context`、Context Bus 或 Context Manager。

### 静态系统提示词

只包含始终成立的角色、行为、安全和产品边界。不得填入当前软件状态、活动文档、用户选择或详细领域工作流。

### Runtime Context

当前 v1 Runtime Context 只有四个字段：`model`、`reasoning_effort`、`web_search_enabled` 和可选 IANA `user_time_zone`。它是每次 Run 的严格、最小配置，不是 Locale、位置、用户身份、工程项目、工作区、活动文档、连接器状态或功能开关的容器。

Desktop 在新消息开始时把 model、reasoning effort、显式 Web Search 开关和操作系统提供的 IANA 时区写入 `runConfig.custom`；同一 Run 及其 HITL Resume 使用冻结的已验证配置。Runtime Context 不会自动进入模型提示词：只有官方 Middleware 明确消费时才产生作用。当前用户本地时间由专用 LangChain Model Middleware 在**每次主 Agent Model Call**时重新计算；它不写入 Message、State、Checkpoint、Memory、Store 或 trace metadata。缺失时区保持未知，绝不由 IP、GPS、国家、城市、语言或 UI Locale 猜测。

### LangGraph State

保存任务中变化的消息、Todos、工具结果、结构化中间状态和 pending interrupts，并由官方 Checkpointer 持久化。

### 实时软件状态

RFEM、Rhino、Revit 等真实状态必须按需通过相应 MCP Provider 查询。Desktop UI 不猜测，不生成 `active_document`、`selection_summary` 或“未保存修改”等假上下文。

### Skills

详细领域方法使用 Engineering Skills 按需加载，不无限扩充系统提示词。

### Tool Context

工具名称、描述、输入输出 Schema 和 Annotations 来自 MCP/FastMCP，不在系统提示词中复制第二份工具说明。

### 大上下文

优先使用 Deep Agents 官方 Backend、Tool Result offloading、summarization 和必要的上下文隔离。StateBackend 中的虚拟文件是 Agent 内部上下文，不是用户工作区；Agent 可在普通 StateBackend 路径写入内部工作记录，但 `/skills/**` 和 `/memories/**` 仍由官方 `FilesystemPermission` 拒绝写入。

### Memory 与 RAG

v1 保留现有只读 Memory 入口，但：

- 不允许 Agent 写长期记忆；
- 不引入 StoreBackend；
- 不自动跨任务共享任务内容；
- 不把软件状态伪装成 Memory。

Knowledge/RAG 需要另行设计，并使用 LangChain 官方 RAG、Retriever 和 Vector Store 集成。

任何新增上下文字段必须明确：

1. 谁产生；
2. 权威来源；
3. 官方消费者；
4. 生命周期；
5. 模型是否需要看见；
6. 如何验证时效性；
7. 缺失或失效时如何处理。

回答不清楚就不加入 Context Schema。

## 12. 安全、失败与恢复原则

### 授权分层

连接器启用只表示任务可以使用该连接器，不等于批准所有修改。具体危险操作仍通过 LangGraph HITL 单独确认。

### 默认审批

- 明确只读工具可以自动执行；
- 未声明风险属性的工具按修改性工具处理；
- 创建、修改、删除、覆盖、发布或外部发送操作默认确认；
- 无法判断影响范围时，Agent 请求确认或停止。

审批必须使用官方 interrupt/resume 语义，不能用伪造聊天消息表示用户批准。

### 错误归属

每一层只报告自己真正知道的错误：

- Provider 生命周期由 Tauri 报告；
- MCP 连接和工具验证由 MCP/FastMCP 报告；
- 软件 API 错误由 Provider 报告；
- Run 状态和恢复由 LangGraph 报告；
- UI 连接状态由 assistant-ui 处理。

不得把所有异常压缩成无法定位的通用 `OpenDesignError`。

### 重试

只读、幂等或明确临时性失败的操作可以按官方机制重试。修改性、非幂等或结果未知的超时操作不得盲目重试。

结果未知时，应先通过只读工具查询软件真实状态。

### 部分成功

跨软件任务没有默认的全局事务。某个软件已经修改而后续软件失败时，OpenDesign 必须明确说明：

- 哪些步骤成功；
- 哪些软件数据已经改变；
- 哪一步失败；
- 是否可以安全继续或重试。

没有软件 API 的真实支持时，不承诺跨软件自动回滚。

### 取消与恢复

取消 Run 只停止后续执行，不撤销已经生效的外部修改。

恢复任务时使用同一个 LangGraph Thread 和 Checkpoint，并在继续修改前重新查询必要的软件真实状态。

OpenDesign 承诺恢复 Agent 状态，不承诺自动撤销所有外部副作用。

## 13. v1 范围

### v1 必须具备

- 任务和任务历史；
- 一个任务跨多个工程软件；
- 官方或审核工程软件连接器；
- Deep Agent 的开放式任务规划；
- MCP 结构化工具调用；
- 修改性操作 HITL；
- Checkpoint 和任务恢复；
- 真实错误、部分成功和结果说明；
- Engineering Skills 的渐进披露；
- 分层上下文工程。

### v1 明确不引入

- Engineering Project；
- Workspace；
- 本地项目文件夹作为产品主对象；
- 通用活动文档或软件模型绑定；
- 自研 Task Runtime 或 Workflow Engine；
- 任意用户 MCP；
- OpenDesign Plugin Runtime；
- StoreBackend 长期记忆；
- 通用 Computer Use；
- 跨软件自动回滚；
- 未完成的 Knowledge/RAG。

本地文件夹未来可以作为某个连接器授权的资源，用于读取或导出文件，但不能成为 OpenDesign 的任务身份或强制工作区。

## 14. v1 验收标准

v1 必须通过至少一个真实跨软件工程任务。不能以多个互不相关的单软件 Demo 代替。

验收任务必须满足：

- 同一个 Engineering Task；
- 同一个 LangGraph `thread_id`；
- 同一个主 Agent 任务；
- 至少两个独立 FastMCP Providers；
- 前一个软件的真实结构化结果影响后一个软件的操作；
- 至少一次修改性操作审批；
- 可以从 checkpoint 暂停并恢复；
- 能说明每个软件中实际产生的结果；
- 不是脚本预先写死的固定工作流。

产品成功不以连接器数量或工具数量衡量，而以用户能否可靠完成跨软件工程目标衡量。

## 15. 能力状态表达

所有文档、界面和对外说明必须区分：

- **已完成**：代码存在并经过实际验证；
- **正在开发**：已经进入实现，但尚未满足验收；
- **预留能力**：产品方向认可，尚未开始或需要单独设计；
- **非目标**：当前版本明确不开发。

以下能力在实际完成前不能描述为已完成：

- 尚不存在的 Rhino/Revit Provider；
- 尚未运行的真实跨软件 E2E；
- 完整的 RFEM HITL Resume 后模型/对象前置条件验证；
- StoreBackend 长期记忆；
- 用户自管理任意 MCP；
- Engineering Project 或 Workspace；
- 通用 Computer Use；
- 完整 Knowledge/RAG；
- 跨软件自动回滚。

已完成的合成测试不改变上述状态：它使用两个本地 FastMCP test provider，验证官方 MCP adapter 前缀、显式 target/revision 前置条件、HITL approve/reject、未知与部分状态以及进程清理；它不是第二个真实工程软件 Provider，也不是跨软件工程 E2E。LangSmith dataset、evaluator 与实验只会在实际 trace shape 已确认后启用；当前缺少受控 `LANGSMITH_API_KEY`，尚未形成该项真实证据。

## 16. 新功能决策门

任何新功能、重构或架构提议在进入实现前必须回答：

1. 它是否帮助用户完成跨软件工程目标？
2. 它属于任务、连接器、Skill、工程结果，还是纯基础设施？
3. 用户产品概念是什么？是否与技术术语混淆？
4. 它应该属于 Desktop Host、Tauri 控制面、Agent Server、MCP Provider，还是文档/测试？
5. 对应技术领域是否已经有官方能力或推荐集成？
6. 是否正在重复实现官方 Runtime、协议、状态机、Schema 或持久化？
7. 它需要什么上下文？每个字段的权威来源和消费者是什么？
8. 它如何处理危险操作、错误、部分成功和恢复？
9. 如何通过真实跨软件场景验证？
10. 它属于 v1 必需、后续预留，还是不符合产品定位？

如果第 1、3、4、5 或 9 项无法清楚回答，不应直接进入实现。

## 17. 后续能力的设计原则

以下能力需要单独完成产品与架构设计，不能顺便混入其他功能：

- Engineering Project；
- 用户自管理 MCP；
- StoreBackend 长期记忆；
- 工程 Knowledge/RAG；
- 通用 Computer Use；
- 连接器与 Skill 组合分发；
- 云端任务执行或多设备同步；
- 跨软件事务补偿；
- 企业级 Provider 市场、签名和治理。

每项能力都必须重新经过：

```text
产品概念
  → 用户价值
  → 对应官方生态
  → 数据与上下文边界
  → 安全和失败语义
  → 真实验收标准
```

## 18. 官方参考

- [Tauri 官方文档](https://v2.tauri.app/)
- [assistant-ui 官方文档](https://www.assistant-ui.com/docs)
- [LangChain 官方文档](https://docs.langchain.com/oss/python/langchain/overview)
- [LangGraph 官方文档](https://docs.langchain.com/oss/python/langgraph/overview)
- [Deep Agents 官方文档](https://docs.langchain.com/oss/python/deepagents/overview)
- [LangChain Context Engineering](https://docs.langchain.com/oss/python/langchain/context-engineering)
- [Deep Agents Context Engineering](https://docs.langchain.com/oss/python/deepagents/context-engineering)
- [LangChain MCP](https://docs.langchain.com/oss/python/langchain/mcp)
- [Model Context Protocol](https://modelcontextprotocol.io/)
- [FastMCP 官方文档](https://gofastmcp.com/)
