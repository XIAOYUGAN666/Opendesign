"""Version selection from the most recent verified official market."""

import asyncio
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
OFFICIAL_REPOSITORY_IDENTITY = f"github:{_REPOSITORY}"
_MAX_MARKET_BYTES = 8 * 1024 * 1024


async def _market_bytes(client: httpx.AsyncClient, url: str, maximum: int = _MAX_MARKET_BYTES) -> bytes:
    async with client.stream("GET", url, follow_redirects=False) as response:
        response.raise_for_status()
        data = bytearray()
        async for chunk in response.aiter_bytes():
            data.extend(chunk)
            if len(data) > maximum:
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
    try:
        raw = await _market_bytes(
            client,
            f"https://raw.githubusercontent.com/{_REPOSITORY}/{commit}/.agents/plugins/marketplace.agent.snapshot.json",
        )
    except httpx.HTTPStatusError as error:
        if error.response.status_code == 404:
            raise ValueError("marketplaceNotPublished") from error
        raise
    trust = await asyncio.to_thread(PublisherTrust.official)
    snapshot, releases = await asyncio.to_thread(trust.verify_market, raw, now)
    base = f"https://raw.githubusercontent.com/{_REPOSITORY}/{commit}"
    published = await _market_bytes(client, f"{base}/.agents/plugins/marketplace.snapshot.json")
    discovery = await _market_bytes(client, f"{base}/.agents/plugins/marketplace.json")
    views = await asyncio.to_thread(_published_views, published, discovery, snapshot, releases, trust, now)
    manifests = await asyncio.gather(*(
        _market_bytes(client, f"{base}/published/{package}/plugin.json")
        for package in views
    ))
    entries = dict(
        (package, _published_entry(raw_manifest, commit, package, view))
        for (package, view), raw_manifest in zip(views.items(), manifests, strict=True)
    )

    await asyncio.to_thread(
        index.refresh, raw, trust, now,
        presentation=(entries, commit, published, discovery, dict(zip(
            views, (manifest.decode("utf-8") for manifest in manifests), strict=True,
        ))),
    )
    return commit


def _published_views(raw, discovery, snapshot, releases, trust, now):
    envelope = read_json(raw)
    receipts = {
        item["release"]["packageId"]: (item["release"]["pluginVersion"], item["archive"]["sha256"], kind)
        for kind, name in (("plugin", "releases"), ("skill", "skillReleases"))
        for item in envelope[name] if item.get("revoked") is False
    }
    if (
        envelope["repositoryIdentity"] != snapshot.repositoryIdentity
        or envelope["sequence"] != snapshot.sequence
        or not envelope["notBefore"] <= now < envelope["expiresAt"]
    ):
        raise ValueError("invalidMarketplacePresentation")
    trust.verify_marketplace_envelope(envelope, snapshot.repositoryIdentity, set(receipts))
    if digest(discovery) != envelope["marketplaceSha256"]:
        raise ValueError("invalidMarketplacePresentation")
    categories = {
        item["name"]: item["category"] for item in read_json(discovery)["plugins"]
        if isinstance(item.get("category"), str) and item["category"].strip()
    }
    recommended = {r.package_id: (r.version, r.archive_digest) for r in releases
                   if snapshot.recommended.get(r.package_id) == r.version}
    if any(receipts.get(package, ())[:2] != binding
           for package, binding in recommended.items()):
        raise ValueError("invalidMarketplacePresentation")
    views = {}
    for view in envelope["views"]:
        package = view["packageId"]
        if package not in snapshot.recommended:
            continue
        if view["sourcePath"] != f"./published/{package}" or package in views:
            raise ValueError("invalidMarketplacePresentation")
        views[package] = (receipts[package][2], snapshot.recommended[package], {
            item["path"]: item["sha256"] for item in view["files"]
        }, categories.get(package))
    if views.keys() != snapshot.recommended.keys():
        raise ValueError("invalidMarketplacePresentation")
    return views


def _published_entry(raw, commit, package, view):
    kind, version, files, category = view
    if digest(raw) != files.get("plugin.json"):
        raise ValueError("invalidMarketplacePresentation")
    manifest = read_json(raw)
    if manifest.get("name") != package or manifest.get("version") != version:
        raise ValueError("invalidMarketplacePresentation")
    interface = manifest_interface(manifest)
    if category is not None:
        interface["category"] = category
    return {
        "kind": kind, "interface": interface, "commit": commit,
        "assets": {path: checksum for path, checksum in files.items() if path.startswith("assets/")},
    }


def manifest_interface(manifest: dict) -> dict:
    interface = dict(manifest.get("extensions", {}).get("com.openai", {}).get("interface", {}))
    description = manifest.get("description")
    if isinstance(description, str):
        interface.setdefault("shortDescription", description)
    author = manifest.get("author")
    if isinstance(author, dict) and isinstance(author.get("name"), str):
        interface.setdefault("developerName", author["name"])
    return interface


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
        self._cached_snapshot = history_path.with_name("market-snapshot.json") if history_path else None
        self._presentation_path = history_path.with_name("market-presentation.json") if history_path else None
        self._presentation: dict = {}
        if self._cached_snapshot is not None and self._cached_snapshot.is_file():
            try:
                raw = self._cached_snapshot.read_bytes()
                trust = PublisherTrust.official()
                now = int(time())
                self.refresh(raw, trust, now)
                if self._presentation_path and self._presentation_path.is_file():
                    cached = read_json(self._presentation_path.read_bytes())
                    commit = cached["commit"]
                    if re.fullmatch(r"[0-9a-f]{40}", commit):
                        snapshot, releases = trust.verify_market(raw, now)
                        views = _published_views(
                            cached["snapshot"].encode(), cached["discovery"].encode(),
                            snapshot, releases, trust, now,
                        )
                        self._presentation = {
                            package: _published_entry(cached["manifests"][package].encode(), commit, package, view)
                            for package, view in views.items()
                        }
            except (OSError, ValueError, KeyError, TypeError, AttributeError):
                pass

    def presentation(self, package_id: str) -> dict:
        with self._lock:
            if package_id not in self._recommended or (
                self._expires_at is not None and time() >= self._expires_at
            ):
                return {}
            return self._presentation.get(package_id, {})

    def refresh(self, raw: bytes, trust: PublisherTrust, now: int, *, presentation=None) -> None:
        snapshot, releases = trust.verify_market(raw, now)
        checksum = digest(raw)
        with self._lock:
            if snapshot.sequence == self.sequence and checksum == self._snapshot_digest:
                self._releases = {(r.package_id, r.version): r for r in releases}
                self._recommended = dict(snapshot.recommended)
            else:
                self._replace(snapshot.sequence, releases, snapshot.recommended, checksum)
                if self._cached_snapshot is not None:
                    atomic_write(self._cached_snapshot, raw.decode("utf-8"))
            self._expires_at = snapshot.expiresAt
            if presentation is not None:
                entries, commit, published, discovery, manifests = presentation
                if self._presentation_path:
                    atomic_write(self._presentation_path, json.dumps({
                        "commit": commit, "snapshot": published.decode("utf-8"),
                        "discovery": discovery.decode("utf-8"), "manifests": manifests,
                    }))
                self._presentation = entries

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
        self._presentation = {}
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

    def catalog(self) -> dict[str, tuple[str | None, tuple[MarketRelease, ...]]]:
        with self._lock:
            if self._expires_at is not None and time() >= self._expires_at:
                return {}
            entries: dict[str, list[MarketRelease]] = {}
            for release in self._releases.values():
                if (release.package_id, release.archive_digest) not in self._revocations:
                    entries.setdefault(release.package_id, []).append(release)
            return {
                package: (self._recommended.get(package), tuple(sorted(versions, key=lambda release: release.release_sequence, reverse=True)))
                for package, versions in sorted(entries.items())
            }
