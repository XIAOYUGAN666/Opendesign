"""Agent-owned state paths for the installed plugin runtime."""

from dataclasses import dataclass
from pathlib import Path
from uuid import UUID

from ..package.manifest import MarketRelease, package_path
from ..package.trust import read_json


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
        return self.package_files("cache", release) / release.version

    def package_record(self, release: MarketRelease) -> Path:
        return self.root / "installed" / release.marketplace / f"{release.package_id}.json"

    def package_data(self, release: MarketRelease) -> Path:
        return self.package_files("data", release)

    def file_generation_record(self, marketplace: str, package_id: str) -> Path:
        (marketplace,) = package_path(marketplace)
        (package_id,) = package_path(package_id)
        return self.root / "file-generations" / marketplace / f"{package_id}.json"

    def file_generations(self, marketplace: str, package_id: str) -> dict:
        record = self.file_generation_record(marketplace, package_id)
        if record.resolve() != self.root.resolve() / record.relative_to(self.root):
            raise ValueError("invalidPluginFileGeneration")
        try:
            return read_json(record.read_bytes())
        except FileNotFoundError:
            return {"current": None, "retired": []}

    def package_files(self, area: str, release: MarketRelease) -> Path:
        generation = self.file_generations(release.marketplace, release.package_id)["current"]
        return self.generation_path(area, release.marketplace, release.package_id, generation)

    def generation_path(
        self, area: str, marketplace: str, package_id: str, generation: str | None,
    ) -> Path:
        base = self.root / area / marketplace / package_id
        if generation is None:
            return base
        if UUID(hex=generation).hex != generation:
            raise ValueError("invalidPluginFileGeneration")
        return base.with_name(f"{package_id}~{generation}")
