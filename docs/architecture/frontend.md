# 前端架构索引

本页作为前端文档导航，避免与细化文档重复。

## 文档导航

1. Web 前端（Agent Runtime 交互、HTTP/WS 协议）

- [frontend-web.md](frontend-web.md)

2. Desktop 壳层（Tauri 生命周期、权限、sidecar）

- [frontend-tauri.md](frontend-tauri.md)

3. 架构总览（全局边界）

- [overview.md](overview.md)

## 共性约束

1. 前端保持 Agent-only，不恢复 legacy chat 路径。
2. Web 与 Desktop 各自分层维护，避免职责交叉。
3. 协议与配置变更应同步更新 Reference 与 Runbook。
