from __future__ import annotations

import asyncio
import sys


def configure_windows_asyncio_policy() -> None:
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


def uvicorn_selector_event_loop_factory() -> asyncio.AbstractEventLoop:
    """Return the loop factory required by psycopg's async driver on Windows."""
    return asyncio.SelectorEventLoop()
