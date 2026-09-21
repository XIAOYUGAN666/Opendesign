# Rhino MCP 插件完整集成设计

状态：书面 Spec，已获用户确认；确定性实现已落地，Production release 与真实 Rhino/Tauri acceptance 仍开放。当前能力以[状态页](../../status.md)中的代码、配置和最近测试证据为准；本 Spec 不代替实现验证。

日期：2026-09-18。职责范围：MCP Provider、Rhino 原生 Bridge、Tauri Core、Agent Server、Desktop Frontend、发布与验证。

## 1. 目标与范围

本设计在现有插件管理体系中增加第二个独立软件插件 `rhino`。它与 `dlubal-rfem` 并列，复用受信任插件 Host、Agent MCP discovery、工具偏好和审批能力，但拥有独立的源码、依赖锁、原生 Rhino 插件、发布包、安装状态、连接状态和测试。

首次实现以一次性取得的 RhinoMCP 完整源码为开发起点。转换完成后，本仓库中的代码成为唯一事实源；不保留上游镜像、远程、同步脚本、对照 checkout、来源说明文件或后续比较流程。

交付结果必须包含：

- Windows x64、Rhino 8 Desktop 和 Rhino 8 自带 Grasshopper 的完整连接。
- Tauri 对 Rhino 原生插件和 Python MCP Provider 的安装、更新、卸载、连接与生命周期管理。
- Agent Server 通过标准 MCP 发现和调用完整工具集。
- `/plugins` 中的 Rhino 安装、连接、工具和错误界面。
- 一次性源码转换 census 中的 70 个 MCP 工具、4 个 Resource、2 个 Prompt 和 69 个 Rhino/Grasshopper native routines；Bridge 可分派 command 由 `protocol.json` 与 command schemas 的 65 个名称构成。
- 确定性测试、真实 Tauri 验证与真实 Rhino 8 验收。

## 2. 明确的非目标

- 不安装、启动、关闭、重启或升级 Rhino 应用程序。
- 不绑定 Project、Workspace、`.3dm` 文件或任意产品工程文件。
- 不提供 Rhino 实例选择、多实例路由、实例列表或实例持久身份。
- 不创建独立 `/rhino` 页面；继续使用共享 `/plugins` 页面。
- 不让 Frontend、Agent Server 或 api-server 直接调用 RhinoCommon、Grasshopper API、Yak 或进程命令。
- 不让 Tauri 转发 MCP 工具调用或维护工具 schema。
- 不写 `.mcp.json` 或其他 MCP 配置文件。
- 不依赖 PyPI、`uvx`、公共 Yak 源或原源码仓库作为生产运行条件。
- 不把实验 Agent、模型评测 runner、历史结果或截图资产混入 Provider。
- 不在技术标识、代码目录、包名、事件、环境变量、storage key、artifact 名或协议 sentinel 中使用产品品牌。

## 3. 已确认的技术命名

| 对象 | 固定名称 |
| --- | --- |
| 插件 package ID | `rhino` |
| Agent connector ID | `rhino` |
| Python distribution | `rhino-mcp-provider` |
| Python import package | `rhino_mcp` |
| Python managed entry module | `rhino_mcp.managed_bootstrap` |
| C# assembly | `RhinoMcpBridge` |
| C# namespace | `RhinoMcpBridge` |
| Yak package | `rhino-mcp-bridge` |
| Tauri module | `plugins/rhino` |
| 首个内部 release version | `0.1.0` |
| 外层 release archive | `rhino-0.1.0-windows-x86_64.zip` |
| 控制管道协议名 | `rhino-mcp-control-v1` |

`OpenDesign` 只保留为产品、窗口、安装包和用户可见品牌，不进入上述技术命名。

## 4. 当前项目事实与需要修正的边界

当前插件 Host 已具备签名目录、归档校验、内容寻址安装、安装 journal、受管 Provider、Agent Host snapshot、generation、lease、MCP discovery、工具 digest、偏好与审批。现有实现仍在多处写死 `dlubal-rfem`：

- `apps/desktop/src-tauri/src/plugins/manager.rs` 的 list/get/start 路径只接受 RFEM。
- `apps/desktop/src-tauri/src/plugins/types.rs` 的 release contract 校验写死 RFEM package、variant 和 module。
- `apps/desktop/src-tauri/src/plugins/lifecycle.rs` 的启动 envelope 含 Dlubal credential 字段。
- `apps/desktop/src/components/plugins/plugin-detail.tsx` 和 `plugin-configuration.tsx` 直接呈现 RFEM 版本与 API key。

Rhino 接入不能复制第二套 Host，也不能把 Rhino 分支继续堆进 RFEM 条件判断。实施时必须提取 package-neutral Host，将 RFEM 与 Rhino 放入并列 owner 目录。Agent Server 现有标准 MCP discovery、generation、lease、tool catalog 和 permission profile 继续作为共享 contract，不建立 Rhino 专用 Agent runtime。

本设计细化 [ADR 0013](../../architecture/adr/0013-use-tauri-hosted-plugin-runtime.md)，不改变其 Frontend、Tauri、Agent、Provider 四方 ownership。

## 5. 总体架构

```text
Desktop Frontend
  └─ typed Tauri IPC：安装、更新、卸载、刷新、重试、状态
       └─ Tauri plugin Host
          ├─ 校验并安装签名的 rhino release
          ├─ 通过 Rhino 自带 Yak 安装/卸载 RhinoMcpBridge
          ├─ 监听 same-user named pipe
          ├─ 认证 RhinoMcpBridge 注册
          ├─ 启动并监督 rhino_mcp Provider
          └─ 向 Agent Server 发布连接 snapshot

Agent Server
  └─ authenticated Streamable HTTP MCP
       └─ rhino_mcp Provider
          └─ authenticated framed loopback TCP
               └─ RhinoMcpBridge
                  └─ Rhino UI thread → RhinoDoc.ActiveDoc / active GH document
```

正常工具数据不经过 Tauri。Tauri 只拥有安装、信任、连接控制、进程、端口、token、generation 和 attachment。Provider 拥有 MCP tool contract、参数/响应校验、Bridge client 与 Rhino 错误映射。Bridge 拥有 RhinoCommon/Grasshopper 调用、UI-thread dispatch、undo、perception 和原生错误。

## 6. Provider 源码结构

用户已明确要求删除中间 `provider/` 和 `src/` 层级。Python 包采用官方支持的 flat layout，直接位于插件项目根部。由于同一根目录还包含 `native`、`contracts`、`scripts` 和 `tests`，`pyproject.toml` 必须显式只发现 `rhino_mcp*`，不得依赖宽泛自动扫描。

```text
apps/backend/plugins/
├─ dlubal-rfem/
└─ rhino/
   ├─ pyproject.toml
   ├─ uv.lock
   ├─ rhino_mcp/
   │  ├─ __init__.py
   │  ├─ managed_bootstrap.py
   │  ├─ server.py
   │  ├─ bridge.py
   │  ├─ validation.py
   │  ├─ guidance.py
   │  ├─ tools/
   │  ├─ prompts/
   │  ├─ guides/
   │  └─ static/
   ├─ native/
   │  ├─ RhinoMcpBridge.sln
   │  ├─ RhinoMcpBridge.csproj
   │  ├─ RhinoMcpBridgePlugin.cs
   │  ├─ BridgeController.cs
   │  ├─ BridgeServer.cs
   │  ├─ RequestContext.cs
   │  ├─ McpCommandAttribute.cs
   │  ├─ Functions/
   │  ├─ Serializers/
   │  ├─ Properties/
   │  ├─ EmbeddedResources/
   │  └─ package/
   │     └─ manifest.yml
   ├─ contracts/
   │  ├─ protocol.json
   │  ├─ common/
   │  ├─ commands/
   │  └─ responses/
   ├─ packaging/
   ├─ scripts/
   └─ tests/
      ├─ provider/
      ├─ contracts/
      ├─ native/
      ├─ integration/
      ├─ acceptance/
      └─ fixtures/
```

`rhino_mcp/guides/` 是 guidance 的唯一源码位置，不建立第二份根级 `guidance/`。它作为 Python package data 进入 wheel/self-contained runtime，并由 `importlib.resources` 读取。

flat layout 是 PyPA 和 setuptools 明确定义的受支持布局。为避免把根级辅助目录误打入 wheel，配置采用以下约束：

```toml
[tool.setuptools.packages.find]
where = ["."]
include = ["rhino_mcp*"]
namespaces = false

[tool.setuptools.package-data]
rhino_mcp = ["guides/*.md"]
```

参考：[PyPA flat layout](https://packaging.python.org/en/latest/discussions/src-layout-vs-flat-layout/)、[setuptools package discovery](https://setuptools.pypa.io/en/stable/userguide/package_discovery.html)。

## 7. 一次性源码转换边界

### 7.1 转换基线

一次性审计确认原代码包含：

| 内容 | 数量 |
| --- | ---: |
| MCP tools | 70 |
| MCP resources | 4 |
| MCP prompts | 2 |
| Python tool modules | 41 |
| C# native routines（历史 census） | 69 |
| Bridge command dispatch handlers | 65 |
| command schemas | 65 |
| response schemas | 17 |
| Provider tests | 14 |

这些数量是首次转换的最低验收基线。后续可以由本项目新增或重构能力，但首次落盘不得无说明地减少任何工具、Resource、Prompt 或原生处理器。

### 7.2 完整保留并内部化

- 全部 Python tool modules，包括 Rhino 建模、对象属性、分析、测量、视口、曲线、高级几何、选择、undo/redo 和完整 `gh_*` 工具。
- 全部 Prompt、Resource、六份建模 guidance 和 RhinoScript 静态函数资料。
- capability discovery、version/capability gate、dry-run、perception `_delta`/`_health`、undo record、Grasshopper batch 操作和错误包装语义。
- 全部长帧协议规则：4-byte big-endian length、UTF-8 JSON、64 MiB 上限。
- 全部 command/common/response JSON Schema 和 protocol contract。
- 全部生产 Rhino/Grasshopper Functions、reflection registry、serializer 和 helper。
- Provider 单元测试、schema 测试和已有回归断言。

### 7.3 必须改造

- 所有 `rhinomcp` Python import 改为 `rhino_mcp`；distribution 改为 `rhino-mcp-provider`。
- Python 入口从公开 CLI/stdio 改为 Tauri 独占的 `rhino_mcp.managed_bootstrap`。
- 固定 `127.0.0.1:1999` 改为 Bridge 的 loopback ephemeral port。
- Provider 的 MCP transport 改为带 generation bearer 的 Streamable HTTP。
- Provider→Bridge 增加独立 token，第一条协议消息必须认证。
- schema 路径由受管启动 envelope 精确提供；不向上遍历目录猜测，不从环境变量读取。
- validation 在已声明 contract 上严格执行。缺失 contract 不再静默跳过；构建期 completeness gate 必须覆盖全部 Bridge commands。
- C# namespace、assembly、class、manifest 和 package name 改为本设计中的固定名称。
- 为本插件生成一个新的永久稳定 GUID，避免与任何已安装的其他插件身份冲突；生成后作为插件身份固定，不随版本变化。Rhino 官方将项目 UUID 定义为跨版本唯一身份：[Rhino Project ID](https://developer.rhino3d.com/guides/scripting/projects-create/)。
- 所有原生 handler 使用 `RequestContext`，不再自行反复读取 `RhinoDoc.ActiveDoc`。
- 所有原提示文字、错误恢复建议和日志中对手动 `mcpstart`、公开包管理或原发布流程的引用改为本产品真实行为。

### 7.4 不进入新源码树

- 手动连接命令 `mcpstart`、`mcpstop`。
- 生产 Rhino 命令 `mcptest`、`mcpversion`。测试语义迁入测试项目；版本通过注册握手和诊断状态提供。
- `install.sh`、IDE `launchSettings.json` 和直接复制插件文件的开发安装路径。
- 原仓库 CI、发布 workflow、README、CHANGELOG、演示聊天、截图、Logo、历史报告和发布 metadata。
- 实验 Agent、模型 Provider、builder、repair runner、历史 patch、运行结果、held-out 管理和评测编排。
- 旧的无帧 JSON 兼容分支。
- 公开 PyPI/`uvx` entry point、公开 Yak 发布依赖和远程连接开关。
- 来源对照文件、`ORIGIN.md`、原仓库 remote、同步命令或更新检查。

实验目录中的几何任务、Grasshopper fixture 和确定性断言只有在能验证生产 tool contract 时才转写为 `tests/acceptance/`。它们不以 `experiments/` 原结构进入 Provider，也不携带 Agent orchestration。

## 8. RhinoMcpBridge 生命周期

### 8.1 Rhino 官方加载点

`RhinoMcpBridgePlugin` 覆盖 `LoadTime` 并返回 `PlugInLoadTime.AtStartup`。Rhino 官方将其定义为“Rhino 启动时加载”；废弃的 `LoadAtStartup` 不使用。[Rhino PlugInLoadTime](https://developer.rhino3d.com/api/RhinoCommon/html/T_Rhino_PlugIns_PlugInLoadTime.htm)

`OnLoad` 只启动后台控制连接，不阻塞 Rhino UI，不启动 Python，不启动 Desktop，也不弹出连接窗口。`OnShutdown` 关闭控制管道、Bridge listener 和当前 Provider socket。

控制管道断开时，Bridge 立即使当前 token 失效并关闭 TCP listener，然后回到后台等待 Tauri；Rhino 本身继续运行。

### 8.2 控制管道

Tauri 创建固定职责名 `rhino-mcp-control-v1` 的 Windows named pipe。C# Bridge 在 Rhino 启动后后台连接；若 Desktop 尚未运行，则以有界退避继续等待，不把正常等待记录为错误。

管道使用 `.NET PipeOptions.CurrentUserOnly`。Tauri 通过操作系统 pipe client identity 获取真实客户端 PID，不信任注册 payload 自报 PID，并验证：

- 客户端进程属于当前用户；
- image 对应受支持的 Rhino 8 安装；
- Rhino major、Bridge SemVer、Bridge contract 和插件 GUID 与当前 release 相容。

注册成功后，Tauri 通过管道发送一次性的 Bridge generation/token。token 不进入文件、参数、环境、URL、日志或诊断。

参考：[PipeOptions.CurrentUserOnly](https://learn.microsoft.com/en-us/dotnet/api/system.io.pipes.pipeoptions)。

### 8.3 Bridge listener

Bridge 只绑定 `127.0.0.1`，端口参数为 `0`，由 Windows 分配 ephemeral port。分配完成后通过控制管道回报端口和 capability digest。[TcpListener port 0](https://learn.microsoft.com/en-us/dotnet/api/system.net.sockets.tcplistener.-ctor)

Bridge 只接受长度前缀协议。连接建立后的第一帧必须携带正确的 generation 和 Bridge token；失败立即关闭，不执行命令。认证后同一 generation 只保留一个 Provider connection。

本产品只建模一个 Rhino connection。没有实例 ID、实例选择器、实例列表、路由规则或第二连接 UI；额外注册不会替换已认证连接。

### 8.4 UI-thread 与文档语义

每个调用在 `RhinoApp.InvokeOnUiThread` 进入时一次性捕获：

- `RhinoDoc.ActiveDoc`；
- 对 Grasshopper 工具而言，当时的 active Grasshopper document/canvas。

捕获结果组成不可替换的 `RequestContext`，同一调用的 handler、undo、perception、serializer、tolerance 和 postcondition 都使用该上下文。调用过程中用户切换文档不改变正在执行的目标；切换只影响下一次调用。

没有 Project、`.3dm` 路径或文档 ID 绑定。没有 active document 时，依赖文档的工具返回 typed `noActiveDocument` Rhino 错误；连接 generation 不因此改变。

## 9. Python MCP Provider

### 9.1 独立项目

`apps/backend/plugins/rhino` 是独立 Python 3.12.10 项目，拥有自己的 `pyproject.toml`、`uv.lock`、测试依赖与构建脚本。它不能 import Agent Server、api-server、`dlubal-rfem` 或 Tauri 源码。

Provider 使用官方 MCP Python SDK 2.x 的 Streamable HTTP server contract；生产运行不公开 console script。Tauri 使用私有 runtime 的固定解释器和：

```text
python.exe -m rhino_mcp.managed_bootstrap
```

启动配置通过一次性 bounded stdin envelope 发送。配置至少包含 schema version、release/build identity、MCP bind、MCP bearer、Bridge endpoint、Bridge token、Bridge generation、contract root 和安全 timeout。未知字段、未知主版本、非 loopback 地址或 release mismatch 全部 fail closed。

### 9.2 两个独立认证边界

| 边界 | credential | owner |
| --- | --- | --- |
| Agent → Provider | MCP generation bearer | Tauri 生成并只发布给 Agent/Provider |
| Provider → Bridge | Bridge generation token | Tauri 生成并只通过 stdin/pipe 传递 |

两个 token 不相同、不可互换、只在当前 generation 有效。Bridge 或 Provider 断开后立即清除。

### 9.3 工具与 contract

- 首次转换注册全部 70 个 tools、4 个 resources 和 2 个 prompts。
- 工具 schema、description 和 annotations 由 Provider 的实际注册内容产生。
- Tauri signed release 只保存实际 discovery catalog 的 digest，不保存第二份手写 tool schema。
- Agent attachment 前执行真实 `tools/list`；digest 或 annotation completeness 不匹配时返回 `toolCatalogMismatch`。
- 65 个原 command schema、17 个 response schema、common definitions 与 protocol schema 全部保留；实施时补齐 Bridge command coverage，禁止“找不到 schema 就跳过”。
- Provider pre-flight 验证 command，post-flight 验证 result。schema infrastructure 故障与 Rhino 返回 contract violation 保持不同错误。

### 9.4 工具策略

所有工具都保留并注册，但 Agent preference 默认值分级：

- read-only 工具：默认 enabled，并按当前 permission profile 自动允许。
- 普通 Rhino/Grasshopper mutation：默认 enabled，继续经过 Ask/Auto/Full 的 action-bound approval policy。
- 以下三项保留但默认 disabled：
  - `run_command`
  - `execute_rhinoscript_python_code`
  - `execute_rhinocommon_csharp_code`

用户必须在插件页显式启用这三项；启用不绕过 permission profile、approval 或 execution gate。

MCP 标准 annotations 与 C# `McpCommandAttribute` 的 read-only/mutation 信息在构建时交叉检查。缺失、矛盾或风险降级时 fail closed。

### 9.5 调用不重放

任何已发送到 Bridge、但因 timeout、socket drop、Provider crash 或 Rhino 退出而无法确定结果的调用都返回 `resultUnknown`。Provider、Tauri 和 Agent 都不得自动重放，包括 read-only 调用。恢复后的下一次用户/Agent 调用是新请求，不沿用旧 request ID。

## 10. Tauri 模块结构与职责

目标结构：

```text
apps/desktop/src-tauri/src/plugins/
├─ host/
│  ├─ mod.rs
│  ├─ agent_connection.rs
│  ├─ catalog.rs
│  ├─ download.rs
│  ├─ installer.rs
│  ├─ process.rs
│  ├─ trust.rs
│  └─ types.rs
├─ dlubal_rfem/
│  ├─ mod.rs
│  ├─ lifecycle.rs
│  ├─ secrets.rs
│  └─ software.rs
├─ rhino/
│  ├─ mod.rs
│  ├─ bridge_control.rs
│  ├─ lifecycle.rs
│  ├─ software.rs
│  ├─ state.rs
│  └─ yak.rs
├─ commands.rs
├─ manager.rs
└─ mod.rs
```

`host/` 只保存两种插件共享且真正 package-neutral 的能力：signed catalog/release、下载校验、archive 安全、immutable installation、Provider process primitives、Agent snapshot 和公共 DTO。RFEM credential、RFEM software mapping、Rhino Yak、Rhino pipe 和各自 lifecycle 不进入共享层。

根 `manager.rs` 是 package registry/aggregator，根据已注册 package handler 分派窄操作，不包含 Rhino 或 RFEM 的业务判断链。`commands.rs` 继续作为薄 Tauri IPC adapter，不暴露通用 shell、process、filesystem 或 HTTP API。

## 11. Rhino 检测与 Yak 安装

### 11.1 软件检测

第一版仅支持 Windows x64 Rhino 8 Desktop。Tauri 解析已安装 Rhino 8 和随附 `System\Yak.exe`，校验实际 executable、major version 和支持范围。其他 Rhino major、macOS、Windows ARM64 或缺失 Yak 均 fail closed，不尝试兼容猜测。

检测只用于安装兼容性和 Bridge 注册验证；它不启动 Rhino。

### 11.2 安装、更新与卸载

Tauri 直接调用已验证的固定 `Yak.exe` 和固定参数，不经过通用 shell：

```text
yak install <absolute-local-yak-path>
yak list
yak uninstall rhino-mcp-bridge
```

不执行 Yak login、search、push，不配置公共源，也不直接修改 Yak 管理目录。Rhino 官方明确支持从本地 `.yak` 路径安装，并规定新安装/卸载在下次启动 Rhino 时生效：[Yak CLI](https://developer.rhino3d.com/guides/yak/yak-cli-reference/)、[Installing and Managing Packages](https://developer.rhino3d.com/guides/yak/installing-and-managing-packages/)。

安装 journal 的 Rhino native phase 固定为：

```text
verified → nativeInstalling → nativeInstalled → committed
```

恢复规则：

- journal 期待的 exact Yak version 已由 `yak list` 确认：完成 commit；
- exact version 不存在：放弃本次 staging，继续保留旧 release；
- installed state 与 journal/release 冲突：进入 `repairRequired`，不启动 Provider。

安装或更新成功只进入 `activationPending`。用户自行重新启动 Rhino，新的 Bridge 完成认证握手后才进入 `installed/ready`。Tauri 不提供“启动 Rhino”按钮。

更新先完成 outer release 的签名校验、下载和归档验证；执行 Yak 文件变更前，Tauri 先禁止新的 Agent admission，通过 bounded drain 等待已有调用，提交不含 Rhino connector 的当前 Host snapshot，停止并回收旧 Provider，再使旧 Bridge generation/token 失效。只有该本地会话屏障完成后才执行精确 Yak 更新；Yak exact version 核实成功后才提交新的 outer release。会话屏障超时或 Agent snapshot 无法确认时，更新在 Yak 变更前失败。bounded drain 后仍未完成的已派发调用不得重放，并按 `resultUnknown` 处理。仍驻留在 Rhino 内存中的旧 Bridge 因 release/generation 不匹配而不能启动 Provider 或重新 attach；新版本只在用户自行重启 Rhino 后激活。

卸载执行同一会话屏障：禁止新的 Agent admission、bounded drain、确认已发布移除 connector 的当前 Host snapshot、停止 Provider、使旧 Bridge generation/token 失效，然后执行 Yak uninstall 并移除 outer record。Agent 未配置且没有运行 session 时可直接执行；已配置但无法确认 Host snapshot 时 fail closed。若 Rhino 仍开着，UI 明确提示用户自行重启 Rhino 才能完成 unload；Tauri 不关闭 Rhino。

## 12. 发布物与版本

Provider 与 Yak package 是同一个原子 release，首次均为 SemVer `0.1.0`。Provider、Bridge、Yak manifest、outer manifest、tool catalog 和 contract compatibility 必须一致。

```text
rhino-0.1.0-windows-x86_64.zip
├─ manifest.json
├─ runtime/python/
├─ rhino_mcp/
├─ native/
│  └─ rhino-mcp-bridge-0.1.0-rh8-win.yak
│     ├─ manifest.yml
│     ├─ net48/
│     │  ├─ RhinoMcpBridge.rhp
│     │  └─ required sibling assemblies
│     └─ net8.0/
│        ├─ RhinoMcpBridge.rhp
│        └─ required sibling assemblies
├─ contracts/
├─ SBOM
└─ file-manifest.json
```

Yak `manifest.yml` 位于包根，TFM 输出位于对应目录；这符合 Rhino 官方 multi-target package 结构。[Yak package anatomy](https://developer.rhino3d.com/en/guides/yak/the-anatomy-of-a-package/)

Bridge 同时构建 `net48;net8.0`，程序集名称在两个 TFM 下保持 `RhinoMcpBridge`。遵循 McNeel 当前 Rhino 8 Windows 插件迁移指南的推荐矩阵：.NET 8 用于 Rhino 8 默认 .NET Core runtime，`net48` 用于 Windows 上的 .NET Framework fallback；后者在 Rhino 9 已弃用，Rhino 9 不在本次兼容目标内。Yak `manifest.yml` 保持包根目录，两个 `.rhp`/依赖分别置于 `net48/` 与 `net8.0/`：[Moving to .NET Core](https://developer.rhino3d.com/guides/rhinocommon/moving-to-dotnet-core/)、[The Anatomy of a Package](https://developer.rhino3d.com/en/guides/yak/the-anatomy-of-a-package/)、[Creating a Multi-targeted Rhino Plug-In Package](https://developer.rhino3d.com/en/guides/yak/creating-a-multi-targeted-rhino-plugin-package/)。

外层 release 验证至少包括：publisher signature、archive byte length、SHA-256、safe extraction、file manifest、SBOM digest、Provider build ID、Bridge/Yak digest、contract digest 和真实 MCP tool catalog digest。任何一项失败都不调用 Yak、不启动 Provider、不替换 active release。

## 13. 单连接状态模型

### 13.1 四个独立事实

```text
softwareState:
  notDetected | compatible | unsupported

installationState:
  notInstalled | activationPending | installed | repairRequired

connectionState:
  waitingForRhino | connecting | connected | reconnecting | error

attachmentState:
  detached | discovering | attached | error
```

`ready` 是派生状态，只在以下条件同时满足时为 true：

- Rhino 8 compatible；
- exact native version installed 且不等待激活；
- Bridge authenticated/connected；
- Provider process ready；
- Agent discovery/attachment successful；
- tool catalog digest 一致。

正常链路：

```text
waitingForRhino
  → connecting
  → startingProvider
  → discoveringTools
  → ready
```

`waitingForRhino` 和 `activationPending` 是正常状态，不显示为错误。

### 13.2 断开与恢复

- Rhino/Bridge 消失：先撤销 Agent attachment，再停止 Provider、清除 token，回到 `waitingForRhino`。
- Desktop 退出：停止 Provider 和 pipe owner，但不关闭 Rhino。
- Agent Server 重启：Bridge 与健康 Provider 可保留；Tauri 向新 Agent lifecycle 重新发布当前 generation snapshot。
- Provider crash：撤销 Agent tools，为同一已认证 Bridge 创建新 generation，并自动重启一次。该 generation 再次失败后进入 `providerExited`，等待用户显式 retry。
- 更新/卸载后的旧 Bridge：即使还在 Rhino 内存中，也不能取得新 token 或重新 attach。
- 不确定的 in-flight call：返回 `resultUnknown`，不重放。

### 13.3 公共错误类别

Frontend 只接收以下安全类别及可操作说明：

- `unsupportedRhinoVersion`
- `yakUnavailable`
- `nativePackageFailed`
- `bridgeRejected`
- `bridgeIncompatible`
- `providerStartFailed`
- `providerExited`
- `attachmentRejected`
- `toolCatalogMismatch`
- `resultUnknown`

原始命令、token、PID、环境值、canonical local path、stack trace 和 tool payload 不进入 IPC error 或 diagnostics。

## 14. Agent Server 接入

Agent Server 继续使用现有 plugin runtime：Host snapshot、generation、lease、standard MCP discovery、catalog digest、tool preferences、permission profile、approval 和 execution admission。

Rhino 不新增 Agent 专用 transport，不 import `rhino_mcp`，不管理 Yak、Bridge 或 Provider process。Agent 只接收 Tauri 发布的：

- connector ID；
- authenticated MCP endpoint；
- current generation；
- release/build/contract identity；
- expected tool catalog digest；
- lease deadline。

工具可用性只来自实际 MCP `tools/list`，不来自 Tauri manifest preview。MCP specification 将 `tools/list` 定义为服务端工具发现接口：[MCP tools](https://modelcontextprotocol.io/specification/2026-07-28/server/tools)。

## 15. Desktop Frontend

### 15.1 目录

```text
apps/desktop/src/components/plugins/
├─ plugins-page.tsx
├─ plugin-card.tsx
├─ plugin-detail.tsx
├─ plugin-status.tsx
├─ plugin-tools.tsx
├─ dlubal-rfem/
│  ├─ detail.tsx
│  └─ credential-panel.tsx
└─ rhino/
   ├─ detail.tsx
   └─ connection-panel.tsx
```

共享 shell 负责 catalog card、安装操作、公共状态和 Agent tool list。两个子目录只渲染各自特有内容。Frontend 不通过 `packageId` 到处散落条件；generated Host contract 使用 plugin-specific discriminated detail DTO。

### 15.2 Rhino 详情内容

Rhino detail 显示：

- Rhino 8 compatibility；
- native package version、安装、更新、卸载和 restart-required 状态；
- Rhino connection 状态；
- Provider 状态；
- Agent attachment/discovery 状态；
- 实际发现的工具、enabled 状态和 permission behavior；
- 安全错误与恢复动作。

允许动作：安装、更新、卸载、刷新、显式 retry、修改工具偏好。

不显示：Dlubal credential、Provider 手动 start/stop、端口输入、Project/file selector、Rhino instance selector、`mcpstart`/`mcpstop` 指令或“启动 Rhino”按钮。

## 16. 安全策略

1. 所有网络 listener 只绑定 canonical IPv4 loopback。
2. Pipe 使用 current-user restriction，并由 Tauri 校验实际 client process identity。
3. Agent bearer 与 Bridge token 分离，并随 generation 轮换。
4. token 不进入文件、环境、参数、URL、日志、diagnostics、checkpoint 或 WebView。
5. Provider startup envelope 与 ready response 均有严格 schema 和 64 KiB 上限。
6. Bridge frame 有 64 MiB 上限、严格长度与 JSON 校验；不支持 legacy sniff/fallback。
7. Tauri 只执行固定 Yak executable、固定 subcommand 和受校验的本地 package path。
8. outer artifact 先完成签名、hash、manifest 和安全解包校验，之后才可运行 Yak 或 Python。
9. tool catalog 必须从真实 Provider discovery 产生并与签名 digest 匹配。
10. 三个任意命令/代码工具默认关闭，显式启用后仍经过 Agent permission/approval。
11. Rhino mutation 在 UI thread 执行并建立 undo record；dry-run 只允许明确声明支持的命令。
12. 不确定执行不自动重放。

## 17. 测试与验收

### 17.1 Provider 与 contract

从 `apps/backend/plugins/rhino` 运行：

```powershell
uv lock --check
uv sync --frozen --extra test --python 3.12.10
uv run --frozen --extra test python -m pytest -q
uv run --frozen --extra test ruff format --check rhino_mcp tests
uv run --frozen --extra test ruff check rhino_mcp tests
uv run --frozen --extra test mypy rhino_mcp
```

必须验证：

- flat-layout wheel 只包含 `rhino_mcp` 及其 package data；
- 70 tools、4 resources、2 prompts；
- 每个 MCP tool 的 schema、description 和 annotation 可发现；
- 65 protocol/schema-backed native command handlers 与 Bridge contract completeness；
- request/response schema 严格验证；
- framing、frame limit、auth-first、timeout、disconnect 和 `resultUnknown`；
- capability/version mismatch fail closed；
- guidance 和 RhinoScript resources 可从安装后的 wheel 读取；
- 三个高风险工具存在但默认 preference disabled；
- 无公开 CLI、固定 1999、remote host、manual start/stop 或原包 import。

### 17.2 Native Bridge

```powershell
dotnet build native/RhinoMcpBridge.sln -c Release
dotnet test native/RhinoMcpBridge.sln -c Release
```

必须分别构建 `net48` 与 `net8.0`，验证同一 assembly identity、稳定 GUID、AtStartup、pipe client、ephemeral loopback、token handshake、frame parser、dispatch registry、RequestContext、undo/perception 和 shutdown cleanup。

测试命令和 `TestAllFunctions`/`TestGrasshopperFunctions` 逻辑只能存在于 test target，不进入 release Yak。

### 17.3 Release/Yak

构建和验证脚本必须证明：

- outer archive 与 Yak 均为 `0.1.0`；
- Yak 根含 `manifest.yml`，并含 `net48`/`net8.0`；
- Yak 中没有 test command、dev profile、install script 或原发布 metadata；
- file manifest、SBOM、archive hash、Bridge digest、contract digest、tool catalog digest 全部一致；
- isolated Python runtime 可以启动 managed bootstrap；
- release 不依赖全局 Python、PyPI、`uvx` 或公共 Yak 源。

### 17.4 Agent Server

Agent tests 覆盖第二个 connector、并列 Host snapshot、generation/lease、70-tool discovery、catalog mismatch、preference defaults、三个高风险工具 opt-in、approval admission、drain、disconnect 和 Agent restart republish。

RFEM tests 必须继续通过，证明共享 Host 提取没有改变现有 `dlubal-rfem` 行为。

### 17.5 Tauri Core

```powershell
cd apps/desktop/src-tauri
cargo fmt --check
cargo clippy --all-targets -- -D warnings
cargo test
cargo check
```

测试覆盖 package-neutral Host dispatch、Rhino software/Yak detection、固定 command invocation、journal recovery、pipe process identity、Bridge registration、Provider start/stop、single connection、update/uninstall stale generation 和安全 IPC errors。

### 17.6 Desktop Frontend

```powershell
cd apps/desktop
pnpm run generate:plugin-contracts --check
pnpm run typecheck
pnpm test
pnpm run lint
pnpm run format:check
pnpm run build
pnpm run test:e2e
```

组件/E2E 覆盖 RFEM 与 Rhino 两张 card、plugin-specific detail、安装/activationPending/ready/repair/error 状态、无 Rhino launch/file/project/multi-instance 控件、真实 Agent tool list 和 preference 修改。

### 17.7 真实 Windows/Rhino 8 Gate

确定性测试、wheel、Yak 或打开端口都不能证明完整能力。发布前必须在真实 Tauri WebView 与真实 Rhino 8 中验证：

1. Tauri 从最终签名 archive 安装本地 Yak。
2. UI 进入 `activationPending`，且不会启动 Rhino。
3. 用户自行启动/重启 Rhino 后，Bridge AtStartup 自动注册。
4. Tauri 验证真实 Rhino PID/version/plugin contract，启动 Provider 并 attach Agent。
5. Agent 实际 `tools/list` 得到全部 70 tools 和匹配 digest；标准 MCP resource/template 与 prompt discovery 分别确认 4 个 Resource 注册和 2 个 Prompt 注册。
6. 在一次性空白 Rhino 文档中执行代表性 read-only、mutation、undo、perception、viewport 和 Grasshopper 工具，并验证真实几何/图状态。
7. 验证三个高风险工具默认不可用；显式启用后仍触发正确 permission/approval。
8. 切换 active document，证明当前调用保持原 RequestContext、下一调用使用新文档。
9. 关闭 Rhino，证明 Agent tools 先撤销、Provider 清理、Desktop 保持运行。
10. 再次启动 Rhino，证明自动恢复，无手动 Rhino command。
11. 关闭 Desktop，证明 Provider/pipe 清理但 Rhino 保持运行。
12. 验证 Provider crash 的一次自动重启和第二次失败后的显式 retry。
13. 验证 update/uninstall 后旧内存 Bridge 不能重新 attach，UI 提示用户自行重启 Rhino。
14. 验证日志、IPC、diagnostics 和进程参数中没有 bearer、Bridge token 或不必要路径。

失败或跳过的真实检查必须逐项记录，不能由 unit test、fixture、HTTP readiness 或 Rhino 命令返回 success 推断通过。

## 18. 文档与状态更新

实施改变 runtime boundary、插件 package、用户可见行为和验证方式，因此代码交付时同步更新：

- `apps/backend/plugins/docs/architecture.md`
- `apps/desktop/docs/architecture.md`
- `apps/desktop/docs/tauri-engineering.md`
- `apps/desktop/docs/frontend-engineering.md`
- `docs/architecture/overview.md`
- `docs/status.md`
- `docs/development/setup.md`
- `docs/development/testing.md`
- 必要时新增 ADR，对 Rhino native Bridge/Yak lifecycle 的长期差异作出决策记录

Spec 和后续 Plan 是工作记录，不作为“已实现”证据。只有代码、configuration 和新近测试/真实验收能更新 current status。

## 19. 实施顺序约束

implementation plan 必须按可独立验证的 owner 划分，至少遵循以下依赖顺序：

1. 固化转换清单、flat layout 与 contract completeness tests。
2. 转换 Python tool/resource/prompt/guidance/contracts，保持核心行为。
3. 转换并多目标构建 RhinoMcpBridge，完成 RequestContext 与 authenticated framing。
4. 构建自包含 Provider + Yak 原子 release。
5. 把现有 Tauri plugin code 提取为 `host/`、`dlubal_rfem/`、`rhino/`，保持 RFEM 回归。
6. 接通 pipe、Provider lifecycle、Agent snapshot 和真实 discovery。
7. 扩展 generated IPC contract 与 `/plugins` UI。
8. 完成 deterministic matrix。
9. 完成真实 Tauri/Rhino 8 Gate。
10. 以真实证据更新长期 architecture/status/docs。

每个实施任务遵循测试先行；不允许先复制全部源码再以“以后补测试”收尾。

## 20. 完成定义

只有以下条件全部满足，才能把 Rhino MCP 标为已完成：

- 目标源码只存在于 `apps/backend/plugins/rhino`，Python import 根是直接的 `rhino_mcp/`。
- `apps/backend/plugins/rhino` 下没有 `provider/` 或 `src/`；也没有上游 checkout、对照目录、来源文件或同步路径。
- 70 tools、4 resources、2 prompts、69 native routines 的历史 census 与 65 个 schema-backed Bridge handlers 均有自动化证据。
- Provider/Bridge/Tauri/Agent/Frontend owner 与 transport 符合本 Spec。
- Tauri 能安装、更新、卸载并控制连接，但没有启动或关闭 Rhino 的能力。
- 无 Project/file binding、无多实例产品功能、无固定 1999 端口、无手动 Rhino MCP command。
- 两个 token 边界、signed release、Yak journal、strict contracts 和 no-replay 规则通过测试。
- RFEM 现有行为和质量门禁未回归。
- 真实 Tauri WebView 与真实 Rhino 8 验收完成，并明确记录外部限制。
- 长期架构、状态、setup 和 testing 文档与实际实现一致。

## 21. 被拒绝的方案

- `rhino/provider/src/rhino_mcp`：层级不符合已确认目录，拒绝。
- 把 Rhino 工具并入 `dlubal-rfem`：破坏独立 Provider/package 边界，拒绝。
- 让 Tauri 代理每次工具调用：增加私有数据面和 tool schema owner，拒绝。
- 由 Desktop 启动 Rhino：超出产品职责，拒绝。
- 固定端口和无认证 loopback：冲突和安全边界不足，拒绝。
- 手动 `mcpstart`/`mcpstop`：与受管生命周期冲突，拒绝。
- Project、`.3dm` 或 instance binding：与 active document 模型冲突，拒绝。
- 支持多个 Rhino 实例：不属于当前产品需求，拒绝。
- 保留 legacy unframed transport：原子 release 不需要兼容旧 client，拒绝。
- 复制全部 experiments：混入 Agent orchestration、历史结果和错误 owner，拒绝。
- 保留上游 remote/对照/同步：与一次性内部化要求冲突，拒绝。
