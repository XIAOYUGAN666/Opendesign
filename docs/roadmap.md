# 路线图

路线图描述预期结果及其验收证据，不会把目标状态写成当前产品状态。

## 现在

### 由 Desktop 管理的本地运行时

**缺口：**工作台连接的是独立启动的 Agent Server；现有 lifecycle control plane 尚未接入当前用户路径。关闭、恢复和运行时就绪尚未形成完整产品闭环。

**完成证据：**用户可从一个受支持的 Desktop 路径启动、观察、恢复和停止已批准的本地 runtime unit；process state 由所属 runtime 提供，失败保留可归属性，应用退出不遗留未管理 child process。

### 可验证的 RFEM 参考垂直领域

**缺口：**RFEM adapter 有 contract 与失败路径测试，但尚无完整“意图到后置条件”的可重复真实软件证据。

**完成证据：**存在有文档、可重复的场景：从用户意图出发，检查 live model，取得必要 approval，执行 RFEM 操作，重新查询权威状态，并记录已验证的工程后置条件与失败恢复行为。

### 可信的完整验证

**缺口：**规范 unit check 分散在各 runtime unit 中，最近一次完整 Tauri test run 未通过。

**完成证据：**有统一的验证入口准确报告所有必需检查；受支持环境中的自动化 suite 均干净完成；环境依赖的 end-to-end 证据与 mock 或 contract test 明确分开。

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
