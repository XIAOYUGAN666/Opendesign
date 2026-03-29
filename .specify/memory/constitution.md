<!--
Sync Impact Report
- Version change: 1.8.0 → 1.9.0 (扩展 XII：任务收口除 CHANGELOG 与 docs 治理外，必须完成代码提交以保持记录一致)
- Modified principles:
  - XII. 文档治理闭环执行 (Docs Governance Closure): 新增“完成 git commit（必要时 push）”要求
- Added sections: None
- Removed sections: None
- Templates requiring updates:
  - .specify/templates/plan-template.md (✅ updated)
  - .specify/templates/spec-template.md (✅ updated)
  - .specify/templates/tasks-template.md (✅ updated)
  - docs/DOCS_UPDATE_PLAYBOOK.md (✅ updated)
  - docs/CHANGELOG.md (✅ updated)
  - .specify/templates/commands/*.md (⚠ pending: 目录不存在，未发现可同步文件)
  - docs/README.md (✅ unchanged: 现有导航与维护原则可继续复用)
- Follow-up TODOs: None
-->

# OpenDesign 项目宪法

## 核心原则

### I. 中文环境与文档优先 (Chinese Environment & Documentation First)

由于主要的开发者和维护者是中文使用者，代码库内 **所有的注释、生成的说明文件、架构设计文档、规范说明（Specs）以及任务列表任务** 都必须使用中文。这不仅有助于人类工程师的快速理解和评审，也能确保传递给 AI 助手的上下文保持语言一致性，避免多语言穿插导致的上下文理解偏差。

### II. AI 驱动的规范先行开发

大语言模型 (LLM) 需要极其明确、无歧义的上下文才能编写出正确的代码。因此，在没有编写、评审并批准详细的规范 (`spec.md`) 和任务分解 (`tasks.md`) 之前，绝不能开始任何代码实现。代码是定义良好的规范的副产物，而不是开发的起点。

### III. 确定性架构与模块化

AI 模型在处理具有明确输入和输出的、小范围限定的问题时表现最佳。项目架构**必须**是严格模块化的。前端组件和后端服务必须具有明确的契约（例如 OpenAPI、GraphQL）。严格禁止循环依赖。单个文件**必须**保持职责单一并控制在可审阅长度范围内。

### IV. 严格的测试驱动

因为 AI 生成的代码偶尔会出现幻觉或引入隐蔽的 Bug，自动化测试是我们主要的“安全网”。测试用例必须与规范一起定义。AI **必须**先生成测试（TDD）或与实现同步生成测试。没有测试覆盖的代码**必须**视为残缺代码。

### V. 上下文经济学

AI 的上下文窗口是有限的，信息密度更高的提示词能产生更好的结果。代码库**必须**保持良好组织，以便 AI 只需要几个相关文件就能理解一个功能。单个文件**必须**保持在 500 行以内，目标区间为 300-500 行。必须使用清晰的命名规范，并集中管理类型定义。

### VI. 声明式优于命令式

与复杂的命令式业务逻辑相比，AI 模型在生成声明式结构（如 React 组件、UI Schema、Terraform 配置等）时具有极高的可靠性。本项目**必须**优先使用声明式的库和框架。状态管理和副作用（Side-effects）**必须**可预测且局部化。

### VII. 任务闭环与版本同步 (Task Closure & Version Sync)

每次完成任务（或任务组）后，**必须**在 `docs/CHANGELOG.md` 中记录详细的变更日志，并将本地的全部更改提交并推送到指定的 GitHub 仓库 (https://github.com/XIAOYUGAN666/Opendesign.git)。这确保了代码进度的安全备份和版本说明的连贯性。

### VIII. 官方检索优先 (Official Documentation MCP First)

在编写与 LangChain 和 LangGraph 相关的代码或架构设计时，**必须**通过 `docs-langchain` 的 MCP 工具进行相关的规范查询。鉴于 AI 框架迭代频繁，必须确保本地决策严格符合官网当前的相关要求与最佳实践，坚决避免过时的 API 调用和框架级幻觉。

### IX. Mock 开发可用，真实端到端收口 (Mock-Friendly Development, Real E2E Finalization)

在前端或后端任务实现过程中，允许使用 Mock 数据进行分层调试、接口联调与快速回归；但在任务进入最终验收阶段前，**必须**切换到真实依赖与真实数据链路完成端到端验证（E2E），并形成可复现的验收记录。任何仅在 Mock 环境通过、无法在真实链路稳定运行的交付物，均**不得**标记为完成，且**不得**视为生产可落地成果。

### X. 架构文档与代码强一致 (Architecture Docs-Code Consistency)

每次任务（或任务组）完成时，**必须**同步更新 `docs/architecture` 目录中的前后端架构文档，使其与当前代码实现保持一致。至少必须覆盖受影响的模块边界、执行链路、协议变化、关键目录与文件映射。若代码已变更但架构文档未更新，该任务**不得**关闭。

### XI. 编码前官方示例先行 (Docs by LangChain MCP Pre-Code Lookup)

无论是前端还是后端，只要进入编码阶段，**必须**先通过 Docs by LangChain MCP 查询目标技术栈的官网代码示例与当前文档要求，并在 `plan.md`、`tasks.md` 或任务备注中保留查询证据（关键词、链接或结论摘要）。若未完成该查询步骤，任务**不得**进入实现。若 Docs by LangChain MCP 未返回有效结果，必须记录“未命中”与替代官方来源，再继续编码。

### XII. 文档治理闭环执行 (Docs Governance Closure)

每完成一次任务（或最小可交付任务组）后，**必须**执行以下动作：1) 在 `docs/CHANGELOG.md` 追加本次任务变更记录；2) 先读取 `docs/DOCS_GOVERNANCE.md`，再按治理规则更新受影响的 docs 文档并说明未更新项原因；3) 完成本次任务对应的代码提交（至少完成本地 `git commit`，并按协作策略执行 `git push`）。未完成上述任一步骤，任务**不得**标记为完成。

## 技术栈与约束

为了保持 AI 生成的不可预测性降至最低，在故意进行修订之前，技术栈是固定的：

- **前端**: React 18/19 配合 Vite, Ant Design 5.x 以及 Zustand 状态管理 (宿主: Tauri v2)
- **后端 / API**: Python 3.11+ 配合 FastAPI 0.115+ 及 LangGraph/LangChain 工作流
- **数据库**: 本地 SQLite (持久化对话记录) + 云端 Neo4j (规范知识图谱检索)
- **工具链**: 严格的代码格式化（如 ESLint, Prettier）和静态类型检查（如 TypeScript）是**不可协商的**，这是尽早捕获 AI 幻觉的关键。

## 开发工作流

1. **构思阶段**: 人类工程师定义高层面的业务目标。
2. **规范阶段**: AI 助手（通过 Speckit 工作流）起草 `spec.md`、`plan.md` 和 `tasks.md`，随后由人类进行审查和完善。
3. **实现阶段**: AI 严格按照 `tasks.md` 中定义的任务来执行。
  - 开始编码前必须先完成 XI 的 Docs by LangChain MCP 官方示例查询。
4. **验证阶段**: AI 编写并运行自动化测试，人类进行探索性测试和 UX 审查。
5. **提交阶段**: 代码以原子化且描述清晰（中文）的 Commit Message 进行提交。
6. **同步阶段**: 记录 `docs/CHANGELOG.md` 变更日志，并将代码推送到远程仓库 (https://github.com/XIAOYUGAN666/Opendesign.git)。
  - 同步阶段必须先读取 `docs/DOCS_GOVERNANCE.md`，并按规则完成 docs 受影响文档更新或记录未更新原因。

## 治理原则

本宪章凌驾于所有其他开发实践之上。人类开发者扮演架构师和审查员的角色，而 AI 扮演主要的实现者角色。

- 修订流程: 任何宪章修改必须通过 PR 说明变更动机、影响范围和同步文件清单，并由维护者审批后合并。
- 版本策略: 对本宪章的任何修改都必须递增语义化版本号（Semantic Versioning）；新增或实质扩展原则至少执行 MINOR 升级，破坏性治理变更执行 MAJOR 升级。
- 合规审查: 每个任务在关闭前必须完成一次宪章合规检查，至少覆盖 I-XII 原则并记录“Docs by LangChain MCP 查询证据 + CHANGELOG 记录 + DOCS_GOVERNANCE 读取证据 + docs 更新结果 + git commit 记录（及必要的 push 记录）+ Mock 阶段验证 + 真实 E2E 验证 + 生产可落地判定 + 架构文档同步结果”。

**版本**: 1.9.0 | **批准日期**: 2026-03-23 | **最后修订日期**: 2026-03-29
