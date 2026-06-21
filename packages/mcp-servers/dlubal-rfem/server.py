from __future__ import annotations

import argparse
import os
from collections.abc import Sequence


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="OpenDesign Dlubal RFEM MCP server")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument(
        "--port",
        type=int,
        default=int(os.environ.get("OPENDESIGN_RFEM_MCP_PORT", "8765")),
    )
    parser.add_argument(
        "--transport",
        choices=("streamable-http", "sse", "stdio"),
        default="streamable-http",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> None:
    args = parse_args(argv)

    from dlubal_rfem_mcp_server.app import create_app
    from dlubal_rfem_mcp_server.config import Settings

    app = create_app(Settings.load())
    app.run(
        transport=args.transport,
        host=args.host,
        port=args.port,
        show_banner=False,
    )


if __name__ == "__main__":
    main()
