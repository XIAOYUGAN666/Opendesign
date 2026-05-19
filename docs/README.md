# OpenDesign 文档中心

本目录是项目文档单一入口（Single Source of Truth）。

## 1. 先读什么

- 新同学上手：`tutorials/local-web-agent-quickstart.md`
- 项目方向与里程碑：`../specs/003-deep-agent-production/plan.md`
- 当前系统架构：`architecture/overview.md`
- 技术栈：`architecture/tech-stack.md`
- 项目目录结构：`architecture/project-structure.md`
- 技术决策历史：`decisions/`
- 文档治理规则：`DOCS_GOVERNANCE.md`
- Speckit 更新入口：`DOCS_UPDATE_PLAYBOOK.md`

高优先级参考：

- AI 策略：`reference/ai-strategy.md`
- 评测标准：`reference/evaluation-standard.md`
- LangGraph Agent Server API 参考：`reference/api-chat-runtime.md`
- 配置参考：`reference/configuration.md`
- 本地排障：`runbooks/local-runtime-troubleshooting.md`
- 故障处置：`runbooks/incident-provider-unavailable.md`

## 2. 文档分类（Diataxis）

采用 Diataxis 四分法，减少“文档写了但找不到”的问题：

- Tutorial（教程）：面向第一次做某件事的人
- How-to（操作指南）：完成具体任务的步骤
- Reference（参考）：API/配置/错误码等可查表信息
- Explanation（解释）：设计原理与取舍

## 3. OpenDesign 推荐目录约定

- `architecture/`：Explanation（架构原理、模块边界）
- `decisions/`：Explanation（ADR 决策与权衡）
- `runbooks/`：How-to（运维/排障/发布流程）
- `reference/`：Reference（接口、配置、模型策略）
- `tutorials/`：Tutorial（新人学习路径）
- `templates/`：文档模板

> 说明：当前仓库已有文档不强制迁移；新文档按此约定新增，旧文档渐进整理。

## 4. 维护原则

- 代码与文档同 PR 提交。
- 影响行为的改动必须同步更新至少一份文档。
- 每篇核心文档需包含 Owner 与 Last Updated。
- ADR 用于记录“为什么这么做”，不是重复实现细节。
- 前端或后端进入编码前，必须先通过 Docs by LangChain MCP 查询相关官网示例并记录结论。
