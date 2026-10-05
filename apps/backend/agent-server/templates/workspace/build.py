from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

from e2b import Template

_BUILD_SPEC = {
    "schemaVersion": 1,
    "baseImage": "ubuntu:22.04",
    "aptPackages": ["git"],
    "workdir": "/workspace",
    "e2bSdk": "2.46.4",
}


def build_fingerprint() -> str:
    canonical = json.dumps(_BUILD_SPEC, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def build_template():
    """Build the generic workspace toolchain using the pinned E2B SDK API."""

    builder = Template().from_image(_BUILD_SPEC["baseImage"])
    builder.apt_install(_BUILD_SPEC["aptPackages"])
    builder.make_dir(_BUILD_SPEC["workdir"])
    builder.set_workdir(_BUILD_SPEC["workdir"])
    fingerprint = build_fingerprint()
    return Template.build(
        builder,
        name="opendesign-workspace-tools",
        alias=f"opendesign-workspace-{fingerprint[:12]}",
        tags=["opendesign", "workspace-tools", fingerprint],
    )


def write_deployment_manifest(template_id: str, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schemaVersion": 1,
        "templateId": template_id,
        "fingerprint": build_fingerprint(),
    }
    temporary = destination.with_suffix(destination.suffix + ".tmp")
    temporary.write_text(
        json.dumps(payload, sort_keys=True, separators=(",", ":")),
        encoding="utf-8",
    )
    temporary.replace(destination)


def main() -> None:
    destination_value = os.environ.get("AGENT_SERVER_TEMPLATE_MANIFEST", "").strip()
    if not destination_value:
        raise SystemExit("AGENT_SERVER_TEMPLATE_MANIFEST is required")
    if not os.environ.get("E2B_API_KEY", ""):
        raise SystemExit("E2B_API_KEY is required")
    build = build_template()
    write_deployment_manifest(build.template_id, Path(destination_value))


if __name__ == "__main__":
    main()
