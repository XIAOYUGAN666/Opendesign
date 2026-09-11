# Desktop 插件管理、Agent MCP 接入与 RFEM 首包设计

状态：初步 Spec，供迭代讨论；尚未批准实施，不代表当前能力。

初稿日期：2026-09-06；复核日期：2026-09-11。职责范围：Desktop Frontend、Tauri Core、api-server、Agent Server、MCP Provider、documentation/testing。

本文依据当前工作树、现有架构和官方文档整理。用户要求先形成完整思路，因此未逐项提问；以下“建议”“默认”均为本稿提出的设计选择。本轮只修订本文，不改产品代码，不搬动目录，不安装软件。

## 1. 希望形成的产品体验

OpenDesign 左侧在“新对话”下面增加“插件”。用户进入插件页面，看到首个插件 **Dlubal RFEM**，查看介绍、运行条件和工具，点击安装，将插件运行包安装到本机；完成配置后启动，随后在对话中使用已启用的工具。用户可以停止插件、调整工具选择与审批方式、查看错误，以及卸载插件。

推荐的完整路径是：

```text
侧边栏“插件”
  → 插件目录 /plugins
  → Dlubal RFEM 详情
  → Tauri 检测本机 RFEM 版本并选择兼容运行包
  → 下载、校验并安装运行包
  → 检查 RFEM 配置
  → 启动本地 MCP Provider
  → Tauri 向 Agent Server 发布本次运行连接
  → Agent Server 通过标准 MCP 发现工具
  → 用户选择工具和审批方式
  → 对话发起 run
  → Agent 审批与调用 → MCP Provider → RFEM API
  → 返回执行结果与验证证据
```

这里的插件是 OpenDesign 的可安装能力包。首包内含 RFEM MCP Provider；安装该包不会安装 RFEM 商业软件，也不会取得 RFEM license、API key 或自动打开用户的工程模型。

本设计把管理面和调用面拆开。插件安装、密钥保管、进程启停由现有 Tauri Core 的 Rust 模块直接完成；对话中的工具调用由 Agent Server 直接通过标准 MCP 连接 Provider。`api-server` 不位于 `Frontend → Tauri → Provider` 的本机管理路径，也不位于 `Agent Server → Provider` 的工具数据路径。

### 1.1 本稿的主要建议

| 问题             | 建议默认值                                                                                           |
| ---------------- | ---------------------------------------------------------------------------------------------------- |
| 公开页面地址     | `/plugins`                                                                                           |
| App Router 目录  | `apps/desktop/src/app/(plugin)/plugins/page.tsx`                                                     |
| 后端插件源码目录 | `apps/backend/plugins/<plugin-id>/`，首包为 `dlubal-rfem/`                                           |
| 第一阶段平台     | Windows x64、单个本地用户、第一方受信任插件                                                          |
| 安装对象         | 固定版本、带独立 Python runtime 的发布归档，优先验证 PyInstaller one-folder 方案                     |
| 版本匹配         | Tauri 检测本机 RFEM 精确 build，按 `RFEM build → dlubal.api exact version → artifact` 受信任映射选包 |
| 安装位置         | Tauri 解析的用户应用数据目录，不在源码仓库或 RFEM 安装目录                                           |
| 进程 owner       | Tauri；前端只提交用户意图                                                                            |
| api-server       | 首版不参与插件目录、安装、启停、密钥、端口、MCP 调用或工具发现                                       |
| MCP transport    | 现有 Streamable HTTP，loopback `/mcp`                                                                |
| MCP 依赖线       | Agent 与 Provider 各自锁定最新可用 FastMCP 4 + MCP SDK 2；不保留 3.x/1.x 或旧 adapter fallback       |
| 稳定连接         | 固定插件 ID、持久 connector instance ID、默认并持久复用 8765；冲突时只允许 Tauri 显式重分配          |
| 工具和权限 owner | Agent Server；schema 继续由 Provider 的标准 MCP 提供                                                 |
| Agent MCP 接入   | 移除旧 adapter/middleware；使用 `langchain.mcp.MCPAdapter` 与每 Provider 独立 FastMCP client         |
| 动态能力组装     | 现有异步 graph factory 在每次 run 发现工具并装配 `create_deep_agent`                                 |
| 插件 skills      | 包 manifest 声明、Host 验证、Agent 只读挂载；与 MCP 工具授权分开                                     |
| 安装后行为       | 已安装、未启动；用户单独点击“启动”                                                                   |
| 自动启动         | 首版不提供；退出 OpenDesign 时回收其拥有的插件进程                                                   |
| 首个可交付闭环   | 真实安装、启动、预览、选择、只读调用、停止、重启恢复                                                 |
| 写入能力         | 完成前端 interrupt/resume 审批和真实 RFEM 验证后开放                                                 |

## 2. 当前项目已经有什么

本节是代码核查结论，不是新增能力清单。版本来自本次读取的 package/lock 文件；其中旧 MCP 依赖只用于界定待删除范围，不能作为后续设计或实现基线。目标依赖线见 2.4。

### 2.1 当前技术栈

| 层            | 当前组合                                                                                                                             | 事实源                                                                                                                                                         |
| ------------- | ------------------------------------------------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Desktop UI    | Next.js 16.3.3、React 19.2.8、TypeScript 6.0.3、Tailwind CSS 4.3.3、shadcn 4.19.1、Base UI 1.7.0                                     | [package.json](../../../apps/desktop/package.json)、[pnpm-lock.yaml](../../../apps/desktop/pnpm-lock.yaml)                                                     |
| Assistant UI  | `@assistant-ui/react` 0.15.17、`@assistant-ui/react-langchain` 0.0.28、LangGraph JS SDK 1.9.31                                       | 同上；[MyAssistant.tsx](../../../apps/desktop/src/components/MyAssistant.tsx)                                                                                  |
| Desktop Host  | Tauri 2.11.2、Rust、Tokio、serde、Windows process tree 管理                                                                          | [Cargo.toml](../../../apps/desktop/src-tauri/Cargo.toml)、[Cargo.lock](../../../apps/desktop/src-tauri/Cargo.lock)                                             |
| Business API  | 独立 Python/FastAPI/Alembic/PostgreSQL deployable unit；当前拥有 Project/WorkspaceBinding/FolderIntent                               | [API 架构](../../../apps/backend/api-server/docs/architecture.md)                                                                                              |
| Agent Server  | Python 3.12.10、Deep Agents 0.6.12、LangChain 1.4.0、LangGraph 1.2.11、LangGraph CLI 0.4.31；仍安装旧 `langchain-mcp-adapters` 0.3.2 | [Agent pyproject](../../../apps/backend/agent-server/pyproject.toml)、[Agent lock](../../../apps/backend/agent-server/uv.lock)                                 |
| RFEM Provider | distribution `dlubal-rfem-mcp` 0.3.0、FastMCP 3.4.4、MCP SDK 1.27.2、Pydantic 2.11.7、`dlubal.api` 2.14.13                           | [Provider pyproject](../../../apps/backend/mcp-providers/dlubal-rfem/pyproject.toml)、[Provider lock](../../../apps/backend/mcp-providers/dlubal-rfem/uv.lock) |

### 2.2 已有能力与缺口

| 能力                  | 当前事实                                                                                                                                 | 对本设计的影响                                                                                          |
| --------------------- | ---------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------- |
| 页面与侧边栏          | Root Layout 共享标题栏、侧边栏和唯一 assistant-ui runtime；目前对话 URL 为 `/`                                                           | 插件页面放在同一 Root Layout 下                                                                         |
| 静态导出              | Next `output: "export"`，Tauri production 加载 `out/`                                                                                    | 不能用需要 Next server 的安装 API、Server Action                                                        |
| 新对话与历史          | 使用 assistant-ui primitives 切换线程，没有 Next 页面导航                                                                                | 从插件页点击新对话或历史时，还须回到 `/`                                                                |
| Agent lifecycle       | Tauri 固定启动开发态 `uv run langgraph dev`，查询 readiness、显式 retry、退出清理                                                        | 已有技术基础，但不等于插件 lifecycle                                                                    |
| api-server lifecycle  | Tauri 也已固定启动开发态 api-server；API 当前只拥有 Project/Workspace business vertical                                                  | 可复用生命周期设计经验；首版插件不新增 API route 或数据库表                                             |
| 插件安装与启停        | 未实现                                                                                                                                   | 新增 Host 管理职责和受管安装目录                                                                        |
| RFEM 版本检测         | Provider 当前能从注册表/常见安装目录寻找 RFEM 6 executable，但只选择最新路径，未形成精确软件版本与插件 release 的 compatibility contract | 将检测提升为 Tauri 安装前能力；Provider 启动后仍复核实际环境                                            |
| RFEM MCP endpoint     | `__main__.py` 使用 `http`、`127.0.0.1`、`PORT` 默认 8765、`/mcp`                                                                         | 保留 transport，新增受管端口和连接认证                                                                  |
| MCP discovery         | Agent 从 `.mcp.json` 读取 loopback HTTP/SSE entries，由自定义 `RuntimeMCPToolsMiddleware` 调用旧 `MultiServerMCPClient`                  | 整条旧 discovery 路径待删除，不作为 managed 模式兼容层                                                  |
| 工具审批              | 后端已有 `always_allow`、`ask`、`block`，按 connector/tool 存入 LangGraph Store                                                          | 复用审批 owner；前端审批闭环仍缺失                                                                      |
| 工具选择              | 当前 `block` 在调用时拦截，不等于从模型可见工具中移除                                                                                    | 需要明确“启用”和“审批”两种语义                                                                          |
| Agent runtime control | `langgraph.json` 已挂载 Starlette custom app，并有受 runtime/UI principal 保护的 Project routes；MCP 连接与工具管理尚未实现              | 在现有 `control_api` 中增加独立 MCP route，不创建第二个服务，也不让 api-server 或前端获得 runtime token |
| Graph factory         | 当前 `agent.py` 已导出按访问上下文进入的异步 graph factory，实际 run 才构建 graph，introspection 不打开 Project execution resource       | 作为 MCP tools 与插件 skills 的唯一动态装配入口；不再在 model-call middleware 临时塞入工具              |
| RFEM 本地适配         | 已有 session、一次性 worker、单飞、deadline、输出限制                                                                                    | 继续由 Provider 拥有，强停后不能声称工程操作回滚                                                        |
| 产品打包              | Tauri `bundle.active=false`，Agent 启动仍依赖源码 cwd 与 uv                                                                              | 插件发布包和完整 Desktop 生产安装器都是缺口                                                             |

关键 source：[Root Layout](../../../apps/desktop/src/app/layout.tsx)、[Sidebar](../../../apps/desktop/src/components/app-sidebar.tsx)、[Next config](../../../apps/desktop/next.config.mjs)、[Tauri config](../../../apps/desktop/src-tauri/tauri.conf.json)、[Tauri launcher](../../../apps/desktop/src-tauri/src/agent_server/launcher.rs)、[Agent graph factory](../../../apps/backend/agent-server/app/agent/agent.py)、[Agent composition](../../../apps/backend/agent-server/app/agent/composition.py)、[旧 MCP config](../../../apps/backend/agent-server/app/agent/params/middleware/runtime/mcp_config.py)、[旧 MCP middleware](../../../apps/backend/agent-server/app/agent/params/middleware/runtime/mcp.py)、[审批 middleware](../../../apps/backend/agent-server/app/agent/params/middleware/approval/middleware.py)。

本次在现有 `.venv` 做了只读 import probe：`langchain==1.4.0` 已包含 `langchain.mcp`，但环境锁定的 `fastmcp==3.4.4` 没有 `fastmcp.client.group`，导入 `MCPAdapter` 会失败。LangChain 1.4.0 的 `mcp` extra 声明 `fastmcp>=4.0.1,<5.0.0`。因此“换 import”不是完整迁移；P0 必须同时替换 Agent 与首包 Provider 的 MCP integration：Agent 删除 `langchain-mcp-adapters` 和 FastMCP 3 约束，Provider 删除 FastMCP 3/MCP SDK 1.x 约束与兼容写法，两边分别生成独立的新 lock。目标中不存在 FastMCP 4 client 对 FastMCP 3 server 的过渡组合。

### 2.3 首包真实工具数量

当前 [tools.py](../../../apps/backend/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/tools.py) 注册三个 MCP 工具：

| Native tool name   | 页面用途                          | 首期建议                         |
| ------------------ | --------------------------------- | -------------------------------- |
| `health_check`     | 查看 Provider/RFEM 配置与连接诊断 | 可启用，作为首个真实调用         |
| `inspect_rfem_api` | 查询 RFEM SDK 的类型与 API 参考   | 可启用；不要求执行工程修改       |
| `run_rfem_script`  | 执行 RFEM Python 脚本             | 展示风险；审批 UI 接通前不可启用 |

`inspect_rfem_api` 返回的 SDK 方法不能自动当作几百个独立 MCP 工具。“选择 `run_rfem_script`”也不能解释成只允许某几个 RFEM 方法；它当前是广泛的脚本执行入口。若未来需要对象级、方法级授权，应由 Provider 设计实际 typed tools，并单独评审，不能靠前端列表制造权限已经细分的假象。

### 2.4 现代依赖基线与“最新可用”规则

截至 **2026-09-11**，官方 registry 中与本次 MCP 链路直接相关的稳定版本如下。它们是本稿的可复核版本快照；实施开始时必须重新查询官方 registry，使用当时最高的非 pre-release、非 yanked 且通过本节 Gate 的版本，并更新 package/lock 与本表。Spec 中的快照不能成为长期冻结旧版本的理由。

| 依赖                                                               | 官方最新稳定版 | 本次目标与约束                                                                                                        |
| ------------------------------------------------------------------ | -------------- | --------------------------------------------------------------------------------------------------------------------- |
| [`langchain`](https://pypi.org/project/langchain/)                 | 1.4.0          | Agent 声明 `langchain[mcp]==1.4.0`；删除独立 adapter                                                                  |
| [`fastmcp`](https://pypi.org/project/fastmcp/)                     | 4.0.3          | Agent 与每个 Provider 在各自 project 中精确锁定 4.0.3；不得保留 3.x runtime 或 shim                                   |
| [`mcp`](https://pypi.org/project/mcp/)                             | 2.2.0          | 当前稳定主线；Provider 因直接 import `mcp.types` 而显式声明，Agent 由 `langchain[mcp]`/FastMCP 求解并在 lock 中确认   |
| [`dlubal.api`](https://pypi.org/project/dlubal.api/)               | 2.15.10        | 仅记录 registry 快照，不是通用安装目标；artifact 必须使用 Dlubal 对目标 RFEM 精确 build 指定并经实机验证的版本        |
| [`pydantic`](https://pypi.org/project/pydantic/)                   | 2.13.5         | Provider 直接依赖候选；须通过 schema/serialization 回归                                                               |
| [`pydantic-settings`](https://pypi.org/project/pydantic-settings/) | 2.15.0         | Provider 直接依赖候选；须通过配置源与 secret 回归                                                                     |
| [`protobuf`](https://pypi.org/project/protobuf/)                   | 7.36.1         | 不能机械采用 7.x；`dlubal.api==2.15.10` 固定的 `grpcio-tools==1.76.0` 要求 `>=6.31.1,<7`，故当前最高可用候选为 6.33.6 |
| [`starlette`](https://pypi.org/project/starlette/)                 | 1.6.0          | Provider 直接路由依赖候选；验证 FastMCP ASGI/auth route                                                               |
| [`uvicorn`](https://pypi.org/project/uvicorn/)                     | 0.52.4         | Provider server extra/启动依赖候选                                                                                    |
| [`httpx`](https://pypi.org/project/httpx/)                         | 0.28.1         | Provider route 测试依赖候选；FastMCP 4 自己的 `httpx2` 由其 lock 管理                                                 |
| [`pytest`](https://pypi.org/project/pytest/)                       | 9.1.1          | Provider test extra 候选                                                                                              |
| [`pytest-asyncio`](https://pypi.org/project/pytest-asyncio/)       | 1.4.0          | Provider test extra 候选；与 pytest 9 组合验证                                                                        |

“最新可用”定义为：在该独立 deployable unit 的 Python 版本、上游依赖约束、目标 RFEM build 和本节验证矩阵下，能完成 lock、import、unit、真实 Streamable HTTP/auth/discovery/call 以及所需 RFEM smoke 的最高稳定版本。它不等于把 PyPI 每个项目页面上的最大版本号拼在一起。对 `dlubal.api`，版本选择权重高于“最新”原则：必须先由本机 RFEM 精确 build 命中 Dlubal 官方兼容映射，再选择该映射指定的版本；无映射、范围含糊或没有真实 RFEM 证据时拒绝安装。

版本治理固定为：

1. Agent Server 与每个 Provider 继续拥有独立 `pyproject.toml`、`uv.lock` 和环境；即使都使用 FastMCP 4/MCP 2，也不共享 venv、lock 或 cross-project import。
2. 直接运行时依赖使用精确版本，传递依赖由 `uv.lock` 完整冻结；发布 artifact 只来自 frozen lock，不在用户机器上临时升级。
3. MCP framework line 对所有第一方 plugin artifact 统一为 FastMCP 4 + MCP SDK 2。不同 RFEM build 只允许按 Dlubal 官方对应关系改变 `dlubal.api` 和由其约束的传递依赖，不能把 FastMCP/MCP 降回旧主线，也不能用一个 `dlubal.api` artifact 覆盖多个未经逐一验证的 RFEM build。
4. 若最高稳定候选不能通过 resolver 或 Gate，该版本当前就“不属于可用版本”。实现暂停在 NO-GO，记录上游约束与复现证据；不得静默保留 FastMCP 3、MCP SDK 1.x、旧 adapter 或双栈 fallback。
5. 每次发布与依赖刷新都重新生成 tool schema/metadata preview 并比较 digest，防止依赖升级悄悄改变 Agent 可见 contract。

FastMCP 4 已迁移到 MCP Python SDK 2，并删除 3.x deprecated module shims、server methods 与兼容参数；MCP SDK 2 是支持 `2026-07-28` 及更早协议修订的当前稳定线。因此 Provider 迁移须按 FastMCP 4 的公开 API 重建 MCP-facing composition 和测试，不能继续修补 FastMCP 3 import。域内的 RFEM session、introspection、runner 与 worker 行为可以保留，但必须从新的 MCP adapter boundary 调用。[FastMCP 4 release](https://github.com/PrefectHQ/fastmcp/releases/tag/v4.0.0)、[MCP Python SDK](https://pypi.org/project/mcp/)

## 3. 官方组合与方案取舍

### 3.1 推荐方案

保留 **Next.js + assistant-ui + Tauri + LangGraph/Deep Agents + FastMCP**，增加一个由 Tauri 拥有的插件管理模块。Agent 从停止维护的独立 `langchain-mcp-adapters` 迁到 LangChain 1.4 内置且仍为 beta 的 `langchain.mcp`；首包 Provider 同步迁到 FastMCP 4 + MCP SDK 2。Plugin 是交付单位，MCP 是工具通信协议；二者各自解决不同问题。[LangChain MCP](https://docs.langchain.com/oss/python/langchain/mcp)、[官方迁移指南](https://docs.langchain.com/oss/python/migrate/langchain-mcp-adapters)

| 方案                                                | 优点                                                 | 代价                                                                           | 本稿结论                                     |
| --------------------------------------------------- | ---------------------------------------------------- | ------------------------------------------------------------------------------ | -------------------------------------------- |
| Tauri 管理独立发布包；Agent 运行时发现 MCP          | 符合安装/启停体验；Provider 隔离；便于扩展第二个软件 | 需要包构建、安装事务、连接同步                                                 | 推荐                                         |
| Tauri 调用 uv，安装源码/wheel 和依赖                | 贴近现有 Python 开发方式                             | 终端用户首次安装依赖网络、Python provisioning 和锁文件策略；不能只复制 `.venv` | 作为构建验证失败后的明确替代设计，不静默切换 |
| 先建设通用 Marketplace、Business API 或 MCP Gateway | 可扩展远程分发和集中治理                             | 大幅扩大当前范围，新增持久服务和权限边界                                       | 首版不采用                                   |

Tauri 官方支持随应用发布 external binaries，并提到可用 PyInstaller 打包 Python 服务；`externalBin` 是构建时打包机制，**不会自动提供运行时插件下载、升级或卸载**。这里的动态包安装是 OpenDesign 自己的 Host 职责；启动已下载的程序应在 Rust 内校验固定入口，不向 WebView 开放通用 shell。[Tauri sidecar](https://v2.tauri.app/develop/sidecar/)

PyInstaller one-folder 会把解释器和依赖打包到一个目录，适合作为首包实验方向；必须在目标 Windows 上构建，并验证 Dlubal SDK、gRPC、动态导入和 worker 启动。官网能证明打包机制，不能证明当前 RFEM 包已能打包运行。[PyInstaller 工作方式](https://pyinstaller.org/en/stable/operating-mode.html)

### 3.2 可以借鉴 Codex 的部分

Codex 官方把 plugin 作为可安装的能力包；一个包可组合 skills、MCP servers、browser extensions 和 hooks。MCP server 负责提供工具、认证与结构化结果。安装包、连接外部服务、启用包、选择 MCP 工具和设置 approval mode 是不同步骤；卸载插件包也不必然等于删除独立建立的 MCP connection。官方构建指南使用 `.codex-plugin/plugin.json` 描述包，并支持从本地 marketplace 测试。这支持借鉴“目录发现 → 查看能力 → 安装 → 连接/配置 → 在新任务中使用”的产品组织方式。[Codex Plugins](https://learn.chatgpt.com/docs/plugins)、[Codex MCP](https://learn.chatgpt.com/docs/extend/mcp)、[Build plugins](https://learn.chatgpt.com/docs/build-plugins)

官方公开文档描述的是产品合同与包结构，没有公开 Codex Desktop 内部如何监督每一种本地 MCP 进程。因此本文只把已经公开的行为作为参考，不推断其内部使用了哪个进程管理器。OpenDesign 首版借鉴包身份、版本、展示信息、安装状态、MCP connection 和工具策略的分离；不会读取 Codex 插件缓存，也不宣称兼容 Codex 包格式。

本机已安装的 Superpowers 也说明“插件”不等同于“MCP 进程”：它的 `.codex-plugin/plugin.json` 声明名称、版本、展示信息和 `skills` 目录，包含 assets，当前 `hooks` 为空，也没有 MCP server。OpenDesign 当前可以采用更窄的产品定义——一个工程软件插件至少交付一个 Provider；未来若加入 skills 或其他资源，再扩展 manifest contract，不需要把所有 Codex component 类型一次性复制过来。

首包仅打包 MCP Provider 和必要资源。Spec 同时定义未来可选的只读 skills component，但首包 P1 不要求交付 skill；hooks、任意前端代码、跨插件依赖、第三方市场、远程 OAuth connector 仍留到后续有真实需求时扩展。

### 3.3 Rust 直接管理与 Agent 动态接入

推荐由现有 Tauri Core 增加 Rust `PluginManager`。Frontend 的安装、配置、启动、停止和卸载意图只经过 typed Tauri IPC；Rust 直接处理本机文件、Windows 软件检测、secret、端口和 child process，不再转发给 api-server。

Provider ready 后，Tauri 仍须告诉 Agent Server“哪个 connector 可以在什么 loopback URL、以哪个 generation 使用”。推荐在当前已经挂载的 LangGraph custom app 中增加一组 **Agent plugin runtime control routes**，无需新增 FastAPI 服务或端口。这只是控制面登记，不代理 MCP 请求：登记完成后，Agent Server 自己用 `MCPAdapter.list_tools()` 发现工具，并由返回的 LangChain tools 直接执行 MCP 调用。FastMCP 4/MCP SDK 2 负责标准协议协商，应用代码不手写 handshake 分支，也不提供旧 server 兼容模式。[LangGraph custom routes](https://docs.langchain.com/langsmith/custom-routes)、[LangChain MCP connections](https://docs.langchain.com/oss/python/langchain/mcp/connections)

工具列表、启用选择、approval policy 和已激活 skill 集合由 Agent Server 拥有，因此插件页面使用现有 Agent UI connection 直接访问安全的 Agent UI routes。它们不经 Tauri 转发。最终形成四条窄路径：

```text
本机管理：Frontend ── Tauri IPC ──> Rust PluginManager ── process ──> Provider
能力登记：Rust PluginManager ── runtime credential ──> Agent Server
能力设置：Frontend ── Agent UI credential ──> Agent Server
工具调用：Agent Server ── standard MCP ──> Provider ── Dlubal API ──> RFEM
```

`api-server` 不在以上任何路径中。它仍独立处理 Project/Workspace 业务。另一种方案是由 Tauri 原子写入 Agent 私有 MCP config，让 Agent 按 mtime 重载；现有 `.mcp.json` 没有安全的动态 credential、generation、lease 和应用确认语义，本稿不推荐这条路径。让 api-server 监督 Provider 更会把本机路径、进程和 secret 带入 Business API，因此排除。

### 3.4 api-server 什么时候才有角色

首版没有必要为插件新建 API module 或数据库表。若以后出现账号同步、组织级发布目录、许可证/entitlement、管理员禁用、跨设备审计等真实业务需求，api-server 可以拥有这些**业务控制面记录**；Tauri 仍是每台机器安装与运行状态的 owner，Agent Server 仍是工具 registry 与执行 policy 的 owner。即使引入这些能力，api-server 也只返回期望策略或 catalog 数据，不成为 MCP gateway，不持有 RFEM key，不管理 PID/端口，也不代理工具调用。

## 4. 所有权与通信

### 4.1 术语

| 名称               | 含义                                  | 示例                                         |
| ------------------ | ------------------------------------- | -------------------------------------------- |
| Plugin package     | 可安装的领域能力包                    | `dlubal-rfem`                                |
| Package version    | 同一包的不可变发布版本                | 从 Python project version 生成，不在多处手填 |
| Installation       | 本用户本机安装记录                    | 版本、平台、安装状态、当前活动版本           |
| Connector instance | Agent 识别本地连接的持久身份          | `ci_` 加 32 位十六进制，沿用现有 validator   |
| Process generation | 某次启动实例                          | 每次启动递增，防止旧事件覆盖新状态           |
| MCP Provider       | 包内适配工程软件的运行服务            | `dlubal_rfem_mcp`                            |
| Tool identity      | connector instance + native tool name | 某 RFEM 实例的 `health_check`                |

首版一个 plugin ID 只有一个安装实例和一个活动版本。更新保留 connector instance ID 与显式用户偏好；彻底删除配置再重新安装会生成新身份，不自动继承旧的高风险授权。

### 4.2 Owner 表

| Owner               | 权威内容                                                                                                 | 对外边界                                                          |
| ------------------- | -------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------- |
| Desktop Frontend    | 页面、搜索筛选、用户操作、状态展示、审批提交                                                             | 本机操作走 typed Tauri IPC；工具设置与对话走现有 Agent connection |
| Tauri PluginManager | catalog 信任、软件版本检测、安装文件、操作进度、版本、端口、child process、Host credential、运行连接发布 | 窄 commands/events；认证的 Agent runtime control route            |
| api-server          | 首版无插件职责；未来可选的组织 catalog、entitlement 与审计业务记录                                       | 独立 Business API；永不进入 Provider lifecycle 或 MCP data path   |
| Agent Server        | 活动工具 registry、连接可用性视图、工具选择、审批 policy、run/checkpoint/interrupt                       | LangGraph API、Agent UI/runtime routes、标准 MCP                  |
| Provider            | typed tool schema、软件配置校验、RFEM session、worker、实际 API error                                    | 标准 MCP tools；transport auth                                    |
| RFEM                | 工程模型、计算和最终工程状态                                                                             | Dlubal 官方 API                                                   |

Tauri 安装记录不保存第二份 run 状态；Agent 不读取 Tauri 的安装数据库；Frontend 不保存权威进程状态；Provider 不读取 LangGraph Store。前端缓存和 release 预览都必须带来源与版本，不能覆盖真实 owner。

```mermaid
flowchart LR
  UI[Desktop 插件页面] -->|typed IPC 本机管理| Host[Tauri PluginManager]
  Host -->|下载和验证| Catalog[受信任发布目录]
  Host -->|启动 停止 回收| Provider[RFEM MCP Provider]
  Host -->|连接 snapshot / lease / drain| Agent[LangGraph Agent Server]
  UI -->|工具预览 选择 审批策略| Agent
  Agent -->|MCPAdapter discovery / tool call| Provider
  Provider -->|Dlubal API| RFEM[RFEM]
  Chat[assistant-ui 对话] -->|LangGraph SDK 流和 resume| Agent
  API[api-server<br/>Project / Workspace<br/>首版独立于插件链路]
```

Tauri 对 Agent runtime control route 的调用属于固定 operation adapter，不提供 URL、method、headers 可自由填写的通用 HTTP 代理。它只发布连接状态，不携带用户工具调用。聊天流和插件页的 Agent-owned 工具设置继续直接使用现有 Agent connection；api-server 不作中转。

### 4.3 这里一共有哪些 runtime

- 插件页面只是现有 Next.js static export 的一个 route，不是新 runtime。
- `PluginManager` 是编译进现有 Tauri Core 的 Rust 模块，不是再启动一层 Rust 服务。
- `dlubal-rfem` 安装后是一组静态文件；只有用户点击启动时，它的 MCP Provider 才成为一个由 Tauri 监督的独立 child runtime。
- Agent Server 是另一个独立 runtime，负责模型、run、工具发现和审批；它直接连接 Provider。
- api-server 是已经存在的独立 Business API runtime，但首版插件链路不调用它。
- RFEM 是 OpenDesign 之外的权威工程软件进程；Provider 通过 Dlubal API 连接它，Tauri 不接管 RFEM lifecycle。

因此“插件属于另一个运行时”的准确说法是：**插件包本身是交付单位，其中的 MCP Provider 在启动后是独立 runtime；负责管理它的 Rust 代码仍在现有 Tauri runtime 内。** 第二个工程软件插件原则上拥有自己的独立 package、process、lock、配置和测试，不能与 RFEM Provider 共用 Python environment 或进程。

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

参考用户图片的双栏组织：顶部图标、名称、说明、版本与主操作；左侧概览、运行条件、文档链接；右侧工具列表和策略。版本区分开 plugin version、检测到的 RFEM exact build、匹配的 artifact variant 与其中锁定的 `dlubal.api`，并展示匹配依据；用户只在存在多个 RFEM 安装时选择目标实例，不能手工选择或覆盖 `dlubal.api`。保留本项目 shadcn/Base UI 的 Dialog、Tabs、Collapsible、Checkbox、Button、Badge、ScrollArea 组合，遵循现有 Design System，不照搬参考图的品牌和低对比度文字。

右侧每项显示：工具名、Provider description、风险说明、启用开关、审批方式。展开后可查看 input schema；这些数据来自 MCP 返回值。MCP annotations 是 Provider 声明，不是安全证明；缺失或未知 annotations 归为“风险待确认”。

只读与写入分组可以作为阅读辅助；`run_rfem_script` 必须显示会执行脚本、可能更改模型。首版“工具预览”指查看能力，不包含让用户在插件页直接执行任意工具的 Playground。

### 5.4 状态与按钮

| 用户看到的状态       | 可用操作             | 说明                           |
| -------------------- | -------------------- | ------------------------------ |
| 未安装               | 安装、查看发布预览   | 不显示为可在对话中使用         |
| 下载 / 校验 / 安装中 | 查看进度、取消       | 离开页面不取消安装             |
| 已安装、未启动       | 配置、启动、卸载     | 完整安装事务已完成             |
| 启动中               | 查看进度             | 禁止重复启动                   |
| 运行中、等待 Agent   | 停止、重试连接       | 进程已启动，不代表工具已接入   |
| 已接入、RFEM 未就绪  | 诊断、配置、停止     | MCP 就绪与工程软件连接分开展示 |
| 已接入、可使用       | 调整工具、停止       | 以 Agent 确认的 revision 为准  |
| 正在停止             | 查看正在进行的调用   | 先停止接纳新调用               |
| 失败                 | 明确原因、重试或修复 | 保留安装、运行、连接各自状态   |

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
│       │       ├── software_detection.rs  # Windows 软件及版本探测
│       │       ├── installer.rs           # 安装事务
│       │       ├── lifecycle.rs           # 进程/端口/操作状态
│       │       └── agent_connection.rs    # 固定 Agent runtime HTTP
│       ├── permissions/                   # 显式 command ACL
│       └── tests/
└── backend/
    ├── api-server/                        # 保留 Project/Workspace；P1 无插件模块
    ├── agent-server/                      # 独立项目，保留目录
    │   ├── langgraph.json                 # 保留现有官方 http.app / auth 配置
    │   └── app/
    │       ├── control_api/
    │       │   ├── app.py                 # 在现有 Starlette app 注册 plugin routes
    │       │   └── plugin_runtime.py      # Host/UI scoped 的薄 HTTP adapter
    │       └── agent/
    │           ├── agent.py               # 现有异步 graph factory
    │           ├── composition.py         # 唯一 create_deep_agent 调用点
    │           ├── plugin_runtime/
    │           │   ├── registry.py        # snapshot/lease/gate
    │           │   ├── connections.py     # FastMCP clients 与 MCPAdapter
    │           │   ├── discovery.py       # run tool catalog
    │           │   └── skills.py          # 只读 skill mounts
    │           └── params/middleware/
    │               └── approval/          # policy、Store 与 interrupt
    └── plugins/                           # 独立插件项目集合，从 mcp-providers 迁移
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
            ├── skills/                    # 可选；首包 P1 可为空
            ├── scripts/build-plugin.ps1  # 拟新增发布构建
            ├── packaging/                # 打包配置与必要 hook
            └── tests/
```

上述文件划分表达职责；`apps/backend` 仍只是组织目录，`api-server`、`agent-server` 和每个 `plugins/<id>` 都是独立 deployable unit，不共享 Python environment、lock 或 runtime state。实施时按实际大小合并，不为每个状态或请求额外创建私有 wrapper。Rust 进程树等纯 Host 能力确需复用时再提取，不能让 RFEM 业务进入 Agent lifecycle 模块。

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
│   └── dlubal-rfem/<plugin-version>/<artifact-variant-id>/
│       ├── release.json                  # 构建生成的交付描述
│       ├── runtime/                      # exe + Python/native dependencies
│       ├── assets/
│       ├── skills/                       # 可选，只读 instruction resources
│       ├── tool-preview.json             # 构建生成，非权威运行时 schema
│       ├── configuration.schema.json     # 从 Provider Settings 生成的配置表单 schema
│       └── notices/                      # 包内依赖说明
├── data/<connector-instance-id>/          # 用户非秘密配置
├── secrets/                              # 仅 Host 解密的用户级加密内容
├── logs/<connector-instance-id>/          # 有界、脱敏
└── staging/<operation-id>/               # 下载/解包事务
```

路径以 Tauri path API 为准，不拼接中文用户名或硬编码 `C:\Users`。Agent 不读取安装记录、runtime、secret 或日志；未来只可通过固定 root 下经过 Host 验证的 `skills/` 建立只读 mount。安装目录只允许应用自行管理的目标；卸载不触碰用户 RFEM、工程模型和 Agent thread/checkpoint。

### 7.2 元数据与单一事实源

标准 MCP 并未定义本项目所需的 Windows 安装事务。Host 需要最小交付描述，但它不能演变成第二套 MCP 工具协议。

建议继续由 `pyproject.toml` 的 project name/version/dependencies 拥有 Python 包身份；补充构建后，生成 `release.json` 和 catalog 条目。少量 Desktop 展示/启动信息可放在 project 的 `tool.desktop-plugin` 扩展表，字段在实施前由 Host typed model 定义。**这部分是拟议的应用交付 metadata，不是官方 MCP manifest，也不是已存在的配置。**

交付描述只需要包 ID、plugin 版本、artifact variant ID、平台、最低 Host contract 版本、component 列表、相对可执行入口、固定启动模式、标准 MCP transport/path、可选 skill 相对目录/digest、图标/说明引用，以及结构化的软件 compatibility。一个 plugin release 可以有多个不可变 artifact variant；variant 至少由平台、RFEM 精确 build 集合和 `dlubal.api` 精确版本区分。发布 catalog 持有每个 variant 的下载 URL、字节数、SHA-256 和签名；归档不能用自己内部的 hash 证明自身可信。

工具参数/返回值、risk annotations 和 RFEM 配置字段由 Provider 的 Pydantic/FastMCP source 产生，不再手工写进 catalog。工具预览通过构建时 `MCPAdapter.list_tools()` 生成，标注版本和生成来源。未安装时显示“发布预览”；运行后用 Agent 发现的真实列表替换；安装但未启动时显示“上次发现”或“发布预览”，不把缓存称为在线状态。

`tools/list` 不包含 Provider Settings schema。启动前的配置表单单独读取归档内 `configuration.schema.json`：构建时由 Settings 生成可编辑字段、类型和 secret 标记，剔除真实 secret、机器路径默认值和 Host 保留字段。归档 digest 同时覆盖它；Host 通过受限 DTO 给前端，不开放任意文件读取。启动前只做结构校验，RFEM 配置语义与连接诊断仍由 Provider 完成。

### 7.3 信任与构建要求

首版 catalog 随 Desktop 构建发布，仅列允许的第一方 ID/版本/平台及固定 HTTPS artifact。用户点击安装只传 ID 与版本，不能传 URL、可执行路径、shell script 或任意参数。若以后允许独立更新 catalog，必须先增加可信签名和版本回退策略。

安装过程校验受信任 catalog 的 digest、平台与兼容版本；解包拒绝绝对路径、`..`、符号链接/reparse point 越界、重复覆盖、过大文件和解压体积超限。失败只清理本 operation 的 staging。更新新版本须先完整安装再切 active 指针，不能就地覆盖正在运行的旧文件。版本目录与安装记录不是一次文件系统原子操作：先持久化 operation journal，再发布完整不可变目录，最后原子替换 installation/active 记录；启动恢复按 journal 完成提交或回收孤立目录，拒绝残缺版本启动。

当前 Provider 没有正式 build-system/console entry；这两项及 release pipeline 须补齐。当前 `script_runner.py` 确实通过 `sys.executable -m dlubal_rfem_mcp.worker` 启动 worker；冻结后必须改成明确的 `--worker` dispatch 或独立 worker executable，不能误启动第二个 MCP server。P0 同时验证 server 和一次性 worker 的启动、正常退出、超时与树回收，不能只验证 MCP discovery。

### 7.4 RFEM 版本检测与兼容包选择

“对应本机 RFEM 版本”不能在安装时临时拼 Python 依赖。发布流水线应提前为每条受支持兼容线构建不可变 artifact，并在受信任 catalog 中声明：

| 字段                       | 含义                                                |
| -------------------------- | --------------------------------------------------- |
| `artifactVariantId`        | 同一 plugin release 下不可变的兼容构建身份          |
| `software.product`         | `dlubal-rfem`                                       |
| `software.major`           | 首版为 `6`                                          |
| `software.supportedBuilds` | 已验证的 RFEM 精确 build 列表；不能靠字符串范围推断 |
| `adapter.dlubalApiVersion` | 按上述 build 对应关系在 artifact 内精确锁定的版本   |
| `hostContractVersion`      | Tauri 安装/启动 contract 版本                       |
| `mcpProtocol`              | Provider 实际支持的 MCP transport contract          |
| `artifact`                 | Windows architecture、URL、size、digest、signature  |

Tauri 在安装前执行只读 Windows detector：先读取经批准的 Dlubal 注册表项，再检查已知安装位置和 executable file version；每个候选只返回安全的 product/version/architecture 摘要给 WebView，原始路径留在 Rust。当前 Provider 的 `find_dlubal_exe(...)` 只能寻找 RFEM 6 路径并选择排序靠前项，不能证明精确兼容性，因此不可直接当作安装 resolver。

选择规则固定为：先用本机 RFEM 精确 build 查 `supportedBuilds`，再从命中的 variant 中选择最高稳定 plugin release；`adapter.dlubalApiVersion` 不参加“取全局最新版”的排序，也不作为用户可手填选项。若安装了多个 RFEM 版本，页面让用户选择目标实例并记住其安全 identity；若没有唯一的精确兼容 variant，则停止安装并显示已检测 build 和 catalog 支持列表。不能静默退回“最新包”、在线安装一个不同 `dlubal.api`，或宣称未经真实测试的 build 兼容。安装记录同时固定 plugin version、artifact variant ID、目标 RFEM safe identity 和 `dlubal.api` 版本。Provider 启动后继续复核实际 RFEM/API 状态，防止安装到启动之间软件被升级或移除。

兼容 artifact 自带其锁定的 Python runtime、`dlubal.api` 和 Provider，不向 RFEM 安装目录执行 `pip install`，也不修改 Dlubal 自带 Python 环境。这样 RFEM 更新、插件回滚和第二个软件插件都保持隔离，卸载 OpenDesign 插件也不会破坏 RFEM。

首个 artifact 不能因为仓库当前使用 `dlubal.api==2.14.13` 就继续沿用，也不能因为 registry 当前最新是 `2.15.10` 就直接升级。Dlubal 官方安装文档给出的例子是 API package `2.10.7` 对应 RFEM `6.10.0007`，并说明其他 RFEM 版本需要手动选择对应 package；官方 release notes 也会标记需要采取行动的破坏性变化。发布流水线必须先从这些官方资料形成 `RFEM exact build → dlubal.api exact version` 映射，再对每个映射至少执行一组真实 RFEM smoke，最后才允许写入 catalog。若证据最终指向 2.14.13、2.15.10 或其他版本，就锁定该版本；缺任一证据即不发布该 artifact。[Dlubal Scripting Console](https://apidocs.dlubal.com/installation_console.html)、[Dlubal API release notes](https://apidocs.dlubal.com/release_notes.html)

## 8. 完整运行路径

### 8.1 打开页面

1. Root Layout 渲染现有 sidebar；点击“插件”导航 `/plugins`。
2. 前端订阅 Host event，再查询完整 snapshot；按 revision 丢弃旧事件，补齐订阅期间发生的变化。
3. Host 返回 catalog + 安装/进程摘要；Agent 不可用也能返回这些内容。
4. 用户展开详情；Agent ready 时通过窄 adapter 获取工具列表与偏好，否则展示有来源的缓存。

### 8.2 安装

1. 用户点击安装；前端只发送 plugin ID、目标软件 safe identity 和 operation request ID，不发送下载 URL、executable path 或 Python package name。
2. Tauri 重新检测目标 RFEM executable 的 product/version/architecture，以受信任 compatibility catalog 选择唯一 artifact；检测结果变化、无匹配或多义时停止并返回可解释状态。
3. Host 验证 catalog、平台、磁盘空间，获取该包互斥锁。同一 request 重试返回同一 operation。
4. 下载至 staging，逐步报告已下载字节；总大小未知时显示阶段进度，不伪造百分比。
5. 校验签名、digest、归档、入口和 manifest 后解包。此阶段不执行安装包提供的任意 post-install script。
6. 按 journal 提交版本目录和安装记录，生成/恢复 connector instance ID，并记录其目标 RFEM safe identity 与 compatibility evidence；完成后状态为 installed/stopped。
7. 用户切页或 WebView 刷新不影响 Host operation；重新查询可继续观察。取消在事务提交前回收 staging，提交后返回已安装结果。

### 8.3 配置与启动

1. 详情页显示检测到的 RFEM 版本、所选插件/API adapter 版本、compatibility 依据和配置状态。默认可沿用 Provider 已有的 Dlubal 官方 API key 配置发现；用户填写或覆盖的 key 通过 secret setter 传 Host 加密保存，不在回读 DTO 中返回。
2. 非秘密配置字段仍由 Provider Settings 派生；Host 只保存并传递，Provider 做语义校验。受管模式禁用安装目录隐式 `.env` 查找，显式提供配置/环境；源码开发模式仍可保留现有 `.env`。
3. Host 再次验证目标 RFEM 版本仍与已安装 artifact 匹配，创建新的 process generation，为该实例分配或复用已记录端口，并生成仅本次启动使用的 MCP credential。
4. Host 启动已验证的固定入口，绑定 `127.0.0.1`，放入自有 Windows Job Object，采集有界脱敏日志。
5. Host 确认自己的 child 仍存活，且通过 Windows 监听端口 owner 等证据确认该 socket 属于自有进程 generation，再把候选连接同步给 Agent。不能仅凭 TCP 可达就向占用者发送 MCP credential；该探测也不等于 MCP ready。
6. Agent 为该 connector 构造带 generation-scoped bearer auth 的 FastMCP client，通过 `MCPAdapter.list_tools(cache_mode="refresh")` 完成协议协商和真实发现，校验工具身份后原子提交 connector revision。Host 收到确认后页面才显示“已接入”。
7. 用户点击“检查连接”，插件页面直接调用 Agent UI-scoped diagnostic operation；Agent 再通过标准 MCP 执行固定的 `health_check`。它不经过 Tauri 或 api-server，也不把没有打开 RFEM 当作 MCP transport 失败。`inspect_rfem_api` 等独立能力仍按自身前置条件可用。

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
  UI->>Host: install_plugin(id, targetSoftwareId, requestId)
  Host-->>UI: operationId / revision / progress
  Host->>Host: 检测 RFEM 版本并选择兼容 artifact
  Host->>Host: 下载 校验 原子安装
  Host-->>UI: installed + stopped
  User->>UI: 启动
  UI->>Host: start_plugin(id)
  Host->>P: 固定入口 + 端口 + 本次凭据
  Host->>A: 认证连接快照
  A->>P: MCPAdapter.list_tools（自动协议协商）
  P-->>A: 标准工具描述
  A-->>Host: applied revision + discovery result
  Host-->>UI: 运行状态 + 接入状态
  UI->>A: 读取工具 / 保存选择和审批策略
```

### 8.4 进入对话并调用

1. 用户从插件页返回新对话/历史；继续使用现有唯一 `useStreamRuntime`。
2. LangGraph 进入现有异步 graph factory。只有真实 `threads.create_run` 才打开 plugin run scope；schema、graph 等 introspection 访问不连接 Provider。
3. factory 原子读取当前 plugin runtime snapshot 和 Agent-owned 工具偏好，为每个 eligible connector 创建独立 FastMCP client，经 `MCPAdapter.list_tools(cache_mode="use")` 取得本次 run 的真实 `BaseTool`，过滤后传给 `create_deep_agent(tools=...)`。
4. 同一个 factory 将已启用的插件 skill 目录作为只读 backend route，并把虚拟路径加入 `create_deep_agent(skills=...)`。工具与 skill 使用同一 package revision snapshot，但保持不同权限语义。
5. 模型选中某工具后，Agent 在 `wrap_tool_call`/approval 执行入口再次确认连接 generation、lease、draining、工具启用状态和当前审批限制。
6. 需要审批时用现有 LangGraph interrupt；前端展示真实工具/参数和选择，经官方 SDK 提交 resume，后端重新检查后调用。
7. Provider 校验参数，管理 worker/session，调用 RFEM；Agent 和 UI 保留结构化成功/失败结果，工程结果以 RFEM 后置检查为依据。

当前工作树的 `agent.py` 已经是异步上下文管理 graph factory，`composition.py` 才是唯一 `create_deep_agent` 调用点。新设计沿用这个入口并向 `build_agent_graph` 注入本次 run 的 tools、skill mounts 和执行 gate；删除运行中临时修改 `ModelRequest.tools` 的旧 `RuntimeMCPToolsMiddleware`。每个 run 重新组装 graph 是 LangGraph 官方为动态 MCP catalog 给出的部署模式，不是为每个插件复制一套 agent、state machine 或 assistant-ui runtime。[LangChain MCP connections](https://docs.langchain.com/oss/python/langchain/mcp/connections)

### 8.5 停止、卸载、退出

正常停止先通知 Agent 将该 connector 标记为 draining：不接纳新的调用，但保留已有 in-flight 计数。generation/最新许可检查和 in-flight 登记必须在同一原子 gate 内完成，调用结束在 finally 释放，防止 drain 插入“检查通过”和真正调用之间。续租不能解除 draining；只有明确的新 generation 启动才能重新接入。等待已有调用结束后，撤销接入，再由 Host 终止自身拥有的 Provider tree。首版可先等待 10 秒；仍忙则保持“等待执行结束”，提供单独的“强制停止”操作，而不是自动把长时 RFEM 调用杀掉。

强制停止会回收本应用拥有的 Provider/worker；后端将不确定的调用标为结果未知，不重放写操作。它不承诺关闭 RFEM、取消 RFEM 内部计算、保存模型或撤销之前的修改。Agent 若已断开而无法确认忙闲，页面必须显示“无法确认执行状态”，仅允许明确的强制停止路径。

卸载复用停止流程。默认删除包文件，将安装记录变为 `not_installed` 的最小身份记录，保留 package ID → connector ID、端口和用户配置关联，以便重装恢复偏好；它不是已安装状态。“同时删除配置”是独立选择，删除 Host secret 并经 Agent 接口清理对应偏好，完成后再移除身份记录。Agent 不可用时保留待清理 operation 与身份关联，不能直接删其 Store 文件或宣称已完全清理。始终保留工程模型、线程和审计结果。

正常关闭窗口/退出请求在 Tauri `CloseRequested` / `ExitRequested` 阶段协调：先 draining，有 in-flight 时等待；10 秒后仍忙则保留应用并提供“继续等待 / 强制退出”。只有已完成 drain 或用户选择强制退出后，才回收 Provider tree，再关闭 Agent Server。不能等到 `RunEvent::Exit` 已发生后再请求交互。

OS 强制结束、崩溃等无法等待的情形由 Job Object 和 lease 失效兜底，未确认调用按外部结果未知恢复。下次启动重新检查安装 journal 和实际运行状态，绝不因磁盘保存了 running 就认为进程还活着。

## 9. Agent Server 接受连接与发现工具

### 9.1 “稳定”的具体含义

首包 endpoint 形如 `http://127.0.0.1:<assigned-port>/mcp`。首次优先尝试当前 8765；不可用时选择空闲端口并写入该安装记录。此后普通停止/启动复用已分配端口，package 更新保留 connector instance ID。

已经分配的端口发生占用时，启动失败为 `portInUse`，不连接、不接管、不终止占用者。用户可选择“重新分配连接端口”：Host 选择新端口、启动并完成 Agent 同步后再提交新记录。地址变更有 revision，所有消费者经 registry 获取最新值，不在前端、Agent source 或 prompt 中写死 8765。

这是“稳定身份 + 正常情况下稳定 URL + 明确的重分配”，不是操作系统保证端口永久可用。首版不增加 Tauri MCP 反向代理来制造永不变化的入口。

### 9.2 接收的是受管 connection descriptor，不是裸端口

Frontend 不向 Agent 提交端口。Tauri 在确认 child 与监听 socket 同属本次 process generation 后，通过现有 Agent Server 端口上的认证 custom route 提交一个完整、窄化的 descriptor。最小语义如下；正式 schema 由 Agent 的 Pydantic model 生成：

| 字段                          | 用途与约束                                                                                                       |
| ----------------------------- | ---------------------------------------------------------------------------------------------------------------- |
| `pluginId` / `packageVersion` | 对应已验证安装包；只作来源与兼容性审计                                                                           |
| `connectorInstanceId`         | 跨重启稳定的工具 policy 身份，必须匹配受限格式                                                                   |
| `processGeneration`           | 每次 Provider 启动变化，阻止旧连接和旧审批复用                                                                   |
| `endpoint`                    | 完整 `http://127.0.0.1:<port>/mcp`；拒绝其他 scheme、非精确 loopback host、userinfo、query、fragment 和任意 path |
| `credential`                  | 本 generation 的 write-only bearer token；仅进入 Agent 内存 client，不在 GET、日志或 checkpoint 中返回           |
| `configurationRevision`       | 证明 Provider 当前采用的配置版本                                                                                 |
| `expiresAt` / `hostRevision`  | lease 与 Host 原子 snapshot 顺序                                                                                 |
| `skillBundles`                | 可选的已验证 skill component ID、版本、digest 和相对目录；不接受 WebView 提交的绝对路径                          |

Agent custom app 将通过验证的 snapshot 原子写入进程内 `PluginRuntimeRegistry`。这是 Agent-owned 的临时连接/能力状态，不是 LangGraph Store、thread state 或磁盘配置；custom route 与 graph factory 必须在同一 Agent Server 进程共享这一 service。Agent 重启后 registry 为空，只提供内建能力，Host readiness 后重新发布完整 snapshot。

旧 `.mcp.json` watcher 不保留为 production、managed 或 fallback 模式。独立开发与测试改用显式 fixture：在进程内 FastMCP target，或经同一个受认证 runtime route 注入短生命周期的 loopback test Provider。这样可以完整删除 mtime/file parsing、legacy connector sentinel 和两套 source precedence。

### 9.3 官方 MCP discovery 链路

1. runtime route 先校验 Host principal、host revision、connector identity、endpoint 和 generation，不连接未知地址。
2. Agent 为每个 connector 创建独立 `StreamableHttpTransport`/`fastmcp.Client`，设置 bearer auth、`mode="auto"`、`trust_env=False`、受限 timeout 和禁止跨目标重定向。
3. 多插件通过 `ClientGroup` 获得 `{connector}_{native_tool}` 自动命名空间，并让每个 Provider 保留独立认证、协议协商与连接策略。P0 必须验证一个 connector 发现失败不会清空其他 connector；若一个多成员 group 无法提供该隔离，就用 `AsyncExitStack` 打开多个单成员 group/adapter 后合并结果。
4. attachment probe 使用 `async with MCPAdapter(...)` 和 `list_tools(cache_mode="refresh")`；成功后才提交 active revision，并为插件页生成脱敏的 discovered-tool descriptor。
5. 每个真实 run 再从同一 revision 构建 client，并以 `list_tools(cache_mode="use")` 取得可调用的 LangChain tools。缓存 key 至少隔离 connector、process generation、package version 和 auth principal；generation 改变不得命中旧缓存。
6. factory 按用户启用列表过滤真实 tools，再交给 `create_deep_agent`。不在 prompt、Frontend 或 catalog 复制参数 schema。
7. `BaseTool` 持有 FastMCP client。OpenDesign 的 factory 是 async context manager，因此首版让 adapter context 覆盖整个 run，使同一 run 的多次调用可复用 session；中断、错误或取消时由 factory teardown 关闭。恢复 interrupt 会形成新 run，并重新发现、重建和复核 generation。

LangChain 官方说明 `MCPAdapter` 负责 transport inference、协议协商、连接和认证；多个独立 server 适合 `ClientGroup`；高并发部署应按 run 发现并复用经过 principal 隔离的 pool/cache。OpenDesign 采用这些 extension point，不实现 MCP JSON-RPC client。[MCP overview](https://docs.langchain.com/oss/python/langchain/mcp)、[Connections](https://docs.langchain.com/oss/python/langchain/mcp/connections)、[Authentication](https://docs.langchain.com/oss/python/langchain/mcp/auth)

FastMCP 4 与 MCP SDK 2 负责当前协议协商。这属于 client/server 协议细节；Agent 状态只表达“discovering / attached / failed”，不把某个 handshake 写成产品 contract。首包 Provider 与 Agent client 都必须在各自独立环境使用通过 Gate 的现代依赖线，并用真实进程间 integration test 证明 Streamable HTTP、认证、discovery 与 call；不建设 FastMCP 3 server 的跨版本兼容路径。

### 9.4 Run factory 是唯一动态组装点

当前 `app/agent/agent.py:agent` 已区分 introspection 与执行访问，并用 async context manager 保证 Project execution resource teardown。插件能力在这个 factory 中以同样方式打开：

```text
进入真实 run
  → 读取一个不可变 PluginRuntimeSnapshot
  → 打开本次 run 的 MCP clients/adapters
  → 发现并过滤 tools
  → 验证并建立只读 skill mounts
  → build_agent_graph(tools, skills, backend, execution_gate)
  → yield graph
  → run 完成、失败、中断或取消后关闭本次资源
```

`composition.py` 保持唯一 `create_deep_agent(...)` 调用点；`params/assembly.py` 接受已经解析好的能力参数，不读取 connection registry、不访问网络。introspection graph 不触发 Provider 连接或本机 plugin 文件读取；插件页面通过专用 UI route 查看 catalog，而不是依靠 graph schema 的副作用。

### 9.5 同步、恢复和权限收紧

Host 在 Agent 启动前注入新 host generation 与 runtime API credential。连接快照携带 generation、单调 revision 和 connector generations；Agent 拒绝旧世代/旧 revision。重复请求必须幂等，响应丢失时 Host 查询 applied revision 再决定重试。

建议 Host 每 5 秒续租，Agent 15 秒无续租即撤销 managed connector 的可调用资格。续租和进程监视由 Host 运行，不依赖 React 页面。具体间隔是初稿默认值，需要睡眠/恢复测试确认。

新增插件、新增工具、勾选工具、启用 skill 或放宽权限，从下一次 run 生效，使当前 run 的模型上下文与工具集合保持可解释。取消勾选、`block`、进程停止、lease 过期和权限收紧，在下一次工具实际执行前立即拦截。已经加载到当前 run 上下文的 skill 文本无法可靠“撤回”，但它不能绕过执行 gate；已经提交给 RFEM 的调用也无法靠工具列表撤回。

旧 approval middleware 在每次工具调用前重新发现整个 registry；迁移后须把“run 可见能力 snapshot”和“最新执行许可 gate”分开。恢复历史 interrupt 时重新校验 connector、generation、tool schema digest 与 policy revision；任一变化都要求重新审批或重新发起调用。

## 10. 工具、审批与插件 skills

### 10.1 四种不同的控制

| 控制            | 含义                                       | Owner                             |
| --------------- | ------------------------------------------ | --------------------------------- |
| 插件启动/停止   | 本地 Provider 是否运行并可接入             | Tauri                             |
| 工具启用/停用   | 当前用户是否让该工具进入 Agent 可见集合    | Agent Server                      |
| 调用审批方式    | 启用工具被选中后如何授权执行               | Agent Server 现有 approval policy |
| skill 启用/停用 | 哪些已安装 instruction resource 进入新 run | Agent Server；Host 只证明安装来源 |

工具由 `langchain.mcp.MCPAdapter.list_tools()` 发现并转换为真实 LangChain `BaseTool`；按用户选择过滤和按调用审核由 Agent middleware 完成。skills 不通过 MCP 端口发现，也不是 callable tool；Deep Agents 从 `create_deep_agent(skills=[...])` 指定的只读目录按需加载。两者可以来自同一个 plugin package，但注册、权限和生命周期不能混成一个开关。[LangChain MCP](https://docs.langchain.com/oss/python/langchain/mcp)、[Deep Agents skills](https://docs.langchain.com/oss/python/deepagents/skills)

新的 LangChain bridge 当前只把 MCP tools 接入 Agent，不提供旧 adapter 的 prompts/resources client API。因此未来 plugin skills 不能伪装成 MCP prompt 或 resource；它们必须走 Deep Agents skills 路径。Provider 即使对其他客户端暴露 MCP resources，也不代表 OpenDesign Agent 已消费这些 resources。[官方迁移指南](https://docs.langchain.com/oss/python/migrate/langchain-mcp-adapters)

### 10.2 官方 tool metadata 与审批迁移

新 adapter 将来源放在 `tool.metadata["mcp"]` 下。tool annotations 位于 `metadata["mcp"]["tool"]["annotations"]`，字段已标准化为 `read_only_hint`、`destructive_hint` 等 snake_case；server identity 位于 `metadata["mcp"]["server"]`。所有层级均可缺失，风险分类缺失或矛盾时按 `unknown` 处理。Provider annotation 是风险提示，不是授权；Agent 可以提高风险等级，不能让 Provider metadata 关闭 Agent 保留策略。[LangChain MCP tools](https://docs.langchain.com/oss/python/langchain/mcp/tools)

旧 `RuntimeMCPRegistry`、`RuntimeMCPToolEntry` 和 approval 对其 `registry_service` 的构造耦合全部删除。替代物是 factory 产生的 run-scoped `PluginToolCatalog`：它只把实际 `BaseTool` 与 `ToolIdentity(connector_instance_id, native_tool_name)`、generation、schema digest 和解析后的风险关联起来，不复制 Provider schema，也不负责 discovery。approval middleware 直接接收该不可变 catalog，并使用 LangChain `wrap_tool_call` extension point 在实际调用前执行最新 gate。

`MCPAdapter` 的错误语义直接保留：Provider 返回 MCP `isError=true` 时得到 `ToolMessage(status="error")`，transport/session failure 则抛出异常并归类为 connector failure。应用不再提供旧 `handle_tool_errors` 兼容选项。MCP elicitation 是另一类中途输入请求，新 adapter 默认把它转成 LangGraph interrupt；它不能代替 OpenDesign 的工具审批。前端在宣称支持 elicitation 前，须单独验证其 request-key、accept/decline/cancel resume payload 与 checkpoint 恢复。[官方迁移指南](https://docs.langchain.com/oss/python/migrate/langchain-mcp-adapters)、[MCP tools](https://docs.langchain.com/oss/python/langchain/mcp/tools)

### 10.3 偏好持久化

审批方式沿用现有 Store repository 的 `always_allow / ask / block`。当前 `approval/policy.py` 并未把 `ask` 定义为无条件每次询问，因此本稿采用“允许偏好 / 按审批模式审查 / 禁止执行”，并显示当前 run 的 mode。基本关系如下；连接撤销、工具停用、`block` 和 Agent 保留操作规则优先生效。

| 当前模式 | `ask` 的已有行为                               | `always_allow` 的已有行为 |
| -------- | ---------------------------------------------- | ------------------------- |
| `manual` | 通常人工询问；有效 task grant 可放行           | 可直接允许                |
| `auto`   | 只读可直接允许，其他进入自动审查或降级人工审批 | 仍受自动审查路径控制      |
| `skip`   | 普通调用可放行                                 | 普通调用可放行            |

首版不修改这些语义，也不把 screenshot 的“每次询问”直接映射到 `ask`。若未来需要无条件每次询问，须显式设计与 auto/skip/task grant 的优先级并修改 policy tests。

工具启用列表由 Agent 的独立职责 namespace 保存，按 connector ID + native tool name 寻址；不写入旧 MCP file 或 Tauri 安装记录。当前 custom route 源码明确没有 graph Store handle，而 `security/auth.py` 当前拒绝所有 UI Store 请求，因此这不是已具备能力。P0 必须验证 LangGraph 官方 Store API 加精确 `@auth.on.store()` namespace 授权，或另一个能取得同一 Server Store 的官方 extension point；不能在 HTTP route 新建一个与 graph 不共享的 `InMemoryStore`。官方能力无法满足时应先停下重审持久化边界，而不是把偏好移到 api-server 或 Tauri。[LangGraph resource authorization](https://docs.langchain.com/langsmith/resource-auth)

默认仅将审核过的首包只读工具选入；写入工具在审批闭环接通后才可选。新发现的未知工具默认关闭，删除的工具移除其可调用资格；新增版本改变 schema/risk 时需要重新确认高风险偏好。空选择就是没有该插件工具可用，不等价于“启用全部”。

选择/审批写入使用 expected revision，冲突返回最新值供重新展示；操作失败回滚前端 optimistic UI。离线时可看缓存但不接受假成功的策略修改。

### 10.4 先补齐审批闭环，再开放脚本工具

凡实际 policy 要求人工审批，都必须在对话中有可用的 interrupt/resume 界面。LangGraph 官方 HITL 路径把 run 暂停并经 resume 继续；本项目要复用现有后端 payload 和官方 SDK，不另造“插件审批事件总线”。[LangChain HITL](https://docs.langchain.com/oss/python/langchain/human-in-the-loop)

首阶段可以按现有 auto 模式的只读规则验证闭环，同时让 `run_rfem_script` 显示“审批功能接通后可启用”。其他模式若需要尚不可用的人工审批，必须明确提示前置条件并阻止该路径；不静默改 mode 或承诺所有模式已可用。第二阶段必须验证暂停、刷新恢复、接受、拒绝、过期审批、插件停止和版本变更，才可称写入工具已接通。不能为了让安装演示顺畅而默认设置 `always_allow`。

### 10.5 未来 plugin skills 的注册链路

一个 plugin package 可以同时包含 `provider` 与零到多个 `skill` component。OpenDesign 借鉴 Codex 的能力包组织方式，但 skills 使用 Deep Agents 的官方目录格式：每个目录有带 `name`/`description` frontmatter 的 `SKILL.md`，可带 examples/templates/reference files。它仍是 instruction resource，不是 Python module、hook 或动态代码。

Deep Agents 官方格式也允许 `scripts/`，但 OpenDesign 的第一版 plugin skill contract 明确不接受可执行脚本；支持文件仅作为只读说明、模板和静态资源。若以后允许脚本，必须先设计 E2B sandbox、依赖、网络、审批和输出证据，不能在 Agent Server 主机进程中直接执行插件脚本。

推荐生命周期如下：

1. package manifest 只声明 skill component ID、相对目录、digest、适用 Agent target，以及可选的 `requiresTools`；manifest 不复制 `SKILL.md` 正文。
2. Tauri 解包时验证目录 containment、reparse point/symlink escape、文件类型、总文件数/字节数、digest 和每个 `SKILL.md` frontmatter。安装完成只表示资源存在，不修改正在运行的 Agent。
3. Tauri 启动 Agent 时通过 child environment 给出唯一受信任 plugin content root；runtime snapshot 仅发布 root 下的相对目录与 digest，不把任意绝对路径或 WebView 输入交给 Agent。
4. Host registry 只记录 bundle 当前可用；用户启用选择由 Agent Store 的独立 skill-activation namespace 持久化。真实 run 的 graph factory 取“Host 可用 bundle ∩ 当前用户启用 bundle”，再验证 package/generation/digest，并在 `CompositeBackend` 增加只读虚拟 route，例如 `/plugin-skills/dlubal-rfem/<version>/`。
5. factory 将内建 `/skills/` 与本次激活的虚拟目录一并传给 `create_deep_agent(skills=[...])`。Deep Agents progressive disclosure 负责按需查看 skill；Agent 的 filesystem permissions 继续拒绝对 `/skills/**`、`/plugin-skills/**` 的写入。
6. skill 名称必须在本次 Agent 中全局唯一；建议使用带 package 前缀的稳定 ID。冲突、frontmatter 无效、digest 变化或越界路径只禁用该 skill component，不影响同包 Provider 或其他插件。
7. Deep Agents 的 general-purpose subagent 会继承 main agent skills，但自定义 subagent 不会。manifest 必须声明 target；composition 对 custom subagent 仅传入明确允许的 skill paths，并用测试固定当前 Deep Agents 版本的继承行为。

安装、Provider 启动和 skill 激活是三个状态。纯 skills 插件无需端口或 child process；带 Provider 的 skill 可以声明需要本包 connector 和具体 native tools。其依赖未 attached/未启用时，新 run 不加载该 skill，并在插件页说明缺失条件。skill 内容不能授予工具、改变 approval mode、读取 secret 或覆盖系统/开发者/Agent policy。

禁用或升级 skill 从下一次 run 生效；已经进入当前模型上下文的说明无法中途删除。Provider 停止会立即阻断工具调用，同时让依赖该 Provider 的 skill 不再进入新 run。首包 P1 可以没有 skill；第一个 skill component 应作为独立阶段，用确定性任务证明“安装 → 启用 → 新 run 可发现 → 禁用后新 run 消失”。

## 11. 拟议 contract 与认证

以下名称用于描述接口职责，尚无实现，也不是固定 API reference。正式 contract 从权威 typed source 生成，本文不维护第二份完整 JSON schema。

### 11.1 Frontend → Tauri

| 拟议 command                   | 请求语义                     | 返回语义                |
| ------------------------------ | ---------------------------- | ----------------------- |
| `list_plugins` / `get_plugin`  | 目录或特定 package ID        | 已脱敏快照与 revision   |
| `install_plugin`               | ID、固定 version、request ID | 可查询的 operation      |
| `cancel_plugin_operation`      | operation ID                 | 取消结果或已提交结果    |
| `start_plugin` / `stop_plugin` | ID；停止区分正常/强制        | operation + 状态        |
| `uninstall_plugin`             | ID、是否删除配置             | operation + 结果        |
| `get_plugin_operation`         | operation ID                 | 阶段、进度、安全 error  |
| `set_plugin_config`            | 受限配置输入、secret setter  | 配置状态，不回显 secret |

Tauri command 到此为止：它们只管理本机安装、已验证 resource metadata 和进程。诊断、工具列表、skill 启用和审批偏好不通过 Rust proxy，而由 Frontend 使用现有 Agent UI credential 直接调用 Agent-owned route。事件建议命名 `plugin-lifecycle`，包含 ID、generation、revision、operation ID 和安全状态。事件是通知，完整 snapshot 才是恢复依据。

Host DTO 以 Rust type 为权威，并生成 schema/TypeScript；Agent runtime request/response 以 Pydantic type 为权威，并从 OpenAPI/JSON Schema 生成客户端产物。生成物可校验漂移，禁止在 Rust、TS、Python 各自手写同一协议。Provider tool/config schema 继续从其实际 typed source 派生。

### 11.2 Tauri → Agent runtime HTTP

因为 snapshot 未来同时描述 MCP connector 与只读 skill bundle，建议使用独立的 `/plugin-runtime/` 前缀，避开 LangGraph 默认 thread/run/store 路由和已有 `/project-runtime/`：

| 拟议 operation                               | 职责                                                                                    |
| -------------------------------------------- | --------------------------------------------------------------------------------------- |
| `PUT /plugin-runtime/host-snapshot`          | 以 host generation/revision 原子替换 connectors 与已安装 skill bundle 的可用性 snapshot |
| `GET /plugin-runtime/status`                 | 返回 applied revision、连接/discovery/skill validation 摘要，不返回凭据或真实路径       |
| `POST /plugin-runtime/renew`                 | 续租当前 host revision，不扩展工具或 skill 权限                                         |
| `POST /plugin-runtime/connectors/{id}/drain` | 停止接纳该 connector 新调用，返回 in-flight 状态                                        |

这些 route 只接受 Tauri 的 runtime credential。停止后提交的新 snapshot 移除 connector；卸载前先从 snapshot 移除 connector 与 skill bundles，等待 Agent 应用，再删除文件。所有写操作经过 Agent 自身校验，不接收 executable、cwd、PID、RFEM script 或绝对安装目录。

Frontend 使用另一个 UI-scoped contract 读取已发现工具/skills、执行固定只读诊断、更新工具选择、skill activation 和审批策略。该 contract 使用现有 Agent UI credential，不能提交 connection URL、credential、文件路径、PID、任意 MCP method 或任意 diagnostic tool name。它直接进入 Agent Server，不经过 Tauri 或 api-server；正式 route 名称在实现计划中依据当前 custom app composition 固化。

这里的 Agent custom app 是 `agent-server` 自己的薄 HTTP 边界，不是独立 `api-server`，也不是新的 MCP gateway。`api-server` 继续按[目标 API Server](../../architecture/target-api-server.md)处理产品业务数据。

### 11.3 三类凭据分离

1. **Host → Agent 管理凭据**：每次 Host 启动生成、只授权窄 runtime routes，经 child environment 注入；UI 不接触，不复用 model key。
2. **Agent → Provider MCP 凭据**：每个 Provider generation 独立生成，Host 同时给 Provider 和认证的 Agent connection snapshot；在 Agent 内存 client 使用，不入 checkpoint。
3. **Provider → RFEM API key**：工程软件凭据，沿用 Provider 配置 owner；Host 仅作受管 secret 保管/传递。

当前 Provider 没有 MCP auth，旧 Agent file source 也拒绝 headers/auth，因此两侧都须实际补齐。建议 Provider 使用 FastMCP token-verification extension，通过 Authorization header 验证 Host 分配的启动凭据；Agent 按官方方式把 bearer auth 配置在每个 `fastmcp.Client` 上。不要放宽为任意 headers、remote URL 或 URL userinfo。[FastMCP Token Verification](https://gofastmcp.com/servers/auth/token-verification)、[LangChain MCP auth](https://docs.langchain.com/oss/python/langchain/mcp/auth)

这属于本机预配置凭据模式，不宣称实现了公开 MCP OAuth 服务。仍需验证 Origin/Host、仅绑定 loopback、拒绝跨站请求；CORS 不能代替认证。[MCP Streamable HTTP](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports)

Windows 持久 RFEM secret 建议使用用户级 DPAPI 加密，并限制文件 ACL；不使用 machine-wide 解密范围。进程/管理临时 token 只驻内存。用户修改 key 时不把旧 key 回填输入框；日志、错误和 IPC 回读只提供“已配置”等摘要。[Windows DPAPI](https://learn.microsoft.com/en-us/windows/win32/api/dpapi/nf-dpapi-cryptprotectdata)

子进程 environment 按职责构造：Agent 不取得 RFEM key，Provider 不取得 Host 管理凭据，脚本 worker 不取得任何 Host/MCP 管理 token。当前 `script_runner.py` 会把 Provider environment 传给 worker，必须改为仅包含 worker 运行所需的系统环境与 RFEM 配置；同时保持主进程/worker 的配置 revision 一致。Agent MCP client 继续 `trust_env=False`，管理 HTTP 和 MCP 请求不允许凭据随重定向转发到其他地址。

Tauri 需在 `build.rs` 和 permissions/capabilities 中显式限定新增 commands 到主窗口；保留 window permissions，不授权页面执行任意 shell 或任意文件读写。现有项目尚未完成这套自定义 command ACL，不能仅修改 capability JSON 就声称 Rust IPC 已受约束。[Tauri Capabilities](https://v2.tauri.app/security/capabilities/)

## 12. 错误、并发与恢复

| 情况                        | 期望结果                                                   |
| --------------------------- | ---------------------------------------------------------- |
| 重复点击安装/启动           | 同包串行、请求幂等，返回已有 operation，不生成两个进程     |
| 下载失败/取消/磁盘满        | 完整安装保持不变，清理本次 staging，可重试                 |
| 包 hash/平台/协议不兼容     | 安装失败且不执行归档内程序                                 |
| 安装期间页面刷新            | 从 operation snapshot 恢复进度                             |
| 端口占用                    | 明确 `portInUse`，不接管外部服务                           |
| child 在 discovery 前退出   | process failure；不能收到迟到结果后变为 ready              |
| MCP protocol/discovery 超时 | connector attachment failure，与 RFEM domain error 分开    |
| 一个插件断线                | 撤销该 connector；其他工具继续可用                         |
| 一个 skill 包损坏或冲突     | 禁用该 skill component；不执行其中内容，不清空其他能力     |
| skill 依赖的工具不可用      | 新 run 不加载该 skill，页面显示缺失条件                    |
| 策略提交响应丢失            | 查询 revision 确认，不盲目重复高风险放权                   |
| 更新失败                    | 旧版本文件和偏好保持可恢复；不重放旧工程调用               |
| Agent/Host 重启或电脑睡眠   | 新世代同步、旧 lease 失效，重新确认状态                    |
| 第二个 OpenDesign 实例      | 用户安装目录锁保证只有一个管理 owner；第二实例不操作其进程 |
| 强制退出中断 RFEM 调用      | 显示外部结果未知，要求诊断后决定后续操作                   |

UI error 采用 owner/category/retryable/operation ID 等安全字段。Host、Agent、Provider 分别保存自身诊断；不把 traceback、完整 script、environment、token 或私有路径拼进 toast。

## 13. 涉及的现有文件与迁移工作

下表中的“迁移/新增”是后续实施范围，不是本次已经修改。

| 文件或区域                                                                   | 计划变化                                                                                                                                   |
| ---------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------ |
| `apps/desktop/src/components/app-sidebar.tsx` 及测试                         | 新插件入口、active 路由、新对话/历史返回 `/`                                                                                               |
| `apps/desktop/src/app/(plugin)/plugins/page.tsx`                             | 新增薄路由；真实组合在 components/plugins                                                                                                  |
| `apps/desktop/src/components/MyAssistant.tsx`                                | 保持单 runtime；接通审批时复用现有 owner，不为插件复制 runtime                                                                             |
| `apps/desktop/src/components/plugins/`、hooks/lib                            | 新目录、详情、配置、工具 UI 和 IPC adapter                                                                                                 |
| `apps/desktop/tests/e2e/`                                                    | 导航、故障隔离、mock lifecycle、审批呈现；与 native smoke 分开                                                                             |
| `apps/desktop/src-tauri/src/lib.rs`                                          | 注册 PluginManager；CloseRequested/ExitRequested 协调；退出顺序；Agent ready 后同步                                                        |
| `apps/desktop/src-tauri/src/agent_server/launcher.rs`                        | 明确 managed 模式和临时凭据传递；不包含插件业务                                                                                            |
| `apps/desktop/src-tauri/src/plugins/`                                        | catalog、安装事务、状态、进程、端口、HTTP adapter                                                                                          |
| `apps/desktop/src-tauri/Cargo.toml`、`Cargo.lock`                            | 安装/校验/归档/secret/typed contract 所需依赖，实施时核实兼容性                                                                            |
| `apps/desktop/src-tauri/build.rs`、capabilities、permissions                 | 显式注册允许的自定义 command surface                                                                                                       |
| `apps/desktop/src-tauri/tests/minimal_ipc_surface.rs`                        | 从“仅 Agent lifecycle”改为新批准的职责边界；保留禁止通用进程、业务 schema 和泄密断言                                                       |
| `apps/backend/agent-server/pyproject.toml`、`uv.lock`                        | 删除 `langchain-mcp-adapters` 与 FastMCP 3；精确锁定 `langchain[mcp]`、FastMCP 4 与 MCP 2 可用组合                                         |
| `apps/backend/agent-server/langgraph.json`                                   | 保留现有 graph factory、`http.app`、auth-first 与 custom route auth                                                                        |
| `apps/backend/agent-server/app/control_api/app.py`、拟新增 `plugin_runtime/` | 在现有 Starlette app 注册 Host/UI routes；共享进程内 registry、Pydantic validation 与安全状态                                              |
| `apps/backend/agent-server/app/security/auth.py`                             | 增加 plugin runtime permission；若 P0 证实采用官方 Store API，则只授权 UI 精确职责 namespace                                               |
| `app/agent/agent.py`、`composition.py`、`params/assembly.py`                 | graph factory 按真实 run 打开 MCP/skill scope；保持唯一 `create_deep_agent` 组装入口                                                       |
| `app/agent/plugin_runtime/connections.py`、`discovery.py`（拟新增）          | FastMCP Client/ClientGroup、`MCPAdapter`、隔离 discovery、cache 与 generation                                                              |
| `app/agent/plugin_runtime/registry.py`、`schemas.py`（拟新增）               | Host snapshot、lease、drain/in-flight gate、tool/skill descriptor                                                                          |
| `app/agent/plugin_runtime/skills.py`（拟新增）                               | 相对路径/digest 校验、只读虚拟 mount 与 Deep Agents skills 参数                                                                            |
| `app/agent/params/middleware/runtime/mcp_config.py`、`mcp.py`                | 删除旧 file watcher、`MultiServerMCPClient`、动态 model-tool 注入和旧 registry types                                                       |
| `apps/backend/agent-server/.mcp.example.json`                                | 删除；开发/测试改用显式 in-process 或受管 loopback fixture                                                                                 |
| `app/agent/params/middleware/approval/`                                      | 解耦旧 registry；读取官方 MCP metadata，接入 run catalog 与最新 execution gate                                                             |
| `app/agent/params/skills/`、`params/backend/`                                | 支持 factory 提供的额外只读 plugin skill routes；保留内建 skills                                                                           |
| `apps/backend/agent-server/tests/agent/`、`tests/evals/context_v1/`          | 删除旧 `.mcp.json`/middleware fixtures，改测官方 adapter、graph factory、审批和 skill activation                                           |
| `apps/backend/mcp-providers/` → `apps/backend/plugins/`                      | 移动父目录、共同说明和首包；保留各自依赖边界                                                                                               |
| `apps/backend/api-server/`                                                   | 首版无插件代码、route、migration 或 lifecycle 变更                                                                                         |
| `dlubal_rfem_mcp/__main__.py`、`server.py`、`tools.py`、`logging_config.py`  | 按 FastMCP 4/MCP 2 公开 API 重建 server composition、tool result/annotation、middleware、auth 与 Streamable HTTP entrypoint；不留 3.x shim |
| `dlubal_rfem_mcp/settings.py`                                                | 受管端口、generation-scoped MCP token 与显式安全配置源                                                                                     |
| `dlubal_rfem_mcp/worker.py`、`script_runner.py`                              | 冻结入口、受限 worker environment、进程树回收和外部结果未知语义                                                                            |
| 首包 `pyproject.toml`、`uv.lock`                                             | 移除 FastMCP 3/MCP 1 约束；精确锁定 FastMCP 4、MCP 2 与最新可用支持依赖；按 RFEM build 精确锁定对应 `dlubal.api`                           |
| 首包 `tests/test_app.py`、`test_visibility_routes.py` 及新增 integration     | 改用 FastMCP 4/MCP 2 public client/server API，覆盖 in-process 与真实 Streamable HTTP/auth/discovery/call                                  |
| 首包 packaging、build script、release metadata                               | 每个 RFEM build mapping 可重复构建独立 artifact，生成 dependency evidence、交付 metadata 与预览                                            |
| `scripts/sync-python-environments.ps1`                                       | 更新 Provider 路径；仍每包单独 environment                                                                                                 |
| `scripts/install-dlubal-pydantic-schema.ps1`                                 | 更新首包路径                                                                                                                               |
| `scripts/check-docs.ps1`、`scripts/tests/check-docs.ps1`                     | 更新治理目录/必需文档路径与门禁 fixture                                                                                                    |
| `.gitignore`、`.graphifyignore`、CI/脚本中匹配旧路径的条目                   | 基于实际搜索结果更新，保留合理生成物忽略规则                                                                                               |

Agent 表格中的 `app/agent/...` 均相对 `apps/backend/agent-server/`；Provider module 路径均相对首包项目。

### 13.1 规则与长期文档的显式调整

当前根/模块 AGENTS 与架构明确禁止 Tauri 管 Provider、写 MCP config、持有 control token，Provider 禁止重复 manifest，Agent 仅消费 `.mcp.json`。本设计涉及这些边界的有意扩展，不能在实施中悄悄绕过。

建议在实施前形成一项 ADR，说明：

- Tauri 扩展到受管插件包/Provider lifecycle，并持有 scoped runtime credential；不扩展到 Agent reasoning 或通用 process API。
- Agent 使用现有官方 custom app 接收 managed plugin snapshot；现有 graph factory 通过 `langchain.mcp` 组装 tools，并以只读 resource mount 装载 skills；不 import Provider/plugin Python package，不引入 Business API。
- 删除 `.mcp.json` runtime source、`langchain-mcp-adapters` 和 model-call 动态注入 middleware；不保留生产回退开关。
- Agent 与第一方 Provider 分别锁定当前可用的 FastMCP 4/MCP 2 稳定线；Provider 的 RFEM build 差异只通过精确对应的 `dlubal.api` artifact 表达，不引入 FastMCP 3 双栈或跨主版本兼容例外。
- api-server 首版继续只拥有 Project/Workspace business vertical，不增加插件表、secret、进程管理或 MCP proxy。
- 允许最小交付 metadata 和构建生成的预览；工具 schema 仍以 Provider typed source + MCP 为唯一权威。
- `plugins` 是产品交付组织方式，Provider 是其中的运行角色，独立 Python project 边界保持不变。

对应更新根与各模块 AGENTS、目标架构、当前架构、Desktop/Tauri/Frontend/Provider 架构、`docs/governance.md`、文档地图、setup/testing。实现接通后才按证据更新 status 和 Changelog。本文不会把尚未批准的方案提前写成“已接受目标”或“已实现”。

### 13.2 目录迁移顺序

1. 记录当前 tracked/untracked 修改；保留用户源码、`.env` 和各自 `.venv`，不清理无关文件。
2. 接受 ADR、更新规则/架构后，将首包及共同说明迁到 `apps/backend/plugins/`，全仓搜索旧路径并逐处更新真实引用。
3. 为目标机器上的 RFEM 精确 build 建立 `dlubal.api` 对应证据；没有官方映射与真实 smoke 计划时不开始制作该 artifact。
4. 在首包独立环境中一次性替换 FastMCP 3/MCP 1 integration：更新 `pyproject.toml`，按 FastMCP 4/MCP 2 public API 重建 MCP-facing 文件与测试，生成新 lock；RFEM domain modules 只做新 boundary 所需适配，不维护旧 server 路径。
5. 在 Agent 独立环境中启用 `langchain[mcp]`、锁定 FastMCP 4/MCP 2，重建 graph-factory integration，并删除旧 package、source、tests、eval fixture 与 `.mcp.example.json`；同一提交不提供 runtime fallback。
6. 通过两个真实独立进程完成 Agent → Provider 的认证 Streamable HTTP discovery/call Gate，再构建 RFEM build 专属冻结 artifact 与 preview。
7. 根据新路径重建每包开发环境，不把旧 `.venv` 当可移动发布物；secret 迁移单独检查且不写入版本控制。
8. 运行 Provider/Agent/Host 和文档检查；确认没有 cross-project import、旧 adapter/FastMCP 3/MCP 1 引用或重复安装 owner。
9. 执行 `graphify update .` 更新导航图；图结果不替代 source/test。

## 14. 交付分期与验收

### 14.1 分期

| 阶段              | 结果                                                                                                                                    | 阶段门槛                                                                                                                     |
| ----------------- | --------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------- |
| P0：现代 MCP 基线 | 接受 ADR；Agent 与 Provider 分别升级并冻结 FastMCP 4/MCP 2；删除旧 integration；验证 graph factory、受管认证、RFEM/API 精确映射与冻结包 | 两个独立 lock 可复现；真实 FastMCP 4 Provider 可被 `MCPAdapter` 发现/调用；无 3.x/1.x/旧 adapter fallback；api-server 不参与 |
| P1：最小插件闭环  | 删除旧 MCP discovery；实现 `/plugins`、匹配安装、配置、启停、工具预览/选择、只读对话调用与卸载                                          | Windows 原生 Tauri 端到端成功；每个 run 通过新 factory 发现工具；全仓无旧 adapter/`.mcp.json` runtime 引用                   |
| P2：受审查写入    | `run_rfem_script` 审批/恢复、策略限制、elicitation 边界、忙时停止、真实 RFEM 后置验证                                                   | 前后端 interrupt/resume、generation/schema 复核和失败恢复均有证据                                                            |
| P3：skills 组件   | manifest、验证、只读挂载、启停、依赖条件、top-level/subagent target                                                                     | 确定性测试证明新 run 按 activation 加载，禁用/冲突/损坏 fail closed，skill 不能扩大工具权限                                  |
| P4：发布与维护    | 完整 Desktop/Agent 打包、签名安装器、插件版本更新/回滚                                                                                  | 干净 Windows 用户环境安装成功，无源码/系统 Python 假设                                                                       |

P1 可在现有开发态 Desktop/Agent 下验证真正的插件发布包安装，但不能据此宣布 OpenDesign 已具备终端用户生产安装能力。P4 是完整产品分发的独立交付门槛。

### 14.2 必须覆盖的验收场景

1. `/` 与 `/plugins` 导航、折叠侧边栏、历史和新对话返回、Dialog 键盘焦点、窄屏/明暗主题。
2. Agent 启动失败时目录/安装/停止仍可用；页面刷新不触发进程启动，也不丢 operation。
3. 单个/多个/升级后 RFEM 精确 build 检测、`RFEM build → dlubal.api → artifact` 精确选择、无官方对应或无实机证据时拒绝，以及完整归档安装、取消、坏签名/hash、平台不符、磁盘满、解包越界、更新中断和回滚；目录已发布但安装记录未提交时崩溃后可恢复。
4. 同一包双击启动只产生一个自有进程树；第二个 App 实例不能成为第二管理 owner。
5. 端口冲突不连到伪造或外部 MCP；重分配后所有消费者使用确认过的新 revision。
6. 未认证 runtime 写入和未认证 MCP 调用均失败；URL userinfo、非 loopback、任意 command/headers 被拒绝。
7. 实施当日重新核对官方 stable release；Agent 与 Provider 的直接 MCP 依赖均为当时最新可用版本，任何较低选择都有上游约束、RFEM mapping 和失败 Gate 证据，不采用 pre-release/yanked 版本。
8. Agent 环境可导入 `langchain.mcp`；旧 package、imports、middleware、file watcher、`.mcp.example.json` 和相应测试/eval fixture 均删除，未保留运行时 fallback。
9. Provider 环境只解析出 FastMCP 4/MCP SDK 2；FastMCP 3/MCP SDK 1 的 dependency constraint、deprecated import、server path、test fixture 和 compatibility shim 均不存在。
10. Agent 的 FastMCP 4 client 与首包 FastMCP 4 server 完成真实双进程 Streamable HTTP/auth/discovery/call；协议协商不依赖应用手写 handshake 分支。
11. 两个测试 Provider 同时接入且同名工具正确 namespaced；其中一个 discovery/call 失败不清空另一个；cache 不跨 generation/principal。
12. 首包三个真实工具正确展示；离线预览明确来源；禁用工具不会出现在新 run，并在旧 run 下一 call 被拦截。
13. policy revision 并发冲突、Agent 重启、Host 失联、lease 过期、系统睡眠后恢复。
14. MCP 运行中但 RFEM 未就绪时状态正确；真实 `health_check`、`inspect_rfem_api` 按各自条件工作。
15. P2 才运行写入/审批验收：接受、拒绝、刷新恢复、权限收紧、ask 与 auto/manual/skip 的真实组合、旧审批与新 schema 冲突、强停后不重放；drain/call 竞争不会放过新调用。
16. P3 验证 skill 安装/启用/禁用/升级、只读 mount、名称冲突、损坏 digest、工具依赖、top-level/subagent 不继承，以及当前 run 与新 run 的生效差异。
17. 卸载不删除 RFEM/工程文件/线程；彻底删除配置清理 scoped secret、Agent 工具偏好和 skill activation。
18. Tauri exit 清理 owned tree，忙时正常关闭等待用户处理；无明文 secret、script body、traceback 泄露到 IPC、event 或普通 UI；worker environment 不含 Host/MCP token。
19. 安装、启停、诊断和真实 Agent 工具调用均不访问 api-server plugin route；聊天调用链为 Agent Server → Provider，不经过 Frontend/Tauri/API proxy。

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
uv lock --check
uv sync --frozen --python 3.12.10
uv run --frozen python -c "from importlib.metadata import version; from langchain.mcp import MCPAdapter; print(version('langchain'), version('fastmcp'), version('mcp'))"
uv run --frozen python -m pytest -q tests/agent tests/test_langgraph_config.py tests/settings
uv run --frozen python -m pytest -q

# cwd: apps/backend/plugins/dlubal-rfem
uv lock --check
uv sync --frozen --extra test --python 3.12.10
uv run --frozen --extra test python -c "from importlib.metadata import version; print(version('fastmcp'), version('mcp'), version('dlubal.api'))"
uv run --frozen --extra test python -m pytest -q
```

版本刷新发生在上述 frozen 验证之前：实施者先按 2.4 更新直接依赖并重新生成 lock，保存 resolver/版本证据，再执行本节命令。还须新增包构建/解包后的独立进程测试、FastMCP 4 client ↔ FastMCP 4 首包 server 的认证 MCP integration、双 Provider 隔离、graph factory teardown、plugin skill read-only mount 和真实 Tauri WebView smoke。每个 `dlubal.api` artifact 必须另有对应 RFEM exact build 的实机 smoke；其他 artifact 的成功不能代替。浏览器 E2E 只能证明页面/adapter；`pnpm tauri build --no-bundle` 只能证明 build，不能证明安装器或 RFEM。已有公开资源 fixture 门禁不得用假资源掩盖。

本 Spec 属文档变更，交付时运行根目录 `pwsh -NoProfile -File scripts/check-docs.ps1`、文档门禁回归和本文 whitespace/链接检查；具体结果在本次交付说明中列出。

## 15. 后续迭代优先级

本稿已给出可讨论的默认值。下一轮优先收敛四处：

1. **统一现代 MCP Gate**：在各自独立 lock 中把 Agent 的 `langchain[mcp]` 和 Provider 的 FastMCP 4/MCP 2 同时接通，按 public API 重建两侧 integration，证明 auth、metadata、单/双 Provider、cache、failure isolation 与 teardown，并删除全部旧 runtime discovery 和 3.x/1.x 路径。
2. **RFEM 版本与发布包验证**：建立 RFEM exact build → `dlubal.api` exact version → artifact 的有证据 compatibility 表，并验证 one-folder 对每个 Dlubal SDK mapping 和 worker 是否成立；若不成立，明确改为受管 Python/uv 的完整依赖安装设计。
3. **管理边界验证**：在现有 Agent custom app 中验证 plugin runtime snapshot，并确认官方 Store API/授权能否让页面与 graph 使用同一 Store；实施 revision、租约和撤销，不创建第二个 Agent 服务，也不引入 api-server。
4. **写入与 skills 顺序**：先完成只读 MCP 闭环，再分别交付审批写入和 skill component；任何 skill 都不能把 `run_rfem_script` 或其他工具变成默认授权。

本文完成后继续作为活动 Spec 迭代；稳定决策进入 ADR/长期架构，已落地事实进入 status、setup/testing 和模块文档，再按仓库治理淘汰临时记录。
