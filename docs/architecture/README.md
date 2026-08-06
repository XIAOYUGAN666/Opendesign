---
title: "系统架构文档目录"
owner: "architecture-team"
status: "active"
ssot_level: "secondary"
last_updated: "2026-08-06"
---

# Architecture Index

本目录保存 OpenDesign 跨模块全栈系统架构设计说明。

## 1. 全局架构事实源

- [`windows-desktop-agent-core-loop.md`](file:///d:/AI/Opendesign/docs/architecture/windows-desktop-agent-core-loop.md)：**核心架构事实源 (SSOT Level: Primary)**，系统当前运行态设计与通信协议基线。
- [`current-architecture.md`](file:///d:/AI/Opendesign/docs/architecture/current-architecture.md)：系统架构高级摘要。
- [`agent-harness-contract.md`](file:///d:/AI/Opendesign/docs/architecture/agent-harness-contract.md)：Agent 调度与工具契约规范。
- [`adr/`](file:///d:/AI/Opendesign/docs/architecture/adr)：架构决策记录 (Architectural Decision Records)。

## 2. 子模块私有架构说明（就近放置）

依照 Backstage 与 Supabase 代码就近原则，子应用特定实现架构文档已下沉至各自子项目中：

- 桌面前端架构：[`apps/desktop/docs/frontend-architecture.md`](file:///d:/AI/Opendesign/apps/desktop/docs/frontend-architecture.md)
- 桌面 Tauri 控制面架构：[`apps/desktop/docs/tauri-architecture.md`](file:///d:/AI/Opendesign/apps/desktop/docs/tauri-architecture.md)
- Agent Server 内部架构：[`apps/backend/agent-server/docs/architecture.md`](file:///d:/AI/Opendesign/apps/backend/agent-server/docs/architecture.md)
- MCP Providers 适配架构：[`apps/backend/mcp-providers/docs/architecture.md`](file:///d:/AI/Opendesign/apps/backend/mcp-providers/docs/architecture.md)
