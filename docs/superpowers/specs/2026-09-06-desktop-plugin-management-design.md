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

一个插件对应一个工程软件连接方法。`dlubal-rfem` 只检测、配置和暴露 RFEM 6 能力；即使同机安装 RSTAB 或 RSECTION，也不注册它们的工具、不安装对应 extra、不复用 Dlubal 官方 unified server 的多产品自动发现。未来支持其他 Dlubal 软件时分别建立新 package、connector identity、compatibility matrix、工具策略和验收证据。

本设计把管理面和调用面拆开。插件安装、密钥保管、进程启停由现有 Tauri Core 的 Rust 模块直接完成；对话中的工具调用由 Agent Server 直接通过标准 MCP 连接 Provider。`api-server` 不位于 `Frontend → Tauri → Provider` 的本机管理路径，也不位于 `Agent Server → Provider` 的工具数据路径。

### 1.1 本稿的主要建议

| 问题             | 建议默认值                                                                                           |
| ---------------- | ---------------------------------------------------------------------------------------------------- |
| 公开页面地址     | `/plugins`                                                                                           |
| App Router 目录  | `apps/desktop/src/app/(plugin)/plugins/page.tsx`                                                     |
| 后端插件源码目录 | `apps/backend/plugins/<plugin-id>/`，首包为 `dlubal-rfem/`                                           |
| 第一阶段平台     | Windows x64、单个本地用户、第一方受信任插件                                                          |
| 首包实现 owner   | 本仓库自行维护 RFEM-only Provider；本次重构一次性以 Dlubal 官方最新 `dlubal-mcp` 源码为完整开发起点，初始化后独立演进 |
| 首包运行方式     | 唯一方案：自包含 Provider variant；不保留 RFEM Python 或双环境运行 fallback                           |
| 安装对象         | 固定版本、签名的自包含 one-folder；每个 variant 内含私有 Python runtime、现代 Provider 与精确 `dlubal.api` |
| 版本匹配         | Tauri 按 `RFEM exact build → dlubal.api exact version → providerBuildId → artifact variant` 受信任映射选包 |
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
| 首个可交付闭环   | 真实安装、启动、完整 8 工具预览/发现/调用、审批恢复、停止与重启恢复                                  |
| 工具可用性       | 首版完整注册并默认启用本次初始化得到的 8 个 RFEM-only 工具；写入/脚本工具保留审批，但不延后、不隐藏、不裁剪 |
| Dlubal API Key   | 只允许用户在插件页手动输入；Tauri 存入 Windows Credential Manager，不读取或导入 Dlubal `config.ini` |

### 1.2 本轮复审结论

现有方案的职责边界基本成立：前端表达意图，现有 Tauri Rust Host 管本机安装与进程，Agent Server 管 MCP discovery、工具策略和 skills，Provider 管 RFEM 适配；不需要新增 FastAPI 插件服务。复审后仍有七项必须写进实施 Gate 的缺口：

| 优先级 | 缺口 | 本稿补充的决策 |
| ------ | ---- | -------------- |
| P0 | 仓库遗留 `mcp-providers/dlubal-rfem` 的来源与行为已经过时，继续迁移会把未知旧差异带进新架构 | 本次重构在空 staging 中以启动实施时的 Dlubal 官方最新稳定源码完整建立新代码树；初始化完成后转为本仓库自有基线，遗留目录只用于列出待删除引用 |
| P0 | 自包含包中的 FastMCP 4/MCP 2、精确 `dlubal.api`、gRPC/native 依赖尚未形成可重复构建与实机证据 | 每个 RFEM exact build variant 独立解析、冻结、构建并实机 smoke；失败的 build 标为不支持，不切换其他运行方案 |
| P0 | “本次参考官方最新源码”与官方 `dlubal-mcp==1.0.14` 的 `fastmcp<3` 约束冲突 | 本次以其 RFEM 实现和完整工具能力为开发起点，同时把 framework-facing 边界重构到 FastMCP 4/MCP 2；后续由本仓库自行维护这套代码 |
| P1 | 官方允许 API key value 或明文 `config.ini`，但产品尚无确定的用户输入、存储与进程传递闭环 | 只接受插件页手动输入；Tauri 使用 Windows Credential Manager，匿名 pipe 传 Provider；managed mode 禁止 INI/`.env` fallback |
| P1 | catalog、artifact、Host、Agent、配置和能力预览缺少完整版本协商 | 增加 schema/contract version、未知主版本 fail closed、构建生成 fingerprint 和单一 typed source |
| P1/P3 | 安装校验只覆盖首次解包，更新、回滚、密钥轮换和磁盘回收不够完整 | 增加启动前防篡改、签名信任链、`updateReady` 激活、last-known-good、配置兼容和 GC 规则 |
| P2 | skill 是高信任 instruction resource，只有路径校验仍不够 | 增加内容预览、来源、文本限制、digest 变更后重新启用和提示注入边界 |

P0 是 **NO-GO Gate**：精确 RFEM compatibility、同一私有 runtime 的 dependency resolution/打包、真实 Agent → MCP Provider discovery/call 和 Provider → RFEM gRPC smoke 任一未通过，就不发布对应 artifact variant。所需使用与重分发授权已由产品负责人确认，不再作为本 Spec 的阻断项。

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
| 遗留 RFEM Provider | `apps/backend/mcp-providers/dlubal-rfem` 仍锁定旧 MCP dependency line；该信息只用于删除旧 project/lock 引用，不用于设计新 Provider | [Provider pyproject](../../../apps/backend/mcp-providers/dlubal-rfem/pyproject.toml)、[Provider lock](../../../apps/backend/mcp-providers/dlubal-rfem/uv.lock) |

### 2.2 已有能力与缺口

| 能力                  | 当前事实                                                                                                                                 | 对本设计的影响                                                                                          |
| --------------------- | ---------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------- |
| 页面与侧边栏          | Root Layout 共享标题栏、侧边栏和唯一 assistant-ui runtime；目前对话 URL 为 `/`                                                           | 插件页面放在同一 Root Layout 下                                                                         |
| 静态导出              | Next `output: "export"`，Tauri production 加载 `out/`                                                                                    | 不能用需要 Next server 的安装 API、Server Action                                                        |
| 新对话与历史          | 使用 assistant-ui primitives 切换线程，没有 Next 页面导航                                                                                | 从插件页点击新对话或历史时，还须回到 `/`                                                                |
| Agent lifecycle       | Tauri 固定启动开发态 `uv run langgraph dev`，查询 readiness、显式 retry、退出清理                                                        | 已有技术基础，但不等于插件 lifecycle                                                                    |
| api-server lifecycle  | Tauri 也已固定启动开发态 api-server；API 当前只拥有 Project/Workspace business vertical                                                  | 可复用生命周期设计经验；首版插件不新增 API route 或数据库表                                             |
| 插件安装与启停        | 未实现                                                                                                                                   | 新增 Host 管理职责和受管安装目录                                                                        |
| RFEM 版本检测         | 当前没有可作为新插件依据的受信任 exact-build resolver                                                                                     | 依据 Dlubal 官方兼容资料新建 Tauri 安装前检测；Provider 启动后再复核实际环境                              |
| RFEM MCP endpoint     | 当前没有符合本 Spec 的受管、认证、可版本协商 endpoint                                                                                      | 本次以所选官方 MCP server source 为完整开发起点，建立 RFEM-only Streamable HTTP endpoint，再增加受管端口和连接认证 |
| Dlubal 官方 MCP       | 官方现已发布 `dlubal-mcp==1.0.14`，提供本地 HTTP MCP、bearer auth、operation control、durable execution 与 RFEM typed tools                | 本次以已校验 sdist 一次性初始化新包；首版完整取得 RFEM 能力并完成 Host、MCP 与 RFEM-only 边界改造，随后由本仓库独立维护 |
| MCP discovery         | Agent 从 `.mcp.json` 读取 loopback HTTP/SSE entries，由自定义 `RuntimeMCPToolsMiddleware` 调用旧 `MultiServerMCPClient`                  | 整条旧 discovery 路径待删除，不作为 managed 模式兼容层                                                  |
| 工具审批              | 后端已有 `always_allow`、`ask`、`block`，按 connector/tool 存入 LangGraph Store                                                          | 复用审批 owner；前端审批闭环仍缺失                                                                      |
| 工具选择              | 当前 `block` 在调用时拦截，不等于从模型可见工具中移除                                                                                    | 需要明确“启用”和“审批”两种语义                                                                          |
| Agent runtime control | `langgraph.json` 已挂载 Starlette custom app，并有受 runtime/UI principal 保护的 Project routes；MCP 连接与工具管理尚未实现              | 在现有 `control_api` 中增加独立 MCP route，不创建第二个服务，也不让 api-server 或前端获得 runtime token |
| Graph factory         | 当前 `agent.py` 已导出按访问上下文进入的异步 graph factory，实际 run 才构建 graph，introspection 不打开 Project execution resource       | 作为 MCP tools 与插件 skills 的唯一动态装配入口；不再在 model-call middleware 临时塞入工具              |
| 遗留 Provider 源码    | 旧目录整体待淘汰；不再评价或继承其中的 session、worker、settings、tool 与 test 实现                                                       | 本次在空 staging 中参考所选官方 sdist 的 RFEM/shared-core source 与 tests，干净建立新包自有代码树 |
| 产品打包              | Tauri `bundle.active=false`，Agent 启动仍依赖源码 cwd 与 uv                                                                              | 插件发布包和完整 Desktop 生产安装器都是缺口                                                             |

关键 source：[Root Layout](../../../apps/desktop/src/app/layout.tsx)、[Sidebar](../../../apps/desktop/src/components/app-sidebar.tsx)、[Next config](../../../apps/desktop/next.config.mjs)、[Tauri config](../../../apps/desktop/src-tauri/tauri.conf.json)、[Tauri launcher](../../../apps/desktop/src-tauri/src/agent_server/launcher.rs)、[Agent graph factory](../../../apps/backend/agent-server/app/agent/agent.py)、[Agent composition](../../../apps/backend/agent-server/app/agent/composition.py)、[旧 MCP config](../../../apps/backend/agent-server/app/agent/params/middleware/runtime/mcp_config.py)、[旧 MCP middleware](../../../apps/backend/agent-server/app/agent/params/middleware/runtime/mcp.py)、[审批 middleware](../../../apps/backend/agent-server/app/agent/params/middleware/approval/middleware.py)。

本次在现有 `.venv` 做了只读 import probe：`langchain==1.4.0` 已包含 `langchain.mcp`，但环境锁定的 `fastmcp==3.4.4` 没有 `fastmcp.client.group`，导入 `MCPAdapter` 会失败。LangChain 1.4.0 的 `mcp` extra 声明 `fastmcp>=4.0.1,<5.0.0`。因此“换 import”不是完整迁移；P0 必须同时替换 Agent 与首包 Provider 的 MCP integration：Agent 删除 `langchain-mcp-adapters` 和 FastMCP 3 约束，Provider 删除 FastMCP 3/MCP SDK 1.x 约束与兼容写法，两边分别生成独立的新 lock。目标中不存在 FastMCP 4 client 对 FastMCP 3 server 的过渡组合。

### 2.3 遗留包处置与首版完整 RFEM 工具合同

`apps/backend/mcp-providers/dlubal-rfem` 被定义为整体删除的遗留实现。后续实施不得从该目录复制 Python module、函数、测试、fixture、配置、worker 协议或错误语义；只能用路径/引用清单确认哪些旧文件和跨仓库引用必须删除。新包必须在空 staging 中，以本次重构启动时确认的 Dlubal 官方最新稳定源码完整建立。

本轮通过 PyPI release metadata 下载并校验了官方 `dlubal_mcp-1.0.14.tar.gz`：上传时间为 `2026-09-07T00:59:25.591905Z`，SHA-256 为 `947fac2c183061a79bdb59ddab053a30aebd8ea7d23702202bf516c42c20b0b7`。这是当前设计时点的参考版本。P0 正式开始开发前只再核对一次是否已有更新的官方稳定源码；选定后把版本、文件名、digest 和选取范围写入一次性的 `ORIGIN.md`，随后直接维护新包自己的代码树。后续插件发布不需要重新拉取、比较或同步官方 `dlubal-mcp`。[`dlubal-mcp` 1.0.14](https://pypi.org/project/dlubal-mcp/1.0.14/)

该官方源码包的 RFEM 注册路径实际包含以下 8 个 MCP 工具；README 只列出其中部分名称，源码中的 `rfem/tools.py`、`rfem/model_operations.py`、`core/product_execution.py` 和 `core/server.py` 才是本次初始化清单依据：

| Native tool name | 必须保留的官方 RFEM 行为 | 首版状态 |
| ---------------- | ------------------------- | -------- |
| `health_check` | 返回 server/plugin 版本、RFEM 安装与运行状态、活动工具和认证状态 | 注册、展示、默认启用 |
| `get_rfem_application_info` | 连接实时 RFEM API 并读取应用版本 | 注册、展示、默认启用 |
| `inspect_rfem_api` | 从所装精确 SDK 查询字段、类型、枚举、关系和方法签名；RFEM 未运行时仍可使用 | 注册、展示、默认启用 |
| `write_rfem_model` | 以受限 typed object allowlist 创建新模型；保留输入上限、轴向验证、execution ID 与部分写入语义 | 注册、展示、默认启用；按 Agent 写入策略审批 |
| `calculate_rfem_model` | 对明确 `model_guid` 的模型执行计算；保留 execution ID、运行中/未知状态和警告语义 | 注册、展示、默认启用；按 Agent 写入策略审批 |
| `run_rfem_script` | 在受限执行环境中运行官方定义的 RFEM Python 脚本能力；保留对象、AST、single-flight、超时和外部结果未知语义 | 注册、展示、默认启用；按 Agent 脚本策略审批 |
| `get_rfem_execution` | 按 `execution_id` 读取持久执行状态与有界输出，不重放脚本 | 注册、展示、默认启用 |
| `read_rfem_results` | 保留五类 allowlisted 结果、筛选/行数上限、单位、模型 fingerprint、result hash 和 fail-closed 状态 | 注册、展示、默认启用 |

“完整复刻”在本 Spec 中是硬性 compatibility contract：首版保留这 8 个工具的原生名称、说明文字、参数 schema、返回 schema、annotations、默认值、限制、错误状态、execution journal、context/model binding、认证、rate limit、operation control、日志脱敏与 RFEM 行为。适配到 FastMCP 4/MCP 2 只替换 framework-facing composition，不得借此删字段、缩短说明、合并工具或改变领域语义。首版不做“三工具最小集”，也不把 `run_rfem_script`、`write_rfem_model` 或 `calculate_rfem_model` 放到后续版本。

官方 `1.0.14` 的通用配置会在 `allow_scripts=false` 时从 server 移除脚本工具；这与本产品的完整首版要求冲突。Host-managed variant 将 `run_rfem_script` 设为固定注册能力，不向 catalog、环境变量或普通配置暴露“从 server 移除脚本工具”的模式。用户仍可在 Agent 工具选择中主动禁用它，Agent policy 仍可审批或阻止一次调用；这两者不改变签名包和 runtime `tools/list` 的完整 8-tool contract。

本次初始化采用 **所选官方源码中 RFEM 必需的 shared core + 完整 `rfem/` 能力**。明确排除 RSTAB/RSECTION module、config、session、tools、依赖 extra、自动探测分支和测试 fixture，以及由现代 Streamable HTTP 替换的旧 FastMCP/SSE compatibility plumbing；这些排除不能减少初始 8 个 RFEM 工具或其领域行为。P0 选定参考版本时一次性核对其中的 RFEM tool/resource/prompt；初始化完成后，是否增加新的 tool/resource/prompt 由本产品需求与架构决定，不随官方包自动变化。[`dlubal-mcp`](https://pypi.org/project/dlubal-mcp/)、[Dlubal MCP Server](https://apidocs.dlubal.com/installation_mcp.html)

当前 `1.0.14` 参考版本的代码内容必须完整用于这次初始化，而不只是抄出工具名：

| 官方范围 | 首包采用要求 |
| -------- | ------------ |
| `core/auth.py`、`config.py`、`logging_config.py`、`operation_control.py`、`product_execution.py`、`rate_limit.py`、`sandbox.py`、`server.py` | 完整保留 RFEM 运行所依赖的认证、配置、日志、操作准入、执行生命周期、限流、脚本约束、健康检查和控制语义；仅按新的 Host contract 与 FastMCP 4 public API 改写边界 |
| `core/introspection/{index,render,resolve}.py` | 完整保留 exact-build API 索引、解析、渲染、长度限制、失败语义和 `inspect_rfem_api` 输出 contract |
| `rfem/config.py`、`execution.py`、`model_binding.py`、`model_operations.py`、`results.py`、`session.py`、`state_fingerprint.py`、`tools.py` | 本次逐项参考官方文件建立 RFEM domain 实现，完整保留配置、执行 journal、模型绑定、写入/计算、结果读取、session、fingerprint/hash 与全部工具注册逻辑；首版验收后成为新包自有实现 |
| 官方 RFEM/shared-core 测试 | 本次初始化完整参考官方 `tests/` 中的 `bound_connection`、HTTP auth、introspection、model operations、operation control、RFEM execution/results、runtime version 和 tool permissions 覆盖；重构为新包自己的测试后再增加 FastMCP 4、签名 preview 与真实 artifact/RFEM 集成测试；遗留本地测试全部删除且不作为依据 |

P0 初始化时把选定官方版本的 RFEM tool/resource/prompt 清单、上述源码文件、公开 schema/description/annotation 和相应测试记录为一次性 `ORIGIN.md` 与初始 contract snapshot，确认完整取得 RFEM 能力且排除了 RSTAB/RSECTION。FastMCP 4、RFEM-only 组合和 Host-managed lifecycle 所需改动直接进入新的自有代码树，并由初始 contract snapshot、重构后的测试和真实 RFEM 后置条件证明没有遗漏。`ORIGIN.md` 只说明代码树从哪里开始，不让官方包成为长期 source of truth；初始化之后新增、改写或删除内部代码均按本仓库自己的设计、版本和测试治理。

### 2.4 现代依赖基线与“最新可用”规则

截至 **2026-09-11**，官方 registry 中与本次 MCP 链路直接相关的稳定版本如下。它们是本稿的可复核版本快照；实施开始时必须重新查询官方 registry，使用当时最高的非 pre-release、非 yanked 且通过本节 Gate 的版本，并更新 package/lock 与本表。Spec 中的快照不能成为长期冻结旧版本的理由。

| 依赖                                                               | 官方最新稳定版 | 本次目标与约束                                                                                                        |
| ------------------------------------------------------------------ | -------------- | --------------------------------------------------------------------------------------------------------------------- |
| [`langchain`](https://pypi.org/project/langchain/)                 | 1.4.0          | Agent 声明 `langchain[mcp]==1.4.0`；删除独立 adapter                                                                  |
| [`fastmcp`](https://pypi.org/project/fastmcp/)                     | 4.0.3          | Agent 与每个 Provider 在各自 project 中精确锁定 4.0.3；不得保留 3.x runtime 或 shim                                   |
| [`mcp`](https://pypi.org/project/mcp/)                             | 2.2.0          | 当前稳定主线；Provider 因直接 import `mcp.types` 而显式声明，Agent 由 `langchain[mcp]`/FastMCP 求解并在 lock 中确认   |
| [`dlubal-mcp`](https://pypi.org/project/dlubal-mcp/)               | 1.0.14         | 仅作为本次重构的一次性源码参考版本，不进入新 Provider 的运行依赖或后续更新规则；初始化时重写其 `fastmcp<3` framework boundary |
| [`dlubal.api`](https://pypi.org/project/dlubal.api/)               | 2.15.10        | 仅记录 registry 快照，不是通用安装目标；每个自包含 variant 打入与目标 RFEM exact build 匹配的精确版本              |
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
2. 直接运行时依赖使用精确版本，传递依赖由 `uv.lock` 完整冻结；发布 artifact 只来自 frozen lock，不在用户机器上临时解析或升级依赖。
3. MCP framework line 对所有受管 plugin artifact 统一为 FastMCP 4 + MCP SDK 2。不同 RFEM build 只允许按 Dlubal 官方对应关系改变 `dlubal.api` 与 `providerBuildId`，不把 FastMCP/MCP 降回旧主线，也不用一个 artifact 覆盖多个未经逐一验证的 RFEM build。
4. 官方 `dlubal-mcp` 最新稳定源码只用于本次重构初始化。当前 `1.0.14` 因其原运行环境约束 FastMCP `<3`、Pydantic `<2.12`；新的 RFEM-only Provider 使用自包含 runtime，在初始化时直接重构 framework-facing boundary。完成 P0 后，`dlubal-mcp` 不进入 `pyproject.toml`/`uv.lock`，也不作为后续发布、功能或测试的强制同步对象。
5. 若最高稳定候选不能通过 resolver 或 Gate，该版本当前就“不属于可用版本”。实现暂停在 NO-GO，记录上游约束与复现证据；不得静默保留仓库 FastMCP 3、MCP SDK 1.x、旧 adapter 或双栈 fallback。
6. 每次发布与依赖刷新都重新生成 tool schema/metadata preview 并比较 digest，防止依赖升级悄悄改变 Agent 可见 contract。

FastMCP 4 已迁移到 MCP Python SDK 2，并删除 3.x deprecated module shims、server methods 与兼容参数；MCP SDK 2 是支持 `2026-07-28` 及更早协议修订的当前稳定线。因此这次重构须按 FastMCP 4 的公开 API 重建 MCP-facing composition 和测试，不能继续修补 FastMCP 3 import。初始 RFEM domain 完整参考所选官方源码中的 session、introspection、sandbox、`core/product_execution.py`、`rfem/execution.py`、SQLite journal、single-flight 和 in-process `threading.Thread` worker 行为；不带入遗留本地包的 `worker.py`、`script_runner.py` 或自定义 worker pipe。初始化后这些模块成为新包自己的代码，可以按后续需求独立重构，只需维护自身公开 contract、迁移与验证。[FastMCP 4 release](https://github.com/PrefectHQ/fastmcp/releases/tag/v4.0.0)、[MCP Python SDK](https://pypi.org/project/mcp/)

## 3. 官方组合与唯一运行方案

### 3.1 唯一方案：自包含 RFEM Provider

保留 **Next.js + assistant-ui + Tauri + LangGraph/Deep Agents + FastMCP**，增加一个由 Tauri 拥有的插件管理模块。Agent 从停止维护的独立 `langchain-mcp-adapters` 迁到 LangChain 1.4 内置且仍为 beta 的 `langchain.mcp`；首包在这次重构中完整参考 Dlubal 官方最新 `dlubal-mcp` 的 RFEM/shared-core 实现，用它快速建立 RFEM-only FastMCP 4 + MCP SDK 2 Provider。初始重构验收后不再保持源码镜像关系。Plugin 是交付单位，MCP 是工具通信协议；二者各自解决不同问题。[LangChain MCP](https://docs.langchain.com/oss/python/langchain/mcp)、[官方迁移指南](https://docs.langchain.com/oss/python/migrate/langchain-mcp-adapters)

此前讨论中的方案 C 在本稿中已经成为唯一方案，不再保留多方案选择或 runtime fallback。`dlubal-rfem` 只有一种受支持部署形态：签名的自包含 one-folder，内含私有 Python runtime、FastMCP 4/MCP SDK 2、完整 RFEM-only Provider、匹配目标 RFEM exact build 的 `dlubal.api` 和全部冻结依赖。某个 RFEM build 若不能通过该形态的 resolver、打包或真实 gRPC Gate，就将该 build 标为暂不支持并修复该 variant；不得切换到 RFEM Python、双 Python environment、系统 Python、在线 `pip install` 或旧 FastMCP server。

Dlubal 官方 unified `dlubal-mcp` 只在本次初始化阶段作为完整开发参考，用于取得成熟的 RFEM 能力、认证、检测、tool schema、错误、结果边界和执行模型，避免从零研发。新的 `dlubal-rfem` 代码树不从仓库遗留 Provider 开始，并在初始化时排除 RSTAB/RSECTION component 与 unified 多产品启动分支。P0 通过后，代码所有权、版本节奏、功能路线和内部结构全部归本仓库；官方后续版本可以按需研究，但不构成同步义务或发布 Gate。

Tauri 官方支持随应用发布 external binaries，并提到可用 PyInstaller 打包 Python 服务；`externalBin` 是构建时打包机制，**不会自动提供运行时插件下载、升级或卸载**。这里的动态包安装仍由插件 Host 负责；启动已下载的程序应在 Rust 内校验固定入口，不向 WebView 开放通用 shell。[Tauri sidecar](https://v2.tauri.app/develop/sidecar/)

唯一运行链路如下。它由现有 Tauri Rust Host 管理，不增加第二个 Rust 服务，也不需要 FastAPI：

```text
Agent → HTTP MCP → 自包含 RFEM Provider（FastMCP 4 + 精确 dlubal.api）→ RFEM gRPC
```

Tauri 先识别本机 RFEM exact build，再下载已预构建且签名的对应 variant。该目录自带私有 Python runtime、FastMCP 4/MCP 2、完整 RFEM-only Provider 与精确匹配的 `dlubal.api`；Tauri 只启动其固定入口，Agent 只连接一个 loopback MCP endpoint，Provider 再直接连接 RFEM 的 gRPC 端口。用户机器不运行 `pip install`，不要求系统/RFEM Python，也不修改 `Program Files`。首版 `run_rfem_script` 按本次选定官方源码中的实现，由 Provider 进程内的 durable worker thread 执行，并使用 SQLite journal、OS worker lock、120 秒 HTTP wait 与 `running/unknown` 状态；它不是第二个进程，也没有第二个端口或私有 pipe protocol。

Dlubal 官方 Python Client 文档明确支持在普通 Python virtual environment 中安装 `dlubal.api`，并要求 client version 与 RFEM version 对应；这为唯一方案提供了官方可行性基础。每个 exact build 仍须验证 dependency resolution、Python architecture、gRPC/protobuf、打包后的动态依赖和真实 RFEM 调用。[Dlubal Python Client](https://apidocs.dlubal.com/installation_python.html)、[Dlubal MCP Server](https://apidocs.dlubal.com/installation_mcp.html)、[Tauri sidecar](https://v2.tauri.app/develop/sidecar/)、[PyInstaller 工作方式](https://pyinstaller.org/en/stable/operating-mode.html)

### 3.2 可以借鉴 Codex 的部分

Codex 官方把 plugin 作为可安装的能力包；一个包可组合 skills、MCP servers、browser extensions 和 hooks。MCP server 负责提供工具、认证与结构化结果。安装包、连接外部服务、启用包、选择 MCP 工具和设置 approval mode 是不同步骤；卸载插件包也不必然等于删除独立建立的 MCP connection。官方构建指南使用 `.codex-plugin/plugin.json` 描述包，并支持从本地 marketplace 测试。这支持借鉴“目录发现 → 查看能力 → 安装 → 连接/配置 → 在新任务中使用”的产品组织方式。[Codex Plugins](https://learn.chatgpt.com/docs/plugins)、[Codex MCP](https://learn.chatgpt.com/docs/extend/mcp)、[Build plugins](https://learn.chatgpt.com/docs/build-plugins)

官方公开文档描述的是产品合同与包结构，没有公开 Codex Desktop 内部如何监督每一种本地 MCP 进程。因此本文只把已经公开的行为作为参考，不推断其内部使用了哪个进程管理器。OpenDesign 首版借鉴包身份、版本、展示信息、安装状态、MCP connection 和工具策略的分离；不会读取 Codex 插件缓存，也不宣称兼容 Codex 包格式。

本机已安装的 Superpowers 也说明“插件”不等同于“MCP 进程”：它的 `.codex-plugin/plugin.json` 分开声明 package identity/version、作者与 license、展示信息、能力标签、网站/隐私/条款链接和 `skills` 目录，当前 `hooks` 为空，也没有 MCP server。OpenDesign 应借鉴“交付身份、展示信息、法律/支持信息、component 引用分层”，但使用自己的 typed release contract；一个工程软件插件至少交付一个 Provider，未来有真实需求时再扩展其他 component，不一次性复制 Codex schema。

首包仅打包 MCP Provider 和必要资源。Spec 同时定义未来可选的只读 skills component，但首包 P1 不要求交付 skill；hooks、任意前端代码、跨插件依赖、第三方市场、远程 OAuth connector 仍留到后续有真实需求时扩展。

### 3.3 Rust 直接管理与 Agent 动态接入

由现有 Tauri Core 增加 Rust `PluginManager`。Frontend 的安装、配置、启动、停止和卸载意图只经过 typed Tauri IPC；Rust 直接处理本机文件、Windows 软件检测、secret、端口和 child process，不再转发给 api-server。

Provider ready 后，Tauri 仍须告诉 Agent Server“哪个 connector 可以在什么 loopback URL、以哪个 generation 使用”。在当前已经挂载的 LangGraph custom app 中增加一组 **Agent plugin runtime control routes**，无需新增 FastAPI 服务或端口。这只是控制面登记，不代理 MCP 请求：登记完成后，Agent Server 自己用 `MCPAdapter.list_tools()` 发现工具，并由返回的 LangChain tools 直接执行 MCP 调用。FastMCP 4/MCP SDK 2 负责标准协议协商，应用代码不手写 handshake 分支，也不提供旧 server 兼容模式。[LangGraph custom routes](https://docs.langchain.com/langsmith/custom-routes)、[LangChain MCP connections](https://docs.langchain.com/oss/python/langchain/mcp/connections)

工具列表、启用选择、approval policy 和已激活 skill 集合由 Agent Server 拥有，因此插件页面使用现有 Agent UI connection 直接访问安全的 Agent UI routes。它们不经 Tauri 转发。最终形成四条窄路径：

```text
本机管理：Frontend ── Tauri IPC ──> Rust PluginManager ── process ──> Provider
能力登记：Rust PluginManager ── runtime credential ──> Agent Server
能力设置：Frontend ── Agent UI credential ──> Agent Server
工具调用：Agent Server ── standard MCP ──> Provider ── Dlubal API ──> RFEM
```

`api-server` 不在以上任何路径中。它仍独立处理 Project/Workspace 业务。现有 `.mcp.json`/mtime reload 路径删除，不作为生产或回退入口，因为它没有本设计要求的动态 credential、generation、lease 和应用确认语义。api-server 也不监督 Provider，避免把本机路径、进程和 secret 带入 Business API。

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
| MCP Provider       | 包内适配工程软件的运行服务            | 新建的 RFEM-only `dlubal_rfem_mcp`           |
| Tool identity      | connector instance + native tool name | 某 RFEM 实例的 `health_check`                |

首版一个 plugin ID 只有一个安装实例和一个活动版本。更新保留 connector instance ID 与显式用户偏好；彻底删除配置再重新安装会生成新身份，不自动继承旧的高风险授权。

### 4.2 Owner 表

| Owner               | 权威内容                                                                                                 | 对外边界                                                          |
| ------------------- | -------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------- |
| Desktop Frontend    | 页面、搜索筛选、用户操作、状态展示、审批提交                                                             | 本机操作走 typed Tauri IPC；工具设置与对话走现有 Agent connection |
| Tauri PluginManager | catalog 信任、软件版本检测、安装文件、操作进度、版本、端口、child process、Host credential、运行连接发布 | 窄 commands/events；认证的 Agent runtime control route            |
| api-server          | 首版无插件职责；未来可选的组织 catalog、entitlement 与审计业务记录                                       | 独立 Business API；永不进入 Provider lifecycle 或 MCP data path   |
| Agent Server        | 活动工具 registry、连接可用性视图、工具选择、审批 policy、run/checkpoint/interrupt                       | LangGraph API、Agent UI/runtime routes、标准 MCP                  |
| Provider            | 完整官方 RFEM tool contract、软件配置校验、RFEM session、精确 SDK 绑定、官方 durable execution thread/journal、实际 API error | 标准 MCP tools；transport auth                                    |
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

参考用户图片的双栏组织：顶部图标、名称、publisher、说明、版本与主操作；左侧概览、运行条件、来源、license、文档/支持/隐私/条款链接；右侧工具列表和策略。版本区分开 plugin version、检测到的 RFEM exact build、匹配的 artifact variant 与该 variant 内置的精确 `dlubal.api`，并展示匹配依据；用户只在存在多个 RFEM 安装时选择目标实例，不能手工选择或覆盖 SDK 版本。外部链接只接受 catalog 中签名的固定 HTTPS allowlist，并通过受限 Tauri opener 打开，不接受任意 scheme、重定向目标或 WebView 注入 URL。保留本项目 shadcn/Base UI 的 Dialog、Tabs、Collapsible、Checkbox、Button、Badge、ScrollArea 组合，遵循现有 Design System，不照搬参考图的品牌和低对比度文字。

右侧固定展示官方 RFEM-only 8 工具：工具名、完整 Provider description、风险说明、启用开关、审批方式。展开后可查看完整 input/output schema；这些数据来自 MCP 返回值。安装后 8 工具全部默认启用，用户仍可显式关闭个别工具。MCP annotations 是 Provider 声明，不是安全证明；缺失或未知 annotations 归为“风险待确认”。

只读、typed write、calculate 与 script 分组只作为阅读和审批辅助，不改变工具是否注册。`run_rfem_script` 必须显示会执行脚本、可能更改模型；`write_rfem_model` 和 `calculate_rfem_model` 也必须显示真实副作用。首版“工具预览”指查看完整能力，不包含让用户在插件页直接执行任意工具的 Playground。

### 5.4 Dlubal API Key 配置

**2026-09-12 用户确认：** 允许冻结的 `dlubal.api==2.14.13` 沿官方直接 `api_key_value` 路径内部创建配置、读取 INI 并反查 key 名称；不修改 SDK、不跳过其官方行为。手动输入仍是产品密钥入口，缺少手动值时不能回退到 INI 默认密钥，不同时传 `api_key_name`，不把输入值写回 INI。`tests/test_sdk_credential_boundary.py` 使用测试专属 INI 验证原始 SDK 读取/保留输入值/不写文件，三项通过；未使用用户密钥或连接真实 RFEM。

详情页在概览与工具之间提供独立的“Dlubal API Key”配置卡。首版只有**手动输入**：password input、输入期间的显示/隐藏、保存、替换、删除，以及打开 Dlubal 官方 Extranet/API 文档的固定链接。页面不提供“从 Dlubal 配置导入”，Host 也不探测、读取、解析、复制、同步或修改 `%LOCALAPPDATA%\Dlubal\api\config.ini` 及旧 RFEM 安装目录中的 `config.ini`。

Dlubal 官方支持把 API key value 直接传给 `rfem.Application(...)`，也支持按名称从 `config.ini` 读取；同时提供 name + value 时客户端会把值保存到该 INI。Host-managed mode 固定使用官方支持的直接 value 路径，并禁止 INI fallback，从而避免产生第二份明文 secret 或修改其他 Dlubal 客户端共享的配置。官方还说明密钥创建后不会再次显示，且 API 请求可能计入订阅用量，因此页面提供获取/管理密钥链接，但不在保存、打开页面或后台轮询时自动发起 RFEM 请求。[Dlubal Authentication](https://apidocs.dlubal.com/access_control.html)、[Dlubal MCP Server](https://apidocs.dlubal.com/installation_mcp.html)

保存时 Frontend 只在受控 password input 和一次 typed Tauri invocation 中短暂持有明文；成功或失败后都清空组件内值。不得进入 URL、router state、local/session storage、clipboard 默认行为、React query cache、analytics、日志或错误详情。回读 DTO 只包含 `missing / storedUnverified / verified / rejected / restartRequired`、secret revision 和可选 `lastVerifiedAt`，不返回 secret、长度、前后缀或可用于猜测的片段。

“保存密钥”和“验证连接”是两个显式操作。保存只证明 Windows secret store 写入成功，状态为 `storedUnverified`；只有插件运行且 RFEM gRPC 就绪时，用户主动验证才经 Agent 的固定诊断调用 `get_rfem_application_info`。它不得接受任意工具名或参数，也不生成模型可复用 grant。Provider 将结果收敛为认证成功、认证失败或订阅受限、RFEM 未运行、端口/版本错误等安全 category；没有足够证据时不得把统一的 gRPC `UNAUTHENTICATED` 武断显示为“密钥错误”。

### 5.5 状态与按钮

| 用户看到的状态       | 可用操作             | 说明                           |
| -------------------- | -------------------- | ------------------------------ |
| 未安装               | 安装、查看发布预览   | 不显示为可在对话中使用         |
| 下载 / 校验 / 安装中 | 查看进度、取消       | 离开页面不取消安装             |
| 已安装、待配置       | 手动添加密钥、卸载   | 没有 Credential Manager 记录时禁止启动 |
| 已安装、未启动       | 替换/删除密钥、启动、卸载 | 已保存密钥；允许处于未验证状态 |
| 启动中               | 查看进度             | 禁止重复启动                   |
| 运行中、等待 Agent   | 停止、重试连接       | 进程已启动，不代表工具已接入   |
| 已接入、RFEM 未就绪  | 诊断、配置、停止     | MCP 就绪与工程软件连接分开展示 |
| 已接入、可使用       | 调整工具、停止       | 以 Agent 确认的 revision 为准  |
| 密钥已更改、待重启   | 停止并重新启动       | 当前 generation 继续使用启动时取得的旧 revision |
| 有更新、待激活       | 查看差异、激活更新   | 旧 generation 仍运行，不热切换 |
| 正在停止             | 查看正在进行的调用   | 先停止接纳新调用               |
| 安装损坏或能力漂移   | 查看诊断、修复/重装  | fail closed，不向 Agent 注册    |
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
│       │       ├── catalog.rs             # 包元数据与 contract compatibility
│       │       ├── trust.rs               # 签名、key/revocation 与启动前完整性
│       │       ├── software_detection.rs  # Windows 软件及版本探测
│       │       ├── installer.rs           # 安装事务
│       │       ├── updater.rs             # staged update、activation、rollback 与 GC
│       │       ├── secrets.rs             # Windows Credential Manager；固定 target 与 revision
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
    └── plugins/                           # 全新建立的独立插件项目集合
        ├── AGENTS.md
        ├── docs/
        └── dlubal-rfem/
            ├── pyproject.toml
            ├── uv.lock
            ├── README.md
            ├── ORIGIN.md                 # 一次性记录本次初始化参考版本、范围和主要重构
            ├── .env.example              # 仅源码开发示例
            ├── dlubal_rfem_mcp/
            │   ├── __init__.py
            │   ├── __main__.py            # 固定受管入口
            │   ├── managed_bootstrap.py   # 唯一 Host-managed/FastMCP 4 组合边界
            │   ├── core/                  # 本次参考所选官方 shared core 建立，随后自有维护
            │   │   ├── auth.py
            │   │   ├── config.py
            │   │   ├── logging_config.py
            │   │   ├── operation_control.py
            │   │   ├── product_execution.py
            │   │   ├── rate_limit.py
            │   │   ├── sandbox.py
            │   │   ├── server.py
            │   │   └── introspection/
            │   └── rfem/                  # 本次参考所选官方 rfem/ 建立，随后自有维护
            │   │   ├── config.py
            │   │   ├── execution.py
            │   │   ├── model_binding.py
            │   │   ├── model_operations.py
            │   │   ├── results.py
            │   │   ├── session.py
            │       ├── state_fingerprint.py
            │       └── tools.py
            ├── docs/                      # 首版参考官方语义重写的 RFEM Provider 文档
            ├── skills/                    # 可选；首包 P1 可为空
            ├── scripts/build-plugin.ps1  # 拟新增发布构建
            ├── packaging/                # wheelhouse/runtime、SBOM、签名输入
            └── tests/
```

上述文件划分表达职责；`apps/backend` 仍只是组织目录，`api-server`、`agent-server` 和每个 `plugins/<id>` 都是独立 deployable unit，不共享 lock、可写 environment 或 runtime state。每个发布 variant 使用自己的 frozen、自包含 runtime，并在其中固定唯一 `dlubal.api`；它不能演变为 Agent/Provider 共用仓库环境，也不读取 RFEM 自带 site-packages 作为隐式 fallback。实施时按实际大小合并，不为每个状态或请求额外创建私有 wrapper。Rust 进程树等纯 Host 能力确需复用时再提取，不能让 RFEM 业务进入 Agent lifecycle 模块。

### 6.2 名称与品牌边界

源码父目录改为 `plugins`；包 ID 使用 `dlubal-rfem`。Python distribution `dlubal-rfem-mcp` 与 module `dlubal_rfem_mcp` 使用厂商、产品和协议职责命名；名称连续不代表复制遗留源码。首版完整保留本次所选官方源码中采用的文件名、类名、函数名、RFEM MCP 原生工具名及其 schema；只有 FastMCP 4、RFEM-only 组合与 Host lifecycle 所需的新概念使用职责名称。新包不改名为官方的 `dlubal-mcp`，也不声明 `[all]`、RSTAB 或 RSECTION extra；未来其他软件各自使用独立 package ID。`Provider` 继续作为架构角色使用。

`OpenDesign` 只用于用户可见产品、窗口、最终安装包与现有 application identity。不得新建带 `OpenDesign` 或 `opendesign` 的源码目录、Python/Rust/TypeScript module、distribution、class、function、field、event、environment variable、Store namespace、storage key、route、MCP server/tool 名或内部 sentinel。框架提供的接口直接使用 Tauri、LangChain、FastMCP、MCP 与 Dlubal 官方名称；框架留给应用命名的位置采用 `plugin`、`provider`、`connector`、`agent`、`rfem` 等职责或领域名称，例如 `plugin_runtime`、`providerBuildId`、`connectorId`。不得为了标识产品来源再包一层带品牌名称的 adapter、DTO 或 protocol。

现有 Tauri `productName`、`mainBinaryName` 和 application identifier `ai.opendesign.desktop` 作为产品分发身份保持不变；它们不能流入 Provider package、MCP contract 或 Agent runtime key，也不能作为跨进程兼容判断字段。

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
│       ├── files.json                    # 每个已安装文件的长度与 digest
│       ├── runtime/                      # 私有 Python、Provider 与该 variant 的精确 dlubal.api
│       ├── assets/
│       ├── skills/                       # 可选，只读 instruction resources
│       ├── tool-preview.json             # 构建生成，非权威运行时 schema
│       ├── configuration.schema.json     # 从 Provider Settings 生成的配置表单 schema
│       ├── sbom.spdx.json                # 构建依赖与来源证据
│       └── notices/                      # license、copyright 与第三方说明
├── data/<connector-instance-id>/          # 非秘密配置与 opaque credential reference
├── logs/<connector-instance-id>/          # 有界、脱敏
└── staging/<operation-id>/               # 下载/解包事务
```

路径以 Tauri path API 为准，不拼接中文用户名或硬编码 `C:\Users`。RFEM API key 不存在上述文件树，而是位于当前 Windows 用户的 Credential Manager；`data/` 只持有由 Host 生成的 opaque reference 和 revision。Agent 不读取安装记录、runtime、secret 或日志；未来只可通过固定 root 下经过 Host 验证的 `skills/` 建立只读 mount。安装目录只允许应用自行管理的目标；卸载不触碰用户 RFEM、工程模型和 Agent thread/checkpoint。

### 7.2 元数据与单一事实源

标准 MCP 并未定义本项目所需的 Windows 安装事务。Host 需要最小交付描述，但它不能演变成第二套 MCP 工具协议。

建议继续由 `pyproject.toml` 的 project name/version/dependencies 拥有 Python 包身份；补充构建后，生成 `release.json` 和 catalog 条目。少量 Desktop 展示/启动信息可放在 project 的 `tool.desktop-plugin` 扩展表，字段在实施前由 Host typed model 定义。**这部分是拟议的应用交付 metadata，不是官方 MCP manifest，也不是已存在的配置。**

交付描述至少包含包 ID、publisher、plugin 版本、单调 release sequence、artifact variant ID、平台、`manifestSchemaVersion`、Host contract min/max、Agent plugin-runtime contract min/max、`startupEnvelopeVersion`、component 列表、相对可执行入口、固定启动模式、标准 MCP transport/path、`configurationSchemaVersion`、tool catalog digest、`providerBuildId`、可选 skill 相对目录/digest、图标/说明、文档/支持/license/privacy/terms 引用，以及结构化的软件 compatibility。未知 manifest/startup-envelope 主版本或 contract 区间无交集时 fail closed，不用“尽量解析”启动。一个 plugin release 可以有多个不可变 artifact variant；variant 至少由平台、RFEM 精确 build 集合、`dlubal.api` 精确版本和 `providerBuildId` 区分。发布 catalog 持有每个 variant 的固定 HTTPS URL、字节数、文件 manifest digest、SBOM digest 和 publisher signature；归档不能用自己内部的 hash 证明自身可信。

工具参数/返回值、risk annotations 和 RFEM 配置字段由 Provider 的 Pydantic/FastMCP source 产生，不再手工写进 catalog。工具预览通过构建时 `MCPAdapter.list_tools()` 生成，规范化后计算 `toolCatalogDigest`，标注 artifact、SDK mapping 和生成来源。未安装时显示“发布预览”；运行后显示 Agent 发现的真实列表；安装但未启动时显示“上次发现”或“发布预览”，不把缓存称为在线状态。

attachment 时 Agent 必须对 runtime `list_tools` 做相同规范化，并与签名 release 的预期名称、完整 schema、完整 descriptions、annotations 和 digest 比较。P1 采用严格匹配：初始 8 工具中任何缺失、增加或修改均返回 `capabilityDrift`，该 connector 不进入 Agent 可调用 snapshot；不能用降级工具集继续运行。这里仍以 runtime MCP schema 为调用权威，签名 fingerprint 是发布证明，不是第二份手写 schema。初始化完成后的新工具和 schema 变化由本项目自行设计、测试、签名并发布；它们无需等待或匹配 Dlubal 官方 MCP 的后续变化。schema/risk 改变可以使既有高风险免审授权失效并重新进入审批，但不能把已声明工具从 catalog 隐藏。

`tools/list` 不包含 Provider Settings schema。启动前的配置表单单独读取归档内 `configuration.schema.json`：构建时由 Settings 生成稳定 field ID、schema version、可编辑字段、类型和 secret 标记，剔除真实 secret、机器路径默认值和 Host 保留字段。归档签名覆盖它；Host 通过受限 DTO 给前端，不开放任意文件读取。启动前只做结构校验，RFEM 配置语义与连接诊断仍由 Provider 完成。

### 7.3 信任与构建要求

首版 catalog 随 Desktop 构建发布，仅列允许的第一方 ID/版本/平台及固定 HTTPS artifact。用户点击安装只传 ID 与版本，不能传 URL、可执行路径、shell script 或任意参数。Tauri binary 内置 publisher trust root；artifact signature 覆盖 canonical metadata、长度、所有文件 digest、variant、release sequence 和 contract version。若以后允许独立更新 catalog，catalog 自身也必须签名，并携带 key ID、签名算法、有效期和撤销信息；密钥轮换必须由当前受信任 root 或新 Desktop 版本建立，不能由下载内容自签授权。

下载只允许 catalog 固定 origin；重定向默认拒绝，若实现必须重新验证最终 HTTPS origin 且绝不转发 credential。安装过程校验签名、digest、长度、平台、release sequence、contract 与兼容版本；拒绝已撤销版本、无明确人工回退意图的降级和同版本不同内容。解包拒绝绝对路径、`..`、符号链接/reparse point 越界、重复覆盖、过大文件和解压体积超限。失败只清理本 operation 的 staging。更新新版本须先完整安装再切 active 指针，不能就地覆盖正在运行的旧文件。版本目录与安装记录不是一次文件系统原子操作：先持久化 operation journal，再发布完整不可变目录，最后原子替换 installation/active 记录；启动恢复按 journal 完成提交或回收孤立目录，拒绝残缺版本启动。

每次启动都重新校验 active 目录的 `files.json`、入口、配置 schema、tool preview 和 skill digest；不能把“安装时通过”当作永久可信。文件被改写、丢失或多出未声明 executable 时标记 `installationTampered`，不启动。发布流水线生成可复核 SBOM、license notices、构建 provenance 和 frozen dependency evidence；P1 只接受第一方签名包，不开放第三方 sideload。

新 Provider 在本次初始化时参考官方源码包的 build-system 和 console entry，再为自包含 artifact 固化 managed entry 与 release pipeline。目标发布 variant 必须包含固定 Provider 入口、私有 Python runtime、由该 variant lock 决定的全部依赖和唯一精确版本的 `dlubal.api`。构建后在没有系统 Python、没有源码目录、没有 RFEM site-packages 注入的干净 Windows 环境验证启动与 import；随后连接目标 RFEM exact build 验证 gRPC。启动时 Provider 再核对自身 `providerBuildId`、`dlubal.api` distribution/module version、Python architecture 与 manifest 是否一致，不匹配即 fail closed。WebView 不能提供 interpreter、module 或 executable path。

首包必须完整保留本次所选官方源码中的 `run_rfem_script` 执行模型。当前 `1.0.14` 在 `core/product_execution.py` 中组装脚本工具，在 `rfem/execution.py` 中以 Provider 进程内 `threading.Thread` 运行 durable worker；SQLite journal 在启动 worker 前提交 admission，OS worker lock 防止并发恢复，单次调用最多等待 120 秒，未完成则返回同一 execution ID 的 `running`，断连、cleanup 不确定或进程退出后的未完成记录进入 `unknown`，且不自动重放。新包首版按这套行为实现，不移植遗留本地的一次性 subprocess、`worker.py`、`script_runner.py` 或匿名 worker pipe，也不自行宣称更强的 OS sandbox。Tauri 只监督顶层 Provider 进程；Provider 内部 execution thread、journal、binding、recovery 和 operation control 由 `dlubal-rfem` Provider 自己拥有。首版验收后，后续执行模型可按该 Provider 自身需求和版本化 contract 演进。[Dlubal MCP RFEM execution lifecycle](https://pypi.org/project/dlubal-mcp/1.0.14/)

Managed bootstrap 将官方支持的 execution state path 固定到 `<appLocalDataDir>/plugins/data/<connector-instance-id>/rfem-executions.sqlite3`，不落入不可变 package directory。相同 connector 在端口重分配、Provider 重启或兼容更新后继续使用同一 journal，避免绕过 unfinished/unknown operation；彻底删除配置时只有在 Provider 已停止、无未决 operation 且用户明确选择后才能清理。路径由 Tauri 生成并经 startup envelope 传入，WebView 不能指定。

### 7.4 RFEM 版本检测与兼容包选择

“对应本机 RFEM 版本”不能在安装时临时拼 Python 依赖。发布流水线应提前为每条受支持兼容线构建不可变 artifact，并在受信任 catalog 中声明：

| 字段                       | 含义                                                |
| -------------------------- | --------------------------------------------------- |
| `artifactVariantId`        | 同一 plugin release 下不可变的兼容构建身份          |
| `software.product`         | `dlubal-rfem`                                       |
| `software.major`           | 首版为 `6`                                          |
| `software.supportedBuilds` | 已验证的 RFEM 精确 build 列表；不能靠字符串范围推断 |
| `adapter.dlubalApiVersion` | 该 artifact 内置且与 RFEM build 匹配的精确 SDK 版本  |
| `providerBuildId`          | RFEM Provider artifact 的不可变构建身份；与该 SDK/build 一起完成实机验证 |
| `hostContractMin/Max`      | Tauri 安装/启动 contract 兼容区间                    |
| `agentContractMin/Max`     | Agent plugin-runtime descriptor 兼容区间             |
| `mcpTransport`             | Provider 实际支持的标准 MCP transport/path           |
| `artifact`                 | Windows architecture、URL、size、digest、signature  |

Tauri 在安装前执行只读 Windows detector：先读取经批准的 Dlubal 注册表项，再检查已知安装位置和 executable file version；每个候选只返回安全的 product/version/architecture 摘要给 WebView，原始路径留在 Rust。本次选定官方源码中 `core/config.py` 的 `find_dlubal_exe(...)` 负责找到产品 executable，但其按路径排序的结果不能单独证明 RFEM exact build 与 SDK variant 兼容，因此 Tauri resolver 仍须补充可信的 file-version/architecture 检查。

RFEM 检测不能只信目录名。Tauri 对候选 executable 执行固定的 Windows metadata/签名/version probe，输出受长度限制的安全摘要：product、exact file build、architecture 与 canonical installation identity；probe 不接收用户代码、不读取 API key、不连接 RFEM。`dlubal.api` 版本来自已签名 artifact metadata，并在构建后和每次启动时由 Provider 自检。Host 对 timeout、结果 schema 和 canonical path 再校验，只向 WebView 返回 safe identity。该专用 probe 不等于向前端开放通用 process/shell API。

选择规则固定为：先用本机 RFEM 精确 build 查 `supportedBuilds`，再从命中的 variant 中选择最高稳定 plugin release；`adapter.dlubalApiVersion` 不参加“取全局最新版”的排序，也不作为用户可手填选项。若安装了多个 RFEM 版本，页面让用户选择目标实例并记住其安全 identity；若没有唯一的精确兼容 variant，则停止安装并显示已检测 build 和 catalog 支持列表。不能静默退回“最新包”、在用户机器在线解析另一个 `dlubal.api`，或宣称未经真实测试的 build 兼容。安装记录同时固定 plugin version、artifact variant ID、目标 RFEM safe identity、内置 SDK 版本和 `providerBuildId`。Provider 每次启动和每次建立 RFEM session 时都复核实际 build/API 状态，防止安装到调用之间软件被升级、移除或路径被替换。

兼容 artifact 自带私有 Python runtime、本次参考官方源码建立并随后独立维护的 RFEM-only Provider、精确 `dlubal.api` 和全部 frozen dependencies，不向 RFEM 安装目录或系统 Python 执行 `pip install`，也不读取或修改 Dlubal 自带 Python environment。这样 RFEM 更新、插件回滚和第二个软件插件仍按包隔离，卸载该插件不会破坏 RFEM。

首个 artifact 不能因为遗留仓库锁定某个 `dlubal.api` 就继续沿用，也不能因为 registry 当前最新版更高就直接升级。Dlubal 官方安装文档给出的例子是 API package `2.10.7` 对应 RFEM `6.10.0007`，并说明其他 RFEM 版本需要选择对应 package；官方 release notes 也会标记需要采取行动的破坏性变化。发布流水线必须先从这些官方资料形成 `RFEM exact build → dlubal.api exact version → providerBuildId → artifact variant` 映射，再对每个映射至少执行一组由自包含 artifact 发起的真实 RFEM smoke，最后才允许写入 catalog。若证据最终指向某一版本，就验证并固定该版本；缺任一证据即不发布该 artifact。[Dlubal Python Client](https://apidocs.dlubal.com/installation_python.html)、[Dlubal API release notes](https://apidocs.dlubal.com/release_notes.html)

### 7.5 本次源码初始化与后续独立维护

Dlubal 官方最新 `dlubal-mcp` 只承担一次性初始化参考的角色，不被定义为新包的长期 upstream Provider。本次 P0 在干净临时目录中取得并核验启动实施时的最新稳定源码，以其完整 RFEM/shared-core 实现、工具合同、文档和测试为蓝本建立 `apps/backend/plugins/dlubal-rfem`，同时去掉 RSTAB/RSECTION，并完成 FastMCP 4、RFEM-only、Tauri managed lifecycle 和手动密钥路径的重构。仓库不维护官方源码镜像，也不建立自动同步脚本、补丁队列或每次发布的官方差异 Gate。

遗留 `apps/backend/mcp-providers/dlubal-rfem` 不参与这次代码设计。实现者不得用它补齐官方参考源码、保留其局部实现、移植其测试或把它作为兼容层；对该目录只运行路径和引用搜索，以便新代码通过 Gate 后完整删除。

`ORIGIN.md` 只需一次性记录参考的官方版本、source artifact digest、采用的 RFEM/shared-core 范围、排除的 RSTAB/RSECTION 范围，以及初始化阶段的主要架构改写。它是历史来源说明，不是依赖清单、同步承诺或后续功能事实源。完成初始化后，权威来源依次是新包当前 source、configuration 和新近测试；后续版本直接在这棵代码树上开发。

本次初始化的完整性矩阵至少证明：

1. 初始 8 个工具的名称、descriptions、参数/返回 schema、annotations、默认值和 error states 逐项覆盖；构建生成 normalized contract snapshot 与 `toolCatalogDigest`。
2. `run_rfem_script`、`get_rfem_execution`、typed model operations、model/context binding、operation journal、single-flight、timeout/unknown、受限执行环境和部分写入语义在初版完整实现。
3. `read_rfem_results` 的五类 allowlist、筛选/行数上限、units、model fingerprint/result hash 和 fail-closed 状态完整实现；`inspect_rfem_api` 的 version-exact introspection 同样完整。
4. 初版包含 bearer auth、numeric loopback、API key 分离、rate limit、authenticated control、bounded output 和日志脱敏；Tauri 负责安装和进程管理。
5. 官方参考代码中的 FastMCP `<3`、Pydantic `<2.12` 和 legacy SSE plumbing 不进入自包含 Provider runtime；初始化时按 FastMCP 4/MCP 2 public API 重构 framework boundary，并以新测试固定 RFEM Provider contract。
6. P0 验收后不再要求与官方 `dlubal-mcp` 保持文件、工具或内部行为 parity。未来新增工具、skills、执行隔离、诊断或工程工作流均按本项目需求设计和版本化；是否参考官方后续实现由具体任务决定，不影响正常发布。

产品负责人已确认所需源码参考、使用和 `dlubal.api` 随插件 variant 分发前提。本 Spec 不再设置许可审计 Gate；`ORIGIN.md`、SBOM 和 notices 仅保留必要的历史来源与发布材料。

### 7.6 更新、配置兼容与磁盘回收

运行旧版本时允许在 staging 下载并验证新版本，但不能切 active pointer；UI 显示 `updateReady`。用户激活更新时依次执行 Agent drain、等待 in-flight、停止旧 generation、重验新包/目标 RFEM、切换 active、启动新 generation、发现并核对工具。任一步在 RFEM 工具调用之前失败，可切回仍与当前 RFEM build 兼容的 last-known-good 并以新 generation 重启；任何已经提交或结果未知的 RFEM 调用都不自动重放。RFEM 已升级导致旧 variant 不兼容时禁止自动回滚。

配置按 connector 保存 `configurationSchemaVersion` 和 field IDs。P1/P3 不执行插件提供的任意 migration script；升级只自动复制 ID、类型、secret 语义均兼容的字段，其他字段进入 `needsConfiguration` 并要求用户确认。旧配置/secret reference 快照保留到 last-known-good 被清理，以支持安全回滚；回读仍不暴露 secret。tool 或 skill digest 变化不由配置迁移自动授权。

安装前预检 artifact、staging 和 last-known-good 所需空间。每个 connector 默认只保留 active 与一个仍兼容的 last-known-good；operation journal 确认没有引用后再回收失败 staging 和更老版本。GC 不删除当前运行版本、待回滚配置、审计中引用的 release identity 或用户数据；磁盘不足只影响新 install/update，不破坏现有可运行版本。

## 8. 完整运行路径

### 8.1 打开页面

1. Root Layout 渲染现有 sidebar；点击“插件”导航 `/plugins`。
2. 前端订阅 Host event，再查询完整 snapshot；按 revision 丢弃旧事件，补齐订阅期间发生的变化。
3. Host 返回 catalog + 安装/进程摘要；Agent 不可用也能返回这些内容。
4. 用户展开详情；Agent ready 时通过窄 adapter 获取工具列表与偏好，否则展示有来源的缓存。

### 8.2 安装

1. 用户点击安装；前端只发送 plugin ID、目标软件 safe identity 和 operation request ID，不发送下载 URL、executable path 或 Python package name。
2. Tauri 重新检测目标 RFEM executable 的 product/exact build/architecture 安全摘要，以受信任 compatibility catalog 选择唯一自包含 artifact；检测结果变化、无匹配或多义时停止并返回可解释状态。
3. Host 验证 catalog signature、release/contract、平台、撤销状态和 active + staging + rollback 所需磁盘空间，获取该包互斥锁。同一 request 重试返回同一 operation。
4. 下载至 staging，逐步报告已下载字节；总大小未知时显示阶段进度，不伪造百分比。
5. 校验签名、release sequence、所有文件 digest、SBOM、归档、固定入口、配置 schema 和 preview 后解包。此阶段不执行安装包提供的任意 post-install/migration script，也不修改 RFEM 安装目录。
6. 按 journal 提交版本目录和安装记录，生成/恢复 connector instance ID，并记录其目标 RFEM safe identity 与 compatibility evidence；完成后状态为 installed/stopped。
7. 用户切页或 WebView 刷新不影响 Host operation；重新查询可继续观察。取消在事务提交前回收 staging，提交后返回已安装结果。离线时已安装版本仍可启动；首次安装或更新下载失败时保留现有版本，不在后台反复下载。

### 8.3 配置与启动

1. 详情页显示检测到的 RFEM 版本、所选 plugin version 与 `providerBuildId`、内置 `dlubal.api` 版本、compatibility 依据和密钥状态。用户只可手动输入 key；Frontend 通过固定 secret setter 交给 Host，Host 写入当前 Windows 用户的 Credential Manager。Host 不读取、导入或回写 Dlubal `config.ini`，回读 DTO 不包含密钥。
2. 没有 credential record 时状态为 `needsConfiguration`，启动请求直接返回安全的 `credentialMissing`。非秘密配置字段仍由 Provider Settings 派生；Host 只保存并传递，Provider 做语义校验。managed mode 禁用 `.env`、Dlubal `config.ini`、安装目录和 inherited environment 的 API key fallback；源码开发模式仍可保留显式 `.env`。
3. Host 重新验证 active 目录每个文件、contract、目标 RFEM exact build、内置 Python architecture、`dlubal.api` version 与 `providerBuildId` 仍匹配，创建新的 process generation，为该实例分配或复用已记录端口，并生成仅本次启动使用的 MCP credential。
4. Host 按 connector ID + 固定 secret field ID + secret revision 从 Credential Manager 读取 Dlubal key；target 名称完全由 Rust 构造，WebView 不能传入。读取失败在创建 Provider 前结束启动，不回退到其他 secret source。
5. Host 启动已验证的固定 Provider 入口，绑定 `127.0.0.1`，放入自有 Windows Job Object，并通过只继承给该 child 的匿名 stdin pipe 写入一次、有长度上限和 protocol version 的启动 envelope。Dlubal key 不进入 command line、长期 environment、临时文件或普通日志；Provider 读完后关闭 pipe，只在本 generation 内存中保留，并使用 `rfem.Application(api_key_value=...)`，不同时提供 `api_key_name`。
6. Provider 直接从自己的私有 runtime 导入精确 SDK；首版 `run_rfem_script` 复用启动时建立的 RFEM session/config，并按本次参考实现保留的 `ExecutionManager` 在同一 Provider 进程内启动 durable worker thread。thread 与 Provider 共享本 generation 的内存配置，不存在第二次密钥传递、第二个进程、第二个端口或自定义 worker protocol。
7. Host 确认自己的 child 仍存活，且通过 Windows 监听端口 owner 等证据确认该 socket 属于自有进程 generation，再把候选连接同步给 Agent。不能仅凭 TCP 可达就向占用者发送 MCP credential；该探测也不等于 MCP ready。
8. Agent 为该 connector 构造带 generation-scoped bearer auth 的 FastMCP client，通过 `MCPAdapter.list_tools(cache_mode="refresh")` 完成协议协商和真实发现；规范化真实 schema/annotations 并与签名 `toolCatalogDigest` 严格核对后，才原子提交 connector revision。Host 收到确认后页面才显示“已接入”。
9. 用户点击“检查 MCP”时，Agent 通过标准 MCP 执行固定 `health_check`；用户点击“验证 Dlubal 密钥”时，Agent 执行固定 `get_rfem_application_info`。两者不接受任意工具名或参数、不经过 Tauri/api-server 代理，也不生成模型可复用 grant。RFEM 未运行、密钥认证和 MCP transport 分开展示。

配置和 secret 各有独立 revision。运行中替换 key 后显示“重启插件后生效”，当前 generation 继续使用启动时已经取得的旧 revision；删除 key 前必须先 drain/停止 Provider。新 secret revision 在首次认证成功前标记 `storedUnverified`，Host 有界保留前一 revision 供用户显式撤销，成功验证后删除旧 Credential Manager entry。端口、可执行入口、managed 模式和进程凭据属于 Host 保留字段，用户配置不能覆盖。Provider 的 execution thread 只能复用该 generation 已固定的 RFEM 配置和 secret revision。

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
7. Provider 校验参数，通过内置精确 SDK 管理 RFEM session；脚本进入官方 `ExecutionManager` 管理的进程内 worker thread，并受 AST、managed application proxy、single-flight、journal 和 operation control 约束。该约束不宣称是针对恶意 Python 的 OS sandbox。Agent 和 UI 保留结构化成功/失败结果，工程结果以 RFEM 后置检查为依据。

当前工作树的 `agent.py` 已经是异步上下文管理 graph factory，`composition.py` 才是唯一 `create_deep_agent` 调用点。新设计沿用这个入口并向 `build_agent_graph` 注入本次 run 的 tools、skill mounts 和执行 gate；删除运行中临时修改 `ModelRequest.tools` 的旧 `RuntimeMCPToolsMiddleware`。每个 run 重新组装 graph 是 LangGraph 官方为动态 MCP catalog 给出的部署模式，不是为每个插件复制一套 agent、state machine 或 assistant-ui runtime。[LangChain MCP connections](https://docs.langchain.com/oss/python/langchain/mcp/connections)

### 8.5 停止、卸载、退出

正常停止先通知 Agent 将该 connector 标记为 draining：不接纳新的调用，但保留已有 in-flight 计数。generation/最新执行授权检查和 in-flight 登记必须在同一原子 gate 内完成，调用结束在 finally 释放，防止 drain 插入“检查通过”和真正调用之间。续租不能解除 draining；只有明确的新 generation 启动才能重新接入。等待已有调用结束后，撤销接入，再由 Host 终止自身拥有的 Provider tree。首版可先等待 10 秒；仍忙则保持“等待执行结束”，提供单独的“强制停止”操作，而不是自动把长时 RFEM 调用杀掉。

强制停止会回收本应用拥有的顶层 Provider process tree；Provider 内的 execution thread 随进程结束。后端将未完成或不确定的调用标为结果未知，不重放写操作。它不承诺关闭 RFEM、取消 RFEM 内部计算、保存模型或撤销之前的修改。Agent 若已断开而无法确认忙闲，页面必须显示“无法确认执行状态”，仅允许明确的强制停止路径。

卸载复用停止流程。默认删除包文件，将安装记录变为 `not_installed` 的最小身份记录，保留 package ID → connector ID、端口和用户配置关联，以便重装恢复偏好；它不是已安装状态。“同时删除配置”是独立选择，删除 Host secret 并经 Agent 接口清理对应偏好，完成后再移除身份记录。Agent 不可用时保留待清理 operation 与身份关联，不能直接删其 Store 文件或宣称已完全清理。始终保留工程模型、线程和审计结果。

正常关闭窗口/退出请求在 Tauri `CloseRequested` / `ExitRequested` 阶段协调：先 draining，有 in-flight 时等待；10 秒后仍忙则保留应用并提供“继续等待 / 强制退出”。只有已完成 drain 或用户选择强制退出后，才回收 Provider tree，再关闭 Agent Server。不能等到 `RunEvent::Exit` 已发生后再请求交互。

OS 强制结束、崩溃等无法等待的情形由 Job Object 和 lease 失效兜底，未确认调用按外部结果未知恢复。下次启动重新检查安装 journal 和实际运行状态，绝不因磁盘保存了 running 就认为进程还活着。

Provider 进程意外退出时，Host 立即停止续租，Agent 撤销该 generation，页面显示 bounded exit category 和 operation/generation ID；官方 journal 中未完成的 execution 下次读取为 `unknown` 并阻止重放。进程内 worker thread 的普通异常由官方 `ExecutionManager` 写成 `failed` 或 `unknown`。首版不自动重启，避免 RFEM 操作结果未知时形成 crash loop 或重复执行；用户查看诊断后显式重试才创建新 generation。未来若增加自动恢复，只能对“尚未开始任何 RFEM 调用且错误明确可重试”的启动阶段设置有限次数/backoff，并另行记录 ADR。

## 9. Agent Server 接受连接与发现工具

### 9.1 “稳定”的具体含义

首包 endpoint 形如 `http://127.0.0.1:<assigned-port>/mcp`。首次优先尝试当前 8765；不可用时选择空闲端口并写入该安装记录。此后普通停止/启动复用已分配端口，package 更新保留 connector instance ID。

已经分配的端口发生占用时，启动失败为 `portInUse`，不连接、不接管、不终止占用者。用户可选择“重新分配连接端口”：Host 选择新端口、启动并完成 Agent 同步后再提交新记录。地址变更有 revision，所有消费者经 registry 获取最新值，不在前端、Agent source 或 prompt 中写死 8765。

这是“稳定身份 + 正常情况下稳定 URL + 明确的重分配”，不是操作系统保证端口永久可用。首版不增加 Tauri MCP 反向代理来制造永不变化的入口。

### 9.2 接收的是受管 connection descriptor，不是裸端口

Frontend 不向 Agent 提交端口。Tauri 在确认 child 与监听 socket 同属本次 process generation 后，通过现有 Agent Server 端口上的认证 custom route 提交一个完整、窄化的 descriptor。最小语义如下；正式 schema 由 Agent 的 Pydantic model 生成：

| 字段                          | 用途与约束                                                                                                       |
| ----------------------------- | ---------------------------------------------------------------------------------------------------------------- |
| `pluginId` / `packageVersion` / `artifactVariantId` | 对应已验证 active 安装包；只作来源与兼容性审计                                                       |
| `agentContractVersion`        | 必须落在 release 声明区间；未知主版本 fail closed                                                                |
| `connectorInstanceId`         | 跨重启稳定的工具 policy 身份，必须匹配受限格式                                                                   |
| `processGeneration`           | 每次 Provider 启动变化，阻止旧连接和旧审批复用                                                                   |
| `endpoint`                    | 完整 `http://127.0.0.1:<port>/mcp`；拒绝其他 scheme、非精确 loopback host、userinfo、query、fragment 和任意 path |
| `credential`                  | 本 generation 的 write-only bearer token；仅进入 Agent 内存 client，不在 GET、日志或 checkpoint 中返回           |
| `configurationRevision`       | 证明 Provider 当前采用的配置版本                                                                                 |
| `toolCatalogDigest`           | 签名发布预期值；attachment 时与实际 `list_tools` 规范化结果核对                                                  |
| `expiresAt` / `hostRevision`  | lease 与 Host 原子 snapshot 顺序                                                                                 |
| `skillBundles`                | 可选的已验证 skill component ID、版本、digest 和相对目录；不接受 WebView 提交的绝对路径                          |

Agent custom app 将通过验证的 snapshot 原子写入进程内 `PluginRuntimeRegistry`。这是 Agent-owned 的临时连接/能力状态，不是 LangGraph Store、thread state 或磁盘配置；custom route 与 graph factory 必须在同一 Agent Server 进程共享这一 service。Agent 重启后 registry 为空，只提供内建能力，Host readiness 后重新发布完整 snapshot。

旧 `.mcp.json` watcher 不保留为 production、managed 或 fallback 模式。独立开发与测试改用显式 fixture：在进程内 FastMCP target，或经同一个受认证 runtime route 注入短生命周期的 loopback test Provider。这样可以完整删除 mtime/file parsing、legacy connector sentinel 和两套 source precedence。

### 9.3 官方 MCP discovery 链路

1. runtime route 先校验 Host principal、host revision、connector identity、endpoint 和 generation，不连接未知地址。
2. Agent 为每个 connector 创建独立 `StreamableHttpTransport`/`fastmcp.Client`，设置 bearer auth、`mode="auto"`、`trust_env=False`、受限 timeout 和禁止跨目标重定向。
3. 多插件通过 `ClientGroup` 获得 `{connector}_{native_tool}` 自动命名空间，并让每个 Provider 保留独立认证、协议协商与连接策略。P0 必须验证一个 connector 发现失败不会清空其他 connector；若一个多成员 group 无法提供该隔离，就用 `AsyncExitStack` 打开多个单成员 group/adapter 后合并结果。
4. attachment probe 使用 `async with MCPAdapter(...)` 和 `list_tools(cache_mode="refresh")`；只有连接成功且 runtime tool fingerprint 与签名 release 一致，才提交 active revision并为插件页生成脱敏的 discovered-tool descriptor。`capabilityDrift` 保留实际/预期 digest 和工具名差异供诊断，但不把完整 schema 或敏感 description 送入普通日志。
5. 每个真实 run 再从同一 revision 构建 client，并以 `list_tools(cache_mode="use")` 取得可调用的 LangChain tools。缓存 key 至少隔离 connector、process generation、package version 和 auth principal；generation 改变不得命中旧缓存。
6. factory 按用户启用列表过滤真实 tools，再交给 `create_deep_agent`。不在 prompt、Frontend 或 catalog 复制参数 schema。
7. `BaseTool` 持有 FastMCP client。现有 Agent graph factory 是 async context manager，因此首版让 adapter context 覆盖整个 run，使同一 run 的多次调用可复用 session；中断、错误或取消时由 factory teardown 关闭。恢复 interrupt 会形成新 run，并重新发现、重建和复核 generation。

LangChain 官方说明 `MCPAdapter` 负责 transport inference、协议协商、连接和认证；多个独立 server 适合 `ClientGroup`；高并发部署应按 run 发现并复用经过 principal 隔离的 pool/cache。Agent Server 采用这些 extension point，不实现 MCP JSON-RPC client。[MCP overview](https://docs.langchain.com/oss/python/langchain/mcp)、[Connections](https://docs.langchain.com/oss/python/langchain/mcp/connections)、[Authentication](https://docs.langchain.com/oss/python/langchain/mcp/auth)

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

新的 LangChain bridge 当前只把 MCP tools 接入 Agent，不提供旧 adapter 的 prompts/resources client API。因此未来 plugin skills 不能伪装成 MCP prompt 或 resource；它们必须走 Deep Agents skills 路径。Provider 即使对其他客户端暴露 MCP resources，也不代表 Agent Server 已消费这些 resources。[官方迁移指南](https://docs.langchain.com/oss/python/migrate/langchain-mcp-adapters)

### 10.2 官方 tool metadata 与审批迁移

新 adapter 将来源放在 `tool.metadata["mcp"]` 下。tool annotations 位于 `metadata["mcp"]["tool"]["annotations"]`，字段已标准化为 `read_only_hint`、`destructive_hint` 等 snake_case；server identity 位于 `metadata["mcp"]["server"]`。所有层级均可缺失，风险分类缺失或矛盾时按 `unknown` 处理。Provider annotation 是风险提示，不是授权；Agent 可以提高风险等级，不能让 Provider metadata 关闭 Agent 保留策略。[LangChain MCP tools](https://docs.langchain.com/oss/python/langchain/mcp/tools)

旧 `RuntimeMCPRegistry`、`RuntimeMCPToolEntry` 和 approval 对其 `registry_service` 的构造耦合全部删除。替代物是 factory 产生的 run-scoped `PluginToolCatalog`：它只把实际 `BaseTool` 与 `ToolIdentity(connector_instance_id, native_tool_name)`、generation、schema digest 和解析后的风险关联起来，不复制 Provider schema，也不负责 discovery。approval middleware 直接接收该不可变 catalog，并使用 LangChain `wrap_tool_call` extension point 在实际调用前执行最新 gate。

`MCPAdapter` 的错误语义直接保留：Provider 返回 MCP `isError=true` 时得到 `ToolMessage(status="error")`，transport/session failure 则抛出异常并归类为 connector failure。应用不再提供旧 `handle_tool_errors` 兼容选项。MCP elicitation 是另一类中途输入请求，新 adapter 默认把它转成 LangGraph interrupt；它不能代替现有工具审批。前端在宣称支持 elicitation 前，须单独验证其 request-key、accept/decline/cancel resume payload 与 checkpoint 恢复。[官方迁移指南](https://docs.langchain.com/oss/python/migrate/langchain-mcp-adapters)、[MCP tools](https://docs.langchain.com/oss/python/langchain/mcp/tools)

### 10.3 偏好持久化

2026-09-12 实施核对：此前本节记录的 `manual / auto / skip` 与旧工具审批 repository 已被 Phase 4–6 action-bound policy 取代，不能作为当前实现依据。现行模式是 `ask_user / auto_review / full_access`。插件 Store 独立保存 `ask / always_allow / block` 偏好和启用状态；偏好不能替代当前 policy、checkpointed permit 与 execution-attempt claim。`block` 在 policy 和调用 gate 优先拒绝；`ask` 与 `always_allow` 都必须满足现行 profile 的审批要求。`always_allow` 不恢复已删除的 tool-wide bypass。

| 当前模式 | 非只读 MCP 调用 |
| --- | --- |
| `ask_user` | 人工 action-bound 审批；有效 exact-action grant 可匹配 |
| `auto_review` | 自动审查；失败或拒绝不得降级为人工批准 |
| `full_access` | 仍经 normalization、permit、generation/selection gate 后按 profile 放行 |

只读风险按现行 baseline policy 处理；Provider annotation 不授予权限。若以后需要工具级免审，需要另外明确它与 application-global policy 的授权关系，并更新 policy tests。

工具启用列表由 Agent 的独立职责 namespace 保存，按 connector ID + native tool name 寻址；不写入旧 MCP file 或 Tauri 安装记录。当前 custom route 源码明确没有 graph Store handle，而 `security/auth.py` 当前拒绝所有 UI Store 请求，因此这不是已具备能力。P0 必须验证 LangGraph 官方 Store API 加精确 `@auth.on.store()` namespace 授权，或另一个能取得同一 Server Store 的官方 extension point；不能在 HTTP route 新建一个与 graph 不共享的 `InMemoryStore`。官方能力无法满足时应先停下重审持久化边界，而不是把偏好移到 api-server 或 Tauri。[LangGraph resource authorization](https://docs.langchain.com/langsmith/resource-auth)

首次成功 attachment 后，本次初始化完整实现的 RFEM-only 8 工具全部进入 run catalog 并默认选中；不存在只读子集、延迟开放或隐藏写入工具。用户可以在插件页主动关闭个别工具，`block` 也仍可禁止执行，这是用户策略而不是产品裁剪。以后由本项目新增工具时，必须经过自身 contract review、签名 preview、测试和更新安装后才进入 catalog；schema/risk 改变时只撤销既有高风险免审授权，工具本身仍保持启用。空选择只可能来自用户明确操作。

选择/审批写入使用 expected revision，冲突返回最新值供重新展示；操作失败回滚前端 optimistic UI。离线时可看缓存但不接受假成功的策略修改。

### 10.4 首版同时交付完整工具与审批闭环

凡实际 policy 要求人工审批，都必须在首版对话中提供可用的 interrupt/resume 界面。LangGraph 官方 HITL 路径把 run 暂停并经 resume 继续；本项目复用现有后端 payload 和官方 SDK，不另造“插件审批事件总线”。[LangChain HITL](https://docs.langchain.com/oss/python/langchain/human-in-the-loop)

`run_rfem_script`、`write_rfem_model` 和 `calculate_rfem_model` 从首版开始就由 Provider 注册、由 Agent 发现、在插件页默认启用并可被模型选择。若当前运行模式要求审批，调用在执行入口暂停，用户接受后继续；拒绝、过期、刷新恢复、插件停止或 schema/generation 变化都返回明确结果。审批保护调用，不通过删工具、隐藏工具或延迟版本来实现。首版发布 Gate 必须同时证明完整 8 工具 discovery、只读调用、typed write、calculate、script、execution status 和 interrupt/resume；任一缺失都视为整个 RFEM 插件未完成。

### 10.5 未来 plugin skills 的注册链路

一个 plugin package 可以同时包含 `provider` 与零到多个 `skill` component。OpenDesign 借鉴 Codex 的能力包组织方式，但 skills 使用 Deep Agents 的官方目录格式：每个目录有带 `name`/`description` frontmatter 的 `SKILL.md`，可带 examples/templates/reference files。它仍是 instruction resource，不是 Python module、hook 或动态代码。

Deep Agents 官方格式也允许 `scripts/`，但本产品第一版 plugin skill contract 明确不接受可执行脚本；支持文件仅作为只读说明、模板和静态资源。若以后允许脚本，必须先设计 E2B sandbox、依赖、网络、审批和输出证据，不能在 Agent Server 主机进程中直接执行插件脚本。

推荐生命周期如下：

1. package manifest 只声明 skill component ID、相对目录、digest、适用 Agent target，以及可选的 `requiresTools`；manifest 不复制 `SKILL.md` 正文。P2 仍只接受第一方签名 package。
2. Tauri 解包时验证目录 containment、reparse point/symlink escape、UTF-8 文本/允许的静态资源类型、单文件与总文件数/字节数、digest 和每个 `SKILL.md` frontmatter；拒绝 executable、动态库、隐藏入口和脚本。安装完成只表示资源存在，不修改正在运行的 Agent。
3. Tauri 启动 Agent 时通过 child environment 给出唯一受信任 plugin content root；runtime snapshot 仅发布 root 下的相对目录与 digest，不把任意绝对路径或 WebView 输入交给 Agent。
4. Host registry 只记录 bundle 当前可用；插件页在启用前显示 publisher、package/version、target、所需工具、digest、`SKILL.md` 指令正文和静态资源清单，让用户知道将进入 Agent 上下文的内容。用户启用选择由 Agent Store 的独立 skill-activation namespace 持久化。真实 run 的 graph factory 取“Host 可用 bundle ∩ 当前用户启用 bundle”，再验证 package/generation/digest，并在 `CompositeBackend` 增加只读虚拟 route，例如 `/plugin-skills/dlubal-rfem/<version>/`。
5. factory 将内建 `/skills/` 与本次激活的虚拟目录一并传给 `create_deep_agent(skills=[...])`。Deep Agents progressive disclosure 负责按需查看 skill；Agent 的 filesystem permissions 继续拒绝对 `/skills/**`、`/plugin-skills/**` 的写入。
6. skill 名称必须在本次 Agent 中全局唯一；建议使用带 package 前缀的稳定 ID。冲突、frontmatter 无效或越界路径只禁用该 skill component，不影响同包 Provider 或其他插件。升级后 digest 未变可保留 activation；新增 skill 或内容 digest 改变时默认关闭，用户看过新内容后重新启用。
7. Deep Agents 的 general-purpose subagent 会继承 main agent skills，但自定义 subagent 不会。manifest 必须声明 target；composition 对 custom subagent 仅传入明确允许的 skill paths，并用测试固定当前 Deep Agents 版本的继承行为。

安装、Provider 启动和 skill 激活是三个状态。纯 skills 插件无需端口或 child process；带 Provider 的 skill 可以声明需要本包 connector 和具体 native tools。其依赖未 attached/未启用时，新 run 不加载该 skill，并在插件页说明缺失条件。skill 属于高信任 instruction resource：内容按不可信输入审查，不能授予工具、改变 approval mode、读取 secret、扩大文件/网络范围、要求绕过审批，或覆盖系统/开发者/Agent policy；任何这类文字都不产生权限效果。

禁用或升级 skill 从下一次 run 生效；已经进入当前模型上下文的说明无法中途删除。Provider 停止会立即阻断工具调用，同时让依赖该 Provider 的 skill 不再进入新 run。首包 P1 可以没有 skill；第一个 skill component 应作为独立阶段，用确定性任务证明“安装 → 启用 → 新 run 可发现 → 禁用后新 run 消失”。

## 11. 拟议 contract 与认证

以下名称用于描述接口职责，尚无实现，也不是固定 API reference。正式 contract 从权威 typed source 生成，本文不维护第二份完整 JSON schema。

### 11.1 Frontend → Tauri

| 拟议 command                   | 请求语义                     | 返回语义                |
| ------------------------------ | ---------------------------- | ----------------------- |
| `list_plugins` / `get_plugin`  | 目录或特定 package ID        | 已脱敏快照与 revision   |
| `install_plugin`               | ID、目标软件 safe identity、request ID | Host 选定固定 variant 的可查询 operation |
| `cancel_plugin_operation`      | operation ID                 | 取消结果或已提交结果    |
| `start_plugin` / `stop_plugin` | ID；停止区分正常/强制        | operation + 状态        |
| `activate_plugin_update`       | ID、expected installed revision | drain/切换/回滚 operation |
| `uninstall_plugin`             | ID、是否删除配置             | operation + 结果        |
| `get_plugin_operation`         | operation ID                 | 阶段、进度、安全 error  |
| `set_plugin_config`            | schema/config expected revision、非秘密受限字段 | 配置状态 |
| `set_plugin_secret`            | connector ID、签名 schema 中的固定 secret field ID、secret expected revision、手动输入值 | `storedUnverified`/revision；不回显 secret |
| `delete_plugin_secret`         | connector ID、固定 field ID、expected revision；要求 Provider 已停止 | 删除结果或 revision conflict |
| `export_plugin_diagnostics`    | ID、operation/generation 过滤 | 用户选择位置的脱敏诊断包 |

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
3. **Provider → RFEM API key**：工程软件凭据；只从用户在插件页面手动输入的值建立，Tauri Host 负责受管存储和按 generation 传递，Provider 负责使用与认证错误。

官方 `dlubal-mcp==1.0.14` 已有强制 loopback auth、token permissions 与 control-route 语义；新 Provider 必须在 FastMCP 4 composition 中保持这些行为，并把 Host 分配的 generation credential 接到受支持的 token-verification extension。旧 Agent file source 仍拒绝 headers/auth，因此 Agent 侧须实际补齐：按官方方式把 bearer auth 配置在每个 `fastmcp.Client` 上。不要放宽为任意 headers、remote URL 或 URL userinfo。[FastMCP Token Verification](https://gofastmcp.com/servers/auth/token-verification)、[LangChain MCP auth](https://docs.langchain.com/oss/python/langchain/mcp/auth)

这属于本机预配置凭据模式，不宣称实现了公开 MCP OAuth 服务。仍需验证 Origin/Host、仅绑定 loopback、拒绝跨站请求；CORS 不能代替认证。[MCP Streamable HTTP](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports)

Windows 首版使用 Windows Credential Manager，不在 `<appLocalDataDir>` 建立 secret 文件。Rust secret adapter 使用 `keyring-core` 与 Windows 专用 `windows-native-keyring-store`，明确选择当前设备的 `Local` persistence，关闭不需要的 credential search feature，并在 `PluginManager` 内串行化同一 entry 的读写。credential target 由 application identity、opaque connector ID、固定 field ID 和 secret revision 确定，不能来自 WebView、包内脚本或 Provider。普通状态只保存 opaque reference；Credential Manager 读取、写入、删除失败映射为安全 category。[Windows native credential store](https://docs.rs/windows-native-keyring-store/latest/windows_native_keyring_store/)

本阶段不采用 Tauri Stronghold。其官方初始化要求从密码导出 32-byte hash；若不增加用户 master password，就仍需另一个 OS secret store 保存自动解锁材料，形成多余的双层生命周期。未来跨平台时保持内部 `PluginSecretStore` trait，再分别评审 macOS Keychain、Linux Secret Service 或 Stronghold，不改变 Frontend command contract。[Tauri Stronghold](https://v2.tauri.app/plugin/stronghold/)

Managed mode 采用未经修改的官方 `api_key_value` 路径，允许 SDK 内部读取 INI 与反查名称；不把手动值写回 INI，不启用 Host/UI INI 导入或缺失密钥时的默认值 fallback。首版以 OS credential store 保存用户手动输入的值。本次参考源码中 Provider 自己的 `load_api_key_from_ini` 和 `--key-name` 路径不进入 managed entry；source-development composition 可保留显式 `.env`，但不能被发布包隐式启用。[Dlubal Authentication](https://apidocs.dlubal.com/access_control.html)、[Dlubal MCP Server](https://apidocs.dlubal.com/installation_mcp.html)

Frontend 明文只存在于 password field 与一次 invoke payload；保存完成立即清空。Rust 尽量使用可清零 secret buffer，禁止 `Debug`/`Display`；Python 无法保证所有字符串副本可清零，因此 Provider 必须缩短引用生命周期、关闭 core dump/verbose exception 中的参数表示，并让进程退出成为 generation secret 的最终清理边界。进程/管理临时 token 只驻内存。用户修改 key 时不把旧 key 回填输入框；日志、错误、IPC、Agent snapshot、checkpoint 和诊断包只提供状态与 revision。

子进程 environment 按职责构造：Agent 不取得 RFEM key，Provider 不取得 Host 管理凭据。Tauri 通过 Provider 启动匿名 pipe 交付 key 后关闭 pipe；首版 execution worker 是同进程 thread，只复用已建立的 RFEM session/config，不发生第二次 secret 复制或进程环境继承。Agent MCP client 继续 `trust_env=False`，管理 HTTP 和 MCP 请求不允许凭据随重定向转发到其他地址。

Tauri 需在 `build.rs` 和 permissions/capabilities 中显式限定新增 commands 到主窗口；保留 window permissions，不授权页面执行任意 shell 或任意文件读写。现有项目尚未完成这套自定义 command ACL，不能仅修改 capability JSON 就声称 Rust IPC 已受约束。[Tauri Capabilities](https://v2.tauri.app/security/capabilities/)

## 12. 错误、并发与恢复

| 情况                        | 期望结果                                                   |
| --------------------------- | ---------------------------------------------------------- |
| 重复点击安装/启动           | 同包串行、请求幂等，返回已有 operation，不生成两个进程     |
| 下载失败/取消/磁盘满        | 完整安装保持不变，清理本次 staging，可重试                 |
| 包 hash/平台/协议不兼容     | 安装失败且不执行归档内程序                                 |
| manifest/Host/Agent contract 不兼容 | 安装或 attachment fail closed，提示需要的产品版本          |
| active 文件被改写/缺失       | `installationTampered`；不启动，保留诊断并要求修复/重装    |
| 安装期间页面刷新            | 从 operation snapshot 恢复进度                             |
| 端口占用                    | 明确 `portInUse`，不接管外部服务                           |
| child 在 discovery 前退出   | process failure；不能收到迟到结果后变为 ready              |
| MCP protocol/discovery 超时 | connector attachment failure，与 RFEM domain error 分开    |
| runtime 工具与发布预览不符   | `capabilityDrift`；不注册任何该 connector 工具              |
| 一个插件断线                | 撤销该 connector；其他工具继续可用                         |
| Provider 进程意外退出        | 立即失效 lease；unfinished execution 变为 `unknown`，不自动重启或重放 |
| execution thread 失败或结果不确定 | 按 Provider journal 写入 `failed`/`unknown`；`unknown` 阻止新脚本，待人工核查 RFEM 后恢复 |
| 一个 skill 包损坏或冲突     | 禁用该 skill component；不执行其中内容，不清空其他能力     |
| skill 依赖的工具不可用      | 新 run 不加载该 skill，页面显示缺失条件                    |
| 策略提交响应丢失            | 查询 revision 确认，不盲目重复高风险放权                   |
| 更新失败                    | 旧版本文件和偏好保持可恢复；不重放旧工程调用               |
| 新配置 schema 不兼容         | 新版本保持 `needsConfiguration`，旧版本/config 可回滚       |
| 更新时 RFEM build 已变化     | 不启动新旧不兼容 variant，不自动回滚到错误 SDK mapping      |
| Agent/Host 重启或电脑睡眠   | 新世代同步、旧 lease 失效，重新确认状态                    |
| 第二个 OpenDesign 实例      | 用户安装目录锁保证只有一个管理 owner；第二实例不操作其进程 |
| 强制退出中断 RFEM 调用      | 显示外部结果未知，要求诊断后决定后续操作                   |

UI error 采用 owner/category/retryable/operation ID 等安全字段。Host、Agent、Provider 分别保存自身诊断；不把 traceback、完整 script、environment、token、模型内容或私有路径拼进 toast。

日志采用按 connector 分区的有界轮转策略，具体单文件大小、文件数和保留期在实现计划中冻结并由测试验证。P1 不自动上传 telemetry。用户主动“导出诊断”时，由 Tauri 生成脱敏归档，只包含 release/contract identity、安全状态、时间线、exit/error category 和已经过 redaction 的日志；不包含 API key、临时 bearer token、RFEM 工程内容、完整脚本、任意环境或原始本机路径。清理日志与卸载包分开，且不删除 Agent thread/checkpoint 中依法保留的执行记录。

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
| `apps/desktop/src-tauri/src/plugins/`                                        | typed release contract、trust/revocation、安装/更新 journal、状态、进程树、端口、Credential Manager secret adapter、启动匿名 pipe、诊断与 Agent HTTP adapter |
| `apps/desktop/src-tauri/Cargo.toml`、`Cargo.lock`                            | 安装/校验/归档/typed contract 依赖；Windows 增加经审计的 `keyring-core`、`windows-native-keyring-store` 和 secret-memory 支持并精确锁定       |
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
| `apps/backend/plugins/`                                                       | 全新建立插件项目父目录和共同说明；每包继续保持独立依赖、lock、环境与测试边界                                                               |
| `apps/backend/mcp-providers/dlubal-rfem/`                                    | 只作为待删除目录处理；不移动、不复制、不移植其中任何 source/test/config/fixture；新包验收后连同旧 project 文件完整删除                    |
| `apps/backend/mcp-providers/` 的其余说明与引用                               | 逐项判断是否仍有其他真实 owner；更新全仓引用后删除旧父目录，不把遗留 Provider 规则原样搬入新目录                                           |
| `apps/backend/api-server/`                                                   | 首版无插件代码、route、migration 或 lifecycle 变更                                                                                         |
| 新 `dlubal_rfem_mcp/__init__.py`、`__main__.py`、`managed_bootstrap.py`      | 在空 staging 中新建 RFEM-only 固定入口；`managed_bootstrap.py` 只拥有 Host startup envelope、受管端口、generation-scoped MCP token、RFEM-only/FastMCP 4 composition 与 runtime self-check |
| 新 `dlubal_rfem_mcp/core/{auth,config,logging_config,operation_control,product_execution,rate_limit,sandbox,server}.py`、`core/introspection/` | 本次重构完整参考所选官方最新源码的 shared core，在新代码树中按 FastMCP 4/MCP 2 与 managed Host contract 改写；P0 后由本仓库独立维护 |
| 新 `dlubal_rfem_mcp/rfem/{config,execution,model_binding,model_operations,results,session,state_fingerprint,tools}.py` | 本次重构完整参考所选官方最新源码的 `rfem/`；初版覆盖 8 个工具及完整 schema/description/annotation、限制、错误、thread/journal 与结果语义，随后由本仓库独立演进 |
| 新 `dlubal_rfem_mcp/rfem/session.py` 与 managed composition                  | 只接受 Host 启动 envelope 的直接 `api_key_value`；官方 INI/`--key-name`/环境 fallback 不进入 managed entry；execution thread 复用同一 generation 的 session/config |
| 首包 `pyproject.toml`、`uv.lock`                                             | 移除 FastMCP 3/MCP 1 约束；精确锁定 FastMCP 4、MCP 2、目标 `dlubal.api` 与该 variant 的最高可用依赖                                        |
| 首包 tests                                                                   | 本次初始化完整参考所选官方源码包的 RFEM/shared-core tests，不复制遗留本地测试；重构为新包自己的 tests，并增加 8-tool initial snapshot、FastMCP 4/MCP 2、真实 HTTP/auth/discovery/call、artifact 与 RFEM integration |
| 首包 packaging、build script、release metadata                               | 每个 RFEM build mapping 可重复构建独立 artifact；生成 schema versions、files manifest、SBOM/notices、provenance、签名和 tool/skill fingerprint |
| 首包 `ORIGIN.md`                                                             | 一次性记录本次参考的官方源码版本/digest、RFEM/shared-core 范围、排除项和初始化重构；不参与后续版本解析、构建或发布 Gate                    |
| 首包 compatibility evidence                                                  | 记录 RFEM build → SDK → `providerBuildId` → artifact 与实机 smoke；后续事实源是新包 source/config/test                                  |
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
- RFEM 首包固定为本仓库自有的 RFEM-only Provider；本次重构一次性完整参考启动实施时的 Dlubal 官方最新稳定源码，初始 8-tool/full-RFEM Gate 通过后转为新包自己的代码基线，不建立后续同步关系。遗留本地 Provider 只进入删除清单。Agent 与 Provider 分别锁定当前可用的 FastMCP 4/MCP 2 稳定线，不引入仓库 FastMCP 3 双栈或跨主版本回退。
- 首包采用自包含 one-folder：每个 artifact variant 内置私有 Python runtime 与匹配 RFEM exact build 的精确 `dlubal.api`，不依赖系统/RFEM Python，不修改 RFEM 安装目录；授权视为已确认产品前提。
- api-server 首版继续只拥有 Project/Workspace business vertical，不增加插件表、secret、进程管理或 MCP proxy。
- 允许版本化、签名的最小交付 metadata 和构建生成的预览；工具 schema 仍以 Provider typed source + MCP 为唯一权威，runtime fingerprint 必须与发布证明一致。
- `plugins` 是产品交付组织方式，Provider 是其中的运行角色，独立 Python project 边界保持不变。

对应更新根与各模块 AGENTS、目标架构、当前架构、Desktop/Tauri/Frontend/Provider 架构、`docs/governance.md`、文档地图、setup/testing。实现接通后才按证据更新 status 和 Changelog。本文不会把尚未批准的方案提前写成“已接受目标”或“已实现”。

### 13.2 目录迁移顺序

1. 记录当前 tracked/untracked 修改；保留用户源码、`.env` 和各自 `.venv`，不清理无关文件。
2. 只对遗留 `apps/backend/mcp-providers/dlubal-rfem` 和全仓做路径/引用清单，记录最终必须删除的 source、test、config、lock、fixture、文档链接与脚本入口；不从旧文件提取实现或测试要求。
3. 在空 staging 中从 PyPI metadata 解析 P0 启动时官方最新稳定 `dlubal-mcp` 源码包并验证 digest；以其完整 RFEM/shared-core/docs/tests 为开发蓝本，建立初始 8-tool contract snapshot 与 RSTAB/RSECTION 排除清单。此步骤只执行一次。
4. 为目标机器上的 RFEM exact build 建立 `dlubal.api`、`providerBuildId` 与 artifact variant 对应证据；没有官方 SDK 映射、可重复 resolver/build 和真实 smoke 计划时不制作 artifact。
5. 接受 ADR、更新规则/架构后，全新建立 `apps/backend/plugins/` 和 `dlubal-rfem/` project；在新代码树内完成 RFEM-only、FastMCP 4 和 Host-managed lifecycle 重构，并写一次性 `ORIGIN.md`。随后直接维护新代码，不保留 upstream sync script、patch queue 或源码镜像。
6. 按唯一 RFEM-only 方向，在首包自包含环境中按 FastMCP 4/MCP 2 public API 重建 MCP-facing composition；只排除 RSTAB/RSECTION 与旧 transport，不维护官方 unified 多产品 server，也不加入遗留本地 subprocess worker 路径。
7. 在 Agent 独立环境中启用 `langchain[mcp]`、锁定 FastMCP 4/MCP 2，重建 graph-factory integration，并删除旧 Agent package、source、tests、eval fixture 与 `.mcp.example.json`；同一提交不提供 runtime fallback。
8. 通过 Agent 与自包含 Provider 两个真实独立服务进程完成认证 Streamable HTTP discovery/call Gate；规范化后的 `tools/list` 必须与签名的初始 8-tool contract snapshot 完全一致。随后由该 artifact 内置的精确 SDK 在专用、可丢弃 RFEM 测试模型上逐项完成 8 个工具的真实调用和后置条件检查，再构建 RFEM build 专属签名 artifact 与 preview。
9. 新包全部 Gate 通过后，删除遗留 `apps/backend/mcp-providers/dlubal-rfem` 的 source、tests、project、lock 和环境入口；重新全仓扫描，证明没有 import、路径引用、打包输入或运行 fallback。各包开发环境从新 lock 重建，不移动旧 `.venv`。
10. 运行 Provider/Agent/Host 和文档检查；确认初始完整性矩阵、8-tool contract 和 RFEM 实机行为通过，且无 cross-project import、旧 adapter/FastMCP 3/MCP 1 runtime 引用、重复安装 owner、未签名包或与 variant 声明不一致的 SDK。此后新增代码按本仓库测试和架构治理。
11. 执行 `graphify update .` 更新导航图；图结果不替代 source/test。

## 14. 交付分期与验收

### 14.1 分期

| 阶段 | 结果 | 阶段门槛 |
| ---- | ---- | -------- |
| P0：一次性官方参考重构、完整 RFEM 初版与现代 MCP Gate | 启动实施时一次性以官方最新稳定源码完整建立新 RFEM-only 代码树，覆盖初始 8 个工具和必需 shared-core/RFEM/test 行为；同时重构到 FastMCP 4/MCP 2，建立 RFEM build → SDK → `providerBuildId` → artifact mapping，并删除旧 integration | 遗留 Provider 无代码/测试复用；自包含 runtime resolver/build 可复现；无 RSTAB/RSECTION；runtime `tools/list` 与初始签名 snapshot 严格一致；8 个工具通过 contract 测试及目标 RFEM 实机调用；P0 后独立维护且 api-server 不参与 |
| P1：完整首版插件 | `/plugins`、受信任 catalog、签名安装、手动 API key + Credential Manager、显式启停、启动前完整性、8 工具完整预览/默认启用/选择、Agent 调用、写入与脚本审批/恢复、执行状态、忙时停止和卸载 | Windows 原生 Tauri 端到端成功；无 key 时 fail closed；key 不进入 INI/文件/env/命令行/Agent；每个 run 经新 factory 发现全部 8 工具；read/write/calculate/script/execution 均有实机与后置条件证据；interrupt/resume、tamper/capability drift fail closed；无缩减模式、旧 adapter 或 `.mcp.json` runtime 引用 |
| P2：skills 组件 | 签名 manifest、内容预览、文本/资源验证、只读挂载、启停、digest re-consent、依赖条件、top-level/subagent target | 确定性测试证明新 run 按 activation 加载，禁用/冲突/损坏 fail closed，skill 不能扩大工具权限 |
| P3：发布与维护 | 完整 Desktop/Agent 打包、远程签名 catalog、key rotation/revocation、插件 staged update/activation/rollback、配置兼容、空间 GC、诊断导出 | 干净 Windows 用户环境安装/更新/回滚成功，无源码/系统 Python 假设，不修改 RFEM 安装，last-known-good 与审计边界正确 |

P1 可在现有开发态 Desktop/Agent 下验证真正的完整插件发布包安装，但不能据此宣布 OpenDesign 已具备终端用户生产安装能力。P3 是完整产品分发的独立交付门槛。P0/P1 都不允许临时使用工具子集通过 Gate。

### 14.2 必须覆盖的验收场景

1. `/` 与 `/plugins` 导航、折叠侧边栏、历史和新对话返回、Dialog 键盘焦点、窄屏/明暗主题；publisher/license/support 与受限外部链接正确展示。
2. Agent 启动失败时目录/安装/停止仍可用；页面刷新不触发进程启动，也不丢 operation。
3. P0 evidence 记录本次初始化所选官方稳定 `dlubal-mcp` sdist 的版本、文件名、registry digest、获取时间和采用/排除范围；新包从空 staging 生成，初始 contract snapshot 证明 8 个工具、必需 shared-core/RFEM 能力和对应测试没有遗漏。遗留本地 Provider 没有任何 source/test/config/fixture 被复制或用作行为依据；新包不包含 RSTAB/RSECTION，也不存在 unified 多产品 server 或隐式 fallback。P0 结束后不要求保留逐文件 mapping、官方差异清单或同步关系。
4. 单个/多个/升级后 RFEM exact build 检测、`RFEM build → dlubal.api → providerBuildId → artifact variant` 精确选择；SDK module 必须来自已签名的对应 artifact runtime，版本/ABI 不符、无 Dlubal SDK 兼容依据或无实机证据时拒绝。
5. 完整归档安装、取消、坏 catalog/artifact 签名、撤销 key/version、hash/长度不符、同版本内容替换、降级、平台/contract 不符、磁盘满、解包越界；目录已发布但安装记录未提交时崩溃后可恢复。
6. 安装后篡改、缺失、增加 executable 或替换 `dlubal.api` 在每次启动前被发现；SBOM/notices 与实际 artifact 内容一致。
7. 同一包双击启动只产生一个 Tauri-owned 主 Provider process tree；首版 `run_rfem_script` 使用 Provider 进程内 execution thread 与 journal，不产生第二个 Python process、端口或 worker protocol；第二个 App 实例不能成为第二管理 owner。
8. Provider 进程意外退出立即撤销 generation，journal 中 unfinished execution 变为 `unknown`；execution thread 的普通失败按首版 RFEM Provider contract 记录 `failed`/`unknown`，均不 crash-loop、不重放；显式重试只为可安全重试的启动阶段产生新 generation。
9. 端口冲突不连到伪造或外部 MCP；重分配后所有消费者使用确认过的新 revision。
10. 未认证 runtime 写入和未认证 MCP 调用均失败；URL userinfo、非 loopback、任意 command/headers/redirect 被拒绝。
11. P0 启动时只核对一次官方 stable release；Agent 与 RFEM Provider 的直接 MCP 依赖均为当时最新可用版本，任何较低选择都有 resolver/Gate 证据，不采用 pre-release/yanked 版本。新 Provider 以本次所选 `dlubal-mcp` sdist 完成首版 RFEM 行为和安全完整性验证，不继承其旧 framework pin；`dlubal-mcp` 不进入运行依赖，也不成为 P0 后发布或升级的检查对象。
12. Agent 环境可导入 `langchain.mcp`；旧 package、imports、middleware、file watcher、`.mcp.example.json` 和相应测试/eval fixture 均删除，未保留运行时 fallback。
13. RFEM Provider 环境只解析出 FastMCP 4/MCP SDK 2；FastMCP 3/MCP SDK 1 的 constraint、deprecated import、server path、test fixture 和 shim 均不存在。
14. Agent FastMCP 4 client 与自包含首包 FastMCP 4 server 完成真实双服务进程 Streamable HTTP/auth/discovery/call；Provider 用 artifact 内置的精确 SDK，在专用可丢弃模型上逐项完成 8 个 RFEM 工具的真实调用和后置条件检查。
15. 两个测试 Provider 同时接入且同名工具正确 namespaced；其中一个 discovery/call 失败不清空另一个；cache 不跨 generation/principal。
16. runtime tools 与签名 preview 完全一致时才接入；意外新增/删除或 schema/description/annotation 变化产生 `capabilityDrift` 并拒绝整个 connector。P0 后由本项目新增或变更的 RFEM 工具必须进入新版 RFEM Provider contract snapshot、签名发布并由用户安装后才出现；既有高风险免审授权按 digest 失效。
17. 首包恰好展示并发现由本次一次性官方参考初始化的 8 个 RFEM 工具，名称、完整 schema/description/annotation 与签名 snapshot 一致；离线预览明确首版来源；用户主动禁用的工具不会出现在新 run，并在旧 run 下一 call 被拦截；`read_rfem_results` 首版保留完整 contract，不采用缩减或替代实现。
18. policy revision 并发冲突、Agent 重启、Host 失联、lease 过期、系统睡眠后恢复。
19. MCP 运行中但 RFEM 未就绪、SDK 缺失或 modal/API port 阻塞时状态正确；`health_check`、application info、introspection、读取、写入、计算、脚本和 execution 查询分别按首版 RFEM Provider 前置条件与错误 contract 工作。
20. staged update 不热切运行 generation；激活按 drain → stop → verify → switch → start → attach，失败只在 RFEM build 仍兼容时回滚；配置 schema 不兼容进入 `needsConfiguration`；GC 保留 active + last-known-good。
21. P1 同时完成完整写入/审批验收：`write_rfem_model`、`calculate_rfem_model`、`run_rfem_script` 的接受、拒绝、刷新恢复、权限收紧、ask 与 auto/manual/skip 的真实组合、旧审批与新 schema 冲突、强停后不重放；drain/call 竞争不会放过新调用。审批失败只能阻止本次调用，不能让工具从发现结果消失。
22. P2 验证 skill 来源/正文预览、安装/启用/禁用/升级、只读 mount、非法文件、名称冲突、损坏 digest、内容改变后重新启用、工具依赖、top-level/subagent 继承和当前 run/新 run 差异。
23. 卸载不删除 RFEM/工程文件/线程；彻底删除配置清理 scoped secret、Agent 工具偏好和 skill activation。
24. Tauri exit 清理 owned tree，忙时正常关闭等待用户处理；普通 UI、IPC/event、轮转日志和用户导出的诊断包均无 secret、完整 script、模型内容、traceback 或原始本机路径；Provider child environment 不含 RFEM key 或 Host 管理 token，execution thread 不创建额外 environment。
25. 首次安装/更新离线失败不破坏当前版本；已安装插件离线可启动。安装、启停、诊断和真实 Agent 工具调用均不访问 api-server plugin route；聊天调用链为 Agent Server → Provider，不经过 Frontend/Tauri/API proxy。
26. 未配置 key 时不能启动；只允许插件页手动提交。官方 SDK 内部可读取/解析 INI 并反查名称，但 Host/UI 不导入、修改或删除它，也不将手动 key 写回。保存后 WebView 回读只有状态/revision，刷新和重启不需要重新输入。
27. Credential Manager 使用 Host 构造的唯一 target 与 `Local` persistence；并发保存、revision conflict、写入失败、凭据缺失、替换、验证成功、验证失败、撤销到前一 revision、停止后删除和卸载保留/清理选择都有确定性测试。
28. 进程检查证明 Dlubal key 不在 command line、environment、临时文件、普通 stdout/stderr、IPC response、Agent snapshot/checkpoint 或诊断归档；只有 Provider 在启动时从 Tauri 一次性匿名 pipe 接收正确 secret revision，进程内 execution thread 只复用 Provider session，MCP bearer token 与 Dlubal key 不相同。
29. 页面打开、保存和后台刷新不会发起 Dlubal API 请求；只有用户点击“验证 Dlubal 密钥”才调用固定 `get_rfem_application_info`，并正确区分或保守合并认证失败、订阅受限、RFEM 未运行、端口和版本错误。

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

版本刷新发生在上述 frozen 验证之前：实施者先按 2.4 更新直接依赖并重新生成 lock，保存 resolver/版本证据，再执行本节命令。还须新增签名包构建/解包/篡改/contract negotiation、初始 8-tool contract snapshot、FastMCP 4 client ↔ FastMCP 4 首包 server 的认证 MCP integration、双 Provider 隔离、graph factory teardown、plugin skill read-only mount 和真实 Tauri WebView smoke。每个 `RFEM exact build → dlubal.api → providerBuildId → artifact variant` mapping 必须另有由自包含 artifact runtime 执行的实机 Gate；其他 mapping 的成功不能代替。该 Gate 要在专用、可丢弃 RFEM 测试模型上逐项调用 `health_check`、`get_rfem_application_info`、`inspect_rfem_api`、`write_rfem_model`、`calculate_rfem_model`、`run_rfem_script`、`get_rfem_execution`、`read_rfem_results`，验证首版 RFEM Provider contract 与 RFEM 后置状态，并证明 `dlubal.api` 的实际 import path/version 属于已签名 artifact、与目标 RFEM build 匹配且运行时不依赖系统或 RFEM Python。浏览器 E2E 只能证明页面/adapter；`pnpm tauri build --no-bundle` 只能证明 build，不能证明安装器或 RFEM。已有公开资源 fixture 门禁不得用假资源掩盖。

本 Spec 属文档变更，交付时运行根目录 `pwsh -NoProfile -File scripts/check-docs.ps1`、文档门禁回归和本文 whitespace/链接检查；具体结果在本次交付说明中列出。

## 15. 后续迭代优先级

本稿已给出可讨论的默认值。下一轮应按以下顺序收敛；第一项未通过时，不开始页面和安装器实现：

1. **一次性参考官方最新源码建立 RFEM 自有代码树**：首包确定为本仓库自有的 RFEM-only Provider。P0 启动时在空 staging 中下载并校验当时最新的官方稳定 `dlubal-mcp` sdist，完整参考其中 RFEM 工具、必需 shared-core/RFEM 源码内容、schema/description/annotation、错误/限制、execution model 和测试，建立包含 8 个工具的首版实现。通过初始完整性 Gate 后，这套源码与测试直接成为新包自己的基线，不保留官方同步或后续对齐义务。遗留本地 Provider 只列入删除清单，许可已确认且不是本项 Gate。
2. **验证唯一自包含 variant 与现代 MCP**：选一个真实 RFEM exact build，把匹配的 `dlubal.api` 与完整 Provider 锁进同一私有 runtime；在 Agent/Provider 各自独立 lock 中接通 `langchain[mcp]`、FastMCP 4/MCP 2，完成干净机启动、认证、严格 8-tool discovery、全部工具实机调用、failure isolation 与 teardown，并删除旧 runtime discovery 和 3.x/1.x 路径。
3. **冻结发布与兼容 contract**：定义 manifest/Host/Agent/config schema version、签名与 key/revocation、files/SBOM/notices、完整 tool fingerprint；建立 RFEM exact build → `dlubal.api` exact version → `providerBuildId` → artifact variant 的实机 compatibility 表。
4. **验证管理边界**：在现有 Agent custom app 中验证 plugin runtime snapshot，并确认官方 Store API/授权能否让页面与 graph 使用同一 Store；实施 revision、租约、撤销、异常退出和 staged update，不创建第二个 Agent 服务，也不引入 api-server。
5. **原子交付完整首版**：同一 P1 完成页面、只允许手动输入的 Dlubal key、Windows Credential Manager、匿名 pipe、安装、启停、全部 8 工具默认启用/选择/调用、写入与脚本 interrupt/resume、execution 查询、忙时停止和卸载；不发布 INI 导入入口、只读版、三工具版或无脚本版。
6. **再增加 skills component**：P2 才交付经过内容预览和 digest re-consent 的只读 skill resource；skill 不能改变任何工具的启用状态、approval mode 或权限。

本文完成后继续作为活动 Spec 迭代；稳定决策进入 ADR/长期架构，已落地事实进入 status、setup/testing 和模块文档，再按仓库治理淘汰临时记录。
