"""Version selection from the most recent verified official market."""

import json
import re
from collections.abc import Iterable, Mapping
from pathlib import Path
from threading import RLock
from time import time

import httpx

from .configuration.store import atomic_write
from .package.manifest import MarketRelease
from .package.trust import PublisherTrust, digest, read_json

_REPOSITORY = "XIAOYUGAN666/opendesign-plugins"
_MAX_MARKET_BYTES = 8 * 1024 * 1024


async def _market_bytes(client: httpx.AsyncClient, url: str) -> bytes:
    async with client.stream("GET", url, follow_redirects=False) as response:
        response.raise_for_status()
        data = bytearray()
        async for chunk in response.aiter_bytes():
            data.extend(chunk)
            if len(data) > _MAX_MARKET_BYTES:
                raise ValueError("marketplaceTooLarge")
    return bytes(data)


async def refresh_official_market(
    index: "MarketIndex", client: httpx.AsyncClient, now: int
) -> str:
    commit = read_json(await _market_bytes(
        client, f"https://api.github.com/repos/{_REPOSITORY}/commits/main"
    )).get("sha")
    if not isinstance(commit, str) or not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("invalidMarketplaceCommit")
    raw = await _market_bytes(
        client,
        f"https://raw.githubusercontent.com/{_REPOSITORY}/{commit}/.agents/plugins/marketplace.snapshot.json",
    )
    index.refresh(raw, PublisherTrust.official(), now)
    return commit


class MarketIndex:
    def __init__(self, history_path: Path | None = None):
        self._history_path = history_path
        history = read_json(history_path.read_bytes()) if history_path and history_path.exists() else {}
        self.sequence = history.get("sequence", 0)
        self._releases: dict[tuple[str, str], MarketRelease] = {}
        self._recommended: dict[str, str] = {}
        self._revocations = {tuple(item) for item in history.get("revocations", [])}
        self._identities = {(package, version): checksum for package, version, checksum in history.get("identities", [])}
        self._snapshot_digest = history.get("snapshotDigest")
        self._expires_at: int | None = None
        self._lock = RLock()

    def refresh(self, raw: bytes, trust: PublisherTrust, now: int) -> None:
        snapshot, releases = trust.verify_market(raw, now)
        checksum = digest(raw)
        with self._lock:
            if snapshot.sequence == self.sequence and checksum == self._snapshot_digest:
                self._releases = {(r.package_id, r.version): r for r in releases}
                self._recommended = dict(snapshot.recommended)
            else:
                self._replace(snapshot.sequence, releases, snapshot.recommended, checksum)
            self._expires_at = snapshot.expiresAt

    def replace(
        self, sequence: int, releases: Iterable[MarketRelease], recommended: Mapping[str, str],
    ) -> None:
        with self._lock:
            self._replace(sequence, releases, recommended, None)

    def _replace(
        self, sequence: int, releases: Iterable[MarketRelease],
        recommended: Mapping[str, str], snapshot_digest: str | None,
    ) -> None:
        if type(sequence) is not int or not self.sequence < sequence < 2**64:
            raise ValueError("marketplaceSequenceRollback")
        versions: dict[tuple[str, str], MarketRelease] = {}
        revocations = self._revocations.copy()
        identities = self._identities.copy()
        markets = set()
        for release in releases:
            markets.add(release.marketplace)
            key = (release.package_id, release.version)
            if key in versions or identities.get(key, release.archive_digest) != release.archive_digest:
                raise ValueError("invalidMarketRelease")
            versions[key] = release
            identities[key] = release.archive_digest
            if release.revoked:
                revocations.add((release.package_id, release.archive_digest))
        if len(markets) > 1 or any(
            (release := versions.get((package_id, version))) is None
            or (package_id, release.archive_digest) in revocations
            for package_id, version in recommended.items()
        ):
            raise ValueError("invalidMarketRelease")
        if self._history_path is not None:
            atomic_write(self._history_path, json.dumps({
                "sequence": sequence,
                "snapshotDigest": snapshot_digest,
                "revocations": sorted(revocations),
                "identities": sorted((*key, checksum) for key, checksum in identities.items()),
            }))
        self._releases = versions
        self._recommended = dict(recommended)
        self._revocations = revocations
        self._identities = identities
        self._snapshot_digest = snapshot_digest
        self.sequence = sequence

    def select(self, package_id: str, version: str | None = None, *, now: int | None = None) -> MarketRelease:
        with self._lock:
            if self._expires_at is not None and (time() if now is None else now) >= self._expires_at:
                raise ValueError("marketplaceExpired")
            selected = version if version is not None else self._recommended.get(package_id)
            release = self._releases.get((package_id, selected)) if selected else None
            if release is None or (package_id, release.archive_digest) in self._revocations:
                raise ValueError("releaseUnavailable")
            return release
