"""Test-owned authenticated FastMCP process; receives its config only on stdin."""

from __future__ import annotations

import asyncio
import hashlib
import json
import secrets
import sys

from fastmcp import FastMCP
from fastmcp.server.auth import AccessToken, TokenVerifier


class Verifier(TokenVerifier):
    def __init__(self, token: str, identity: str):
        super().__init__()
        self.digest = hashlib.sha256(token.encode()).digest()
        self.identity = identity

    async def verify_token(self, token: str) -> AccessToken | None:
        if not secrets.compare_digest(hashlib.sha256(token.encode()).digest(), self.digest):
            return None
        return AccessToken(token=token, client_id=self.identity, scopes=[])


async def main() -> None:
    config = json.loads(sys.stdin.buffer.read(4096))
    mcp = FastMCP(config["name"], auth=Verifier(config["token"], config["name"]))

    @mcp.tool(annotations={"readOnlyHint": True, "destructiveHint": False})
    def inspect(value: int) -> dict:
        """Read one isolated probe value."""
        return {"server": config["name"], "value": value}

    await mcp.run_async(
        transport="http",
        host="127.0.0.1",
        port=config["port"],
        path="/mcp",
        stateless_http=True,
        show_banner=False,
        log_level="ERROR",
    )


if __name__ == "__main__":
    asyncio.run(main())
