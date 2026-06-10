from __future__ import annotations

MOCK_TOOLS = [
    {
        "name": "search_catalog",
        "description": "Search the mock design catalog.",
        "input_schema": {
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"],
        },
    },
    {
        "name": "create_design_item",
        "description": "Create a mock design item.",
        "input_schema": {
            "type": "object",
            "properties": {"name": {"type": "string"}},
            "required": ["name"],
        },
    },
    {
        "name": "fail_with_error",
        "description": "Return a deterministic mock error.",
        "input_schema": {
            "type": "object",
            "properties": {"reason": {"type": "string"}},
        },
    },
]

MOCK_RESOURCES = [{"name": "mock://catalog", "description": "Mock design catalog"}]
MOCK_PROMPTS = [{"name": "mock_design_brief", "description": "Create a design brief"}]
