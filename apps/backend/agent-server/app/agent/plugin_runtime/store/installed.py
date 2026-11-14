"""Installed package records independent of setup and enablement."""

import json
from dataclasses import asdict, dataclass
from pathlib import Path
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
        return self.find(release.marketplace, release.package_id)

    def find(self, marketplace: str, package_id: str) -> InstalledPackage | None:
        from ..package.manifest import package_path

        (marketplace,) = package_path(marketplace)
        (package_id,) = package_path(package_id)
        package = self._read(self.layout.root / "installed" / marketplace / f"{package_id}.json")
        if package is not None and (
            package.release.marketplace, package.release.package_id
        ) != (marketplace, package_id):
            raise ValueError("invalidInstallation")
        return package

    @staticmethod
    def _read(path: Path) -> InstalledPackage | None:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return None
        current = MarketRelease(**data["release"])
        return InstalledPackage(data["installation_id"], current, data["initial_enable_version"])

    def packages(self, *, available_only: bool = False) -> tuple[InstalledPackage, ...]:
        packages = []
        for path in sorted((self.layout.root / "installed").glob("*/*.json")):
            if path.name.endswith(".replacement.json"):
                continue
            package = self._read(path)
            if package is not None and self.layout.package_record(package.release) == path:
                if not available_only or not self.replacement_path(package.release).exists():
                    packages.append(package)
        return tuple(packages)

    def available_packages(self) -> tuple[InstalledPackage, ...]:
        return self.packages(available_only=True)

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
