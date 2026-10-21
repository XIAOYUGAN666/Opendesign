# 文档治理

最后复核：2026-08-28

## 目的

OpenDesign 采用适合个人开发者的 Docs-as-Code：文档必须帮助人和 Codex 快速找到产品意图、当前事实、目标约束、操作方法和长期决策，同时避免实现流水账、重复 schema 与无责任的历史堆积。

本页保存旧项目准则中 SSOT、Diátaxis、Co-location、Docs-as-Code 和 generated reference 的设计思想，并明确哪些团队化做法不适用于当前个人项目。

## 事实源阶梯

| 内容 | 权威来源 | 证据规则 |
| --- | --- | --- |
| 产品为何存在、服务谁、非目标 | docs/product.md | 产品方向，不证明代码已实现 |
| 当前能力成熟度 | docs/status.md | 必须链接 code/config/test |
| 当前 runtime boundary | docs/architecture/overview.md 与 module architecture | 必须符合当前 code/config/test |
| 最终完全体 | docs/architecture/target-architecture.md 与 target-api-server.md | 明确标为目标，不冒充当前事实 |
| 长期架构决策 | docs/architecture/adr/ | 说明 context、decision、consequence、status |
| setup/test/troubleshooting | docs/development/ | 命令必须可执行，限制必须如实记录 |
| 模块事实和工程解释 | 最近的 apps/**/docs | 代码就近，不堆入根 docs |
| 自动执行规则 | 根和嵌套 AGENTS.md | 只放当前作用域必须执行的 hard rule 与读取触发条件 |
| 历史任务 | Git history | 不以 archive 目录或永久计划堆积 |

Product、target architecture 和 roadmap 描述方向；只有 code、configuration 与新近执行的 test 可以证明实现状态。Spec/Plan 是临时工作记录，完成后其稳定结论必须进入上述长期事实源。

## Diátaxis 内容类型

- Tutorial：学习导向，帮助首次完成一个完整路径。
- How-to Guide：问题导向，提供特定操作步骤。
- Reference：信息导向，精确记录 command、contract 或 status。
- Explanation：理解导向，解释产品、架构和决策。

一篇文档应有一个主类型。setup 可包含最短 Tutorial；testing/troubleshooting 是 How-to/Reference；status 是 Reference；product、architecture 与 ADR 是 Explanation。不要把任务日志塞进这些文档。

## Co-location

- 全仓产品、跨 runtime architecture、ADR 与开发入口位于 docs/。
- Desktop 私有说明位于 apps/desktop/docs/。
- Agent Server 私有说明位于 apps/backend/agent-server/docs/。
- 插件交付通用说明位于 docs/architecture/plugin-delivery.md；Provider 说明、来源和验证命令由独立官方插件仓库的各 package 维护。
- 执行规则使用最近目录的 AGENTS.md，使 Codex 只加载当前工作所需约束。
- structured reference 优先从 code/type/schema 自动产生，不在 Markdown 手写第二份事实源。

## 文档更新触发条件

| 变化 | 必须评估的文档 |
| --- | --- |
| product user/problem/value/non-goal | product；必要时 roadmap |
| capability maturity/evidence | status |
| current responsibility/protocol/state/error boundary | current architecture、module architecture；长期决策新增 ADR |
| accepted target shape | target architecture；若改变长期决策则 ADR |
| setup/config/verification/diagnosis | development guide、module README |
| user-visible behavior | Changelog |
| 仅内部重构且 behavior/boundary/operation 不变 | 通常不更新长期文档 |

代码和文档在同一 change 中演进。个人项目不强制 PR template，但完成任务前必须明确文档影响；由 scripts/check-docs.ps1 检查登记、链接、状态词、禁止目录、Graphify cache 和 AGENTS chain bytes。

## AGENTS.md 规则

Codex 从 workspace root 到 current working directory 连接 instruction file，默认总上限为 32 KiB。因此：

- 根 AGENTS.md 只放全仓每次任务都需要的约束和路由。
- module hard rule 放最近 AGENTS.md；Frontend 与 Tauri 分别使用 src/AGENTS.md 和 src-tauri/AGENTS.md。
- rationale、完整目录树、教程和 reference 不放 AGENTS.md，放 docs；AGENTS.md 明确何时必须读取。
- critical safety/ownership rule 不能只存在于链接文档，应在适用 AGENTS.md 中保留简洁表述。
- formatting、lint 和可自动检查规则优先编码到 tool/CI/checker，避免重复消耗 prompt。
- 每条实际 instruction chain 必须小于 32,768 UTF-8 bytes；项目门禁使用严格的 32,767-byte 上限。

## 对旧治理规则的显式裁决

| 旧规则 | 当前裁决 | 理由 |
| --- | --- | --- |
| 统一移入 docs/_archive | 不采用；使用 Git history | archive 会重新污染导航并形成第二套过期事实源 |
| team CODEOWNERS 审阅 | 当前不强制 | 当前是个人项目，没有真实 team owner；未来多人协作时再建立 |
| 每篇 Markdown 强制 YAML frontmatter | 当前不强制 | 文件路径登记、Git history 和文档门禁已提供 ownership/status；无消费方的 metadata 是维护负担 |
| 所有 Reference 手写 Markdown | 禁止重复；尽量自动生成 | tool schema、OpenAPI、Tauri command 与 ORM schema 应来自 typed source |
| 所有 feature 都写独立文档 | 不采用 | 只有 product、boundary、operation 或长期决策改变时才更新长期文档 |

这些裁决不删除旧设计思想。若以后出现团队、文档站点或 metadata consumer，可以用 ADR 恢复 CODEOWNERS/frontmatter，而不是静默改变。

## framework knowledge

涉及 LangChain、LangGraph、Deep Agents、LangSmith、assistant-ui 或 FastMCP 时，先读取当前会话可用的相关 skill，并优先使用官方 documentation/MCP source。不要在根 AGENTS.md 静态枚举可能变化的全部 skill name 或 MCP server；skill catalog 与 plugin 安装状态才是当前事实。

若官方 extension point 无法覆盖需求，先说明缺口、影响与 proposed exception；未获批准前不自研平行 runtime、protocol、schema 或 compatibility layer。

## Graphify

Graphify 的操作规则由 .codex/skills/graphify/SKILL.md 拥有。项目只保留 .graphifyignore 与 ignored graphify-out/ cache policy，不在根 AGENTS.md 复制完整工具说明。现有 graph 不存在时，普通代码审查不应仅为导航而强制重建；显式 Graphify 任务按 skill 流程执行。

## 工作流

1. 分类：product、current status、target、architecture、operation、decision、release 或 internal implementation。
2. 取证：对当前主张读取 owning code/config/test；对目标主张读取 product/target/ADR。
3. 更新：只改最近的长期事实源及必要导航。
4. 审查：检查 current/target 是否混写，是否复制 schema，是否遗漏 limitation。
5. 验证：

~~~powershell
pwsh -NoProfile -File scripts/tests/check-docs.ps1
pwsh -NoProfile -File scripts/check-docs.ps1
git diff --check
~~~
