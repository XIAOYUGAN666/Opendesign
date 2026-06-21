from __future__ import annotations

import ast
import math
import queue
import sys
import threading
import time
from collections.abc import Callable
from typing import Any


class UnsafeScriptError(ValueError):
    pass


class ScriptExecutionError(RuntimeError):
    pass


FORBIDDEN_NODES = (
    ast.Import,
    ast.ImportFrom,
    ast.ClassDef,
    ast.FunctionDef,
    ast.AsyncFunctionDef,
    ast.Lambda,
    ast.With,
    ast.AsyncWith,
    ast.Global,
    ast.Nonlocal,
)

FORBIDDEN_NAMES = frozenset(
    {
        "__import__",
        "breakpoint",
        "compile",
        "delattr",
        "dir",
        "eval",
        "exec",
        "getattr",
        "globals",
        "help",
        "input",
        "locals",
        "memoryview",
        "open",
        "os",
        "pathlib",
        "setattr",
        "socket",
        "subprocess",
        "sys",
        "vars",
    }
)

SAFE_CALLABLE_NAMES = frozenset(
    {
        "abs",
        "all",
        "any",
        "bool",
        "dict",
        "enumerate",
        "Exception",
        "filter",
        "float",
        "int",
        "isinstance",
        "len",
        "list",
        "map",
        "max",
        "min",
        "print",
        "range",
        "repr",
        "reversed",
        "round",
        "RuntimeError",
        "set",
        "sorted",
        "str",
        "sum",
        "tuple",
        "TypeError",
        "ValueError",
        "zip",
    }
)


def _attribute_root(node: ast.Attribute) -> str | None:
    current: ast.expr = node
    while isinstance(current, ast.Attribute):
        current = current.value
    return current.id if isinstance(current, ast.Name) else None


def validate_code_ast(code: str) -> None:
    try:
        tree = ast.parse(code, mode="exec")
    except SyntaxError as exc:
        raise UnsafeScriptError(f"Invalid Python syntax at line {exc.lineno}") from exc

    for node in ast.walk(tree):
        if isinstance(node, FORBIDDEN_NODES):
            raise UnsafeScriptError(f"{type(node).__name__} is not allowed")
        if isinstance(node, ast.Name) and node.id in FORBIDDEN_NAMES:
            raise UnsafeScriptError(f"Access to '{node.id}' is not allowed")
        if isinstance(node, ast.Attribute) and node.attr.startswith("_"):
            raise UnsafeScriptError("Private and dunder attributes are not allowed")
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                if node.func.id not in SAFE_CALLABLE_NAMES:
                    raise UnsafeScriptError(
                        f"Calls to '{node.func.id}' are not allowed"
                    )
            elif isinstance(node.func, ast.Attribute):
                if _attribute_root(node.func) not in {"app", "rfem", "math"}:
                    raise UnsafeScriptError(
                        "Method calls must originate from app, rfem, or math"
                    )
            else:
                raise UnsafeScriptError("Dynamic calls are not allowed")


class _BoundedOutput:
    def __init__(self, limit: int) -> None:
        self.limit = limit
        self._parts: list[str] = []
        self._length = 0
        self.truncated = False

    def write(self, value: str) -> None:
        if self._length >= self.limit:
            self.truncated = True
            return
        remaining = self.limit - self._length
        chunk = value[:remaining]
        self._parts.append(chunk)
        self._length += len(chunk)
        if len(value) > remaining:
            self.truncated = True

    def getvalue(self) -> str:
        value = "".join(self._parts)
        if self.truncated:
            value += "\n[output truncated]"
        return value


def _safe_builtins(output: _BoundedOutput) -> dict[str, Any]:
    def safe_print(
        *values: Any,
        sep: str = " ",
        end: str = "\n",
        file: Any = None,
        flush: bool = False,
    ) -> None:
        del flush
        if file is not None:
            raise ValueError("print(file=...) is not allowed")
        output.write(sep.join(str(value) for value in values) + end)

    return {
        "abs": abs,
        "all": all,
        "any": any,
        "bool": bool,
        "dict": dict,
        "enumerate": enumerate,
        "Exception": Exception,
        "filter": filter,
        "float": float,
        "int": int,
        "isinstance": isinstance,
        "len": len,
        "list": list,
        "map": map,
        "max": max,
        "min": min,
        "print": safe_print,
        "range": range,
        "repr": repr,
        "reversed": reversed,
        "round": round,
        "RuntimeError": RuntimeError,
        "set": set,
        "sorted": sorted,
        "str": str,
        "sum": sum,
        "tuple": tuple,
        "TypeError": TypeError,
        "ValueError": ValueError,
        "zip": zip,
    }


def run_script(
    code: str,
    *,
    app: Any,
    rfem_module: Any | None = None,
    timeout_seconds: float = 120,
    output_limit: int = 16_384,
    monotonic: Callable[[], float] = time.monotonic,
) -> str:
    if timeout_seconds <= 0:
        raise ValueError("timeout_seconds must be positive")
    if output_limit < 1:
        raise ValueError("output_limit must be positive")
    validate_code_ast(code)

    if rfem_module is None:
        from dlubal.api import rfem as rfem_module

    output = _BoundedOutput(output_limit)
    result_queue: queue.Queue[BaseException | None] = queue.Queue(maxsize=1)
    deadline = monotonic() + timeout_seconds

    def trace_deadline(frame: Any, event: str, arg: Any) -> Any:
        del frame, event, arg
        if monotonic() >= deadline:
            raise TimeoutError
        return trace_deadline

    def target() -> None:
        namespace = {
            "__builtins__": _safe_builtins(output),
            "app": app,
            "rfem": rfem_module,
            "math": math,
        }
        try:
            sys.settrace(trace_deadline)
            exec(compile(code, "<rfem-script>", "exec"), namespace, namespace)
        except BaseException as exc:
            result_queue.put(exc)
        else:
            result_queue.put(None)
        finally:
            sys.settrace(None)

    thread = threading.Thread(target=target, name="rfem-script", daemon=True)
    thread.start()
    thread.join(timeout_seconds + 0.1)

    if thread.is_alive():
        raise TimeoutError(f"RFEM script took longer than {timeout_seconds:g}s")

    error = result_queue.get_nowait()
    if isinstance(error, TimeoutError):
        raise TimeoutError(f"RFEM script took longer than {timeout_seconds:g}s")
    if error is not None:
        raise ScriptExecutionError(
            f"RFEM script raised {type(error).__name__}"
        ) from error

    text = output.getvalue()
    if not text.strip():
        return "Command executed. (No textual output)"
    return f"Output:\n{text}"
