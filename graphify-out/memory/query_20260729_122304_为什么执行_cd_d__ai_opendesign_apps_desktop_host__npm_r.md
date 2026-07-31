---
type: "query"
date: "2026-07-29T12:23:04.633895+00:00"
question: "为什么执行 cd D:\\AI\\Opendesign\\apps\\desktop-host; npm run tauri dev 后，过一会 Tauri 桌面壳直接闪退？"
contributor: "graphify"
outcome: "dead_end"
source_nodes: ["dev", "tauri", "Tauri"]
---

# Q: 为什么执行 cd D:\AI\Opendesign\apps\desktop-host; npm run tauri dev 后，过一会 Tauri 桌面壳直接闪退？

## Answer

Expanded from original query via graph vocab: [tauri, desktop, host, window, close, exit, process, terminate, control, dev, watcher, server]. The graph traversal only surfaced package.json script nodes and did not contain the Windows signal path. Direct log and installed-source inspection found the root cause: LangGraph dev hot reload invokes Uvicorn on Windows; Uvicorn sends CTRL_C_EVENT during worker restart, while the Tauri-spawned Agent Server shares the same console. The desktop host therefore exits with STATUS_CONTROL_C_EXIT when a Python file change triggers reload.

## Outcome

- Signal: dead_end

## Source Nodes

- dev
- tauri
- Tauri