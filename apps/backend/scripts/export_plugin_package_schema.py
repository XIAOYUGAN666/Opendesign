"""Export the Agent-owned portable extension and setup contracts."""

import argparse
import json
from pathlib import Path

from src.agent.plugins.install.setup import SetupRequestWire
from src.agent.plugins.mcp.declaration import RemoteAuth
from src.agent.plugins.package.manifest import MarketSnapshot
from src.agent.subagents.collaboration.definition import PluginAgents, RoleMetadata


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    rendered = json.dumps({
        "market": MarketSnapshot.model_json_schema(),
        "remoteAuth": RemoteAuth.model_json_schema(),
        "setupRequest": SetupRequestWire.model_json_schema(),
        "pluginAgents": PluginAgents.model_json_schema(),
        "pluginRoleMetadata": RoleMetadata.model_json_schema(),
        "publisherPolicy": json.loads((
            Path(__file__).parents[1] / "src/agent/plugins/package/resources/publisher-trust.v1.json"
        ).read_bytes()),
    }, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if args.output is None:
        print(rendered, end="")
    else:
        args.output.write_bytes(rendered.encode("utf-8"))


if __name__ == "__main__":
    main()
