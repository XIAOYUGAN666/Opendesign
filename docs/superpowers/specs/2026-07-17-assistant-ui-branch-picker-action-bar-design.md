# OpenDesign assistant-ui BranchPicker 与 ActionBar 官方架构对齐设计

日期：2026-07-17
状态：设计已批准；尚未实施；根因需要通过实施阶段的回归测试最终定位

## 1. 文档权威性与范围

本文定义 OpenDesign Desktop Host 消息分支选择器与消息操作栏的目标行为、官方架构边界、
诊断顺序和验收标准。

事实优先级如下：

1. `docs/PRODUCT_POSITIONING.md` 是产品方向事实源；
2. `docs/architecture/windows-desktop-agent-core-loop.md` 是当前架构事实源；
3. assistant-ui 官方 BranchPicker、ActionBar、Message 和 LangChain Runtime 文档定义框架合同；
4. 当前代码和测试证明本地实际行为；
5. 本文描述已批准的目标设计和计划修改，不是完成声明。

本文只覆盖：

- 用户消息编辑形成的真实分支；
- 助手消息重新生成形成的真实分支；
- 流式运行期间 BranchPicker 与 ActionBar 的可见性和可交互性；
- 用户与助手消息的复制、助手消息的 Markdown 导出；
- ActionBar 的自动隐藏、浮动、按钮顺序、可访问性和 Footer 布局；
- `useStreamRuntime`、消息身份和 assistant-ui `MessageRepository` 之间的协调；
- 对应的 Desktop Host 测试和文档更新。

本文不建立自定义消息协议、分支仓库、前端 Agent 状态机或 LangGraph 分支 API。

## 2. 摘要与决策

OpenDesign 继续采用 assistant-ui 官方消息架构：

```text
@langchain/react useStream
  -> @assistant-ui/react-langchain useStreamRuntime
  -> assistant-ui MessageRepository
  -> MessagePrimitive.Root
       -> ActionBarPrimitive
       -> BranchPickerPrimitive
```

核心决策：

1. `MessageRepository` 是唯一分支事实源；Desktop Host 不保存或推导第二份“真实分支”状态；
2. `BranchPickerPrimitive.Root` 继续使用 `hideWhenSingleBranch`；
3. 一个真实分支时，用户和助手消息都不得显示分支选择器；
4. 存在真实历史分支时，流式运行期间继续显示 BranchPicker，但所有切换按钮禁用；
5. ActionBar 在流式运行期间通过官方 `hideWhenRunning` 隐藏；
6. 普通流式回答不得因为乐观占位消息或消息 ID 协调产生幽灵兄弟分支；
7. 不使用 CSS、`AuiIf` 或自定义计数掩盖错误的 `branchCount`；
8. 实施先建立可失败的官方 runtime 集成测试，再依据证据决定修复依赖组合、消息身份来源或
   上游框架问题；
9. Assistant ActionBar 直接显示复制、重新生成、导出 Markdown，User ActionBar 直接显示复制、
   编辑，不使用 More 菜单；
10. 两类消息都使用 `hideWhenRunning`、`autohide="not-last"` 和
    `autohideFloat="always"`；
11. Footer 固定为 ActionBar 在前、BranchPicker 在后，并保留稳定的 ActionBar 布局插槽，避免
    真实 BranchPicker 在悬停前后发生位置跳动；
12. ActionBar 的动作、复制成功状态和可用性全部由 assistant-ui primitive/runtime 管理，本地只
    负责组合、图标、可访问名称和样式。

## 3. 当前事实与问题定义

### 3.1 当前已经采用的官方能力

`apps/desktop-host/src/assistant/RuntimeProvider.tsx` 当前直接使用：

```tsx
useStreamRuntime({
  apiUrl,
  assistantId,
  onThreadId,
  unstable_threadListAdapter,
})
```

Desktop Host 没有自定义模型流协议或自定义 assistant-ui runtime。

`apps/desktop-host/src/components/assistant-ui/thread.tsx` 当前已经满足以下结构条件：

- BranchPicker 位于 `MessagePrimitive.Root` 内；
- `BranchPickerPrimitive.Root` 已传入 `hideWhenSingleBranch`；
- 用户和助手 ActionBar 已使用 `hideWhenRunning` 与 `autohide="not-last"`；
- 复制、重新生成、编辑和导出已采用相应 ActionBar primitive。

当前组合仍有以下待对齐项：

- Assistant Footer 当前把 BranchPicker 放在 ActionBar 前面；
- Assistant 导出位于 More 菜单中，不是直接按钮；
- User 编辑 ActionBar 使用气泡左侧绝对定位，不在统一 Footer 中；
- User ActionBar 缺少复制按钮；
- 两类 ActionBar 都没有显式采用已批准的 `autohideFloat="always"`；
- ActionBar 隐藏时没有稳定插槽，真实 BranchPicker 可能随悬停发生横向位移。

因此，单纯再增加一层“分支数大于 1 才显示”的本地条件不会改变事实源：
`hideWhenSingleBranch` 本身已经按 `message.branchCount >= 2` 判断是否渲染。

### 3.2 用户可见异常

当前观察到：在没有明确执行编辑或重新生成的流式响应中，界面仍可能显示 `2/2`。截图中的
BranchPicker 与空助手流式指示同时出现。

这说明渲染时 assistant-ui message scope 报告的 `branchCount` 大于 1。异常不首先指向
BranchPicker 的布局或隐藏属性，而指向进入 `MessageRepository` 的消息树。

### 3.3 已确认的框架行为

当前已安装的 assistant-ui core 包含官方乐观消息回收逻辑：当 head 从客户端乐观占位消息移动到
服务器消息时，会删除离开当前 head 分支的 `metadata.isOptimistic` 消息，避免留下 phantom
sibling。

官方 BranchPicker 按以下合同工作：

- `branchCount < 2` 时，`hideWhenSingleBranch` 不渲染 Root；
- Previous/Next 在首尾分支按边界禁用；
- Thread 正在运行且 runtime 不支持 `switchBranchDuringRun` 时，Previous/Next 禁用；
- BranchPicker 不负责判断兄弟消息是否“业务上真实”，它信任 runtime 的消息树。

对当前安装版本与 2026-07-17 可取得的最新补丁版本进行源码对比，没有发现 BranchPicker、
ActionBar 或 `useStreamRuntime` 中能够直接修复该现象的差异。因此依赖升级只能在回归测试证明有效
后采用，不能作为无证据的默认修复。

### 3.4 尚待验证的根因

实施前不能把以下任一假设描述为已确认根因：

1. 同一普通流式回答的非乐观助手消息 ID 在不同快照之间发生变化，旧消息因此被保留为真实兄弟；
2. 从有分支的线程切换到新线程时，旧线程的 repository 状态泄漏；
3. 消息 ID 稳定且线程隔离正确，但当前 assistant-ui 官方 runtime 仍错误保留了兄弟节点；
4. 实际存在由编辑、重新生成或 checkpoint fork 产生的真实分支，但 UI 场景没有清楚表达来源。

正式修复位置必须由第 8 节的测试和诊断证据决定。

## 4. 官方职责边界

```mermaid
flowchart LR
    A["LangGraph Agent Server<br/>官方 messages 状态与稳定消息身份"] --> B["@langchain/react<br/>useStream"]
    B --> C["@assistant-ui/react-langchain<br/>useStreamRuntime"]
    C --> D["assistant-ui MessageRepository<br/>唯一分支事实源"]
    D --> E["MessagePrimitive.Root"]
    E --> F["BranchPickerPrimitive<br/>显示、计数与切换"]
    E --> G["ActionBarPrimitive<br/>复制、编辑、重新生成与导出"]
```

### 4.1 Agent Server 与 LangGraph

- 继续只导出官方 Deep Agents/LangGraph `agent`；
- 消息和 checkpoint 使用 LangGraph/LangChain 官方结构；
- 不为 BranchPicker 增加后端 UI manifest、branch payload 或私有分支协议；
- 如果证据表明普通流式回答的消息身份不稳定，先检查官方模型、LangGraph 和前端 adapter 的兼容
  路径，不在 Agent Server 编写面向 UI 的任意 ID 映射器。

### 4.2 assistant-ui LangChain Runtime

- `useStreamRuntime` 继续是唯一流式 runtime；
- 官方 external store runtime 负责乐观助手占位消息；
- 官方 `MessageRepository` 负责消息树、head、兄弟分支和分支切换；
- Desktop Host 不读取 repository 私有字段，不复制其算法，也不 patch `node_modules`。

### 4.3 Desktop Host 消息组件

- `MessagePrimitive.Root` 提供当前消息 scope；
- BranchPicker 只消费官方 `branchNumber`、`branchCount` 和 `switchToBranch`；
- ActionBar 只消费官方 copy、edit、reload、export Markdown 等 action；
- 本地组件只负责 primitive 组合、可访问名称和样式。

## 5. 消息与分支身份合同

### 5.1 普通流式回答

普通响应的逻辑序列为：

```text
用户消息 u1
  -> 助手乐观占位 optimistic
  -> 助手真实消息 a1
  -> a1 内容持续更新
  -> a1 完成
```

允许乐观占位消息的 ID 与 `a1` 不同。占位消息必须带有 `metadata.isOptimistic`，并由官方 runtime
在真实消息到达时回收。

从第一份非乐观助手消息出现开始，同一逻辑回答的消息 ID 必须在后续流式快照和完成状态中保持
稳定。内容、状态、tool call 和 reasoning 可以增量变化，但不能通过创建新的非乐观兄弟消息表达
同一回答的更新。

### 5.2 真实分支

以下用户动作可以产生新的真实消息 ID 和兄弟分支：

- 编辑历史用户消息并提交；
- 重新生成历史或当前助手回答；
- 由上述动作通过官方 checkpoint fork 形成的新路径。

真实分支必须保留；不得因流式运行、head 移动或 UI 隐藏规则被删除。

### 5.3 禁止的普通流式形态

如果 `a1` 和 `a2` 是同一次普通回答的不同快照，则以下结构无效：

```text
u1 -> a1
u1 -> a2
```

`MessageRepository` 会合理地把它解释为两个真实兄弟分支。UI 层无法在不复制业务状态的情况下
安全判断 `a1` 与 `a2` 是否同一次回答，因此不得在 BranchPicker 中过滤它们。

## 6. UI 组件设计

### 6.1 BranchPicker

用户消息与助手消息共用现有 `BranchPicker` 组件：

```tsx
<BranchPickerPrimitive.Root hideWhenSingleBranch>
  <BranchPickerPrimitive.Previous />
  <BranchPickerPrimitive.Number />
  <BranchPickerPrimitive.Count />
  <BranchPickerPrimitive.Next />
</BranchPickerPrimitive.Root>
```

具体图标、间距和 tooltip 可以保持本地样式，但不得：

- 增加本地 `branchCount` state；
- 根据 `thread.isRunning` 隐藏整个 BranchPicker；
- 使用 CSS 隐藏 `1/1` 或 `2/2` 作为数据问题的修复；
- 直接调用未公开的 repository API；
- 在 `MessagePrimitive.Root` 外渲染 BranchPicker。

### 6.2 共用 ActionBar 状态合同

Assistant 与 User ActionBar 都使用同一组 Root 属性：

```tsx
<ActionBarPrimitive.Root
  hideWhenRunning
  autohide="not-last"
  autohideFloat="always"
>
  ...
</ActionBarPrimitive.Root>
```

这些属性完全交由官方 primitive 解释：

- 最后一条空闲消息的 ActionBar 保持可见；
- 历史消息的 ActionBar 在未悬停时隐藏；
- 历史消息悬停后以官方 `data-floating` 状态显示；
- Thread 运行期间 ActionBar 整体隐藏；
- ActionBar 的显隐不修改消息、分支或 Thread 状态。

`autohideFloat="always"` 是本设计明确选择的官方支持模式。它取代旧设计中的
`autohideFloat="single-branch"`，使单分支和多分支历史消息都采用一致的浮动反馈。

### 6.3 Assistant ActionBar

Assistant 消息直接显示三个官方动作，顺序固定为：

```text
[复制] [重新生成] [导出 Markdown]
```

对应 primitive：

```tsx
<ActionBarPrimitive.Copy copiedDuration={2000} />
<ActionBarPrimitive.Reload />
<ActionBarPrimitive.ExportMarkdown />
```

- Copy 由官方动作复制当前消息的可复制文本；成功后使用官方 copied 状态将 Clipboard 图标切换为
  Check，2 秒后恢复；
- Reload 由官方 runtime 重新生成回答，并在适用时形成真实助手消息分支；
- ExportMarkdown 直接使用官方默认 Markdown 下载行为和默认文件名；
- 移除 More 触发器和仅为导出存在的菜单，不为导出编写自定义 `onExport`；
- 不给 Reload、Copy 或 ExportMarkdown 编写自定义 `onClick`、本地 pending 状态或可用性判断。

允许使用 `AuiIf` 或 primitive 暴露的 `data-copied` 仅切换复制成功图标；该条件是纯展示逻辑，
不得参与分支、动作可用性或业务状态判断。

### 6.4 User ActionBar

User 消息直接显示两个官方动作，顺序固定为：

```text
[复制] [编辑]
```

对应 primitive：

```tsx
<ActionBarPrimitive.Copy copiedDuration={2000} />
<ActionBarPrimitive.Edit />
```

- User Copy 与 Assistant Copy 使用相同的官方复制及 copied 状态合同；
- Edit 由官方 primitive 进入现有 `EditComposer`，不维护本地编辑状态；
- User ActionBar 从消息气泡左侧的绝对定位移入统一 Footer；
- 不给 Copy 或 Edit 编写自定义 `onClick`、本地 pending 状态或可用性判断。

### 6.5 Footer 组合与顺序

两类消息使用相同的两插槽 Footer 结构：

```tsx
<MessageFooter>
  <ActionBarSlot>{/* role-specific ActionBar */}</ActionBarSlot>
  <BranchPickerSlot>
    <BranchPicker />
  </BranchPickerSlot>
</MessageFooter>
```

最终视觉顺序为：

```text
Assistant: [复制] [重新生成] [导出 Markdown] [BranchPicker]
User:      [复制] [编辑]                    [BranchPicker]
```

布局规则：

- ActionBar 必须在 BranchPicker 前面；
- Assistant Footer 按消息正文方向左对齐，User Footer 按气泡方向右对齐，但两者内部仍保持上述
  从左到右顺序；
- ActionBar 插槽在 primitive 自动隐藏时保留该角色对应的稳定水平锚点，避免真实 BranchPicker 在
  悬停前后横向跳动；该插槽只是布局结构，不读取或复制 runtime 状态；
- BranchPicker 插槽不得保留伪造的计数或占位 picker；`hideWhenSingleBranch` 隐藏后不显示任何
  分支 UI；
- ActionBar 运行中隐藏时，真实多分支 BranchPicker 仍保持显示，其切换按钮由官方 runtime 禁用；
- BranchPicker 与 ActionBar 始终位于对应的 `MessagePrimitive.Root` 内。

### 6.6 视觉与可访问性

本地只设计按钮，不接管动作：

- 默认按钮点击区域为 `28 × 28px`，图标为 `16px`；
- 普通状态使用透明 ghost 按钮，hover/active 使用现有主题 token 的浅色反馈；
- `data-floating` 状态使用半透明背景、细边框、圆角、轻阴影和 backdrop blur；
- 浮动出现使用约 `150–200ms` 的淡入与轻微上移动画，并遵守
  `prefers-reduced-motion`；
- 复制成功使用 Check 图标表达，不另加永久状态或第二套计时器；
- 每个按钮继续通过 Tooltip 和屏幕阅读器文本提供可访问名称：`复制`、`重新生成`、
  `导出 Markdown`、`编辑`；
- 保留可见的键盘焦点环，不使用视觉样式覆盖 primitive 提供的真实 `disabled` 属性；
- 布局使用逻辑方向属性，避免把左右方向写成与文本方向绑定的动作语义。

### 6.7 动作可用性与异常边界

动作状态和可用性由官方 primitive/runtime 负责：

- 无可复制文本或 Assistant 仍在运行时，Copy 由 primitive 禁用；
- Thread 运行或当前消息角色不是 Assistant 时，Reload 由 primitive 禁用；
- 消息已经处于编辑状态时，Edit 由 primitive 禁用；
- 无可导出文本或 Assistant 仍在运行时，ExportMarkdown 由 primitive 禁用或不执行；
- Root 的 `hideWhenRunning` 是运行期间的最终可见性规则，不叠加本地 running 条件。

第一版不新增自定义 toast、动作状态机或失败重试。复制失败时不得显示成功图标，也不得改用自研
Clipboard 实现；导出继续采用官方浏览器下载路径。如果 Tauri WebView 的实际测试证明官方动作存在
兼容性问题，应单独记录最小复现并优先采用官方兼容路径，不在本设计中预置替代实现。

## 7. 行为矩阵

| 真实分支数 | Thread 状态 | BranchPicker | 切换按钮 | ActionBar |
| --- | --- | --- | --- | --- |
| 1 | 空闲 | 不渲染 | 不存在 | 最后一条常显；历史消息悬停时浮动显示 |
| 1 | 流式运行 | 不渲染 | 不存在 | `hideWhenRunning` 隐藏 |
| 大于等于 2 | 空闲 | 显示 | 可用；首尾按钮按边界禁用 | 最后一条常显；历史消息悬停时浮动显示 |
| 大于等于 2 | 流式运行 | 保持显示 | 全部禁用 | 隐藏 |

该矩阵同时适用于用户消息分支和助手消息分支。Thread 正在运行时，即使当前正在生成的是助手
消息，历史用户消息的分支切换按钮也必须禁用，避免在 run 期间改变可见 head。

## 8. 诊断与修复决策树

实施必须遵循以下顺序。

### 8.1 建立红色回归测试

使用真实 `useStreamRuntime` 与可控的 `@langchain/react useStream` 测试替身，复现普通流式序列并
读取 assistant-ui 的公开 message state。测试不得只 mock BranchPicker 或手工填入期望的
`branchCount`。

同步记录每个快照的：

- Thread ID；
- `isLoading` / `isRunning`；
- LangChain message ID、类型和顺序；
- assistant-ui message ID、`metadata.isOptimistic`、`branchNumber` 和 `branchCount`。

诊断记录只属于测试输出或临时本地调试，不增加永久生产日志和用户数据采集。

### 8.2 判断消息身份

若同一普通回答的非乐观消息 ID 变化：

1. 检查 `@langchain/react`、`@assistant-ui/react-langchain`、`@assistant-ui/react` 与 core 的版本组合；
2. 使用官方支持的组合重跑同一回归测试；
3. 如果官方最新组合修复，则整体升级并锁定依赖与回归测试；
4. 如果最新组合仍失败，制作最小上游复现；
5. 不在 Desktop Host 添加基于数组位置、内容或时间的消息 ID 重写。

### 8.3 判断 repository 协调

若 LangChain 非乐观消息 ID 稳定，但 assistant-ui `branchCount` 仍从 1 变为 2：

1. 确认没有 edit、reload 或 checkpoint fork；
2. 使用最小官方 runtime 测试复现；
3. 采用经过该测试验证的官方修复版本，或向 assistant-ui 提交最小复现；
4. 不复制或 fork `MessageRepository`。

### 8.4 判断线程隔离

若异常只发生在创建新线程或线程切换后：

1. 证明前后 Thread ID 与 `externalId`；
2. 验证官方 remote thread runtime 是否为新线程提供独立消息仓库状态；
3. 检查本地 thread list adapter 只管理列表元数据和 LangGraph thread identity，没有复用旧消息；
4. 修复官方 adapter 接线或生命周期，不在 BranchPicker 中清空计数。

### 8.5 UI 组合检查

只有公开 runtime state 的 `branchCount` 已为 1，而 DOM 仍显示 picker 时，才检查：

- BranchPicker 是否位于错误的 Message scope；
- `hideWhenSingleBranch` 是否被 props 覆盖；
- 是否存在重复 footer 或脱离 Root 的 picker；
- 构建缓存是否使用旧组件代码。

## 9. 测试设计

实现采用 TDD，先写失败测试，再修改生产代码或依赖。

### 9.1 Runtime 集成测试

至少覆盖：

1. **首次发送、只有用户消息**：Thread 进入 running，官方创建空助手乐观占位；该消息
   `branchCount == 1`。
2. **首个助手快照到达**：真实 `a1` 替换占位消息；占位消息不再是兄弟节点，`branchCount == 1`。
3. **同 ID 流式更新**：`a1` 内容连续更新并完成；所有快照 `branchCount == 1`。
4. **普通流错误 ID 更换的诊断用例**：先出现非乐观 `a1`，后出现同一回答的 `a2`；测试证明
   repository 会将其解释为两个分支，从而锁定消息身份合同。
5. **真实助手 reload**：从 `a1` 重新生成 `a2`；两者作为真实兄弟保留。
6. **真实用户 edit**：原用户消息与编辑后消息形成真实兄弟分支。
7. **取消和异常**：空乐观占位被清理，不留下 sibling；错误消息不凭空增加分支。
8. **线程隔离**：从有真实分支的线程切换或创建新线程，新线程不继承旧 `branchCount`。

### 9.2 Primitive/DOM 集成测试

在 `MessagePrimitive.Root` 和官方 runtime provider 下验证：

1. 单分支空闲不渲染 BranchPicker；
2. 单分支 running 不渲染 BranchPicker，ActionBar 隐藏；
3. 多分支空闲显示正确的 `Number / Count`；
4. 多分支 running 继续显示计数，但 Previous/Next 具有真实 `disabled` 语义；
5. run 完成后可用方向按钮恢复；
6. 用户消息和助手消息行为一致；
7. Assistant 直接显示复制、重新生成、导出 Markdown，DOM 中不存在 More 触发器；
8. User 直接显示复制、编辑，复制排在编辑之前；
9. 两类 Footer 的 DOM 与视觉顺序都是 ActionBar 在前、BranchPicker 在后；
10. 最后一条空闲消息的 ActionBar 常显，历史消息未悬停时隐藏；
11. 历史消息悬停后 ActionBar 重新出现，并具有官方 `data-floating` 状态；
12. `autohideFloat="always"` 和稳定 ActionBar 插槽不造成真实 BranchPicker 横向跳动；
13. Copy 写入对应消息文本，成功状态显示 Check，并在 2 秒后恢复；User 与 Assistant 都覆盖；
14. Reload 调用官方 runtime，并由第 9.1 节的测试证明产生真实助手分支；
15. Edit 进入现有 EditComposer，并覆盖取消与提交；
16. ExportMarkdown 通过官方默认行为导出 `text/markdown` 内容；
17. 没有文本或动作不可用时，primitive 暴露真实 `disabled` 或官方无操作语义；
18. 实现没有为 Copy、Reload、Edit、ExportMarkdown 添加本地 React 状态或自定义 `onClick`。

测试应优先查询 role、accessible name、`disabled` 和消息 scope，不依赖脆弱的 Tailwind class 全量
快照。

### 9.3 本地主线验证

实施完成后至少执行：

```powershell
cd apps\desktop-host
npm test
npm run build
```

并运行一次连接本地 Agent Server 的桌面行为验收：

1. 新建空线程并发送普通消息；
2. 观察从空占位到首 token 再到完成的全过程；
3. 确认全过程没有分支选择器；
4. 执行一次重新生成，确认出现真实 `1/2` 或 `2/2`；
5. 在重新生成期间确认 picker 可见且切换按钮禁用；
6. 完成后确认可切换真实分支；
7. 编辑一次用户消息并重复相同行为；
8. 分别复制一条 User 和 Assistant 消息，确认成功反馈与文本正确；
9. 导出一条 Assistant 消息，确认下载 Markdown 内容正确；
10. 悬停历史 User/Assistant 消息，确认 ActionBar 浮动出现且 BranchPicker 不跳动；
11. 新建另一线程，确认不继承分支计数。

若本地 Agent Server 或模型凭据不可用，必须记录阻塞条件，不能把 mocked tests 描述为真实 E2E。

## 10. 异常与边界行为

- **首 token 前取消**：删除空乐观助手消息；不得留下 BranchPicker。
- **部分内容后取消**：保留官方 runtime 决定保留的部分回答，但不得额外产生兄弟消息。
- **模型或网络错误**：显示现有 `MessagePrimitive.Error`；分支数只反映真实兄弟消息。
- **工具调用和 reasoning**：它们是助手消息 parts，不是新消息分支；part 更新不得改变消息 ID。
- **HITL interrupt/resume**：继续同一 run 和消息身份；不得因为 resume 产生 UI 分支，除非官方
  checkpoint fork 明确创建了新路径。
- **历史 hydration**：只渲染官方 runtime 恢复的分支；本文不新增本地持久化。
- **依赖缺陷**：不得 patch `node_modules`；使用官方发行版或上游最小复现。

## 11. 计划修改范围

允许的生产改动：

- `apps/desktop-host/src/components/assistant-ui/thread.tsx`
  - 对齐官方 BranchPicker/ActionBar footer 组合；
  - Assistant Footer 调整为 Copy、Reload、ExportMarkdown、BranchPicker；
  - User Footer 调整为 Copy、Edit、BranchPicker，并移除 Edit 的气泡侧绝对定位；
  - 移除 Assistant More 菜单和对应的菜单导出结构；
  - 两类 ActionBar 增加 `autohideFloat="always"`；
  - 增加稳定的 ActionBar/BranchPicker 两插槽 Footer 布局和已批准的视觉状态；
  - 仅在测试证明存在本地 scope/重复渲染问题时进行对应 primitive 组合修复。
- assistant-ui / LangChain 前端依赖声明与 lockfile
  - 只有官方版本组合通过回归测试时才更新。
- Agent Server 官方依赖或参数接线
  - 只有证据证明问题来自现有官方组件兼容组合时才修改；不得新增 UI 协议或 ID 映射框架。

计划新增或扩展的测试：

- Desktop Host runtime 分支协调集成测试；
- 用户/助手消息 footer 的 BranchPicker 与 ActionBar DOM 行为测试；
- 新线程隔离回归测试。

实现完成后，根据实际改动同步：

- `docs/current-architecture.md` 或对应 Desktop Host 架构说明；
- `docs/architecture/windows-desktop-agent-core-loop.md`；
- `docs/DEVELOPMENT_TESTING.md`。

文档必须区分 mocked runtime 测试、构建验证和真实本地 Agent Server 行为验收。

## 12. 明确禁止与非目标

禁止：

- 自定义 Branch Store、Branch Context、Redux/Zustand 分支状态；
- 自定义 `branchCount` 或基于消息内容猜测分支；
- 流式期间隐藏所有 BranchPicker；
- 为避免 `2/2` 删除真实历史分支；
- 在 Tauri 或 Agent Server 中增加 BranchPicker 专用协议；
- 自定义 SSE 解析或第二条流连接；
- patch、复制或 fork assistant-ui `MessageRepository`；
- 为 Copy、Reload、Edit 或 ExportMarkdown 建立本地动作状态机或替代官方 handler；
- 使用自研 Clipboard、重新生成、编辑或 Markdown 导出实现替代可用的官方 primitive；
- 无回归证据的依赖升级。

非目标：

- 设计新的线程历史持久化系统；
- 改变 LangGraph checkpoint 语义；
- 支持运行中切换分支；
- 新增分支命名、比较、合并或删除产品功能；
- 改变消息正文、reasoning、tool UI 或 composer 设计。

## 13. 验收标准

1. 普通单分支对话在空占位、首 token、持续流式和完成阶段都不显示 `1/1` 或 `2/2`。
2. 只有明确编辑用户消息、重新生成助手回答或对应官方 fork 后才显示 BranchPicker。
3. 真实分支在 Thread 运行期间保持可见。
4. 运行期间所有真实分支切换按钮禁用；运行完成后按首尾位置恢复可用按钮。
5. 用户消息和助手消息遵守同一分支可见性与禁用合同。
6. Assistant 直接显示复制、重新生成、导出 Markdown；User 直接显示复制、编辑；不存在 More 菜单。
7. 两类 Footer 都按 ActionBar、BranchPicker 排序；ActionBar 显隐不导致真实 BranchPicker 横向跳动。
8. ActionBar 在运行期间隐藏，历史消息悬停时按官方 `autohideFloat="always"` 浮动显示。
9. User 与 Assistant 复制都使用官方 copied 状态；Reload、Edit 和 ExportMarkdown 都使用官方动作与
   可用性状态，没有自定义 `onClick` 或本地动作状态机。
10. 取消、错误、interrupt/resume 和新线程切换不产生幽灵分支。
11. `useStreamRuntime` 和 assistant-ui `MessageRepository` 仍是唯一 runtime 与分支事实源。
12. 不存在自定义分支状态、私有协议、第二条流连接或 `node_modules` patch。
13. `npm test` 与 `npm run build` 通过；真实桌面验收已执行，或明确记录不可执行的外部阻塞。

## 14. 官方参考

- assistant-ui BranchPicker：
  <https://www.assistant-ui.com/docs/primitives/branch-picker>
- assistant-ui ActionBar：
  <https://www.assistant-ui.com/docs/primitives/action-bar>
- assistant-ui Message：
  <https://www.assistant-ui.com/docs/primitives/message>
- assistant-ui LangChain Runtime：
  <https://www.assistant-ui.com/docs/runtimes/langchain>
- assistant-ui Thread UI：
  <https://www.assistant-ui.com/docs/ui/thread>
