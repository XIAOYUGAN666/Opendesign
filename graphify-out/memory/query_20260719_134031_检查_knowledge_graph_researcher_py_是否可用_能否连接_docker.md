---
type: "query"
date: "2026-07-19T13:40:31.566065+00:00"
question: "检查 knowledge_graph_researcher.py 是否可用、能否连接 Docker Neo4j，以及 assistant-ui 前端子智能体展示是否符合官方 subagent streaming 架构。"
contributor: "graphify"
outcome: "useful"
source_nodes: ["SubagentTranscript.tsx", "Runtime", "subagent"]
---

# Q: 检查 knowledge_graph_researcher.py 是否可用、能否连接 Docker Neo4j，以及 assistant-ui 前端子智能体展示是否符合官方 subagent streaming 架构。

## Answer

Expanded from original query via graph vocab: [knowledge, graph, researcher, neo4j, subagent, task, frontend, streaming, assistant, runtime, event, langgraph]. Diagnosis: the subagent is registered and its contract tests pass, but it is not operational in the current Agent Server environment. NEO4J_URI/USERNAME/PASSWORD/DATABASE are absent from .env and .env.example. With Docker credentials injected only in-memory, SHOW INDEXES reaches Neo4j but LOOKUP indexes return null labelsOrTypes/properties and _index_capability raises TypeError. After tolerating those nulls, inspect returns a 40,000-character truncated invalid JSON document, and full-text search fails on Neo4j 2026.05 because toString(properties(node)) rejects a Map. An in-memory compatible query returning the properties Map produces real evidence. Frontend wiring follows the official pattern: root task tool UI keyed by toolCallId/subagent.id, scoped useMessages/useToolCalls selectors, LangChain conversion, and ReadonlyThreadProvider. Targeted frontend tests, the full 161-test suite, and production build pass; a live HTTP/UI E2E remains blocked by the backend issues and no listener on port 2024.

## Outcome

- Signal: useful

## Source Nodes

- SubagentTranscript.tsx
- Runtime
- subagent