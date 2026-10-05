# 对话级执行环境与自动生命周期设计

日期：2026-09-23
状态：设计已确认；2026-09-24 修订可选测量配置缺失时的执行回退；实现与验证状态见[当前状态](../../status.md)。

## 1. 意图与决定

OpenDesign 的沙箱是执行细节。用户选择 Project、发起对话、审查工程动作和项目改动；用户无需为日常对话创建、关闭或清理远程环境。启动与收尾耗时、旧对话影响新对话、审批恢复和资源成本，必须由系统的生命周期设计解决。

已在对话中确认的核心决定是：**不同对话可以共享预备好的工具环境，但各自使用独立工作副本；项目改动只能通过受校验的写回进入共同的本地 Workspace。** 同一对话的后续消息可短时复用自己的运行实例。Project Workspace、LangGraph Thread/checkpoint 和执行实例是不同资源，生命周期不得互相冒充。

本 Spec 涵盖 Desktop Frontend、Agent Server、api-server 和 E2B 的这条执行链。它不替换 E2B、不引入本机 shell 回退、不改变 MCP Provider 的进程所有权或工程软件状态所有权，也不把 Project 数据或 E2B credential 交给 WebView。

## 2. 官方依据与产品选择

| 官方资料直接支持的事实 | OpenDesign 的选择 |
| --- | --- |
| [Codex Cloud](https://learn.chatgpt.com/docs/environments/cloud-environment) 为云对话准备容器、检出指定版本、运行 setup；预备好的容器状态可缓存以加速新对话和追问，完成后呈现结果与 diff。公开资料未规定其内部运行实例 ID 如何跨对话分配。 | 复用预备态和依赖，不跨对话复用包含任务数据的活实例。这里借鉴用户可观察的工作模型，不宣称复制 Codex 内部实现。 |
| [OpenAI 自托管沙箱生命周期](https://developers.openai.com/api/docs/guides/agents-api/environments/lifecycle)区分持久 session 与计算环境；允许在轮次间保留计算环境或设置宽限期，并要求应用协调并发创建、关停和重连。 | LangGraph Thread/checkpoint 可长于 E2B 实例；Agent Server 统一管理实例映射、宽限期和后台回收。 |
| [Deep Agents 生产指南](https://docs.langchain.com/oss/python/deepagents/going-to-production)同时列出 thread-scoped 与 assistant-scoped sandbox；前者让新对话获得独立环境，后者允许跨对话共享文件与包。 | 任务数据采用 thread-scoped；共享需求交给 Project Workspace 和版本化基础环境。跨对话共享活实例不是框架禁令，但不符合本产品选定的独立工作副本语义。 |
| [E2B Template](https://docs.e2b.dev/template/quickstart)可预装依赖，官方建议大量创建相似环境时优先用 Template 而非 Snapshot；[E2B persistence](https://docs.e2b.dev/sandbox/persistence)说明暂停实例不会自动过期删除。 | 默认从版本化 Template 创建独立实例；不把 E2B pause 或 snapshot 当作持久正确性基础。运行实例必须有自动回收上限。 |

这些资料都没有给出适用于 OpenDesign 的固定空闲分钟数或延迟目标。数值必须由本产品的真实 E2B 时延、追问间隔、并发和费用测量确定，不能把 Codex 的预备态缓存时长直接当成 E2B 活实例时长。缺少有效测量时不设置额外空闲宽限期或应用侧并发上限，工作区执行仍可按需创建实例；后台确认 Thread、lease 与草稿安全结算后，在下一轮调和回收。未配置发布 Template 时使用 E2B SDK 默认环境；显式配置无效 manifest 仍拒绝启动。

## 3. 当前代码证据与差距

以下是 2026-09-23 的静态代码观察，不是目标行为，也不是实测耗时排名。

1. [graph factory](../../../apps/backend/agent-server/app/agent/agent.py)在 Project-bound run 的模型执行前打开 `ProjectExecutionSession`；[session](../../../apps/backend/agent-server/app/project_runtime/session.py)先取得项目写租约、捕获快照，再连接或创建 E2B。纯回答也进入此路径。
2. [E2B 映射](../../../apps/backend/agent-server/app/project_runtime/sandbox/repository.py)以 `project_id` 为唯一 key。连接旧实例时，`session.py` 检查相同 `thread_id`，因此静态代码不能证明两个对话实际使用了同一 E2B ID；但旧对话的非终态映射会让新对话被判为 `SANDBOX_CLEANUP_REQUIRED`。[recovery](../../../apps/backend/agent-server/app/project_runtime/recovery.py)和 [Desktop 文案](../../../apps/desktop/src/components/chat/conversation/conversation-header.tsx)把内部清理暴露给用户。真实跨对话 ID 是否相同须用带关联 ID 的运行日志验证。
3. 新建实例时，[WorkspaceSynchronizer](../../../apps/backend/agent-server/app/project_runtime/workspace/sync.py)清空 `/workspace` 并重新上传快照；同对话连接旧实例时已捕获新快照，却跳过 `seed`。这既使热启动缺少版本对齐，也可能继续读到旧项目内容。
4. 正常终结使用 `keep_alive=True`，不等于每轮都同步 kill；仍须等待命令停稳、结果扫描、上传和 API 写回。异常及部分状态转换会等待 E2B kill 确认。[session](../../../apps/backend/agent-server/app/project_runtime/session.py)、[lifecycle](../../../apps/backend/agent-server/app/project_runtime/sandbox/lifecycle.py)。现有路径没有足够分段时延数据，不能断言哪一步最慢。
5. [api-server Workspace service](../../../apps/backend/api-server/src/modules/projects/service.py)保持每 Project 最多一条非终态租约，且写回要求快照的全局 `workspace_revision` 等于当前 revision。即使两个对话修改不同文件，也无法获得独立执行与后续无冲突提交的完整语义。

旧 [ADR 0004](../../architecture/adr/0004-use-project-scoped-e2b-sandboxes.md)和 [2026-09-07 Spec](2026-09-07-project-workspace-sandbox-approval-design.md)描述了 Project-scoped generation。本 Spec 经书面批准后将取代这项生命周期决定；在目标代码完成并验证前，当前架构与状态文档仍按实际代码表述。

## 4. 目标状态与所有权

```text
本机 Project Workspace ── API Server 捕获版本化快照 ──> 对话工作副本
       ▲                                                  │
       └── API Server 校验 ChangeSet、冲突与短事务写回 <──┘
                                                          │
版本化 E2B Template ──> 该对话独有的 E2B 实例 <──> Deep Agents 文件/执行工具
                                                          │
LangGraph Thread/checkpoint ──> 对话、审批与恢复引用；不保存 E2B 文件事实
```

### 4.1 API Server：持久项目与对话工作副本

API Server 继续独占本地 Workspace 路径、Project/binding、不可变快照、私有 blob、ChangeSet、冲突判断和 journaled apply。新增**对话工作副本**作为 API Server 的私有、版本化文件数据：以不可变 Project/binding 引用、Thread ID、基础 Workspace revision、受限 manifest 与改动 blob 表示。它不复制 LangGraph 消息、工具状态或审批决定。Agent Server 只通过经认证的内部 HTTP 合同传递不透明 ID、受限 metadata 和必要 bytes；Frontend 不接收私有路径、快照 bytes 或 E2B ID。

捕获工作副本不持有贯穿整个模型轮次的项目写租约。提交时 API Server 才取得短期项目写锁，重验 binding、同步策略及变更文件的基础 hash，并通过现有 staged ChangeSet 和可恢复 journal 写回。若全局 revision 前进但本次触及的文件未变，允许无冲突提交；同一文件变化、路径安全变化或无法证明的状态必须进入明确冲突，不得覆盖。外部本机编辑仍由 API Server 的快照与写回校验保护。已提交的变更成为新的 Project revision；其他对话只在下一次同步时看见它。

对话工作副本只保存需要跨轮次恢复的文件改动与产物；任意临时目录、运行中的后台进程和临时安装命令不是持久合同。可重复使用的依赖须来自受管理的基础 Template 或项目中的显式依赖配置。未提交草稿和冲突结果采用现有 ChangeSet 的七天保留基线，自最后活动起计；到期后审批不能再恢复，已提交的 Project 文件不受影响。容量超限时停止新的暂存并报告任务错误，不清除尚在保留期内的结果；E2B 回收不得顺手删除 API Server 的草稿。

### 4.2 Agent Server：单一执行环境 owner

Agent Server 保留 graph、Thread、checkpoint、审批、权限档位和外部 tool attempt 的权威状态，并新增一个 E2B 生命周期 owner。映射至少受 `project_id + thread_id + binding_version + security posture + template version` 约束；同一对话同时到来的创建请求只能得到一条活跃 generation。Store 记录 generation、实际 E2B ID、当前 run、最近活动时间和清理状态，所有替换与回收使用精确 compare-and-set。Project ID 不是活实例的唯一 key。

实例状态为 `creating → active → idle → disposing → disposed`；创建或回收结果不明时进入隔离待核查状态，由同一 owner 按精确 ID/创建标记自动重试。后台 worker 在启动时及运行期间调和 Store 与 E2B 状态；E2B timeout 是最终保险，不能代替 Store 的回收记录。已提交且无未决安全风险的旧实例清理失败，不要求其他对话的用户手动清理；若无法证明隔离或额度不足，则返回准确的执行不可用错误并继续后台修复。

发布的 Template 预装通用工具、固定版本和 Workspace 校验辅助程序，不含用户 Project 文件、Thread 临时文件或 secret。模板版本由工具链与 setup 内容的 fingerprint 决定，变化时新实例使用新版本；旧实例不跨不兼容版本复用。项目专属依赖层只有在受控安装方式、版本输入与收益得到验证后才加入，不作为首版正确性的前提。离线与联网权限采用各自的创建参数和实例，安全档位或策略版本变化必须使不兼容的热实例失效；不得把在线实例重新标记为离线实例继续使用。Provider 工具与其外部副作用仍走既有 MCP 和 permit/attempt gate，不进入 E2B 文件同步合同。

### 4.3 Deep Agents：按需绑定与工作区同步

graph factory 在 state/schema read 时仍保持无 E2B 副作用，所有调用保持同一 graph topology。Project-bound run 可先开始模型工作；第一次需要 Project 文件或 shell 工具时，Agent Server 通过 Deep Agents 官方 backend extension point 单次创建或连接当前 Thread 的实例，再准备工作副本。锁定的 `deepagents==0.6.12` 接受预构造 backend instance；backend factory pattern 已在 Deep Agents 0.5.0 弃用。实现使用惰性 `SandboxBackendProtocol` adapter，仅代理生命周期并把文件/命令交给官方 `langchain-e2b.AsyncE2BSandbox`，不重写其语义。不使用提示词意图分类来判断是否需要沙箱。纯回答及只访问不需要文件环境的外部工具，目标是零 E2B create、connect 和 Project 写租约。

首次启动从已配置的版本化 Template 或 SDK 默认环境创建实例，并按 manifest/hash 上传受限工作副本。相同对话的热实例再次使用时，必须对比 API Server 当前 Project revision、该对话的未提交改动与实例已应用的 manifest，只同步增删改文件；不能因为“同 Thread”就跳过同步，也不能无条件清空整个工作目录。若同一文件有本机或其他对话的新改动，先形成冲突或安全重基结果，绝不静默覆盖。运行目录区分受管理的项目镜像与临时 scratch；只有项目镜像及显式保存的产物进入持久变更集。

运行中可保留任务需要的进程；保存改动前须使可能继续修改工作区的命令停稳。正常回复在改动已持久提交或明确进入可恢复冲突状态、LangGraph checkpoint 已落盘后才进入终态。远端实例的 idle/kill 不在这个用户等待链上。有真实测量配置时，短时后续消息可复用热实例，达到据时延和费用数据确定的宽限期后由后台 kill；缺少有效测量时不设置额外空闲宽限期，后台在确认安全结算后下一轮调和即 kill。实施计划须在上线前依据冷启动时延、追问间隔和费用测量确定默认宽限期及最大活实例数，不能留下无限保活配置。额度紧张时先回收最久空闲实例，不回收活动实例。E2B pause/snapshot 可作为以后经实测证实有益的优化，默认路径不依赖它们。

### 4.4 审批、取消与失败

审批中断前，把此前已产生且需要恢复的工作区改动保存为 API Server 私有草稿，并让 LangGraph 持久化 interrupt/checkpoint；两个步骤未完成时不能对用户呈现可提交的审批。草稿暂存和 checkpoint 使用同一 logical run/interrupt 身份进行幂等关联：checkpoint 写入失败时将孤立草稿交给回收器，checkpoint 引用的草稿缺失时拒绝恢复和工具执行，不做猜测性重建。审批期间不持有 Project 写租约，E2B 实例可以空闲回收。恢复时重新核对 Thread、Project binding、权限档位、草稿版本与原动作身份；可连接同一安全实例，也可从 Template 新建并重建工作副本。原工具的 execution-attempt claim 不得因重建而被重放。无法证明外部副作用未发生时，安全失败并进入明确恢复路径。

取消和异常不会自动提交未校验的本机改动；已持久的草稿或冲突结果按明确保留期限提供恢复/导出，临时进程和 E2B 自动回收。模型轮次中途的硬杀可能丢失最后一次持久边界之后的临时命令输出，不能宣称无损恢复；但不得自动重演已提交的工程软件操作。生产硬杀下最新 LangGraph checkpoint 的保证仍需独立的 production-like persistence 故障注入验证。

## 5. 用户界面与错误语义

- Composer 不再显示“清理远程环境”，项目 readiness 不因为另一个对话的空闲 E2B 映射而禁用 Send。用户只处理真正需要其决定的权限审批、项目文件冲突或恢复/导出；E2B 创建、重试和回收由 Agent Server 管理。
- 不新增沙箱生命周期提示语。run 只有在项目改动安全提交或进入可恢复冲突、checkpoint 持久化后才能标为完成。
- `SANDBOX_CLEANUP_REQUIRED` 等 provider 生命周期类别保留在安全的内部诊断与自动修复路径。不显示 provider ID、secret、原始命令、本机路径或通常无需用户介入的清理动作。
- Desktop Frontend 只展示 Agent/API 权威状态并提交用户意图；Tauri Core 只继续管理本机 Agent/API/Provider 进程与窄 IPC，不接管 E2B 生命周期。

## 6. 未选择的方案

| 方案 | 不采用的原因 |
| --- | --- |
| 每条消息新建并同步销毁 E2B | 隔离简单，但重复支付创建、全量同步与关停时延，追问体验和成本不符合目标。 |
| 每 Project 共用一个活 E2B | 复用容易，但不同对话的文件、包、进程和安全姿态混在一起，单条映射及长租约还会使旧对话阻塞新对话。Deep Agents 允许共享范围，并不使它适合这里的工作副本语义。 |
| 长期暂停每个 E2B 作为事实源 | 暂停恢复增加 provider 状态与清理责任；E2B 暂停实例不会自动删除。Project 和 Thread 的正确性应在 API Server/LangGraph 的持久数据上成立。 |

## 7. 验收与测量

先增加跨 Agent/API/E2B/Desktop 的安全分段 trace，至少记录：run admission、第一次模型输出、首次文件/执行工具请求、快照捕获、Template create/connect、增量同步、最后模型输出、草稿/ChangeSet 提交、LangGraph 终态、后台 kill；关联不透明 run/Thread ID，不记录文件内容、私有路径或 credential。用冷启动、同对话热追问、不同对话同 Project、项目文件大小分层和审批恢复的真实 E2B 样本，报告 p50/p95 与活实例费用。宽限期及性能预算由测量结果写入实施计划和运行配置，不预设官方没有给出的固定数值。

功能验收至少证明：

1. 纯回答不创建 E2B；第一次文件或命令工具并发请求只创建一个实例。
2. 同一 Project 的两个新对话在分别使用文件或命令工具时得到不同 E2B ID，不能互见临时文件、临时安装的包或进程；可使用同一基础 Template。旧对话 idle/disposing 不因其资源状态阻止新对话开始。
3. 同对话热追问不重复 create 或整量清空上传，并准确看到本机及其他对话已经提交的 Project revision。
4. 两个对话改不同文件可分别安全提交；改同一文件出现可审查、可导出的冲突，零静默覆盖。
5. 完成消息不早于草稿/ChangeSet 与 checkpoint 持久边界；后台 kill 慢或暂时失败不拖住已安全完成的回复。活动或不明状态实例不会被误杀。
6. 审批等待跨实例回收可恢复，权限档位变化使不兼容实例失效，已执行的 MCP/工程动作不因恢复自动重演。
7. 启动调和、正常空闲回收、退出、provider 不可用和回收结果不明均有精确重试与费用上界；常规 UI 无“清理远程环境”。

验证覆盖 API Server 的真实 PostgreSQL snapshot/ChangeSet/冲突测试、Agent Server 的 graph factory/Store/审批/恢复测试、Desktop typed readiness 与呈现测试、live E2B 的冷暖实例/网络姿态/回收测试，以及真实 Tauri WebView 的发送、进度、冲突和审批流程。模拟 E2B 或 HTTP 200 不能替代真实 provider 与原生验证。只报告实际运行的检查和限制。

## 8. 迁移边界与文档

实施顺序以安全可回退的合同为界：先取得真实时延和资源 ID 证据；再建立对话工作副本、短提交与 thread-scoped generation，使旧 Project-scoped 映射经过精确调和而非跨对话接管；之后接入版本化 Template、热实例增量同步、按需创建和后台回收；最后移除手动清理 UI。每个阶段必须分别验证正确性与性能，旧 unresolved ChangeSet 的导出/放弃能力不得在迁移中丢失。迁移前保留现行 fail-closed 路径，不能把旧映射当作新 Thread 的实例使用。

本 Spec 获书面批准后，实施计划须列出 contract、schema migration、回滚门禁和每个 owner 的 focused/live 验证。长期决策需要新 ADR 明确取代 ADR 0004 的 Project-scoped generation，并修订 ADR 0005 的长租约/写回约束；代码能力落地时同步更新目标与当前架构、状态、Desktop 用户文案和开发验证说明。本设计文档本身不证明这些能力已经实现。
