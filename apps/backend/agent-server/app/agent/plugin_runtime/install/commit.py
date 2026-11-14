"""Commit files before saving the first enablement preference."""

import json
from dataclasses import replace
from pathlib import Path
from threading import RLock

from ..configuration.model import PreferenceReceipt, PreferenceTarget
from ..configuration.service import PreferenceService
from ..configuration.store import atomic_write
from ..package.manifest import MarketRelease
from ..store.installed import InstalledPackage, InstalledStore


class InstallCommitter:
    def __init__(self, installed: InstalledStore, preferences: PreferenceService):
        self.installed = installed
        self.preferences = preferences
        self._lock = RLock()

    def commit_files(
        self, release: MarketRelease, staging: Path, *, setup_required: bool = False
    ) -> InstalledPackage:
        with self._lock:
            layout = self.installed.layout
            if staging.resolve().parent != layout.transactions.resolve() or not staging.is_dir():
                raise ValueError("invalidStagingDirectory")
            destination = layout.package_cache(release)
            destination.parent.mkdir(parents=True, exist_ok=True)
            if destination.exists():
                raise ValueError("packageVersionAlreadyCached")
            journal = self._journal(release)
            observed_version = self.preferences.read().version
            atomic_write(journal, json.dumps({
                "observedVersion": observed_version,
                "archiveDigest": release.archive_digest,
                "setupRequired": setup_required,
            }))
            staging.rename(destination)
            record = self._record_committed(release, observed_version, setup_required)
            journal.unlink()
            return record

    def _record_committed(self, release, observed_version, setup_required):
        current = self.installed.read_current(release)
        if setup_required and current is not None and current.release != release:
            atomic_write(self.installed.replacement_path(release), json.dumps({
                "target": release.archive_digest,
                "version": release.version,
                "previous": current.release.version,
            }))
            return replace(current, release=release)
        record = self.installed.record(release, observed_version)
        if setup_required:
            atomic_write(self.installed.replacement_path(release), json.dumps({
                "target": release.archive_digest, "version": release.version,
            }))
        return record

    def _journal(self, release: MarketRelease) -> Path:
        return self.installed.layout.transactions / release.marketplace / release.package_id / f"{release.version}.json"

    def recover_committed_files(self, release: MarketRelease) -> InstalledPackage | None:
        with self._lock:
            journal = self._journal(release)
            try:
                data = json.loads(journal.read_bytes())
            except FileNotFoundError:
                return self.installed.read_current(release)
            if release.revoked or data["archiveDigest"] != release.archive_digest:
                raise ValueError("invalidRecoveryRelease")
            if not self.installed.layout.package_cache(release).is_dir():
                return self.installed.read_current(release)
            record = self._record_committed(
                release, data["observedVersion"], data.get("setupRequired", False)
            )
            journal.unlink()
            return record

    def retry_initial_enable(
        self, target: PreferenceTarget, observed_version: int
    ) -> PreferenceReceipt | None:
        current = self.preferences.read()
        if current.version != observed_version and target in current.values:
            return None
        return self.preferences.save_preference(target, True, current.version)

    def complete_initial_enable(self, package: InstalledPackage) -> PreferenceReceipt | None:
        with self._lock:
            current = self.installed.read_current(package.release)
            if current != package or package.initial_enable_version is None:
                return None
            release = package.release
            target = ("plugin", release.marketplace, release.package_id)
            receipt = self.retry_initial_enable(target, package.initial_enable_version)
            self.installed.write(replace(package, initial_enable_version=None))
            return receipt
