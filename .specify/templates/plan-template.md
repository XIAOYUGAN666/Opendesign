# Implementation Plan: [FEATURE]

**Branch**: `[###-feature-name]` | **Date**: [DATE] | **Spec**: [link]
**Input**: Feature specification from `/specs/[###-feature-name]/spec.md`

**Note**: This template is filled in by the `/speckit.plan` command. See `.specify/templates/plan-template.md` for the execution workflow.

## Summary

[Extract from feature spec: primary requirement + technical approach from research]

## Technical Context

<!--
  ACTION REQUIRED: Replace the content in this section with the technical details
  for the project. The structure here is presented in advisory capacity to guide
  the iteration process.
-->

**Language/Version**: [e.g., Python 3.11, Swift 5.9, Rust 1.75 or NEEDS CLARIFICATION]  
**Primary Dependencies**: [e.g., FastAPI, UIKit, LLVM or NEEDS CLARIFICATION]  
**Storage**: [if applicable, e.g., PostgreSQL, CoreData, files or N/A]  
**Testing**: [e.g., pytest, XCTest, cargo test or NEEDS CLARIFICATION]  
**Target Platform**: [e.g., Linux server, iOS 15+, WASM or NEEDS CLARIFICATION]
**Project Type**: [e.g., library/cli/web-service/mobile-app/compiler/desktop-app or NEEDS CLARIFICATION]  
**Performance Goals**: [domain-specific, e.g., 1000 req/s, 10k lines/sec, 60 fps or NEEDS CLARIFICATION]  
**Constraints**: [domain-specific, e.g., <200ms p95, <100MB memory, offline-capable or NEEDS CLARIFICATION]  
**Scale/Scope**: [domain-specific, e.g., 10k users, 1M LOC, 50 screens or NEEDS CLARIFICATION]

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

- [ ] **I. 中文环境与文档优先**: 本次设计的所有文档、设计决策和未来的代码注释是否已明确规定必须使用中文？
- [ ] **II. AI 驱动的规范先行开发**: `spec.md` 是否已完全定义并且无任何歧义？
- [ ] **III. 确定性架构与模块化**: 本功能是否确立了清晰的架构边界和 API 契约？
- [ ] **IV. 严格的测试驱动**: 验证计划中是否包含针对所有验收标准的自动化测试？
- [ ] **V. 上下文经济学**: 提议的实现是否已被拆分为职责单一的小文件？
- [ ] **VI. 声明式优于命令式**: 整体设计是否在适用的地方偏向于声明式模式？
- [ ] **VII. 任务闭环与版本同步**: 是否已定义任务完成后的变更日志更新与远程仓库同步策略？
- [ ] **VIII. 官方检索优先 (Official Documentation MCP First)**: 只要涉及 LangChain/LangGraph 代码，是否已强制考虑进行 `docs-langchain` MCP 官方查验？
- [ ] **IX. Mock 开发可用，真实端到端收口**: 是否明确了 Mock 测试阶段与最终真实 E2E 验收阶段，并定义了生产可落地判定标准？
- [ ] **X. 架构文档与代码强一致**: 是否明确本次任务完成后将同步更新 `docs/architecture` 下受影响的前后端文档，并与代码实现一致？
- [ ] **XI. 编码前官方示例先行**: 只要本任务涉及前端或后端编码，是否已在实现前通过 Docs by LangChain MCP 完成官方代码示例查询，并记录检索证据（关键词、链接或结论摘要）？
- [ ] **XII. 文档治理闭环执行**: 任务完成后是否已在 `docs/CHANGELOG.md` 记录变更、读取 `docs/DOCS_GOVERNANCE.md`、更新受影响 docs 或明确未更新原因，并完成对应代码提交（至少 `git commit`，按协作策略执行 `git push`）？

## Project Structure

### Documentation (this feature)

```text
specs/[###-feature]/
├── plan.md              # This file (/speckit.plan command output)
├── research.md          # Phase 0 output (/speckit.plan command)
├── data-model.md        # Phase 1 output (/speckit.plan command)
├── quickstart.md        # Phase 1 output (/speckit.plan command)
├── contracts/           # Phase 1 output (/speckit.plan command)
└── tasks.md             # Phase 2 output (/speckit.tasks command - NOT created by /speckit.plan)
```

### Source Code (repository root)
<!--
  ACTION REQUIRED: Replace the placeholder tree below with the concrete layout
  for this feature. Delete unused options and expand the chosen structure with
  real paths (e.g., apps/admin, packages/something). The delivered plan must
  not include Option labels.
-->

```text
# [REMOVE IF UNUSED] Option 1: Single project (DEFAULT)
src/
├── models/
├── services/
├── cli/
└── lib/

tests/
├── contract/
├── integration/
└── unit/

# [REMOVE IF UNUSED] Option 2: Web application (when "frontend" + "backend" detected)
backend/
├── src/
│   ├── models/
│   ├── services/
│   └── api/
└── tests/

frontend/
├── src/
│   ├── components/
│   ├── pages/
│   └── services/
└── tests/

# [REMOVE IF UNUSED] Option 3: Mobile + API (when "iOS/Android" detected)
api/
└── [same as backend above]

ios/ or android/
└── [platform-specific structure: feature modules, UI flows, platform tests]
```

**Structure Decision**: [Document the selected structure and reference the real
directories captured above]

## Complexity Tracking

> **Fill ONLY if Constitution Check has violations that must be justified**

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| [e.g., 4th project] | [current need] | [why 3 projects insufficient] |
| [e.g., Repository pattern] | [specific problem] | [why direct DB access insufficient] |
