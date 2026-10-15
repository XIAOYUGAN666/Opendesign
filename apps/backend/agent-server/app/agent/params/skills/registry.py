"""Agent-owned skill activation and immutable, validated Host snapshots."""

from __future__ import annotations

import base64
import binascii
import hashlib
import json
import os
import re
import shutil
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from pydantic.alias_generators import to_camel
from app.agent.plugin_runtime.types import PluginIdentityV2, PluginVersion


class SkillRuntimeError(Exception):
    def __init__(self, category: str):
        self.category = category
        super().__init__(category)


class SkillSnapshotCleanupError(SkillRuntimeError):
    def __init__(self, snapshot):
        super().__init__("snapshotCleanupFailed")
        self.snapshot = snapshot


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", alias_generator=to_camel, populate_by_name=True)


class SkillFileV1(Contract):
    relative_path: str = Field(min_length=1, max_length=255)
    digest: str = Field(pattern=r"^sha256:[0-9a-f]{64}$")
    content_base64: str

    @field_validator("relative_path")
    @classmethod
    def valid_path(cls, value: str) -> str:
        parts = value.split("/")
        if (len(parts) > 8 or any(not part or part in {".", ".."} for part in parts)
                or any(char in value for char in "\\:\x00") or value.startswith("/")):
            raise ValueError("invalid relative path")
        return value


class SkillSourceV2(Contract):
    kind: Literal["imported", "plugin"]
    source_id: str = Field(pattern=r"^[a-z][a-z0-9-]{0,63}$")
    skill_id: str = Field(pattern=r"^[a-z][a-z0-9-]{0,63}$")
    plugin_identity: PluginIdentityV2 | None = None
    package_version: PluginVersion | None = None
    content_digest: str = Field(pattern=r"^sha256:[0-9a-f]{64}$")

    @model_validator(mode="after")
    def valid_origin(self):
        if self.kind == "plugin":
            if self.plugin_identity is None or self.package_version is None:
                raise ValueError("plugin origin required")
            origin = self.plugin_identity.sourceIdentity + "\0" + self.plugin_identity.packageId
            expected = "plugin-" + hashlib.sha256(origin.encode("utf-8")).hexdigest()[:16]
            if self.source_id != expected:
                raise ValueError("invalid plugin source identity")
        elif self.plugin_identity is not None or self.package_version is not None or self.source_id != "imported":
            raise ValueError("invalid imported source identity")
        return self


class HostSkillV1(Contract):
    id: str = Field(pattern=r"^[a-z][a-z0-9-]{0,127}$")
    digest: str = Field(pattern=r"^sha256:[0-9a-f]{64}$")
    source: Literal["bundled", "local", "plugin"]
    trusted: bool
    files: list[SkillFileV1] = Field(min_length=1, max_length=256)
    source_identity: SkillSourceV2 | None = None

    @model_validator(mode="after")
    def valid_source(self):
        origin = self.source_identity
        if self.source == "plugin":
            if (origin is None or origin.kind != "plugin" or not self.trusted
                    or self.id != origin.source_id + "--" + origin.skill_id):
                raise ValueError("invalid plugin skill identity")
        elif (re.fullmatch(r"[a-z][a-z0-9-]{0,63}", self.id) is None
              or (origin is not None and (origin.kind != "imported" or origin.skill_id != self.id))):
            raise ValueError("invalid imported skill identity")
        if origin is not None and origin.content_digest != self.digest:
            raise ValueError("source content mismatch")
        return self


class SkillHostSnapshotV1(Contract):
    schema_version: Literal[1]
    host_generation: str = Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9-]{0,63}$")
    revision: int = Field(ge=0)
    skills: list[HostSkillV1] = Field(max_length=256)


class SkillActivationUpdateV1(Contract):
    expected_revision: int = Field(ge=0)
    enabled: bool


class SkillActivationItemV1(Contract):
    id: str = Field(pattern=r"^[a-z][a-z0-9-]{0,127}$")
    digest: str = Field(pattern=r"^sha256:[0-9a-f]{64}$")
    synced: bool
    enabled: bool


class SkillActivationStatusV1(Contract):
    schema_version: Literal[1]
    revision: int = Field(ge=0)
    host_generation: str | None
    host_revision: int | None
    skills: list[SkillActivationItemV1]


def _digest(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def _decode(skill: HostSkillV1) -> dict[str, bytes]:
    if skill.source == "bundled" and not skill.trusted:
        raise SkillRuntimeError("trustRequired")
    decoded: dict[str, bytes] = {}
    total = 0
    inventory = []
    for file in skill.files:
        if file.relative_path in decoded:
            raise SkillRuntimeError("invalidRequest")
        try:
            content = base64.b64decode(file.content_base64, validate=True)
        except (ValueError, binascii.Error) as error:
            raise SkillRuntimeError("invalidRequest") from error
        total += len(content)
        if total > 8 * 1024 * 1024 or (file.relative_path == "SKILL.md" and len(content) > 512 * 1024):
            raise SkillRuntimeError("requestTooLarge")
        if _digest(content) != file.digest:
            raise SkillRuntimeError("digestMismatch")
        decoded[file.relative_path] = content
        inventory.append({"relativePath": file.relative_path, "sha256": file.digest, "sizeBytes": len(content)})
    if "SKILL.md" not in decoded:
        raise SkillRuntimeError("invalidRequest")
    try:
        frontmatter = decoded["SKILL.md"].decode("utf-8").split("---", 2)[1]
    except (UnicodeDecodeError, IndexError) as error:
        raise SkillRuntimeError("invalidRequest") from error
    native_name = skill.source_identity.skill_id if skill.source_identity else skill.id
    if f"name: {native_name}" not in frontmatter.splitlines():
        raise SkillRuntimeError("invalidRequest")
    inventory.sort(key=lambda item: str(item["relativePath"]))
    encoded = json.dumps(inventory, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if _digest(encoded) != skill.digest:
        raise SkillRuntimeError("digestMismatch")
    return decoded


class SkillRuntimeRegistry:
    def __init__(self, root: Path):
        self._root = root
        self._lock = threading.RLock()
        self._snapshot: SkillHostSnapshotV1 | None = None
        self._contents: dict[str, dict[str, bytes]] = {}
        self._revision = 0
        self._enabled: dict[str, str] = {}
        state_file = root / "activation.v1.json"
        if state_file.exists():
            try:
                data = json.loads(state_file.read_text(encoding="utf-8"))
                if data["schemaVersion"] != 1 or not isinstance(data["revision"], int):
                    raise ValueError("invalid state")
                self._revision = data["revision"]
                self._enabled = dict(data["enabled"])
            except (OSError, ValueError, KeyError, TypeError) as error:
                raise SkillRuntimeError("invalidState") from error

    def _persist(self, revision: int, enabled: dict[str, str]) -> None:
        self._root.mkdir(parents=True, exist_ok=True)
        temporary = self._root / ("activation-" + uuid4().hex + ".tmp")
        data = {"schemaVersion": 1, "revision": revision, "enabled": enabled}
        with temporary.open("x", encoding="utf-8") as file:
            json.dump(data, file, separators=(",", ":"))
            file.flush()
            import os
            os.fsync(file.fileno())
        temporary.replace(self._root / "activation.v1.json")

    def publish(self, value: SkillHostSnapshotV1) -> dict:
        value = value.model_copy(deep=True)
        decoded: dict[str, dict[str, bytes]] = {}
        origins = {}
        for skill in value.skills:
            if skill.id in decoded:
                raise SkillRuntimeError("invalidRequest")
            decoded[skill.id] = _decode(skill)
            origin = skill.source_identity
            if origin is not None and origin.kind == "plugin":
                full_origin = (origin.plugin_identity, origin.package_version)
                if origin.source_id in origins and origins[origin.source_id] != full_origin:
                    raise SkillRuntimeError("invalidRequest")
                origins[origin.source_id] = full_origin
        with self._lock:
            if self._snapshot and self._snapshot.host_generation == value.host_generation:
                if value.revision < self._snapshot.revision:
                    raise SkillRuntimeError("revisionConflict")
                if value.revision == self._snapshot.revision and value != self._snapshot:
                    raise SkillRuntimeError("revisionConflict")
            allowed = {skill.id: skill.digest for skill in value.skills if skill.trusted}
            retained = {skill_id: digest for skill_id, digest in self._enabled.items()
                        if allowed.get(skill_id) == digest}
            if retained != self._enabled:
                self._persist(self._revision + 1, retained)
                self._revision += 1
                self._enabled = retained
            self._snapshot = value
            self._contents = decoded
            return self.status()

    def status(self) -> dict:
        with self._lock:
            snapshot = self._snapshot
            return SkillActivationStatusV1.model_validate({
                "schemaVersion": 1,
                "revision": self._revision,
                "hostGeneration": snapshot.host_generation if snapshot else None,
                "hostRevision": snapshot.revision if snapshot else None,
                "skills": [
                    {"id": skill.id, "digest": skill.digest, "synced": True,
                     "enabled": skill.trusted and (skill.source == "plugin" or self._enabled.get(skill.id) == skill.digest)}
                    for skill in snapshot.skills
                ] if snapshot else [],
            }).model_dump(by_alias=True)

    def activate(self, skill_id: str, expected_revision: int, enabled: bool) -> dict:
        with self._lock:
            if expected_revision != self._revision:
                raise SkillRuntimeError("revisionConflict")
            snapshot = self._snapshot
            if snapshot is None:
                raise SkillRuntimeError("unavailable")
            skill = next((item for item in snapshot.skills if item.id == skill_id), None)
            if skill is None:
                raise SkillRuntimeError("unknownSkill")
            if skill.source == "plugin":
                raise SkillRuntimeError("pluginOwnedSkill")
            if enabled and not skill.trusted:
                raise SkillRuntimeError("trustRequired")
            next_enabled = dict(self._enabled)
            if enabled:
                next_enabled[skill_id] = skill.digest
            else:
                next_enabled.pop(skill_id, None)
            self._persist(self._revision + 1, next_enabled)
            self._revision += 1
            self._enabled = next_enabled
            return self.status()

    def active_files(self) -> dict[str, dict[str, bytes]]:
        with self._lock:
            if self._snapshot is None:
                return {}
            return {
                skill.id: dict(self._contents[skill.id])
                for skill in self._snapshot.skills
                if skill.trusted and (skill.source == "plugin" or self._enabled.get(skill.id) == skill.digest)
            }

    def make_run_snapshot(self, sources: tuple[SkillSourceV2, ...] | None = None) -> SkillRunSnapshot:
        with self._lock:
            active = self.active_files()
            activation_revision = self._revision
            skills = tuple(self._snapshot.skills) if self._snapshot else ()
            if sources is not None:
                expected = {source.model_dump_json() for source in sources}
                actual = {skill.source_identity.model_dump_json() for skill in skills
                          if skill.source == "plugin" and skill.source_identity.model_dump_json() in expected}
                if actual != expected:
                    raise SkillRuntimeError("sourceUnavailable")
                active = {skill.id: active[skill.id] for skill in skills if skill.id in active
                          and (skill.source != "plugin" or skill.source_identity.model_dump_json() in expected)}
        by_id = {skill.id: skill for skill in skills}
        plugin_mounts = {by_id[skill_id].source_identity.source_id for skill_id in active
                         if by_id[skill_id].source == "plugin"}
        # Imported IDs must start with a letter, so this private projection
        # directory cannot overlap any independent import's native mount.
        discovery_sources = ("/skills/", *(f"/skills/.plugin-sources/{source_id}/" for source_id in sorted(plugin_mounts)))
        parent = self._root / "run-snapshots"
        parent.mkdir(parents=True, exist_ok=True)
        root = parent / uuid4().hex
        root.mkdir()
        try:
            for skill_id, files in active.items():
                source = by_id[skill_id].source_identity
                mount = root / ".plugin-sources" / source.source_id / source.skill_id if source and source.kind == "plugin" else root / skill_id
                for relative, content in files.items():
                    target = mount / Path(*relative.split("/"))
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with target.open("xb") as file:
                        file.write(content)
                        file.flush()
                        os.fsync(file.fileno())
        except BaseException:
            try:
                shutil.rmtree(root)
            except OSError as error:
                raise SkillSnapshotCleanupError(SkillRunSnapshot(root, activation_revision, parent, discovery_sources)) from error
            raise
        return SkillRunSnapshot(root=root, activation_revision=activation_revision, parent=parent,
                                discovery_sources=discovery_sources)

    def plugin_sources(self, publications) -> tuple[SkillSourceV2, ...]:
        """Bind trusted static bytes to this admission's actual enabled releases."""
        with self._lock:
            enabled = {preview.publication.identity.model_dump_json(): preview.publication for preview in publications}
            sources = []
            for skill in self._snapshot.skills if self._snapshot else ():
                source = skill.source_identity
                if skill.source != "plugin":
                    continue
                publication = enabled.get(source.plugin_identity.model_dump_json())
                if publication is None:
                    continue
                if publication.identity != source.plugin_identity or publication.pluginVersion != source.package_version:
                    raise SkillRuntimeError("sourceUnavailable")
                sources.append(source.model_copy(deep=True))
            return tuple(sources)

    def empty_root(self) -> Path:
        root = self._root / "empty"
        root.mkdir(parents=True, exist_ok=True)
        return root


@dataclass(frozen=True)
class SkillRunSnapshot:
    root: Path
    activation_revision: int
    parent: Path
    discovery_sources: tuple[str, ...] = ("/skills/",)

    def close(self) -> None:
        # The root is generated by this registry and must remain inside its private projection parent.
        if self.root.parent != self.parent or not re.fullmatch(r"[0-9a-f]{32}", self.root.name):
            raise SkillRuntimeError("invalidState")
        if self.root.exists():
            shutil.rmtree(self.root)


_registry: SkillRuntimeRegistry | None = None
_registry_lock = threading.Lock()


def get_skill_runtime_registry() -> SkillRuntimeRegistry:
    global _registry
    with _registry_lock:
        if _registry is None:
            configured = os.environ.get("AGENT_SERVER_STATE_DIR")
            state_root = Path(configured) if configured else Path.cwd() / ".langgraph_api"
            _registry = SkillRuntimeRegistry(state_root / "skills")
        return _registry
