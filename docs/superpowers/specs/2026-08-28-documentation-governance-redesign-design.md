# OpenDesign 文档治理重建设计

- 状态：Proposed
- 日期：2026-08-28
- 范围：仓库级文档、模块文档、智能体指令、文档检查和 Graphify 生成物治理
- 受众：未来的个人维护者、编码智能体，以及首次接触项目的用户或贡献者
- 已选方案：精简重建 + 小型自动治理

## 1. 背景

OpenDesign 当前文档已经无法稳定回答三个最基本的问题：产品是什么、代码现在实现了什么、下一步准备解决什么。

2026-08-28 审计得到的基线为：

- 四个受治理文档目录共有 100 个 Markdown 文件、71,216 行。
- `docs/superpowers` 占 77 个文件、67,483 行，约占文档总行数的 95%。
- 根目录没有面向首次访问者的 `README.md`。
- 已发现 9 个失效的本地文档链接，以及多处 `file:///` 和开发机绝对路径。
- 根 `AGENTS.md` 约 69.6 KiB，超过 Codex 项目指令默认 32 KiB 的组合上限。
- `graphify-out` 跟踪约 2,285 个文件、174 MiB，并包含旧代码、生成物和非产品内容带来的检索噪声。
- 产品目标、当前架构、目标架构、实现过程、测试日志和未来设想在同一批文档中交叉重复。
- 多份文档描述了不存在的路径、未接通能力或已经变化的工具契约。

问题根因不是缺少更多文档，而是缺少清晰的信息职责、事实证据和退出机制。继续逐篇修补会保留旧结构及其冲突，因此本设计采用重建而不是渐进归档。

## 2. 产品基线

OpenDesign 的产品定义为：

> OpenDesign 是面向工程垂直领域的通用智能体工作台，帮助专业人员理解工程上下文、调用领域软件与工具、持续执行复杂任务，并交付可验证结果；结构工程与 RFEM 是第一个验证领域，而不是永久产品边界。

由此产生以下约束：

1. React、Tauri、LangGraph、LangChain、Deep Agents 和 MCP 是当前实现选择，不是产品定义。
2. RFEM 是验证通用工程智能体能力的首个领域，不得被描述为永久产品边界。
3. 产品文档表达用户、问题、价值、原则和非目标；技术细节进入架构文档。
4. 当前代码事实与目标方向必须分开表达。
5. 尚未实现的目录或能力不得用目标语气包装成当前能力。

## 3. 目标与非目标

### 3.1 目标

- 建立少量、清晰、可导航的永久文档。
- 让未来的个人维护者或编码智能体在数分钟内恢复产品和代码上下文。
- 用代码、配置和测试证据约束所有当前状态声明。
- 明确分离 Product、Current Status、Architecture、Roadmap、Decision 和 Operations。
- 将仓库级智能体规则拆成简短的根规则和模块级规则。
- 删除依赖 Git 也能恢复的实现日记和历史任务堆积。
- 增加无额外运行时依赖的小型文档检查，并接入现有本地主线 smoke。
- 将 Graphify 定义为可重新生成的本地导航缓存，而不是文档事实源。

### 3.2 非目标

- 不修改 Desktop、Tauri、Agent Server 或 MCP Provider 的产品运行行为。
- 不在本任务中接通 Desktop 与 Tauri IPC。
- 不修复当前 Tauri 测试加载故障。
- 不创建 `api-server`。
- 不新增 Provider、工程领域、模型能力或业务功能。
- 不升级依赖或改变运行协议。
- 不引入文档网站、复杂生成器、重型 lint 工具或团队审批流程。
- 不把旧文档逐字搬入新目录。

## 4. 设计依据与方案选择

采用以下经过裁剪的专业实践：

- README 负责解释项目是什么、为什么有用以及怎样开始。
- Diátaxis 的目标分离原则用于区分解释、操作和参考，但不照搬复杂目录。
- Docs-as-Code 用 Git、Markdown、diff 和自动检查维护文档。
- C4 的 System Context 和 Container 级别足以描述当前总体架构。
- arc42 的原则用于引用源码和测试，避免复制实现细节。
- ADR 只保存对未来仍有价值的重大决策及其后果。
- Changelog 只记录值得用户感知的版本变化。

被拒绝的替代方案：

1. **保守修补并归档旧文档**：会继续保留噪声、重复内容和错误入口。
2. **大量从代码自动生成文档**：会增加维护系统，但不能回答产品目标和决策理由。

## 5. 事实源模型

OpenDesign 不设置一篇包揽所有问题的“总事实文档”。每类问题拥有唯一职责：

| 问题 | 权威来源 | 说明 |
| --- | --- | --- |
| 产品为何存在、服务谁 | `docs/product.md` | 稳定且技术无关 |
| 当前实际行为 | 代码、配置、测试 | 实现证据优先 |
| 当前整体成熟度 | `docs/status.md` | 对实现证据的导航性摘要 |
| 当前组件怎样协作 | 总体和模块 Architecture | 只描述当前结构 |
| 为什么作出重大决策 | ADR | 保存背景、决策和后果 |
| 如何安装、运行和验证 | Development 文档与模块 README | 命令必须可执行 |
| 接下来解决什么 | `docs/roadmap.md` | 描述结果，不冒充当前能力 |
| 发布过什么重要变化 | `docs/CHANGELOG.md` | 不记录每次提交 |
| 历史任务如何实现 | Git 历史 | 不保留永久任务日记 |

### 5.1 冲突处理

1. 文档描述当前行为但与代码、配置或测试冲突时，实现证据优先并修正文档。
2. 代码偏离明确产品原则或有效 ADR 时，不得通过改文档静默合理化；应在 Status 标明偏差，并单独决定修改代码还是接受新决策。
3. Roadmap、目标目录和旧 Spec 不得用于证明能力已经实现。
4. ADR 接受后不原地改写结论；变化通过新 ADR 将旧决策标为 Superseded。
5. 无法验证的旧陈述默认删除或标为未知，不因旧文档存在而继承。

### 5.2 当前状态词汇

`docs/status.md` 只使用以下实现状态：

| 状态 | 定义 |
| --- | --- |
| 已实现并接通 | 代码存在，进入主产品路径，并有可执行验证 |
| 已实现但未接通 | 组件代码和测试存在，但用户主流程尚未使用 |
| 部分实现 | 只完成能力的一部分，或仍有明确限制 |
| 未实现 | 只有目标、目录设想或讨论，没有可验证实现 |

“支持”“完成”“可用”等词只有在同时给出状态语义和证据时才能描述当前能力。

## 6. 目标信息架构

永久维护的目标结构为：

```text
README.md
AGENTS.md
.graphifyignore
docs/
├── README.md
├── product.md
├── status.md
├── roadmap.md
├── CHANGELOG.md
├── architecture/
│   ├── overview.md
│   └── adr/
│       ├── README.md
│       ├── 0001-separate-desktop-agent-and-provider-runtime-boundaries.md
│       └── 0002-use-runtime-mcp-discovery-and-provider-owned-schemas.md
└── development/
    ├── setup.md
    ├── testing.md
    └── troubleshooting.md

apps/desktop/
├── AGENTS.md
└── docs/
    ├── README.md
    ├── architecture.md
    └── design-system.md

apps/backend/agent-server/
├── AGENTS.md
├── docs/
│   ├── README.md
│   └── architecture.md
└── app/agent/params/README.md

apps/backend/mcp-providers/
├── AGENTS.md
├── docs/
│   ├── README.md
│   └── architecture.md
└── dlubal-rfem/README.md
```

`docs/superpowers/specs` 和 `docs/superpowers/plans` 只允许在活动任务期间临时存在。当前设计 Spec 及其后续 Plan 在实施完成并提炼有效决策后从工作树删除，Git 历史继续保存它们。

## 7. 文档内容契约

### 7.1 根 `README.md`

必须包含：

- 一句话产品价值。
- 当前成熟度和诚实的适用范围。
- 当前系统组成的简图或短说明。
- 最短可行的开发启动入口。
- 指向 Product、Status、Architecture 和 Development 的导航。

不得把内部技术架构描述为外部产品承诺，也不得展开模块实现细节。

### 7.2 `docs/README.md`

必须包含：

- 每类问题应查阅哪个事实源。
- 永久文档地图。
- 文档更新触发矩阵。
- 当前与计划的写作规则。
- 文档自动检查命令。

它是导航页，不是另一篇架构或治理长文。

### 7.3 `docs/product.md`

必须包含目标用户、问题、价值、产品原则、非目标、工程领域扩展方式和成功结果。

不得包含技术栈、代码目录、版本依赖、RFEM 页面细节、当前能力清单或任务里程碑。

### 7.4 `docs/status.md`

必须包含：

- 文档级 `Last verified` 日期和验证基线。
- 面向能力的四级状态矩阵。
- 关键代码、配置或测试证据路径。
- 当前最重要的集成和验证缺口。

它不追加每日测试结果、提交日志或功能开发过程。

### 7.5 `docs/roadmap.md`

只使用 Now、Next、Later：

- 每项写预期结果。
- 写当前差距。
- 写完成时能够观察到的证据。
- 不承诺未经验证的具体框架、目录、日期或任务分解。

### 7.6 Architecture

`docs/architecture/overview.md` 使用 C4 Context/Container 粒度说明：

- 当前用户与外部工程软件。
- Desktop Frontend、Tauri Core、Agent Server 和 MCP Provider。
- 当前协议与真实通信方向。
- 进程、状态和错误的所有权。
- 当前核心运行流程与尚未接通边界。

模块 Architecture 只解释模块内部真实结构、入口、边界和关键流。代码可直接表达的 schema、完整目录快照和第三方框架手册不得复制进去。

### 7.7 ADR

只保留两个当前有长期价值的决策：

1. Desktop 控制面、Agent Runtime 与 Provider 采用进程和协议边界分离。
2. Agent 在运行时发现 MCP 工具，Provider 代码拥有工具 schema，不维护重复 manifest。

ADR 使用 Context、Decision、Consequences、Status 的精简结构；模板内嵌于 ADR README。

### 7.8 Development 与模块 README

- `setup.md`：系统先决条件、各独立项目环境、安装和启动。
- `testing.md`：验证矩阵、命令、覆盖范围和已知门禁。
- `troubleshooting.md`：可重复诊断的问题，不保存一次性工作日志。
- 模块 README：模块做什么、关键入口、怎样运行、怎样验证、到哪里继续阅读。

命令必须在目标目录和明确前置条件下可执行。测试数量只作为带日期的审计基线，不作为持续追加的永久日志。

### 7.9 Changelog

采用 Keep a Changelog 风格，只记录值得用户感知的 Added、Changed、Fixed、Removed 和 Security 变化。若当前没有正式发布历史，不虚构版本条目；完整提交历史由 Git 保存。

## 8. AGENTS.md 设计

### 8.1 根级规则

根 `AGENTS.md` 只保存：

- 一句话产品基线。
- 当前事实与目标分离原则。
- 仓库通用职责边界。
- 修改前应读取的事实源和模块规则路由。
- 通用安全、验证和文档完成标准。

它不保存完整目标目录树、框架教程、尚未实现模块的详细规范或测试历史。

### 8.2 模块级规则

新增：

- `apps/desktop/AGENTS.md`
- `apps/backend/agent-server/AGENTS.md`
- `apps/backend/mcp-providers/AGENTS.md`

根规则必须要求从仓库根启动的智能体在修改模块前读取对应局部文件。每条根到模块的指令链必须低于 Codex 默认 32 KiB 限制，并保留容量余量。

### 8.3 显式架构文档例外

当前根 `AGENTS.md` 中关于尚不存在 `apps/backend/api-server` 的完整 FastAPI Boilerplate 约束被撤销。理由是该目标既未实现，又把尚未确认的实现方案当作长期产品约束。

迁移后：

- Status 将其标为未实现，而不是当前系统组成。
- Roadmap 只在产品结果确实需要独立业务数据边界时描述该能力。
- 真正启动该模块前必须重新完成 Spec、必要 ADR 和局部 `AGENTS.md`。

本例外只改变文档和未来决策约束，不删除任何当前运行代码，因为该目录当前不存在。

## 9. 当前代码审查基线

下表是新 Status 和 Architecture 的事实输入，不是要求逐字复制的内容。

| 区域 | 代码审查确认的当前事实 | 文档落点 |
| --- | --- | --- |
| Desktop Frontend | React/Vite 使用 assistant-ui `useStreamRuntime` 和远程线程适配直接连接 LangGraph；未发现前端对自定义 Tauri command 的 `invoke` | Desktop Architecture、Status |
| Tauri Core | 已有 Agent Server 启动及 RFEM Provider 安装、启动、停止、健康、可见性和日志命令；当前 Provider 注册只覆盖 RFEM | Desktop Architecture、Status |
| Desktop 集成 | Tauri 控制面尚未接入前端主流程；Agent Server 有启动命令但缺少对称停止和应用退出清理 | Status、Roadmap |
| Desktop 分发 | RFEM runtime 仍依赖开发工作区 `.venv` 和固定本地端口；当前不是自包含 sidecar 分发 | Status、Roadmap、Setup |
| MCP 配置 | Tauri 会更新 Agent Server 消费的官方 `.mcp.json`；旧 Provider Architecture 的相反说法不成立 | 总体和模块 Architecture |
| Agent Server | `langgraph.json` 导出 `app/agent/agent.py:agent`；模块加载时组装一次 `create_deep_agent` | Agent Architecture |
| Agent Context | 当前字段包括 model、reasoning effort、web search、user time zone 和 approval mode | Agent Architecture、Status |
| Agent MCP | 从运行时 `.mcp.json` 发现本地 loopback HTTP/SSE MCP，拒绝 command、env、headers 和 auth 等生命周期私有信息 | Agent Architecture |
| Agent HITL | 当前变更工具走批量 approve/reject；不支持旧文档所述 edit 流程 | Agent Architecture、Status |
| Agent 资源 | 当前只有一个 `rfem-timber-engineering` skill 和一个 memory 资源 | Status |
| Provider | 当前只有 `dlubal-rfem`；FastMCP 暴露 `health_check`、`run_rfem_script`、`inspect_rfem_api` 三个工具 | Provider README、Status |
| Provider 安全 | 脚本执行包含输入限制、一次性 worker、deadline 和清理，但不是 OS 安全沙箱，也没有 CPU/内存配额、回滚或取消 | Provider Architecture、Status |
| Provider 验证 | 有 contract、validation、lifecycle 和 adapter 单元/集成测试，但没有真实 RFEM E2E | Testing、Status |
| API Server | `apps/backend/api-server` 不存在 | Status |
| Python 环境 | `.python-version` 指向 3.12.10，而 Agent `pyproject.toml` 当前声明 `>=3.11` | Setup、Status |

### 9.1 2026-08-28 验证快照

| 命令 | 结果 |
| --- | --- |
| Agent Server `uv run python -m pytest -q` | 230 passed, 4 skipped |
| RFEM Provider `uv run --extra test python -m pytest -q` | 129 passed |
| Desktop `npm run typecheck` | 通过 |
| Desktop `npm test` | 25 files, 64 tests passed |
| Desktop `npm run build` | 通过；Vite 报告大 chunk 警告 |
| Tauri `cargo check` | 通过 |
| Tauri `cargo test` | 未完全通过；`mcp_command_tests` 以 `0xc0000139 STATUS_ENTRYPOINT_NOT_FOUND` 退出 |

新文档不得将最后一项描述为全套测试通过。本任务重跑并报告该基线，但不擅自诊断或修复产品代码。

## 10. 迁移与删除规则

### 10.1 根文档

| 当前内容 | 处理 | 目标 |
| --- | --- | --- |
| `docs/PRODUCT_POSITIONING.md` | 根据新产品基线重写，不沿用技术和 RFEM 约束 | `docs/product.md` |
| `docs/architecture/current-architecture.md` | 提取代码验证的当前结构 | Overview 和模块 Architecture |
| `docs/architecture/windows-desktop-agent-core-loop.md` | 提取真实主流程；删除目标混写、UI 细节和历史验证 | Architecture、Status、Roadmap |
| `docs/architecture/agent-harness-contract.md` | 合并当前 Runtime 契约；只提炼重大理由 | Agent Architecture、ADR |
| `docs/architecture/README.md` | 合并导航 | `docs/README.md` |
| `docs/development/DEVELOPMENT_TESTING.md` | 拆出仍有效命令和诊断；删除功能流水账 | Setup、Testing、Troubleshooting |
| `docs/development/python-environments.md` | 合并真实环境规则并消除启动方式矛盾 | Setup、Testing |
| `docs/CHANGELOG.md` | 重写为显著发布变化 | 原路径 |
| `docs/README.md` | 重写为文档地图和治理入口 | 原路径 |

### 10.2 模块文档

- Desktop README 重写；前端架构文档合并并更名为 `architecture.md`；视觉文档更名为 `design-system.md`，删除时间性 Figma 和未被代码支持的声明。
- Agent Server README 和 Architecture 根据当前源码重写；近代码的 params README 保留并校正。
- Provider README 和 Architecture 根据 FastMCP 与 Tauri 实际配置流重写；RFEM README 保留真实安装、配置、三个工具和限制。

### 10.3 删除

以下内容从工作树删除，历史由 Git 保留：

- `docs/_archive`
- `docs/templates`
- 现有历史 `docs/superpowers/specs` 和 `docs/superpowers/plans`
- 本任务完成后的活动 Spec 和 Plan
- 被新文档替代的旧文件

不得创建新的 `_archive`、`legacy-docs` 或 `completed-plans`。

### 10.4 信息去向

| 内容类型 | 去向 |
| --- | --- |
| 有实现证据的当前事实 | Status、Architecture 或模块 README |
| 长期产品原则 | Product |
| 重大且仍有效的决策理由 | ADR |
| 可执行操作 | Development |
| 尚未实现的产品结果 | Roadmap |
| 用户可感知发布变化 | Changelog |
| 过期描述、重复 schema、过程日志、无证据设想 | 删除 |

## 11. Graphify 治理

- 从 Git 索引移除当前 `graphify-out` 内容并加入忽略规则。
- 旧产物可从 Git 历史恢复，因此不建立备份目录。
- 清除旧输出后，从当前代码重新生成本地缓存。
- 使用仓库级 `.graphifyignore` 排除 `.agents`、`.codex`、`.superpowers`、历史 Spec/Plan、构建产物、虚拟环境、依赖目录和其他生成物；`.gitignore` 只负责阻止生成结果重新进入 Git。
- Graphify 仅用于导航和发现候选关系；任何结论必须回到源码、配置或测试验证。
- 文档检查必须确保 `git ls-files graphify-out` 无输出。

## 12. 日常治理流程

### 12.1 更新触发

| 变化 | 检查文档 |
| --- | --- |
| 用户、价值或产品边界变化 | Product、Roadmap |
| 能力实现等级变化 | Status |
| 职责、协议或状态所有权变化 | Architecture；必要时 ADR |
| 安装、启动、配置或验证变化 | Development、模块 README |
| 用户可感知的重要变化 | Changelog |
| 不改变边界和行为的内部重构 | 通常无需永久文档 |

### 12.2 变更工作流

1. 开始前判断影响的是产品、状态、架构、操作还是内部实现。
2. 修改代码和测试。
3. 只更新最近的受影响事实文档。
4. 运行文档检查及对应模块验证。
5. 检查当前与计划是否混写。
6. 仅在必要时提炼 ADR。
7. 验收后删除活动 Spec/Plan。

### 12.3 新鲜度

- Status、Development 和模块 README 使用简单的 `Last verified` 日期。
- 只有真正核验相关内容时才更新日期。
- Product 和 ADR 不使用机械性更新时间。
- 不使用虚构 owner、reviewer 或团队字段。
- 普通文档超过约 300 行时提示人工审查，但不因行数自动失败。

## 13. 自动治理设计

新增零第三方依赖的 `scripts/check-docs.ps1`，并由 `scripts/smoke-mainline-local.ps1` 调用。

检查范围至少包括：

1. 核心文档存在。
2. Markdown 本地文件链接有效。
3. 不出现 `file:///`、盘符绝对路径或用户目录链接。
4. 当前文档不引用 `apps/desktop-host`、`apps/agent-server` 等废弃路径。
5. 根 README 和 Docs README 能导航到全部永久文档。
6. 根级加任一模块级 `AGENTS.md` 的组合低于 32 KiB，并保留余量。
7. `graphify-out` 没有被 Git 跟踪。
8. 不重新出现 `_archive`、历史任务堆积或未登记文档目录。
9. Status 使用规定的四种实现状态。

脚本只检查可靠的结构事实，不尝试通过关键词判断复杂语义。活动 Spec/Plan 在开发期间可提示存在，最终清理由任务完成门禁负责。

## 14. 实施边界

允许修改：

- 根 README 和 AGENTS。
- 本设计覆盖的文档目录、模块 AGENTS 和近代码 README。
- `.gitignore` 与 `.graphifyignore`。
- `scripts/check-docs.ps1`。
- `scripts/smoke-mainline-local.ps1` 的文档检查入口。
- `graphify-out` 的 Git 跟踪状态。

不得修改：

- Desktop、Tauri、Agent Server 或 Provider 的产品逻辑。
- 运行协议、依赖版本、环境秘密或模型配置。
- 当前测试预期来掩盖失败。
- 用户已有的无关工作树变更。

## 15. 验收标准

实施完成必须满足：

1. 产品定位技术无关，并将 RFEM 明确为首个验证领域。
2. 当前能力全部使用四级状态，并附实现证据。
3. 目标信息架构中的永久入口完整且无职责重复。
4. Desktop、Agent Server 和 Provider 文档与当前代码、配置及测试一致。
5. 不再保留历史任务堆积、归档目录和无效模板。
6. 本地文档链接全部有效，无开发机绝对路径。
7. `graphify-out` 不再被 Git 跟踪，并被定义为本地缓存。
8. 每条 AGENTS 指令链满足 Codex 大小限制。
9. `pwsh -File scripts/check-docs.ps1` 成功。
10. 文档检查已接入主线 smoke。
11. 原来通过的验证继续通过；Tauri 已知失败若仍存在则原样报告，不宣称全绿。
12. `git diff --check` 通过，且 diff 不包含无关用户修改或产品行为变化。
13. 维护者或编码智能体可以从单一明确入口回答：产品是什么、当前有什么、系统怎样工作、如何运行验证、下一步是什么、修改模块需遵守什么。

## 16. 风险与缓解

| 风险 | 缓解 |
| --- | --- |
| 删除旧文档时丢失仍有价值的信息 | 逐段按信息去向分类；重大理由提炼为 ADR；Git 保留原文 |
| 新文档遗漏边缘实现事实 | 以源码、配置、测试和模块审查清单交叉验证 |
| 新 Status 很快过期 | 使用证据链接、Last verified 和变更触发矩阵 |
| 局部 AGENTS 从仓库根启动时未自动加载 | 根 AGENTS 明确要求修改模块前读取对应局部规则 |
| 文档再次膨胀 | 软篇幅提醒、历史任务退出机制和结构检查 |
| Graphify 结果不完整或错误 | 将其降级为可再生导航缓存，结论必须回查源码 |
| 文档任务演变成架构重构 | 严格实施边界，代码问题只进入 Status 或 Roadmap |

## 17. 参考资料

- [GitHub Docs: About READMEs](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-readmes)
- [Diátaxis](https://www.diataxis.fr/start-here/)
- [Write the Docs: Docs as Code](https://www.writethedocs.org/guide/docs-as-code/)
- [Write the Docs: Documentation principles](https://www.writethedocs.org/guide/writing/docs-principles/)
- [C4 model diagrams](https://c4model.com/diagrams)
- [arc42: Solution strategy](https://docs.arc42.org/section-4/)
- [arc42: Architecture decisions](https://docs.arc42.org/section-9/)
- [arc42: Source code references](https://docs.arc42.org/tips/8-8/)
- [ADR GitHub organization](https://adr.github.io/)
- [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
- [OpenAI: Custom instructions with AGENTS.md](https://learn.chatgpt.com/docs/agent-configuration/agents-md)
