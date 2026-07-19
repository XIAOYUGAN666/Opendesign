---
type: "query"
date: "2026-07-19T13:29:27.745959+00:00"
question: "为 Desktop Cowork 式任务状态栏编写实施计划时，AssistantShell、WindowTitleBar、Thread、Todo 与 Collapsible 的关系是什么？"
contributor: "graphify"
outcome: "useful"
source_nodes: ["AssistantShell.tsx", "thread.tsx", "collapsible.tsx"]
---

# Q: 为 Desktop Cowork 式任务状态栏编写实施计划时，AssistantShell、WindowTitleBar、Thread、Todo 与 Collapsible 的关系是什么？

## Answer

Expanded from original query via graph vocab: [assistant, shell, window, title, todo, thread, status, panel, desktop, test, collapsible, runtime]. The graph located AssistantShell.tsx as the desktop composition point, thread.tsx as the assistant content surface, and collapsible.tsx as the existing reusable disclosure primitive. The implementation plan therefore keeps responsive panel UI state in AssistantShell, pushes the Thread through flex width, reuses Base UI Collapsible for each status card, and replaces the fixed Todo sidebar with a direct LangGraph todos projection.

## Outcome

- Signal: useful

## Source Nodes

- AssistantShell.tsx
- thread.tsx
- collapsible.tsx