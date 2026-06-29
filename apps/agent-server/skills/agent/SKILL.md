---
name: agent
description: Use when a task involves Opendesign agent architecture, tool placement, MCP boundaries, or docs alignment.
---

# Agent

## Instructions

- Keep native callable LangChain tools assembled by `app/agent/tools.py`.
- Keep external capability servers as MCP servers loaded by `app/agent/mcp.py`.
- Use this `skills/` tree only for Deep Agents `SKILL.md` instructions and supporting reference files.
- Do not treat RFEM or any MCP provider as mandatory unless the user or active context asks for it.
- Prefer current implementation evidence and cited docs over outdated specs.
