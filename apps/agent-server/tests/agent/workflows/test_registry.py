from app.agent.workflows.registry import load_default_workflow_registry


def test_default_workflow_registry_contains_builtin_profiles_without_knowledge() -> None:
    registry = load_default_workflow_registry()

    workflow_ids = {workflow.workflowId for workflow in registry.workflows}

    assert workflow_ids == {
        "provider_status",
        "current_lookup",
        "software_read",
        "software_write",
        "software_execute",
        "software_export",
        "workspace_file",
    }
    assert "knowledge_query" not in workflow_ids


def test_registry_get_by_workflow_id() -> None:
    registry = load_default_workflow_registry()

    workflow = registry.by_id("software_write")

    assert workflow.taskClass == "software_write"
    assert workflow.requiredDomains == ["engineering_software"]
    assert "execute_governed_tool" in workflow.steps
