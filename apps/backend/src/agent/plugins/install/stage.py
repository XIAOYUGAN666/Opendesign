"""Verify and unpack an authorized archive before it can become installed."""

import hashlib
import os
import re
import shutil
import stat
import tempfile
from collections.abc import Mapping
from pathlib import Path
from zipfile import ZipFile

from ..mcp.declaration import validate_servers
from ..package.manifest import MarketRelease, package_path, validate_portable_manifest
from ..package.trust import canonical_bytes, digest, read_json
from ..store.layout import PluginLayout
from src.agent.subagents.collaboration.definition import MAX_ROLE_BYTES, load_roles
from .settings_actions import SettingsActions


def _file_digest(path: Path) -> str:
    with path.open("rb") as stream:
        return "sha256:" + hashlib.file_digest(stream, "sha256").hexdigest()


def stage_archive(
    layout: PluginLayout, release: MarketRelease, archive: Path,
    inventory: Mapping[str, str] | None = None,
) -> Path:
    if release.revoked or _file_digest(archive) != release.archive_digest:
        raise ValueError("archiveDigestMismatch")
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
            skill_archive = release.files_digest is not None and not {"files.json", "release.json"} & members.keys()
            if release.files_digest is not None and not skill_archive:
                if not {"files.json", "release.json"} <= members.keys() or members["files.json"][0].file_size > 8 * 1024 * 1024:
                    raise ValueError("invalidPackageInventory")
                raw_inventory = bundle.read(members["files.json"][0])
                if digest(raw_inventory) != release.files_digest:
                    raise ValueError("invalidPackageInventory")
                index = read_json(raw_inventory)
                files = index.get("files")
                if index.get("schemaVersion") != 1 or not isinstance(files, list):
                    raise ValueError("invalidPackageInventory")
                signed_inventory: dict[str, str | None] = {}
                for item in files:
                    if not isinstance(item, dict) or set(item) != {"path", "byteLength", "sha256"}:
                        raise ValueError("invalidPackageInventory")
                    name = item["path"]
                    if (
                        not isinstance(name, str) or name not in members or name in signed_inventory
                        or name in {"files.json", "release.json"}
                        or type(item["byteLength"]) is not int or item["byteLength"] != members[name][0].file_size
                        or not isinstance(item["sha256"], str) or not re.fullmatch(r"sha256:[0-9a-f]{64}", item["sha256"])
                    ):
                        raise ValueError("invalidPackageInventory")
                    signed_inventory[name] = item["sha256"]
                signed_inventory["files.json"] = release.files_digest
                # The archive digest authenticates the publisher's own release metadata.
                signed_inventory["release.json"] = None
            else:
                signed_inventory = dict(inventory or {})
            if "plugin.json" not in members or not skill_archive and members.keys() != signed_inventory.keys():
                raise ValueError("invalidPackageInventory")
            free_space = shutil.disk_usage(staging).free
            total_size = sum(member.file_size for member, _ in members.values())
            if total_size > free_space:
                raise ValueError("insufficientPackageSpace")
            if skill_archive and (len(members) > 256 or total_size > 8 * 1024 * 1024 or "mcp.json" in members):
                raise ValueError("invalidPackageInventory")
            skill_inventory = []
            for name, (member, parts) in members.items():
                destination = staging.joinpath(*parts)
                destination.parent.mkdir(parents=True, exist_ok=True)
                with bundle.open(member) as source, destination.open("xb") as target:
                    shutil.copyfileobj(source, target)
                    target.flush()
                    os.fsync(target.fileno())
                if skill_archive:
                    skill_inventory.append({"path": name, "byteLength": member.file_size, "sha256": _file_digest(destination)})
                elif signed_inventory[name] is not None and _file_digest(destination) != signed_inventory[name]:
                    raise ValueError("fileDigestMismatch")
            if skill_archive and digest(canonical_bytes(sorted(skill_inventory, key=lambda item: item["path"]))) != release.files_digest:
                raise ValueError("invalidPackageInventory")
            manifest = read_json((staging / "plugin.json").read_bytes())
            if manifest.get("name") != release.package_id or manifest.get("version") != release.version:
                raise ValueError("invalidPackageIdentity")
            validate_portable_manifest(manifest)
            mcp = read_json((staging / "mcp.json").read_bytes()) if "mcp.json" in members else {}
            servers = validate_servers(manifest, mcp)
            def read_role(name: str) -> bytes:
                if name not in signed_inventory or members[name][0].file_size > MAX_ROLE_BYTES:
                    raise ValueError("invalidPluginRole")
                return (staging / name).read_bytes()

            load_roles(manifest, servers, read_role)
            if any(server["type"] == "stdio" and server["command"][2:] not in members
                   for server in servers.values()):
                raise ValueError("invalidMcpCommand")
            extension = manifest.get("extensions", {}).get("ai.opendesign.desktop", {})
            setup = extension.get("setup")
            if setup is not None:
                if not isinstance(setup, dict) or set(setup) - {
                    "command", "args", "administratorSteps", "credentialSlots", "diagnostics", "settings",
                }:
                    raise ValueError("invalidSetupEntrypoint")
                command = setup.get("command", "")
                args = setup.get("args", [])
                steps = setup.get("administratorSteps", [])
                if (not isinstance(command, str) or command not in members
                        or not isinstance(args, list) or not all(isinstance(arg, str) for arg in args)
                        or not isinstance(steps, list) or not all(isinstance(step, str) for step in steps)):
                    raise ValueError("invalidSetupEntrypoint")
                slots = setup.get("credentialSlots", {})
                native = manifest["extensions"].get("io.github.xiaoyugan666.native", {})
                declared = {slot["fieldId"] for slot in native.get("secretSlots", [])}
                if (
                    type(setup.get("diagnostics", False)) is not bool
                    or not isinstance(slots, dict)
                    or any(step not in {"prepare", "diagnose"} or step in steps
                           or not isinstance(field, str) or field not in declared
                           for step, field in slots.items())
                ):
                    raise ValueError("invalidSetupEntrypoint")
                if "settings" in setup:
                    SettingsActions.model_validate(setup["settings"])
                    if "settings-action" in steps:
                        raise ValueError("invalidSetupEntrypoint")
        return staging
    except BaseException:
        shutil.rmtree(staging)
        raise
