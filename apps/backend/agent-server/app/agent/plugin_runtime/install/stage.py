"""Verify and unpack an authorized archive before it can become installed."""

import hashlib
import os
import shutil
import stat
import tempfile
from collections.abc import Mapping
from pathlib import Path
from zipfile import ZipFile

from ..package.manifest import MarketRelease, package_path, validate_portable_manifest
from ..package.trust import canonical_bytes, digest, read_json
from ..store.layout import PluginLayout


def _file_digest(path: Path) -> str:
    with path.open("rb") as stream:
        return "sha256:" + hashlib.file_digest(stream, "sha256").hexdigest()


def stage_archive(
    layout: PluginLayout, release: MarketRelease, archive: Path, inventory: Mapping[str, str]
) -> Path:
    if release.revoked or _file_digest(archive) != release.archive_digest:
        raise ValueError("archiveDigestMismatch")
    if release.files_digest is not None and digest(canonical_bytes(dict(inventory))) != release.files_digest:
        raise ValueError("invalidPackageInventory")
    layout.transactions.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix="package-", dir=layout.transactions))
    try:
        with ZipFile(archive) as bundle:
            members = {}
            names = set()
            for member in bundle.infolist():
                name = member.filename.removesuffix("/")
                parts = package_path(name)
                case_key = "/".join(parts).casefold()
                unix_type = stat.S_IFMT(member.external_attr >> 16)
                if (
                    case_key in names
                    or (member.create_system == 0 and member.external_attr & 0x400)
                    or unix_type not in (0, stat.S_IFREG, stat.S_IFDIR)
                ):
                    raise ValueError("invalidPackagePath")
                names.add(case_key)
                if not member.is_dir():
                    members[name] = (member, parts)
            if members.keys() != inventory.keys() or "plugin.json" not in members:
                raise ValueError("invalidPackageInventory")
            free_space = shutil.disk_usage(staging).free
            if sum(member.file_size for member, _ in members.values()) > free_space:
                raise ValueError("insufficientPackageSpace")
            for name, (member, parts) in members.items():
                destination = staging.joinpath(*parts)
                destination.parent.mkdir(parents=True, exist_ok=True)
                with bundle.open(member) as source, destination.open("xb") as target:
                    shutil.copyfileobj(source, target)
                    target.flush()
                    os.fsync(target.fileno())
                if _file_digest(destination) != inventory[name]:
                    raise ValueError("fileDigestMismatch")
            manifest = read_json((staging / "plugin.json").read_bytes())
            if manifest.get("name") != release.package_id or manifest.get("version") != release.version:
                raise ValueError("invalidPackageIdentity")
            validate_portable_manifest(manifest)
        return staging
    except BaseException:
        shutil.rmtree(staging)
        raise
