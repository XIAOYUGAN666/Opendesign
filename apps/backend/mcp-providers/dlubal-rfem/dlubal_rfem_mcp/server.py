from __future__ import annotations

from collections.abc import Callable
import threading
from typing import Any

from fastmcp import FastMCP

from . import PROVIDER_ID, SERVER_VERSION
from .lifecycle import ProviderHealthProbe, build_health_probe
from .logging_config import ToolAuditMiddleware
from .script_runner import RfemScriptRunner
from .tools import RuntimeBundle, default_api_inspector, register_tools


def make_lazy_runtime(factory: Callable[[], Any]) -> Callable[[], Any]:
    """Initialize a provider runtime once, retrying only failed initialization."""
    sentinel = object()
    runtime_cache: Any = sentinel
    lock = threading.Lock()

    def runtime() -> Any:
        nonlocal runtime_cache
        with lock:
            if runtime_cache is sentinel:
                runtime_cache = factory()
            return runtime_cache

    return runtime


def create_app(
    *,
    runner: RfemScriptRunner | None = None,
    health_probe: ProviderHealthProbe | None = None,
    api_inspector: Callable[[str], str] = default_api_inspector,
) -> FastMCP:
    def build_runtime() -> RuntimeBundle:
        active_runner = runner if runner is not None else RfemScriptRunner()
        active_health_probe = (
            health_probe
            if health_probe is not None
            else build_health_probe(active_runner.gate)
        )
        return RuntimeBundle(
            runner=active_runner,
            health_probe=active_health_probe,
        )

    runtime = make_lazy_runtime(build_runtime)

    app = FastMCP(
        PROVIDER_ID,
        version=SERVER_VERSION,
        mask_error_details=True,
        strict_input_validation=True,
        instructions=(
            "RFEM 6 MCP server. Use inspect_rfem_api when an API identifier or "
            "signature is uncertain, then use run_rfem_script for actual RFEM operations."
        ),
    )
    app.add_middleware(ToolAuditMiddleware(excluded_tools={"health_check"}))

    register_tools(
        app,
        runtime,
        api_inspector=api_inspector,
    )

    return app


mcp = create_app()
