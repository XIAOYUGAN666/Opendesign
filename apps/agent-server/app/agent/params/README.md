# params Directory Maintenance

`params/` adapts project configuration to Deep Agents `create_deep_agent(...)`
keyword arguments. Top-level directories intentionally mirror official
parameter names so `assembly.py` can collect each parameter value without
embedding provider, tool, middleware, or prompt logic.

## Principles

- Keep top-level directories aligned with `create_deep_agent(...)` parameters.
- Keep `assembly.py` limited to collecting factory outputs and assembling the
  final kwargs dictionary.
- Keep every `__init__.py` as a package facade and public API re-export only.
- Use `factory.py` as the standard exit point for enabled parameter
  directories.
- Split files by independently understandable and replaceable components.
- Leave unused parameter directories as empty facades until they are enabled.
- Prefer official LangChain, LangGraph, and Deep Agents extension points.

## Directory Shapes

| Parameter type | Examples | Shape |
| --- | --- | --- |
| Single value | `name`, `debug`, `cache` | `factory.py` when enabled; empty facade otherwise |
| Schema | `context_schema`, `state_schema`, `response_format` | `schema.py` plus facade re-export |
| Lists or registries | `middleware`, `tools`, `subagents`, `skills`, `permissions` | `factory.py` plus component files |
| State resources | `backend`, `checkpointer`, `store`, `cache` | `factory.py` plus official implementation adapters |
| Policy text | `system_prompt`, `interrupt_on`, `permissions` | `prompt.py` or `policy.py` plus `factory.py` |
| Models | `model` | `types.py`, `catalog.py`, `selection.py`, `factory.py` |

## `__init__.py` Rules

Allowed:

- Module docstring.
- `from __future__ import annotations`.
- Explicit imports from concrete `app.agent.params.*` modules.
- `__all__ = [...]`.

Forbidden:

- Function or class definitions.
- Dataclass or Pydantic schema definitions.
- Business constants, prompts, policies, or provider tables.
- Factory logic, path calculations, environment reads, model initialization, or
  tool loading.

Example:

```python
from __future__ import annotations

from app.agent.params.middleware.factory import create_middleware_param

__all__ = ["create_middleware_param"]
```

## Extension Checklist

- Confirm the new capability maps to an official `create_deep_agent(...)`
  parameter.
- Put implementation logic in a concrete module, not in `__init__.py`.
- Add or update the directory `factory.py` when a final parameter value is
  produced.
- Avoid reverse imports from facades inside implementation modules.
- Prefer official framework abstractions over custom agent runtime, streaming,
  tool, persistence, or model-routing protocols.
- Add focused tests for the parameter value and any public facade import.
- Do not add server-side runtime model fallback. Missing, invalid, or disabled
  runtime model selections must fail fast.
