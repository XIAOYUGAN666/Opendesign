# Desktop Agent MVP 生命周期与集成实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 让 Tauri Desktop Host 可靠获得一个兼容的本地 LangGraph Agent Server，完成启动错误、断线恢复、持久化安全、文档和端到端验收。

**Architecture:** Rust supervisor 独占固定地址 `127.0.0.1:2024` 的生命周期决策：兼容服务复用，不兼容服务明确失败，无服务时启动并等待最多 30 秒。兼容性使用 `/ok`、`/info` 以及 `/assistants/agent`、`/assistants/title` 联合判断；`/info` 本身不包含 graph 列表。前端只有在 supervisor 返回 Ready 后才挂载 assistant-ui runtime，断线时保留当前 thread 并显式重连。

**Tech Stack:** Tauri 2、Rust、Tokio、Reqwest、React、LangGraph Agent Server、Playwright、PowerShell

---

## 文件边界

- 修改 `apps/desktop-host/src-tauri/src/services/health_check.rs`：LangGraph 服务身份和 graph 兼容性探测。
- 重写 `apps/desktop-host/src-tauri/src/services/process_supervisor.rs`：固定端口、30 秒 readiness、owned child stop。
- 修改 `apps/desktop-host/src-tauri/src/commands/agent_server.rs`：向前端返回结构化启动结果。
- 修改 `apps/desktop-host/src-tauri/src/lib.rs`：应用退出时停止自有 server。
- 修改 `apps/desktop-host/src-tauri/Cargo.toml`：HTTP client 和测试依赖。
- 创建 `apps/agent-server/app/launcher.py`、`scripts/build-agent-server-sidecar.ps1`：打包环境 sidecar 入口。
- 修改 `apps/desktop-host/src-tauri/tauri.conf.json`：sidecar/resource 声明。
- 创建 `apps/desktop-host/src/assistant/connectionState.ts`、`ConnectionBanner.tsx`：启动和重连状态。
- 修改 `apps/desktop-host/src/App.tsx`、`src/lib/commands.ts`：Ready 后挂载 runtime。
- 修改 `apps/agent-server/langgraph.json`：受限 CORS。
- 创建 `apps/agent-server/tests/integration/*`：Threads API 和持久化 smoke。
- 创建 `apps/desktop-host/e2e/*`、`playwright.config.ts`：fake graph 驱动的 UI E2E。
- 修改 `scripts/smoke-core-loop.ps1`：真实 key smoke。
- 修改四份架构文档：记录实现后的当前态。

### 任务 1：实现严格的 LangGraph 服务兼容性探测

**文件：**
- 修改：`apps/desktop-host/src-tauri/Cargo.toml`
- 重写：`apps/desktop-host/src-tauri/src/services/health_check.rs`
- 修改：`apps/desktop-host/src-tauri/tests/agent_server_supervisor_tests.rs`

- [ ] **步骤 1：用 HTTP fixture 写三类探测测试**

测试启动本地临时 HTTP server，并覆盖：

1. 端口不可达返回 `AgentServerProbe::Absent`。
2. `/ok` 为 `{"ok":true}`、`/info` 含 LangGraph version、两个 assistant endpoint 的 `graph_id` 分别为 `agent`/`title` 时返回 `Compatible`。
3. 端口可达但 `/info` 非 LangGraph JSON，或缺少任一 graph 时返回 `Incompatible`，错误中包含具体 endpoint。

预期枚举：

```rust
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum AgentServerProbe {
    Absent,
    Compatible { version: String },
    Incompatible { reason: String },
}
```

- [ ] **步骤 2：运行并确认当前 stub/单 `/ok` 检查失败**

运行：`cd apps/desktop-host/src-tauri; cargo test --test agent_server_supervisor_tests`

预期：FAIL；当前逻辑把任何返回 `{"ok":true}` 的端口当作可复用服务。

- [ ] **步骤 3：加入 Reqwest 并实现 probe**

在 `Cargo.toml` 添加：

```toml
reqwest = { version = "0.12", default-features = false, features = ["json", "rustls-tls"] }
```

实现固定 500ms connect timeout、2s request timeout。依次请求：

```text
GET /ok
GET /info
GET /assistants/agent
GET /assistants/title
```

`/info` 必须有非空 `version`；assistant 响应的 `graph_id` 必须与 endpoint ID 一致。任何 2xx 之外响应或 JSON schema 不符均为 `Incompatible`，只有 TCP connect refused/timeout 才是 `Absent`。

- [ ] **步骤 4：运行探测测试并提交**

运行：`cd apps/desktop-host/src-tauri; cargo test --test agent_server_supervisor_tests`

预期：Absent、Compatible、Incompatible 测试全部通过。

```powershell
git add apps/desktop-host/src-tauri/Cargo.toml apps/desktop-host/src-tauri/Cargo.lock apps/desktop-host/src-tauri/src/services/health_check.rs apps/desktop-host/src-tauri/tests/agent_server_supervisor_tests.rs
git commit -m "feat(desktop): verify LangGraph server compatibility"
```

### 任务 2：实现固定端口、readiness 和 owned-process 生命周期

**文件：**
- 重写：`apps/desktop-host/src-tauri/src/services/process_supervisor.rs`
- 修改：`apps/desktop-host/src-tauri/src/commands/agent_server.rs`
- 修改：`apps/desktop-host/src-tauri/src/commands/mod.rs`
- 删除：`apps/desktop-host/src-tauri/src/commands/permissions.rs`
- 修改：`apps/desktop-host/src-tauri/src/lib.rs`
- 修改：`apps/desktop-host/src-tauri/tests/agent_server_supervisor_tests.rs`

- [ ] **步骤 1：写 supervisor 状态机测试**

通过注入 `AgentServerCommand` 和 probe closure，覆盖：

- Compatible 直接返回 `Reused`，不 spawn。
- Incompatible 返回错误，不 kill 占用端口的进程。
- Absent 只 spawn 一次，轮询到 Compatible 后返回 `Started`。
- 30 秒 deadline 到期时 kill 自有 child 并返回包含日志路径的错误。
- child 提前退出时返回 exit code 和日志尾部。
- `stop_owned_agent_server()` 只停止 supervisor 自己记录的 child，Reused 服务不受影响。

结构化返回类型：

```rust
#[derive(Debug, Clone, serde::Serialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub enum AgentServerStartResult {
    Reused { version: String },
    Started { version: String, pid: u32 },
}
```

- [ ] **步骤 2：运行并确认当前实现没有 readiness 和 stop**

运行：`cd apps/desktop-host/src-tauri; cargo test --test agent_server_supervisor_tests`

预期：FAIL；当前 spawn 后立即返回，且没有退出清理。

- [ ] **步骤 3：实现 supervisor 状态机**

使用 `tokio::sync::Mutex<Option<OwnedAgentServer>>` 保存 child。启动命令固定追加：

```text
dev --host 127.0.0.1 --port 2024 --no-browser
```

设置 `OPENDESIGN_TOOL_REGISTRY_PATH`，cwd 指向 Agent Server 目录。stdout/stderr 写入 `%APPDATA%\OpenDesign\logs\agent-server.log`，避免 pipe 堵塞并允许启动错误展示日志尾部。每 250ms probe 一次，deadline 为 30 秒。若错误文本包含 `pickle`、`checkpoint`、`cache` 或 `corrupt`，错误必须同时包含实际 `.langgraph_api` 绝对路径和“不自动清理该目录”的提示。

- [ ] **步骤 4：实现 Tauri command 和退出清理**

`start_agent_server` 返回 `Result<AgentServerStartResult, String>`。将 `Builder::run` 改为 `Builder::build` 后处理 `RunEvent::Exit`，调用 `tauri::async_runtime::block_on(stop_owned_agent_server())`。不得根据端口查 PID 或结束未知进程。删除空实现的 `resume_interrupt` Tauri command；MCP 审批由 assistant-ui LangGraph runtime 的 `respondToApproval` 直接恢复 run。

- [ ] **步骤 5：运行 Rust 全套测试并提交**

运行：`cd apps/desktop-host/src-tauri; cargo test`

预期：supervisor 和现有 tool registry 测试全部通过。

```powershell
git add apps/desktop-host/src-tauri/src/services/process_supervisor.rs apps/desktop-host/src-tauri/src/commands/agent_server.rs apps/desktop-host/src-tauri/src/commands/mod.rs apps/desktop-host/src-tauri/src/commands/permissions.rs apps/desktop-host/src-tauri/src/lib.rs apps/desktop-host/src-tauri/tests/agent_server_supervisor_tests.rs
git commit -m "feat(desktop): supervise the local agent server"
```

### 任务 3：定义开发与打包环境的可执行文件解析

**文件：**
- 创建：`apps/agent-server/app/launcher.py`
- 创建：`scripts/build-agent-server-sidecar.ps1`
- 修改：`apps/desktop-host/src-tauri/src/services/process_supervisor.rs`
- 修改：`apps/desktop-host/src-tauri/tauri.conf.json`
- 创建：`apps/desktop-host/src-tauri/tests/agent_server_command_tests.rs`

- [ ] **步骤 1：写 launch spec 路径解析测试**

测试开发模式从仓库根目录解析 `.venv\Scripts\langgraph.exe` 和 `apps\agent-server` cwd；打包模式从 Tauri resource 目录解析 `agent-server\opendesign-agent-server.exe` 与 `agent-server` cwd。两个模式都只允许 host `127.0.0.1` 和 port `2024`。

- [ ] **步骤 2：实现 Python CLI sidecar 入口**

```python
from langgraph_cli.cli import cli


if __name__ == "__main__":
    cli()
```

该文件不新增 HTTP facade，只把官方 `langgraph` console entry point 变成可由 PyInstaller 打包的入口。

- [ ] **步骤 3：实现可重复的 sidecar 构建脚本**

脚本使用根目录 `.venv`：

```powershell
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root ".venv\Scripts\python.exe"
$output = Join-Path $root "apps\desktop-host\src-tauri\resources\agent-server"
& $python -m pip install pyinstaller
& $python -m PyInstaller --noconfirm --clean --onefile `
  --name opendesign-agent-server `
  --collect-all langgraph_api `
  --collect-all langgraph_runtime_inmem `
  --collect-all deepagents `
  --collect-all langchain_deepseek `
  --collect-all langchain_openai `
  --collect-all langchain_tavily `
  --distpath $output `
  (Join-Path $root "apps\agent-server\app\launcher.py")
Copy-Item (Join-Path $root "apps\agent-server\app") (Join-Path $output "app") -Recurse -Force
Copy-Item (Join-Path $root "apps\agent-server\langgraph.json") $output -Force
Copy-Item (Join-Path $root "apps\agent-server\.env.example") $output -Force
```

构建产物目录由 `.gitignore` 忽略，不提交 exe。`tauri.conf.json` 将 `resources/agent-server` 声明为 bundle resource。打包时不复制开发 `.env`、`.langgraph_api` 或任何 key。

- [ ] **步骤 4：定义打包环境配置位置**

打包运行首次启动若 `%APPDATA%\OpenDesign\agent-server\.env` 不存在，则从 `.env.example` 复制空模板后明确失败并显示路径；用户填入后三个必需 key 后再启动。开发模式继续读取 `apps/agent-server/.env`。持久化 cwd 固定到 `%APPDATA%\OpenDesign\agent-server-runtime`，其中的 `langgraph.json` 使用 resource app 的绝对 import path，从而让 `.langgraph_api` 位于可写用户目录而不是安装目录。

- [ ] **步骤 5：运行 command resolver 测试和 sidecar smoke**

运行：`cd apps/desktop-host/src-tauri; cargo test --test agent_server_command_tests`

预期：开发/打包路径和环境文件行为全部通过。

运行：`.\scripts\build-agent-server-sidecar.ps1`

预期：生成 `apps/desktop-host/src-tauri/resources/agent-server/opendesign-agent-server.exe`；执行 `--help` 返回 LangGraph CLI help。该产物不加入 Git。

- [ ] **步骤 6：提交打包生命周期支持**

```powershell
git add apps/agent-server/app/launcher.py scripts/build-agent-server-sidecar.ps1 apps/desktop-host/src-tauri/src/services/process_supervisor.rs apps/desktop-host/src-tauri/tauri.conf.json apps/desktop-host/src-tauri/tests/agent_server_command_tests.rs .gitignore
git commit -m "feat(desktop): package the agent server sidecar"
```

### 任务 4：在前端实现启动门禁、错误展示和重连

**文件：**
- 修改：`apps/desktop-host/src/lib/commands.ts`
- 创建：`apps/desktop-host/src/assistant/connectionState.ts`
- 创建：`apps/desktop-host/src/assistant/ConnectionBanner.tsx`
- 修改：`apps/desktop-host/src/App.tsx`
- 创建：`apps/desktop-host/src/test/connectionState.test.ts`
- 创建：`apps/desktop-host/src/test/AppStartup.test.tsx`

- [ ] **步骤 1：写启动状态机测试**

状态固定为：

```ts
type ConnectionState =
  | { status: "starting" }
  | { status: "ready"; ownership: "started" | "reused"; version: string }
  | { status: "reconnecting"; attempt: number }
  | { status: "error"; message: string };
```

测试 `App` 在 starting 时不挂载 RuntimeProvider；start command 成功后挂载；失败时显示完整后端错误和 Retry；断线时保留界面、显示 reconnect banner，恢复后重新加载当前 thread。

- [ ] **步骤 2：运行并确认当前 App 无启动门禁**

运行：`cd apps/desktop-host; npm test -- connectionState.test.ts AppStartup.test.tsx`

预期：FAIL；当前 `startAgentServer()` 返回 void 且错误只写 console。

- [ ] **步骤 3：实现结构化 command 类型和 App 状态**

```ts
export type AgentServerStartResult =
  | { reused: { version: string } }
  | { started: { version: string; pid: number } };

export function startAgentServer(): Promise<AgentServerStartResult> {
  return invoke("start_agent_server");
}
```

`App` 的启动 effect 使用 AbortController/active flag 防止卸载后 setState。Ready 前显示稳定尺寸的启动界面；Error 显示错误原文和 Retry，不自动清空 `.langgraph_api`。Ready 后才渲染 `RuntimeProvider`。

- [ ] **步骤 4：实现断线重连**

`RuntimeProvider` 的 `onError` 将网络错误写入 connection store。`ConnectionBanner` 以 1s、2s、4s、8s、10s 上限轮询 `/ok` 和 `/assistants/agent`；成功后调用：

```ts
const current = api.threads().getState().mainThreadId;
if (current) await api.threads().switchToThread(current);
```

取消 run 不进入 reconnect；只对 fetch/SSE 网络错误重连。Retry 按钮立即触发一次 probe。

- [ ] **步骤 5：运行前端状态测试并提交**

运行：`cd apps/desktop-host; npm test -- connectionState.test.ts AppStartup.test.tsx`

预期：启动、失败、Retry、断线和恢复测试全部通过。

```powershell
git add apps/desktop-host/src/lib/commands.ts apps/desktop-host/src/assistant/connectionState.ts apps/desktop-host/src/assistant/ConnectionBanner.tsx apps/desktop-host/src/App.tsx apps/desktop-host/src/test/connectionState.test.ts apps/desktop-host/src/test/AppStartup.test.tsx
git commit -m "feat(desktop): gate chat on agent server readiness"
```

### 任务 5：限制 CORS 并验证本地持久化安全

**文件：**
- 修改：`apps/agent-server/langgraph.json`
- 修改：`apps/agent-server/tests/test_langgraph_config.py`
- 创建：`apps/agent-server/tests/integration/test_server_contract.py`
- 创建：`apps/agent-server/tests/integration/test_persistence.py`

- [ ] **步骤 1：扩展 config 测试覆盖 CORS**

要求配置包含：

```json
"http": {
  "cors": {
    "allow_origins": [
      "http://localhost:1420",
      "http://127.0.0.1:1420",
      "http://tauri.localhost",
      "https://tauri.localhost",
      "tauri://localhost"
    ],
    "allow_methods": ["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    "allow_headers": ["content-type", "authorization", "x-api-key", "x-request-id"],
    "allow_credentials": false
  }
}
```

测试还必须断言 origin 不是 `*`，且 `.env`、API key 名和值不出现在 frontend `dist`。

- [ ] **步骤 2：运行并确认 CORS 尚未配置**

运行：`cd apps/agent-server; ..\..\.venv\Scripts\python.exe -m pytest tests/test_langgraph_config.py -v`

预期：FAIL，缺少 `http.cors`。

- [ ] **步骤 3：写 Agent Server 集成 fixture**

fixture 在临时 cwd 启动 `langgraph dev --config <test-config> --host 127.0.0.1 --port <free-port>`，最多等待 30 秒。使用 fake chat model，不读取真实 provider key。测试 `/ok`、`/info`、两个 assistant endpoint、thread create/search/update/delete、run cancel，以及停止/重启后 thread 和 checkpoints 仍从测试专用 `.langgraph_api` 恢复。

测试 teardown 只删除 pytest 创建的临时目录，绝不触碰仓库 `apps/agent-server/.langgraph_api`。

- [ ] **步骤 4：运行 config 和持久化集成测试**

运行：`cd apps/agent-server; ..\..\.venv\Scripts\python.exe -m pytest tests/test_langgraph_config.py tests/integration -v`

预期：服务契约、CRUD、cancel 和重启恢复全部通过。

- [ ] **步骤 5：提交 CORS 与持久化测试**

```powershell
git add apps/agent-server/langgraph.json apps/agent-server/tests/test_langgraph_config.py apps/agent-server/tests/integration
git commit -m "test(agent-server): verify local API persistence"
```

### 任务 6：建立 fake graph 驱动的 Playwright E2E

**文件：**
- 修改：`apps/desktop-host/package.json`
- 修改：`apps/desktop-host/package-lock.json`
- 创建：`apps/desktop-host/playwright.config.ts`
- 创建：`apps/desktop-host/e2e/fixtures/fake_agent.py`
- 创建：`apps/desktop-host/e2e/fixtures/langgraph.json`
- 创建：`apps/desktop-host/e2e/thread-workflows.spec.ts`
- 创建：`apps/desktop-host/e2e/accessibility-layout.spec.ts`

- [ ] **步骤 1：安装 Playwright 并定义 webServer**

运行：

```powershell
cd apps/desktop-host
npm install -D @playwright/test
npx playwright install chromium
```

`playwright.config.ts` 同时启动测试专用 LangGraph server 和 Vite：

```ts
webServer: [
  {
    command: "..\\..\\.venv\\Scripts\\langgraph.exe dev --config e2e/fixtures/langgraph.json --host 127.0.0.1 --port 2024 --no-browser",
    url: "http://127.0.0.1:2024/ok",
    timeout: 30_000,
    reuseExistingServer: false,
  },
  {
    command: "npm run dev",
    url: "http://127.0.0.1:1420",
    timeout: 30_000,
    reuseExistingServer: false,
  },
],
```

为 browser E2E 提供 `VITE_SKIP_TAURI_SUPERVISOR=true`，只跳过 Tauri invoke，不跳过 `/ok` 兼容性 probe。

- [ ] **步骤 2：实现确定性的 fake graph**

fake graph 根据 prompt 产生三种路径：普通文本逐 chunk 回复；含“搜索”时先发名为 `tavily_search` 的 tool call/result，再回复；含“慢速”时持续输出直到取消。另注册 `title` graph，固定返回首条消息前 20 字符。所有消息使用稳定 UUID，保证 edit/reload checkpoint 测试可重复。

- [ ] **步骤 3：写核心 thread 工作流 E2E**

覆盖：创建首个 thread、发送并流式接收、异步标题、选择六个模型、切换 thread 恢复模型、rename、archive、restore、delete confirmation、ToolFallback running/result、Stop、Edit、Reload 和 BranchPicker。每个测试结束清理自己创建的 thread，不清理全局数据目录。

- [ ] **步骤 4：写桌面/移动、滚动和可访问性 E2E**

在 `1440x900` 和 `390x844` 两个 viewport 验证 desktop sidebar/mobile Sheet、ScrollToBottom、向上滚动不被强拉、键盘选择模型、Dialog 焦点恢复、按钮 accessible names、长中英文不溢出或遮挡。对两个 viewport 保存截图并通过 Playwright 检查元素 bounding boxes 不重叠。

- [ ] **步骤 5：运行 E2E 和生产构建**

运行：`cd apps/desktop-host; npx playwright test`

预期：核心流程和响应式/可访问性测试全部通过，无 console error。

运行：`cd apps/desktop-host; npm run build`

预期：生产构建通过。

- [ ] **步骤 6：提交 E2E**

```powershell
git add apps/desktop-host/package.json apps/desktop-host/package-lock.json apps/desktop-host/playwright.config.ts apps/desktop-host/e2e
git commit -m "test(desktop): cover agent thread workflows end to end"
```

### 任务 7：更新真实 smoke 脚本和当前态架构文档

**文件：**
- 修改：`scripts/smoke-core-loop.ps1`
- 修改：`docs/architecture/agent-server-architecture.md`
- 修改：`docs/architecture/desktop-host-frontend-architecture.md`
- 修改：`docs/architecture/desktop-host-tauri-architecture.md`
- 修改：`docs/architecture/windows-desktop-agent-core-loop.md`
- 修改：`docs/architecture/README.md`

- [ ] **步骤 1：重写 smoke 脚本的真实验收顺序**

脚本先检查 `.env` 的 `DEEPSEEK_API_KEY`、`OPENAI_API_KEY`、`TAVILY_API_KEY` 非空；缺失时明确退出并列出变量，不使用 fake key。然后：

1. 启动 RFEM MCP fixture。
2. 启动 Agent Server 并等待 `/ok`、`/assistants/agent`、`/assistants/title`。
3. 通过 LangGraph SDK 创建 thread，分别验证直接回复和一条 Tavily 搜索。
4. 验证 metadata title/last_model 和重启后历史恢复。
5. 运行 Python tests、Vitest、Rust tests、Playwright 和生产 build。
6. finally 中只停止脚本自己启动的进程。

所有 `Start-Process` 使用 `-WindowStyle Hidden`，且不通过跨 shell 路径拼接执行删除或移动。

- [ ] **步骤 2：更新架构文档为实现后的当前态**

文档必须明确：Deep Agents/LangGraph/LangChain 分层、`agent`/`title` 两 graph、native provider models、Auto 规则、官方 TavilySearch、MCP 部分降级、RemoteThreadListAdapter、`.langgraph_api` 本地持久化、生产 PostgreSQL 迁移边界、无 voice/attachment、Tauri fixed-port supervisor、CORS 和 key 边界。删除任何“前端只有单 thread”或“当前包含语音/附件”的旧描述。

- [ ] **步骤 3：运行文档链接和 smoke 前置检查**

运行：`git diff --check`

预期：无空白错误。

运行：`.\scripts\smoke-core-loop.ps1`

预期：填入真实 key 时完整通过；未填 key 时在启动任何进程前明确失败，并列出缺失变量。

- [ ] **步骤 4：提交 smoke 和文档**

```powershell
git add scripts/smoke-core-loop.ps1 docs/architecture
git commit -m "docs: document the desktop agent MVP"
```

### 任务 8：执行最终生产门禁

**文件：**
- 不新增文件

- [ ] **步骤 1：运行后端测试和依赖检查**

运行：`cd apps/agent-server; ..\..\.venv\Scripts\python.exe -m pytest -v`

预期：全部通过。

运行：`cd apps/agent-server; ..\..\.venv\Scripts\python.exe -m pip check`

预期：`No broken requirements found.`

- [ ] **步骤 2：运行前端测试、E2E 和构建**

运行：`cd apps/desktop-host; npm test`

预期：全部通过。

运行：`cd apps/desktop-host; npx playwright test`

预期：桌面和移动项目全部通过。

运行：`cd apps/desktop-host; npm run build`

预期：构建成功。

- [ ] **步骤 3：运行 Rust 测试和检查**

运行：`cd apps/desktop-host/src-tauri; cargo test`

预期：全部通过。

运行：`cd apps/desktop-host/src-tauri; cargo check`

预期：无 error。

- [ ] **步骤 4：启动本地开发服务供人工验收**

若 2024 已有兼容服务则复用，否则从 `apps/agent-server` 启动 LangGraph；再从 `apps/desktop-host` 启动 `npm run dev`。人工访问 `http://127.0.0.1:1420`，验证真实模型、Tavily 和 thread persistence。测试完停止本次任务启动的服务，不停止复用服务。

- [ ] **步骤 5：检查 Git 边界**

运行：`git status --short`

预期：没有 `.env`、`.langgraph_api`、PyInstaller sidecar、Playwright screenshot 或真实 key 被 staged；讨论阶段的既有未提交文件只在其所属任务中被明确替换后才提交。

## MVP 最终验收门禁

- [ ] Desktop Host 只在服务兼容时复用 2024，绝不结束未知进程。
- [ ] 自有 server 在 30 秒内 Ready，应用退出时被停止。
- [ ] assistant-ui runtime 仅在 Ready 后挂载，断线后可恢复当前 thread。
- [ ] 直接回复、Tavily、MCP 降级、Stop、Edit/Reload/Branch 均可验证。
- [ ] title、历史、模型和 checkpoint 在重启后恢复。
- [ ] `.langgraph_api` 异常只报告，不被应用自动清理。
- [ ] API key 不进入前端 bundle、thread metadata、run context 或日志。
- [ ] Python、Vitest、Playwright、Rust 和 build 全部门禁通过。
