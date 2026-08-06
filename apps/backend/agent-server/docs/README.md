---
title: "Agent Server (LangGraph Runtime) 模块文档说明"
owner: "agent-team"
status: "active"
ssot_level: "secondary"
last_updated: "2026-08-06"
---

# Agent Server Documentation (`apps/backend/agent-server/docs/`)

本目录保存专属于 LangGraph Agent Server 的内部实现文档。

## 模块职责界限

- **只涉及 Agent Server 内部实现**：如已编译 Graph 入口 (`app/agent/agent.py`)、Deep Agents 参数适配 (`app/agent/params/`)、Memory 与 Checkpoint 持久化配置、Runtime Context 以及 HITL interrupt/resume 处理。
- **全局架构与定位**：请参阅全局架构事实源 [`docs/architecture/windows-desktop-agent-core-loop.md`](file:///d:/AI/Opendesign/docs/architecture/windows-desktop-agent-core-loop.md)。

## 推荐参考

- 服务器配置文件：`apps/backend/agent-server/langgraph.json`
- Python 环境指南：[`docs/development/python-environments.md`](file:///d:/AI/Opendesign/docs/development/python-environments.md)
