# Architecture Decision Records

ADR 记录会长期约束系统边界的已接受决策；它们解释“为什么”，不替代当前代码和[架构总览](../overview.md)所证明的“现在是什么”。

| ADR | 决策 | 状态 |
| --- | --- | --- |
| [0001](0001-separate-desktop-agent-and-provider-runtime-boundaries.md) | 分离 Desktop、Agent Server 与 Provider 的运行时边界 | Accepted |
| [0002](0002-use-runtime-mcp-discovery-and-provider-owned-schemas.md) | 使用运行时 MCP discovery，并让 Provider 拥有 schema | Accepted |

只有影响长期职责、协议或数据/状态所有权的决策才新增 ADR。短期实现细节、任务计划和被替代的探索记录应留在 Git 历史。
