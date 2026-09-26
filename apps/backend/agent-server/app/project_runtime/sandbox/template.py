from __future__ import annotations

import json
import os
import re
from hashlib import sha256
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

_TEMPLATE_ID = re.compile(r"^[A-Za-z0-9._-]{1,128}$")
_FINGERPRINT = re.compile(r"^[0-9a-f]{64}$")
_MANIFEST_ENV = "AGENT_SERVER_TEMPLATE_MANIFEST"


class SandboxTemplateError(RuntimeError):
    def __init__(self, category: str = "SANDBOX_TEMPLATE_UNAVAILABLE") -> None:
        super().__init__(category)
        self.category = category


@dataclass(frozen=True, slots=True)
class TemplateIdentity:
    template_id: str
    fingerprint: str

    def __post_init__(self) -> None:
        if not _TEMPLATE_ID.fullmatch(self.template_id):
            raise SandboxTemplateError("SANDBOX_TEMPLATE_INVALID")
        if not _FINGERPRINT.fullmatch(self.fingerprint):
            raise SandboxTemplateError("SANDBOX_TEMPLATE_INVALID")


# A stable mapping identity for the SDK's default sandbox. It is never passed
# as a provider Template ID; the provider receives template=None.
DEFAULT_TEMPLATE_IDENTITY = TemplateIdentity(
    "e2b-default", sha256(b"e2b-default-v1").hexdigest()
)


def load_template_identity(
    environment: Mapping[str, str] | None = None,
) -> TemplateIdentity | None:
    """Load the deployment-pinned Template ID without exposing its manifest path."""

    values = os.environ if environment is None else environment
    manifest_path = values.get(_MANIFEST_ENV, "").strip()
    if not manifest_path:
        return None
    try:
        payload = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
        if not isinstance(payload, dict) or set(payload) != {
            "schemaVersion",
            "templateId",
            "fingerprint",
        }:
            raise SandboxTemplateError("SANDBOX_TEMPLATE_INVALID")
        if payload["schemaVersion"] != 1:
            raise SandboxTemplateError("SANDBOX_TEMPLATE_INVALID")
        if not isinstance(payload["templateId"], str) or not isinstance(
            payload["fingerprint"], str
        ):
            raise SandboxTemplateError("SANDBOX_TEMPLATE_INVALID")
        return TemplateIdentity(
            template_id=payload["templateId"],
            fingerprint=payload["fingerprint"],
        )
    except SandboxTemplateError:
        raise
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, TypeError) as error:
        raise SandboxTemplateError() from error
