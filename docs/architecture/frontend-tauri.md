# Desktop 壳层架构（src-tauri）

## 1. 设计目标

`src-tauri` 目录负责桌面壳层能力，目标是：

- 在桌面端托管 Web 前端。
- 启动并管理本地 Python 后端 sidecar 进程。
- 以最小权限模型开放必要系统能力。
- 统一开发态与打包态行为。

## 2. 架构原则

1. 壳层最小职责

- 不承载聊天业务状态与协议细节。
- 仅负责窗口、进程、权限、打包。

2. sidecar 生命周期托管

- 启动应用时尝试拉起 backend sidecar。
- 关闭窗口时主动 kill 子进程，避免孤儿进程。

3. 配置驱动

- 开发态 URL、构建产物路径、窗口参数、打包目标通过配置文件声明。

4. 最小权限

- 默认仅允许 shell spawn/kill，不开放无关权限。

## 3. 分层设计（覆盖 src-tauri 主要目录）

### 3.1 入口与运行时层（`src-tauri/src`）

职责：

- 初始化 Tauri App。
- 注册 shell 插件。
- 管理 sidecar 进程状态。

关键文件：

- `src-tauri/src/main.rs`

### 3.2 构建配置层

职责：

- 声明 Rust 依赖和构建脚本。
- 定义桌面应用元数据、窗口、开发/打包行为。

关键文件：

- `src-tauri/Cargo.toml`
- `src-tauri/build.rs`
- `src-tauri/tauri.conf.json`

### 3.3 权限与能力层（`src-tauri/capabilities`）

职责：

- 定义窗口可用权限集合。

关键文件：

- `src-tauri/capabilities/default.json`

### 3.4 生成产物与资源层

职责：

- 放置 schema、图标与构建输出。

关键目录：

- `src-tauri/gen/schemas`
- `src-tauri/icons`
- `src-tauri/target`

## 4. 应用生命周期时序

```mermaid
sequenceDiagram
    participant App as Tauri App
    participant Shell as Shell Plugin
    participant Backend as Sidecar backend
    participant Window as Main Window

    App->>Shell: 初始化 tauri_plugin_shell
    App->>Shell: sidecar("backend")
    Shell->>Backend: spawn()
    App->>Window: 展示主窗口

    alt 用户关闭窗口
        Window->>App: CloseRequested
        App->>Backend: kill()
    end
```

## 5. 配置说明

### 5.1 开发态

1. `beforeDevCommand`

- `npm run dev`

2. `devUrl`

- `http://localhost:1420`

说明：桌面壳层在开发时直接加载 Vite Dev Server。

### 5.2 打包态

1. `frontendDist`

- `../dist`

2. `bundle.targets`

- 当前为 `nsis`

### 5.3 窗口参数

1. 标题

- `OpenDesign Assistant`

2. 初始大小

- 1280 x 840

## 6. 权限模型

当前默认 capability 包含：

1. `core:default`
2. `shell:allow-spawn`
3. `shell:allow-kill`

说明：这与 `main.rs` 中 sidecar 启停逻辑对应，满足当前需求的最小权限集合。

## 7. 与 Web 前端协同边界

1. `src` 负责 UI 协议与状态。
2. `src-tauri` 负责容器与本地进程管理。
3. 双方通过加载同一前端入口协作，不共享业务 store。

## 8. 开发约束

1. 不在 Rust 层复制 WebSocket/HTTP 业务逻辑。
2. 不扩大 shell 权限范围，除非有明确需求与评审。
3. sidecar 进程必须在窗口关闭时可回收。
4. 打包配置变更需同步验证开发态与生产态加载路径。

## 9. 参考

- Tauri v2 Book：https://tauri.app/
- Tauri Config v2：https://tauri.app/reference/config/
- Tauri Shell Plugin：https://tauri.app/plugin/shell/
- Tauri Capabilities：https://tauri.app/learn/security/capabilities/
- Rust Book：https://doc.rust-lang.org/book/

## 10. 2026-03-28 增量更新

1. 本次 Phase 6 以运行时后端能力增强为主，Desktop 壳层进程管理与权限模型保持不变。
2. 为后续压测与真实 E2E，建议在发布态继续保持 sidecar 生命周期日志可追踪（spawn/kill 事件打点）。
3. 若启用多 provider 生产模式，Desktop 打包时需确认 `.env` 注入策略与密钥存储方案（不写入前端资产）。

## 11. Phase 4 收口前置条件与边界（2026-03-30）

1. 前置条件

- Web 主链路已完成 US1-US10，并通过回归测试与契约测试。
- Chat Runtime 已具备失败重试、断线恢复、审计检索与角色隔离能力。
- 发布前检查清单中 DoD 项可全部完成并留存证据。

2. 壳层边界

- Rust 层仅负责窗口与 sidecar 生命周期，不处理业务权限、审计过滤、重试逻辑。
- 前端角色路由守卫在 Web 层执行，Tauri 仅提供运行容器。

3. 发布门禁

- sidecar spawn/kill 日志可追踪。
- 打包产物可在无开发服务情况下启动并命中 `/health`。
- 若回滚到上一版本，须验证用户端主路径与 admin 路径可正确降级。
