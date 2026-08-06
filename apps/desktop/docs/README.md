---
title: "Desktop Host (桌面端宿主) 模块文档说明"
owner: "desktop-team"
status: "active"
ssot_level: "secondary"
last_updated: "2026-08-06"
---

# Desktop Host Documentation (`apps/desktop/docs/`)

本目录保存专门针对桌面宿主应用（React 19/Vite 前端 + Tauri v2 Rust 控制面）的内部实现文档。

## 模块职责界限

- **只涉及 Desktop 本地实现**：例如前端路由、Zustand UI 状态控制、assistant-ui 组装、Tauri IPC Command 适配、二进制管理等。
- **跨系统架构请转至根目录**：如需查阅整体工程架构或通信协议规则，请参考全局主线文档 [`docs/architecture/windows-desktop-agent-core-loop.md`](file:///d:/AI/Opendesign/docs/architecture/windows-desktop-agent-core-loop.md)。

## 推荐阅读

- 前端架构规范：`apps/desktop/src/app/` 与 `apps/desktop/src/features/`
- Rust 控制面入口：`apps/desktop/src-tauri/src/lib.rs`
