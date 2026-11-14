"""Freeze enabled installed Skills and their signed resources for a Run."""

import re
import shutil
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

from ..package.installed import installed_metadata
from ..package.manifest import package_path


@dataclass(frozen=True, slots=True)
class SkillRunSnapshot:
    root: Path
    parent: Path
    activation_revision: int
    discovery_sources: tuple[str, ...]

    def close(self):
        if self.root.parent != self.parent or not re.fullmatch(r"[0-9a-f]{32}", self.root.name):
            raise ValueError("invalidSkillSnapshot")
        if self.root.exists():
            shutil.rmtree(self.root)


def build_skill_snapshot(runtime, admitted):
    preferences = admitted.preferences
    parent = runtime.layout.root / "run-skills"
    root = parent / uuid4().hex
    root.mkdir(parents=True)
    sources = set()
    try:
        for package in admitted.packages:
            release = package.release
            if not preferences.get(("plugin", release.marketplace, release.package_id), False):
                continue
            metadata = installed_metadata(runtime.layout, package)
            for skill in metadata.skills:
                if not preferences.get(("skill", skill.plugin_id, skill.id), True):
                    continue
                sources.add(skill.source_id)
                prefix = skill.relative_path.removesuffix("SKILL.md")
                mount = root / ".plugin-sources" / skill.source_id / skill.title
                for name in metadata.files:
                    if not name.startswith(prefix):
                        continue
                    destination = mount.joinpath(*package_path(name[len(prefix):]))
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    destination.write_bytes(metadata.read(name))
    except BaseException:
        shutil.rmtree(root)
        raise
    paths = ("/skills/", *(f"/skills/.plugin-sources/{source}/" for source in sorted(sources)))
    return SkillRunSnapshot(root=root, parent=parent, activation_revision=admitted.configuration_version, discovery_sources=paths)
