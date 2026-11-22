# 子智能体研究质量、执行时延与运行状态

状态：初步讨论稿 · 2026-11-17

## 用户结果

主智能体负责直接回答用户的问题，说明适用条件、数值和单位、依据及缺口。子智能体负责独立搜集和核对证据，交付主智能体可以直接采用的发现；用户可以在当前回答中看到各项委派的进度，打开右侧栏查阅具体查询、原文位置和结果。

首期用知识库查询验证完整闭环，同时让通用子智能体获得同一套运行状态。联网研究和 RFEM 等 MCP 实时查询纳入样本与状态验收，它们各自的查询策略是否调整，由基线结果决定。

## 当前实现与待验证的问题

| 现象 | 代码和已有记录 | 下一步要测 |
| --- | --- | --- |
| 等待时间长 | 主提示对知识库问题统一要求委派。研究子图固定使用 Luna medium，顺序经过研究上下文、子模型与工具、证据校验；有缺口且仍在预算内时可补查一次，标准 `task` 返回后主模型继续。研究期限 180 秒是截止时间。根图的 `max_concurrency=3` 已限制同时执行，独立 task 可并行，同一批次的综合回答仍要等所需结果。历史单书样本的 API 搜索为 14–33 秒，另一次矩阵有 48.5 秒个例。见[主提示](../../../apps/backend/agent-server/app/agent/params/system_prompt/prompt.py)、[研究子图](../../../apps/backend/agent-server/app/agent/params/subagents/knowledge_researcher/definition.py)、[根 Run 配置](../../../apps/backend/agent-server/app/agent/run_config.py)及[既有测试记录](../../development/testing.md)。 | 按问题类型测出根模型首次调度、研究上下文、召回、重排、精读、子模型、父级复核与最后成文各自用时。模型轮次与检索各占多少，当前真实桌面还缺基线。 |
| 查到的内容偏题或答漏 | 当前 `search_knowledge` 经受保护的 research-context `/search` 调用 API Server 的多阶段检索。API 已支持多查询、词法、文本向量、视觉向量、精确召回与重排。子图已有定位符授权校验、原文引文匹配、表格/图像读取与缺口结果。有效定位符和引文仍可能支撑不了主回答中的复述、适用条件或推论。见[知识工具](../../../apps/backend/agent-server/app/agent/params/subagents/knowledge_researcher/tools.py)、[检索路由](../../../apps/backend/api-server/src/modules/knowledge/internal_routes.py)、[检索协调器](../../../apps/backend/api-server/src/modules/knowledge/retrieval/coordinator.py)及[证据交付](../../../apps/backend/agent-server/app/agent/params/subagents/knowledge_researcher/finalize.py)。 | 用相同问题逐级比对原始请求、委派描述、候选页、重排、实际精读、子任务交付、最终回答。区分实体或版本丢失、召回遗漏、排序压低、精读范围不够、父级漏用、来源本身不足。 |
| 运行状态不可见或详情延迟 | Desktop 已用单一 `useStreamRuntime`、`useLangChainSubagents` 与按需 `useMessages(stream, target)`。任务索引发现任何原生 `task` 尚无 SDK 快照时，会把整个列表投影成 loading 或 unavailable。活动中另每秒从 Store 分页读取摘要，打开详情后可轮询 transcript；存在 Store transcript 时，当前展示优先使用它。Agent Server 已写入任务摘要和历史消息。见[任务呈现](../../../apps/desktop/src/components/chat/task-presentation.tsx)、[任务历史 owner](../../../apps/backend/agent-server/app/agent/params/middleware/task_sessions.py)及[既有界面约定](2026-11-17-run-activity-hierarchy-design.md)。 | 在实际 SDK/SSE 与 Windows Tauri 上区分首次发现晚、索引整组隐藏、状态终结晚、旧回放或存档遮住实时消息、切回后恢复失败。源码能指出缺口，现场是否由同一分支触发仍待复现。 |

知识子智能体只有知识库的三种读取工具。联网走主智能体或具备联网权限的通用子智能体的 `web_search` 与 `web_fetch`。工程软件现态走对应 MCP 工具，知识库内容只能提供文档依据。对三种来源分别判断准确率，保留当前 Thread、Run 和工具审批边界。见[子智能体装配](../../../apps/backend/agent-server/app/agent/params/subagents/factory.py)、[知识提示](../../../apps/backend/agent-server/app/agent/params/subagents/knowledge_researcher/prompts.py)和[联网工具](../../../apps/backend/agent-server/app/agent/params/tools/web.py)。

## Qdrant 检索评估依据

Qdrant 保存检索索引。API Server 在授权知识库和已发布修订范围内发起查询，再将候选映射到可精读的原文证据。当前 Qdrant 适配器分支调用 Query API，API Server 将独立的候选列表按原文块归并、做 RRF 和子问题覆盖选择，外部重排结果再加入融合。这与 Qdrant 原生 `prefetch` 在同一 Query API 请求中按 point 融合的粒度不同。见[适配器](../../../apps/backend/api-server/src/modules/knowledge/integrations/qdrant.py)、[现有融合](../../../apps/backend/api-server/src/modules/knowledge/retrieval/ranking.py)和 [Qdrant 多阶段查询](https://qdrant.tech/documentation/hybrid-queries/)。

- 固定语料版本、权限过滤、查询及候选深度。先复用现有标注集并加入实际失败问题，标到规范版本、条款、页或证据块。对照现有全链路、BM25 单路、文本向量单路，以及无重排的 BM25 与文本向量 RRF。标识符、已知位置、表图和跨文档问题分别观察。
- 用 Recall@K 判断证据有没有进入候选，用 nDCG@K 判断相关证据能否排到前面。候选召回不足时先检查入库覆盖、索引、过滤条件和查询是否保留关键信息。定位到融合或排序问题后，再用同一批标注比较 RRF、DBSF 或重排，每次改一项，并在未参与调参的查询上复验。结果同时报告 API P50/P95，并分别记录向量化、Qdrant 查询、候选映射和外部重排耗时。参见 [Qdrant 检索相关性评估](https://qdrant.tech/documentation/search-evaluation/retrieval-relevance/)和[混合检索调优](https://qdrant.tech/documentation/search-tuning/how-to-tune-hybrid-search/)。
- 将原生融合和批量查询作为对照候选。比较时单独核对 point 到原文块的归并、授权修订范围、表图定位和多子问题覆盖。根据实测选择召回路径与重排策略，再确定子智能体在哪一步需要模型自主探索。

## 方案选择

| 方案 | 做法 | 适合的条件与代价 |
| --- | --- | --- |
| A · 保留统一委派 | 所有知识库查询仍经现有研究子图。优化一次检索参数、实际读证据范围、补查触发条件，以及前端发现和恢复。 | 改动集中、适合快速验证 UI 和修复明显遗漏。每个知识问题仍有父子模型交接，对精确短问题的时延收益受限。 |
| B · 按查询复杂度使用工具或委派（建议） | 有明确文档、版本、章节或页码的查询走同一授权知识 API 的精读能力；需要跨文档综合、表图解释、冲突核查时保留研究子智能体。两条路径交付同样的可核验证据，状态复用同一消息流。 | 能减少简单查询的模型轮次，同时保留复杂研究。需要把直接读的授权、证据发布约束和升级规则设计完整，并实测区分节省的模型时间与 API 时间。 |
| C · 长任务后台执行 | 使用 Deep Agents 官方异步子智能体，让长任务有独立生命周期，主智能体可以继续接收其他请求。 | 适合明确需要后台运行、单独取消或中途追加指令的场景。依赖该结果的回答仍有等待时间。独立 Thread 的授权、Run 上下文、审批和回调归属须在本地部署重新验证。 |

Deep Agents 的公开文档分别描述了同步 `task`、按需子任务事件流和异步独立 Thread。锁定安装中已发现异步中间件实现，仓库当前装配使用同步子智能体。官方本地 Python 投影、Agent Server 的远端 SSE、Desktop 组件读取是三个待联调的层。参见[同步子智能体](https://docs.langchain.com/oss/python/deepagents/subagents)、[子智能体事件流](https://docs.langchain.com/oss/python/deepagents/event-streaming)、[异步子智能体](https://docs.langchain.com/oss/python/deepagents/async-subagents)和 [assistant-ui 的官方读取接口](https://www.assistant-ui.com/docs/runtimes/langchain#subagent-and-subgraph-discovery)。

## 建议方案的初步规格

### 主智能体怎样选择执行路径

- 单点精读：定位符足够时，一次按目标读取精确段落、公式、表格行或图像区域。标题或版本需要确认时先做有界目录查找。保留原用户术语、标准号、单位、已知文档版本和作用域。通过官方 tool/schema 实现，主图继续使用 `create_deep_agent`。直接读取与研究任务共用支持对应主体的研究授权和精读契约；直接读取的身份由服务端生成与校验，沿用原生直接工具调用身份，作用域、版本检查和发布前复核需有等价证明。若当前 HTTP contract 或 guard 无法等价支持，先采用 A 中的最少模型轮次精读路径并验证时延。
- 深入研究：一项子任务接收原问题、目标子问题、已知实体和版本、需要回答的条件、允许的资料范围与交付要求。先强制保留显式过滤条件，再从原查询派生少量可解释的检索变体；同一证据范围优先复用现有批量子查询能力。跨来源或独立子问题才分派，并发沿用根图上限；对同一主题重复查询须有具体缺口。对明确章节、编号、数值等问题用候选精读确认，低可信或相互矛盾时才补查。用 [Deep Agents 检索模式](https://docs.langchain.com/oss/python/deepagents/retrieval)比较固定步骤和有界迭代。
- 联网和 MCP：需要具体 API 行为时由现有联网工具精读官方正文并留版本或日期。涉及 RFEM 当前模型、工况或结果数值时，由拥有现态的 connector 提供证据。读取结果需携带工具实际提供的模型、对象、工况、单位和结果语义。并行读取须符合 provider/session 能力；工程写入走当前审批及恢复。

### 父子交接与答案

- 优先沿用 `KnowledgeContext`。若基线证明当前自由文本摘要会漏掉条件，扩展同一个 typed source，让每个关键发现带结论、证据定位与短原文、条件/单位、覆盖缺口。来源定位用文档名、版次、页/条款或表图位置；区分物理页和印刷页，只有已验证的导航入口才显示为可点击链接。
- 主智能体按用户问题组织答案。定量或规范结论附依据及适用条件；资料互相冲突时列出各自版本和条件；工程推论给出输入或公式并标明推导。对于已核对的内容先给可用结论，按子问题交代仍缺证据之处。任务完成与证据质量分别显示，例如「已完成 · 证据部分覆盖」。
- 校验范围包含访问授权、证据版本、定位符、逐字引文和关键结论的支持关系。沿用证据撤销时的发布限制。退避、部分结果、超时与取消沿既有 Run/SDK 语义；迟到结果不能改写已经取消的任务或串入其他轮次。

### 主消息和右侧栏

- 当前轮次的运行活动区放一行可键盘展开的委派摘要，显示已发现的任务与状态。任务卡用真实任务描述，点击打开现有只读右侧栏。右侧显示实际发出的查询、安全的工具输出、关键证据、结果或缺口。聊天顶部的子智能体入口继续服务当前分支的历史任务。
- 状态来自原生 `task` 调用、SDK lifecycle、既有审批状态以及有界的安全工具阶段。识别到完整的父级 `task` 调用可显示「准备中」；收到子任务开始后显示「运行中」；等到同一任务的权威 interrupt 才显示「待审批」；再按权威结果显示完成、部分覆盖、失败或取消。状态未收到时标为「待确认」。根 Run 等待审批或另一子任务发现晚时，已确认的同级项依然可查。进度只显示有事实支持的阶段，例如「正在检索」「正在读取原文」，无需百分比。
- 使用当前连接、Thread、所属消息、真实 tool call ID 与 SDK 提供的父子关系关联任务；断线恢复同时核对逻辑 Run 与所选分支。实时 scoped 消息优先服务活跃任务，持久摘要和 transcript 服务恢复与历史。若两个视图重叠，须在实测协议顺序后确定交接规则，避免较旧的快照覆盖较新内容。终态、历史读取失败或详情仍恢复中的提示均保留可用结果。
- Desktop 持有选择、折叠和短期展示状态。LangGraph/Agent Server 拥有执行、身份和恢复，API Server 拥有资料授权、版本与检索。若锁定 SDK 无法提供某项权威阶段，先验证能否用现有 Agent Server typed presentation contract 在原生流发布。校验从权威 schema 生成。Telemetry 和状态 payload 只记录必要的安全字段。

## 验收与推进

1. **用现有用例打底，加入用户失败样本。** 至少覆盖精确条款/数值、表格续页或图像、跨文档比较、证据不足、公开文档、MCP 实时读取，并包含短任务、并发任务、审批、切换会话和刷新。对同一语料版本和同一批问题保存每阶段的安全耗时、模型及工具调用次数、实际候选与最终回答。冷/热路径分别记录，P50/P95 按问题类型报告，披露样本数和限流/缓存条件。
2. **先验证记录归属，再优化耗时。** 同时抓一份 Agent Server 原生流和桌面呈现时序，对齐实际调用身份。固定样本分别对照原路径、已有有界子图、单点精读；如果耗时主要落在 API 召回/重排，优先根据覆盖率/时延曲线调该阶段。只在必要时改变模型配置，固定语料和问题做对照。
3. **质量看整条证据链。** API 看 Recall@K、最终候选中正确来源的位置以及各子问题覆盖；子任务看精读是否命中、证据包是否完整；最终答案核对条款、数值、单位、条件、版本和引用支持关系。缺证据题应明确保留缺口。自动评估辅助筛查，数值、版本及跨图表关键结论由标注样本核验。复用[API 评测](../../../apps/backend/api-server/tests/evaluation/test_knowledge_retrieval_quality.py)、[Agent 评测](../../../apps/backend/agent-server/tests/evals/test_knowledge_retrieval_eval.py)，指标划分参照 [LangSmith RAG 评估](https://docs.langchain.com/langsmith/evaluate-rag-tutorial)。
4. **建议讨论中的初始门槛。** 在原生 Tauri 中，权威状态到达客户端至可见的 P95 暂定 ≤ 500 ms，独立报告从发送到首个真实任务状态的时间。单点精读总耗时 P95 暂定相对现状下降 ≥ 30%，前提是关键结论正确率及覆盖不下降。关键结论零无依据陈述、证据越权和分支串项在固定验收集内为零容忍。复杂研究的时延门槛按基线和证据要求确定；用户审批等待单列。
5. **验收使用三层证据。** 复用 Agent 并发、部分失败、重启恢复，以及 Desktop 任务索引、右侧详情和浏览器 E2E；确定性测试覆盖快进快出、交错事件、只挂载已打开详情、暂停/恢复、断线重连、同一轮重新生成及跨 Thread 防串。用真实 Windows Tauri、本地栈和真实 Provider 单独测状态与耗时。见[并发测试](../../../apps/backend/agent-server/tests/agent/test_subagent_concurrency.py)、[重启测试](../../../apps/backend/agent-server/tests/integration/test_subagent_process_restart.py)及[侧栏 E2E](../../../apps/desktop/tests/e2e/subagent-sidebar.spec.ts)。

## 首轮讨论

先用同一批标注问题对照 Qdrant 检索路径，并复现一条「查询偏题或漏项且运行时看不到状态」的知识库实单。由评测决定检索配置和单点精读、深入研究的边界，同时通过原生流确定首期主消息可显示的阶段。若主要慢在跨来源长任务、且用户需要在它运行时继续发起新任务，再把后台执行纳入首期选择。
