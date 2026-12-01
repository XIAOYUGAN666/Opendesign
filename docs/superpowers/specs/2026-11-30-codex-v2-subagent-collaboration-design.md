# OpenDesign 通用子智能体协作 Spec

2026-11-30 · Codex 最新 `main` 源码复核稿 · 待评审

## 1. 目标与范围

以本次复核时 Codex 最新 `main` 的提交 `39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c` 为行为基准，在 OpenDesign 的 LangGraph、LangChain、Deep Agents 和 MCP 技术栈内实现通用子智能体协作。适用于具备相应权限的主会话与通用子智能体角色。 [Codex 上游基准提交](https://github.com/openai/codex/commit/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c)

首版交付独立且可寻址的子会话、双向消息、同轮流式接收、空闲续派、等待、结果回传和指定子轮中断。主智能体追加指令后，子智能体在符合条件的流式项结束时接收来信，沿原 Thread 的同一逻辑轮重新判断。目标轮正在待审批时，经过授权的续派使旧审批卡失效。新调用由当前审批策略独立求值。

本文以 OpenDesign 后端重构提交 `6ffc4b01` 为现状基准。现有 `SubagentService` 通过 LangGraph SDK 管理独立子 Thread 和 Run，`TaskRepository` 在官方 Store 按父 Thread 保存任务、进度与事件，当前额度为每个父 Thread 4 个开放任务。活动或待审批子轮的补充先进入 `followups`，结果通常由父轮检查任务或等待指定 Run 取得。当前通用子图通过签名角色与冻结工具目录执行，根图和子图已有审批与只读会话入口。本 Spec 的团队地址、项级同轮收件、主动结果投递和授权续派替代审批是待实现的行为。 [任务服务](../../../apps/backend/src/agent/subagents/collaboration/service.py) · [任务仓库](../../../apps/backend/src/agent/subagents/collaboration/tasks.py) · [Agent Server 当前架构](../../../apps/backend/docs/agent.md#子智能体会话的持久展示投影)

Desktop 基线为 `849d6c0a`。`features/chat/MyAssistant.tsx` 使用单一 `useStreamRuntime` 接入官方 LangGraph SDK；首页 `(chat)` 由 `ChatLayout` 组合主区与 `@sidepanel`。当前 `thread.aui.tsx` 的普通发送受根轮运行与活动子任务状态控制；子会话由现有 `TaskPresentationProvider`、`SidePanelProvider` 与 `ScopedTaskMessages` 按选中范围读取和回连。根审批来自官方 interrupt，委派审批从子会话详情按实际 Run 核对；现有委派审批在待审时占用 Composer 区。运行中提交 steer 与服务端确认的审批失效呈现属于本 Spec 的目标。 [当前 Runtime](../../../apps/desktop/src/features/chat/MyAssistant.tsx#L854) · [当前 Composer](../../../apps/desktop/src/components/assistant-ui/elements/thread.aui.tsx#L913) · [当前委派审批](../../../apps/desktop/src/features/chat/components/approval-presentation.tsx#L438)

## 2. 方案选择

| 方案 | 行为与代价 |
| --- | --- |
| 复用 Deep Agents 默认异步子任务更新 | 追加指令以新 Run 执行，通过 `interrupt` 或 `enqueue` 决定何时启动。适用于后台任务更新，无法提供本 Spec 所需的流式项之间同轮接收。 |
| 在 LangChain 模型调用边界接收 | 可在完整模型请求返回后、派发工具之前接收和重判。复用了公开 middleware，但必须等本次请求结束，交互时机有差异。 |
| **首版选定** | 在受支持的模型适配层暴露完整流式项边界，由 Agent Server 承接 Codex V2 的收件、同轮重判及派发排序。LangGraph 继续拥有执行与 checkpoint，LangChain hooks 承接边界与状态。开发计划需要验证 Provider 事件映射及可中止性，并走仓库既有架构规则处理任何扩展点缺口。 |

[Deep Agents 异步子智能体](https://docs.langchain.com/oss/python/deepagents/async-subagents) · [LangChain middleware](https://docs.langchain.com/oss/python/langchain/middleware/custom) · [Codex 流式项接收](https://github.com/openai/codex/blob/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c/codex-rs/core/src/session/turn.rs#L3505-L3601)

## 3. 会话身份、权限和消息

- **角色**提供指令、模型设置和可用工具范围。**智能体实例**由稳定的 Thread ID 和团队内规范路径寻址，例如 `/root/reviewer`。同一角色可以有多个实例。新派遣分配实例，追加指令沿用目标实例的 Thread 和历史。项目或团队之外的路径及 ID 由服务端拒绝。
- **逻辑轮**从一次任务或用户意图开始，到完成、失败或中断结束。一次逻辑轮可以包含多次模型采样。流式接收沿用运行中的物理 Run。现有 HITL 需由 SDK 创建恢复 Run 时，恢复必须沿用原逻辑轮与已确认的 checkpoint，且用户看到的是原轮的延续。空闲续派创建新的逻辑轮。
- 父子关系在首轮派遣前确立。角色菜单用于选角色，规范路径或 Thread ID 用于找已有实例。树内多级派遣沿用相同寻址、回传和容量规则。每一级只能在项目绑定、调用方授权和签名角色工具范围允许时派遣，消息和分叉历史均不授予新权限。
- 创建时支持空白上下文及经筛选的父历史分叉。分叉带入当前轮可合法共享的业务上下文，权限、审批、收件与执行记录仍归其原 Thread。复用子会话时继续读取该子 Thread 自己的历史。
- Agent Server 为消息提供稳定身份和接收方顺序。区分服务端已接收、进入接收方上下文和子轮终态。正文进入模型时带有真实发送方以及消息性质。模型重试、前端重连或 Run 恢复只能重放同一已提交记录，并保持消息顺序和上下文去重。邮件与可见活动均由服务端确认。

[Codex 子会话创建](https://github.com/openai/codex/blob/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c/codex-rs/core/src/agent/control/spawn.rs#L870-L1039) · [Codex 目标寻址](https://github.com/openai/codex/blob/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c/codex-rs/core/src/agent/control/target.rs#L13-L59) · [OpenDesign 子图权限校验](../../../apps/backend/src/agent/graphs/plugin_subagent.py) · [项目会话绑定决策](../../architecture/adr/0009-enforce-project-bound-thread-metadata.md)

### 模型可用的协作动作

下表规定 `collaboration` 的动作语义。参数与响应由权威类型定义生成，模型目录按有效角色与 Provider 的工具能力露出协作动作。 [Codex 默认命名空间与工具选项](https://github.com/openai/codex/blob/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c/codex-rs/core/src/config/mod.rs#L1493-L1516) · [模型能力与工具露出](https://github.com/openai/codex/blob/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c/codex-rs/core/src/tools/spec_plan.rs#L732-L782)

派遣指令、普通消息和续派正文必须含非空白内容，工具拒绝未声明参数。普通消息可以投给同团队内有权访问的根实例，续派和中断仅作用于非根子实例。 [Codex 消息参数和校验](https://github.com/openai/codex/blob/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c/codex-rs/core/src/tools/handlers/multi_agents_v2/message_tool.rs#L16-L38) · [Codex 根实例的续派限制](https://github.com/openai/codex/blob/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c/codex-rs/core/src/agent/control/api.rs#L135-L157)
| 动作 | 语义 |
| --- | --- |
| `spawn_agent` | 创建独立子实例，在其收件箱提交首条任务并启动首轮。向模型返回可寻址的规范路径。状态、Thread ID、有效角色和模型信息通过各自授权的状态与活动读取提供。 |
| `send_message` | 向同团队内可访问的实例投递。目标运行中时，进入可接收的当前轮。目标空闲时，普通消息默认留给下一轮。 |
| `followup_task` | 向已有非根实例提交后续任务。目标空闲时，在原 Thread 启动新一轮。目标运行中时，按接收边界进入当前轮。已越过接收边界时，任务等待下一轮。 |
| `wait_agent` | 订阅调用者自己的未读邮件与有唤醒资格的同轮输入。已存在合格输入时立即返回。只报告邮件、同轮输入或超时，消息由执行循环提交到上下文。 |
| `list_agents` | 按规范路径前缀读取团队当前已加载的树与状态，根在匹配时也可列出。完成状态可以关联经过授权的最终正文。状态读取与消息消费独立。已卸载的子会话可在授权历史中查询，查看状态本身不启动模型或加载实例。 |
| `interrupt_agent` | 请求停止指定非根且非自己的子实例当前轮，返回请求前观察到的状态。确认子轮实际停止以权威终态为准。已知目标已空闲或卸载时，重复请求幂等且不重新加载。其他子轮独立，工具调用结果以执行记录为准。 |

子轮成功或失败时，Agent Server 根据该 Run 的权威终态生成结果或安全错误邮件，发给创建该子实例的直接父会话。没有最终正文的成功仍产生终态事实，普通中断以独立状态呈现。结果邮件与普通消息采用同一接收规则。父轮正在等待时可以由来信唤醒，父会话已经空闲时默认在下一轮接收。团队容量判断与实例寻址独立，空闲实例保留续派地址。 [Codex 投递与启动](https://github.com/openai/codex/blob/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c/codex-rs/core/src/session/handlers.rs#L85-L105) · [Codex 等待](https://github.com/openai/codex/blob/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c/codex-rs/core/src/tools/handlers/multi_agents_v2/wait.rs#L47-L107) · [Codex 终态回传](https://github.com/openai/codex/blob/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c/codex-rs/core/src/agent/control/completion.rs#L28-L126)

### 派遣选择、地址与启动提交

- 首版采用 Codex V2 工具的显式委派基线。用户点名、要求委派，或该会话适用的项目和 Skill 指令要求委派时，模型才进入派遣判断。用户禁止委派时，由当前智能体完成。获准委派后，优先分出边界明确、可独立开展的任务，继续做自己能推进的工作。主智能体需要可影响最终答复的交付时，等待并整合这些交付，失败时继续可行工作并把缺口说清楚。`wait_agent` 由当前任务需要驱动，完成邮件不强制启动新的主轮。 [Codex 派遣工具说明](https://github.com/openai/codex/blob/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c/codex-rs/core/src/tools/handlers/multi_agents_spec.rs#L738-L780)
- 路径使用 `/root` 作为根，实例名为小写 ASCII 字母、数字或下划线组成的非空单段，`root`、`.` 与 `..` 为保留段。相对目标从调用者路径向下解析，绝对路径和 ID 均在同一团队登记与权限下解析。一个团队里同一路径只能对应一个已占用实例，重复派遣返回冲突。同角色可用不同实例名。列举按完整路径段过滤，例如 `review` 不匹配 `reviewer`。 [Codex 路径校验](https://github.com/openai/codex/blob/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c/codex-rs/protocol/src/agent_path.rs#L54-L72) · [名称规则](https://github.com/openai/codex/blob/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c/codex-rs/protocol/src/agent_path.rs#L125-L146) · [路径占用](https://github.com/openai/codex/blob/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c/codex-rs/core/src/agent/registry.rs#L308-L325)
- 派遣先校验角色、模型、项目绑定和额度，再保留路径并记录父子关系，随后创建 Thread 和接受首轮指令。只有这几步均获权威确认，才发布已派遣。创建失败、中止或响应丢失时，按同一次派遣意图对账，预留和孤立记录可以收敛。已经接受的子轮使用原 ID，重试不创建第二个实例、首轮或 Connector 调用。 [Codex 启动顺序](https://github.com/openai/codex/blob/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c/codex-rs/core/src/agent/control/spawn.rs#L898-L934) · [取消和清理](https://github.com/openai/codex/blob/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c/codex-rs/core/src/agent/control/spawn_guard.rs#L71-L120)
- 分叉默认取派遣时父模型可用历史的快照，对应 Codex 的 `fork_turns=all`。`none` 从首条任务开始，仍带有有效角色指令和项目权限。分叉中的消息带有继承来源，继承的用户文字不能充当子会话的新授权。子图工具目录按子角色重新建立。父会话压缩历史或已完成的引用可以在权限允许时共享，父 Thread 的执行中调用、审批、收件位置和运行控制记录由各自 owner 管理。 [Codex 分叉默认值](https://github.com/openai/codex/blob/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c/codex-rs/core/src/tools/handlers/multi_agents_v2/spawn.rs#L201-L237) · [分叉快照与授权来源](https://github.com/openai/codex/blob/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c/codex-rs/core/src/agent/history.rs#L381-L505)
- 模型选取以当前父轮的有效模型和推理档位为基础，已配置的子智能体默认值或授权启动参数可覆盖，签名角色固定的模型与档位最后生效。换模型时按本仓库模型目录校验可用档位。续派和重载读取原子实例的有效设置并重新验证项目、签名角色和权限范围。角色不可用或绑定已换版时，报告对应状态。 [Codex 子模型选择](https://github.com/openai/codex/blob/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c/codex-rs/core/src/agent/child_config.rs#L57-L127) · [OpenDesign 子模型选择](../../../apps/backend/src/agent/subagents/collaboration/model.py)

### 树容量与重新加载

区分团队的执行额度、已加载实例额度和有历史的实例数量。以该版本默认配置为基线，团队额度含根共 4 个，最多 3 个子智能体共享子实例容量，跨父节点计算。根可继续工作。正在执行、接续启动中或拥有未解决审批的子轮须受到运行身份保护。待审批的逻辑子轮继续占用活动子轮额度，避免其他工作越过其预留位置。容量用尽时，新派遣或需启动的续派获得明确反馈，随后可按原意图查询或重试。普通只入队消息独立于新模型轮的容量。 [Codex 默认配置与子实例额度](https://github.com/openai/codex/blob/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c/codex-rs/core/src/config/mod.rs#L1888-L1901) · [默认配置值](https://github.com/openai/codex/blob/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c/codex-rs/core/src/config/mod.rs#L284-L294) · [执行容量](https://github.com/openai/codex/blob/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c/codex-rs/core/src/agent/control/execution.rs#L33-L87)

向仍可收件的活动子轮续派时，复用其现有执行名额，即使全树额度已满也能接受。已越过最终回答边界的启动意图保留在队列，等旧轮退出且新轮通过准入后再消费。尚在等待准入时只报告收件及待启动。 [Codex 活动轮容量判断](https://github.com/openai/codex/blob/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c/codex-rs/core/src/codex_thread.rs#L1920-L1936) · [Codex 待激活邮件准入](https://github.com/openai/codex/blob/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c/codex-rs/core/src/session/turn_input.rs#L928-L979)

空闲且可恢复的子实例可按最近使用顺序释放加载额度。已有未处理消息、实例路径及历史归权威记录持有，下一次续派按同一身份加载。释放与续派并发时，以权威登记及当前加载世代确认目标，避免旧实例和新加载实例同时执行。Codex 在容量回收后可能判定曾中断的实例不可恢复。OpenDesign 的持久子 Thread 应允许在原检查点与授权可验证时续派，并在无法恢复时给出明确失败。 [Codex 回收判定](https://github.com/openai/codex/blob/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c/codex-rs/core/src/agent/control/residency.rs#L203-L287) · [中断后回收测试](https://github.com/openai/codex/blob/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c/codex-rs/core/src/agent/control/residency_tests.rs#L162-L238)

同进程中已卸载但仍可权威寻址的目标可以只收信而不重新加载。冷恢复若需先重载才能确认身份和保存邮件，仍按普通投递处理，不发起模型轮。 [Codex 已卸载与冷恢复收件](https://github.com/openai/codex/blob/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c/codex-rs/core/src/agent/control/api.rs#L135-L198)

### 投递、批次与结果路由

- 单个目标按服务端确认的消息顺序消费。等待先注册监听再核对已有未读消息，覆盖监听与到达的竞争窗口。等待途中不持有派遣或执行锁。当前轮的用户插话及已注册会发出同轮输入通知的运行时输入可以返回同轮输入唤醒。订阅时两类输入均已就绪，同轮输入优先，等待本身不消费任何输入。被动历史条目和界面活动更新不触发等待。默认等待 30 秒，低于 10 秒按 10 秒计，高于 1 小时返回参数错误。合格输入可提前唤醒。 [Codex 等待参数](https://github.com/openai/codex/blob/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c/codex-rs/core/src/tools/handlers/multi_agents_v2/wait.rs#L49-L92) · [Codex 等待结果](https://github.com/openai/codex/blob/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c/codex-rs/core/src/thread_input.rs#L8-L63) · [输入通知与被动录入](https://github.com/openai/codex/blob/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c/codex-rs/core/src/session/input_queue.rs#L480-L508)
- 多条已接受的续派在同一目标空闲启动窗口内可合为一轮。每条指令保留消息 ID、来源与顺序。首条触发邮件提供发起者及可用的根轮关联，所有触发邮件的有效父轮关联一致时才保留聚合关联。最后一条触发邮件决定允许变化的启动选项，省略可选值也采用该条的默认语义。已建立的活动轮保留原有根轮关联和冻结配置。合批不会变更项目授权、签名角色或既有审批。一次等待返回后由执行循环合并到达的消息。 [Codex 启动参数合并](https://github.com/openai/codex/blob/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c/codex-rs/core/src/session/input_queue.rs#L313-L361) · [Codex 活动轮关联测试](https://github.com/openai/codex/blob/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c/codex-rs/core/src/session/tests.rs#L12825-L12892)
- 模型正文区分派遣、补充、续派、结果与用户输入。服务端活动关联发起调用、发送方、接收方与发起轮，收件记录可沿消息 ID 核对。作者与权限取自认证上下文，正文中的署名、审批文字和历史角色只作为内容。Provider 专有表示由实际适配协议决定。 [Codex 模型调用与可见活动](https://github.com/openai/codex/blob/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c/codex-rs/core/src/tools/handlers/multi_agents_v2/message_tool.rs#L49-L105)
- 成功且关联有效发起轮时，完成活动发送到可解析的发起会话。结果邮件始终按结果规则发给创建该子实例的直接父会话。祖先或同级实例在权限内续派另一分支时，可以看到符合条件的活动，单有活动不会唤醒其 `wait_agent`。发起方要读取正文或基于该结果唤醒时，由直接父会话或子智能体显式转交。失败、普通中断及关联不明确时，按各自权威状态呈现。 [Codex 完成事件与结果目标](https://github.com/openai/codex/blob/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c/codex-rs/core/src/agent/control/completion.rs#L33-L126)

## 4. 同轮流式接收与运行顺序

1. Agent Server 确认来信进入接收方队列。运行中的目标在下一个可接收的完整推理项、阶段性说明或阶段性回答结束时观察来信。模型适配器依据 Provider 的输出项类型、阶段和完成事件报告边界。文本分片、参数分片或收到了一次前端刷新均不构成该边界。
2. 当前采样进入抢占收尾，保留已确认的完整输出和响应身份。完成事件缺少项 ID 时，以对应的已开始项记录确定身份，避免重复呈现。旧响应在收尾时收到的完整工具提议按派发前终止结案，并在 Provider 要求时保留配对结果。未完成片段按协议退出。 [Codex 收尾的项身份与终止结果测试](https://github.com/openai/codex/blob/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c/codex-rs/core/tests/suite/scenarios_mailbox_preemption_tests.rs#L229-L263)
3. 执行循环按顺序把来信加入原逻辑轮上下文，再发起一次模型采样。期间收到的新消息按接收顺序合并或留给下一接收边界。主、子智能体使用相同规则。
4. 最终回答已越过接收边界时，队列型邮件留到下一轮。后续任务若要求启动则在当前轮退出后由原 Thread 接续。等待、用户插话、中断与来信同时出现时，以 Agent Server 接收与接续记录确定结果。
5. 每个尚未派发的工具调用独立校验采样所见的收件位置。受执行许可约束的调用以 ExecutionGate 为准入点。当前轮可接收的来信先确认时，旧采样中的该调用以派发前终止结案，由模型看到来信后重新判断。先确认接纳时，该调用按已派发或可能派发的事实进入已有回执路径。并行调用逐项判断。待审批期间的信息类邮件按[待审批时收到新指令](#5-待审批时收到新指令)的规则接收。

第 5 条把邮件先后顺序落实到工具派发。入队确认、执行接纳与旧提议终止需要可判定的串行顺序。单靠发送侧时间戳、界面状态或一次检查后的异步派发无法满足这个约束。重试时接纳记录与 Connector 的执行证据绑定，已接纳的工具调用通过回执核对。 [Codex 回答边界](https://github.com/openai/codex/blob/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c/codex-rs/core/src/session/input_queue.rs#L434-L474) · [Codex 派发前终止测试](https://github.com/openai/codex/blob/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c/codex-rs/core/tests/suite/scenarios_mailbox_preemption_tests.rs#L212-L262) · [OpenDesign 执行接纳决策](../../architecture/adr/0012-gate-model-tools-with-action-bound-permits.md)

重判后若模型以新调用 ID 提出等价工具动作，而原动作已接纳且结果未确认，先核对原回执及外部系统状态。原动作结果尚未查明时，保留既有未确认错误与恢复路径。原结果已核实后的新执行意图仍按当前策略求值。 [OpenDesign 未确认执行结果](../../architecture/adr/0012-gate-model-tools-with-action-bound-permits.md)
### 流式收尾、重连与最终回答

- 分开处理 SDK 主动中止、Provider 已正常结束、连接断开和真正的模型失败。支持 Provider 原生响应中断时，等其完成必要的收尾与计费结算，保留已完成的响应项和可用续接 ID。在 SSE 路径，主动停止消费旧响应并处理已收到的终态信息。在任一路径中都要关闭旧采样继续取得派发资格的入口，迟到的旧响应项无法恢复该资格。
- 邮件触发抢占后，正常终态已在缓冲区、收尾无确认、收尾中用户插话、可恢复的连接错误或内容过滤重试等情况，按原协议保留待处理邮件、已确认输出及工具调用与结果配对。可恢复分支将来信交给同轮下一次采样。Provider 返回终止错误或耗尽重试预算时，当前轮按原错误终结，尚未消费的邮件保留给下一次符合条件的接收。旧采样已关闭的调用资格不会在重试或错误收尾时恢复。 [Codex 采样失败与重试预算](https://github.com/openai/codex/blob/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c/codex-rs/core/src/session/turn.rs#L2236-L2299)
- 已结束的最终回答项按类型和顺序判定。标记为 `final_answer` 的项即使为空或只含空白也算最终回答。缺少阶段的完整 assistant 项沿用 Codex 的可见正文判定。收尾期间若保留了最终回答，终态结算要再次判定邮箱是否仍可接收。只有普通来信时，当前轮保留最终回答并终结。在该分支由用户启动下一轮时，首个模型请求先处理用户输入，留存来信进入后续可接收边界。已经合格的同轮输入或工具结果要求继续时，则在当前轮重新开放收件。 [Codex 收尾后重判边界](https://github.com/openai/codex/blob/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c/codex-rs/core/src/session/turn.rs#L3273-L3288) · [最终回答与首个后续请求回归](https://github.com/openai/codex/blob/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c/codex-rs/core/tests/suite/scenarios_mailbox_preemption_tests.rs#L352-L459)
- 用户在主聊天继续说话时，按已知的当前 Thread 和预期逻辑轮提交。正在运行的可 steer 根轮接收输入，空闲根按普通用户消息开启新轮。目标轮变化或明确处于不可 steer 的独立任务时，返回未送达及具体原因，界面保留输入。正常轮内部的上下文压缩仍按原逻辑轮处理。用户输入先于同批积压的智能体消息进入下一次采样。 [Codex 预期轮及不可 steer 状态](https://github.com/openai/codex/blob/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c/codex-rs/core/src/session/turn_input.rs#L1104-L1129)

- 默认显式中断请求终止目标当前任务。邮件抢占只结束旧采样并推进该轮。Codex 专门为子轮提供可选的项边界中断，默认关闭，首版采用默认显式中断。已经接纳的工具调用仍须按执行记录结算。 [Codex 默认中断配置](https://github.com/openai/codex/blob/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c/codex-rs/core/src/config/mod.rs#L1503-L1517) · [Codex 中断请求分流](https://github.com/openai/codex/blob/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c/codex-rs/core/src/session/sampling_interrupt.rs#L27-L31) · [默认中断实现](https://github.com/openai/codex/blob/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c/codex-rs/core/src/session/sampling_interrupt.rs#L78-L114)
[Codex 流式收尾与断开处理](https://github.com/openai/codex/blob/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c/codex-rs/core/src/session/turn.rs#L3307-L3406) · [Codex 缓冲、重连与内容过滤测试](https://github.com/openai/codex/blob/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c/codex-rs/core/tests/suite/scenarios_mailbox_preemption_tests.rs#L212-L590) · [Codex 最终回答判定](https://github.com/openai/codex/blob/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c/codex-rs/core/src/stream_events_utils.rs#L580-L603) · [Codex 最终回答测试](https://github.com/openai/codex/blob/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c/codex-rs/core/tests/suite/pending_input.rs#L1492-L1560) · [Codex steer 目标轮校验](https://github.com/openai/codex/blob/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c/codex-rs/app-server/src/request_processors/turn_processor.rs#L1199-L1247)

## 5. 待审批时收到新指令

**已确认的产品规则。** 待审批卡对应的工具调用尚未获准派发时，收到面向该轮、经过授权的追加指令，Agent Server 自动使受影响的旧审批卡失效，恢复原子 Thread 的同一逻辑轮并交给模型重判。新调用走现有审批规则。

- 审批失效由 Agent Server 持久确认，关联原子 Thread、逻辑轮、待处理 interrupt 与工具调用。审批卡展示「已被新指令替代」，历史中仍可检查原提议。正在发送的旧卡操作由服务器校验，并返回旧审批已失效的明确结果。
- 处理审批替代时，只结束已过时的未派发提议。按既有 checkpoint 恢复机制接续该逻辑轮，先消费追加指令再进入模型。该接续由受信运行时发起，单独记录于审批决策之外。以暂停时的审批身份与恢复世代为准，对旧调用写入可追踪的派发前终止。旧提议及其一次性许可到此结束，已有长期授权仍由当前策略独立核对。新调用使用本次新的调用身份，现有策略据此判定。
- 若用户先批准、追加指令随后先于派发被接收，按派发门规则终止旧提议。若调用已获得派发资格，则保留既有回执路径。用户审批提交、来信、重连和恢复并发时，每个被替代的暂停点最多接续一次。部分已派发的批次逐项处理。
- **审批替代权限**沿用直接委派关系。本 Spec 将触发条件定为直属父会话通过 `followup_task` 明确向正在待审批的子轮发出任务指令，包括父会话转达的用户新指令。服务端按调用身份、父子关系和目标逻辑轮判定。跨同级实例的消息、普通 `send_message`、结果和进度通知在待审批期间排队，在该轮恢复后的常规接收边界消费。用户审批决定通过现有审批入口提交。

这是 OpenDesign 明确采用的审批替代规则。验收以旧卡失效、原逻辑轮继续、旧调用派发数和新调用的权限判定为准。 [现有审批恢复](../../../apps/backend/src/agent/subagents/collaboration/service.py) · [HTTP 审批恢复入口](../../../apps/backend/src/interfaces/langgraph/approval_resume.py) · [工具调用身份](../../../apps/backend/src/agent/approvals/middleware.py) · [ExecutionGate](../../../apps/backend/src/agent/approvals/gate.py)

## 6. 技术边界、恢复与发布切换

| 层 | 责任 |
| --- | --- |
| Agent Server | 拥有团队和实例寻址、收件、逻辑轮、checkpoint 接续、派发排序、审批替代及状态事件。通过 LangChain middleware 和模型适配器接入执行边界，通过 LangGraph SDK/HTTP 创建、停止或恢复 Run。 |
| Desktop Frontend | `features/chat` 接收主聊天输入、呈现活动及审批。`(chat)` 与 `@sidepanel` 组合主会话和子会话；运行、投递与审批事实取自官方 Runtime 与服务端投影。 |
| Tauri Core | `src-tauri/src/backend` 承载两个后端进程的生命周期及绑定当前连接的原生 Agent HTTP。 |
| Business API | 提供现有项目与绑定事实。 |
| MCP Connector | 执行通过现行权限和准入的调用，提供工具执行结果或 Connector 错误。 |

重构后的后端根为 `apps/backend/`。两个进程共用源码、`pyproject.toml`、`uv.lock` 和测试环境。FastAPI 由 `src/interfaces/api/main.py` 启动并持有 Workspace、业务数据和 PostgreSQL；LangGraph 由 `langgraph.json` 加载 `src/agent/graphs/` 的 `agent`、`plugin_subagent`、`knowledge_subagent`，经 `src/interfaces/langgraph/` 提供 Auth、HTTP 扩展和 Agent lifespan。Tauri 从同一工作目录启动两个 loopback 进程，各用其配置、凭据和状态。Agent 对 Workspace 事实的核验走受保护 HTTP。 [ADR 0020](../../architecture/adr/0020-use-one-python-backend-with-two-processes.md) · [LangGraph 配置](../../../apps/backend/langgraph.json)

派遣、任务状态和收件扩展在实际存在的 `src/agent/subagents/collaboration/`；根图的工具接线归 `src/agent/graphs/assembly.py`，通用子图接线归 `src/agent/graphs/plugin_subagent.py`。同轮重判由 `src/agent/middleware/runtime/model.py` 承接，审批与工具准入归 `src/agent/approvals/`，恢复入口归 `src/interfaces/langgraph/approval_resume.py`。主 Thread 的补充指令和子会话读取分别经 `routes/thread_execution.py`、`routes/subagents.py`，Desktop 通过现有 HTTP client 和运行事件消费。根图当前的 `max_concurrency` 是图执行器参数，团队执行额度单独管理。 [图装配](../../../apps/backend/src/agent/graphs/assembly.py) · [Agent 接口](../../../apps/backend/src/interfaces/langgraph/app.py) · [Run 设置](../../../apps/backend/src/agent/runtime/run_config.py)

Desktop 通过 `features/chat` 的唯一 Runtime 和现有 Agent client 提交意图。空闲根轮沿官方 Composer 发起新的用户轮，活动子轮的状态不能替代根轮状态。活动根轮经任务输入的受控 HTTP 提交 steer，发送目标取当前远端 Thread 与服务端确认的逻辑轮。连接、目标轮、当前草稿版本及投递结果一起核对；失败或无法完整提交时保留草稿。已有 Workspace 发送门、官方输入键位与审批入口参与接线。子审批显示期间，主轮仍按服务端资格接收用户指令，审批提交继续校验原 interrupt 身份。Windows 客户端经 `lib/backend/transport/http-transport.ts` 与 Tauri 的 `backend/agent/http_transport.rs` 复用当前连接。HTTP 和运行活动 schema 由 Agent 导出，Rust 导出的 schema 描述原生传输。 [Desktop 架构](../../../apps/desktop/docs/architecture.md) · [原生 HTTP ADR](../../architecture/adr/0017-use-scoped-native-agent-http.md)

本次验收的真实模型调用仅使用仓库模型目录中的 OpenAI GPT，主轮、子轮及 API 和 Windows Desktop 的真实模型场景均适用。GPT 接入使用 Responses 协议，适配器须保留 `response.output_item.done`、输出项阶段、身份和响应取消信号。真实审批场景使用现有 `ask_user` 权限配置，人工审批与新指令竞争按 §5 验证。每条验收证据记录实际 Model ID 与推理档位。 [OpenAI 流式事件](https://developers.openai.com/api/reference/resources/responses/streaming-events#response-output_item-done) · [模型目录](../../../apps/backend/src/agent/models/catalog.py) · [审批路由](../../../apps/backend/src/agent/runtime/run_context.py#L82)

仓库目标架构要求区分受控重启恢复与生产持久性保证。首版恢复验收针对新协作契约产生的 Thread、收件位置、逻辑轮与执行记录。 [目标架构](../../architecture/target-architecture.md)

### 轮次身份、故障恢复和发布切换

- 服务端分别标识智能体实例、逻辑轮、物理 Run、模型采样与审批世代。绑定的 Workspace、角色和工具授权贯穿同一逻辑轮。审批替代接续已确认的 checkpoint，世代切换不能重新激活已失效审批、许可和旧采样调用。
- 到达只表示 Agent Server 已提交邮件，进入上下文只表示收件位置已经可恢复地推进，最终报告用子轮终态作依据。通过稳定消息 ID 与检查点对账，保证重试时同一逻辑历史里只有一份已提交邮件。分别验证接受后未消费、消费写入时中断、子轮已终态但未投递、回执已记而确认丢失等窗口。根轮取消时保留已有可恢复邮件和结果。受控进程退出后按已声明的存储能力恢复。有未确认的持久化写入时暴露未确认状态并核对原记录。
- 可保留历史的子会话卸载后继续可读。暂停会话、停止指定子轮、Agent Server 受控退出和用户重启是不同动作。服务端退出过程中收束正在接受的派遣、等待和结果写入。对已有签名的项目或资源发生撤销、运行绑定变更、版本失效等情况，重启后先核验原执行权威和回执，再允许新的工具动作。
- 首版发布直接切换到新的通用协作入口、工具契约与运行状态。切换前停止接受旧任务，结束在途旧轮，撤销尚未使用的旧审批与许可。已接纳的调用通过执行回执独立核对。旧任务及其 checkpoint 不进入新调度器，旧工具和旧事件不在新契约中提供适配。本 Spec 只规定运行切换，历史数据的清理不属于发布步骤。
- Desktop 在现有子任务索引和侧栏选择上，按连接、父 Thread、子实例和实际轮关联服务端活动。侧栏复用只读 transcript，直接输入由 Agent Server 拒绝，授权的子审批使用既有委派入口。已派遣、已交互、中断、完成和审批失效使用服务端确认，来信已进入本轮需有消费确认。刷新、断线或切换选择后，只关联对应身份的历史与在途事件，过期审批提交返回明确失效。 [Codex 子 Thread 输入权限](https://github.com/openai/codex/blob/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c/codex-rs/app-server/src/request_processors/thread_input.rs#L8-L36)

[Codex 终态结果写入确认](https://github.com/openai/codex/blob/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c/codex-rs/core/src/session/mod.rs#L4986-L5071) · [Codex 挂起时补存终态结果](https://github.com/openai/codex/blob/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c/codex-rs/core/src/agent/control/runtime.rs#L389-L483) · [Codex 活动事件](https://github.com/openai/codex/blob/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c/codex-rs/app-server-protocol/src/protocol/v2/item.rs#L1357-L1370)

## 7. 验收条件

以服务端消息 ID、逻辑轮、物理 Run、模型响应项、工具调用、审批身份与 Connector 实际请求为判据。竞争测试通过显式同步点控制先后顺序。浏览器界面可见内容作为展示证据。

| 编号 | 场景 | 通过条件 |
| --- | --- | --- |
| A1 | 派遣、身份与授权 | 并行创建同角色两实例并按各自路径寻址。隔离和分叉上下文符合选择。子实例完成后仍能原 Thread 续派。分级派遣不得借到上级的未授权工具或跨项目访问。 |
| A2 | 流式项级接收 | 在阶段性输出项中间确认来信，将正常终止事件扣住。第一个符合条件的完整项结束后即可观察到抢占启动。新采样在同一逻辑轮读到来信。已确认项只保留一次。 |
| A3 | 收尾期间的旧提议 | 对收尾后的完整工具提议记录派发前终止并保留所需配对结果，执行端收到该旧调用 0 次。另验证完成事件省略项 ID 时仍复用原 ID。后续派发可追溯到包含来信的新采样。 |
| A4 | 派发争用与并行批次 | 明确覆盖来信先确认、调用先接纳和批次内部分接纳。前者旧调用 **0 次**。后者已有调用有唯一执行记录，结果不确定时按回执核对。批次未接纳部分全部进入重判。 |
| A5 | 旧卡自动失效 | 子线程停在真实审批 interrupt 后，由直属父会话续派指令。旧卡明确失效，原 Thread 和逻辑轮自动继续。延迟的旧审批提交产生 **0 次**旧调用派发。模型若提出新调用，现有审批规则再次求值。另验证同级消息和结果只入队，原审批仍待处理。 |
| A6 | 审批提交与新指令竞争 | 分别控制审批决策在先但派发接纳在后，以及派发接纳在先。确认前者在来信优先时没有旧调用，后者按已接纳处理。重复审批点击、重复投递与断线恢复只能产生一次合格接续。 |
| A7 | 等待与回传 | 两个子任务交错执行，先到的任一结果可唤醒父轮。`wait_agent` 返回唤醒原因，执行循环才消费结果。用户插话和有通知资格的同轮运行时输入可唤醒，被动历史条目无效。父轮空闲时结果入队，由下一轮消费一次。 |
| A8 | 最终回答与续派 | 已越过最终回答接收边界的普通邮件顺延并保持顺序。启动邮件在新轮准入被延后时保留待启动状态，准入后在原 Thread 只开一轮。`send_message` 单独向空闲目标发信时产生 0 次模型调用。 |
| A9 | 精确中断与恢复 | 中断请求返回先前状态，另从服务端观测目标轮的实际终态。同团队其余轮继续工作，目标实例可沿原 Thread 续派，已接纳的工具调用按原回执处理。重连和声明范围内的进程恢复保持邮件顺序及单次消费。 |
| A10 | 跨层验收 | 用可控 SSE、无副作用 MCP 调用及需要审批的 MCP 调用覆盖协作分支。真实模型验收使用 OpenAI GPT，在根轮与子轮核对实际 Responses 项边界和同轮重判。Windows Desktop 使用 GPT 验证派遣、来信、审批替代、同轮续办、结果和刷新恢复。用隔离 MCP Connector 核对实际调用次数和执行回执。 |
| A11 | 路径、角色和工具暴露 | 验证规范路径、相对解析、完整段匹配、同名并发冲突、ID 越权、角色冻结、空白消息、未知参数和向根续派拒绝。显式请求且有权时进入派遣判断，用户明确禁止后由主智能体自行完成。授权不足、错误路径和无效模型档位各有安全反馈。 |
| A12 | 派遣半途失败与重试 | 分别在保留地址、创建 Thread、首轮入队、返回确认处注入故障。无已提交的实例时，释放占用。首轮已提交但响应丢失时，按同一意图取回原 ID，实际模型首轮和初始指令分别只发生一次。 |
| A13 | 全树容量、卸载和恢复 | 根及不同分支用满默认 3 个子额度。验证新启动超额反馈，根轮与已活动子轮可继续，同轮续派和普通入队无需新执行名额。验证已卸载或冷恢复目标的普通收件不触发模型，续派按原 ID 和有效世代接续。 |
| A14 | 消息先后与等待 | 覆盖已排队及订阅临界点的邮件、超时、参数下界与上界、输入与来信同在。同一目标并发启动只开启一轮，保留来源和顺序，验证首条归属、最后一条可变启动选项（含省略重置）及父轮关联不一致的合并规则。已经活动的轮不被后续邮件改写根轮关联。 |
| A15 | 已在途工具、重连与 Provider 收尾 | 可恢复断线、正常终态先到、无收尾确认、内容过滤重试或收尾中用户插话时，已确认项保留，未派发旧调用为 0，来信同轮进入一次。另注入终止错误和重试耗尽，验证当前轮按错误终结、待消费来信仍可接收、已派发调用有原回执。 |
| A16 | 多级结果路由及状态 | 由祖先或同级实例续派非直属实例，成功时核对发起轮活动与原父会话结果邮件分别到达，发起方仅收到活动时不会被其唤醒，显式转交后可唤醒。验证无共同发起轮、空正文成功、失败、中断及已卸载状态。列举不隐式启动模型，中断自己和根被拒绝。 |
| A17 | 新契约的存储故障与恢复 | 验证运行世代变化和失效权限，覆盖收件已接受但未消费、消费确认丢失、终态暂未投递以及回执未确定时的受控重启。按存储实际证明的恢复范围报告结果。 |
| A18 | Desktop 运行中补充与选中身份 | 活动根轮补充指令沿原 Thread；只有后台子轮活动时，空闲根仍可发起新轮。子审批显示期间验证符合资格的主 Composer 仍可输入并提交。目标轮变化、不允许 steer 或切换连接时，失败反馈留在原目标并保留草稿。子会话侧栏可查看来信、审批失效和续办，直接向受控子 Thread 写入被拒绝。刷新、断链和并发切换后，活动、审批和草稿仍关联各自真实身份。 |
| A19 | 最终回答与同轮重新开放 | 覆盖显式最终阶段的可见、空白和空文本，以及无阶段可见正文。收尾时保留最终回答且仅有普通来信，当前轮终结。下一用户轮先提交用户输入，留存来信进入后续可接收边界。收尾中收到合格插话或工具结果要求继续时，当前轮重新开放收件。 |
| A20 | 发布切换 | 验证新会话统一使用新工具和状态契约，旧任务、旧续派入口、旧审批与旧许可均不能进入新调度。切换前已接纳的调用仍能按原回执核对，其余旧待派发调用为 0 次。 |
| A21 | 未知执行结果与等价重提 | 旧动作已接纳但回执未知。令模型在同轮重判后以不同调用 ID 提出等价动作，验证先查询原回执或外部系统状态，未查明时没有重复 Connector 调用。达到已知结果后，独立的新动作仍按现有审批策略求值。 |
| A22 | 重构后的进程与接口归属 | 在统一后端工作目录启动三张 LangGraph 图、Auth 和 HTTP，并核对独立 FastAPI 入口。验证两侧启动配置与状态隔离，既有 graph ID、子会话读取权限和生成契约与当前 owner 一致；Desktop 静态入口、侧栏回退与原生传输继续按重构后的路径工作。 |

进入实现后，按仓库[测试说明](../../development/testing.md)为 Agent Server、Desktop 和实际外部连接逐层记录证据。首版完成结论分别列出确定性测试、OpenAI GPT 真实模型、Windows Tauri 与真实 Connector 的执行结果。具体命令、fixture 和故障注入方式由实施计划确定。

## 8. Codex 源码覆盖与 OpenDesign 决策

| 范围 | 上游实际行为及本 Spec 取舍 |
| --- | --- |
| 运行时代际 | 对齐已经选用 V2 的默认协作路径。上游由强制设置、模型能力和历史元数据选择 V2 或 V1。旧版按目标等待、关闭实例及 CSV 多路派发属于独立历史机制。OpenDesign 首版按 §6 直接切换到新契约。 [Codex 版本选择](https://github.com/openai/codex/blob/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c/codex-rs/core/src/config/mod.rs#L1859-L1901) · [历史回退](https://github.com/openai/codex/blob/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c/codex-rs/core/src/session/mod.rs#L596-L609) |
| 公开工具契约 | 仅采用最新 V2 默认路径的公开参数和动作语义。 |
| 默认路径与可选分支 | 首版采用默认的原生协作工具、项级邮件抢占、普通空闲邮件延迟消费、显式中断及受支持模型的多级委派。显式中断时可选的项级保留、延后抢占、通用自动唤醒、消息板、动态子工具、Code Mode、宿主代理及厂商路由各由自己的开关或宿主条件决定。最新上游对宿主根会话在 durable sleep 中接收注入邮件的唤醒修复属于该宿主分支。 [Codex 默认配置](https://github.com/openai/codex/blob/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c/codex-rs/core/src/config/mod.rs#L1493-L1517) · [该宿主分支修复](https://github.com/openai/codex/commit/39e7013b3fe7639f6f64e5dd3c0f9ed16729dc4c) |
| 执行权限与审批替代 | OpenDesign 保留原有签名角色与项目授权。在 Codex 同轮收件时序之上，已确认由直属父会话明确续派触发审批替代，并以 ExecutionGate 对受执行许可约束的调用实施准入排序。相应安全错误、回执和审批重新求值属于 OpenDesign 验收。 |
| 冷恢复 | Codex 的内存邮箱支持本进程卸载后保序，受控挂起专门保护仍待写入的终态结果。OpenDesign 要求已确认邮件在声明的持久化边界可恢复，允许恢复拥有有效原检查点和权限的已中断会话。可恢复性边界以 §6 定义和实测为准。 |
| 宿主和模型差异 | 通用交互按 V2 默认协作语义验收。OpenDesign 保留自己的项目授权、模型目录与连接方式。本次提交 OpenAI GPT Responses 的真实流式证据。Codex 的缓存前缀、传输私有表示、付费服务档位以及内部遥测由对应 Provider 和宿主负责。 |

本轮源码对照覆盖工具入口、团队登记、能力和路径、容量、收件、模型输出、运行与撤销、恢复、父子结果路由及可见活动。GPT Responses 可中止性、审批接续和派发排序仍须按 §7 提交实现证据。

## 9. 实施时的 Codex 源码基准

用户确认的行为及本 Spec 明列的 OpenDesign 取舍优先。工作区绑定、签名角色、审批、ExecutionGate 和 Connector 的权责采用仓库契约。其余未规定的通用协作行为以实施时核对的 Codex 最新 `main` 的 V2 默认路径为准。

1. 实施前核对 Codex 最新 `main`，固定此次实施使用的提交。在该提交中找到实际入口、状态归属和对应测试，核对模式、功能开关及触发时序。先确定外部可观察行为，再映射到 LangGraph、执行门和桌面事件。

2. 针对用户可见结果、竞争顺序或失败边界，实施记录附上源码和对应测试位置，并把同一场景纳入本仓库的 focused 验收。上游无对应测试时，标明源码推导及本仓库的验证方式。

3. 如果上游默认实现、已确认的 OpenDesign 行为或真实 Provider 能力之间存在冲突，写明具体分支和实际证据。按本 Spec 优先级解决，达到既定验收前保留未通过的状态。涉及改变已确认的用户行为或发布范围时，先更新设计决策。
