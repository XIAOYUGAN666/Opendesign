---
type: "query"
date: "2026-07-13T14:29:16.166777+00:00"
question: "按照优先改进建议和从 Dlubal 官方源码选择性吸收的能力写 RFEM MCP hardening spec"
contributor: "graphify"
outcome: "useful"
source_nodes: ["RfemSession", "register_tools()", "validate_code_ast()", "create_app()"]
---

# Q: 按照优先改进建议和从 Dlubal 官方源码选择性吸收的能力写 RFEM MCP hardening spec

## Answer

已写入并提交 RFEM MCP 执行与控制面加固设计。规格保持 Dlubal 官方三工具、fresh connection、orientation helpers 和 descriptor introspection；有意用 provider 私有 one-shot worker、FastMCP ToolError/structured output/middleware、Tauri control token 与 Windows process-tree cleanup 修复官方和本地共有风险，并明确禁止自研 manifest、connector framework、Agent workflow 和多产品 registry。

## Outcome

- Signal: useful

## Source Nodes

- RfemSession
- register_tools()
- validate_code_ast()
- create_app()