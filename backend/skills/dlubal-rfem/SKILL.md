---
name: dlubal-rfem
description: Dlubal RFEM schema-first modeling, safe edit, and script usage rules.
---

# Dlubal RFEM Skill

Use RFEM tools schema-first. In OpenDesign/LangGraph, MCP tools are exposed as direct canonical tool names. Call `mcp__rfem__...` tools directly.

For read-only tasks, use `mcp__rfem__health_check`, `mcp__rfem__list_dlubal_api_files`, `mcp__rfem__get_pydantic_schema`, `mcp__rfem__get_object_id_list`, `mcp__rfem__get_object`, `mcp__rfem__get_object_list`, `mcp__rfem__has_results`, and `mcp__rfem__get_result_table`.

For model editing tasks, read the current objects before changing them. For simple straight steel I-beam requests, prefer `mcp__rfem__create_steel_i_beam` so one RFEM write creates the model, material, I-section, nodes, line, and member. For lower-level modeling, prefer friendly modeling tools for materials, cross-sections, nodes, lines, members, supports, load cases, and member loads: `mcp__rfem__create_material`, `mcp__rfem__create_cross_section`, `mcp__rfem__create_nodes`, `mcp__rfem__create_lines`, `mcp__rfem__create_members`, `mcp__rfem__create_nodal_supports`, `mcp__rfem__create_static_analysis_settings`, `mcp__rfem__create_load_case`, and `mcp__rfem__create_member_loads`. Use generic CRUD only when the friendly tool does not cover the object type.

Use plural friendly tool names exactly: `create_nodes`, `create_lines`, `create_members`, and `create_member_loads`. Do not use singular names such as `create_node`, `create_line`, or `create_member`.

`mcp__rfem__get_object_id_list` accepts an object type enum. Prefer readable object types when supported by the server, such as `node`, `line`, `member`, `material`, `cross_section`, `nodal_support`, `static_analysis_settings`, `load_case`, or `member_load`; otherwise use the Dlubal enum values.

There are no `get_material_list` or `get_cross_section_list` tools. To read existing materials or cross-sections, call `mcp__rfem__get_object_id_list` for `material` or `cross_section`, then call `mcp__rfem__get_object_list` with the returned object numbers and the correct schema pathname.

Dlubal protobuf list fields such as `definition_nodes`, `nodes`, `members`, and `member_nos` must be integer lists, not strings. Enum values must use exact Dlubal enum labels from the schema.

RFEM write, delete, mesh, calculation, and script tools execute directly in this OpenDesign deployment without an approval interrupt. Explain the intended change before destructive or broad operations.

Use `mcp__rfem__run_rfem_script` only as an advanced escape hatch. Prefer structured tools. Do not import modules, read or write files, access the operating system, or execute dynamic Python.
