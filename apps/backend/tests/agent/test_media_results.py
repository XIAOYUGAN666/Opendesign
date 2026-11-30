from __future__ import annotations

import pytest
from pydantic import ValidationError

from src.agent.attachments.media_results import (
    MediaDeliveryArtifactV1,
    MediaDeliveryFailure,
)


def test_media_delivery_artifact_preserves_original_content_and_artifact() -> None:
    original_content = [
        "Viewport captured.",
        {"type": "image", "data": "AAECAw==", "mimeType": "image/png"},
    ]
    original_artifact = {"source": "mcp", "raw": {"id": "capture-1"}}

    artifact = MediaDeliveryArtifactV1(
        kind="media-delivery",
        version=1,
        phase="tool_media_delivery",
        original_content=original_content,
        original_artifact=original_artifact,
        failures=[
            MediaDeliveryFailure(
                code="unsupported_media",
                media_index=1,
                safe_message="The selected model cannot accept this image.",
            )
        ],
    )

    assert artifact.kind == "media-delivery"
    assert artifact.version == 1
    assert artifact.phase == "tool_media_delivery"
    assert artifact.original_content == original_content
    assert artifact.original_artifact == original_artifact
    assert artifact.failures[0].media_index == 1


def test_media_delivery_failure_rejects_unknown_codes_and_negative_indices() -> None:
    with pytest.raises(ValidationError):
        MediaDeliveryFailure(
            code="connector_failed",
            media_index=0,
            safe_message="Not a media delivery error.",
        )

    with pytest.raises(ValidationError):
        MediaDeliveryFailure(
            code="invalid_media",
            media_index=-1,
            safe_message="The image could not be decoded.",
        )


def test_media_delivery_artifact_requires_at_least_one_failure() -> None:
    with pytest.raises(ValidationError):
        MediaDeliveryArtifactV1(
            kind="media-delivery",
            version=1,
            phase="tool_media_delivery",
            original_content=[{"type": "text", "text": "capture complete"}],
            original_artifact=None,
            failures=[],
        )
