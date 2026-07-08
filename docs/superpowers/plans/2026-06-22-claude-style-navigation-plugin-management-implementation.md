# Claude 风格导航与插件管理 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 为 OpenDesign Desktop Host 实现 Claude 风格桌面导航、可折叠历史记录，以及可真实安装和管理 Dlubal RFEM MCP 的可扩展插件工作区。

**Architecture:** React 侧增加轻量应用导航状态和三栏 App Shell，assistant-ui 继续独立管理线程；Tauri 侧增加插件目录与幂等安装 command，Tool Registry 继续作为已安装状态和工具开关的事实来源。首版运行时由 RFEM adapter 实现，但目录协议和页面组件保持多插件结构。

**Tech Stack:** React 19、TypeScript、assistant-ui 0.14、Tailwind CSS 4、Tauri 2、Rust、Vitest、Testing Library、Cargo test。

---

## 文件结构

### 新建

- `apps/desktop-host/src/navigation/AppNavigation.tsx`：应用内部页面、选中插件、前进/后退和主侧栏状态。
- `apps/desktop-host/src/shell/WindowTitleBar.tsx`：Tauri 窗口控制和导航按钮。
- `apps/desktop-host/src/shell/PrimarySidebar.tsx`：New chat、插件、可折叠历史和底部预留入口。
- `apps/desktop-host/src/plugins/PluginCatalogSidebar.tsx`：可安装插件目录。
- `apps/desktop-host/src/plugins/PluginDetailsView.tsx`：安装、启停、工具和调用记录详情。
- `apps/desktop-host/src/lib/pluginCatalog.ts`：前端插件目录类型与查询函数。
- `apps/desktop-host/src-tauri/src/domain/plugin_catalog.rs`：Rust 插件目录 DTO。
- `apps/desktop-host/src-tauri/src/services/plugin_catalog.rs`：目录读取和安装状态派生。
- `apps/desktop-host/src-tauri/tests/plugin_catalog_tests.rs`：目录、安装和幂等测试。
- `apps/desktop-host/src/test/AppNavigation.test.tsx`：导航 reducer 与历史测试。
- `apps/desktop-host/src/test/WindowTitleBar.test.tsx`：窗口按钮和禁用状态测试。
- `apps/desktop-host/src/test/PrimarySidebar.test.tsx`：主侧栏和历史折叠测试。
- `apps/desktop-host/src/test/PluginWorkspace.test.tsx`：插件目录与详情交互测试。

### 修改

- `apps/desktop-host/src-tauri/src/domain/mod.rs`：导出插件目录领域类型。
- `apps/desktop-host/src-tauri/src/services/mod.rs`：导出插件目录服务。
- `apps/desktop-host/src-tauri/src/services/rfem_runtime.rs`：拆分不依赖密钥的安装时运行检查。
- `apps/desktop-host/src-tauri/src/commands/mcp_servers.rs`：增加目录、安装 command，并阻止未安装插件启动。
- `apps/desktop-host/src-tauri/src/lib.rs`：注册新增 command。
- `apps/desktop-host/src-tauri/tauri.conf.json`：关闭系统装饰并设置窗口最小尺寸。
- `apps/desktop-host/src-tauri/capabilities/default.json`：显式允许窗口拖动和控制。
- `apps/desktop-host/src/lib/commands.ts`：增加类型化插件目录和安装调用。
- `apps/desktop-host/src/mcp/ToolRegistryProvider.tsx`：管理目录、安装中状态和安装动作。
- `apps/desktop-host/src/components/assistant-ui/thread-list.tsx`：改为纯历史列表并报告线程选择。
- `apps/desktop-host/src/assistant/AssistantShell.tsx`：组合顶栏、主侧栏、插件侧栏和内容区。
- `apps/desktop-host/src/App.tsx`：挂载导航 provider，并把 Composer 详情入口连接到插件页。
- `apps/desktop-host/src/index.css`：桌面壳层尺寸、拖动区域、窄窗口和减少动画规则。
- `apps/desktop-host/src/test/AssistantShell.test.tsx`：更新壳层结构断言。
- `apps/desktop-host/src/test/ToolRegistryProvider.test.tsx`：增加目录加载和安装状态测试。
- `docs/architecture/desktop-host-frontend-architecture.md`：记录新 App Shell 与插件工作区。
- `docs/architecture/desktop-host-tauri-architecture.md`：记录插件目录和安装 command。

## Task 1：建立 Tauri 插件目录与安装运行时

**Files:**
- Create: `apps/desktop-host/src-tauri/src/domain/plugin_catalog.rs`
- Create: `apps/desktop-host/src-tauri/src/services/plugin_catalog.rs`
- Create: `apps/desktop-host/src-tauri/tests/plugin_catalog_tests.rs`
- Modify: `apps/desktop-host/src-tauri/src/domain/mod.rs`
- Modify: `apps/desktop-host/src-tauri/src/services/mod.rs`
- Modify: `apps/desktop-host/src-tauri/src/services/rfem_runtime.rs`

- [ ] **Step 1：先写安装运行时和目录派生的失败测试**

在 `plugin_catalog_tests.rs` 创建临时插件包和 registry，覆盖“未安装”“已安装”和重复注册保留工具开关：

```rust
use std::{fs, path::PathBuf};

use opendesign_desktop_host::services::{
    plugin_catalog::{install_plugin_with_runtime, list_plugins_from},
    rfem_runtime::RfemInstallRuntime,
    tool_registry_store::ToolRegistryStore,
};

const RFEM_ID: &str = "dlubal-rfem-mcp_server";

fn copy_rfem_package(target: &std::path::Path) {
    fs::create_dir_all(target.join("dlubal_rfem_mcp_server")).expect("package");
    let source = PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../../../packages/mcp-providers/dlubal-rfem/manifest.json");
    fs::copy(source, target.join("manifest.json")).expect("manifest");
    fs::write(target.join("server.py"), "").expect("server");
}

#[tokio::test]
async fn catalog_moves_from_not_installed_to_installed_idempotently() {
    let temp = tempfile::tempdir().expect("temp");
    let package = temp.path().join("dlubal-rfem");
    copy_rfem_package(&package);
    let python = temp.path().join("python.exe");
    fs::write(&python, "").expect("python");
    let store = ToolRegistryStore::new(temp.path().join("current.json"));

    let before = list_plugins_from(&store, &package).expect("catalog");
    assert_eq!(before[0].install_state, "not_installed");

    let runtime = RfemInstallRuntime { python, package_dir: package.clone() };
    install_plugin_with_runtime(RFEM_ID, &runtime, &store, false)
        .await
        .expect("install");
    store
        .set_tool_enabled(RFEM_ID, "dlubal_rfem_run_calculation", false)
        .expect("disable");
    install_plugin_with_runtime(RFEM_ID, &runtime, &store, false)
        .await
        .expect("repeat install");

    let after = list_plugins_from(&store, &package).expect("catalog");
    assert_eq!(after[0].install_state, "installed");
    let snapshot = store.read_or_default().expect("registry");
    assert!(!snapshot.tools.iter().find(|tool| tool.name == "dlubal_rfem_run_calculation").unwrap().enabled);
}
```

`false` 只在测试中跳过真实 Python import，生产 command 必须传 `true`。

- [ ] **Step 2：运行测试并确认缺少模块**

Run:

```powershell
cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo test --test plugin_catalog_tests
```

Expected: FAIL，错误包含 `could not find plugin_catalog` 或 `RfemInstallRuntime` 未定义。

- [ ] **Step 3：实现目录 DTO、安装运行时和目录服务**

`domain/plugin_catalog.rs`：

```rust
use serde::Serialize;

#[derive(Debug, Clone, Serialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub struct PluginCatalogEntry {
    pub id: String,
    pub name: String,
    pub version: String,
    pub description: String,
    pub kind: String,
    pub install_state: String,
}
```

在 `rfem_runtime.rs` 增加 `RfemInstallRuntime`、`resolve_rfem_install_runtime()` 和 `resolve_rfem_install_runtime_from()`。安装 preflight 只验证包、Python 和 import，不读取 `.env`：

```rust
#[derive(Debug, Clone)]
pub struct RfemInstallRuntime {
    pub python: PathBuf,
    pub package_dir: PathBuf,
}

impl RfemInstallRuntime {
    pub fn manifest_path(&self) -> PathBuf { self.package_dir.join("manifest.json") }

    pub async fn preflight(&self) -> Result<()> {
        let status = Command::new(&self.python)
            .arg("-c")
            .arg("from fastmcp import FastMCP; from dlubal.api.rfem.application import Application; from dlubal_rfem_mcp_server.app import create_app")
            .current_dir(&self.package_dir)
            .status()
            .await
            .context("Failed to execute RFEM MCP install preflight")?;
        if status.success() { Ok(()) } else { Err(anyhow!("RFEM MCP Python import preflight failed")) }
    }
}
```

`services/plugin_catalog.rs`：

```rust
use std::path::Path;
use anyhow::{anyhow, Result};
use crate::{
    domain::{mcp_manifest::McpManifest, plugin_catalog::PluginCatalogEntry, tool_manifest::ToolRegistrySnapshot},
    services::{rfem_runtime::RfemInstallRuntime, tool_registry_store::ToolRegistryStore},
};

pub const RFEM_PROVIDER_ID: &str = "dlubal-rfem-mcp_server";

pub fn list_plugins_from(store: &ToolRegistryStore, package_dir: &Path) -> Result<Vec<PluginCatalogEntry>> {
    let manifest = McpManifest::from_path(&package_dir.join("manifest.json"))?;
    let registry = store.read_or_default()?;
    let installed = registry.providers.iter().any(|provider| provider.id == manifest.id);
    Ok(vec![PluginCatalogEntry {
        id: manifest.id,
        name: manifest.name,
        version: manifest.version,
        description: manifest.description,
        kind: "mcp".to_string(),
        install_state: if installed { "installed" } else { "not_installed" }.to_string(),
    }])
}

pub async fn install_plugin_with_runtime(
    plugin_id: &str,
    runtime: &RfemInstallRuntime,
    store: &ToolRegistryStore,
    run_preflight: bool,
) -> Result<ToolRegistrySnapshot> {
    if plugin_id != RFEM_PROVIDER_ID { return Err(anyhow!("Unsupported plugin: {plugin_id}")); }
    if run_preflight { runtime.preflight().await?; }
    let manifest = McpManifest::from_path(&runtime.manifest_path())?;
    store.register_manifest(&manifest, None, "stopped")
}
```

同时从 `domain/mod.rs` 和 `services/mod.rs` 导出新模块。

- [ ] **Step 4：运行目录测试和现有运行时测试**

Run:

```powershell
cargo test --test plugin_catalog_tests
cargo test --test rfem_runtime_tests
```

Expected: 两组测试全部 PASS。

- [ ] **Step 5：提交后端目录基础**

```powershell
git add apps/desktop-host/src-tauri/src/domain/plugin_catalog.rs apps/desktop-host/src-tauri/src/domain/mod.rs apps/desktop-host/src-tauri/src/services/plugin_catalog.rs apps/desktop-host/src-tauri/src/services/mod.rs apps/desktop-host/src-tauri/src/services/rfem_runtime.rs apps/desktop-host/src-tauri/tests/plugin_catalog_tests.rs
git commit -m "feat: add local plugin catalog service"
```

## Task 2：暴露插件安装 command 并收紧启动语义

**Files:**
- Modify: `apps/desktop-host/src-tauri/src/commands/mcp_servers.rs`
- Modify: `apps/desktop-host/src-tauri/src/lib.rs`
- Modify: `apps/desktop-host/src-tauri/tests/mcp_command_tests.rs`

- [ ] **Step 1：写“未安装不可启动”和安装后可见的失败测试**

在 `mcp_command_tests.rs` 增加纯 store 测试，调用可注入依赖的 command helper：

```rust
#[tokio::test]
async fn start_rejects_provider_missing_from_registry() {
    let temp = tempfile::tempdir().expect("temp");
    let store = ToolRegistryStore::new(temp.path().join("current.json"));
    let error = require_installed_provider(&store, "dlubal-rfem-mcp_server")
        .expect_err("not installed").to_string();
    assert!(error.contains("not installed"));
}
```

- [ ] **Step 2：运行测试确认 helper 尚未定义**

Run: `cargo test --test mcp_command_tests`

Expected: FAIL，`require_installed_provider` 未定义。

- [ ] **Step 3：实现并注册 command**

在 `commands/mcp_servers.rs` 增加：

```rust
#[tauri::command]
pub async fn list_plugins() -> Result<Vec<PluginCatalogEntry>, String> {
    list_plugins_from(
        &ToolRegistryStore::new(default_tool_registry_path()),
        &default_rfem_package_dir(),
    ).map_err(|error| error.to_string())
}

#[tauri::command]
pub async fn install_plugin(plugin_id: String) -> Result<ToolRegistrySnapshot, String> {
    let runtime = resolve_rfem_install_runtime().map_err(|error| error.to_string())?;
    install_plugin_with_runtime(
        &plugin_id,
        &runtime,
        &ToolRegistryStore::new(default_tool_registry_path()),
        true,
    ).await.map_err(|error| error.to_string())
}

pub fn require_installed_provider(store: &ToolRegistryStore, provider_id: &str) -> Result<()> {
    let installed = store.read_or_default()?.providers.iter().any(|provider| provider.id == provider_id);
    if installed { Ok(()) } else { Err(anyhow!("Plugin is not installed: {provider_id}")) }
}
```

在 `start_mcp_server()` 解析运行时前调用 `require_installed_provider`，并移除启动、停止和健康检查路径中自动注册 manifest 的行为。把 `list_plugins` 和 `install_plugin` 加入 `lib.rs` 的 `generate_handler!`。

- [ ] **Step 4：运行 Rust 回归**

Run:

```powershell
cargo test --test mcp_command_tests
cargo test --test plugin_catalog_tests
cargo check
```

Expected: 全部 PASS，`cargo check` 无错误。

- [ ] **Step 5：提交 command**

```powershell
git add apps/desktop-host/src-tauri/src/commands/mcp_servers.rs apps/desktop-host/src-tauri/src/lib.rs apps/desktop-host/src-tauri/tests/mcp_command_tests.rs
git commit -m "feat: expose plugin install commands"
```

## Task 3：接入前端插件目录状态

**Files:**
- Create: `apps/desktop-host/src/lib/pluginCatalog.ts`
- Modify: `apps/desktop-host/src/lib/commands.ts`
- Modify: `apps/desktop-host/src/mcp/ToolRegistryProvider.tsx`
- Modify: `apps/desktop-host/src/test/ToolRegistryProvider.test.tsx`

- [ ] **Step 1：扩展 Provider 测试，先断言目录和安装动作**

在 command mock 中加入 `listPlugins` 和 `installPlugin`，Harness 输出目录状态并提供安装按钮：

```tsx
<div>catalog:{registry.catalog.map((plugin) => `${plugin.id}:${plugin.installState}`).join(",")}</div>
<div>installing:{registry.installingProviderId ?? "-"}</div>
<button type="button" onClick={() => registry.installProvider(RFEM_PROVIDER_ID)}>install</button>
```

测试断言挂载调用 `listPlugins()`，点击安装调用 `installPlugin(RFEM_PROVIDER_ID)`，并在完成后重新加载目录。

- [ ] **Step 2：运行单测确认类型和方法缺失**

Run: `npm test -- src/test/ToolRegistryProvider.test.tsx`

Expected: FAIL，缺少 `catalog`、`installProvider`、`listPlugins`。

- [ ] **Step 3：实现类型、command 和 Provider 状态**

`lib/pluginCatalog.ts`：

```ts
export type PluginInstallState = "not_installed" | "installed";

export type PluginCatalogEntry = {
  id: string;
  name: string;
  version: string;
  description: string;
  kind: "mcp" | "native" | "frontend";
  installState: PluginInstallState;
};
```

`lib/commands.ts`：

```ts
export function listPlugins(): Promise<PluginCatalogEntry[]> {
  return invoke("list_plugins");
}

export function installPlugin(pluginId: string): Promise<ToolRegistrySnapshot> {
  return invoke("install_plugin", { pluginId });
}
```

在 `ToolRegistryContextValue` 增加：

```ts
catalog: PluginCatalogEntry[];
installingProviderId: string | null;
installProvider: (pluginId: string) => Promise<void>;
```

初始化时并行获取 registry、catalog 和 history。安装时设置 `installingProviderId`，调用 command，更新 registry，重新获取 catalog，失败时保留旧快照并写入 `error`，最后清空安装中状态。

- [ ] **Step 4：运行 Provider 测试和 TypeScript 构建**

Run:

```powershell
npm test -- src/test/ToolRegistryProvider.test.tsx
npm run build
```

Expected: 测试 PASS，TypeScript 和 Vite 构建成功。

- [ ] **Step 5：提交目录状态**

```powershell
git add apps/desktop-host/src/lib/pluginCatalog.ts apps/desktop-host/src/lib/commands.ts apps/desktop-host/src/mcp/ToolRegistryProvider.tsx apps/desktop-host/src/test/ToolRegistryProvider.test.tsx
git commit -m "feat: manage plugin catalog state"
```

## Task 4：实现应用内部导航与线程恢复

**Files:**
- Create: `apps/desktop-host/src/navigation/AppNavigation.tsx`
- Create: `apps/desktop-host/src/test/AppNavigation.test.tsx`
- Modify: `apps/desktop-host/src/components/assistant-ui/thread-list.tsx`

- [ ] **Step 1：写导航 reducer 失败测试**

覆盖聊天、插件、插件选择、后退、前进和纯折叠不进入历史：

```tsx
function Harness() {
  const nav = useAppNavigation();
  return <>
    <output>{JSON.stringify(nav.location)}</output>
    <button onClick={() => nav.openPlugin("dlubal-rfem-mcp_server")}>plugin</button>
    <button onClick={() => nav.openChat("thread-2")}>thread</button>
    <button onClick={nav.goBack}>back</button>
    <button onClick={nav.goForward}>forward</button>
    <button onClick={nav.toggleSidebar}>sidebar</button>
  </>;
}
```

断言 `plugin → thread → back → back → forward` 恢复正确位置，且 `toggleSidebar` 不改变 `canGoBack`。

- [ ] **Step 2：运行测试确认导航模块缺失**

Run: `npm test -- src/test/AppNavigation.test.tsx`

Expected: FAIL，无法导入 `AppNavigation`。

- [ ] **Step 3：实现小型 reducer 和 Context**

核心类型和状态固定为：

```ts
export type AppLocation =
  | { surface: "chat"; threadId?: string }
  | { surface: "plugins"; pluginId?: string };

type NavigationState = {
  location: AppLocation;
  past: AppLocation[];
  future: AppLocation[];
  sidebarOpen: boolean;
};
```

`navigate` 在目标不同于当前位置时把当前位置压入 `past` 并清空 `future`；`goBack` 和 `goForward` 对称移动；`toggleSidebar` 只切换布尔值。Provider 暴露 `openChat(threadId?)`、`openPlugin(pluginId?)`、`goBack`、`goForward`、`canGoBack`、`canGoForward` 和 `toggleSidebar`。

修改 `ThreadList` 接收 `onSelectThread(id)`；在每个 `ThreadListItem` 内通过 `useAuiState((s) => s.threadListItem.id)` 获取 ID，并在 Trigger 点击时报告选择。删除原有 `ThreadListNew`，避免与主侧栏 New chat 重复。

- [ ] **Step 4：运行导航和 ThreadList 相关测试**

Run:

```powershell
npm test -- src/test/AppNavigation.test.tsx src/test/langGraphThreadList.test.tsx
npm run build
```

Expected: 测试和构建全部 PASS。

- [ ] **Step 5：提交导航状态**

```powershell
git add apps/desktop-host/src/navigation/AppNavigation.tsx apps/desktop-host/src/test/AppNavigation.test.tsx apps/desktop-host/src/components/assistant-ui/thread-list.tsx
git commit -m "feat: add desktop navigation history"
```

## Task 5：实现自定义窗口顶栏和 Claude 风格主侧栏

**Files:**
- Create: `apps/desktop-host/src/shell/WindowTitleBar.tsx`
- Create: `apps/desktop-host/src/shell/PrimarySidebar.tsx`
- Create: `apps/desktop-host/src/test/WindowTitleBar.test.tsx`
- Create: `apps/desktop-host/src/test/PrimarySidebar.test.tsx`
- Modify: `apps/desktop-host/src-tauri/tauri.conf.json`
- Modify: `apps/desktop-host/src-tauri/capabilities/default.json`

- [ ] **Step 1：写顶栏和侧栏失败测试**

mock `@tauri-apps/api/window` 的 `getCurrentWindow()`，断言三个窗口 command：

```tsx
expect(screen.getAllByRole("button").map((button) => button.getAttribute("aria-label")))
  .toEqual(["折叠侧栏", "后退", "前进", "最小化", "最大化或还原", "关闭"]);
await user.click(screen.getByRole("button", { name: "最小化" }));
expect(mockWindow.minimize).toHaveBeenCalledOnce();
```

侧栏测试断言 New chat、插件、历史记录、用户资料、设置存在；点击历史记录切换 `aria-expanded` 和列表可见性。

- [ ] **Step 2：运行测试确认组件缺失**

Run: `npm test -- src/test/WindowTitleBar.test.tsx src/test/PrimarySidebar.test.tsx`

Expected: FAIL，组件文件不存在。

- [ ] **Step 3：实现窗口顶栏**

`WindowTitleBar` 使用 `PanelLeftClose/PanelLeftOpen`、`ArrowLeft`、`ArrowRight`、`Minus`、`Square`、`X` 图标。窗口操作调用：

```ts
const window = getCurrentWindow();
void window.minimize();
void window.toggleMaximize();
void window.close();
```

拖动区使用 `data-tauri-drag-region`，按钮区不得携带该属性。后退和前进按钮分别使用导航的 `canGoBack` 和 `canGoForward`。

- [ ] **Step 4：实现主侧栏**

`PrimarySidebar` 通过 `useAui()` 调用：

```ts
const aui = useAui();
const newChat = () => {
  aui.threads().switchToNewThread();
  navigation.openChat();
};
```

历史区使用项目现有 `Collapsible`，默认展开；触发器带 `aria-expanded`，内容包含 `ThreadList onSelectThread={(id) => navigation.openChat(id)}`。底部两个预留按钮只触发可选 callback，不创建页面。

- [ ] **Step 5：启用无边框窗口和窗口权限**

`tauri.conf.json` 主窗口增加：

```json
"decorations": false,
"minWidth": 820,
"minHeight": 620
```

`capabilities/default.json` 的 permissions 显式加入：

```json
"core:window:allow-minimize",
"core:window:allow-toggle-maximize",
"core:window:allow-close",
"core:window:allow-start-dragging"
```

- [ ] **Step 6：运行测试和 Tauri 配置检查**

Run:

```powershell
npm test -- src/test/WindowTitleBar.test.tsx src/test/PrimarySidebar.test.tsx
npm run build
cd src-tauri
cargo check
```

Expected: 测试、前端构建和 Rust 检查全部 PASS。

- [ ] **Step 7：提交壳层组件**

```powershell
git add apps/desktop-host/src/shell apps/desktop-host/src/test/WindowTitleBar.test.tsx apps/desktop-host/src/test/PrimarySidebar.test.tsx apps/desktop-host/src-tauri/tauri.conf.json apps/desktop-host/src-tauri/capabilities/default.json
git commit -m "feat: add Claude-style desktop chrome"
```

## Task 6：实现插件目录侧栏和详情页

**Files:**
- Create: `apps/desktop-host/src/plugins/PluginCatalogSidebar.tsx`
- Create: `apps/desktop-host/src/plugins/PluginDetailsView.tsx`
- Create: `apps/desktop-host/src/test/PluginWorkspace.test.tsx`

- [ ] **Step 1：写插件工作区失败测试**

用 mock ToolRegistry context 提供 RFEM 目录，分别覆盖未安装和运行中：

```tsx
expect(screen.getByRole("navigation", { name: "插件目录" })).toHaveTextContent("Dlubal RFEM");
expect(screen.getByRole("button", { name: "安装 Dlubal RFEM" })).toBeEnabled();
await user.click(screen.getByRole("button", { name: "安装 Dlubal RFEM" }));
expect(installProvider).toHaveBeenCalledWith("dlubal-rfem-mcp_server");
```

运行中状态断言停止、重新检查、工具开关和最近调用均可访问；错误状态显示错误摘要和重试启动。

- [ ] **Step 2：运行测试确认组件缺失**

Run: `npm test -- src/test/PluginWorkspace.test.tsx`

Expected: FAIL，插件工作区组件不存在。

- [ ] **Step 3：实现插件目录侧栏**

目录组件从 `useToolRegistry().catalog` 渲染条目，通过 `aria-current` 和浅灰背景表达选中状态。条目状态规则：安装中优先显示“安装中”；未安装显示“未安装”；已安装时显示 provider 的 `providerStatusLabel`。

- [ ] **Step 4：实现详情页完整状态**

`PluginDetailsView` 根据 catalog 条目和 provider 派生操作：

```ts
const isInstalled = plugin.installState === "installed";
const isInstalling = registry.installingProviderId === plugin.id;
const isRunning = provider?.status === "running" || provider?.status === "starting";
```

未安装显示安装按钮；已安装且未运行显示启动或重试；运行中显示停止；已安装始终显示重新检查。详情复用 `McpStatusBadge` 和 `McpToolList`，调用记录按 `providerId` 过滤。所有异步按钮在 `isMutating` 或安装中禁用。

- [ ] **Step 5：运行插件工作区测试**

Run:

```powershell
npm test -- src/test/PluginWorkspace.test.tsx src/test/McpProviderSheet.test.tsx
npm run build
```

Expected: 新工作区与现有 MCP 详情测试均 PASS，构建成功。

- [ ] **Step 6：提交插件工作区**

```powershell
git add apps/desktop-host/src/plugins apps/desktop-host/src/test/PluginWorkspace.test.tsx
git commit -m "feat: add plugin catalog workspace"
```

## Task 7：集成 App Shell、线程恢复和响应式布局

**Files:**
- Modify: `apps/desktop-host/src/App.tsx`
- Modify: `apps/desktop-host/src/assistant/AssistantShell.tsx`
- Modify: `apps/desktop-host/src/index.css`
- Modify: `apps/desktop-host/src/test/AssistantShell.test.tsx`

- [ ] **Step 1：先更新 AssistantShell 集成测试**

测试必须断言：

```tsx
expect(screen.getByRole("banner", { name: "窗口控制栏" })).toBeInTheDocument();
expect(screen.getByRole("navigation", { name: "主导航" })).toBeInTheDocument();
expect(screen.queryByRole("navigation", { name: "插件目录" })).not.toBeInTheDocument();
await user.click(screen.getByRole("button", { name: "插件" }));
expect(screen.getByRole("navigation", { name: "插件目录" })).toBeInTheDocument();
expect(screen.getByRole("main", { name: "插件详情" })).toBeInTheDocument();
```

另加侧栏折叠断言：点击顶栏折叠按钮后，主导航不可见，但插件详情仍保留。

- [ ] **Step 2：运行测试确认旧壳层不满足结构**

Run: `npm test -- src/test/AssistantShell.test.tsx`

Expected: FAIL，缺少 banner、插件目录和详情区域。

- [ ] **Step 3：组合 App 和 Shell**

`App.tsx` provider 顺序固定为：

```tsx
<RuntimeProvider>
  <ToolRegistryProvider>
    <AppNavigationProvider>
      <DesktopApp />
    </AppNavigationProvider>
  </ToolRegistryProvider>
</RuntimeProvider>
```

`DesktopApp` 把 Composer “进入详情”回调连接到 `navigation.openPlugin(providerId)`。`AssistantShell` 顶部渲染 `WindowTitleBar`，下方按导航状态渲染 `PrimarySidebar`、条件式 `PluginCatalogSidebar`，以及 `ThreadView` 或 `PluginDetailsView`。

在线程位置恢复时使用：

```ts
const aui = useAui();
const mainThreadId = useAuiState((s) => s.threads.mainThreadId);
useEffect(() => {
  if (location.surface === "chat" && location.threadId && location.threadId !== mainThreadId) {
    aui.threads().switchToThread(location.threadId);
  }
}, [aui, location, mainThreadId]);
```

- [ ] **Step 4：添加布局 token 和窄窗口行为**

`index.css` 定义 `--titlebar-height: 40px`、`--primary-sidebar-width: 260px`、`--plugin-sidebar-width: 280px`。主侧栏使用宽度和透明度过渡；在 `max-width: 900px` 时插件目录改为内容区左侧绝对定位层，并给详情页提供“显示/隐藏插件目录”按钮；在 `prefers-reduced-motion: reduce` 时取消过渡。

必须保持 `body`、`#root` 和 App Shell 为固定窗口高度，只有线程列表、消息区、插件详情和工具列表各自在自己的滚动容器中滚动。

- [ ] **Step 5：运行前端完整测试和构建**

Run:

```powershell
npm test
npm run build
```

Expected: 全部 Vitest PASS，TypeScript 和 Vite 构建成功；现有未提交的 Thread、模型选择器和 Composer 相关测试仍通过。

- [ ] **Step 6：提交集成**

```powershell
git add apps/desktop-host/src/App.tsx apps/desktop-host/src/assistant/AssistantShell.tsx apps/desktop-host/src/index.css apps/desktop-host/src/test/AssistantShell.test.tsx
git commit -m "feat: integrate plugin desktop shell"
```

## Task 8：更新架构文档并完成端到端验证

**Files:**
- Modify: `docs/architecture/desktop-host-frontend-architecture.md`
- Modify: `docs/architecture/desktop-host-tauri-architecture.md`

- [ ] **Step 1：更新架构事实**

前端文档记录 AppNavigation、三栏 Shell、插件目录和 Composer 详情入口；Tauri 文档记录 `list_plugins`、`install_plugin`、安装与启动边界、幂等语义和 Tool Registry 持久化。删除“没有 provider marketplace/只能固定启动”的过时描述，明确首版目录仍只有 RFEM。

- [ ] **Step 2：运行所有自动验证**

Run:

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test
npm run build
cd src-tauri
cargo test
cargo check
```

Expected: 所有命令退出码为 0；不得以只运行单测子集代替此步骤。

- [ ] **Step 3：启动应用并验证核心交互**

Run:

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm run tauri dev
```

在真实 Tauri 窗口中依次验证：折叠/展开主侧栏、折叠/展开历史、New chat、线程切换、插件页、RFEM 安装、启动、工具开关、停止、后退和前进、最小化、最大化和关闭。

- [ ] **Step 4：执行视觉对照**

在用户明确允许的浏览器自动化方式可用时，使用 1540×800 和 900×700 两个视口截图；否则使用 Tauri 窗口截图并记录该限制。用 `view_image` 同时检查参考图和最新实现图，至少对照：按钮顺序、顶栏高度、主侧栏宽度、插件侧栏宽度、选中背景、字体层级、边框、留白、滚动区域和窄窗口无遮挡。

允许的首屏文字只包括设计规格中的 New chat、插件、历史记录、用户资料、设置和现有聊天内容；发现新增装饰性文案必须删除或在交付中列为有意偏差。

- [ ] **Step 5：修复对照中发现的可见偏差并重复验证**

每个偏差记录为“参考证据 → 当前证据 → 修复”，修复后重新运行受影响测试和 `npm run build`。完成条件是无裁切、无水平溢出、无不可点击控制、无明显视觉漂移。

- [ ] **Step 6：提交文档与最终修复**

```powershell
git add docs/architecture/desktop-host-frontend-architecture.md docs/architecture/desktop-host-tauri-architecture.md apps/desktop-host
git commit -m "docs: document plugin desktop shell"
```

提交前用 `git diff --cached --name-only` 确认没有把任务开始前就存在的无关修改误纳入提交。

## 最终验收清单

- [ ] 顶栏左侧只有折叠、后退、前进，右侧窗口按钮功能正常。
- [ ] 主侧栏可完全隐藏，New chat、插件、可折叠历史和底部预留入口存在。
- [ ] 插件页为主侧栏、插件目录、详情内容三栏结构。
- [ ] RFEM 安装真实执行包、Python 和 import 检查；安装不自动启动且不要求 API key。
- [ ] 安装状态重启后保留，未安装插件不能启动，重复安装保留工具开关。
- [ ] RFEM 启动、停止、健康检查、工具开关和调用记录功能正常。
- [ ] 后退/前进恢复聊天线程或插件位置，折叠操作不污染历史。
- [ ] 桌面和窄窗口无裁切、溢出或不可达操作。
- [ ] 前端、Rust 全量测试和构建通过。
- [ ] 当前工作区原有未提交改动未被覆盖或误提交。
