# OpenDesign 聊天消息分支

日期 2026-11-17。状态为设计稿，待审阅。

## 当前行为

- 编辑「你好」为南京天气提问后，LangGraph 保存了两个历史分支。Windows Tauri 中的消息下方显示 `2/2`，实际 DOM 中两个箭头都被禁用。现有 `BranchPickerPrimitive` 读取 Runtime 的能力。仓库锁定的 `@assistant-ui/react-langchain 0.0.36` 负责编辑分叉与流式运行，未接入分支切换。核对过的发布版 `0.0.40` 也未接入。 [当前 Runtime 组装](../../../apps/desktop/src/components/MyAssistant.tsx) · [发布源码](https://unpkg.com/@assistant-ui/react-langchain@0.0.40/dist/useStreamRuntime.js)
- 对 Rhino 会话的只读核查覆盖了 3 次运行和 125 个检查点。3 次运行对应不同的用户消息，检查点只有一条连续路径。最后的 Rhino 提问只有一条已保存的最终回复。界面当时显示 `2/2`，具体被计为另一分支的临时消息未能从持久化历史还原。 [现有消息切换器](../../../apps/desktop/src/components/assistant-ui/elements/thread.aui.tsx)

## 官方接法与选择

| 接法 | 在本项目的适用性 |
| --- | --- |
| assistant-ui Runtime 版 `BranchPickerPrimitive` | 由 Runtime 提供分支和切换能力。现有 LangChain 适配器没有相应扩展入口。官方 `ExternalStoreRuntime` 可通过 `setMessages` 接入，但会把消息、运行与事件衔接的责任移到应用适配层。 |
| assistant-ui Standalone 受控版 | 使用官方 `MessageBranches` 的仅步进器示例，以当前索引和 `onIndexChange` 驱动历史选择。现有 `useStreamRuntime` 继续处理实时消息、提交、取消与审批。 |

本稿采用第二条路径。通过项目现有 shadcn registry 流程引入官方组件，按仓库的 Windows 路径归位规则检查落盘。历史读取和分叉走 LangChain React v1 的公开接口。依赖以官方发布版本安装，禁止修改第三方包源码或使用包补丁。 [assistant-ui Message branches](https://www.assistant-ui.com/elements/message-branches) · [ExternalStoreRuntime](https://www.assistant-ui.com/docs/runtimes/custom/external-store) · [LangChain Branching chat](https://docs.langchain.com/oss/javascript/langchain/frontend/branching-chat#how-branching-works-under-the-hood) · [React v1 迁移说明](https://github.com/langchain-ai/langgraphjs/blob/main/libs/sdk-react/docs/v1-migration.md#43-removed--with-replacements)

## 行为与实现边界

### 真实分支来自检查点

- Desktop 使用当前连接的官方 LangGraph SDK 读取 `threads.getHistory(threadId)`。对已打开的历史会话在实时历史就绪后异步读取，在分叉运行结束后刷新。使用 SDK 的 `before` 游标分页，按 checkpoint ID 去重，按 `parent_checkpoint` 还原同一会话的分叉关系。读取或分页失败时保留实时记录，在分支入口提供可重试反馈。异步结果只用于发起读取时的连接和会话。
- 在检查点路径已经分开、对应的用户消息或最终回复确有可展示的分支版本时，才显示步进器。共用前缀只展示一次。连续的 middleware 检查点、流式草稿、工具调用及结果、线性路径上的中断与继续发送均不增加分支计数。分支按首次分叉的检查点排序，单版本隐藏控件。
- Agent Server 的检查点是历史事实源。Desktop 只保留当前会话的展示投影与选中的检查点，已有会话直接读取原历史。Tauri 生命周期、连接鉴权与服务端存储沿用当前实现。

### 切换与继续发送

- 用户消息编辑产生的步进器位于该用户消息下方，回复分叉的步进器位于该回复下方。沿用官方左右箭头和 `n/m` 表达。到达边界时禁用相应箭头，保留键盘操作和可访问名称。
- 默认展示 Runtime 当前路径。切换到另一分支时，使用其已落盘的检查点消息及 UI 数据更新整段对话，包括后续消息、工具活动和运行用时。复用现有 `ChatTranscript` 以及项目已有的 assistant-ui `ReadonlyThreadProvider` 展示方式，历史展示作用域和实时 Composer 分开。历史卡片只读。切回实时路径时恢复实时展示。
- 点击箭头只选择要展示的检查点，不启动 Run。活动运行和待审批期间禁用切换，当前的审批、取消和恢复操作仍绑定真实运行。换会话或重启后默认展示服务端当前路径，再按需恢复可切换分支。
- 用户在旧分支主动发送时，从所选分支的已确认末端检查点接续。通过现有 Composer 的提交与鉴权路径传递官方 LangGraph fork 参数。当前适配器把 `runConfig.custom` 放入 `config.configurable`，可使用与 SDK `forkFrom` 相同的公开 wire 字段 `checkpoint_id`，保持附件、模型选择、联网开关和发送门禁随原入口提交。检查点必须属于当前会话和当前选中路径。历史分支末端不可继续或发送失败时，保留所选分支与输入并提示原因。收到新运行归属确认后切到该分支的实时展示。 [SDK forkFrom 契约](https://reference.langchain.com/javascript/langchain-react/StreamSubmitOptions/forkFrom) · [当前 Agent Server 检查点校验](../../../apps/backend/agent-server/app/security/auth.py)

## 验收

| 场景 | 可观察结果 |
| --- | --- |
| 「你好」编辑为南京天气提问 | 原始与编辑版之间可以双向切换，提问、回复、后续消息和用时一起变更。切换期间无 Run 创建及工具执行，关闭并重开该会话后仍可切换。 |
| Rhino 线性历史 | 成功回复正常保留，步进器隐藏。以有工具调用、中断后继续发送、流式消息替换的线性历史覆盖回归。 |
| 从旧分支继续发送 | 请求指向选中分支的末端检查点，Agent 使用对应上下文，另一分支仍可浏览。验证附件与发送限制经过既有 Composer。 |
| 分页、失败与竞态 | 分支跨历史页仍能识别。读取失败允许重试，换会话后的迟到响应丢弃，运行和审批期间箭头禁用。 |

以真实 assistant-ui Runtime 和可控制的 LangGraph 响应跑 focused 回归，再在 Windows Tauri 验证两个原始场景。原有会话仅用于读取和切换，续发及错误注入使用测试会话。执行仓库要求的 Desktop 类型检查、单测、Lint、格式检查、构建和 E2E。实现后按实际验收结果更新长期架构和状态文档。
