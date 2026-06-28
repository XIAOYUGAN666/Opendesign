---
name: mainline
description: Use when a task involves Opendesign mainline agent architecture, tool placement, MCP boundaries, or docs alignment.
---

# Mainline

## Instructions

- Keep native callable LangChain tools assembled by `app/agent/mainline/tools.py`.
- Keep external capability servers as MCP servers loaded by `app/agent/mainline/mcp.py`.
- Use this `skills/` tree only for Deep Agents `SKILL.md` instructions and supporting reference files.
- Do not treat RFEM or any MCP provider as mandatory unless the user or active context asks for it.
- Prefer current implementation evidence and cited docs over outdated specs.
