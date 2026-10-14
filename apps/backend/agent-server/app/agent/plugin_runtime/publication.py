"""Derive declaration fingerprints from the Host-validated signed MCP preview.

The full catalog digest binds presentation too. The permission fingerprint
excludes only MCP display names/descriptions; it does not attest handler code.
"""

from app.agent.plugin_runtime.discovery import canonical_digest, normalize_tools
from app.agent.plugin_runtime.types import (
    InstalledPluginPublicationV1,
    InstalledPluginSubmissionV1,
)


def derive_publication(
    submission: InstalledPluginSubmissionV1,
) -> InstalledPluginPublicationV1:
    # Revalidate even a model_construct/model_copy input before deriving authority.
    submission = InstalledPluginSubmissionV1.model_validate_json(
        submission.model_dump_json()
    )
    payload = submission.model_dump(mode="json")
    declarations = []
    for tool in normalize_tools(submission.tools):
        semantics = {
            key: value
            for key, value in tool.items()
            if key not in {"title", "description"}
        }
        if "annotations" in semantics:
            # MCP explicitly defines annotations.title as a display name.
            annotations = {
                key: value
                for key, value in semantics["annotations"].items()
                if key != "title"
            }
            if annotations:
                semantics["annotations"] = annotations
            else:
                semantics.pop("annotations")
        declarations.append(
            {
                **tool,
                "semanticFingerprint": canonical_digest(
                    {"semanticProjectionVersion": 1, "tool": semantics}
                ),
            }
        )
    payload["tools"] = declarations
    return InstalledPluginPublicationV1.model_validate(payload)
