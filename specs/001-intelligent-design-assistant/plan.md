# Implementation Plan: OpenDesign 木结构智能设计助手

**Branch**: `001-intelligent-design-assistant` | **Date**: 2026-03-23 | **Spec**: [001-intelligent-design-assistant/spec.md](spec.md)
**Input**: Feature specification from `/specs/001-intelligent-design-assistant/spec.md`

## Summary

本阶段实现完整的端到端木结构智能设计工作流。架构上采用 Tauri + React 前端与 FastAPI + LangGraph 本地后端相分离的模式。核心业务逻辑（规范检索、有限元控制）全部封装为独立 Tools，由 LangGraph Agent 根据自然语言需求自主编排。通过本地启动的 Dlubal RFEM 6 原生 MCP 服务完成模型建立与受力计算，基于 Neo4j 云端图数据库完成特征检索（如抗弯强度、挠度限值），并具备防模型外力篡改的冲突校验机制。

## Technical Context

**Language/Version**: TypeScript 5.8 (前端), Python 3.11+ (后端), Rust 1.75+ (Tauri 宿主)
**Primary Dependencies**: 
- 桌面底座：Tauri v2
- 前端框架：React 18/19, Vite, Ant Design 5.x, Zustand
- 后端框架：FastAPI 0.115+, Uvicorn, LangGraph, LangChain
- 第三方整合：`neo4j-driver` (Python), `mcp` SDK (Python)
**Storage**: 本地 SQLite (持久化对话历史与配置)，云端 Neo4j (知识图谱检索，只读)
**Testing**: `pytest` (API 测试与 Agent 流程脱机测试), Tauri 内置测试
**Target Platform**: Windows 11/10 桌面环境 (因 RFEM 6 为 Windows 独占)
**Project Type**: AI 驱动的桌面应用程序 (Desktop App with embedded LLM backend)
**Performance Goals**: 
- 网络正常的场景下，GB50005 规范查询与界面渲染总耗时 < 3s (SC-002)
- 桌面端冷启动至服务后端可用状态 < 8s (若在空闲状态)
**Constraints**: 
- 强依赖 Dlubal RFEM 6 的单实例运行 (TCP 本地端口或 stdio MCP连接)
- 用户需自带且配置可用的大模型 API Key
**Scale/Scope**: MVP 版本，支持 GB50005 基础木梁单构件。架构应预留 MCP 适配层以供未来拓展至 Abaqus 等平台。

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

- [x] **I. 中文环境与文档优先**: 本设计所有文档、代码注释均明确规定使用中文，界面提示词也皆为中文。
- [x] **II. AI 驱动的规范先行开发**: `spec.md` 已通过检验，规定了所有核心断点（如异常中止机制）且无明显歧义。
- [x] **III. 确定性架构与模块化**: 架构强制分离 Tauri/Rust、React 前端与 Python 后端，明确通过 WebSocket（流）和 REST API 交互。
- [x] **IV. 严格的测试驱动**: `PLAN.md` 明确规定核心 LangGraph 工作流需“脱离 UI，通过 pytest 进行纯后端用例测试”。
- [x] **V. 上下文经济学**: 项目目录结构分为 `features` (前端) 和 `engine/mcp/services` (后端)，按领域严格拆分，避免超级文件的产生。
- [x] **VI. 声明式优于命令式**: 界面使用 React 与 Ant Design 声明式渲染；状态追踪避免了复杂的 DOM 操作。
- [x] **VIII. 官方检索优先 (Official Documentation MCP First)**: 已引入最新宪法，后续针对 LangGraph/LangChain 的实质编码将强制使用 `docs-langchain` MCP 查验。

## Project Structure

### Documentation (this feature)

```text
specs/001-intelligent-design-assistant/
├── spec.md              # Requirement Specification
├── checklists/requirements.md # Requirements Checklist
├── plan.md              # This file
├── research.md          # 核心架构决策复盘说明
├── data-model.md        # 核心数据流转实体模型
└── tasks.md             # (将在后续 /speckit-tasks 生成)
```

### Source Code (repository root)

依据 `PLAN.md` 的架构决策设计的项目目录：

```text
d:\AI\Opendesign\
├── src-tauri/                 [1. 桌面端宿主]
│   ├── src/                   # Rust 核心（Tauri 生命周期与进程管控）
│   ├── binaries/              # Python 打包后的 exe
│   └── tauri.conf.json        
│
├── src/                       [2. React 前端层]
│   ├── components/            # 通用的视图 UI
│   ├── features/              # 按功能分桶 (chat, settings, reporting)
│   ├── hooks/                 # 通用状态 Hooks (含 WebSocket 连接管理)
│   ├── store/                 # Zustand Store
│   └── App.tsx                # 应用路由
│
├── backend/                   [3. Python 后端层 (FastAPI + LangGraph)]
│   ├── app/
│   │   ├── api/               # 路由层 (REST, WS /ws/chat)
│   │   ├── core/              # 配置 (Config, Logging)
│   │   ├── engine/            # Agent 工作流核心 (节点编排)
│   │   ├── mcp/               # Dlubal RFEM 6 专属 MCP 客户端封装
│   │   ├── services/          # Neo4j 封装与 LLM 接口
│   │   └── models/            # Pydantic 实体契约定义
│   ├── tests/                 # 后端用例隔离区
│   └── requirements.txt       
│
└── package.json
```

**Structure Decision**: 采用“物理单体，逻辑隔离的胖客户端（Thick-client）”微型全栈架构。通过配置 Tauri Sidecar 将 Python API 服务器挂载在独立的后台进程运行，兼顾 AI 开发生态（Python）与跨平台轻巧桌面分发（Rust+WebView）。

## Complexity Tracking

*(Constitution Check 已全部通过，核心架构基于早期已决的 ADR-001/003/004 方案无严重违规，故不在此填充特例项)*
