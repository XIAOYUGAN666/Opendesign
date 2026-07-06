"""AST-based sandbox validator and safe builtins for RFEM script execution."""

from __future__ import annotations

import ast

FORBIDDEN_AST_NODES = (ast.Import, ast.ImportFrom)

FORBIDDEN_NAMES = frozenset(
    {
        "__import__",
        "eval",
        "compile",
        "exec",
        "execfile",
        "globals",
        "locals",
        "__class__",
        "__subclasses__",
        "__bases__",
        "__mro__",
        "__code__",
        "__builtins__",
        "breakpoint",
        "open",
        "input",
    }
)

SAFE_BUILTINS: dict[str, object] = {
    "abs": abs,
    "max": max,
    "min": min,
    "print": print,
    "range": range,
    "len": len,
    "float": float,
    "int": int,
    "list": list,
    "dict": dict,
    "enumerate": enumerate,
    "str": str,
    "bool": bool,
    "tuple": tuple,
    "set": set,
    "bytes": bytes,
    "type": type,
    "object": object,
    "round": round,
    "sorted": sorted,
    "zip": zip,
    "map": map,
    "filter": filter,
    "isinstance": isinstance,
    "hasattr": hasattr,
    "getattr": getattr,
    "setattr": setattr,
    "repr": repr,
    "True": True,
    "False": False,
    "None": None,
    "Exception": Exception,
    "ValueError": ValueError,
    "TypeError": TypeError,
    "RuntimeError": RuntimeError,
}


def validate_code_ast(code: str, available_objects: str = "app, math") -> str | None:
    """Parse code and reject forbidden constructs."""
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        return f"SyntaxError: {exc}"

    for node in ast.walk(tree):
        if isinstance(node, FORBIDDEN_AST_NODES):
            return (
                "Import statements are disabled. Use the pre-injected objects: "
                f"{available_objects}."
            )
        if isinstance(node, ast.Name) and node.id in FORBIDDEN_NAMES:
            return f"Access to '{node.id}' is not allowed."
        if isinstance(node, ast.Attribute) and node.attr in FORBIDDEN_NAMES:
            return f"Access to '{node.attr}' is not allowed."

    return None
