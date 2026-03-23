# ADR-004: 有限元软件选型

**日期**：2026-03-22  
**状态**：✅ 已决策

---

## 背景

本产品的 AI Agent 需要通过 MCP 协议控制有限元软件来自主建模和分析。需要选择 MVP 阶段的首选有限元软件，并考虑后续扩展性。

## 决策

MVP 阶段选择 **Dlubal RFEM 6** 作为首选有限元软件。后续将自主开发其他有限元软件的 MCP Server 进行扩展。

## 理由

### Dlubal RFEM 的核心优势：官方 MCP Server

RFEM 6（v6.13.0002 起）**内置了官方 MCP Server**，这是目前已知的**唯一自带 MCP 支持的商业有限元软件**。

| 能力 | 支持情况 |
|---|---|
| 创建/修改模型几何 | ✅ |
| 定义材料与截面 | ✅ |
| 定义荷载工况与施加荷载 | ✅ |
| 启动计算分析 | ✅ |
| 读取分析结果 | ✅ |
| 协议标准 | JSON-RPC 2.0（MCP 标准） |

这意味着：
- **无需自行编写 MCP Server**，直接对接 RFEM 官方接口，MVP 开发周期大幅缩短
- 官方持续更新，逐步覆盖全部 RFEM / RSTAB 功能
- 符合 MCP 标准架构（Host → Client → Server），与 LangGraph Agent 原生兼容

### 对比其他有限元软件

| 软件 | 官方 MCP | 需自行开发 MCP Server | MVP 适合度 |
|---|---|---|---|
| **Dlubal RFEM 6** | ✅ 有 | 不需要 | 🥇 首选 |
| OpenSeesPy | ❌ | 需封装 Python API | 备选 |
| Abaqus | ❌ | 需封装 abaqpy 接口 | 后续扩展 |
| SAP2000 / ETABS | ❌ | 需封装 COM/OAPI | 后续扩展 |
| Midas Civil | ❌ | 需封装 REST API | 后续扩展 |

### 后续扩展策略

采用 **Adapter 模式**，让 Agent 无需关心底层使用哪个 FEM 软件：

```
LangGraph Agent
    ↓ 统一的 MCP 调用
┌───────────────────────────────────┐
│         MCP Router（路由层）       │
├──────────┬──────────┬─────────────┤
│ RFEM MCP │ 自研 MCP │ 自研 MCP    │
│ (官方)   │ (Abaqus) │ (SAP2000)  │
└──────────┴──────────┴─────────────┘
```

后续为其他软件开发 MCP Server 时，只需新增一个 Adapter，Agent 侧代码无需改动。

## 代价

- 客户需要购买 Dlubal RFEM 6 的许可证（商业软件，费用由客户承担）
- RFEM 在国内市场占有率低于 SAP2000 / Midas / PKPM，客户覆盖面有限
- 官方 MCP Server 仍在持续开发中，部分高级功能可能尚未覆盖

## 相关文档

- [001-tech-stack.md](./001-tech-stack.md) — 技术栈选型
- [002-feasibility-analysis.md](./002-feasibility-analysis.md) — 产品可行性分析
- [003-knowledge-base-selection.md](./003-knowledge-base-selection.md) — 知识库选型
