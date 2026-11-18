"""Artifact digest and publisher signature primitives."""

import hashlib
import json
import math
from collections.abc import Mapping
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from .manifest import MarketRelease, MarketSnapshot


def canonical_bytes(payload: object) -> bytes:
    return json.dumps(
        payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode("utf-8")


def digest(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def verify_signature(public_key: str, payload: object, signature: str) -> None:
    try:
        key = Ed25519PublicKey.from_public_bytes(bytes.fromhex(public_key))
        key.verify(bytes.fromhex(signature), canonical_bytes(payload))
    except (InvalidSignature, ValueError, TypeError) as error:
        raise ValueError("invalidSignature") from error


def read_json(raw: bytes) -> dict:
    def pairs(items):
        result = {}
        for name, value in items:
            if name in result:
                raise ValueError("duplicateJsonKey")
            result[name] = value
        return result

    def reject_nonfinite(_value):
        raise ValueError("invalidJsonNumber")

    def finite_float(value):
        number = float(value)
        if not math.isfinite(number):
            raise ValueError("invalidJsonNumber")
        return number

    value = json.loads(raw, object_pairs_hook=pairs, parse_constant=reject_nonfinite, parse_float=finite_float)
    if not isinstance(value, dict):
        raise ValueError("invalidJsonObject")
    return value


class PublisherTrust:
    def __init__(self, policy: Mapping):
        self.publishers = policy["publishers"]

    @classmethod
    def official(cls):
        path = Path(__file__).with_name("resources") / "publisher-trust.v1.json"
        return cls(read_json(path.read_bytes()))

    def _verify(self, envelope: dict, repository: str, scope: str, packages: set[str]) -> None:
        publisher = self.publishers.get(envelope["publisherKeyId"])
        if (
            publisher is None
            or publisher["scope"]["repositoryIdentity"] != repository
            or not packages <= set(publisher["scope"][scope])
        ):
            raise ValueError("publisherScopeDenied")
        payload = {key: value for key, value in envelope.items() if key != "signature"}
        verify_signature(
            publisher["publicKey"], {"signatureSchemaVersion": 1, **payload}, envelope["signature"]
        )

    def verify_market(self, raw: bytes, now: int) -> tuple[MarketSnapshot, tuple[MarketRelease, ...]]:
        envelope = read_json(raw)
        snapshot = MarketSnapshot.model_validate(envelope)
        if not snapshot.notBefore <= now < snapshot.expiresAt:
            raise ValueError("marketplaceExpired")
        repository = snapshot.repositoryIdentity
        self._verify(envelope, repository, "marketplacePackages", {r.packageId for r in snapshot.releases})
        releases = []
        for binding, signed in zip(snapshot.releases, envelope["releases"], strict=True):
            self._verify(signed, repository, "releasePackages", {binding.packageId})
            releases.append(MarketRelease(
                snapshot.marketplace, binding.packageId, binding.pluginVersion,
                binding.releaseSequence, binding.archiveDigest, binding.archiveUrl,
                binding.revoked, binding.filesDigest,
            ))
        return snapshot, tuple(releases)

    def verify_marketplace_envelope(self, envelope: dict, repository: str, packages: set[str]) -> None:
        self._verify(envelope, repository, "marketplacePackages", packages)
