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

Detailed instructions are loaded from the selected skill directory at runtime.
```

Only `name` and `description` are read for startup discovery. Each subdirectory
that contains a `SKILL.md` is part of the runtime skill catalog; the top-level
`README.md` is documentation only.

## Deep Agents Clean Core Skills

The Deep Agents runtime loads this directory through `create_deep_agent(skills=[str(settings.skills_dir)])`.
Skills contain procedural guidance only. Runtime state belongs in LangGraph state,
runtime context, Deep Agents backend files, or LangGraph store.
