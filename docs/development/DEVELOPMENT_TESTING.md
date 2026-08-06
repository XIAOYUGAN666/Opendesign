---
title: "开发测试说明书"
owner: "development-team"
status: "active"
ssot_level: "secondary"
diataxis_type: "how-to"
last_updated: "2026-08-06"
---

# 开发测试说明书

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-07-31
Scope: Windows desktop agent mainline

## 2026-07-30 Compiled Agent graph and dialogue wait-state repair

Agent Server 的 `langgraph.json` 现在导出模块级已编译的 `agent`，参数装配和 `create_deep_agent(...)` 都只在同一服务器进程加载 graph 时执行一次。对应导入计数测试仅验证调用次数，不设置依赖机器性能、外部 API 或网络的硬耗时阈值。Runtime Context 模型选择仍在每次 model call，runtime MCP discovery/registry 仍按 run 执行；共享 registry 覆盖不同 `run_id` 的隔离与默认 128 项淘汰边界。主 Agent prompt 也明确每个 run 至多发起一次 `task` 委派，与现有 `ToolCallLimitMiddleware` 保护一致，避免模型一次发起重复委派后被自身限流。

`knowledge-graph-researcher` 的结构化结果改用官方 `ToolStrategy(ResearchResult)`。真实链路还暴露并修复了一个独立的提示契约问题：`query_knowledge_graph` 包装官方 `GraphCypherQAChain`，输入必须是自然语言问题而非 raw Cypher；否则链会返回 `no_evidence`，模型会尝试第二次同名调用并触发单次工具调用限制。真实 DeepSeek + Neo4j 用例现在验证该子 Agent 返回当前 5 本已完成规范的完整名称，并保持数据库快照不变。

Desktop 的无细粒度进度 fallback 改为通用文案“助手正在处理”和“任务正在执行”，不再把任意运行误称为连接或创建计划。

实际执行：

```powershell
cd D:\AI\Opendesign\apps\backend\agent-server
uv run python -m pytest -q tests/agent/test_agent_export.py tests/test_langgraph_config.py tests/agent/test_params.py tests/agent/test_agent_canary.py tests/agent/test_permissions.py tests/agent/test_runtime_mcp_middleware.py
# 32 passed in 26.50s

uv run python -m pytest -q tests/agent/test_knowledge_graph_limits.py tests/agent/test_knowledge_graph_lifecycle.py tests/agent/test_knowledge_graph_search.py tests/agent/test_knowledge_graph_evidence.py tests/agent/test_knowledge_graph_query.py tests/agent/test_knowledge_graph_researcher_contract.py tests/agent/test_subagent_stream.py
# 30 passed in 4.96s

uv run python -m pytest -q tests/agent/test_agent_export.py tests/test_langgraph_config.py tests/agent/test_params.py tests/agent/test_agent_canary.py tests/agent/test_permissions.py tests/agent/test_runtime_mcp_middleware.py tests/agent/test_knowledge_graph_limits.py tests/agent/test_knowledge_graph_lifecycle.py tests/agent/test_knowledge_graph_search.py tests/agent/test_knowledge_graph_evidence.py tests/agent/test_knowledge_graph_query.py tests/agent/test_knowledge_graph_researcher_contract.py tests/agent/test_subagent_stream.py
# final affected-suite run: 62 passed in 25.71s

uv run --env-file .env python -m pytest tests/integration/test_knowledge_graph_live.py -m live_knowledge_graph -vv -rA
# 4 passed, 4 Neo4j API deprecation warnings in 19.17s

uv run --env-file .env python -m pytest tests/integration/test_knowledge_graph_live.py::test_live_researcher_returns_completed_document_names_with_tool_strategy -q
# 1 passed in 12.16s

uv run langgraph dev --no-browser --host 127.0.0.1 --port 2025
# isolated development server started; GET http://127.0.0.1:2025/ok returned 200 {"ok":true}

uv run python -m pytest -q
# 229 passed, 4 skipped, 1 failed in 124.54s. The only failure was the existing
# synthetic FastMCP provider readiness race on dynamically assigned port 54322,
# before Agent assembly. Its two parameter cases passed when rerun directly:
uv run python -m pytest -q tests/evals/test_context_v1_harness.py::test_assembled_agent_uses_same_thread_for_runtime_mcp_approval --disable-warnings
# 2 passed in 21.23s

uv run python -m pytest -q
# final clean rerun: 230 passed, 4 skipped in 61.92s

cd D:\AI\Opendesign\apps\desktop
npm test -- --run src/test/AssistantMessageIndicator.test.tsx src/test/DeepAgentProgressSection.test.tsx
# 2 test files, 4 tests passed
npm test
# 58 test files / 208 tests passed, but one parallel Vitest worker exited unexpectedly;
# no assertion failed in the completed workers
npm test -- --maxWorkers=1
# 59 test files, 213 tests passed
npm run build
# passed; Vite emitted the existing large-chunk warning

cd D:\AI\Opendesign
graphify update .
# rebuilt 6,842 nodes, 9,838 edges, 569 communities; graph.html skipped above the 5,000-node visualization limit
```

真实顶层验收使用原始问题“请使用子智能体，查询当前 Neo4j 数据库的 5 本规范名字叫什么。”调用生产导出的全局 `agent`，带 `deepseek:deepseek-v4-flash` Runtime Context。结果恰好发起一次 `task`，子 Agent 返回 `success`、使用 `query_knowledge_graph`，最终答案列出 `GB 55001-2021`、`GB 50005-2017`、`GB 50009-2012`、`GB 55002-2021` 和 `GBT 50708-2012`。不把这条外部模型验收作为机器性能门槛。

## 2026-08-04 Desktop Host assistant-ui LangChain task foundation

`apps/desktop/src/` 已建立新的手动 React + shadcn/ui 基础层。它使用一次 `useStreamRuntime({ apiUrl, assistantId, unstable_threadListAdapter })`；adapter 直接映射全部本地 Agent Server `Client.threads`，没有 Assistant Cloud、第二个 remote runtime、History Adapter、浏览器消息数据库或临时 UUID 泄漏。任务标题和归档状态仅写入 Agent Server metadata，消息、Run 与 checkpoint 仍由 Agent Server 保留。

首次提交的生命周期由真实 runtime、LangGraph SDK 和 MSW Agent Server fixture 覆盖：新任务保持惰性；首次发送、并发 Enter/发送按钮和历史任务续接都只使用一个 server `thread_id`；创建失败保留输入并显示重试提示。浏览器测试需要调用方提供已预置任务的本地 `E2E_AGENT_SERVER_URL`；变量缺失时显式跳过，绝不改用 Assistant Cloud。

实际执行：

```powershell
cd D:\AI\Opendesign\apps\desktop
npm run format:check
# passed

npm run lint
# passed（2 个 react-refresh/only-export-components 既有 warning；0 errors）

npm test -- --run src/features/tasks/__tests__
# 4 test files, 18 tests passed

npm test -- --run src/features/tasks/__tests__/task-runtime-provider.test.tsx src/components/assistant-ui/__tests__/thread.test.tsx
# 2 test files, 7 tests passed

npm run typecheck
# passed

npm test
# 8 test files, 26 tests passed（仅发现 src/**/__tests__，排除 Legacy-src 与 Playwright E2E）

npm run build
# passed（Streamdown/语法高亮产物触发 Vite >500 kB chunk warning，未阻断构建）

npm run test:e2e
# 1 skipped: E2E_AGENT_SERVER_URL is not configured

cd .\src-tauri
cargo check
# passed
```

模型选择、MCP 管理、插件、设置、todos/子代理展示、完整 HITL panel、branch/time-travel 和以真实 Agent Server fixture 运行的 browser E2E 均未在此基础层完成；不得把此前 renderer 的历史记录视作这些新 `src/` 文件的已完成功能。

## 2026-07-31 Agent Server thread catalog through react-langchain

Desktop Host 现通过一次 `useStreamRuntime({ apiUrl, assistantId, unstable_threadListAdapter })` 使用当前 pinned react-langchain 的官方实验性线程目录扩展点。唯一 adapter 将官方 `RemoteThreadListAdapter` 薄映射到 LangGraph SDK `Client.threads`：目录搜索、cursor 分页、fetch、rename、未读 custom、archive/unarchive、永久 delete 和确定性标题都由 Agent Server 持久化。没有外层 `useRemoteThreadListRuntime()`、History Adapter、custom runtime、前端 UUID 或 `node_modules` patch。

“新建任务”和启动不创建 Agent Server thread。首个 Enter/点击由 composer gate 排序为 create、stream 绑定同一 server ID、再 start run；初始化失败保留输入并可重试，重复提交不会创建第二条。历史选择继续使用该 server ID，不 create。直接 Agent Server API 请求只使用 `useLangChainStream().threadId`，空值时不请求，因此 `__LOCALID_*` 不会泄漏到 `getState()` 或 `updateState()`。

已实现跨重启目录和选择后的标准消息 hydrate；`ThreadHistoryAdapter`、time travel、branch rehydration、thread branch 创建及多用户授权仍未实现。`assistant-stream@0.3.24` 仅用于 adapter 的 `generateTitle()` 标题流，守卫测试继续禁止 `@assistant-ui/react-langgraph` 和 `@assistant-ui/react-markdown`。

目录 SDK Client 使用 15 秒请求截止时间，避免 Agent Server 调用无限等待。永久删除一经提交，确认动作会禁用，但保留可用的“关闭”按钮以移除遮罩；它只关闭对话框，不承诺撤销已发出的删除请求。请求会在成功、失败或截止后自行结算。

实际执行：

```powershell
cd D:\AI\Opendesign\apps\desktop
npm test -- threadCatalogMetadata.test.ts agentServerThreadListAdapter.test.ts RuntimeProvider.test.tsx reactLangChainDefaultLifecycle.test.tsx ThreadList.test.tsx ArchivedThreadsView.test.tsx threadActionDialogs.test.tsx ApprovalRuntimeProvider.test.tsx useResolvedLangGraphInterrupts.test.tsx
# 9 test files, 39 tests passed

npm test
# 60 test files, 226 tests passed

npm run build
# passed; Vite emitted the existing large-chunk warning

Invoke-WebRequest http://127.0.0.1:2024/ok
# 200 {"ok":true}

cd D:\AI\Opendesign
graphify update .
# rebuilt 6,928 nodes, 9,931 edges, 570 communities; graph.html skipped above the 5,000-node visualization limit
```

为保护现有任务，本轮未执行会创建、更新或删除真实 thread 的可选 CRUD smoke；没有把它记录为通过。

## 2026-07-31 Desktop historical thread stream lifecycle repair

历史任务切换必须释放不再活跃的 renderer stream：目录、消息和 checkpoint 仍由 Agent Server 保存，只有当前选中的已初始化任务保留客户端 SSE 订阅。该释放使用 assistant-ui item runtime 的官方 `detach()`，不取消服务器 run、不删除任务，也不处理未初始化的 `new` item。`thread-action-dialogs.tsx` 和 `ArchivedThreadsView.tsx` 的运行时导出均为组件；动作 hook 与归档日期格式化器位于各自的独立模块，以保留 Vite Fast Refresh 边界。

实际执行：

```powershell
cd D:\AI\Opendesign\apps\desktop
npm test -- --run src/test/ActiveThreadRuntimeLifecycle.test.tsx src/test/RuntimeProvider.test.tsx
# 2 test files, 8 tests passed

npm test -- --run src/test/ThreadList.test.tsx
# 1 test file, 2 tests passed; the regression selects 7 historical tasks, proves every inactive task's EventStream handles close, and keeps only the final task's handles live

npm test -- --run src/test/useThreadActions.test.tsx src/test/ArchivedThreadsView.test.tsx
# 2 test files, 5 tests passed

npm test
# 61 test files, 232 tests passed

npm run build
# passed; Vite emitted the existing large-chunk warning

Invoke-WebRequest http://127.0.0.1:2024/ok
# 200 {"ok":true}

npx --yes --package @playwright/cli playwright-cli --session opendesign-repaired-e2e open http://localhost:1420/
# followed by snapshot/click/fill checks: selected 7 historical tasks, submitted a probe, and observed POST /commands 200
```

在真实开发宿主中，旧 `/stream/events` 请求在切换后出现预期的 client abort，最终活动任务的 `/commands` 返回 200 并完成回复。对 `thread-action-dialogs.tsx` 与 `ArchivedThreadsView.tsx` 分别进行可逆源文件修改后，Vite 都记录为正常 `hmr update`，页面导航和 composer 保持渲染；浏览器未出现 React/HMR 错误（仅有既有 favicon 404）。

## 2026-07-20 Knowledge Graph Researcher hardening and real integration

本轮将 `knowledge-graph-researcher` 的 inspect/search/query 三个只读工具统一为有界 JSON evidence envelope，并在配置缺失、无效请求、Neo4j nullable index metadata、全文检索属性投影和 protected Cypher 的只读路由上补齐防护。Desktop Host 保持官方 Deep Agents 子代理流选择器；修复卡片展开时流式暂时未配对 tool result 触发的转换异常。这里曾记录外层 thread-list runtime 预生成 UUID 的实现，已在 2026-07-30 被官方单一 `useStreamRuntime` 生命周期替代。

实际执行：

```powershell
cd D:\AI\Opendesign\apps\backend\agent-server
uv run python -m pytest tests/agent/test_knowledge_graph_capabilities.py tests/agent/test_knowledge_graph_evidence.py tests/agent/test_knowledge_graph_search.py tests/agent/test_knowledge_graph_query.py tests/agent/test_knowledge_graph_readonly.py tests/agent/test_knowledge_graph_researcher_contract.py tests/agent/test_subagent_stream.py -q
# 52 passed in 9.77s

uv run --env-file .env python -m pytest tests/integration/test_knowledge_graph_live.py -m live_knowledge_graph -q
# 1 passed, 5 warnings in 21.42s; 连接本机 Docker Neo4j，只读验证 schema、index 和 vector/full-text 兼容性

uv run python -m pytest -q
# 243 passed, 1 skipped, 1 failed in 96.69s。唯一失败为既有并发审批测试
# test_mixed_batch_uses_one_official_interrupt_and_final_gate 的调用顺序断言（期望 allow,human，实为 human,allow）。
uv run python -m pytest tests/agent/test_approval_hitl_integration.py::test_mixed_batch_uses_one_official_interrupt_and_final_gate -q
# 1 passed in 3.84s，表明该顺序断言为非确定性失败；本轮未修改审批实现。

cd D:\AI\Opendesign\apps\desktop
npm ci
npm test
# 58 test files, 206 tests passed
npm run build
# passed; Vite emitted the existing large-chunk warning
```

在真实浏览器会话中，已用外部 DeepSeek 模型请求主 Agent 委派 `knowledge-graph-researcher`。Docker Neo4j 返回 8 个实际索引，子代理卡片显示为完成（约 11.4 秒）；展开卡片可看到实际 `inspect_knowledge_graph({"refresh": true})` 参数和 evidence envelope。1440×900 与 620×800 下均检查了卡片、嵌套工具和折叠状态。真实 Agent Server 临时以隔离端口运行，避免本机先前残留开发服务的端口冲突；该隔离仅用于验收，产品默认地址仍为 `127.0.0.1:2024`。

本轮本地 Docker 连接信息仅写入被 git 忽略的 `apps/backend/agent-server/.env`；仓库中保留无凭据 `.env.example`。知识图谱导入、写入、embedding/index 生命周期与知识管理 UI 仍未实现。

## 2026-07-19 Claude 对齐工具审批

本轮完成并验证了 `Manual / Auto / Skip` Composer 模式、Composer 上方的 Approval Dock、每连接器工具的 `Always allow / Ask / Block` 策略、独立 `deepseek-v4-flash` 审查、以及同一 `Command` 中的完整 HITL decision 列表和任务授权 update。审批卡只产生官方 `approve` / `reject` decision；参数是只读、长内容折叠，拒绝时由用户在后续消息中说明应如何调整。

实际执行：

```powershell
cd D:\AI\Opendesign\apps\backend\agent-server
uv run python -m pytest -q
# 244 passed, 1 skipped in 92.58s

cd D:\AI\Opendesign\apps\backend\mcp-providers\dlubal-rfem
uv run --extra test python -m pytest -q
# 129 passed in 8.29s

cd D:\AI\Opendesign\apps\desktop
npm test -- --maxWorkers=1
# 58 test files, 204 tests passed
npm run build
# passed; Vite emitted the existing large-chunk warning

cd D:\AI\Opendesign\apps\desktop\src-tauri
cargo check
# passed
cargo test
# blocked: mcp_command_tests test binary exited before test execution with
# Windows STATUS_ENTRYPOINT_NOT_FOUND (0xc0000139). Before that, lib,
# agent-server, connector-control-plane and legacy-surface Rust tests passed.

cd D:\AI\Opendesign
.\scripts\smoke-mainline-local.ps1
# correctly exits non-zero at the same mcp_command_tests loading failure, after
# Agent Server 244 passed / 1 skipped and Desktop 58 files / 205 tests passed.
```

`smoke-mainline-local.ps1` now checks every native command immediately. It no longer returns success when a later `cargo check` or build overwrites an earlier failing `npm test` or `cargo test` exit code.

本地浏览器开发预览确认 Composer 操作顺序为“附件 + → 审批模式 → 搜索”。预览没有可恢复的 pending interrupt，且连接器目录没有已注册的 RFEM 实例，因此 Approval Dock 的卡片堆叠、恢复、冲突刷新和一次性完整 Resume 由 Vitest 覆盖，不视为真实 Agent/RFEM E2E。

真实 RFEM E2E 尚未执行：本机未发现 RFEM 安装目录或运行进程。待安装并启动 RFEM、在连接器页注册 `dlubal-rfem` 后，使用一次性开发模型逐项执行 Auto allow/ask/deny、Skip、Block、mixed batch 和 reviewer 故障六类情形；不得把 synthetic FastMCP 测试替代为真实工程软件证据。

## 2026-07-19 Desktop Cowork 式任务状态栏

本轮已执行：

```powershell
cd D:\AI\Opendesign\apps\desktop
npm test -- src/test/RunStatusPanel.test.tsx src/test/RunStatusSection.test.tsx src/test/DeepAgentProgressSection.test.tsx src/test/AssistantShell.test.tsx src/test/WindowTitleBar.test.tsx src/test/ComposerActionRow.test.tsx src/test/ThreadModelSelectorMenu.test.tsx
# 7 test files / 18 tests passed

npm test -- --maxWorkers=1
# 49 test files / 170 tests passed

npm run build
# tsc and Vite passed; Vite retained its existing chunk-size warning.
```

浏览器复查使用本地 Desktop Host preview：在 `1280x840` 浅色与深色下，状态栏按钮只位于 chat 主页面 Thread 区域的右上角，不出现在窗口标题栏；打开右栏时，按钮与 Thread 右边缘一起向左推动到分隔线旁。`820x620` 从宽布局进入 compact 时整栏自动收起，Composer 仍可用，且 `document.documentElement.scrollWidth === window.innerWidth === 820`。模拟 `prefers-reduced-motion: reduce` 时，状态栏的 computed `transition-property` 为 `none`。自动化覆盖 Progress 空/加载/运行/Todo 状态、Thread 切换、未知状态降级、整栏/卡片折叠、焦点返回、响应式边沿和 composer 紧凑布局。

当前已完成的范围仅为直接投影 `todos` 的 `Progress` 模块。Working folders、Context、Sources、Usage、Todo 编辑、宽度拖拽、overlay 和跨重启 UI 持久化均未实现。

## 2026-07-15 RFEM Timber Engineering skill verification

本轮已执行：

```powershell
cd D:\AI\Opendesign\apps\backend\agent-server
uv run python "C:\Users\我爱小鱼干\.codex\skills\.system\skill-creator\scripts\quick_validate.py" "D:\AI\Opendesign\apps\backend\agent-server\skills\rfem-timber-engineering"
# Skill is valid!

uv run python -m pytest tests/agent/test_rfem_timber_skill.py tests/agent/test_params.py -q
# 16 passed in 20.38s

uv run python -m pytest -q
# 147 passed in 31.64s

cd D:\AI\Opendesign\apps\backend\mcp-providers\dlubal-rfem
uv run --extra test python -m pytest tests/test_app.py::test_run_rfem_script_description_matches_official_guidance -q
# 1 passed in 1.16s

uv run --extra test python -m pytest tests/test_app.py -q
# 29 passed in 5.14s

uv run --extra test python -m pytest -q
# 126 passed in 9.82s
```

技能触发与行为语料保存在 `apps/backend/agent-server/tests/fixtures/rfem_timber_skill_cases.json`：14 个 development、6 个 holdout，共 12 个应触发与 8 个不应触发案例。自动化测试验证了技能布局、frontmatter 边界、四份渐进式 reference、必要安全合同、通用性约束和语料完整性；测试先观察到技能缺失导致的 7 个预期 RED，再在实现后取得 16 个 GREEN。

以下运行级验收未执行：

- 四个 fresh-context 触发控制、六个压力场景和六个 holdout 的真实模型行为评估：本轮执行要求明确禁止使用子智能体，因此未启动计划中的独立评估 agent，也没有用关键词路由器伪造结果。
- Neo4j 五部规范的实际条文证据检索：同一限制下未调用 `knowledge-graph-researcher`，也未用网页或模型记忆替代。
- live MCP `tools/list`、`health_check` 与 installed-API introspection：检查时 `127.0.0.1:8765` 未开放，provider 未运行。
- 真实单榀双坡胶合木门式刚架 E2E：未获得针对空白/专用 RFEM 模型和各变更阶段的显式授权，且 provider 未运行；本轮未调用任何变更型 `run_rfem_script`。

## 2026-07-11 Knowledge Graph Researcher and Subagent Streaming UI

Executed verification:

```powershell
cd apps\backend\agent-server
uv run python -m pytest -q
# 137 passed

cd apps\desktop
npm test
# 28 files / 83 tests passed
npm run build
# passed; existing Vite chunk-size warnings
```

本文档用于本地开发、冒烟测试和手动联调。当前主线覆盖这些路径：

- `apps/desktop`：Tauri + assistant-ui 桌面宿主。
- `apps/backend/agent-server`：LangGraph Agent Server + Deep Agents mainline。
- `apps/backend/mcp-providers/dlubal-rfem`：RFEM FastMCP server。
- `scripts/smoke-mainline-local.ps1`：本地主线完整冒烟测试脚本。
- `scripts/smoke-core-loop.ps1`：核心闭环冒烟测试脚本。

## 1. Python 环境规则

本仓库统一使用 Python 3.12.10，并统一用 `uv` 创建和维护 Python 虚拟环境。

```txt
*/.venv
  子项目开发、本地运行和测试环境。只给 uv run、pytest、本地 LangGraph dev 和 MCP server 用。

D:\AI\Opendesign\.venvs
  已废弃，不再使用。

D:\AI\Opendesign\.venv
  已废弃，不再使用。
```

普通测试和本地运行都应进入对应子项目目录后使用 `uv run`，不要使用根目录 `.venv` 或 `.venvs`。

## 2. 初始化 Python 环境

```powershell
cd D:\AI\Opendesign
.\scripts\sync-python-environments.ps1
```

强制重建：

```powershell
cd D:\AI\Opendesign
.\scripts\sync-python-environments.ps1 -Recreate
```

该脚本会同步 Agent Server 和 RFEM MCP server 的开发测试环境。RFEM MCP 环境当前锁定 `dlubal.api==2.14.13`，工具面不再依赖 Dlubal Pydantic schema 包。

## 3. 初始化桌面端依赖

```powershell
cd D:\AI\Opendesign\apps\desktop
npm install
```

如果 npm 因网络中断失败：

```powershell
npm install --fetch-retries=5 --fetch-retry-mintimeout=20000 --fetch-retry-maxtimeout=120000
```

## 4. 日常最小检查

改了 Agent Server：

```powershell
cd D:\AI\Opendesign\apps\backend\agent-server
uv run python -m pytest -q
```

改了 RFEM MCP server：

```powershell
cd D:\AI\Opendesign\apps\backend\mcp-providers\dlubal-rfem
uv run --extra test python -m pytest -q
```

改了前端或桌面宿主：

```powershell
cd D:\AI\Opendesign\apps\desktop
npm test
npm run build

# assistant-ui 消息动作与分支身份回归
npm test -- useStreamRuntimeBranches.test.tsx threadMessageActions.test.tsx threadCopy.test.ts
```

改了 Tauri/Rust 侧逻辑：

```powershell
cd D:\AI\Opendesign\apps\desktop\src-tauri
cargo test
cargo check
```

`cargo test` 需要本机 MSVC linker（`link.exe`）可用；如果当前 shell 没有 Visual Studio Build Tools 环境，先用 `cargo check` 验证类型和编译，再在已配置 MSVC 环境中重跑 `cargo test`。

## 5. 冒烟测试

本地主线完整 smoke：

```powershell
cd D:\AI\Opendesign
.\scripts\smoke-mainline-local.ps1
```

核心闭环 smoke：

```powershell
cd D:\AI\Opendesign
.\scripts\smoke-core-loop.ps1
```

这两个脚本都是验证脚本，不是完整开发环境启动脚本。

当前脚本边界：

- `smoke-mainline-local.ps1` 覆盖 Agent Server、desktop React、Tauri Rust 和旧主线扫描。
- `smoke-core-loop.ps1` 覆盖 Agent Server mainline gate、desktop frontend gate 和 Tauri MCP gate。
- `smoke-mainline-local.ps1` 的旧主线扫描会跳过 `.tmp`、`.run`、`.uv-cache`、`.venv`、`dist`、`target`、`node_modules`、`__pycache__` 和 package metadata 等临时/构建目录；这些目录不属于源码扫描事实源。
- RFEM MCP server package pytest 需要单独运行；真实 RFEM E2E 需要安装/配置 RFEM 6，并按 evidence template 记录。

## 6. 启动桌面端开发模式

只启动 Tauri 桌面宿主：

```powershell
cd D:\AI\Opendesign\apps\desktop
npm run tauri dev
```

`npm run tauri dev` 会通过 Tauri `beforeDevCommand` 自动启动 `npm run dev`。不要在同一工作区先启动 `npm run dev`，再启动 `npm run tauri dev`；desktop-host 的 Vite dev server 固定使用 strict port `1420`，重复占用会导致 Tauri 等待或 Vite 报错。

桌面端启动后会通过 Tauri `start_agent_server` 静默拉起本地 LangGraph Agent Server；如果 `127.0.0.1:2024/ok` 已经健康，则直接复用现有进程。启动失败不会在 UI 上显示 Agent Server 状态，也不会自动重试。

只检查前端 dev server：

```powershell
cd D:\AI\Opendesign\apps\desktop
npm run dev
```

当前 dev server 固定使用：

```txt
http://localhost:1420
```

## 7. 完整手动联调

正常桌面端联调需要 RFEM MCP server 和 Tauri Desktop Host。LangGraph Agent Server 由桌面端启动时自动拉起；如果 `127.0.0.1:2024/ok` 已有健康服务，则复用现有进程。

### 7.1 推荐路径：桌面端启动 RFEM MCP server

在插件详情页安装并启动 RFEM MCP server。Tauri 会负责端口、进程、健康检查和 stdout/stderr/lifecycle 日志采集；同一页面的运行日志区域可以查看启动过程和 server 输出。

RFEM MCP API key 支持两类来源：

- OpenDesign MCP `.env`：`apps\backend\mcp-providers\dlubal-rfem\.env`，或 Tauri 传给子进程的 `OPENDESIGN_ENV_FILE` 指向的 `.env`，读取 `DLUBAL_RFEM_API_KEY`。
- Dlubal 官方 `config.ini`：优先 `%LOCALAPPDATA%\Dlubal\api\config.ini`，兼容旧版 `<实际 RFEM bin>\Lib\site-packages\dlubal\api\config.ini`。读取的 key name 来自 `DLUBAL_RFEM_API_KEY_NAME`，默认 `default`。

### 7.1.1 可选诊断：终端手动启动 RFEM MCP server

只有需要脱离 Tauri 单独查看 Python server 输出时，才使用这个手动方式：

```powershell
cd D:\AI\Opendesign\apps\backend\mcp-providers\dlubal-rfem
$env:PORT = "8765"
$env:DLUBAL_RFEM_API_KEY = "your-local-key"
$env:DLUBAL_RFEM_API_PORT = "9000"
uv run python -m dlubal_rfem_mcp
```

如果使用 Dlubal 官方 `config.ini`，可以不设置 `DLUBAL_RFEM_API_KEY`，只设置或保留 `.env` 中的：

```powershell
$env:DLUBAL_RFEM_API_KEY_NAME = "default"
```

`apps\backend\mcp-providers\dlubal-rfem` 当前没有 `.python-version` 文件；统一 Python 3.12.10 由 `scripts\sync-python-environments.ps1` 创建 `.venv` 时保证。

默认地址：

```txt
http://127.0.0.1:8765/mcp
```

### 7.2 Agent Server runtime MCP config

Agent Server 在运行时读取自己的 MCP 连接配置：

```txt
apps/backend/agent-server/.mcp.json
```

正常路径由 Desktop/Tauri 连接器控制面写入官方 `.mcp.json` 连接配置，再确认对应 MCP server 已启动。示例配置指向第一方 RFEM server 的默认地址 `http://127.0.0.1:8765/mcp`，并使用稳定的 `ci_<32位hex>` 连接器实例 ID 作为 server key。Agent Server 只消费该文件并通过 `langchain-mcp-adapters` 发现和执行本地 loopback MCP tools；它不读取 Desktop/Tauri 的进程或生命周期私有状态。仅在脱离控制面诊断时手动复制示例配置。

### 7.3 可选调试：手动启动 LangGraph Agent Server

下面命令仅用于单独调试 Agent Server、查看 LangGraph dev 日志，或在非 Tauri 前端环境中联调。正常桌面端路径不需要先手动运行它。

```powershell
cd D:\AI\Opendesign\apps\backend\agent-server
uv run langgraph dev --no-browser --host 127.0.0.1 --port 2024
```

`apps\backend\agent-server\.env` 至少应有：

```text
OPENAI_API_KEY=
DEEPSEEK_API_KEY=
```

如果没有可用的模型 API key，桌面界面可能能打开，但真实 agent 对话会失败。当前默认模型是 DeepSeek，Agent Server 的模型环境校验也会读取 OpenAI 和 DeepSeek 配置。

### 7.4 终端 B：启动 Tauri Desktop Host

```powershell
cd D:\AI\Opendesign\apps\desktop
npm run tauri dev
```

桌面端的 LangGraph client 当前指向：

```txt
http://127.0.0.1:2024
```

`npm run tauri dev` 打开的桌面端会静默请求 Tauri 启动 Agent Server，或复用已有健康的 `127.0.0.1:2024` LangGraph server。只有需要单独查看 Agent Server 日志或调试后端启动过程时，才使用 7.3 的手动命令。

## 8. 常见错误

### `BlockingError: Blocking call to os.getcwd`

LangGraph dev 默认会拦截 graph factory 或 graph 运行路径里的同步阻塞 I/O。Agent Server 的 Deep Agents backend 装配当前通过 `asyncio.to_thread(create_backend_param)` 构造磁盘 skills 和 memory `FilesystemBackend`，避免 `Path.resolve()` 在事件循环线程触发 `os.getcwd` 阻塞检测。

Runtime MCP 配置读取同样不得在事件循环线程直接执行文件系统 I/O。`RuntimeMCPConfigSource.aget_snapshot()` 会把 `apps/backend/agent-server/.mcp.json` 的 `exists/stat/read_text` 快照读取放到 `asyncio.to_thread(...)` 中执行；`RuntimeMCPToolsMiddleware.discover_registry()` 必须使用该 async 入口。

如果该错误重新出现，先运行：

```powershell
cd D:\AI\Opendesign\apps\backend\agent-server
uv run python -m pytest tests/agent/test_params.py::test_backend_param_is_created_outside_event_loop_thread -q
uv run python -m pytest tests/agent/test_runtime_mcp_config.py::test_async_snapshot_keeps_file_io_off_event_loop tests/agent/test_runtime_mcp_middleware.py::test_discover_registry_loads_config_asynchronously -q
uv run python -m pytest -q
```

2026-07-02 已验证：上述两个 pytest 命令通过；另用 `blockbuster_ctx()` 包裹 `assemble_agent_params(...)` 确认可在事件循环中完成参数装配并返回 `CompositeBackend`。

### `Failed to resolve import "@langchain/langgraph-sdk"`

原因：桌面端依赖没有安装。

处理：

```powershell
cd D:\AI\Opendesign\apps\desktop
npm install
```

### `Waiting for your frontend dev server to start on http://localhost:1420/`

原因通常是 Vite 没有在 `1420` 端口启动，或者端口被占用。

```powershell
Get-NetTCPConnection -LocalPort 1420 -ErrorAction SilentlyContinue
```

如果看到已有 `LISTEN` 进程，先关闭旧的 `npm run dev`、`npm run tauri dev` 或残留的 `node.exe` Vite 进程，再重新运行 `npm run tauri dev`。

### 桌面界面打开，但聊天或工具调用失败

优先检查：

1. LangGraph Agent Server 是否在 `127.0.0.1:2024` 运行；正常桌面端会静默启动或复用它，调试时可使用 7.3 的手动命令查看日志。
2. 如果任务需要 runtime MCP tools，`apps\backend\agent-server\.mcp.json` 是否存在，且其中声明的 MCP server 是否正在运行。
3. `apps\backend\agent-server\.env` 是否有可用的 `OPENAI_API_KEY`。

### MCP loopback endpoint 连接失败

原因通常是 `.mcp.json` 中声明的 MCP server 没有运行，或者 smoke 脚本结束后 server 已停止。第一方 RFEM 示例默认使用 `127.0.0.1:8765`。

正常桌面路径下，先在插件详情页查看 MCP 运行日志和健康状态；日志会显示 Tauri lifecycle、stdout 和 stderr。需要脱离桌面端诊断时，再手动启动：

```powershell
cd D:\AI\Opendesign\apps\backend\mcp-providers\dlubal-rfem
$env:PORT = "8765"
uv run python -m dlubal_rfem_mcp
```

如果启动日志提示缺少 RFEM API key，检查 `apps\backend\mcp-providers\dlubal-rfem\.env` 中的 `DLUBAL_RFEM_API_KEY`，或检查 Dlubal 官方 `config.ini`：

```powershell
Test-Path "$env:LOCALAPPDATA\Dlubal\api\config.ini"
notepad "$env:LOCALAPPDATA\Dlubal\api\config.ini"
```

### Python 环境指向已经删除的解释器

```powershell
cd D:\AI\Opendesign
.\scripts\sync-python-environments.ps1 -Recreate
```

## 9. 常见产物

- `apps\desktop\node_modules\`：npm 依赖目录。
- `apps\desktop\dist\`：前端构建产物。
- `apps\desktop\src-tauri\target\`：Cargo 编译缓存。
- `.run\`：本地 smoke、pytest 临时目录和开发日志产物。
- `.tmp\` 或子项目 `.tmp\`：pytest、LangGraph 或临时 runtime 产物，不是源码事实源。
- `.uv-cache\`：本仓库 smoke 脚本使用的局部 `uv` 缓存目录。
- `__pycache__\`：Python 字节码缓存。
- `*.egg-info\`：editable install 或 Python 包元数据。
  这些目录大多已在 `.gitignore` 中忽略。它们不是业务代码改动。

## 10. 清理缓存

只在需要释放磁盘、排查缓存问题或重建环境时执行。

```powershell
Remove-Item -Recurse -Force D:\AI\Opendesign\apps\desktop\node_modules
Remove-Item -Recurse -Force D:\AI\Opendesign\apps\desktop\dist -ErrorAction SilentlyContinue
Remove-Item -Recurse -Force D:\AI\Opendesign\apps\desktop\src-tauri\target
Remove-Item -Recurse -Force D:\AI\Opendesign\.run -ErrorAction SilentlyContinue
Remove-Item -Recurse -Force D:\AI\Opendesign\.tmp -ErrorAction SilentlyContinue
Remove-Item -Recurse -Force D:\AI\Opendesign\apps\backend\agent-server\.tmp -ErrorAction SilentlyContinue
Remove-Item -Recurse -Force D:\AI\Opendesign\.uv-cache -ErrorAction SilentlyContinue
Remove-Item -Recurse -Force D:\AI\Opendesign\.venvs -ErrorAction SilentlyContinue
```

## 11. 提交前建议

提交或交给他人前，至少确认：

```powershell
cd D:\AI\Opendesign
git status --short
```

如果改动涉及主线闭环，跑：

```powershell
cd D:\AI\Opendesign
.\scripts\smoke-mainline-local.ps1
```

## 12. 最近验证记录

### 2026-07-18 用户消息操作栏悬停布局

实际执行：

```powershell
cd D:\AI\Opendesign\apps\desktop
npm test -- threadMessageActions.test.tsx
# 9 tests passed

npm test
# 47 test files, 161 tests passed

npm run build
# passed
```

`threadMessageActions.test.tsx` 覆盖用户操作栏在悬停前保持隐藏、悬停后使用 assistant-ui floating 状态，以及用户消息 footer 始终预留完整 34px 操作栏外框高度，避免 Copy/Edit 出现时推动后续 assistant 消息。

### 2026-07-17 assistant-ui BranchPicker/ActionBar 官方架构对齐

实际执行：

```powershell
cd D:\AI\Opendesign\apps\desktop
npm test -- useStreamRuntimeBranches.test.tsx threadMessageActions.test.tsx threadCopy.test.ts
# passed

npm test
# 31 test files, 102 tests passed

npm run build
# passed; Vite emitted existing large-chunk warnings
```

自动化分支测试使用真实 `useStreamRuntime` 和受控 `@langchain/react/useStream` 测试替身，证明乐观占位与稳定非乐观 message ID 不产生兄弟分支，并证明非乐观 ID 更换会被官方 repository 解释为真实分支。它不是本地 Agent Server E2E。

真实桌面验收未执行：当前会话没有可供自动化检查的 Tauri 图形交互环境；上述结论仅覆盖 mocked runtime、Vitest 和 build，不描述为真实 E2E。

### 2026-07-17 双轴上下文工程实施

实际执行：

```powershell
cd D:\AI\Opendesign\apps\backend\agent-server
uv sync
uv run python -m pytest tests/evals/test_langsmith_official_boundary.py tests/agent/test_models.py -q
# 19 passed
uv run python -m pytest tests/evals/test_context_v1_harness.py -q
# 8 passed

cd D:\AI\Opendesign\apps\backend\mcp-providers\dlubal-rfem
uv run --extra test python -m pytest tests/test_app.py -q
# 29 passed
uv run --extra test python -m pytest -q
# 126 passed

cd D:\AI\Opendesign\apps\desktop
npm test
# 29 test files, 86 tests passed
npm run build
# passed; Vite emitted existing large-chunk warnings

cd D:\AI\Opendesign\apps\desktop\src-tauri
cargo test
# blocked: `mcp_command_tests` test binary exited before assertions with
# Windows STATUS_ENTRYPOINT_NOT_FOUND (0xc0000139)
cargo check
# passed
```

Agent Server 的 `.env.example` 默认设置 `LANGSMITH_TRACING=false`、`LANGSMITH_HIDE_INPUTS=true`、`LANGSMITH_HIDE_OUTPUTS=true` 和 `LANGSMITH_HIDE_METADATA=true`。本地 synthetic Context v1 harness 启动两个短生命周期 FastMCP HTTP provider，经官方 `MultiServerMCPClient` 发现并在退出时清理进程；它不连接 RFEM 或其他真实工程软件。

受控 trace shape 命令：

```powershell
cd D:\AI\Opendesign\apps\backend\agent-server
$env:LANGSMITH_TRACING = "true"
$env:LANGSMITH_PROJECT = "opendesign-context-v1-shape"
$env:LANGSMITH_HIDE_INPUTS = "false"
$env:LANGSMITH_HIDE_OUTPUTS = "false"
$env:LANGSMITH_HIDE_METADATA = "false"
uv run python -m tests.evals.context_v1.inspect_trace_shape --case hitl-approve
```

本次执行在网络或远程写入前因缺少 `LANGSMITH_API_KEY` 明确停止。因此没有真实 trace shape、LangSmith dataset、evaluator、experiment 或成功证据；不要根据 synthetic fixture 推断官方 Run tree 字段。真实 RFEM E2E、第二个真实工程软件 Provider 与跨软件 E2E 仍是未完成能力。

2026-07-09 LangGraph HITL approval 接线修复后实际执行：

```powershell
cd D:\AI\Opendesign\apps\desktop
npm test -- tool-fallback.test.tsx LangChainInterruptPanel.test.tsx
# 2 test files, 12 tests passed

npm test
# 25 test files, 73 tests passed

npm run build
# passed; Vite emitted existing large chunk warnings

cd D:\AI\Opendesign\apps\backend\agent-server
uv run python -m pytest -q tests/agent/test_runtime_mcp_middleware.py
# 19 passed

uv run python -m pytest -q
# 97 passed
```

2026-07-09 Agent Server runtime MCP config async 读取修复后实际执行：

```powershell
cd D:\AI\Opendesign\apps\backend\agent-server
uv run python -m pytest tests/agent/test_runtime_mcp_config.py::test_async_snapshot_keeps_file_io_off_event_loop tests/agent/test_runtime_mcp_middleware.py::test_discover_registry_loads_config_asynchronously -q
# 2 passed

uv run python -m pytest tests/agent/test_runtime_mcp_config.py tests/agent/test_runtime_mcp_middleware.py tests/agent/test_params.py -q
# 35 passed

uv run python -m pytest tests/agent/test_agent_export.py tests/agent/test_agent_canary.py -q
# 4 passed

uv run python -m pytest -q
# 92 passed
```

以下 2026-07-04 desktop thread list adapter 结果是历史记录；该 adapter 已被 2026-07-30 的 ADR 0001 废止，不再代表当前 runtime：

```powershell
cd D:\AI\Opendesign\apps\desktop
npm test -- langGraphThreadListAdapter RuntimeProvider
# 2 test files, 7 tests passed

npm test
# 24 test files, 63 tests passed

npm run build
# passed; Vite emitted existing large chunk warnings
```

2026-07-02 Agent Server runtime model/tool middleware 改为 async-only hooks 后实际执行：

```powershell
cd D:\AI\Opendesign\apps\backend\agent-server
uv run python -m pytest tests/agent/test_models.py::test_runtime_model_middleware_records_selection_in_runnable_metadata tests/agent/test_models.py::test_runtime_model_middleware_binds_deepseek_reasoning_effort tests/agent/test_runtime_tool_selection.py::test_runtime_tool_selection_middleware_calls_handler_with_filtered_tools -q
# 3 passed

uv run python -m pytest -q
# 77 passed
```

2026-07-01 runtime MCP tool registration 变更后实际执行：

```powershell
cd D:\AI\Opendesign\apps\backend\mcp-providers\dlubal-rfem
uv run --extra test python -m pytest -q
# 63 passed

cd D:\AI\Opendesign\apps\backend\agent-server
uv run python -m pytest -q
# 76 passed

cd D:\AI\Opendesign\apps\desktop
npm test
# 22 test files, 51 tests passed
npm run build
# passed; Vite emitted existing large chunk warnings

cd D:\AI\Opendesign\apps\desktop\src-tauri
cargo test
# passed
cargo check
# passed

cd D:\AI\Opendesign
.\scripts\smoke-mainline-local.ps1
# passed after legacy scan excluded inaccessible .tmp artifacts
```

真实 RFEM E2E 未包含在自动 smoke 中；该项仍需要本机 RFEM 6 安装/授权和人工 evidence。

2026-07-06 RFEM MCP server 收敛到官方最小闭环后实际执行：

```powershell
cd D:\AI\Opendesign\apps\backend\mcp-providers\dlubal-rfem
uv sync --extra test
# updated dlubal-api 2.14.6 -> 2.14.13; removed Dlubal Pydantic schema-only dependencies

uv run --extra test python -m pytest -q
# 54 passed; pytest reported protobuf descriptor deprecation warnings from introspection
```

2026-07-06 RFEM MCP package 重命名、官方最小闭环迁到 FastMCP v3、Desktop MCP 运行日志视图后实际执行：

```powershell
cd D:\AI\Opendesign\apps\backend\mcp-providers\dlubal-rfem
uv run --extra test python -m pytest -q
# 59 passed; pytest reported protobuf descriptor deprecation warnings from introspection

cd D:\AI\Opendesign\apps\desktop
npm test -- src/test/commands.test.ts src/test/McpServerManagerProvider.test.tsx src/test/PluginWorkspace.test.tsx src/test/AssistantShell.test.tsx
# 4 test files, 11 tests passed

npm test
# 25 test files, 67 tests passed

npm run build
# passed; Vite emitted existing large chunk warnings

cd D:\AI\Opendesign\apps\desktop\src-tauri
cargo check
# passed

cargo test --test mcp_server_logs_tests --test rfem_runtime_tests --test mcp_command_tests --test mcp_server_runtime_tests
# blocked in this shell: linker `link.exe` not found
```

2026-07-06 RFEM MCP API key 读取策略收敛为 OpenDesign `.env` / Dlubal 官方 `config.ini` 后实际执行：

```powershell
cd D:\AI\Opendesign\apps\backend\mcp-providers\dlubal-rfem
uv run --extra test python -m pytest tests/test_config.py -q
# 14 passed

uv run --extra test python -m pytest -q
# 60 passed; pytest reported protobuf descriptor deprecation warnings from introspection

cd D:\AI\Opendesign\apps\desktop\src-tauri
cargo check --tests
# passed

cargo check
# passed

cargo test --test rfem_runtime_tests --test mcp_server_logs_tests --test mcp_command_tests --test mcp_server_runtime_tests
# blocked in this shell: linker `link.exe` not found
```

## RFEM MCP hardening verification (2026-07-14)

```powershell
cd D:\AI\Opendesign\apps\backend\mcp-providers\dlubal-rfem
uv run --extra test python -W error::DeprecationWarning -m pytest tests/test_introspection.py -q
# 21 passed
uv run --extra test python -m pytest -q
# 126 passed, no warnings

cd D:\AI\Opendesign\apps\desktop\src-tauri
cargo test --test mcp_tool_visibility_tests
# 3 passed
cargo test --lib control_token_uses_32_bytes_and_is_unique_per_generation -- --nocapture
# 1 passed
cargo check
# passed
```

`mcp_server_runtime_tests` currently compiles but its test binary exits before assertions with Windows `STATUS_ENTRYPOINT_NOT_FOUND`; process-tree descendant E2E remains blocked rather than passed.

### Desktop 三态主题与设置浮层（2026-07-18）

已执行：

```powershell
cd apps\desktop
npm test
# 37 test files, 121 tests passed

npm run build
# passed; Vite emitted existing large chunk warnings
```

- `system`、`light`、`dark` 的恢复、持久化、DOM class 与系统媒体查询监听由自动化测试覆盖；
- 浅色/深色聊天页和设置浮层已按 1440×900 检查，窄屏设置布局已按 620×800 检查；
- 设置按钮、关闭按钮、Escape、焦点返回、侧栏折叠与聊天/插件 surface 保持行为已通过浏览器交互验证；
- 浏览器中已用 color-scheme media emulation 验证 `system` 跟随和显式模式不跟随；未通过 shell
  改动 Windows 系统主题，因此真实 Windows 外观切换仍需用户在系统设置中人工复核；
- 视觉对比使用用户提供的 Claude Desktop 设置参考和 Codex Desktop 浅色参考，结果记录在根目录
  `design-qa.md`，最终结果为 `passed`；
- 浏览器单独预览时控制台存在缺少 favicon 和本地 Agent Server 未运行导致的
  `127.0.0.1:2024/threads/search` 连接失败；这些既有预览环境问题未影响主题/设置交互与视觉取证。

### Desktop 历史会话管理（2026-07-18）

```powershell
cd D:\AI\Opendesign\apps\desktop
npm test
# 42 test files, 135 tests passed

npm run build
# passed; Vite emitted existing large chunk warnings
```

- Vitest 覆盖未读 metadata 合并、`state_updated_at desc`、20 条分页、重命名/删除确认、当前会话归档/删除后的导航同步、设置内归档任务和本地日期；
- Playwright 在 1440×900 浅色/深色及 620×800 深色下确认设置与归档空状态；临时的本地只读 catalog fixture 用于确认未读点、菜单、重命名浮窗和“展开显示”。它不连接或修改真实 LangGraph 数据；
- 历史区曾因固定设置区遮挡“展开显示”；修正为弹性可滚动列后，浏览器确认首批 20 条后的按钮可点击并显示第 21–25 条。

### Desktop 侧栏与全局按钮 Hover（2026-07-18）

```powershell
cd D:\AI\Opendesign\apps\desktop
npm test -- src/test/Button.test.ts src/test/PrimarySidebar.test.tsx src/test/WindowTitleBar.test.tsx src/test/AssistantShell.test.tsx src/test/PluginWorkspace.test.tsx
# 5 test files, 12 tests passed

npm test -- src/test/AssistantShell.test.tsx src/test/PrimarySidebar.test.tsx src/test/WindowTitleBar.test.tsx
# 3 test files, 5 tests passed after the sidebar motion refinement

npm test
# 42 test files, 139 tests passed

npm run build
# passed; Vite emitted existing large chunk warnings
```

- 自动化覆盖共享按钮无位移/缩放、150ms 颜色过渡、各 variant 的语义 hover，主侧栏三项顺序/图标/统一布局与新建任务行为，以及标题栏侧栏图标和“连接器”可访问文案；侧栏动效补充覆盖保持 DOM、220ms 宽度过渡、收起后的不可交互状态和浅色阴影加号；
- 生产源码静态审计未发现残留的 `transition-all`、按钮 active 缩放/位移或用户可见“插件”文案；
- 浅色/深色展开、收起和 hover 的浏览器视觉验收需使用用户选定的 Edge 或 Chrome；在浏览器选择确认前未执行，也未记录为通过。

### Desktop 主侧栏固定设置入口（2026-07-18）

```powershell
cd D:\AI\Opendesign\apps\desktop
npm test -- src/test/PrimarySidebar.test.tsx
# 1 test file, 1 test passed

npm test -- --maxWorkers=1
# 46 test files, 157 tests passed

npm run build
# passed; Vite emitted existing large chunk warnings
```

- Vitest 断言主侧栏具有满高和溢出边界，历史面板保持 `flex-1 min-h-0 overflow-y-auto`，设置 footer
  是导航根节点的不可收缩同级元素；
- 浏览器在 620×800 浅色与深色下使用 19 条真实历史记录验收：历史面板从 591px 可视高度滚动到
  678px 内容高度的底部后，设置按钮仍位于 `y=760–792`，可见、可点击且不与历史区重叠；
- 验收期间未更改 LangGraph thread catalog、Tauri 或 Agent Server；Vite 预览关闭前浏览器控制台无错误。

### Desktop Model Selector 官方组合（2026-07-18）

实际执行：

```powershell
cd D:\AI\Opendesign\apps\desktop
npm test -- src/test/model-selector.test.tsx src/test/modelCatalog.test.ts src/test/ThreadModelSelectorMenu.test.tsx src/test/ThreadModelSelector.test.tsx
# 4 test files, 21 tests passed

npm test -- --maxWorkers=1
# 46 test files, 156 tests passed

npm run build
# passed; Vite emitted existing large-chunk warnings
```

- 真实 Vite composer 在浅色/深色的 1440×900 与 620×800 均检查了新任务触发器：DeepSeek Logo、`DeepSeek V4 Flash` 与 `High` 同时完整可见；菜单在右侧对齐，不遮挡发送按钮。
- 浅色 1440×900 已检查搜索 `Flash` 只保留 `DeepSeek V4 Flash`，OpenAI 单选筛选只保留 3 个 OpenAI 模型，叠加 DeepSeek 后显示两个厂商分组；五个条目均只显示 Logo 与名称。
- 深色 620×800 已检查搜索、厂商筛选、分组和 Thinking 行；自动化测试确认模型条目使用全局一致的 `hover:bg-muted` 与颜色过渡，且 cmdk 的 `data-selected="false"` 不会再错误渲染为选中背景；Thinking 的每个可点击强度使用 `cursor-pointer`；Tab、上下方向键、Home、End、Enter、Escape 的焦点、筛选开关与关闭路径均可用。
- `ThreadModelSelector.test.tsx` 使用实际 `resolveModelEffort` 验证 Sticky Selection：`Max` 切到 OpenAI 时从 `reasoning_effort` 省略，切回 DeepSeek V4 Flash 后恢复；新任务首次运行配置包含 `reasoning_effort: "high"`。
- 浏览器预览未启动本地 Agent Server，控制台仅出现既有的 `127.0.0.1:2024/threads/search` 拒绝连接；没有新增 Model Selector、Base UI 或 cmdk 错误。上述预览不作为真实 Agent 对话 E2E 证据。
- 完整串行测试已通过；生产构建仅输出既有的大 chunk 提示。

### Desktop 字体偏好（2026-07-18）

实际执行：

```powershell
cd D:\AI\Opendesign\apps\desktop
npm test -- src/test/fontPreferences.test.ts src/test/FontProvider.test.tsx src/test/themeStyles.test.ts src/test/SettingsView.test.tsx
# 4 test files, 14 tests passed

npm test -- --maxWorkers=1
# 46 test files, 155 tests passed

npm run build
# passed; Vite emitted existing large-chunk warnings
```

- “外观”页的 UI 字体和代码字体各提供四项原生下拉选择；自动化覆盖默认值、完整选项、分别持久化、即时写入 HTML data attribute，以及 storage 缺失/非法/不可写时回退到“跟随系统”。
- 生产构建确认 Noto Sans SC 与 JetBrains Mono 的 WOFF2 字体资源进入 `dist/assets`；微软雅黑 UI、等线、Cascadia Mono 和 Consolas 仍为系统字体 fallback。
- 该项未进行浏览器视觉验收，因为尚未获得使用用户选定浏览器的授权；上面的组件交互测试和生产构建不作为视觉验收证据。

### Desktop Reasoning Ghost（2026-07-18）

实际执行：

```powershell
cd D:\AI\Opendesign\apps\desktop
npm test -- src/test/reasoning.test.tsx src/test/threadMessageActions.test.tsx
# 2 test files, 11 tests passed

npm test -- --maxWorkers=1
# 47 test files, 160 tests passed

npm run build
# passed; Vite emitted existing large chunk warnings
```

- `reasoning.test.tsx` 使用真实 assistant-ui `Thread` 断言完成的 reasoning 组显式呈现为 `ghost`，没有默认 outline 的边框与圆角；
- 同一测试覆盖 `streaming` 的运行时自动展开、结束自动折叠，以及首次用户手动折叠后状态转换不再覆盖用户选择；
- 未执行 Desktop 图形 E2E；上述自动化组件测试与生产构建不作为真实 Agent 对话视觉验收证据。

### Knowledge Graph Researcher official Agentic RAG（2026-07-29）

实际执行：

```powershell
cd D:\AI\Opendesign\apps\backend\agent-server
uv run python -m pytest tests/agent/test_knowledge_graph_limits.py tests/agent/test_knowledge_graph_lifecycle.py tests/agent/test_knowledge_graph_search.py tests/agent/test_knowledge_graph_evidence.py tests/agent/test_knowledge_graph_query.py tests/agent/test_knowledge_graph_researcher_contract.py tests/agent/test_subagent_stream.py -q
# 27 passed in 4.78s

uv run python -m pytest tests/evals/test_knowledge_graph_eval.py -q
# 4 passed in 0.02s

uv run --env-file .env python -m pytest tests/integration/test_knowledge_graph_live.py -m live_knowledge_graph -q
# 2 passed, 1 xfailed, 4 warnings in 17.48s

uv run python -m pytest -q
# 226 passed, 3 skipped in 62.55s
```

```powershell
cd D:\AI\Opendesign
# legacy implementation scan: no matches
# five registered tool schemas:
# [('search_document_evidence', ['query']), ('search_graph_evidence', ['query']), ('search_entity_neighborhood', ['query']), ('search_community_evidence', ['query']), ('query_knowledge_graph', ['query'])]

graphify update .
# rebuilt 6,796 nodes, 9,765 edges, 572 communities; no LLM call
```

- 真实 Neo4j 只读验收确认：Chunk Document Hybrid 检索和有界 GraphRAG 都返回带来源/实体的证据；调用前后节点、关系、embedding 和索引快照一致。`entity_vector` 当前没有 embedding，Community 当前没有数据，两个已注册工具均正确返回 `no_evidence`，不会阻塞其他检索路径。
- 最初以 `enhanced_schema=True` 创建官方 `Neo4jGraph` 会调用 APOC 全图增强 schema 扫描，并在当前数据库的 30 秒客户端事务上限内超时。实现改为官方基础 schema，`GraphCypherQAChain` 仍使用 `Neo4jGraph`，但不再在子代理请求内执行该全库扫描。
- 当前数据库的基础 schema 仍包含大量无关标签和关系（约 204 KB）。Text-to-Cypher 现在以 `GraphCypherQAChain.from_llm(include_types=...)` 的官方固定类型过滤，将实际 Cypher 提示 schema 收缩到小于 3 KB；使用假模型与真实只读 Neo4j 已验证精确计数返回 `5`。这条测试不消耗聊天模型余额。
- 实时 Text-to-Cypher 用例因当前 DeepSeek 供应商明确返回 `402 Insufficient Balance` 标记为 `xfail`；Document/Graph/Entity/Community 的真实只读测试仍通过。补足该模型账户余额后，应重跑同一 live 命令以获得 Cypher 成功记录。
- 本地未配置 `LANGSMITH_API_KEY`/`LANGSMITH_PROJECT`，所以未创建远程 `opendesign-knowledge-graph-v1` 数据集或实验。仓库已提供 32 个脱敏回归案例及 LangSmith 兼容的确定性评估器；远程实验 URL 和指标摘要仍是外部凭据与可用模型账户的前置条件。
