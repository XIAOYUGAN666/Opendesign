# Implementation Plan: 生产级 assistant-ui 助理界面落地

**Branch**: `004-build-assistant-ui` | **Date**: 2026-03-29 | **Spec**: `D:/AI/Opendesign/specs/004-build-assistant-ui/spec.md`
**Input**: Feature specification from `/specs/004-build-assistant-ui/spec.md`

## Summary

基于 LangChain 官方前端集成指南（assistant-ui + `useExternalStoreRuntime` + `useStream`）改造当前 Agent Runtime Web 控制台，形成可直接面向生产的助理 UI 闭环。设计目标是保证前后端契约一致、消息流可观测、故障可恢复、文档闭环可审计，并严格执行“不自动模型回退”“会话队列串行”“动态附件裁剪”三项已澄清约束。

## Technical Context

**Language/Version**: 前端 TypeScript (React 18.3+ / Vite 5.4+), 后端 Python 3.11+  
**Primary Dependencies**: assistant-ui（官方集成形态）、LangChain/LangGraph、FastAPI 0.115+、Uvicorn、Zustand、Ant Design 5.x  
**Storage**: 本地 SQLite（会话与状态）、可选云端 Neo4j（知识检索）  
**Testing**: 前端 Vitest + Playwright（E2E），后端 pytest（contract/integration/performance）  
**Target Platform**: 本地 Windows 客户端（Web + Tauri 壳层），生产运行态为本地服务进程 + 浏览器 UI  
**Project Type**: Web application（frontend + backend）  
**Performance Goals**: 99% 请求 2 秒内出现可见响应状态；中断恢复中位时长 <= 10 秒；真实 E2E 首轮通过率 >= 98%  
**Constraints**: 无自动模型回退；同会话队列串行并支持取消；会话热数据 180 天 + 归档 365 天；附件由后端动态裁剪  
**Scale/Scope**: 单租户/多用户生产试运行；日常并发以“人机交互实时性优先”而非离线吞吐为主

**Docs by LangChain 与项目技术栈冲突检查**: 当前未发现必须中断的冲突；assistant-ui 官方集成为前端层，现有 Python/FastAPI 后端可通过统一事件契约对接。

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

- [x] **I. 中文环境与文档优先**: 本计划与产物全部中文。
- [x] **II. AI 驱动的规范先行开发**: `spec.md` 已完成 5 项关键澄清并无占位符。
- [x] **III. 确定性架构与模块化**: 前后端边界、HTTP/WS 契约、运行时事件模型已定义。
- [x] **IV. 严格的测试驱动**: 计划已要求 contract/integration/E2E/故障演练全覆盖。
- [x] **V. 上下文经济学**: 按 feature docs 拆分为 plan/research/data-model/contracts/quickstart。
- [x] **VI. 声明式优于命令式**: 前端采用 assistant-ui 声明式渲染与 runtime 适配。
- [x] **VII. 任务闭环与版本同步**: 执行阶段要求 CHANGELOG 留痕与 Git 同步。
- [x] **VIII. 官方检索优先 (Official Documentation MCP First)**: 已通过 Docs by LangChain MCP 完成检索并落地研究结论。
- [x] **IX. Mock 开发可用，真实端到端收口**: 规格中已定义 Mock 与真实 E2E 双阶段验收。
- [x] **X. 架构文档与代码强一致**: 收口要求同步 `docs/architecture`。
- [x] **XI. 编码前官方示例先行**: 规格与计划均记录了官方查询证据与关键词。
- [x] **XII. 文档治理闭环执行**: 本次规划已先读取 DOCS_GOVERNANCE，并更新 CHANGELOG。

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
backend/
├── main.py
├── app/
│   ├── api/
│   ├── runtime/
│   ├── models/
│   ├── tools/
│   └── telemetry/
└── tests/
  ├── contract/
  ├── integration/
  └── performance/

src/
├── components/
├── features/agent/
├── hooks/
└── store/

docs/
├── architecture/
├── reference/
├── runbooks/
└── tutorials/
```

**Structure Decision**: 采用现有 Web + Python backend 双层结构，不新增第三套运行时；assistant-ui 集成在 `src/features/agent` 与 `src/components`，后端延续 `backend/app/api` 与 `backend/app/runtime`。

## Complexity Tracking

> **Fill ONLY if Constitution Check has violations that must be justified**

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| 无 | N/A | N/A |

## Phase 0 Output（研究）

- `research.md`：已形成官方检索优先下的技术决策、理由与备选方案，覆盖 assistant-ui 适配、流式事件契约、生产韧性和部署约束。

## Phase 1 Output（设计）

- `data-model.md`：定义会话、消息、工具执行、附件、事件、配置版本六类核心实体。
- `contracts/assistant-ui-agent-runtime.openapi.yaml`：定义前后端 HTTP/WS 契约与错误语义。
- `quickstart.md`：提供从环境准备到真实 E2E 验收的执行步骤。

## Post-Design Constitution Re-check

- 复核结果：I-XII 全部通过，无需例外豁免。
