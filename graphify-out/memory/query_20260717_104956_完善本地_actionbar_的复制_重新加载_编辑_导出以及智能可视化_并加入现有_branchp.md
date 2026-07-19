---
type: "query"
date: "2026-07-17T10:49:56.414628+00:00"
question: "完善本地 ActionBar 的复制、重新加载、编辑、导出以及智能可视化，并加入现有 BranchPicker/ActionBar spec"
contributor: "graphify"
outcome: "useful"
source_nodes: ["thread.tsx"]
---

# Q: 完善本地 ActionBar 的复制、重新加载、编辑、导出以及智能可视化，并加入现有 BranchPicker/ActionBar spec

## Answer

Expanded from original query via graph vocab: [action, bar, message, assistant, copy, reload, edit, export, floating, primitive, branch, thread]. The graph identified apps/desktop-host/src/components/assistant-ui/thread.tsx as the message composition point. Source inspection confirms AssistantActionBar already composes Copy, Reload, and ExportMarkdown in an overflow menu, while UserActionBar composes Edit. The design gap is official autohideFloat/data-floating visual behavior, action hierarchy, and dedicated runtime/DOM tests rather than a new action state implementation.

## Outcome

- Signal: useful

## Source Nodes

- thread.tsx