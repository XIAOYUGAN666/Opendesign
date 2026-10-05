# ADR 0007：使用 scoped local API principals

## Context

Phase 1 的 Desktop WebView 需要访问本地 Project API，而 native folder picker 必须把原始路径提交给 api-server；这两个调用方的最小权限不同。仅因 api-server 绑定 loopback 并不能形成 authentication boundary，shared 或持久化 token 会把 Tauri-only path authority 扩展到 WebView 或磁盘。

同时，api-server 与既有 Agent Server 是独立的 child lifecycle。Project business data 和 database transaction 必须留在 api-server，且 api-server 的失败不得阻止既有 Agent Server 在不具备 Project API URL 的情况下启动。

## Decision

Tauri 每次 application process lifetime 生成两个独立的 256-bit memory-only bearer principal：

```text
Tauri app lifetime
  |- public token -> ApiServerConnection -> main WebView -> /api/v1/projects/**
  `- internal token -> Rust-only WorkspaceIntentClient -> /api/internal/v1/**

api-server failure -> safe API lifecycle failure
                  -> existing Agent Server still starts without API_SERVER_URL
```

- public principal 只授权 public Project API，并可随 `ApiServerConnection` 进入 main WebView；它是受限 capability，不是 service credential。
- internal principal 仅存在 Rust-private WorkspaceIntentClient 中，且只授权 internal folder-intent endpoint；它不得进入 IPC、WebView、OpenAPI、log 或 disk。
- Tauri `lib.rs` 是唯一 composition root：先取得 api-server startup 的确定结果，再独立启动 Agent Server。api-server failure 不触发通用 supervisor、自动 restart 或 Agent Server stop。
- api-server 只信任经过验证的 token 和已迁移的 PostgreSQL；Tauri 只负责 fixed child lifecycle、readiness 和 native picker，不保存 Project business data，也不读取 database URL。

## Consequences

这在 public Project catalog 与 native path intent 之间提供最小权限边界，避免 raw path 到达 WebView，也让两种 lifecycle failure 分别归属。代价是 Tauri 必须持有两个 in-memory token 并为 api-server / Agent Server 各自维护独立的 retry、status、event 和 cleanup。

## Rejected alternatives

- shared token：无法区分 WebView public API 与 Tauri internal path authority。
- `.env` 或 Store 持久化 token：重启后仍可重放，也扩大了泄露面。
- unauthenticated loopback：loopback transport 不是 user/process authorization。
- raw-path IPC 或通用 Tauri HTTP proxy：把 native filesystem authority 暴露给 WebView。
- Tauri-owned Project data：绕过 business validation 和 PostgreSQL transaction owner。
- generic runtime supervisor：扩展本阶段需要的 lifecycle ownership，模糊独立 failure/retry surface。

## Status

Accepted — 2026-09-09

