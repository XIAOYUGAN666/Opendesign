# 复刻 Codex 的本地插件运行系统

状态：待评审；设计未实现。上游参照：`openai/codex@e58bf8f5233b51e7cd1679d947e3028c1ed91b06`。

## 目标与边界

复刻的是 Codex 的**整个本地插件子系统**：发现、安装、版本缓存、配置、Skills 加载、MCP 启动和发现、更新、卸载。OpenDesign 不运行 Codex CLI 或 Codex App Server，不引入第二套 Agent，也不沿用旧 OpenDesign 插件运行协议。保留 OpenDesign 自己的会话和工程执行；它们接收新插件子系统产出的技能和标准 MCP 工具。

首版只运行本地插件。新的工程软件由插件包提供适配程序、MCP Server、依赖和配置说明。OpenDesign 主程序只有一个插件加载器、一个标准 MCP 客户端接入口。给正式市场增加一个合规包时，主程序无需加厂商代码、名单、IPC、Agent 路由或发新版本。目标软件、许可证或软件内扩展仍按该软件要求准备。

不移植上游云目录、Apps/OAuth、远程 MCP、hooks、npm/Git 下载安装和项目配置自动启用。本地目录来自 OpenDesign 的正式签名发行；不读取旧格式或 Codex 用户目录。使用标准 portable 插件格式；禁止新建私有启动协议来替代已有的标准 MCP 传输。

## Codex 实际怎么用、源码怎么跑

**用户的操作：**打开插件目录（CLI 中用 `/plugins`），从市场选择插件并安装，按需完成软件或服务配置，再在新对话中使用。关闭插件只改启用状态，插件仍在本机；卸载是另一个动作。开发者把 Skills 和 MCP Server 声明放入同一个包，再由市场索引发现该包。参考 [OpenAI 安装与使用说明](https://developers.openai.com/learn/developers-codex-plugin)及[插件打包与本地市场](https://developers.openai.com/plugins/build/plugins)。

| 阶段 | Codex 源码与行为 | OpenDesign 的对应行为 |
| --- | --- | --- |
| 发现 | 市场索引描述可安装项；包以 `name@marketplace` 标识。 | 沿用市场索引与包身份。目录显示可安装、已安装和启用三类事实。打开加号菜单读现有列表，不触发市场刷新。 |
| 安装、更新、卸载 | [PluginStore](https://github.com/openai/codex/blob/e58bf8f5233b51e7cd1679d947e3028c1ed91b06/codex-rs/core-plugins/src/store.rs#L304-L340) 把来源文件复制到 `plugins/cache/<marketplace>/<plugin>/<version>/`，原子安装；[安装流程](https://github.com/openai/codex/blob/e58bf8f5233b51e7cd1679d947e3028c1ed91b06/codex-rs/core-plugins/src/manager.rs) 提交制品后写入 `enabled = true`。[当前安装解析](https://github.com/openai/codex/blob/e58bf8f5233b51e7cd1679d947e3028c1ed91b06/codex-rs/core-plugins/src/store.rs#L150-L170) 选择本机版本。 | 首次明确安装正式签名包即启用；安装检查、暂存、提交当前版本和清理均在安装生命周期内。新版本可被新 Run 选择；旧 Run 引用的资源在安全释放前保留。 |
| 插件开关 | 用户偏好写入 `config.toml` 的 `plugins."<name>@<marketplace>".enabled`。[普通配置处理](https://github.com/openai/codex/blob/e58bf8f5233b51e7cd1679d947e3028c1ed91b06/codex-rs/app-server/src/request_processors/config_processor.rs#L161-L193) 保存配置并使插件、技能缓存失效；[批量接口与普通写入的后处理](https://github.com/openai/codex/blob/e58bf8f5233b51e7cd1679d947e3028c1ed91b06/codex-rs/app-server/src/request_processors/config_processor.rs#L255-L316) 区分写入和重载。 | 只保存一个配置变更并使解析结果失效，回执表示保存成功且新 Run 已可读到新值。无安装校验、日志重放、全量目录发布或 MCP 握手。 |
| Skill 开关 | [Skills 配置](https://github.com/openai/codex/blob/e58bf8f5233b51e7cd1679d947e3028c1ed91b06/codex-rs/config/src/skills_config.rs#L20-L29) 支持按路径或名称选择；[规则解析](https://github.com/openai/codex/blob/e58bf8f5233b51e7cd1679d947e3028c1ed91b06/codex-rs/config/src/skills_config.rs#L103-L134) 计算停用项。 | 只写单个 Skill 的选择。UI 用来源和稳定相对路径区分同名技能；Agent 内部解析真实路径，不把绝对路径送给 UI。停用不删除技能或改变该插件其他能力。 |
| 加载 | [Loader](https://github.com/openai/codex/blob/e58bf8f5233b51e7cd1679d947e3028c1ed91b06/codex-rs/core-plugins/src/loader.rs#L848-L1005) 解析配置和当前安装副本；禁用项在读取能力前返回。启用项读取 manifest、Skills 与 MCP 声明。[MCP 配置解析](https://github.com/openai/codex/blob/e58bf8f5233b51e7cd1679d947e3028c1ed91b06/codex-rs/core-plugins/src/loader.rs#L1564-L1720) 将声明转为通用 MCP 配置。 | 复刻同样的加载顺序。MCP Server 用标准 `initialize` / `tools/list` 自描述工具，Agent 不导入插件 Python/Rust 包，也不维护厂商工具 Schema。 |
| 正在运行的任务 | 配置写入与运行时重载分开；不能把普通回执理解成所有会话均已换配置。 | 清楚定义 OpenDesign 的行为：新逻辑 Run 用新配置；已开始或等待审批的 Run 持有原资源，硬撤销例外。 |

因此，**普通开关没有理由重读安装日志**。旧 OpenDesign 用安装日志兼作偏好存储，改一个布尔值也会读旧安装状态；新系统的安装记录与启用配置是两份数据。安装时检查包，启动时验证本次使用的可执行文件，切换时保存选择。三个动作有各自的触发条件。

### 用户点开关时，具体有什么变化

| 用户动作 | 下一次逻辑 Run | 本机安装 |
| --- | --- | --- |
| 在「连接器」关闭 RFEM 插件 | RFEM 工具和该插件随附的 Skills 都不可用。 | 包仍在；旧 Run 释放资源后可回收闲置 MCP 进程。 |
| 在「连接器」重新开启 RFEM 插件 | Agent 可以加载 RFEM 工具和仍启用的随附 Skills。首次连接若未完成，显示未就绪。 | 直接使用已装版本。 |
| 只在「Skills」关闭 `rfem-workflow` | 不再提供该 Skill 的工作步骤；RFEM 的 MCP 工具和其他已启用 Skills 不受影响。 | 包和 Skill 文件都保留。 |
| 卸载 RFEM 插件 | 不再提供插件能力。 | 安全结算后移除已安装版本和该安装的选择。 |

开关回执只确认「选择已保存，下一 Run 会遵守」。它不代表已连接 RFEM，也不等待插件进程退出。此处的 Run 生效点是 OpenDesign 要实现的明确约定；Codex 的普通配置写入与会话重载为不同操作。

## 推荐拓扑：让运行插件的一侧拥有整个子系统

Codex 由自己的 Agent 运行时管理市场、安装副本、配置、Skills 和 MCP。最接近的 OpenDesign 对应物是 **Agent Server 内部的本地插件子系统**。同一个 owner 读取安装副本、写启用配置、解析能力、建立标准 MCP 会话；不再把这些状态拆到 Tauri 后再同步。Tauri 仍负责桌面窗口、Agent 子进程的生死和原生安全输入；Business API 不参与插件运行。

| 角色 | 权威状态与接口 |
| --- | --- |
| Desktop Frontend | 展示安全目录、已安装版本、启用偏好、MCP/工程软件状态；经既有认证 Agent HTTP 通道发送窄意图。只传插件/技能身份和所需布尔值，不传命令、路径或环境。 |
| Agent Server 插件子系统 | 唯一拥有市场来源、版本缓存、当前安装、TOML 偏好、加载缓存和 MCP 会话。使用自己的私有目录；Tauri 和前端不打开它。 |
| Tauri Core | 启动、回收 Agent 子进程；按需提供原生技能导入和安全输入入口。若需传导入文件，使用受限意图传数据，不共享目录或凭据。Tauri 不保有第二份安装或启用状态，不登记插件或 Connector 资源。 |
| 插件内 MCP Server | 按标准 MCP 对外提供工具；拥有具体厂商 SDK、软件会话、版本检查和软件错误。软件内 Bridge 的发现、安装指引和维护都在对应包。 |

**为什么不让 Tauri 保存开关？** 以关闭 RFEM 后马上发消息为例：Agent 保存时，落盘和新 Run 准入在同一处，回执出来就不会再把 RFEM 加入新 Run。若 Tauri 保存，Agent 还可能用旧值；同样的保证需要等 Agent 确认，或每次 Run 向 Tauri 查。两种方案都能快；额外同步不是 Codex 本地插件的运行方式。推荐的拓扑也让 Agent 直接读已安装 Skills，删除了技能正文发布、安装登记和连接器就绪登记三条链路。

| 拿 RFEM 举例 | Tauri 启动连接器 | 按 Codex 的本地启动方式 |
| --- | --- | --- |
| 谁打开 RFEM 插件程序 | Tauri 启动并确认状态，再把地址与连接身份交给 Agent。 | Agent 读取已安装包的标准 `mcp.json`，由 MCP 客户端直接启动并与程序通话。 |
| 谁接触真实 RFEM 软件 | 插件程序通过 RFEM SDK 或本机 API 连接。 | 同样由插件程序连接。Agent 不导入 RFEM SDK，也不直接操作 RFEM。 |
| 状态经过几层 | Tauri 知道安装和进程，Agent 知道工具。保留该边界，即使改为通用启动器，仍需两边交接。 | 同一个运行时知道安装、启用和 MCP 会话；没有另一份状态需要同步。 |
| 用户看到什么 | 管理页、开关和聊天入口。 | 同样的入口；先保存开关，另显示是否已具备可用工具。 |

这是待批准的架构变更。当前 [ADR 0013](../../architecture/adr/0013-use-tauri-hosted-plugin-runtime.md) 与 [Agent 作用域约定](../../../apps/backend/agent-server/AGENTS.md) 要求 Tauri 持有安装和连接器，Agent 仅接收 Host 快照及认证 loopback HTTP。批准本方案意味着替换这条边界，**只允许 Agent 用标准 stdio 启动已受信任插件所声明的本地 MCP**。这不是向 UI 或模型暴露通用进程能力。若要求原边界保持不变，必须重新评审方案；不能在实施中私下增加 Host 注册协议或 stdio–HTTP 转发桥。

## 安装到使用的完整行为

1. **发现。** 读正式市场索引和内存中的当前安装视图，按 `name@marketplace` 合并。市场刷新是显式动作。不同来源同名不冲突；同来源重复 ID 或同版本不同内容拒绝。目录与包都不因被浏览而启动。
2. **安装。** 核对发行签名、归档摘要、路径及 portable Schema。解包到 Agent 的私有暂存区，拒绝路径逃逸、重解析点和未签名的运行资产；验证完才提交当前版本。明确安装成功时按 Codex 设置启用，MCP 按需启动；缺软件或凭据如实显示。后台更新保留同一身份的偏好，不能偷偷开启已停用的插件。卸载清除该安装的选择；重装作为新安装。当前版本和首次启用必须一起对新 Run 可见；中断恢复只处理该次未完成事务，不从历史计算当前配置。
3. **启停。** Plugin 改一个 TOML 键；Skill 改一项规则。比较已观察的配置版本，用一次原子保存更新内存版本，失效相关缓存后返回小回执。失败保留原值；超时按身份读回，旧响应不能覆盖新选择。已安装列表和技能目录来自已加载的视图。停用插件覆盖其随附技能与工具的单项选择；重新启用恢复这些选择。
4. **解析与连接。** Agent 取配置和当前安装记录，解析启用包的 `plugin.json`、`mcp.json` 和 Skills 元数据，缓存以版本和文件身份为键。首次有需要时启动本地 MCP，或后台预热；同一安装实例与 server 只有一个启动任务，成功后共享已连接会话和已发现工具。配置写入只排队失效，不能等待后台任务。关闭后迟到的启动结果不能重新把插件加入新 Run。连接失败只影响相关能力；显示缺项，允许显式重试。
5. **运行。** 准入冻结配置版本、包版本、技能和实际可用 MCP 会话。纯对话不等冷启动；明确需要未就绪连接器时，返回未就绪及可采取的下一步。开始了的 Run 继续引用原会话；普通停用后空闲会话退出。在途工程调用、审批与结果未知按既有执行门和 journal 处理，不能重放写入来恢复。撤销签名、资源不可信和维护栅栏阻断后续调用；更新、卸载不能销毁正在被使用或待结算的资源。

技能只需在安装变更、显式导入、配置失效后的重新解析或首次请求时读取相关文件；普通打开菜单不读正文、不遍历包目录。参考 [Codex 的 `skills/config/write`](https://learn.chatgpt.com/docs/app-server#skills)，Agent 用 `[[skills.config]]` 保存停用规则；UI 使用身份，Agent 内部用稳定文档路径匹配。随包更新时保留同一相对技能路径的规则，不把它应用给其他包的同名技能。正文由 Agent 从自己安装的 `SKILL.md` 读取，以只读方式交给既有技能加载边界，无 Host→Agent Skill 同步。独立 Skill 与插件内 Skill 分开归属，复用同一配置与加载器。

## 新工程连接器如何做到安装即可用

包内根目录是 portable `plugin.json`、`mcp.json`、可选 `skills/<id>/SKILL.md` 与 `assets/`；本地 MCP Server 所需的可执行文件随包分发。`mcp.json` 使用 [Agent Plugins MCP Schema](https://agent-plugins.org/schemas/1.0.0/mcp.schema.json) 的 `mcpServers` 和 `stdio` 声明。例如一个已签名的包可用 `"mcpServers": {"cad": {"type": "stdio", "command": "./bin/cad-mcp.exe", "args": []}}`（示例省略根 `$schema`）。命令解析以当前已安装包为根；首版仅接受签名清单内的可执行文件和包内工作目录，使用参数数组、无 shell 和 PATH 查找。禁止由用户、项目配置或模型提交可执行命令。插件启动后只使用标准 MCP 协议，无自定义握手、端口分配、Host bearer 或就绪回传协议。

优先复用官方 portable JSON Schema、上游装载流程及边界测试、现用 MCP 客户端栈（FastMCP / LangChain MCPAdapter）、标准 TOML 解析和现有签名发行能力。移植本地所需逻辑，不导入 Codex 的会话、模型、RPC 或云服务代码。需要主程序为某软件添加分支才能配置、启动或发现工具，视为设计失败。

- **工具风险。** 工具名称和输入 Schema 由 MCP 发现。仅当已审查的签名发行策略明确列出包、server、工具和 Schema 指纹，且发现结果一致，才采用其中的只读分类。缺声明、版本不匹配或仅有 MCP 自报 `readOnlyHint` 的工具按 `unknown` 进入现有审批；任何工具均不能自行放宽写入权限。签名策略由发行管线生成，不在主程序加厂商表。
- **本机凭据。** 厂商软件已有认证时由插件使用。对 RFEM 这类需要额外密钥的包，签名元数据声明可配置的槽位；Tauri 的单一原生入口向 Agent 核对当前包与槽位，再把用户输入写到 Windows Credential Manager 的固定包命名空间。Agent 只持有槽位元数据，不读密钥。已安装连接器从系统凭据存储读对应槽位；无值就报告需要配置。密钥不进入 WebView、包、命令行、Agent 环境、模型或日志。SDK 子进程只继承明确允许的启动环境，不继承服务凭据。凭据存储本身不提供同一 Windows 用户下不同进程之间的隔离。

界面分别显示「已安装」「已启用」和「MCP 工具可用」。最后一项由 MCP 会话成功初始化并完成工具发现得出，只做一次，不为开关或菜单重复检查。工程软件连接是否成功由实际 MCP 工具结果或插件提供的标准 MCP 资源说明；没有观测就不显示「已连接」，不另建宿主探测协议。签名表示发行方信任，不等于进程隔离；首版不运行用户随意放入的未签名可执行包。

```mermaid
flowchart LR
    UI["插件页面 / 加号菜单"] -->|目录与开关| Runtime["Agent 内的插件子系统"]
    Market["正式市场与插件包"] -->|安装 / 更新| Runtime
    Runtime --> Config["TOML 启用配置"]
    Runtime --> Cache["已安装版本缓存"]
    Runtime -->|标准 MCP stdio| Connector["插件自带连接器"]
    Connector --> Software["RFEM / Rhino / 新工程软件"]
    Runtime -->|技能与发现的工具| Run["OpenDesign Run"]
```

## 目标目录与文件

以下路径均相对于所属仓库根；本轮只写 Spec。文件名是实施约束，不能把以下职责移入新的跨 owner 总控文件。

```text
apps/backend/agent-server/
├── app/agent/plugin_runtime/
│   ├── service.py                    # 唯一组装入口；不实现事务或 MCP
│   ├── marketplace.py                # 市场读取、身份与目录投影
│   ├── package/{manifest,trust}.py   # portable Schema、发行与制品校验
│   ├── store/{layout,installed}.py   # 缓存布局、当前版本记录
│   ├── install/{stage,commit,remove,recovery}.py
│   │                                 # 安装事务与恢复
│   ├── configuration/{model,store,service}.py
│   │                                 # TOML 规则、原子保存、配置版本
│   ├── loader.py                     # 配置 + 当前安装 → 有效能力；失效
│   ├── skills/{inventory,resolve,import_local}.py
│   │                                 # 发现、规则解析、独立技能导入
│   ├── mcp/{declaration,session_pool,discovery}.py
│   │                                 # 标准声明校验、SDK 会话、工具发现
│   └── admission/{run_scope,maintenance}.py
│                                     # 冻结与精确资源维护；调用既有执行门
├── app/agent/params/                 # 只组装加载器产出的工具和技能
├── app/control_api/plugin_runtime/
│   ├── __init__.py                   # 路由汇总
│   ├── catalog.py                    # 市场与安装视图
│   ├── packages.py                   # 安装／更新／卸载
│   ├── configuration.py              # 插件／技能开关与版本
│   ├── skills.py                     # 独立技能导入／预览
│   └── credential_slots.py           # Tauri 校验签名槽位；没有读取密钥接口
├── scripts/export_plugin_runtime_openapi.py
├── tests/agent/test_local_plugin_loader.py
├── tests/integration/test_local_plugin_runtime.py
└── tests/integration/test_local_plugin_mcp.py
```

沿用 `app/control_api/app.py` 与 `auth.py` 组装与认证。删旧 `app/control_api/plugin_runtime.py`、`skill_runtime.py` 及其发布路由；原 `registry.py`、`connections.py` 和发布数据模型不保留为旧兼容层。原工程执行门和持久记录仍由既有 owner 调用，不在新插件子系统内复制。

```text
apps/desktop/
├── src/app/plugins/{layout.tsx,page.tsx,skills/page.tsx}
├── src/components/plugins/
│   ├── catalog/{catalog-page,catalog-card,catalog-header,catalog-skeleton}.tsx
│   ├── detail/{plugin-detail-page,plugin-actions,plugin-tools-panel}.tsx
│   ├── detail/{plugin-configuration-panel,plugin-connection-panel}.tsx
│   ├── detail/plugin-operation-progress.tsx
│   ├── skills/{skills-page,local-packages-page,skill-preview-dialog}.tsx
│   └── composer-package-menus.tsx     # 消费同一目录与偏好；不读文件
├── src/hooks/{use-plugin-catalog,use-plugin-preferences,use-plugin-operations}.ts
├── src/lib/plugins/{agent-client,catalog-model}.ts
├── src/lib/plugins/generated/        # 从 Agent typed routes 生成
├── src/components/assistant-ui/elements/thread.aui.tsx
│                                     # 现有 Composer 接入点
├── scripts/generate-plugin-contracts.mjs
├── src-tauri/src/lib.rs              # 现有 Agent 生死和窄原生命令组装
├── src-tauri/src/skills/import.rs    # 如需系统选择器，仅负责原生导入意图
├── src-tauri/src/plugins/credentials.rs # 原生输入和系统存储；不管理插件运行
└── tests/e2e/local-plugin-runtime.spec.ts
```

退役 `src/components/plugins/plugins/`、旧 `use-plugin-lifecycle.ts`、旧 Host IPC 客户端和合同。Tauri 的 `src/plugins/manager.rs`、`commands.rs`、`host/`、`dlubal_rfem/`、`rhino/`、`skill_preferences.rs` 及 `src/skills/package_publisher.rs` 随旧插件宿主退役。专有软件适配移动到独立插件项目；不把旧 Host 文件整体搬进 Agent。测试贴近各模块 owner，跨进程只在集成或原生测试里覆盖。

| 位置 | 内容 |
| --- | --- |
| 独立仓库 `D:/AI/opendesign-plugins/plugins/{dlubal-rfem,rhino,dlubal-rhino}/` | 每个包自己的 `plugin.json`、`mcp.json`、适用的 `skills/` 与 `assets/`；`connector/` 持有适配、MCP Server、独立锁与测试。Rhino 的软件内 Bridge 继续归 Rhino 包。 |
| 独立仓库 `D:/AI/opendesign-plugins/.agents/plugins/`、`published/`、`schemas/` | 正式市场、签名制品与由现有发布管线生成的合同。单独评审和发行；不手改生成物。 |
| Agent 私有数据 `plugin-store/` | `cache/<marketplace>/<plugin>/<version>/` 只存制品；`installed/` 只存当前版本；`transactions/` 只处理未提交安装；`config.toml` 是唯一启用配置；`skills/` 是独立技能；`data/<marketplace>/<plugin>/` 是插件独立可写数据。 |
| OpenDesign `docs/architecture/adr/`、各 owner 的架构与 AGENTS 文档 | 首先记录获批的 owner/stdio 边界，然后按实际交付更新架构；现状和验收记录只写实际验证结果。 |

每个生产文件负责一项可独立测试的职责。新增或完全重写的手写文件以 **250–450 行**为目标，**600 行**触发评审，超过须在计划说明为何不能按职责拆分。禁止 `legacy/`、`compat/`、`v2/` 及同一大文件机械切片。实施计划须列出逐文件新增、改写、移动、删除和对应测试；未经评审不加新长期目录。

## 切换和验收

一次性替换旧系统。新运行时不读取旧安装日志、目录、Host/Skill 快照、旧启用配置、旧插件审批或旧版本制品，也不自动导入旧凭据。正式 RFEM 和 Rhino 包须按新合同准备完成，用户在新系统重新安装。发布前由旧版本确认工程写入、审批、维护和未知结果都已结算；不能确认则暂缓切换。历史消息可读；依赖旧冻结资源的 checkpoint 不在新运行时恢复。旧本机数据可留作离线记录；本设计不授权删除它。回滚须整版切回，先结算新版本的工程调用，不能两套同时运行。

| 项目 | 通过条件 |
| --- | --- |
| 普通开关 | 真实 Windows Tauri WebView + Agent，受控安装至少 20 个包/100 项 Skills，暖态每类每方向 50 笔。UI 发请求到收到可供下一 Run 使用的已保存回执，目标 **p95 ≤ 200 ms**。单列 MCP 冷启动。安装日志、制品校验、全量发布、技能正文读取、MCP 初始化和就绪等待在开关链路的调用数均为 0。 |
| 零厂商改动 | 用未出现在主仓库的 ID 发布一个签名测试连接器；同一构建可浏览、安装、启动、发现工具、停用、更新、卸载。无主仓库改动。再验证 RFEM、Rhino 的真实软件连接和工具只读发现。 |
| 工程一致性 | UI 与下一 Run 同一配置版本；正在执行和待审批的 Run 使用原资源。覆盖重启、并发切换、迟到启动、SDK 启动失败、未知执行、撤销和文件被替换。验证子进程未继承服务凭据；Agent 重启和 Tauri 退出时能回收 MCP 进程树。工程写入仅在明确授权的受控验证中执行。 |
| 完全退役 | 打开旧安装目录不会被读取或写回；旧 IPC、Host publication、全量技能同步和旧 schema 都不存在。不存在私有 MCP 启动协议或远程网络代理。 |

## 待评审的决定

**批准整体 owner 和本地传输变更吗？** 推荐 Agent Server 持有本地插件子系统，按包声明使用标准 stdio。这样配置、安装副本、Skills、MCP 的关系最接近 Codex，同时去掉跨进程插件状态同步。若现有“Agent 不启动本地 MCP”边界不能改，先评估替代方案，不能声称同一套机制已经获准。首次明确安装即启用已按上游实现写入设计，不额外要求选择。

该决定确认后，才确定变更 ADR、准备实施计划。此 Spec 不授权替换已部署版本、发布新制品或删除本机数据。
