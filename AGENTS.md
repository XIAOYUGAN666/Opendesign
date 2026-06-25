## Skill root handling

- Do not infer skill paths from memory. Always read the current "Skill roots" table in the active prompt before naming or opening a skill path.
- In the current Codex desktop setup, `C:/Users/我爱小鱼干/.codex/plugins/cache/openai-primary-runtime` is the primary runtime plugin cache. It is not the assistant-ui, LangChain, LangGraph, or Deep Agents skill root unless the active prompt explicitly maps those skills there.
- For this Opendesign workspace, assistant-ui, LangChain, LangGraph, and Deep Agents skills may exist in:
  - `D:/AI/Opendesign/.agents/skills/<skill-name>/SKILL.md`
  - `C:/Users/我爱小鱼干/.codex/skills/<skill-name>/SKILL.md`
- Before telling the user a skill location, verify the exact `SKILL.md` path with `Test-Path` or equivalent filesystem check.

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
