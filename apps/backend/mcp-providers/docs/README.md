---
title: "MCP Providers (FastMCP 软件适配器) 模块文档说明"
owner: "mcp-team"
status: "active"
ssot_level: "secondary"
last_updated: "2026-08-06"
---

# MCP Providers Documentation (`apps/backend/mcp-providers/docs/`)

本目录保存各个 FastMCP 软件适配包（如 RFEM 适配器等）的内部开发与测试文档。

## 模块职责界限

- **只涉及 FastMCP 适配代码**：负责工程软件 API 的驱动适配、Tool 暴露、输入校验和错误处理。
- **Tool Schema 手动化禁令**：MCP Tool 的 Schema 必须严格通过类型标注、Pydantic 与 Docstring 自动导出生成，禁止在此手动撰写 Markdown 版本的接口定义。

## 推荐参考

- Provider 结构规范与测试：[`docs/architecture/mcp-providers-architecture.md`](file:///d:/AI/Opendesign/docs/architecture/mcp-providers-architecture.md)
