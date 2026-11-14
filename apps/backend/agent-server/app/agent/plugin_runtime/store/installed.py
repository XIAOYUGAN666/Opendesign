"""Installed package records independent of setup and enablement."""

import json
from dataclasses import asdict, dataclass
from uuid import uuid4

from ..configuration.store import atomic_write
from ..package.manifest import MarketRelease
from .layout import PluginLayout


@dataclass(frozen=True, slots=True)
class InstalledPackage:
    installation_id: str
    release: MarketRelease
    initial_enable_version: int | None


class InstalledStore:
    def __init__(self, layout: PluginLayout):
        self.layout = layout

    def read_current(self, release: MarketRelease) -> InstalledPackage | None:
        try:
            data = json.loads(self.layout.package_record(release).read_text(encoding="utf-8"))
        except FileNotFoundError:
            return None
        current = MarketRelease(**data["release"])
        if (current.marketplace, current.package_id) != (release.marketplace, release.package_id):
            raise ValueError("invalidInstallation")
        return InstalledPackage(data["installation_id"], current, data["initial_enable_version"])

    def write(self, package: InstalledPackage) -> None:
        atomic_write(self.layout.package_record(package.release), json.dumps(asdict(package)))

    def replacement_path(self, release: MarketRelease):
        return self.layout.package_record(release).with_suffix(".replacement.json")

    def read_available(self, release: MarketRelease) -> InstalledPackage | None:
        if self.replacement_path(release).exists():
            return None
        return self.read_current(release)

    def record(self, release: MarketRelease, observed_version: int) -> InstalledPackage:
        current = self.read_current(release)
        if current is not None and current.release == release:
            return current
        record = InstalledPackage(
            current.installation_id if current else uuid4().hex,
            release,
            current.initial_enable_version if current else observed_version,
        )
        self.write(record)
        return record
