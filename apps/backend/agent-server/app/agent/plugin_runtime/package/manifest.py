"""Trusted market release identity and contained package paths."""

import json
import re
from dataclasses import dataclass
from functools import cache
from pathlib import Path, PureWindowsPath
from typing import Literal
from urllib.parse import urlsplit

from jsonschema_rs import validator_for
from pydantic import BaseModel, ConfigDict, Field

_ID = re.compile(r"[a-z0-9]+(?:[.-][a-z0-9]+)*")
_VERSION = re.compile(r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)")
_DIGEST = re.compile(r"sha256:[0-9a-f]{64}")


@cache
def _portable_validator():
    schema = Path(__file__).with_name("resources") / "agent-plugins-1.0.0.schema.json"
    return validator_for(json.loads(schema.read_bytes()))


def validate_portable_manifest(manifest: dict) -> None:
    if not _portable_validator().is_valid(manifest):
        raise ValueError("invalidPackageManifest")


class ReleaseBinding(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    packageId: str
    pluginVersion: str
    releaseSequence: int = Field(gt=0, lt=2**64)
    archiveDigest: str
    archiveUrl: str
    filesDigest: str
    revoked: bool = False
    publisherKeyId: str
    signature: str


class MarketSnapshot(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    marketplaceSchemaVersion: Literal[2]
    repositoryIdentity: str
    marketplace: str
    sequence: int = Field(gt=0, lt=2**64)
    notBefore: int
    expiresAt: int
    recommended: dict[str, str]
    releases: list[ReleaseBinding]
    publisherKeyId: str
    signature: str


@dataclass(frozen=True, slots=True)
class MarketRelease:
    marketplace: str
    package_id: str
    version: str
    release_sequence: int
    archive_digest: str
    archive_url: str
    revoked: bool = False
    files_digest: str | None = None

    def __post_init__(self):
        url = urlsplit(self.archive_url)
        if (
            not _ID.fullmatch(self.marketplace)
            or not _ID.fullmatch(self.package_id)
            or not _VERSION.fullmatch(self.version)
            or type(self.release_sequence) is not int
            or not 0 < self.release_sequence < 2**64
            or not _DIGEST.fullmatch(self.archive_digest)
            or (self.files_digest is not None and not _DIGEST.fullmatch(self.files_digest))
            or url.scheme != "https"
            or not url.hostname
            or url.username is not None
            or url.fragment
            or type(self.revoked) is not bool
        ):
            raise ValueError("invalidRelease")


def package_path(name: str) -> tuple[str, ...]:
    parts = tuple(name.split("/"))
    if any(
        part in ("", ".", "..")
        or part.endswith((".", " "))
        or PureWindowsPath(part).is_reserved()
        or any(char in '\\:*?"<>|' or ord(char) < 32 for char in part)
        for part in parts
    ):
        raise ValueError("invalidPackagePath")
    return parts
