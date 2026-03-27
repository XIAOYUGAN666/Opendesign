# OpenDesign — 渐进式开发计划

> **产品定位**：基于 Neo4j 知识图谱 + LangGraph Agent + MCP 控制有限元软件的土木工程智能设计助手。
>
> **AI 辅助开发哲学**：
>
> 1. **核心逻辑先行，UI 在后**：最难啃的骨头（知识库查询、MCP操控有限元软件）写成脱离 GUI 也能跑的纯 Python 脚本，用 Pytest 验证通过后，再套 UI。
> 2. **领域驱动模型（DDD）**：目录结构按业务领域划分，方便直接给大模型发指令（如：“只看 `backend/app/mcp/` 目录，帮我写一个连接 RFEM 的客户端”）。

---

## 技术栈

| 层级        | 技术                         | 版本                  | 部署位置        |
| ----------- | ---------------------------- | --------------------- | --------------- |
| 桌面框架    | Tauri v2                     | latest                | 客户端          |
| 前端        | React + TypeScript + Vite    | React 18.3+, Vite 5.4+ | 客户端          |
| UI 组件库   | Ant Design                   | 5.x                   | 客户端          |
| 状态管理    | Zustand                      | 4.5+                  | 客户端          |
| 后端        | FastAPI + Uvicorn            | FastAPI 0.115+        | 客户端          |
| AI 框架     | LangChain + LangGraph        | 0.3+                  | 客户端          |
| 知识库      | Neo4j                        | 5.x+                  | ☁️ 云端服务器 |
| 有限元软件  | Dlubal RFEM 6（官方 MCP）    | v6.13+                | 客户端          |
| 工具协议    | MCP (Model Context Protocol) | —                    | 客户端 ↔ RFEM  |
| Python 打包 | PyInstaller                  | 6.x（计划）           | 客户端          |

---

## 当前落地状态（2026-03-27）

- 已完成：M0~M5，后端工作流、前端基础对话与步骤追踪、规范问答分支、中止控制均已联调通过。
- 已完成：Tauri 开发链路可运行，`tauri dev` 可启动桌面壳。
- 当前形态：桌面壳对后端 sidecar 采用“可选启动”（sidecar 缺失不阻塞窗口打开）。
- 待收口：M6 的“Python sidecar 打包并随安装包分发”尚未完全落地，仍需补齐发布态的 `externalBin` 产物链路。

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
│   │   ├── core/              # 核心配置 (Config, Logging, Exceptions)
│   │   ├── engine/            # ⭐️ Agent 核心层 (LangGraph Workflows)
│   │   │   └── skills/        # 🛠️ Agent 技能库 (Tools)，如查规范、画模型
│   │   ├── mcp/               # ⭐️ MCP 客户端封装 (专门对接 RFEM)
│   │   ├── services/          # 第三方服务对接 (Neo4j Cypher 执行器)
│   │   └── models/            # Pydantic 数据模式 (前后端通信契约)
│   ├── tests/                 # ⭐️ 极其重要：AI 写的纯后端单元测试
│   └── requirements.txt       # 依赖清单
│
├── docs/                      [4. 文档层]
│   └── decisions/             # 架构决策记录 (ADR)
│
└── package.json
```

---

## 重新调整后的里程碑计划

> **调整逻辑：业务价值 > 炫酷界面。先把图数据库和有限元软件连通（最难也最核心），再做漂亮的聊天界面，避免做好了 UI 发现核心技术打不通。**

### 第一阶段：核心大脑跑通（纯后端 CLI / API，无前端 UI）

这是最关键的一环。你可以向 AI 下达诸如：“现在做 M2 里程碑，请只修改 `backend/app/services/neo4j` 目录的代码，并写一个 `tests/test_neo4j.py` 让我运行验证。” 的明确指令。

* **✅ M0：环境准备**：Node.js / Python / Rust / Cargo 基础工具链检查。
* **✅ M1：后端工程骨架与基础 LLM 流式对话**：
  * 搭建 FastAPI 纯后端骨架。
  * 通过写一个极简的 Web 端点或终端脚本，验证大模型流式输出能力。
* **✅ M2：Neo4j 知识库联通与检索技能**：
  * 部署云端 Neo4j，录入几条标准混凝土节点数据。
  * 编写 Python 的 Neo4j Client，验证能用 Cypher 查出正确参数。
  * 🛠️ **封装 Skills**：`query_standard_value`（规范查询技能）。
* **✅ M3：Dlubal RFEM MCP 联通与控制技能**：
  * 编写 MCP Client 连接本地 RFEM 的 Server。
  * 验证通过 Python 脚本让 RFEM 自动画一根梁出来。
  * 🛠️ **封装 Skills**：`create_node`, `create_beam`, `run_static_analysis`, `get_element_forces`（建模与分析技能）。
* **✅ M4：LangGraph Agent 业务工作流集成**：
  * 组装 M2 和 M3 的技能，写入 Agent 工具箱。
  * 编写硬编码的 Python 逻辑校验函数。
  * 🛠️ **封装 Skills**：`check_capacity`（工程校核技能）。
  * 实现控制台终端里的**完美闭环**：在黑框里输入指令，Agent 先调检索技能查规范，接着调建模技能画图，调分析技能计算，最后调校核技能输出结果。

### 第二阶段：桌面底座与连通（功能可用模式）

有了无敌的后端大脑，开始给它套一个桌面壳子。

* **✅ M5：前端脚手架与基础对话 UI**：
  * 初始化 Tauri + React，用 Ant Design 堆出输入框和消息列表（先不追求美观，能收发消息即可）。
  * 把前端的 WebSocket 连上 M4 的 LangGraph 接口。
* **🟡 M6：Tauri Sidecar 自启动组装（进行中）**：
  * 已完成：Tauri 桌面壳开发模式可运行，生命周期回收逻辑就位。
  * 进行中：用 PyInstaller 打包 Python 后端并纳入安装包分发，让用户双击应用时自动后台拉起 FastAPI（发布态闭环）。

### 第三阶段：产品化打磨（颜值与细节）

核心框架已定死了，现在可以随便让 AI 发挥前端审美。

* **🏁 M7：多对话管理（侧边栏）**：基于 SQLite + Zustand，实现历史对话的持久化保存、切换。
* **🏁 M8：设置与权限配置**：用户自定义 API Key、模型选择、大模型提示词微调设置。
* **🏁 M9：UI 深度美化与领域视图设计**：
  * 重构聊天气泡、暗色模式，支持 Markdown 代码高亮。
  * **土木专属美化**：不是纯文本输出，而是将结构校验结果渲染成“Ant Design 参数对比表格”，体验直接媲美专业级软件。

### 第四阶段：发布投产

* **🏁 M10：打包与分发**：生成 Windows 可执行安装包（MSI/EXE），并在空白机器上做断网和无依赖环境测试。

---

## 如何给 AI 派发任务清单（Workflow 示例）

按照这个计划，你未来可以这样给 AI 下达任务指令（针对具体的一个里程碑）：

> **系统提示设定**："我正在开发 OpenDesign 项目，我们处于第一阶段的 M3 里程碑（连通 RFEM MCP）。请查阅 `docs/PLAN.md` 熟悉架构。"
> **你的任务指令**："今天你的任务是实现 `backend/app/mcp/rfem_client.py`。这是官方 MCP 工具的手册内容 [粘贴手册]。请写出客户端代码，并额外写一个 `tests/test_rfem.py` 测试文件。无需关心前端代码。"

这种**分领域分堆**的代码管理，和**先查核心难点**的开发顺序，是让大模型高效敲代码并且极大减少幻觉引发 Bug 的不二法门。

---

## 待决事项

> [!WARNING]
> 以下事项请在开发过程中逐步确认：

1. **LLM 提供者**：当前默认 OpenAI (gpt-4o-mini)。如需支持 DeepSeek / Anthropic / 本地模型，在 M1 阶段告知即可。
2. **打包工具**：当前选择 PyInstaller。如需换 Nuitka，在 M6 阶段决定。

## 决策文档索引

| 编号    | 文档                                                   | 状态                    |
| ------- | ------------------------------------------------------ | ----------------------- |
| ADR-001 | [技术栈选型](decisions/001-tech-stack.md)                 | ✅ 已接受               |
| ADR-002 | [产品可行性分析](decisions/002-feasibility-analysis.md)   | 🚧 持续打磨（商业化版） |
| ADR-003 | [知识库选型](decisions/003-knowledge-base-selection.md)   | ✅ 已决策               |
| ADR-004 | [有限元软件选型](decisions/004-fem-software-selection.md) | ✅ 已决策               |
