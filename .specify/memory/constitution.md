<!--
Sync Impact Report
- Version change: 1.3.0 → 1.4.0 (Added LangChain/LangGraph MCP documentation query principle)
- Modified principles:
  - Added: VIII. 官方检索优先 (Official Documentation MCP First)
- Added sections: None
- Removed sections: None
- Templates requiring updates:
  - .specify/templates/plan-template.md (✅ updated)
- Follow-up TODOs: None

- Version change: 1.2.0 → 1.3.0 (Added task closure and synchronization principle)
- Modified principles:
  - Added: VII. 任务闭环与版本同步 (Task Closure & Version Sync)
- Added sections: None
- Removed sections: None
- Templates requiring updates:
  - .specify/templates/tasks-template.md (✅ updated)
- Follow-up TODOs: None

- Version change: 1.0.0 → 1.1.0 (Added Chinese-first documentation principle, translated constitution to Chinese)
- Modified principles:
  - Added: I. 中文环境与文档优先 (Chinese Environment & Documentation First)
  - Renamed & Shifted: 原有原则顺延并完全中文化
- Added sections: None
- Removed sections: None
- Templates requiring updates:
  - .specify/templates/plan-template.md (✅ updated)
  - .specify/templates/spec-template.md (✅ updated)
  - .specify/templates/tasks-template.md (✅ updated)
- Version change: 1.1.0 → 1.2.0 (Resolved tech stack TODOs based on plan.md)
- Modified principles: None
- Added sections: None
- Removed sections: None
- Templates requiring updates: None
- Follow-up TODOs: None
-->

# OpenDesign 项目宪法

## 核心原则

### I. 中文环境与文档优先 (Chinese Environment & Documentation First)
由于主要的开发者和维护者是中文使用者，代码库内 **所有的注释、生成的说明文件、架构设计文档、规范说明（Specs）以及任务列表任务** 都必须使用中文。这不仅有助于人类工程师的快速理解和评审，也能确保传递给 AI 助手的上下文保持语言一致性，避免多语言穿插导致的上下文理解偏差。

### II. AI 驱动的规范先行开发
大语言模型 (LLM) 需要极其明确、无歧义的上下文才能编写出正确的代码。因此，在没有编写、评审并批准详细的规范 (`spec.md`) 和任务分解 (`tasks.md`) 之前，绝不能开始任何代码实现。代码是定义良好的规范的副产物，而不是开发的起点。

### III. 确定性架构与模块化
AI 模型在处理具有明确输入和输出的、小范围限定的问题时表现最佳。项目架构**必须**是严格模块化的。前端组件和后端服务必须具有明确的契约（例如 OpenAPI、GraphQL）。严格禁止循环依赖。单个文件应保持尽量简短且职责单一。

### IV. 严格的测试驱动
因为 AI 生成的代码偶尔会出现幻觉或引入隐蔽的 Bug，自动化测试是我们主要的“安全网”。测试用例必须与规范一起定义。AI 应该优先生成测试（TDD），或者同时生成代码和测试。没有测试覆盖的代码应被视为残缺代码。

### V. 上下文经济学
AI 的上下文窗口是有限的，信息密度更高的提示词能产生更好的结果。请保持代码库的良好组织，以便 AI 只需要几个相关文件就能理解一个功能。单个文件原则上**必须**保持在 300-500 行以内。使用清晰的命名规范，并集中管理类型定义。

### VI. 声明式优于命令式
与复杂的命令式业务逻辑相比，AI 模型在生成声明式结构（如 React 组件、UI Schema、Terraform 配置等）时具有极高的可靠性。本项目**必须**优先使用声明式的库和框架。状态管理和副作用（Side-effects）应当是可预测且局部化的。

### VII. 任务闭环与版本同步 (Task Closure & Version Sync)
每次完成任务（或任务组）后，**必须**在 `docs/CHANGELOG.md` 中记录详细的变更日志，并将本地的全部更改提交并推送到指定的 GitHub 仓库 (https://github.com/XIAOYUGAN666/Opendesign.git)。这确保了代码进度的安全备份和版本说明的连贯性。

### VIII. 官方检索优先 (Official Documentation MCP First)
在编写与 LangChain 和 LangGraph 相关的代码或架构设计时，**必须**通过 `docs-langchain` 的 MCP 工具进行相关的规范查询。鉴于 AI 框架迭代频繁，必须确保本地决策严格符合官网当前的相关要求与最佳实践，坚决避免过时的 API 调用和框架级幻觉。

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
4. **验证阶段**: AI 编写并运行自动化测试，人类进行探索性测试和 UX 审查。
5. **提交阶段**: 代码以原子化且描述清晰（中文）的 Commit Message 进行提交。
6. **同步阶段**: 记录 `docs/CHANGELOG.md` 变更日志，并将代码推送到远程仓库 (https://github.com/XIAOYUGAN666/Opendesign.git)。

## 治理原则

本宪章凌驾于所有其他开发实践之上。人类开发者扮演架构师和审查员的角色，而 AI 扮演主要的实现者角色。
- 对本宪法的任何修改都需要递增语义化版本号（Semantic Versioning）。
- 任何核心技术栈或核心原则的变更，都构成 MINOR（次版本号） 或 MAJOR（主版本号） 的升级。

**版本**: 1.4.0 | **批准日期**: 2026-03-23 | **最后修订日期**: 2026-03-24
