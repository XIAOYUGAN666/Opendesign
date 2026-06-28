## Skill root handling

- Do not infer skill paths from memory. Always read the current "Skill roots" table in the active prompt before naming or opening a skill path.
- In the current Codex desktop setup, `C:/Users/我爱小鱼干/.codex/plugins/cache/openai-primary-runtime` is the primary runtime plugin cache. It is not the assistant-ui, LangChain, LangGraph, or Deep Agents skill root unless the active prompt explicitly maps those skills there.
- For this Opendesign workspace, assistant-ui, LangChain, LangGraph, and Deep Agents skills may exist in:
  - `D:/AI/Opendesign/.agents/skills/<skill-name>/SKILL.md`
  - `C:/Users/我爱小鱼干/.codex/skills/<skill-name>/SKILL.md`
- Before telling the user a skill location, verify the exact `SKILL.md` path with `Test-Path` or equivalent filesystem check.

## Official framework knowledge and architecture policy

When a task involves LangChain, LangGraph, Deep Agents, assistant-ui, or FastMCP:

- Prefer the local workspace skills in `D:/AI/Opendesign/.agents/skills` before relying on memory. Also honor the active prompt's "Skill roots" table, because skill locations can change by session.
- For LangChain, LangGraph, and Deep Agents work, start from the relevant local skills when present, especially `framework-selection`, `langchain-*`, `langgraph-*`, and `deep-agents-*`.
- For assistant-ui work, start from the relevant local assistant-ui skills when present, including `assistant-ui`, `setup`, `runtime`, `primitives`, `thread-list`, `tools`, `streaming`, `cloud`, `markdown`, and related package-specific skills.
- For FastMCP work, do not invent a skill path. If no local FastMCP skill exists, use the connected FastMCP MCP documentation server first.
- Prefer connected MCP documentation servers over general web search for framework knowledge:
  - `assistant-ui` for assistant-ui documentation and examples.
  - `docs_by_langchain` for LangChain, LangGraph, and Deep Agents documentation.
  - `gofastmcp` for FastMCP documentation.
- Prefer the official architecture, primitives, APIs, runtime patterns, persistence models, streaming protocols, and tool abstractions from these frameworks. Do not design custom orchestration, agent runtimes, tool schemas, persistence layers, or streaming protocols when an official framework pattern fits the task.
- Use custom architecture or hand-rolled code only when the official framework path does not cover the requirement, and state the reason clearly before implementing it.

--- project-doc ---

## graphify

This project has a knowledge graph at graphify-out/ with god nodes, community structure, and cross-file relationships.

When the user types `/graphify`, invoke the `skill` tool with `skill: "graphify"` before doing anything else.

Rules:
- For codebase questions, first run `graphify query "<question>"` when graphify-out/graph.json exists. Use `graphify path "<A>" "<B>"` for relationships and `graphify explain "<concept>"` for focused concepts. These return a scoped subgraph, usually much smaller than GRAPH_REPORT.md or raw grep output.
- Dirty graphify-out/ files are expected after hooks or incremental updates; dirty graph files are not a reason to skip graphify. Only skip graphify if the task is about stale or incorrect graph output, or the user explicitly says not to use it.
- If graphify-out/wiki/index.md exists, use it for broad navigation instead of raw source browsing.
- Read graphify-out/GRAPH_REPORT.md only for broad architecture review or when query/path/explain do not surface enough context.
- After modifying code, run `graphify update .` to keep the graph current (AST-only, no API cost).
