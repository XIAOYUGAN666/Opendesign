---
name: dlubal-rfem
description: Dlubal RFEM schema-first modeling, safe edit, and script usage rules.
---

# Dlubal RFEM Skill

Use RFEM tools schema-first. Before creating or updating RFEM objects, inspect available schema names and load the exact pydantic schema for the object type.

For read-only tasks, use `health_check`, `list_dlubal_api_files`, `get_pydantic_schema`, `get_object_id_list`, `get_object`, `get_object_list`, `has_results`, and `get_result_table`.

For model editing tasks, read the current objects before changing them. Prefer friendly modeling tools for materials, cross-sections, nodes, lines, members, supports, load cases, and member loads. Use generic CRUD only when the friendly tool does not cover the object type.

Dlubal protobuf list fields such as `definition_nodes`, `nodes`, `members`, and `member_nos` must be integer lists, not strings. Enum values must use exact Dlubal enum labels from the schema.

All write, delete, mesh, calculation, and script tools require user approval. Explain the intended change before the tool call.

Use `run_rfem_script` only as an approved escape hatch. Prefer structured tools. Do not import modules, read or write files, access the operating system, or execute dynamic Python.
