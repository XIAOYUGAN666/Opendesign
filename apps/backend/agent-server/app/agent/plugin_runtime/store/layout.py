"""Agent-owned state paths for the installed plugin runtime."""

from dataclasses import dataclass
from pathlib import Path

from ..package.manifest import MarketRelease


@dataclass(frozen=True, slots=True)
class PluginLayout:
    state_dir: Path

    @property
    def root(self) -> Path:
        return self.state_dir / "plugin-store"

    @property
    def transactions(self) -> Path:
        return self.root / "transactions"

    def package_cache(self, release: MarketRelease) -> Path:
        return self.root / "cache" / release.marketplace / release.package_id / release.version

    def package_record(self, release: MarketRelease) -> Path:
        return self.root / "installed" / release.marketplace / f"{release.package_id}.json"

    def package_data(self, release: MarketRelease) -> Path:
        return self.root / "data" / release.marketplace / release.package_id
