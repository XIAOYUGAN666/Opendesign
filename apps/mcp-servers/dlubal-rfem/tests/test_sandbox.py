from __future__ import annotations

import dlubal_rfem_mcp.sandbox as sandbox
from dlubal_rfem_mcp.sandbox import SAFE_BUILTINS, validate_code_ast


def test_sandbox_exposes_only_validator_and_safe_builtins() -> None:
    assert not hasattr(sandbox, "run_script")


def test_validate_code_ast_returns_message_for_imports() -> None:
    assert (
        validate_code_ast("import os", available_objects="app, rfem, common, math")
        == "Import statements are disabled. Use the pre-injected objects: app, rfem, common, math."
    )


def test_validate_code_ast_returns_none_for_official_allowed_helpers() -> None:
    code = (
        "value = getattr(app, 'value')()\n"
        "setattr(app, 'seen', True)\n"
        "print(type(object()))"
    )

    assert validate_code_ast(code) is None


def test_validate_code_ast_rejects_forbidden_names() -> None:
    assert validate_code_ast("open('secret.txt')") == "Access to 'open' is not allowed."


def test_safe_builtins_follow_official_minimal_surface() -> None:
    for name in {
        "abs",
        "bytes",
        "dict",
        "enumerate",
        "getattr",
        "hasattr",
        "len",
        "list",
        "object",
        "print",
        "range",
        "setattr",
        "type",
    }:
        assert name in SAFE_BUILTINS
