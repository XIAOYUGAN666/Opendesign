"""Export the Agent-owned portable extension and setup contracts."""

import json
from pathlib import Path

from app.agent.plugin_runtime.install.setup import SetupRequestWire
from app.agent.plugin_runtime.mcp.declaration import RemoteAuth
from app.agent.plugin_runtime.package.manifest import MarketSnapshot


def main():
    print(json.dumps({
        "market": MarketSnapshot.model_json_schema(),
        "remoteAuth": RemoteAuth.model_json_schema(),
        "setupRequest": SetupRequestWire.model_json_schema(),
        "publisherPolicy": json.loads((
            Path(__file__).parents[1] / "app/agent/plugin_runtime/package/resources/publisher-trust.v1.json"
        ).read_bytes()),
    }, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
