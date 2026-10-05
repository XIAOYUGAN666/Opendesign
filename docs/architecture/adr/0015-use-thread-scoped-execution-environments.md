# ADR 0015：使用 Thread-scoped 执行环境和对话工作副本

## Context

Project 是多个对话共同关联的本机 Workspace；LangGraph Thread 保存一段对话的消息、checkpoint 与审批状态；E2B 是可回收的远端执行环境。把 E2B 映射到 Project 会让旧对话的资源状态影响新对话，也会混合文件、依赖和进程。每条消息都同步创建、关闭环境则会重复承担冷启动、传输和关停成本。

Deep Agents 官方将 Thread-scoped 与 Assistant-scoped sandbox 作为不同生命周期选项：同一 Thread 的后续轮次可复用其环境，新 Thread 获得独立环境；跨 Thread 共享环境是另一种明确选择。Deep Agents 还支持通过官方 `SandboxBackendProtocol` 接入自定义 backend，官方 E2B adapter 继续拥有文件和命令语义。当前文档将旧 backend factory 方式标为弃用，因此应用向 `create_deep_agent` 传入预构造的 backend 实例。E2B Template 用于快速创建相似环境；它不承载 Project 或 Thread 文件事实。

Codex Cloud 文档描述每条云端 chat 使用独立 checkout，并允许缓存 container state 来加速新 chat 和 follow-up。这里采用其“环境准备缓存与任务工作状态分开”的参考原则；Codex Cloud 与本地 OpenDesign 的运行拓扑不同，不将其缓存时长或实现细节当成 E2B 生命周期配置。

## Decision

1. **范围。** 新 E2B generation 由 `(project_id, thread_id, binding_version, permission_profile_revision, network_mode, template_fingerprint)` 共同约束。同一 Thread 的后续轮次可以复用匹配 generation；不同 Thread 永不连接或继承另一个 Thread 的运行实例。共享的只有无用户文件与秘密的版本化 Template。
2. **按需创建。** Agent Server 在 Project/binding 校验和 profile snapshot 后可先运行纯模型或外部工具。仅当 Deep Agents 文件或 shell 工具首次访问工作区时，`ProjectRunScope` 才取得该 Thread 的 Workspace task 与短期 lease，并创建或连接匹配的 E2B generation。并发首次访问通过单一 owner 与 Thread 内去重收敛到同一个 generation。
3. **持久事实。** api-server 保存本机 Project Workspace、immutable base snapshot、私有 Thread overlay、已校验 ChangeSet 和 apply journal。E2B 文件、依赖安装和进程均是可重建执行状态。回写只在短暂文件操作/事务边界串行化；不以 Project 全局 revision 的变化拒绝未触及路径的并行提交，同路径或无法验证的改动仍安全冲突。
4. **自动回收。** Agent Server 的单进程 owner 管理 Thread 映射、启动恢复和后台回收。活动执行、未决草稿或不确定副作用不会被回收。已安全结算的离线实例按经过测量的 idle grace 自动清理；在线实例不进入空闲保留。清理失败由 owner 对精确 generation 后台重试。
5. **测量门槛。** idle grace 和同时存活上限从有效的真实运行测量及 Provider 配额推导。缺少或不符合 schema 的 `TASK_SANDBOX_RETENTION_POLICY_JSON` 时，仍允许按需创建 E2B，但不启用空闲保留或应用侧并发上限；后台 owner 在确认 Thread、lease 与草稿均安全结算后，下一轮调和即回收实例。Provider 自身配额仍适用。不得以 Codex 缓存时长、任意常量或未验证的 Provider 配额代替测量。
6. **审批恢复。** LangGraph checkpoint 只保存不透明 task/draft 引用和动作身份；api-server 保存可恢复文件草稿。恢复时重新验证 Thread、Project binding、权限和原工具身份。E2B 可以重建，工程软件的未知外部副作用不得自动重放。
7. **默认权限。** profile 是新运行默认策略。保存与回收分开，当前运行和待审批任务保留已冻结策略；网络姿态改变只在对应 Thread 后续需要执行环境时生效。单实例清理失败不关闭全局运行入口。立即撤销需停止对应任务并确认结果。
8. **用户界面。** Desktop 仅按当前 Thread 查询 actionable Project 状态。界面不呈现 E2B 创建、关闭、重试、恢复或清理控件，也不添加沙箱生命周期提示。用户继续处理需要其决定的权限审批与该 Thread 的文件冲突/恢复。

## Consequences

- 新对话不会复用上一个对话的 E2B 文件、软件包、进程或私有 generation ID。
- 普通问答不需要等待 E2B 创建、snapshot 上传或回收；首次工作区操作仍承担冷启动与同步时间。
- 同一 Thread 的热实例可以降低后续轮次启动成本，但 Project 文件事实仍由 api-server 的 snapshot/overlay 合同决定。
- 分属不同 Thread 的改动可并行准备并在提交时做路径级冲突校验；同路径竞态仍需用户处理。
- 即时 UI 清理操作被移除，Agent owner、测量配置和自动 reconciler 成为正常生命周期的必要组成。
- E2B、数据库与本机窗口行为仍须用真实环境验证；确定性测试不能证明 Provider 延迟、限额、费用或崩溃 durability。
- 缺失可选的 Template manifest 时使用 E2B SDK 默认环境；映射使用固定内部标识，SDK create 不接收伪造的 Template ID。显式配置了无效 manifest 时仍拒绝启动。

## Rejected alternatives

- **Project-scoped 活实例：** 不同对话共用文件、依赖、进程和安全姿态，且旧实例状态会阻塞新对话。
- **每次消息都创建并同步销毁：** 不必要地把启动与清理放进模型轮次延迟路径，追问也无法复用同一对话环境。
- **全应用/Assistant-scoped 活实例：** Deep Agents 支持这种语义，但它不符合 Project 内不同对话工作副本互相隔离的目标。
- **E2B pause/snapshot 作为持久事实：** 正确性应由 api-server 与 LangGraph 持久状态保证；Provider pause 能力只可在独立评测后作为优化。
- **同步前端手动清理：** 将内部 generation 恢复责任交给用户，并使资源回收时延直接影响交互。

## Migration and evidence

2026-09-27 按用户明确决定退役 schema-v1/v2 Project-keyed generation：删除兼容 model、读取、回收和旧状态别名，运行时只接受 v3 Thread-keyed mapping。旧实例不升级、不转交新 Thread；已有数据在停止唯一 Agent owner 后精确清退，未结束租约经 API owner 终止。此决定不删除 Project 文件、对话历史或独立的 ChangeSet 事实。api-server 继续拥有 `WorkspaceTask` 与 overlay schema，Agent state directory 继续实施单生命周期 owner。

当前代码和确定性验证状态见[当前状态](../../status.md)与[测试指南](../../development/testing.md)。本 ADR 接受长期决定，不宣称真实 PostgreSQL 并发、live E2B 时延/费用或真实 Tauri 路径已通过。

官方依据：

- [Deep Agents：Going to production](https://docs.langchain.com/oss/python/deepagents/going-to-production)
- [Deep Agents：Backends](https://docs.langchain.com/oss/python/deepagents/backends)
- [OpenAI Agents API：Sandbox lifecycle](https://developers.openai.com/api/docs/guides/agents-api/environments/lifecycle)
- [Codex Cloud：Cloud environments](https://learn.chatgpt.com/docs/environments/cloud-environment)
- [E2B：Template quickstart](https://docs.e2b.dev/template/quickstart)

## Status

Accepted — 2026-09-24；同日修订测量缺失时的执行回退；2026-09-27 明确退役 v1/v2 兼容。
