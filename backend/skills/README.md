# OpenDesign Backend Skills

This directory is the only runtime skill injection directory for the OpenDesign
backend agent.

Each skill must live in its own subdirectory and include a `SKILL.md` file:

```text
backend/skills/
  example-skill/
    SKILL.md
    references/
    scripts/
    assets/
```

`SKILL.md` may start with simple YAML frontmatter:

```markdown
---
name: example-skill
description: One sentence describing when this skill is useful.
---

# Example Skill

Detailed instructions are loaded only when the model calls `load_skill`.
```

Only `name` and `description` are read for the startup catalog. The full
`SKILL.md` body is returned only through the `load_skill` tool.
