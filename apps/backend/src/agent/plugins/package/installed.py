"""Read verified package declarations once per installed artifact identity."""

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from ..mcp.declaration import validate_servers
from ..skills.inventory import Skill, inventory
from src.agent.subagents.collaboration.definition import MAX_ROLE_BYTES, PluginRole, load_roles
from ..store.installed import InstalledPackage
from ..store.layout import PluginLayout
from .manifest import MarketRelease, package_path, validate_portable_manifest
from .trust import digest, read_json


@dataclass(frozen=True, slots=True)
class InstalledMetadata:
    root: Path
    manifest: dict
    files: dict[str, str]
    servers: dict[str, dict]
    skills: tuple[Skill, ...]
    roles: tuple[PluginRole, ...] = ()

    def read(self, name: str, *, maximum: int = 8 * 1024 * 1024) -> bytes:
        path = self.root.joinpath(*package_path(name)).resolve(strict=True)
        if not path.is_relative_to(self.root) or name not in self.files:
            raise ValueError("invalidPackageResource")
        with path.open("rb") as stream:
            content = stream.read(maximum + 1)
        if len(content) > maximum or digest(content) != self.files[name]:
            raise ValueError("invalidPackageResource")
        return content


@lru_cache(maxsize=128)
def _load(root: Path, release: MarketRelease) -> InstalledMetadata:
    index = root / "files.json"
    if index.exists():
        raw = index.read_bytes()
        if digest(raw) != release.files_digest:
            raise ValueError("invalidPackageInventory")
        files = {item["path"]: item["sha256"] for item in read_json(raw)["files"]}
    else:
        from .trust import canonical_bytes

        rows = []
        for path in sorted(root.rglob("*")):
            if not path.is_file():
                continue
            relative = path.relative_to(root).as_posix()
            if path.resolve() != path or path.stat().st_size > 8 * 1024 * 1024:
                raise ValueError("invalidPackageInventory")
            content = path.read_bytes()
            rows.append({"path": relative, "byteLength": len(content), "sha256": digest(content)})
        if digest(canonical_bytes(sorted(rows, key=lambda item: item["path"]))) != release.files_digest:
            raise ValueError("invalidPackageInventory")
        files = {item["path"]: item["sha256"] for item in rows}
    data = InstalledMetadata(root, {}, files, {}, ())
    manifest = read_json(data.read("plugin.json"))
    validate_portable_manifest(manifest)
    if (manifest["name"], manifest["version"]) != (release.package_id, release.version):
        raise ValueError("invalidPackageIdentity")
    config = read_json(data.read("mcp.json")) if "mcp.json" in files else {}
    servers = validate_servers(manifest, config)
    for server in servers.values():
        if server["type"] == "stdio" and server["command"][2:] not in files:
            raise ValueError("invalidMcpCommand")
    plugin_id = f"{release.package_id}@{release.marketplace}"
    roles = load_roles(manifest, servers, lambda name: data.read(name, maximum=MAX_ROLE_BYTES))
    return InstalledMetadata(root, manifest, files, servers, inventory(root, plugin_id, files), roles)


def installed_metadata(layout: PluginLayout, package: InstalledPackage) -> InstalledMetadata:
    cache = layout.package_cache(package.release)
    root = cache.resolve(strict=True)
    if root != layout.root.resolve().joinpath(cache.relative_to(layout.root)):
        raise ValueError("invalidPackageCache")
    return _load(root, package.release)
