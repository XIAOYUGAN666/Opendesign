from __future__ import annotations

import ast
import io
import queue
import sys
import threading
import time
import traceback

from app.integrations.dlubal.rfem_mcp_server.logging_config import (
    log_tool_call,
    monotonic_ms_since,
)
from app.integrations.dlubal.rfem_mcp_server.session import RFEMSession, load_rfem_module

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

SAFE_BUILTINS = {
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


def validate_code_ast(code: str) -> str | None:
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        return f"SyntaxError: {exc}"

    for node in ast.walk(tree):
        if isinstance(node, FORBIDDEN_AST_NODES):
            return "Import statements are disabled. Use pre-injected objects: app, rfem, math."
        if isinstance(node, ast.Name) and node.id in FORBIDDEN_NAMES:
            return f"Access to '{node.id}' is not allowed."
        if isinstance(node, ast.Attribute) and node.attr in FORBIDDEN_NAMES:
            return f"Access to '{node.attr}' is not allowed."
    return None


def execute_rfem_script(code: str, session: RFEMSession) -> str:
    start = time.monotonic()
    try:
        active_app = session.get_active_app()
    except Exception as exc:
        log_tool_call("run_rfem_script", monotonic_ms_since(start), False)
        return f"CRITICAL: Could not connect to RFEM. Is it running? Error: {exc}"

    error = validate_code_ast(code)
    if error:
        log_tool_call("run_rfem_script", monotonic_ms_since(start), False)
        return error

    safe_globals = {
        "__builtins__": SAFE_BUILTINS.copy(),
        "app": active_app,
        "rfem": load_rfem_module(),
        "math": __import__("math"),
    }
    capture_out = io.StringIO()
    result_queue: queue.Queue[str] = queue.Queue()

    def target() -> None:
        original_stdout = sys.stdout
        sys.stdout = capture_out
        try:
            exec(code, safe_globals, safe_globals)
            result_queue.put("Success")
        except Exception:
            result_queue.put(f"RuntimeError: {traceback.format_exc()}")
        finally:
            sys.stdout = original_stdout

    thread = threading.Thread(target=target)
    thread.start()
    thread.join(timeout=120)

    duration_ms = monotonic_ms_since(start)
    if thread.is_alive():
        log_tool_call("run_rfem_script", duration_ms, False)
        return "TimeoutError: Script took longer than 120s. Calculation might be running."

    status = result_queue.get()
    output = capture_out.getvalue()
    if status == "Success":
        log_tool_call("run_rfem_script", duration_ms, True)
        return f"Output:\n{output}" if output.strip() else "Command executed. (No textual output)"

    log_tool_call("run_rfem_script", duration_ms, False)
    return status
