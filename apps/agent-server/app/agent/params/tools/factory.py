from __future__ import annotations

from app.agent.params.tools.native import create_native_tools


async def create_tools_param() -> list:
    return list(create_native_tools())
