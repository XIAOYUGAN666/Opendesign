from __future__ import annotations

import os

from dlubal_rfem_mcp_server.app import mcp


def main() -> None:
    mcp.run(
        transport="http",
        host="127.0.0.1",
        port=int(os.environ.get("PORT", "8765")),
        path="/mcp",
        show_banner=False,
    )


if __name__ == "__main__":
    main()
