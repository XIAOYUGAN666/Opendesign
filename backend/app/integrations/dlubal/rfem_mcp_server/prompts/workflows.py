from __future__ import annotations


def register_prompts(mcp) -> None:
    @mcp.prompt(name="rfem_modeling_workflow")
    def rfem_modeling_workflow() -> str:
        return (
            "Plan RFEM modeling in this order: inspect schemas, create materials and "
            "cross-sections, create nodes, create lines, create members, add supports, "
            "add load cases and loads, run plausibility_check, then calculate_all."
        )

    @mcp.prompt(name="rfem_schema_first_workflow")
    def rfem_schema_first_workflow(object_name: str = "") -> str:
        return (
            f"Before writing RFEM object {object_name or 'data'}, call list_dlubal_api_files "
            "and get_pydantic_schema. Do not guess enum values or list element types."
        )

    @mcp.prompt(name="rfem_safe_edit_checklist")
    def rfem_safe_edit_checklist() -> str:
        return (
            "Read existing objects before updates, summarize intended changes, "
            "wait for approval, then execute."
        )

    @mcp.prompt(name="rfem_script_generation_rules")
    def rfem_script_generation_rules() -> str:
        return (
            "Prefer structured tools. Use scripts only as an approved escape "
            "hatch with no imports or file/system access."
        )
