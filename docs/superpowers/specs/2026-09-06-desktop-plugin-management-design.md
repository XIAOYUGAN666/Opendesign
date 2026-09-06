# Desktop 插件管理与 RFEM 首包设计

状态：初步 Spec，供迭代讨论；尚未批准实施，不代表当前能力。

初稿日期：2026-09-06；复核日期：2026-09-07。职责范围：Desktop Frontend、Tauri Core、Agent Server、MCP Provider、documentation/testing。

本文依据当前工作树、现有架构和官方文档整理。用户要求先形成完整思路，因此未逐项提问；以下“建议”“默认”均为本稿提出的设计选择。此次交付仅新增本文，不改产品代码，不搬动目录，不安装软件。

## 1. 希望形成的产品体验

OpenDesign 左侧在“新对话”下面增加“插件”。用户进入插件页面，看到首个插件 **Dlubal RFEM**，查看介绍、运行条件和工具，点击安装，将插件运行包安装到本机；完成配置后启动，随后在对话中使用已启用的工具。用户可以停止插件、调整工具选择与审批方式、查看错误，以及卸载插件。

推荐的完整路径是：

```text
侧边栏“插件”
  → 插件目录 /plugins
  → Dlubal RFEM 详情
  → 安装运行包
  → 检查 RFEM 配置
  → 启动本地 MCP Provider
  → Tauri 登记连接到 Agent Server
  → Agent Server 通过标准 MCP 发现工具
  → 用户选择工具和审批方式
  → 对话发起 run
  → Agent 审批与调用 → MCP Provider → RFEM API
  → 返回执行结果与验证证据
```

这里的插件是 OpenDesign 的可安装能力包。首包内含 RFEM MCP Provider；安装该包不会安装 RFEM 商业软件，也不会取得 RFEM license、API key 或自动打开用户的工程模型。

### 1.1 本稿的主要建议

| 问题 | 建议默认值 |
| --- | --- |
| 公开页面地址 | `/plugins` |
| App Router 目录 | `apps/desktop/src/app/(plugin)/plugins/page.tsx` |
| 后端插件源码目录 | `apps/backend/plugins/<plugin-id>/`，首包为 `dlubal-rfem/` |
| 第一阶段平台 | Windows x64、单个本地用户、第一方受信任插件 |
| 安装对象 | 固定版本、带独立 Python runtime 的发布归档，优先验证 PyInstaller one-folder 方案 |
| 安装位置 | Tauri 解析的用户应用数据目录，不在源码仓库或 RFEM 安装目录 |
| 进程 owner | Tauri；前端只提交用户意图 |
| MCP transport | 现有 Streamable HTTP，loopback `/mcp` |
| 稳定连接 | 固定插件 ID、持久 connector instance ID、持久端口；冲突有明确恢复流程 |
| 工具和权限 owner | Agent Server；schema 继续由 Provider 的标准 MCP 提供 |
| Agent 动态接入 | LangGraph 官方 `http.app` 扩展上的窄管理接口，复用现有 MCP middleware |
| 安装后行为 | 已安装、未启动；用户单独点击“启动” |
| 自动启动 | 首版不提供；退出 OpenDesign 时回收其拥有的插件进程 |
| 首个可交付闭环 | 真实安装、启动、预览、选择、只读调用、停止、重启恢复 |
| 写入能力 | 完成前端 interrupt/resume 审批和真实 RFEM 验证后开放 |

## 2. 当前项目已经有什么

本节是代码核查结论，不是新增能力清单。版本来自本次读取的 package/lock 文件，不要求为本功能升级到官网最新版本。

### 2.1 当前技术栈

| 层 | 当前组合 | 事实源 |
| --- | --- | --- |
| Desktop UI | Next.js 16.3.3、React 19.2.8、TypeScript 6.0.3、Tailwind CSS 4.3.3、shadcn 4.19.1、Base UI 1.7.0 | [package.json](../../../apps/desktop/package.json)、[pnpm-lock.yaml](../../../apps/desktop/pnpm-lock.yaml) |
| Assistant UI | `@assistant-ui/react` 0.15.17、`@assistant-ui/react-langchain` 0.0.28、LangGraph JS SDK 1.9.25 | 同上；[MyAssistant.tsx](../../../apps/desktop/src/components/MyAssistant.tsx) |
| Desktop Host | Tauri 2.11.2、Rust、Tokio、serde、Windows process tree 管理 | [Cargo.toml](../../../apps/desktop/src-tauri/Cargo.toml)、[Cargo.lock](../../../apps/desktop/src-tauri/Cargo.lock) |
| Agent Server | Python 3.12.10、Deep Agents 0.6.10、LangChain 1.3.11、LangGraph 1.2.6、LangGraph CLI 0.4.30、`langchain-mcp-adapters` 0.3.0 | [Agent pyproject](../../../apps/backend/agent-server/pyproject.toml)、[Agent lock](../../../apps/backend/agent-server/uv.lock) |
| RFEM Provider | distribution `dlubal-rfem-mcp` 0.3.0、FastMCP 3.4.4、MCP SDK 1.27.2、Pydantic 2.11.7、`dlubal.api` 2.14.13 | [Provider pyproject](../../../apps/backend/mcp-providers/dlubal-rfem/pyproject.toml)、[Provider lock](../../../apps/backend/mcp-providers/dlubal-rfem/uv.lock) |

### 2.2 已有能力与缺口

| 能力 | 当前事实 | 对本设计的影响 |
| --- | --- | --- |
| 页面与侧边栏 | Root Layout 共享标题栏、侧边栏和唯一 assistant-ui runtime；目前对话 URL 为 `/` | 插件页面放在同一 Root Layout 下 |
| 静态导出 | Next `output: "export"`，Tauri production 加载 `out/` | 不能用需要 Next server 的安装 API、Server Action |
| 新对话与历史 | 使用 assistant-ui primitives 切换线程，没有 Next 页面导航 | 从插件页点击新对话或历史时，还须回到 `/` |
| Agent lifecycle | Tauri 固定启动开发态 `uv run langgraph dev`，查询 readiness、显式 retry、退出清理 | 已有技术基础，但不等于插件 lifecycle |
| 插件安装与启停 | 未实现 | 新增 Host 管理职责和受管安装目录 |
| RFEM MCP endpoint | `__main__.py` 使用 `http`、`127.0.0.1`、`PORT` 默认 8765、`/mcp` | 保留 transport，新增受管端口和连接认证 |
| MCP discovery | Agent 从已校验 `.mcp.json` 读取 loopback HTTP/SSE entries，经官方 adapters 发现工具 | 保留 discovery，扩展动态 connection source |
| 工具审批 | 后端已有 `always_allow`、`ask`、`block`，按 connector/tool 存入 LangGraph Store | 复用审批 owner；前端审批闭环仍缺失 |
| 工具选择 | 当前 `block` 在调用时拦截，不等于从模型可见工具中移除 | 需要明确“启用”和“审批”两种语义 |
| HTTP 管理入口 | `langgraph.json` 只有 CORS，没有 `http.app` | 插件连接登记、工具列表、策略编辑均须新增 |
| RFEM 本地适配 | 已有 session、一次性 worker、单飞、deadline、输出限制 | 继续由 Provider 拥有，强停后不能声称工程操作回滚 |
| 产品打包 | Tauri `bundle.active=false`，Agent 启动仍依赖源码 cwd 与 uv | 插件发布包和完整 Desktop 生产安装器都是缺口 |

关键 source：[Root Layout](../../../apps/desktop/src/app/layout.tsx)、[Sidebar](../../../apps/desktop/src/components/app-sidebar.tsx)、[Next config](../../../apps/desktop/next.config.mjs)、[Tauri config](../../../apps/desktop/src-tauri/tauri.conf.json)、[Tauri launcher](../../../apps/desktop/src-tauri/src/agent_server/launcher.rs)、[MCP config](../../../apps/backend/agent-server/app/agent/params/middleware/runtime/mcp_config.py)、[MCP middleware](../../../apps/backend/agent-server/app/agent/params/middleware/runtime/mcp.py)、[审批 middleware](../../../apps/backend/agent-server/app/agent/params/middleware/approval/middleware.py)。

### 2.3 首包真实工具数量

当前 [tools.py](../../../apps/backend/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/tools.py) 注册三个 MCP 工具：

| Native tool name | 页面用途 | 首期建议 |
| --- | --- | --- |
| `health_check` | 查看 Provider/RFEM 配置与连接诊断 | 可启用，作为首个真实调用 |
| `inspect_rfem_api` | 查询 RFEM SDK 的类型与 API 参考 | 可启用；不要求执行工程修改 |
| `run_rfem_script` | 执行 RFEM Python 脚本 | 展示风险；审批 UI 接通前不可启用 |

`inspect_rfem_api` 返回的 SDK 方法不能自动当作几百个独立 MCP 工具。“选择 `run_rfem_script`”也不能解释成只允许某几个 RFEM 方法；它当前是广泛的脚本执行入口。若未来需要对象级、方法级授权，应由 Provider 设计实际 typed tools，并单独评审，不能靠前端列表制造权限已经细分的假象。

## 3. 官方组合与方案取舍

### 3.1 推荐方案

保留 **Next.js + assistant-ui + Tauri + LangGraph/Deep Agents + FastMCP**，增加一个由 Tauri 拥有的插件管理模块。Plugin 是交付单位，MCP 是工具通信协议；二者各自解决不同问题。

| 方案 | 优点 | 代价 | 本稿结论 |
| --- | --- | --- | --- |
| Tauri 管理独立发布包；Agent 运行时发现 MCP | 符合安装/启停体验；Provider 隔离；便于扩展第二个软件 | 需要包构建、安装事务、连接同步 | 推荐 |
| Tauri 调用 uv，安装源码/wheel 和依赖 | 贴近现有 Python 开发方式 | 终端用户首次安装依赖网络、Python provisioning 和锁文件策略；不能只复制 `.venv` | 作为构建验证失败后的明确替代设计，不静默切换 |
| 先建设通用 Marketplace、Business API 或 MCP Gateway | 可扩展远程分发和集中治理 | 大幅扩大当前范围，新增持久服务和权限边界 | 首版不采用 |

Tauri 官方支持随应用发布 external binaries，并提到可用 PyInstaller 打包 Python 服务；`externalBin` 是构建时打包机制，**不会自动提供运行时插件下载、升级或卸载**。这里的动态包安装是 OpenDesign 自己的 Host 职责；启动已下载的程序应在 Rust 内校验固定入口，不向 WebView 开放通用 shell。[Tauri sidecar](https://v2.tauri.app/develop/sidecar/)

PyInstaller one-folder 会把解释器和依赖打包到一个目录，适合作为首包实验方向；必须在目标 Windows 上构建，并验证 Dlubal SDK、gRPC、动态导入和 worker 启动。官网能证明打包机制，不能证明当前 RFEM 包已能打包运行。[PyInstaller 工作方式](https://pyinstaller.org/en/stable/operating-mode.html)

### 3.2 可以借鉴 Codex 的部分

Codex 官方把 plugin 作为可复用能力包，可以包含 skills 和 connectors；官方构建指南使用 `.codex-plugin/plugin.json` 描述包，并支持从本地 marketplace 测试。当前本机 Superpowers 包也具有 manifest、assets 和 skills 目录。这支持借鉴“目录发现 → 查看能力 → 安装 → 使用”的产品组织方式。[Codex Plugins](https://learn.chatgpt.com/docs/plugins)、[Build plugins](https://learn.chatgpt.com/docs/build-plugins)

OpenDesign 首版借鉴包身份、版本、展示信息、能力预览和安装状态的分离。不会直接读取用户的 Codex 插件缓存，也不宣称兼容 Codex 的包格式。Codex 文档没有替本项目定义 Windows RFEM 安装器、进程监督、端口分配或工程审批；这些必须由本项目明确设计。

首包仅打包 MCP Provider 和必要资源。skills、hooks、任意前端代码、跨插件依赖、第三方市场、远程 OAuth connector 均留到后续有真实需求时扩展。

### 3.3 动态接入方案

推荐通过 LangGraph 官方 `http.app` 扩展增加 **Agent runtime 管理接口**。它只接收 MCP connection、查询 discovery、管理工具选择与审批策略，不承载插件安装、不代理 model stream，也不创建 Business API 数据库。[LangGraph custom routes](https://docs.langchain.com/langsmith/custom-routes)

另一条路径是由 Tauri 写 FastMCP/MCP client 支持的配置文件，让当前 Agent source 重新加载；但本项目当前禁止 Host 写 Agent 私有文件，现有 `.mcp.json` 又禁止 credential 与选择字段。为了明确认证、更新确认和失败恢复，本稿优先选择窄 HTTP contract。它是**拟议的通信边界扩展**，不是现有接口，更不是 MCP 标准新增的管理方法。

## 4. 所有权与通信

### 4.1 术语

| 名称 | 含义 | 示例 |
| --- | --- | --- |
| Plugin package | 可安装的领域能力包 | `dlubal-rfem` |
| Package version | 同一包的不可变发布版本 | 从 Python project version 生成，不在多处手填 |
| Installation | 本用户本机安装记录 | 版本、平台、安装状态、当前活动版本 |
| Connector instance | Agent 识别本地连接的持久身份 | `ci_` 加 32 位十六进制，沿用现有 validator |
| Process generation | 某次启动实例 | 每次启动递增，防止旧事件覆盖新状态 |
| MCP Provider | 包内适配工程软件的运行服务 | `dlubal_rfem_mcp` |
| Tool identity | connector instance + native tool name | 某 RFEM 实例的 `health_check` |

首版一个 plugin ID 只有一个安装实例和一个活动版本。更新保留 connector instance ID 与显式用户偏好；彻底删除配置再重新安装会生成新身份，不自动继承旧的高风险授权。

### 4.2 Owner 表

| Owner | 权威内容 | 对外边界 |
| --- | --- | --- |
| Desktop Frontend | 页面、搜索筛选、用户操作、状态展示、审批提交 | typed Tauri IPC；现有 LangGraph SDK/HTTP |
| Tauri PluginManager | catalog 信任、安装文件、操作进度、版本、端口、child process、Host credential、运行连接发布 | 窄 commands/events；认证的 Agent 管理 HTTP |
| Agent Server | 活动工具 registry、连接可用性视图、工具选择、审批 policy、run/checkpoint/interrupt | LangGraph API、自定义 runtime routes、标准 MCP |
| Provider | typed tool schema、软件配置校验、RFEM session、worker、实际 API error | 标准 MCP tools/resources；transport auth |
| RFEM | 工程模型、计算和最终工程状态 | Dlubal 官方 API |

Tauri 安装记录不保存第二份 run 状态；Agent 不读取 Tauri 的安装数据库；Frontend 不保存权威进程状态；Provider 不读取 LangGraph Store。前端缓存和 release 预览都必须带来源与版本，不能覆盖真实 owner。

```mermaid
flowchart LR
  UI[Desktop 插件页面] -->|typed IPC| Host[Tauri PluginManager]
  Host -->|下载和验证| Catalog[受信任发布目录]
  Host -->|启动 停止 回收| Provider[RFEM MCP Provider]
  Host -->|认证 runtime HTTP| Agent[LangGraph Agent Server]
  Agent -->|MCP initialize / tools/list / tools/call| Provider
  Provider -->|Dlubal API| RFEM[RFEM]
  Chat[assistant-ui 对话] -->|LangGraph SDK 流和 resume| Agent
```

Tauri 对 Agent 管理接口的调用属于固定 operation adapter，不提供 URL、method、headers 可自由填写的通用 HTTP 代理。聊天流继续直接使用现有 SDK。

## 5. 页面与交互设计

### 5.1 导航与路由

侧边栏顺序为“新对话 → 插件 → 历史记录”。折叠时显示插件图标和中文 tooltip；当前路由有 active 样式。插件入口不依赖 Agent ready，Agent 故障时用户仍能安装、停止和诊断插件。

采用 `src/app/(plugin)/plugins/page.tsx`。括号目录是 Route Group，不进入 URL；直接创建 `(plugin)/page.tsx` 会与已有 `/` 冲突。[Next.js Route Groups](https://nextjs.org/docs/app/api-reference/file-conventions/route-groups)

首版详情使用 `/plugins` 内的 Dialog，列表状态保留。若需要可分享的详情选择，可后续增加 query 参数；不采用安装后才出现的 `[pluginId]` 动态导出路由。静态 export 无法预先生成安装时未知的路径。[Next.js Static Exports](https://nextjs.org/docs/app/guides/static-exports)

从 `/plugins` 点击新对话或历史项，既调用现有 assistant-ui primitive，也导航到 `/`。路由切换不创建第二个 `AssistantRuntimeProvider`，不主动停止正在运行的对话。插件页不渲染 Chat Layout 的 Artifact slot。

### 5.2 插件目录

参考用户图片中的目录布局：标题、说明、搜索、轻量筛选、插件卡片。首版筛选仅“全部 / 已安装”，只有一个包时不增加空的分类体系。

卡片展示名称、图标、简述、当前安装版本和主要状态。Dlubal RFEM 的文案明确它连接本机 RFEM 6。图标使用有来源和许可的素材；没有素材时使用通用插件图标，不伪造官方认证或合作关系。

### 5.3 详情 Dialog

参考用户图片的双栏组织：顶部图标、名称、说明、版本与主操作；左侧概览、运行条件、文档链接；右侧工具列表和策略。保留本项目 shadcn/Base UI 的 Dialog、Tabs、Collapsible、Checkbox、Button、Badge、ScrollArea 组合，遵循现有 Design System，不照搬参考图的品牌和低对比度文字。

右侧每项显示：工具名、Provider description、风险说明、启用开关、审批方式。展开后可查看 input schema；这些数据来自 MCP 返回值。MCP annotations 是 Provider 声明，不是安全证明；缺失或未知 annotations 归为“风险待确认”。

只读与写入分组可以作为阅读辅助；`run_rfem_script` 必须显示会执行脚本、可能更改模型。首版“工具预览”指查看能力，不包含让用户在插件页直接执行任意工具的 Playground。

### 5.4 状态与按钮

| 用户看到的状态 | 可用操作 | 说明 |
| --- | --- | --- |
| 未安装 | 安装、查看发布预览 | 不显示为可在对话中使用 |
| 下载 / 校验 / 安装中 | 查看进度、取消 | 离开页面不取消安装 |
| 已安装、未启动 | 配置、启动、卸载 | 完整安装事务已完成 |
| 启动中 | 查看进度 | 禁止重复启动 |
| 运行中、等待 Agent | 停止、重试连接 | 进程已启动，不代表工具已接入 |
| 已接入、RFEM 未就绪 | 诊断、配置、停止 | MCP 就绪与工程软件连接分开展示 |
| 已接入、可使用 | 调整工具、停止 | 以 Agent 确认的 revision 为准 |
| 正在停止 | 查看正在进行的调用 | 先停止接纳新调用 |
| 失败 | 明确原因、重试或修复 | 保留安装、运行、连接各自状态 |

内部至少分开 installation、process、Agent attachment 和 RFEM readiness 四个维度。RFEM 未运行不是“插件安装失败”；Agent 断线也不把完整安装记录变成未安装。

浏览器开发模式可以显示目录和明确标注的 fixture；原生安装/启停按钮显示“请在桌面应用中使用”。不调用不存在的 Tauri IPC，也不把 browser mock 作为本机安装成功。

## 6. 源码目录与包结构

### 6.1 拟议源码目录

以下为目标路径，尚未创建。`plugins` 是源码组织目录，每个包仍独立管理依赖和环境；`AGENTS.md`、`docs/` 是共同说明，不是插件条目。

```text
apps/
├── desktop/
│   ├── src/
│   │   ├── app/
│   │   │   ├── layout.tsx                 # 唯一全局壳
│   │   │   ├── (chat)/...                 # 现有对话与 Artifact
│   │   │   └── (plugin)/plugins/page.tsx   # /plugins 薄页面
│   │   ├── components/
│   │   │   ├── app-sidebar.tsx
│   │   │   └── plugins/
│   │   │       ├── plugins-page.tsx        # 目录与详情 composition
│   │   │       ├── plugin-detail.tsx       # 安装、配置、工具预览
│   │   │       └── __tests__/
│   │   ├── hooks/use-plugin-lifecycle.ts  # 查询/订阅，不拥有进程
│   │   └── lib/plugins/
│   │       ├── client.ts                  # 集中 typed IPC
│   │       └── generated/                # 从权威 contract 生成
│   └── src-tauri/
│       ├── src/
│       │   ├── lib.rs                     # composition/退出顺序
│       │   ├── agent_server/              # 原有 Agent lifecycle
│       │   └── plugins/
│       │       ├── mod.rs
│       │       ├── commands.rs            # 窄 IPC adapter
│       │       ├── types.rs               # Host DTO 权威定义
│       │       ├── catalog.rs             # 包元数据和信任
│       │       ├── installer.rs           # 安装事务
│       │       ├── lifecycle.rs           # 进程/端口/操作状态
│       │       └── agent_connection.rs    # 固定 Agent runtime HTTP
│       ├── permissions/                   # 显式 command ACL
│       └── tests/
└── backend/
    ├── agent-server/                      # 独立项目，保留目录
    │   ├── langgraph.json                 # 增加官方 http.app
    │   └── app/
    │       ├── runtime_api.py             # 窄 HTTP composition
    │       └── agent/params/middleware/
    │           ├── runtime/
    │           │   ├── mcp_config.py      # managed/file source 选择
    │           │   └── mcp.py             # 复用 discovery/工具注入
    │           └── approval/             # 复用 policy 与 Store
    └── plugins/                           # 从 mcp-providers 迁移
        ├── AGENTS.md
        ├── docs/
        └── dlubal-rfem/
            ├── pyproject.toml
            ├── uv.lock
            ├── README.md
            ├── .env.example              # 仅源码开发示例
            ├── dlubal_rfem_mcp/
            │   ├── __main__.py
            │   ├── server.py
            │   ├── settings.py
            │   ├── tools.py
            │   ├── worker.py
            │   └── ...
            ├── scripts/build-plugin.ps1  # 拟新增发布构建
            ├── packaging/                # 打包配置与必要 hook
            └── tests/
```

上述文件划分表达职责；实施时按实际大小合并，不为每个状态或请求额外创建私有 wrapper。Rust 进程树等纯 Host 能力确需复用时再提取，不能让 RFEM 业务进入 Agent lifecycle 模块。

### 6.2 保留的名称

源码父目录改为 `plugins`；包 ID 使用 `dlubal-rfem`。现有 Python distribution `dlubal-rfem-mcp`、module `dlubal_rfem_mcp` 和 MCP 原生工具名没有必要随目录一起改。`Provider` 继续作为架构角色使用，避免把协议边界也删掉。

用户可见产品、窗口、最终 binary 继续为 OpenDesign，application identifier 保持 `ai.opendesign.desktop`。新增内部字段、Store namespace、事件和环境变量采用职责名称。

## 7. 发布包与安装目录

### 7.1 两种目录必须分开

源码目录用于开发和构建；用户安装目录只包含版本化发布内容、安装记录和用户配置。不得把开发机的 `.env`、`.venv`、缓存、绝对路径、RFEM key 一并打包。

建议安装结构：

```text
<Tauri appLocalDataDir>/plugins/
├── installations.json                    # Host 私有、原子写入；保留卸载身份记录
├── operations/<operation-id>.json         # 安装事务 journal，崩溃恢复依据
├── packages/
│   └── dlubal-rfem/<version>/windows-x64/
│       ├── release.json                  # 构建生成的交付描述
│       ├── runtime/                      # exe + Python/native dependencies
│       ├── assets/
│       ├── tool-preview.json             # 构建生成，非权威运行时 schema
│       ├── configuration.schema.json     # 从 Provider Settings 生成的配置表单 schema
│       └── notices/                      # 包内依赖说明
├── data/<connector-instance-id>/          # 用户非秘密配置
├── secrets/                              # 仅 Host 解密的用户级加密内容
├── logs/<connector-instance-id>/          # 有界、脱敏
└── staging/<operation-id>/               # 下载/解包事务
```

路径以 Tauri path API 为准，不拼接中文用户名或硬编码 `C:\Users`。Agent 不读取这些文件。安装目录只允许应用自行管理的目标；卸载不触碰用户 RFEM、工程模型和 Agent thread/checkpoint。

### 7.2 元数据与单一事实源

标准 MCP 并未定义本项目所需的 Windows 安装事务。Host 需要最小交付描述，但它不能演变成第二套 MCP 工具协议。

建议继续由 `pyproject.toml` 的 project name/version/dependencies 拥有 Python 包身份；补充构建后，生成 `release.json` 和 catalog 条目。少量 Desktop 展示/启动信息可放在 project 的 `tool.desktop-plugin` 扩展表，字段在实施前由 Host typed model 定义。**这部分是拟议的应用交付 metadata，不是官方 MCP manifest，也不是已存在的配置。**

交付描述只需要包 ID、版本、平台、最低 Host contract 版本、相对可执行入口、固定启动模式、标准 MCP transport/path、图标/说明引用。发布 catalog 持有下载 URL、字节数和 SHA-256；归档不能用自己内部的 hash 证明自身可信。

工具参数/返回值、risk annotations 和 RFEM 配置字段由 Provider 的 Pydantic/FastMCP source 产生，不再手工写进 catalog。工具预览通过构建时标准 MCP `tools/list` 生成，标注版本和生成来源。未安装时显示“发布预览”；运行后用 Agent 发现的真实列表替换；安装但未启动时显示“上次发现”或“发布预览”，不把缓存称为在线状态。

`tools/list` 不包含 Provider Settings schema。启动前的配置表单单独读取归档内 `configuration.schema.json`：构建时由 Settings 生成可编辑字段、类型和 secret 标记，剔除真实 secret、机器路径默认值和 Host 保留字段。归档 digest 同时覆盖它；Host 通过受限 DTO 给前端，不开放任意文件读取。启动前只做结构校验，RFEM 配置语义与连接诊断仍由 Provider 完成。

### 7.3 信任与构建要求

首版 catalog 随 Desktop 构建发布，仅列允许的第一方 ID/版本/平台及固定 HTTPS artifact。用户点击安装只传 ID 与版本，不能传 URL、可执行路径、shell script 或任意参数。若以后允许独立更新 catalog，必须先增加可信签名和版本回退策略。

安装过程校验受信任 catalog 的 digest、平台与兼容版本；解包拒绝绝对路径、`..`、符号链接/reparse point 越界、重复覆盖、过大文件和解压体积超限。失败只清理本 operation 的 staging。更新新版本须先完整安装再切 active 指针，不能就地覆盖正在运行的旧文件。版本目录与安装记录不是一次文件系统原子操作：先持久化 operation journal，再发布完整不可变目录，最后原子替换 installation/active 记录；启动恢复按 journal 完成提交或回收孤立目录，拒绝残缺版本启动。

当前 Provider 没有正式 build-system/console entry；这两项及 release pipeline 须补齐。当前 `script_runner.py` 确实通过 `sys.executable -m dlubal_rfem_mcp.worker` 启动 worker；冻结后必须改成明确的 `--worker` dispatch 或独立 worker executable，不能误启动第二个 MCP server。P0 同时验证 server 和一次性 worker 的启动、正常退出、超时与树回收，不仅验证 MCP initialize。

## 8. 完整运行路径

### 8.1 打开页面

1. Root Layout 渲染现有 sidebar；点击“插件”导航 `/plugins`。
2. 前端订阅 Host event，再查询完整 snapshot；按 revision 丢弃旧事件，补齐订阅期间发生的变化。
3. Host 返回 catalog + 安装/进程摘要；Agent 不可用也能返回这些内容。
4. 用户展开详情；Agent ready 时通过窄 adapter 获取工具列表与偏好，否则展示有来源的缓存。

### 8.2 安装

1. 用户点击安装；前端发送 plugin ID、选定版本和 operation request ID。
2. Host 验证 catalog、平台、磁盘空间，获取该包互斥锁。同一 request 重试返回同一 operation。
3. 下载至 staging，逐步报告已下载字节；总大小未知时显示阶段进度，不伪造百分比。
4. 校验归档、解包、检查入口和 manifest。此阶段不执行安装包提供的任意 post-install script。
5. 按 journal 提交版本目录和安装记录，生成/恢复 connector instance ID，完成后状态为 installed/stopped。
6. 用户切页或 WebView 刷新不影响 Host operation；重新查询可继续观察。取消在事务提交前回收 staging，提交后返回已安装结果。

### 8.3 配置与启动

1. 详情页显示 RFEM prerequisites 与配置状态。默认沿用 Provider 已有的 Dlubal 官方 API key 配置发现；用户补充的 key 通过 secret setter 传 Host 加密保存，不在回读 DTO 中返回。
2. 非秘密配置字段仍由 Provider Settings 派生；Host 只保存并传递，Provider 做语义校验。受管模式禁用安装目录隐式 `.env` 查找，显式提供配置/环境；源码开发模式仍可保留现有 `.env`。
3. Host 创建新的 process generation，为该实例分配或复用已记录端口，并生成仅本次启动使用的 MCP credential。
4. Host 启动已验证的固定入口，绑定 `127.0.0.1`，放入自有 Windows Job Object，采集有界脱敏日志。
5. Host 确认自己的 child 仍存活，且通过 Windows 监听端口 owner 等证据确认该 socket 属于自有进程 generation，再把候选连接同步给 Agent。不能仅凭 TCP 可达就向占用者发送 MCP credential；该探测也不等于 MCP ready。
6. Agent 使用官方 MCP client 完成 initialize 和 `tools/list`，校验响应并确认 connector revision。Host 收到确认后页面才显示“已接入”。
7. 用户点击“检查连接”，经固定 `run_plugin_diagnostic` IPC → Agent 的 diagnostic operation → 标准 MCP `health_check`，得到 RFEM 诊断；不把没有打开 RFEM 当作 MCP transport 失败。`inspect_rfem_api` 等独立能力仍按自身前置条件可用。

配置有独立 revision。运行中保存配置或 key 后显示“下次启动生效”，只有经过正常停止/启动并确认新的 applied configuration revision 后才视为生效。端口、可执行入口、managed 模式和进程凭据属于 Host 保留字段，用户配置不能覆盖。worker 必须使用与主进程一致的受管 RFEM 配置源。

诊断按钮只支持首包审核过的只读 `health_check`，不能传任意工具名或参数。它经过同一 connector generation、lease、`block`、超时和 in-flight gate；取消“供模型使用”不妨碍用户主动诊断，但 `block` 仍阻止执行。点击按钮只授权本次固定只读诊断，不生成模型可复用的 grant。Agent 不可用时显示无法诊断，不让 Tauri 直接执行 RFEM 工具。

若 Agent 暂不可用，Host 可完成进程启动，页面显示“运行中，等待 Agent”；恢复后重新发布连接。若 MCP 身份、认证或协议失败，显示 attachment failure，不把打开端口当作成功。

```mermaid
sequenceDiagram
  actor User as 用户
  participant UI as 插件页面
  participant Host as Tauri
  participant P as RFEM Provider
  participant A as Agent Server
  User->>UI: 安装
  UI->>Host: install_plugin(id, version, requestId)
  Host-->>UI: operationId / revision / progress
  Host->>Host: 下载 校验 原子安装
  Host-->>UI: installed + stopped
  User->>UI: 启动
  UI->>Host: start_plugin(id)
  Host->>P: 固定入口 + 端口 + 本次凭据
  Host->>A: 认证连接快照
  A->>P: MCP initialize + tools/list
  P-->>A: 标准工具描述
  A-->>Host: applied revision + discovery result
  Host-->>UI: 运行状态 + 接入状态
```

### 8.4 进入对话并调用

1. 用户从插件页返回新对话/历史；继续使用现有唯一 `useStreamRuntime`。
2. Agent 在 run 开始时读取当时已接入的工具、用户选择和审批 policy，形成该 run 可见工具集合。
3. 模型选中某工具后，Agent 在执行入口再次确认连接 generation、当前启用状态和当前审批限制。
4. 需要审批时用现有 LangGraph interrupt；前端展示真实工具/参数和选择，经官方 SDK 提交 resume，后端重新检查后调用。
5. Provider 校验参数，管理 worker/session，调用 RFEM；Agent 和 UI 保留结构化成功/失败结果，工程结果以 RFEM 后置检查为依据。

现有 `agent.py` 在模块加载时创建 graph；不需要为了每个插件重新构建一个 agent。扩展现有 MCP middleware，避免复制 `create_deep_agent`、LangGraph state machine 或 assistant-ui runtime。

### 8.5 停止、卸载、退出

正常停止先通知 Agent 将该 connector 标记为 draining：不接纳新的调用，但保留已有 in-flight 计数。generation/最新许可检查和 in-flight 登记必须在同一原子 gate 内完成，调用结束在 finally 释放，防止 drain 插入“检查通过”和真正调用之间。续租不能解除 draining；只有明确的新 generation 启动才能重新接入。等待已有调用结束后，撤销接入，再由 Host 终止自身拥有的 Provider tree。首版可先等待 10 秒；仍忙则保持“等待执行结束”，提供单独的“强制停止”操作，而不是自动把长时 RFEM 调用杀掉。

强制停止会回收本应用拥有的 Provider/worker；后端将不确定的调用标为结果未知，不重放写操作。它不承诺关闭 RFEM、取消 RFEM 内部计算、保存模型或撤销之前的修改。Agent 若已断开而无法确认忙闲，页面必须显示“无法确认执行状态”，仅允许明确的强制停止路径。

卸载复用停止流程。默认删除包文件，将安装记录变为 `not_installed` 的最小身份记录，保留 package ID → connector ID、端口和用户配置关联，以便重装恢复偏好；它不是已安装状态。“同时删除配置”是独立选择，删除 Host secret 并经 Agent 接口清理对应偏好，完成后再移除身份记录。Agent 不可用时保留待清理 operation 与身份关联，不能直接删其 Store 文件或宣称已完全清理。始终保留工程模型、线程和审计结果。

正常关闭窗口/退出请求在 Tauri `CloseRequested` / `ExitRequested` 阶段协调：先 draining，有 in-flight 时等待；10 秒后仍忙则保留应用并提供“继续等待 / 强制退出”。只有已完成 drain 或用户选择强制退出后，才回收 Provider tree，再关闭 Agent Server。不能等到 `RunEvent::Exit` 已发生后再请求交互。

OS 强制结束、崩溃等无法等待的情形由 Job Object 和 lease 失效兜底，未确认调用按外部结果未知恢复。下次启动重新检查安装 journal 和实际运行状态，绝不因磁盘保存了 running 就认为进程还活着。

## 9. 稳定 MCP endpoint 与动态同步

### 9.1 “稳定”的具体含义

首包 endpoint 形如 `http://127.0.0.1:<assigned-port>/mcp`。首次优先尝试当前 8765；不可用时选择空闲端口并写入该安装记录。此后普通停止/启动复用已分配端口，package 更新保留 connector instance ID。

已经分配的端口发生占用时，启动失败为 `portInUse`，不连接、不接管、不终止占用者。用户可选择“重新分配连接端口”：Host 选择新端口、启动并完成 Agent 同步后再提交新记录。地址变更有 revision，所有消费者经 registry 获取最新值，不在前端、Agent source 或 prompt 中写死 8765。

这是“稳定身份 + 正常情况下稳定 URL + 明确的重分配”，不是操作系统保证端口永久可用。首版不增加 Tauri MCP 反向代理来制造永不变化的入口。

### 9.2 Agent connection source

现有 `RuntimeMCPServerConfig` 的 connector ID/transport/url 校验可以复用；含 path/mtime 的文件 snapshot 不能原样用于 HTTP。

建议明确两个互斥模式：

- `file`：独立开发 Agent 保留当前 `.mcp.json`，无 Host 管理；现有限制继续生效。
- `managed`：Tauri 启动的 Agent 仅接受 Host 认证的连接快照，不读取文件 entries，也不在 Host 失联时回退到旧文件。

managed snapshot 只包含 Tauri 自己拥有的进程连接。按 connector 隔离 discovery failure；RFEM 失效不能把 native tools 或其他插件一并清空。

### 9.3 同步、恢复和一致性

Host 在 Agent 启动前注入新 host generation 与 runtime API credential。连接快照携带 generation、单调 revision 和 connector generations；Agent 拒绝旧世代/旧 revision。重复请求必须幂等，响应丢失时 Host 查询 applied revision 再决定重试。

建议 Host 每 5 秒续租，Agent 15 秒无续租即撤销 managed connector 的可调用资格。续租和进程监视由 Host 运行，不依赖 React 页面。具体间隔是初稿默认值，需要睡眠/恢复测试确认。

Agent 重启后没有有效 managed snapshot 时只提供自身能力，Host 在 readiness 后重新同步。连接凭据和 PID 不进入 LangGraph checkpoint；run 只记录可用于审计的 connector ID、generation、工具与 policy revision。

### 9.4 新增与撤销采用不同生效时机

新增插件、新增工具、勾选工具、放宽权限，默认从下一次 run 生效；这样模型当前回合的工具集合保持可解释。取消勾选、`block`、进程停止、lease 过期和权限收紧，在下一次工具实际执行前立即拦截。已经提交到 RFEM 的调用无法靠工具列表撤回。

当前 approval middleware 每次工具调用都会刷新 registry；实施时须把“run 可见集合”与“最新执行许可”分开，不能刷新时悄悄给当前 run 增加权限。恢复历史 interrupt 时同样重查；若插件版本、工具参数 schema 或风险 contract 已改变，旧审批不能直接生效，应重新验证/审批或要求重新发起。

## 10. 工具预览、选择与审批

### 10.1 三种不同的控制

| 控制 | 含义 | Owner |
| --- | --- | --- |
| 插件启动/停止 | 本地 Provider 是否运行并可接入 | Tauri |
| 工具启用/停用 | 当前用户是否让该工具进入 Agent 可见集合 | Agent Server |
| 调用审批方式 | 启用工具被选中后如何授权执行 | Agent Server 现有 approval policy |

工具列表从标准 `tools/list` 获取，调用经 `langchain-mcp-adapters`。官方 client 能发现并转换 MCP tools；按用户选择过滤和按调用审核通过 middleware 组合完成，不手写 MCP JSON-RPC transport。[LangChain MCP](https://docs.langchain.com/oss/python/langchain/mcp)、[Context engineering](https://docs.langchain.com/oss/python/langchain/context-engineering)

### 10.2 偏好持久化

审批方式沿用现有 Store repository 的 `always_allow / ask / block`。当前 `approval/policy.py` 并未把 `ask` 定义为无条件每次询问，因此本稿采用“允许偏好 / 按审批模式审查 / 禁止执行”，并显示当前 run 的 mode。基本关系如下；连接撤销、工具停用、`block` 和 Agent 保留操作规则优先生效。

| 当前模式 | `ask` 的已有行为 | `always_allow` 的已有行为 |
| --- | --- | --- |
| `manual` | 通常人工询问；有效 task grant 可放行 | 可直接允许 |
| `auto` | 只读可直接允许，其他进入自动审查或降级人工审批 | 仍受自动审查路径控制 |
| `skip` | 普通调用可放行 | 普通调用可放行 |

首版不修改这些语义，也不把 screenshot 的“每次询问”直接映射到 `ask`。若未来需要无条件每次询问，须显式设计与 auto/skip/task grant 的优先级并修改 policy tests。

工具启用列表由 Agent 的独立职责 namespace 保存，按 connector ID + native tool name 寻址；不把列表塞入 MCP `.mcp.json`，不在 Tauri 重存一份权威策略。使用同一个 Agent Server 的官方 Store 获取路径，不能在 HTTP route 新建一个与 graph 不共享的 `InMemoryStore`。route/graph 访问同一 Store 和原子策略写入须在前置集成验证中证明。

默认仅将审核过的首包只读工具选入；写入工具在审批闭环接通后才可选。新发现的未知工具默认关闭，删除的工具移除其可调用资格；新增版本改变 schema/risk 时需要重新确认高风险偏好。空选择就是没有该插件工具可用，不等价于“启用全部”。

选择/审批写入使用 expected revision，冲突返回最新值供重新展示；操作失败回滚前端 optimistic UI。离线时可看缓存但不接受假成功的策略修改。

### 10.3 先补齐审批闭环，再开放脚本工具

凡实际 policy 要求人工审批，都必须在对话中有可用的 interrupt/resume 界面。LangGraph 官方 HITL 路径把 run 暂停并经 resume 继续；本项目要复用现有后端 payload 和官方 SDK，不另造“插件审批事件总线”。[LangChain HITL](https://docs.langchain.com/oss/python/langchain/human-in-the-loop)

首阶段可以按现有 auto 模式的只读规则验证闭环，同时让 `run_rfem_script` 显示“审批功能接通后可启用”。其他模式若需要尚不可用的人工审批，必须明确提示前置条件并阻止该路径；不静默改 mode 或承诺所有模式已可用。第二阶段必须验证暂停、刷新恢复、接受、拒绝、过期审批、插件停止和版本变更，才可称写入工具已接通。不能为了让安装演示顺畅而默认设置 `always_allow`。

## 11. 拟议 contract 与认证

以下名称用于描述接口职责，尚无实现，也不是固定 API reference。正式 contract 从权威 typed source 生成，本文不维护第二份完整 JSON schema。

### 11.1 Frontend → Tauri

| 拟议 command | 请求语义 | 返回语义 |
| --- | --- | --- |
| `list_plugins` / `get_plugin` | 目录或特定 package ID | 已脱敏快照与 revision |
| `install_plugin` | ID、固定 version、request ID | 可查询的 operation |
| `cancel_plugin_operation` | operation ID | 取消结果或已提交结果 |
| `start_plugin` / `stop_plugin` | ID；停止区分正常/强制 | operation + 状态 |
| `uninstall_plugin` | ID、是否删除配置 | operation + 结果 |
| `get_plugin_operation` | operation ID | 阶段、进度、安全 error |
| `set_plugin_config` | 受限配置输入、secret setter | 配置状态，不回显 secret |
| `run_plugin_diagnostic` | 首包 ID，无任意工具/参数 | 本次固定只读诊断结果或安全 error |
| `get_plugin_tools` / `set_plugin_tool_preferences` | connector/tool ID、expected revision | Agent 返回的工具/策略结果 |

诊断、工具列表和偏好操作是固定 Agent API 的薄 adapter，Tauri 不计算工具权限。事件建议命名 `plugin-lifecycle`，包含 ID、generation、revision、operation ID 和安全状态。事件是通知，完整 snapshot 才是恢复依据。

Host DTO 以 Rust type 为权威，并生成 schema/TypeScript；Agent runtime request/response 以 Pydantic type 为权威，并从 OpenAPI/JSON Schema 生成客户端产物。生成物可校验漂移，禁止在 Rust、TS、Python 各自手写同一协议。Provider tool/config schema 继续从其实际 typed source 派生。

### 11.2 Tauri → Agent runtime HTTP

建议挂载 `/runtime/`，避开 LangGraph 默认 thread/run/store 路由：

| 拟议 operation | 职责 |
| --- | --- |
| `PUT /runtime/connectors` | 以 generation/revision 原子替换 Host 的 managed connection snapshot |
| `GET /runtime/connectors` | 返回 applied revision、连接/discovery 摘要，不返回凭据 |
| `POST /runtime/connectors/renew` | 续租，不扩展工具权限 |
| `POST /runtime/connectors/{id}/drain` | 停止接纳该 connector 新调用，返回 in-flight 状态 |
| `GET /runtime/connectors/{id}/tools` | 标准 discovery 的呈现结果 |
| `POST /runtime/connectors/{id}/diagnostic` | 用户主动发起的固定只读诊断，经共同执行 gate 调用标准 MCP |
| `PUT /runtime/connectors/{id}/preferences` | 在 Agent Store 更新工具选择/审批，使用 revision |

停止后提交的新 snapshot 移除 connector；配置彻底删除需要另一个有明确范围的偏好清理 operation。所有写操作经过 Agent 自身校验；这些接口不接收 executable、cwd、PID、RFEM script 或安装目录。

这不是独立 `api-server`；仅涉及 Agent 自己的 runtime 配置。未来项目、用户、计费或业务数据库仍按[目标 API Server](../../architecture/target-api-server.md)独立建设。

### 11.3 三类凭据分离

1. **Host → Agent 管理凭据**：每次 Host 启动生成、只授权窄 runtime routes，经 child environment 注入；UI 不接触，不复用 model key。
2. **Agent → Provider MCP 凭据**：每个 Provider generation 独立生成，Host 同时给 Provider 和认证的 Agent connection snapshot；在 Agent 内存 client 使用，不入 checkpoint。
3. **Provider → RFEM API key**：工程软件凭据，沿用 Provider 配置 owner；Host 仅作受管 secret 保管/传递。

当前 Provider 没有 MCP auth，Agent `.mcp.json` 又拒绝 headers/auth，因此两侧都须实际补齐。建议 Provider 使用 FastMCP token-verification extension，通过 Authorization header 验证 Host 分配的启动凭据；managed connection type 明确允许这一受限来源。不要放宽为任意 headers、remote URL 或 URL userinfo。[FastMCP Token Verification](https://gofastmcp.com/servers/auth/token-verification)

这属于本机预配置凭据模式，不宣称实现了公开 MCP OAuth 服务。仍需验证 Origin/Host、仅绑定 loopback、拒绝跨站请求；CORS 不能代替认证。[MCP Streamable HTTP](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports)

Windows 持久 RFEM secret 建议使用用户级 DPAPI 加密，并限制文件 ACL；不使用 machine-wide 解密范围。进程/管理临时 token 只驻内存。用户修改 key 时不把旧 key 回填输入框；日志、错误和 IPC 回读只提供“已配置”等摘要。[Windows DPAPI](https://learn.microsoft.com/en-us/windows/win32/api/dpapi/nf-dpapi-cryptprotectdata)

子进程 environment 按职责构造：Agent 不取得 RFEM key，Provider 不取得 Host 管理凭据，脚本 worker 不取得任何 Host/MCP 管理 token。当前 `script_runner.py` 会把 Provider environment 传给 worker，必须改为仅包含 worker 运行所需的系统环境与 RFEM 配置；同时保持主进程/worker 的配置 revision 一致。Agent MCP client 继续 `trust_env=False`，管理 HTTP 和 MCP 请求不允许凭据随重定向转发到其他地址。

Tauri 需在 `build.rs` 和 permissions/capabilities 中显式限定新增 commands 到主窗口；保留 window permissions，不授权页面执行任意 shell 或任意文件读写。现有项目尚未完成这套自定义 command ACL，不能仅修改 capability JSON 就声称 Rust IPC 已受约束。[Tauri Capabilities](https://v2.tauri.app/security/capabilities/)

## 12. 错误、并发与恢复

| 情况 | 期望结果 |
| --- | --- |
| 重复点击安装/启动 | 同包串行、请求幂等，返回已有 operation，不生成两个进程 |
| 下载失败/取消/磁盘满 | 完整安装保持不变，清理本次 staging，可重试 |
| 包 hash/平台/协议不兼容 | 安装失败且不执行归档内程序 |
| 安装期间页面刷新 | 从 operation snapshot 恢复进度 |
| 端口占用 | 明确 `portInUse`，不接管外部服务 |
| child 在 discovery 前退出 | process failure；不能收到迟到结果后变为 ready |
| MCP initialize/list 超时 | connector attachment failure，与 RFEM domain error 分开 |
| 一个插件断线 | 撤销该 connector；其他工具继续可用 |
| 策略提交响应丢失 | 查询 revision 确认，不盲目重复高风险放权 |
| 更新失败 | 旧版本文件和偏好保持可恢复；不重放旧工程调用 |
| Agent/Host 重启或电脑睡眠 | 新世代同步、旧 lease 失效，重新确认状态 |
| 第二个 OpenDesign 实例 | 用户安装目录锁保证只有一个管理 owner；第二实例不操作其进程 |
| 强制退出中断 RFEM 调用 | 显示外部结果未知，要求诊断后决定后续操作 |

UI error 采用 owner/category/retryable/operation ID 等安全字段。Host、Agent、Provider 分别保存自身诊断；不把 traceback、完整 script、environment、token 或私有路径拼进 toast。

## 13. 涉及的现有文件与迁移工作

下表中的“迁移/新增”是后续实施范围，不是本次已经修改。

| 文件或区域 | 计划变化 |
| --- | --- |
| `apps/desktop/src/components/app-sidebar.tsx` 及测试 | 新插件入口、active 路由、新对话/历史返回 `/` |
| `apps/desktop/src/app/(plugin)/plugins/page.tsx` | 新增薄路由；真实组合在 components/plugins |
| `apps/desktop/src/components/MyAssistant.tsx` | 保持单 runtime；接通审批时复用现有 owner，不为插件复制 runtime |
| `apps/desktop/src/components/plugins/`、hooks/lib | 新目录、详情、配置、工具 UI 和 IPC adapter |
| `apps/desktop/tests/e2e/` | 导航、故障隔离、mock lifecycle、审批呈现；与 native smoke 分开 |
| `apps/desktop/src-tauri/src/lib.rs` | 注册 PluginManager；CloseRequested/ExitRequested 协调；退出顺序；Agent ready 后同步 |
| `apps/desktop/src-tauri/src/agent_server/launcher.rs` | 明确 managed 模式和临时凭据传递；不包含插件业务 |
| `apps/desktop/src-tauri/src/plugins/` | catalog、安装事务、状态、进程、端口、HTTP adapter |
| `apps/desktop/src-tauri/Cargo.toml`、`Cargo.lock` | 安装/校验/归档/secret/typed contract 所需依赖，实施时核实兼容性 |
| `apps/desktop/src-tauri/build.rs`、capabilities、permissions | 显式注册允许的自定义 command surface |
| `apps/desktop/src-tauri/tests/minimal_ipc_surface.rs` | 从“仅 Agent lifecycle”改为新批准的职责边界；保留禁止通用进程、业务 schema 和泄密断言 |
| `apps/backend/agent-server/langgraph.json` | 增加 `http.app`；保留现有 CORS/graph |
| `apps/backend/agent-server/app/runtime_api.py` | 新增管理 HTTP composition，认证和 typed validation |
| `app/agent/params/middleware/runtime/mcp_config.py` | file/managed source、认证连接、严格 URL 与 generation 校验 |
| `app/agent/params/middleware/runtime/mcp.py` | 工具选择、discovery cache、撤销/lease 与 run 可见性 |
| `app/agent/params/middleware/approval/` | 接入偏好 API、最新执行许可、drain/in-flight；复用 Store 与 interrupt |
| `apps/backend/mcp-providers/` → `apps/backend/plugins/` | 移动父目录、共同说明和首包；保留各自依赖边界 |
| `dlubal_rfem_mcp/__main__.py`、`server.py`、`settings.py` | 受管启动、MCP auth、显式配置源；标准 MCP 不变 |
| `dlubal_rfem_mcp/worker.py`、`script_runner.py` | 冻结入口、受限 worker environment、进程树回收和外部结果未知语义 |
| 首包 `pyproject.toml`、lock、packaging、build script | 可重复构建、独立 runtime、生成交付 metadata/预览 |
| `scripts/sync-python-environments.ps1` | 更新 Provider 路径；仍每包单独 environment |
| `scripts/install-dlubal-pydantic-schema.ps1` | 更新首包路径 |
| `scripts/check-docs.ps1`、`scripts/tests/check-docs.ps1` | 更新治理目录/必需文档路径与门禁 fixture |
| `.gitignore`、`.graphifyignore`、CI/脚本中匹配旧路径的条目 | 基于实际搜索结果更新，保留合理生成物忽略规则 |

Agent 表格中的 `app/agent/...` 均相对 `apps/backend/agent-server/`；Provider module 路径均相对首包项目。

### 13.1 规则与长期文档的显式调整

当前根/模块 AGENTS 与架构明确禁止 Tauri 管 Provider、写 MCP config、持有 control token，Provider 禁止重复 manifest，Agent 仅消费 `.mcp.json`。本设计涉及这些边界的有意扩展，不能在实施中悄悄绕过。

建议在实施前形成一项 ADR，说明：

- Tauri 扩展到受管插件包/Provider lifecycle，并持有 scoped runtime credential；不扩展到 Agent reasoning 或通用 process API。
- Agent 使用官方 custom HTTP extension 接收 managed connections 与偏好；不 import 插件，不引入 Business API。
- 允许最小交付 metadata 和构建生成的预览；工具 schema 仍以 Provider typed source + MCP 为唯一权威。
- `plugins` 是产品交付组织方式，Provider 是其中的运行角色，独立 Python project 边界保持不变。

对应更新根与各模块 AGENTS、目标架构、当前架构、Desktop/Tauri/Frontend/Provider 架构、`docs/governance.md`、文档地图、setup/testing。实现接通后才按证据更新 status 和 Changelog。本文不会把尚未批准的方案提前写成“已接受目标”或“已实现”。

### 13.2 目录迁移顺序

1. 记录当前 tracked/untracked 修改；保留用户源码、`.env` 和各自 `.venv`，不清理无关文件。
2. 更新规则/架构后，将首包及共同说明迁到 `apps/backend/plugins/`，全仓搜索旧路径并逐处更新真实引用。
3. 根据新路径重建每包开发环境，不把旧 `.venv` 当可移动发布物；secret 迁移单独检查且不写入版本控制。
4. 运行 Provider/Agent/Host 和文档检查；确认没有跨项目 import 或重复安装 owner。
5. 执行 `graphify update .` 更新导航图；图结果不替代 source/test。

## 14. 交付分期与验收

### 14.1 分期

| 阶段 | 结果 | 阶段门槛 |
| --- | --- | --- |
| P0：边界与可行性 | 接受 ADR；验证冻结 RFEM 包、受管认证、Agent custom route/Store | 能在无源码依赖的目录启动发布包；标准 MCP 可初始化，默认不执行 RFEM 写入 |
| P1：最小插件闭环 | `/plugins`、真实安装、配置、启停、工具预览/选择、只读对话调用、卸载 | Windows 原生 Tauri 端到端成功，故障有明确状态 |
| P2：受审查写入 | `run_rfem_script` 审批/恢复、策略限制、忙时停止、真实 RFEM 后置验证 | 前后端 interrupt/resume 和失败恢复均有证据 |
| P3：发布与维护 | 完整 Desktop/Agent 打包、签名安装器、插件版本更新/回滚 | 干净 Windows 用户环境安装成功，无源码/系统 Python 假设 |

P1 可在现有开发态 Desktop/Agent 下验证真正的插件发布包安装，但不能据此宣布 OpenDesign 已具备终端用户生产安装能力。P3 是完整产品分发的独立交付门槛。

### 14.2 必须覆盖的验收场景

1. `/` 与 `/plugins` 导航、折叠侧边栏、历史和新对话返回、Dialog 键盘焦点、窄屏/明暗主题。
2. Agent 启动失败时目录/安装/停止仍可用；页面刷新不触发进程启动，也不丢 operation。
3. 完整归档安装、取消、坏 hash、平台不符、磁盘满、解包越界、更新中断和回滚；目录已发布但安装记录未提交时崩溃后可恢复。
4. 同一包双击启动只产生一个自有进程树；第二个 App 实例不能成为第二管理 owner。
5. 端口冲突不连到伪造或外部 MCP；重分配后所有消费者使用确认过的新 revision。
6. 未认证 runtime 写入和未认证 MCP 调用均失败；URL userinfo、非 loopback、任意 command/headers 被拒绝。
7. 首包三个真实工具正确展示；离线预览明确来源；禁用工具不会出现在新 run，并在旧 run 下一 call 被拦截。
8. policy revision 并发冲突、Agent 重启、Host 失联、lease 过期、系统睡眠后恢复。
9. MCP 运行中但 RFEM 未就绪时状态正确；真实 `health_check`、`inspect_rfem_api` 按各自条件工作。
10. P2 才运行写入/审批验收：接受、拒绝、刷新恢复、权限收紧、ask 与 auto/manual/skip 的真实组合、旧审批与新 schema 冲突、强停后不重放；drain/call 竞争不会放过新调用。
11. 卸载不删除 RFEM/工程文件/线程；彻底删除配置清理 scoped secret 和 Agent 偏好。
12. Tauri exit 清理 owned tree，忙时正常关闭等待用户处理；无明文 secret、script body、traceback 泄露到 IPC、event 或普通 UI；worker environment 不含 Host/MCP token。

### 14.3 后续实施的验证命令

下列命令是实施阶段检查要求，**不是本次已经执行的运行验证**。Provider 路径为迁移后的目标路径。

```powershell
# cwd: apps/desktop
pnpm run typecheck
pnpm test
pnpm run lint
pnpm run format:check
pnpm run build
pnpm run test:e2e
pnpm run test:e2e:browser

# cwd: apps/desktop/src-tauri
cargo fmt --check
cargo clippy --all-targets -- -D warnings
cargo test
cargo check

# cwd: apps/backend/agent-server
uv run python -m pytest -q tests/agent tests/test_langgraph_config.py tests/settings
uv run python -m pytest -q

# cwd: apps/backend/plugins/dlubal-rfem
uv run --extra test python -m pytest -q
```

还须新增包构建/解包后的独立进程测试、认证 MCP integration 和真实 Tauri WebView smoke。浏览器 E2E 只能证明页面/adapter；`pnpm tauri build --no-bundle` 只能证明 build，不能证明安装器或 RFEM。已有公开资源 fixture 门禁不得用假资源掩盖。

本 Spec 属文档变更，交付时运行根目录 `pwsh -NoProfile -File scripts/check-docs.ps1`、文档门禁回归和本文 whitespace/链接检查；具体结果在本次交付说明中列出。

## 15. 后续迭代优先级

本稿已给出可讨论的默认值。下一轮优先收敛三处，而不是立即增加功能：

1. **发布包验证**：one-folder 对 Dlubal SDK 和 worker 是否成立；若不成立，明确改为受管 Python/uv 的完整依赖安装设计。
2. **管理边界验证**：custom route 在当前 LangGraph 版本中如何与 graph 使用同一 Store、怎样实施 revision、租约和撤销；不创建第二个 runtime。
3. **写入开放条件**：先只读交付，还是将完整审批 UI 纳入同一期；无论何种顺序，脚本执行都不能跳过审批闭环。

本文完成后继续作为活动 Spec 迭代；稳定决策进入 ADR/长期架构，已落地事实进入 status、setup/testing 和模块文档，再按仓库治理淘汰临时记录。
