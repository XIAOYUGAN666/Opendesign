---
description: "功能实现的任务列表"
---

# Tasks: OpenDesign 木结构智能设计助手

**输入**: 来自 `/specs/001-intelligent-design-assistant/` 的设计文档
**前置条件**: plan.md (必备), spec.md (必备，用于提取用户故事), research.md, data-model.md, contracts/

**测试要求**: 根据项目宪法原则 IV (严格的测试驱动)，自动化测试对于所有功能都是 **强制性 (MANDATORY)** 的。测试任务必须在功能实现之前或同时被编写并执行。

**组织结构**: 任务按用户故事 (User Story) 进行分组，以确保每个用户故事都能被独立开发和测试。

## 格式说明: `[ID] [P?] [Story] 任务描述与文件路径`

- **[P]**: 可并行执行的任务（修改不同的文件，无前置阻塞依赖）
- **[Story]**: 该任务所属的用户故事标签（例如：US1, US2, US3）
- 每项任务的描述中必须包含确切的文件路径

## 路径约定

- **Tauri 宿主端**: `src-tauri/src/`
- **React 前端**: `src/`
- **Python 后端**: `backend/app/`, `backend/tests/`

---

## 阶段 1: 基础设施配置 (Setup)

**目标**: 项目初始化与基础架构结构搭建

- [x] T001 创建项目核心目录结构 (src-tauri, src, backend)
- [x] T002 在 `package.json` 中初始化 React 前端（引入 Vite, Ant Design 和 Zustand）
- [x] T003 在 `backend/` 目录下初始化 Python 虚拟环境 (venv) 和依赖配置文件，并创建 `.env.example` 环境变量模板
- [x] T004 在 `backend/requirements.txt` 中配置 Python 后端依赖（包括 FastAPI, LangGraph, Neo4j, pytest 等）
- [x] T005 [P] 为 TypeScript 和 Python 代码分别配置 Linting 与格式化工具

---

## 阶段 2: 基础前置功能 (Foundational)

**目标**: 所有基本用户故事开发前 **必须优先完成** 的底层通用基础设施建设

**⚠️ 关键阻塞点**: 只有此阶段完成，才能正式启动业务特性的并行开发。

- [x] T005.1 追加配置进阶持久化层所需的依赖库 (langgraph-checkpoint-sqlite, sqlalchemy, aiosqlite)
- [x] T006 在 `backend/app/core/db.py` 中运用 SQLAlchemy 和 aiosqlite 配置 SQLite 数据库用于持久化对话会话与消息
- [ ] T007 [P] 在 `backend/app/models/` 目录建立核心数据流实体模型 (ChatSession, Message 等)
- [ ] T008 [P] 在 `backend/app/api/` 目录下搭建 API 基础路由和全局 WebSocket 状态管理器 (ConnectionManager) 层结构
- [ ] T009 在 `backend/app/services/neo4j_config.py` 内部完成 Neo4j 驱动连接方案的初始化
- [ ] T010 在 `src/components/` 和 `src/store/` 分别搭建基础对话 UI 布局模板和 Zustand 全局状态
- [ ] T011 在前端 Hook `src/hooks/useChat.ts` 中实现客户端至后端 `/ws/chat` 的 WebSocket 握手通讯

**检查点 (Checkpoint)**: 基础设施搭建完毕 —— 业务级故事此刻已可启动并行开发。

---

## 阶段 3: 用户故事 1 - 端到端单构件智能设计 (优先度: P1) 🎯 MVP

**业务目标**: 工程师使用自然语言输入木梁设计条件，系统自动查询规范、调用 MCP 控制本机 RFEM 进行建模与内力计算、完成结构校核，并在结果超限时自动增大参数不断迭代直到符合规范要求。前端提供实时运行步骤追踪。

**独立测试准则**: 脱离 UI，能够在后端独立运行 pytest 驱动的流程图测试。前端可观察到 Step Tracker 精确追踪当前后台步骤并成功展示最终计算报告。

### US1 测试任务 (强制执行) ⚠️

- [ ] T012 [P] [US1] 在 `backend/tests/test_neo4j_service.py` 编写针对 `query_timber_code` 查询接口的独立单元测试
- [ ] T013 [P] [US1] 在 `backend/tests/test_workflow.py` 编写涵盖多工具状态转移与单次迭代闭环的 LangGraph 集成测试

### US1 开发实现机制

- [ ] T014 [P] [US1] 在 `backend/app/services/neo4j_service.py` 中实现 Neo4j 知识库参数查询节点 `query_timber_code`
- [ ] T015 [US1] 在 `backend/app/mcp/rfem_client.py` 封装并对接 Dlubal RFEM 6 的 MCP 规范模型操控客户端
- [ ] T016 [US1] 在 `backend/app/engine/nodes.py` 建立囊括跨度和截面的 GB50005 限值（抗弯承载力、挠度等）校核计算节点
- [ ] T017 [US1] 在 `backend/app/engine/workflow.py` 统筹构建并连接 LangGraph 核心状态机及路由分发流
- [ ] T018 [US1] 在 `src/features/chat/StepTracker.tsx` 前端项目中编写执行进度条（Step Tracker）视图组件
- [ ] T019 [US1] 在 `src/hooks/useChat.ts` 接入 WebSocket 的后端流式文本响应以及数据结构挂载点，联动给 Tracker
- [ ] T020 [US1] 在 `src/features/chat/Disclaimer.tsx` 新增并渲染含有“辅助参考及免责声明”的结构设计输出结果卡片

**检查点 (Checkpoint)**: 此时，最核心的单项迭代任务闭环应处于全面可用及完全可测状态。

---

## 阶段 4: 用户故事 2 - 规范知识查询与引证 (优先度: P2)

**业务目标**: 对不涉及物理模型计算的纯规范提问进行精准的 Neo4j 知识图谱检索引证并附带置信度及规范原编号展示。在工程师提供条件不足时（例如：只问挠度没说类别），主动触发反问及降级展示。

**独立测试准则**: 构造带条件或无条件的查询指令，检验图谱节点返回的参考引述是否为预期规范号。

### US2 测试任务 (强制执行) ⚠️

- [ ] T021 [P] [US2] 在 `backend/tests/test_references.py` 完善包含反向条件及残缺参数测试套件的数据匹配逻辑用例

### US2 开发实现机制

- [ ] T022 [US2] 扩容 `backend/app/services/neo4j_service.py`：支持对图库中的 `reference_code` 以及关联 `clause_number` 字段的抽取和打包
- [ ] T023 [US2] 改造 `backend/app/engine/nodes.py`：对问答图谱加入无法满足前置请求时的多分支（Multi-branch）阻断及反向追问逻辑
- [ ] T024 [US2] 更新 `src/features/chat/ReferenceView.tsx`：为纯规范问答的回复增制带引用高亮的专业展示容器

**检查点 (Checkpoint)**: 用户故事并肩运行，纯问答对话不再意外调起不必要的 RFEM 动作流程。

---

## 阶段 5: 用户故事 3 - 多轮对话迭代与任务打断 (优先度: P2)

**业务目标**: 继承前轮建立好的有限元模型与上下文ID（模型参数的二次修改），并不允许系统进行无休止算力拉跨。应提供“紧急中止”前端操控将任意后台生成强迫截断。

**独立测试准则**: 模拟计算死循环，点击前端界面的中止后能够强制释放连接并不崩溃。

### US3 测试任务 (强制执行) ⚠️

- [ ] T025 [P] [US3] 在 `backend/tests/test_interruption.py` 中测试发送系统信号给节点导致任务立刻跳出的安全逃逸模式

### US3 开发实现机制

- [ ] T026 [P] [US3] 在会话信息集 `backend/app/models/session.py` 持久化绑定每轮的 `active_rfem_model_id` 指针变量
- [ ] T027 [P] [US3] 在 UI 大纲 `src/features/chat/ChatControls.tsx` 植入位于右下角/底座附近的“停止生成”阻断执行按钮
- [ ] T028 [US3] 在 `backend/app/api/websocket.py` 后置接收特定 Abort 同步指令以终止 LangGraph Graph 的内存常驻及迭代闭环

**检查点 (Checkpoint)**: 所有规划的用户逻辑主任务线完毕。

---

## 阶段 6: 用户故事 4 - 生命周期管理 (优先度: P3)

**业务目标**: Tauri 原生壳拉起与销毁时无缝伴随 Python API Server 后端的启停，杜绝发生因意外杀软引起的服务独立“挂起尸体”。前端状态灯指示底座是否已经 Ready 完毕。

**独立测试准则**: 不依赖任何终端 CLI 面板，反复执行 Tauri 编译包应用并从系统托盘或任务管理器排查。

### US4 测试任务 (强制执行) ⚠️

- [ ] T029 [P] [US4] 在 `backend/tests/test_lifecycle.py` 中编写集成测试验证后端服务对 SIGTERM 终止信号的退出响应逻辑

### US4 开发实现机制

- [ ] T030 [US4] 修改桌面版总配 `src-tauri/tauri.conf.json`：声明注入 Tauri Sidecar 使启动捆绑并后台驻留 Python 端
- [ ] T031 [US4] 在 `src-tauri/src/main.rs` 中增注事件监听系统（Exit hook），以便退出前释放并回收下属的所有 API 子进程句柄
- [ ] T032 [P] [US4] 封装 `src/components/StatusBar.tsx`：增加长轮询或初次握手确认后台引擎活体的 "Backend Ready" 在线灯指示器

---

## 阶段 7: 代码打磨及跨域全局事务 (Polish & Cross-Cutting)

**目标**: 对可能发生的边界、人机异步冲撞等边缘用例进行加固。

- [ ] T033 加固 `backend/app/mcp/rfem_client.py` 容错层：引入节点对象的哈希查验（Checksum校验），防范带外冲突
- [ ] T034 为 `backend/app/mcp/rfem_client.py` 补充心跳机制与断线重连，当 RFEM Server 连接丢失时触发安全逃逸及前端报错 (覆盖 FR-011)
- [ ] T035 加固 `backend/app/engine/workflow.py` 引擎层：当分析结果异常陷入“无法收敛（Singularity Matrix）”时优雅跳出循环并暴露错误
- [ ] T036 在 `docs/PROGRESS.md` 及文档核心库对整体架构进行串门集成跑通汇总记录
