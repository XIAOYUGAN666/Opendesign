# LangChain OSS 主线计划索引实施计划

> **给 agentic workers：** 必须使用子技能 `superpowers:subagent-driven-development`（推荐）或 `superpowers:executing-plans`，按任务逐项执行本计划。所有步骤使用 checkbox（`- [ ]`）语法方便跟踪。

**目标：** 把 `docs/superpowers/specs/2026-06-26-four-layer-agent-mainline-design.md` 拆成可持续执行、可单独验收的主线实现计划。

**架构：** 按可独立验证的交付边界拆分，而不是按 Prompt/Context/Harness/Loop 四个物理目录拆分。执行顺序先建立 Agent Server 官方 Deep Agents 主线，再迁移 assistant-ui runtime，然后收紧 desktop-host/MCP 边界，最后删除旧 workflow 分流并建立验收证据链。

**技术栈：** Deep Agents、LangGraph Agent Server、LangChain、LangSmith、assistant-ui、`@assistant-ui/react-langchain`、`@langchain/react`、FastMCP、Tauri、pytest、Vitest、Cargo tests。

---

## 范围检查

这份索引不直接修改运行代码。它把一个横跨 `apps/agent-server`、`apps/desktop-host`、`packages/mcp-servers`、`packages/tool-contracts` 和验收文档的 spec 拆成 4 个可执行计划。

拆分原则：

- 每个计划必须能单独执行、测试和提交。
- 每个计划只推进一个系统边界。
- 不把旧 `software_*` / `workspace_file` / RFEM 默认入口作为兼容层保留。
- 新主线完成后必须硬删除旧主线代码：后端 governance/workflow/control-plane、前端 raw LangGraph adapter/governance approval/capability manager、桌面壳 Capability Registry / Tool Runtime State / Provider Runtime 控制面都不能作为当前主线残留。
- 本地 MVP 只验收 `uv run langgraph dev --no-browser`，第一阶段不纳入 Docker、本地 `langgraph up` 或生产透明代理。

## 计划文件

- `docs/superpowers/plans/2026-06-27-agent-server-mainline-foundation.md`
  - 建立 `apps/agent-server/app/agent/mainline/`。
  - 让 `langgraph.json` 的 `agent` 指向 Deep Agents 主线导出。
  - 模型 allowlist、reasoning effort、runtime context、structured artifact、MCP tools loader、`interrupt_on` 都落到 `create_deep_agent(...)` 官方参数。

- `docs/superpowers/plans/2026-06-27-assistant-ui-langchain-runtime.md`
  - 把 desktop renderer 从 `@assistant-ui/react-langgraph` 和自定义 stream/thread adapter 迁到 `@assistant-ui/react-langchain` + `useStreamRuntime`。
  - 新增官方 Model Selector、Deep Agents todo list、Streamdown、Reasoning、ToolGroup/ToolFallback、official interrupt hooks。

- `docs/superpowers/plans/2026-06-27-mcp-desktop-control-plane-e2e.md`
  - 收紧 desktop-host 的 MCP server install/start/stop/health 职责。
  - agent-server 只消费官方 MCP config：`{"transport":"http","url":"http://127.0.0.1:<port>/mcp"}`。
  - 建立 mock MCP 自动化测试和真实 `dlubal-rfem` 18 个 tools 手动 E2E 记录模板。

- `docs/superpowers/plans/2026-06-27-mainline-cleanup-eval-acceptance.md`
  - 硬删除旧主线后端、旧前端 runtime/UI 和旧桌面壳治理平台残留。
  - 更新 schemas/evals/tests/docs/smoke，证明旧入口不是合法主线，且当前态只保留服务新主线的 MCP control plane。
  - 跑完整本地验收和 LangSmith trace 证据清单。

## 执行顺序

1. 执行后端主线计划。
2. 执行前端 runtime 计划。
3. 执行 MCP/desktop E2E 计划。
4. 执行清理与验收计划。

不要并行执行第 1 份和第 4 份计划；清理计划依赖新的后端主线测试已经通过。第 2 份和第 3 份可以在第 1 份的公共接口稳定后并行推进，但最终验收必须在第 4 份中统一收口。

## 跨计划不变量

- `apps/agent-server` 和 `packages/mcp-servers/*` 必须使用独立 uv project、独立 `.python-version`、独立 `uv.lock` 和独立 `.venv`。
- `apps/agent-server` 不安装 RFEM、Dlubal API、FastMCP server 包或 MCP server 本机 SDK。
- `apps/desktop-host` 不推进 LangGraph state，不执行 `Command(resume=...)`，不选择 agent 参数。
- frontend 不提交任意 provider、任意 model id、任意 provider 参数、业务 workflow 名称、tools/skills/subagents/backend/store 决策。
- 所有 side-effect tools 通过 Deep Agents/LangChain HITL `interrupt_on` 审批。
- 缺少可用 MCP server config 时，只能用 LangGraph `interrupt()` 暂停，desktop-host 完成本地动作后回到同一 `thread_id` resume。
- desktop-host 只保留服务新主线的本地 MCP server lifecycle：install/start/stop/health/port/process、MCP manifest、process supervisor、official MCP config 输出。旧 Capability Registry / Tool Runtime State / Provider Runtime 作为 agent 主线控制面的命令、store、UI、schema、测试和 docs 必须删除。
- 每份计划完成后都必须执行文档更新 gate：按 `docs/DOCS_UPDATE_PLAYBOOK.md` 和 `docs/DOCS_GOVERNANCE.md` 更新当前态 docs，至少检查 `docs/architecture/windows-desktop-agent-core-loop.md`、相关 package README/schema/examples、`docs/CHANGELOG.md` 的 `[未发布]` 区和 evidence 文档。

## 里程碑门槛

### Gate 1：Agent Server 主线

- `apps/agent-server/langgraph.json` 的 `agent` 指向 `./app/agent/mainline/agent.py:make_agent` 或官方允许的轻量 factory。
- `uv run pytest tests/agent/mainline tests/test_langgraph_config.py -q` 通过。
- `uv run langgraph dev --no-browser` 可以启动。

### Gate 2：assistant-ui Runtime

- `apps/desktop-host/package.json` 不再依赖 `@assistant-ui/react-langgraph` 或 `@assistant-ui/react-markdown`。
- `RuntimeProvider.tsx` 使用 `useStreamRuntime({ apiUrl, assistantId })`。
- `npm test -- --run` 和 `npm run build` 通过。

### Gate 3：MCP 边界

- desktop-host 启动本地 FastMCP server 后只暴露官方 MCP config。
- agent-server 的 MCP loader 不包含 command/cwd/env/port/process 启动逻辑。
- mock MCP 自动化测试通过。
- 真实 RFEM E2E 记录覆盖 18 个 tools。

### Gate 4：清理与证据

- 旧后端 governance/workflow/model-router/control-plane、旧前端 raw LangGraph adapter/governance approval/capability manager、旧桌面壳 Capability Registry / Tool Runtime State / Provider Runtime 控制面已硬删除。
- 当前态代码、schema/examples、eval/tests、docs/smoke 中不再把 `software_*`、`workspace_file`、`create_governance_graph`、`@assistant-ui/react-langgraph`、Capability Registry、Tool Runtime State 或 Provider Runtime 描述为主线。
- canary eval 证明 context-first、todo list、interrupt/HITL、structured artifact 和 LangSmith trace metadata。
- `docs/superpowers/evidence/mainline-local-mvp-evidence.md` 已列出本轮实际更新的 docs 文件，以及任何无需更新项的原因。
- `graphify update .` 已运行并完成。

## 任务 1：执行前确认拆分

**文件：**
- 读取：`docs/superpowers/specs/2026-06-26-four-layer-agent-mainline-design.md`
- 读取：本索引文件

- [ ] **步骤 1：确认计划顺序**

读取“计划文件”章节列出的 4 个计划文件名，并按“执行顺序”章节执行。

- [ ] **步骤 2：创建执行分支**

运行：

```powershell
cd D:\AI\Opendesign
git switch -c codex/langchain-oss-mainline
```

预期：当前分支切换到 `codex/langchain-oss-mainline`。

- [ ] **步骤 3：每个 gate 通过后再提交**

每份计划通过自己的验证后，先提交该计划对应的代码和测试，再开始下一份计划。

提交信息：

```powershell
git commit -m "feat(agent-server): add langchain oss mainline"
git commit -m "feat(desktop): migrate assistant ui langchain runtime"
git commit -m "feat(mcp): enforce desktop mcp control plane"
git commit -m "refactor(mainline): remove legacy mainline surface"
```

预期：形成 4 个聚焦提交，每个提交对应一份计划。

## 自检

- spec 第 1-7 节由后端和 MCP 计划覆盖。
- spec 第 8 节由 assistant-ui runtime 计划覆盖。
- spec 第 9-11 节由后端、前端 interrupt 和清理/证据计划覆盖。
- spec 第 12-17 节由清理/证据和最终 gate 覆盖。
- 没有计划要求新增 Opendesign agent protocol、自定义 stream protocol、自定义 resume API、endpoint registry、model router classifier 或 domain workflow selector。
