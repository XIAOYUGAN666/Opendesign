# 路线图

路线图描述预期结果及其验收证据，不会把目标状态写成当前产品状态。

## 现在

### 由 Desktop 管理的本地运行时

**当前基线与缺口：**Tauri 已接通开发态 Agent/API 启动、readiness、retry 与退出清理，Frontend 只观察 lifecycle。生产 runtime artifact、安装后运行、任意硬杀后的持久化及各真实工程软件路径仍需独立验收，见[当前状态](status.md)。

**完成证据：**用户可从一个受支持的 Desktop 路径启动、观察、恢复和停止已批准的本地 runtime unit；process state 由所属 runtime 提供，失败保留可归属性，应用退出不遗留未管理 child process。

### 可验证的 RFEM 参考垂直领域

**缺口：**RFEM adapter 有 contract 与失败路径测试，但尚无完整“意图到后置条件”的可重复真实软件证据。

**完成证据：**存在有文档、可重复的场景：从用户意图出发，检查 live model，取得必要 approval，执行 RFEM 操作，重新查询权威状态，并记录已验证的工程后置条件与失败恢复行为。

### 可信的完整验证

**缺口：**规范 unit check 分散在各 runtime unit 中，最近一次完整 Tauri test run 未通过。

**完成证据：**有统一的验证入口准确报告所有必需检查；受支持环境中的自动化 suite 均干净完成；环境依赖的 end-to-end 证据与 mock 或 contract test 明确分开。

### Desktop 前端设计与工程改进

本节是建议的实施顺序，职责为 Desktop Frontend 与 documentation/testing；不增加 runtime unit，也不代表界面改造已完成。2026-10-07 文档复核已校正入口、重复指南和部分过时主张；本轮没有修改界面代码或重新执行 runtime 验收。

现有 Next static export、shadcn/Base UI、assistant-ui 和 Tauri 边界适合继续迭代。推荐按完整使用流程渐进改进：比一次重新设计全部页面更容易评审和回归，也能同时解决视觉与行为；只做性能修补则无法解决状态反馈和文档矛盾。Vercel 的优化顺序与 Build Web Apps 的设计/截图工作流已筛选进[工程规范](../apps/desktop/docs/frontend-engineering.md#官方技能的适用边界)与[设计系统](../apps/desktop/docs/design-system.md#设计到实现的工作流)。

| 顺序                         | 交付结果                                                             | owning paths 与范围                                                                          | 进入下一步的证据                                                                                     |
| ---------------------------- | -------------------------------------------------------------------- | -------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------- |
| 1. 校准基线                  | 一个可信的文档入口，以及现有界面/测试/性能基线                       | Desktop 文档、`src/app/layout.tsx`、`components.json`、既有 `tests/e2e/` 与根 testing/status | 文档门禁；后续独立记录 production 页面截图、基准数据和现有失败。已有历史 lint/E2E 失败不能写成新通过 |
| 2. 打通对话主流程            | 从选择项目、发送、工具活动、审批到失败重试，用户知道当前状态和下一步 | `features/chat/components/`、`components/assistant-ui/`、`MyAssistant.tsx` 及就近测试                 | 主/编辑输入与 IME、切换/刷新、审批单提交、失败出口和窄窗口验收；按 native checklist 检查原生边界     |
| 3. 统一知识库与插件/技能体验 | 同一视觉系统下的 catalog/detail、长任务进度与恢复体验                | `features/knowledge/components/`、`features/plugins/components/` 及已有 hooks/clients                          | 目录/无结果/加载/错误、安装与启用分离、navigation 后长任务、旧响应隔离；真实状态与 fixture 分开      |
| 4. 根据测量优化              | 页面加载、输入和滚动的瓶颈有修复与对比证据                           | 拥有瓶颈的 product component/hook/import，不新增全局 runtime/store                           | 同设备/数据/production build 的前后 profiling；必要的分页/按需加载/订阅优化通过原交互回归            |
| 5. 收口交付                  | 改进后的界面、行为和证据一致，限制可追溯                             | 受影响 owner、Desktop 全量门禁、Windows WebView、长期文档                                    | 实际全量结果、同尺寸截图比对、native 结果与未验项；目标与当前状态没有混写                            |

第 2 步从一个小而完整的入口开始：项目与会话编辑。当前 `features/workspaces/components/workspace-thread-tree.tsx` 的会话重命名/删除失败会保留 Dialog，但 catch 不提供行内错误；先补安全的失败反馈和重试路径，再按同一状态规则处理 Composer、审批和工具活动。复用现有 owner 和契约，不借此改变删除、绑定或权限语义。实现前补充 owner 的 focused 行为测试，并在既有 `workspace-editing.spec.ts` 的相关路径增加适用的失败场景；需要 Thread-specific fixture 时只扩展测试 owner，不加入生产 seam。

每轮只改一个可描述的用户流程，先给出完整状态与设计基准，再实现并验证。若自动化基线失败，先判断并记录既有/新引入失败，修复受影响路径后再进入下一轮；性能优化不能以牺牲输入、键盘和审批一致性换取数字。预算按实测瓶颈设定，不预先承诺完成日期或未经测量的性能数值。

本路线不扩大当前产品范围。真实产物 preview、Settings、生产 installer 与崩溃持久化分别需要所属 owner 的 contract 和独立规划；当前缺口仍由 [status](status.md) 记录。验收方法见[前端视觉与交互验收](development/testing.md#前端视觉与交互验收)。

## 接下来

### 第二个工程垂直领域

**缺口：**RFEM 是唯一真实工程软件垂直领域，尚未证明可跨领域复用。

**完成证据：**另一个实质不同的工程 workflow 复用工作台的意图、审查、执行、恢复和验证模型，同时将领域 contract 与权威状态保留在自己的 adapter 边界内。

### 不依赖开发工作区的 Windows 发行版

**缺口：**当前本地 process 依赖仓库环境和路径，Desktop package 不包含也不管理 production runtime artifact。

**完成证据：**干净的受支持 Windows 安装能在没有源码 checkout 或开发者手工环境的情况下安装、启动、更新、诊断和移除工作台及其已批准本地 runtime。

### 带明确数据边界的持久工程上下文

**缺口：**持久项目 context 尚无已批准的 ownership、lifecycle、privacy、retention 或 deletion contract。

**完成证据：**有已接受的边界决策，明确权威来源、所有权、访问、保留、导出和删除语义；在将持久 context 表述为可用前，恢复与 privacy 行为已验证。

## 以后

### 更广的工程领域覆盖

**缺口：**通用工作台模型只在已完成的参考领域中验证。

**完成证据：**新增垂直领域来自已验证的用户需求，并证明可复用而不削弱领域特有 contract、审查或验证。

### 基于已验证 workflow 的协作

**缺口：**当前产品聚焦个人本地工作，尚无有证据支撑的 collaboration contract。

**完成证据：**已验证 workflow 定义谁可审查、恢复、共享和验收工作，并具备可归属的操作、边界与验证证据。
