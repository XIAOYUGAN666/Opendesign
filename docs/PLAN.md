# OpenDesign — 渐进式开发计划

> **产品定位**：基于 Neo4j 知识图谱 + LangGraph Agent + MCP 控制有限元软件的土木工程智能设计助手。
>
> **AI 辅助开发哲学**：
>
 > 1. **核心编排先行，界面在后**：先把后端执行平台（Runtime + Graph + Tool Gateway）做成可测试、可扩展，再做前端交互体验。
 > 2. **单轨架构，不做兼容**：旧逻辑不保留回退分支，避免双轨代码导致长期维护混乱。
 > 3. **配置驱动扩展**：新增 MCP 服务、切换模型、添加任务模板优先走配置与注册机制，不走硬编码分支。

---

## 技术栈

| 层级        | 技术                         | 版本                  | 部署位置        |
| ----------- | ---------------------------- | --------------------- | --------------- |
| 桌面框架    | Tauri v2                     | latest                | 客户端          |
| 前端        | React + TypeScript + Vite    | React 18.3+, Vite 5.4+ | 客户端          |
| UI 组件库   | Ant Design                   | 5.x                   | 客户端          |
| 状态管理    | Zustand                      | 4.5+                  | 客户端          |
| 后端        | FastAPI + Uvicorn            | FastAPI 0.115+        | 客户端          |
| AI 框架     | LangChain + LangGraph        | 0.3+ / LangGraph 1.x 能力路径 | 客户端 |
| 知识库      | Neo4j                        | 5.x+                  | ☁️ 云端服务器 |
| 有限元软件  | Dlubal RFEM 6（官方 MCP）    | v6.13+                | 客户端          |
| 工具协议    | MCP (Model Context Protocol) | —                    | 客户端 ↔ RFEM  |
| MCP 适配层  | langchain-mcp-adapters       | 0.1.9+                | 客户端          |
| Python 打包 | PyInstaller                  | 6.x（计划）           | 客户端          |

---

## 当前落地状态（2026-03-27）

- 已完成：后端“全新单轨架构”重构，旧 `engine/mcp/services` 逻辑已删除，不再兼容。
- 已完成：后端核心分层落地（`api`、`runtime`、`graphs`、`tools`、`state`、`telemetry`）。
- 已完成：图注册与执行编排主链路（Graph Registry + Orchestrator + Tool Gateway）。
- 已完成：后端测试基线更新并通过，当前 `pytest` 结果为 **10 passed**。
- 已完成：Tauri 开发链路可运行，`tauri dev` 可启动桌面壳。
- 当前形态：桌面壳对后端 sidecar 采用“可选启动”（sidecar 缺失不阻塞窗口打开）。
- 待收口：M6 的“Python sidecar 打包并随安装包分发”尚未完全落地，仍需补齐发布态 `externalBin` 产物链路。

---

## 最佳实践：AI 友好的项目目录结构

对于让 AI 辅助写代码，目录的**隔离度**越好，AI 越不容易改坏别的地方。前端推荐采用 Feature（按功能划分）架构，后端推荐 Domain（按领域划分）架构。

```text
d:\AI\Opendesign\
├── src-tauri/                 [1. 桌面端宿主]
│   ├── src/                   # Rust 核心（Tauri 生命周期、命令）
│   ├── capabilities/          # Tauri v2 权限能力声明
│   ├── icons/                 # Tauri 图标资源
│   ├── binaries/              # Python 打包后的 sidecar exe（发布阶段目标）
│   └── tauri.conf.json        # 核心配置文件
│
├── src/                       [2. React 前端层]
│   ├── components/            # 通用的哑组件（按钮、卡片容器）
│   ├── features/              # ⭐️ 按功能分桶（对 AI 最友好）
│   │   ├── chat/              # - ChatList, ChatBubble, MessageInput
│   │   ├── settings/          # - ApiKeyForm, ModelSelector
│   │   └── history/           # - SidebarList, ConversationManager
│   ├── hooks/                 # 通用 React Hooks
│   ├── services/              # API 客户端 (fetch 封装) 和 WebSocket 管理器
│   ├── store/                 # Zustand 全局强状态
│   └── App.tsx                # 路由 / 布局组装
│
├── backend/                   [3. Python 后端层]
│   ├── app/
│   │   ├── api/               # 暴露给前端的接口 (REST, WebSocket)
│   │   ├── core/              # 核心配置 (DB, 生命周期)
│   │   ├── runtime/           # ⭐️ 运行时编排层（Context/Config/Registry/Orchestrator）
│   │   ├── graphs/            # ⭐️ LangGraph 状态、节点、模板图
│   │   ├── tools/             # ⭐️ Tool Gateway + MCP Registry + Adapters
│   │   ├── state/             # Checkpointer / Store 挂载点
│   │   ├── telemetry/         # 统一事件与追踪标识
│   │   └── models/            # 会话与消息持久化模型
│   ├── tests/                 # 新架构测试（registry/gateway/orchestrator/lifecycle）
│   └── requirements.txt       # 依赖清单
│
├── docs/                      [4. 文档层]
│   └── decisions/             # 架构决策记录 (ADR)
│
└── package.json
```

---

## 重新调整后的里程碑计划

> **调整逻辑：平台能力 > 局部功能。先把“可扩展执行平台”做稳，再叠加领域能力和体验层。**

### 第一阶段：核心大脑跑通（纯后端 CLI / API，无前端 UI）

这是最关键的一环。你可以向 AI 下达诸如：“现在做 M2 里程碑，请只修改 `backend/app/tools/` 并补 `tests/test_tool_gateway.py`，不要改 UI。” 的明确指令。

* **✅ M0：环境准备**：Node.js / Python / Rust / Cargo 基础工具链检查。
* **✅ M1：后端基础骨架与通信链路**：
  * 搭建 FastAPI + WebSocket + 会话持久化基础。
  * 建立健康检查与基础生命周期管理。
* **✅ M2：全新单轨架构重构（已完成）**：
  * 删除旧 `engine/mcp/services` 旧链路，不保留兼容层。
  * 建立 `runtime + graphs + tools + state + telemetry` 新分层。
  * 建立 Graph Registry 与 Orchestrator 统一执行入口。
* **✅ M3：工具网关与模板图落地（已完成）**：
  * 完成 Tool Gateway、MCP Registry、本地 Adapter 栈。
  * 完成 `design` 与 `qa` 模板图注册并可运行。
* **🟡 M4：真实 MCP / 模型策略生产化（进行中）**：
  * 当前：本地 adapter + 远程 MCP 客户端框架已具备。
  * 下一步：按环境配置接入真实多 MCP Server 与鉴权策略。

### 第二阶段：桌面底座与连通（功能可用模式）

平台后端稳定后，继续完善桌面落地与端到端体验。

* **✅ M5：前端脚手架与基础对话 UI**：
  * 初始化 Tauri + React，用 Ant Design 堆出输入框和消息列表（先不追求美观，能收发消息即可）。
  * 把前端的 WebSocket 连上后端统一执行入口。
* **🟡 M6：Tauri Sidecar 自启动组装（进行中）**：
  * 已完成：Tauri 桌面壳开发模式可运行，生命周期回收逻辑就位。
  * 进行中：用 PyInstaller 打包 Python 后端并纳入安装包分发，让用户双击应用时自动后台拉起 FastAPI（发布态闭环）。

### 第三阶段：产品化打磨（颜值与细节）

核心框架已定死了，现在可以随便让 AI 发挥前端审美。

* **🏁 M7：多对话管理（侧边栏）**：基于 SQLite + Zustand，实现历史对话的持久化保存、切换。
* **🏁 M8：设置与权限配置**：用户自定义 API Key、模型选择、MCP 服务配置与提示词策略设置。
* **🏁 M9：UI 深度美化与领域视图设计**：
  * 重构聊天气泡、暗色模式，支持 Markdown 代码高亮。
  * **土木专属美化**：不是纯文本输出，而是将结构校验结果渲染成“Ant Design 参数对比表格”，体验直接媲美专业级软件。

### 第四阶段：发布投产

* **🏁 M10：打包与分发**：生成 Windows 可执行安装包（MSI/EXE），并在空白机器上做断网和无依赖环境测试。

---

## 如何给 AI 派发任务清单（Workflow 示例）

按照这个计划，你未来可以这样给 AI 下达任务指令（针对具体的一个里程碑）：

> **系统提示设定**："我正在开发 OpenDesign 项目，我们处于 M4 里程碑（真实多 MCP 接入）。请查阅 `docs/PLAN.md` 和 `docs/architecture/backend-architecture-v2.md`。"
> **你的任务指令**："今天请只修改 `backend/app/tools/` 与 `backend/app/runtime/`，接入第二个 MCP server 并补充 `tests/test_tool_gateway.py`。禁止新增兼容层，禁止改前端。"

这种**分领域分堆**的代码管理，和**先查核心难点**的开发顺序，是让大模型高效敲代码并且极大减少幻觉引发 Bug 的不二法门。

---

## 待决事项

> [!WARNING]
> 以下事项请在开发过程中逐步确认：

1. **真实 MCP 服务编排**：确定生产环境 MCP_SERVERS_JSON（连接方式、鉴权、超时、重试策略）。
2. **模型路由策略**：确定默认模型、复杂任务升级模型与失败降级策略。
3. **持久化策略**：确认 checkpointer 从内存版升级为 sqlite/postgres 的时点。
4. **打包工具**：当前选择 PyInstaller。如需换 Nuitka，在 M6 阶段决定。

## 决策文档索引

| 编号    | 文档                                                   | 状态                    |
| ------- | ------------------------------------------------------ | ----------------------- |
| ADR-001 | [技术栈选型](decisions/001-tech-stack.md)                 | ✅ 已接受               |
| ADR-002 | [产品可行性分析](decisions/002-feasibility-analysis.md)   | 🚧 持续打磨（商业化版） |
| ADR-003 | [知识库选型](decisions/003-knowledge-base-selection.md)   | ✅ 已决策               |
| ADR-004 | [有限元软件选型](decisions/004-fem-software-selection.md) | ✅ 已决策               |
