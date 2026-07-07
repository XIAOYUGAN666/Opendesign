from __future__ import annotations

import os

from .logging_config import setup_logging
from .server import mcp


def main() -> None:
    setup_logging()
    mcp.run(
        transport="http",
        host="127.0.0.1",
        port=int(os.environ.get("PORT", "8765")),
        path="/mcp",
    )


if __name__ == "__main__":
    main()
