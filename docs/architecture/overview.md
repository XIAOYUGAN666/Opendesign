# 架构概览

## 系统架构

```
客户电脑（桌面应用）                                我方云端服务器
┌───────────────────────────────────────────┐   ┌──────────────────┐
│               Tauri v2 桌面壳              │   │                  │
│  ┌─────────────────────────────────────┐  │   │  Neo4j 知识图谱   │
│  │      React + TypeScript + Ant Design│  │   │  （付费核心资产） │
│  │            (WebView 前端)            │  │   │                  │
│  └──────────────────┬──────────────────┘  │   │  - 土木工程规范   │
│                     │                     │   │  - 材料参数库     │
│       WebSocket (流式对话) / REST API      │   │  - 设计经验知识   │
│       localhost:8000                      │   │                  │
│                     │                     │   └────────┬─────────┘
│  ┌──────────────────▼──────────────────┐  │            │
│  │       FastAPI (Python 本地后端)       │  │            │
│  │  ┌────────────┐  ┌───────────────┐  │  │            │
│  │  │  REST API  │  │ WebSocket 端点 │  │  │            │
│  │  │  /api/*    │  │ /ws/chat      │  │  │            │
│  │  └────────────┘  └───────┬───────┘  │  │            │
│  │                          │          │  │            │
│  │  ┌───────────────────────▼───────┐  │  │            │
│  │  │   LangGraph Agent (StateGraph)│  │  │            │
│  │  │  ┌──────────┐ ┌────────────┐  │  │  │            │
│  │  │  │ LangChain│ │ MemorySaver│  │  │  │            │
│  │  │  │ ChatModel│ │ (对话记忆)  │  │  │  │            │
│  │  │  └──────────┘ └────────────┘  │  │  │            │
│  │  │  ┌────────────────────────────┤  │  │            │
│  │  │  │ Tools:                     │  │  │  API 调用   │
│  │  │  │  ├─ Neo4j 查询 Tool ───────┼──┼──┼────────────┘
│  │  │  │  └─ RFEM MCP Tools         │  │  │
│  │  │  └────────────┬───────────────┘  │  │
│  │  └───────────────┼──────────────────┘  │
│  └──────────────────┼─────────────────────┘  │
│                     │ MCP Protocol            │
│  ┌──────────────────▼──────────────────┐     │
│  │     Dlubal RFEM 6 MCP Server        │     │
│  │     (客户本地有限元软件，官方集成)     │     │
│  └─────────────────────────────────────┘     │
│                                               │
│  Sidecar: 当前为可选启动（缺失时不阻塞桌面窗口） │
└───────────────────────────────────────────────┘
```

## 技术栈

| 层级 | 技术 | 说明 | 部署位置 |
|------|------|------|----------|
| 桌面框架 | Tauri v2 | Rust 核心，WebView 渲染 | 客户端 |
| 前端 | React + TypeScript | Vite 构建 | 客户端 |
| UI 组件 | Ant Design 5.x | 企业级组件库 | 客户端 |
| 状态管理 | Zustand | 轻量级状态管理 | 客户端 |
| 后端 | FastAPI | Python 异步 Web 框架 | 客户端 |
| AI 框架 | LangChain + LangGraph | LLM 调用 + Agent 编排 | 客户端 |
| 知识库 | Neo4j | 图数据库，存储土木规范知识图谱 | ☁️ 云端 |
| 有限元软件 | Dlubal RFEM 6 | 官方 MCP Server，结构分析计算 | 客户端 |
| 工具协议 | MCP | Agent 控制 RFEM 的标准协议 | 客户端 |
| 打包 | PyInstaller + Tauri Bundle | Python exe + 桌面安装包 | 客户端 |

## 通信方式

| 通道 | 协议 | 用途 |
|------|------|------|
| 流式对话 | WebSocket (`ws://localhost:8000/ws/chat/{session_id}`) | LLM token 流式输出与步骤事件回传 |
| 数据操作 | REST API (`http://localhost:8000/api/*`) | 对话管理、设置、历史记录 |
| 进程管理 | Tauri Sidecar / IPC | 启动和终止 Python 后端（当前 sidecar 启动失败不阻塞 UI） |
| 知识库查询 | Neo4j Bolt (`bolt://your-server:7687`) | Cypher 查询规范参数 |
| 有限元控制 | MCP Streamable HTTP (`http://127.0.0.1:8000/mcp`) | Agent 调用 RFEM 建模/分析 |

## 关键数据流

1. **应用启动**：Tauri 启动窗口 → 尝试拉起 Python Sidecar（可选）→ 前端轮询 `/health` → 后端就绪
2. **普通对话**：前端 WebSocket → FastAPI → LangGraph `astream_events` → 逐 token 回传 → 前端流式渲染
3. **设计任务**：
   - 用户输入设计需求 → LangGraph Agent 解析意图
   - Agent → Neo4j 查询规范参数（云端 API）
   - Agent → RFEM MCP Server 创建模型/施加荷载（本地 MCP）
   - Agent → RFEM MCP Server 运行分析（本地 MCP）
   - Agent → Neo4j 对比规范限值（云端 API）
   - Agent 判断是否合规 → 不合规则自动调整参数 → 重新分析（循环）
   - Agent → 前端 流式输出设计报告
4. **历史加载**：前端 REST → FastAPI → LangGraph Checkpoint → 返回历史消息
5. **应用关闭**：Tauri 关闭窗口 → 若存在 Sidecar 子进程则回收 → 退出

## 决策文档

| 编号 | 主题 | 文档 |
|------|------|------|
| ADR-001 | 技术栈选型 | [001-tech-stack.md](../decisions/001-tech-stack.md) |
| ADR-002 | 可行性分析 | [002-feasibility-analysis.md](../decisions/002-feasibility-analysis.md) |
| ADR-003 | 知识库 → Neo4j | [003-knowledge-base-selection.md](../decisions/003-knowledge-base-selection.md) |
| ADR-004 | 有限元 → RFEM | [004-fem-software-selection.md](../decisions/004-fem-software-selection.md) |
